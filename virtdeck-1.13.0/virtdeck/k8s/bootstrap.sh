#!/bin/bash
# VirtDeck — Kubernetes node bootstrap (runs once from cloud-init).
#
# ROLE=init        first control plane: kubeadm init, CNI, add-ons
# ROLE=controlplane  joins as an extra control plane (HA)
# ROLE=worker      joins as a worker
#
# Settings come from /etc/virtdeck-k8s/env (written by cloud-init).
# Progress is reported to VirtDeck when it is reachable; the full log is
# /var/log/virtdeck-k8s.log on the node.
set -Eeuo pipefail

# shellcheck source=/dev/null
. /etc/virtdeck-k8s/env
: "${ROLE:?}" "${NODE:?}" "${NODE_IP:?}" "${K8S_MINOR:?}" "${ENDPOINT:?}" "${TOKEN:?}" "${CA_HASH:?}"

LOG=/var/log/virtdeck-k8s.log
exec > >(tee -a "$LOG") 2>&1
export DEBIAN_FRONTEND=noninteractive
export KUBECONFIG=/etc/kubernetes/admin.conf
apt_() { apt-get -y -q -o DPkg::Lock::Timeout=900 "$@"; }

report() { # phase [detail]
	echo "== [$(date +%T)] $1${2:+: $2}"
	[ -n "${REPORT_URL:-}" ] || return 0
	python3 - "$1" "${2:-}" <<'PY' 2>/dev/null || true
import json, os, ssl, sys, urllib.request
body = json.dumps({"node": os.environ["NODE"], "phase": sys.argv[1], "detail": sys.argv[2][-3000:]}).encode()
req = urllib.request.Request(os.environ["REPORT_URL"], body, {"Content-Type": "application/json",
                             "X-VirtDeck-Report": os.environ.get("REPORT_TOKEN", "")})
ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
urllib.request.urlopen(req, timeout=5, context=ctx).read()
PY
}
export NODE REPORT_URL REPORT_TOKEN

on_error() {
	local rc=$? line=$1
	report failed "line $line exited $rc — last log lines:
$(tail -n 25 "$LOG")"
	exit "$rc"
}
trap 'on_error $LINENO' ERR

retry() { # tries delay cmd...
	local n=$1 d=$2 i; shift 2
	for ((i = 1; i <= n; i++)); do
		"$@" && return 0
		[ "$i" -lt "$n" ] && { echo "retry $i/$n: $*"; sleep "$d"; }
	done
	return 1
}

wait_api() {
	report waiting "for the API server at $ENDPOINT:6443"
	retry 360 5 curl -ksf -m 4 "https://$ENDPOINT:6443/readyz" -o /dev/null
}

# ---------------------------------------------------------------- base OS
report preparing "kernel modules, sysctl, swap"
swapoff -a
sed -i '/\sswap\s/s/^/#/' /etc/fstab
printf 'overlay\nbr_netfilter\n' > /etc/modules-load.d/k8s.conf
modprobe overlay
modprobe br_netfilter
cat > /etc/sysctl.d/90-k8s.conf <<'EOF'
net.bridge.bridge-nf-call-iptables  = 1
net.bridge.bridge-nf-call-ip6tables = 1
net.ipv4.ip_forward                 = 1
EOF
sysctl --system >/dev/null

report packages "containerd and Kubernetes $K8S_MINOR"
retry 5 10 apt_ update
retry 5 10 apt_ install ca-certificates curl gpg containerd qemu-guest-agent
systemctl enable --now qemu-guest-agent || true

mkdir -p /etc/apt/keyrings
retry 5 10 sh -c "curl -fsSL https://pkgs.k8s.io/core:/stable:/v$K8S_MINOR/deb/Release.key \
	| gpg --dearmor --yes -o /etc/apt/keyrings/kubernetes-apt-keyring.gpg"
echo "deb [signed-by=/etc/apt/keyrings/kubernetes-apt-keyring.gpg] https://pkgs.k8s.io/core:/stable:/v$K8S_MINOR/deb/ /" \
	> /etc/apt/sources.list.d/kubernetes.list
retry 5 10 apt_ update
retry 5 10 apt_ install kubelet kubeadm kubectl
apt-mark hold kubelet kubeadm kubectl containerd >/dev/null

# containerd: systemd cgroups (what kubeadm configures the kubelet for) and kubeadm's pause image
mkdir -p /etc/containerd
containerd config default > /etc/containerd/config.toml
sed -i 's/SystemdCgroup = false/SystemdCgroup = true/' /etc/containerd/config.toml
grep -q 'SystemdCgroup = true' /etc/containerd/config.toml \
	|| { echo "containerd config has no SystemdCgroup option" >&2; false; }
PAUSE=$(kubeadm config images list 2>/dev/null | grep /pause: | tail -n1 || true)
if [ -n "$PAUSE" ]; then
	sed -i -E "s#^(\s*sandbox(_image)? = ).*#\1\"$PAUSE\"#" /etc/containerd/config.toml
fi
systemctl restart containerd
systemctl enable containerd

echo "KUBELET_EXTRA_ARGS=--node-ip=$NODE_IP" > /etc/default/kubelet
systemctl enable kubelet

kube_vip() { # kubeconfig-path
	[ -n "${VIP:-}" ] || return 0
	mkdir -p /etc/kubernetes/manifests
	sed "s#__KUBECONFIG__#$1#" /etc/virtdeck-k8s/kube-vip.yaml > /etc/kubernetes/manifests/kube-vip.yaml
}

kubeconfig_for_users() {
	install -d -m 700 /root/.kube
	install -m 600 /etc/kubernetes/admin.conf /root/.kube/config
	if id ubuntu >/dev/null 2>&1; then
		install -d -m 700 -o ubuntu -g ubuntu /home/ubuntu/.kube
		install -m 600 -o ubuntu -g ubuntu /etc/kubernetes/admin.conf /home/ubuntu/.kube/config
	fi
}

# ---------------------------------------------------------------- roles
case $ROLE in
init)
	report pulling "control-plane images"
	retry 5 15 kubeadm config images pull
	KVER=$(kubeadm version -o short)
	sed -i "s/__KVER__/$KVER/" /etc/virtdeck-k8s/kubeadm-init.yaml
	# kubeadm >= 1.29: admin.conf has no rights until init finishes; kube-vip needs them earlier
	kube_vip /etc/kubernetes/super-admin.conf

	report init "kubeadm init ($KVER)"
	kubeadm init --config /etc/virtdeck-k8s/kubeadm-init.yaml --upload-certs
	[ -n "${VIP:-}" ] && sed -i 's#/etc/kubernetes/super-admin.conf#/etc/kubernetes/admin.conf#' \
		/etc/kubernetes/manifests/kube-vip.yaml
	kubeconfig_for_users

	report network "installing the $CNI network plugin"
	case $CNI in
	flannel)
		retry 20 10 kubectl apply -f "https://github.com/flannel-io/flannel/releases/download/$FLANNEL_VERSION/kube-flannel.yml"
		;;
	calico)
		retry 20 10 curl -fsSL -o /tmp/calico.yaml \
			"https://raw.githubusercontent.com/projectcalico/calico/$CALICO_VERSION/manifests/calico.yaml"
		# Pod CIDR: uncomment CALICO_IPV4POOL_CIDR and set it to the cluster's pod subnet
		sed -i -E \
			-e 's|^(\s*)# - name: CALICO_IPV4POOL_CIDR|\1- name: CALICO_IPV4POOL_CIDR|' \
			-e "s|^(\s*)#   value: \"192.168.0.0/16\"|\1  value: \"$POD_CIDR\"|" /tmp/calico.yaml
		retry 20 10 kubectl apply --server-side --force-conflicts -f /tmp/calico.yaml
		;;
	esac

	if [ "${WORKERS:-0}" = 0 ]; then
		report network "no workers: allowing workloads on the control plane"
		kubectl taint nodes --all node-role.kubernetes.io/control-plane- || true
	fi
	if [ "${LOCAL_PATH:-0}" = 1 ]; then
		report storage "local-path storage class (default)"
		retry 20 10 kubectl apply -f \
			"https://raw.githubusercontent.com/rancher/local-path-provisioner/$LOCAL_PATH_VERSION/deploy/local-path-storage.yaml"
		retry 10 5 kubectl patch storageclass local-path \
			-p '{"metadata":{"annotations":{"storageclass.kubernetes.io/is-default-class":"true"}}}'
	fi
	;;

controlplane)
	report pulling "control-plane images"
	retry 5 15 kubeadm config images pull
	wait_api
	report joining "as a control plane"
	join() {
		kubeadm join "$ENDPOINT:6443" --token "$TOKEN" --discovery-token-ca-cert-hash "$CA_HASH" \
			--control-plane --certificate-key "$CERT_KEY" --apiserver-advertise-address "$NODE_IP" \
			--node-name "$NODE" && return 0
		kubeadm reset -f >/dev/null 2>&1 || true
		return 1
	}
	retry 30 20 join
	kube_vip /etc/kubernetes/admin.conf
	kubeconfig_for_users
	;;

worker)
	wait_api
	report joining "as a worker"
	join() {
		kubeadm join "$ENDPOINT:6443" --token "$TOKEN" --discovery-token-ca-cert-hash "$CA_HASH" \
			--node-name "$NODE" && return 0
		kubeadm reset -f >/dev/null 2>&1 || true
		return 1
	}
	retry 30 20 join
	;;

*)
	echo "unknown ROLE=$ROLE" >&2
	false
	;;
esac

report ready "node bootstrapped"
