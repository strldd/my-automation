#!/bin/sh
# VirtDeck installer.
#   systemd:     Debian, Ubuntu, Fedora, RHEL/Rocky/Alma, Arch, openSUSE
#   non-systemd: Alpine (OpenRC), Void (runit), Artix (OpenRC/runit/s6/dinit)
#
#   sudo ./install.sh                 # interactive
#   VIRTDECK_PASSWORD=secret ./install.sh --yes
#
# Options:
#   --yes            non-interactive (random password printed if none given)
#   --no-packages    skip installing distro packages
#   --no-libvirt-cfg don't change libvirt access settings
#   --no-firewall    don't open the UI port in firewalld/ufw
#   --bind ADDR:PORT listen address (default 0.0.0.0:9090; a bare PORT means 0.0.0.0:PORT)
#   --with-k8s       also install OpenTofu and ssh-keygen (Kubernetes page)
#   --plan           show what would be installed/enabled, change nothing
set -eu

PREFIX=/opt/virtdeck
CONF_DIR=/etc/virtdeck
CONF=$CONF_DIR/virtdeck.conf
SRC_DIR=$(cd "$(dirname "$0")" && pwd)
YES=0; DO_PKGS=1; DO_LVCFG=1; DO_FW=1; PLAN=0; WITH_K8S=0; BIND=0.0.0.0:9090; BIND_SET=0

# "9080" / ":9080" -> 0.0.0.0:9080, "10.0.0.5" -> 10.0.0.5:9090
normalize_bind() {
	case $1 in
		'') echo "--bind needs an address, e.g. 0.0.0.0:9090 or 9090" >&2; return 1 ;;
		*[!0-9A-Za-z.:_[\]-]*) echo "--bind: invalid address '$1'" >&2; return 1 ;;
		\[*\]:*) echo "$1" ;;
		\[*\]) echo "$1:9090" ;;
		*:*:*) echo "[$1]:9090" ;;
		:*) echo "0.0.0.0$1" ;;
		*:*) echo "$1" ;;
		*[!0-9]*) echo "$1:9090" ;;
		*) echo "0.0.0.0:$1" ;;
	esac
}

while [ $# -gt 0 ]; do
	case $1 in
		--yes|-y) YES=1 ;;
		--no-packages) DO_PKGS=0 ;;
		--no-libvirt-cfg) DO_LVCFG=0 ;;
		--no-firewall) DO_FW=0 ;;
		--plan) PLAN=1 ;;
		--with-k8s) WITH_K8S=1 ;;
		--bind) shift; BIND=$(normalize_bind "${1:-}") || exit 2; BIND_SET=1 ;;
		-h|--help) sed -n '2,18p' "$0"; exit 0 ;;
		*) echo "Unknown option: $1" >&2; exit 2 ;;
	esac
	shift
done

c_b=$(printf '\033[1m'); c_g=$(printf '\033[32m'); c_y=$(printf '\033[33m'); c_r=$(printf '\033[31m'); c_0=$(printf '\033[0m')
step() { printf '%s==>%s %s%s%s\n' "$c_g" "$c_0" "$c_b" "$*" "$c_0"; }
warn() { printf '%s!!%s  %s\n' "$c_y" "$c_0" "$*" >&2; }
die()  { printf '%sxx%s  %s\n' "$c_r" "$c_0" "$*" >&2; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }

[ "$PLAN" = 1 ] || [ "$(id -u)" -eq 0 ] || die "Run as root (sudo/doas ./install.sh)"
[ -f "$SRC_DIR/virtdeck/app.py" ] || die "Run from the extracted virtdeck directory"

# ------------------------------------------------------------------ detect
# VIRTDECK_OS_RELEASE / VIRTDECK_INIT override detection (used by the test suite with --plan).
# shellcheck source=/dev/null
. "${VIRTDECK_OS_RELEASE:-/etc/os-release}" 2>/dev/null || true
ID=${ID:-unknown}; ID_LIKE=${ID_LIKE:-}
case "$ID" in
	alpine|void|artix) DISTRO=$ID ;;
	debian|ubuntu|devuan|raspbian|linuxmint|pop|elementary|zorin|kali) DISTRO=debian ;;
	fedora|rhel|centos|rocky|almalinux|ol|amzn) DISTRO=fedora ;;
	arch|archarm|endeavouros|manjaro|cachyos|garuda) DISTRO=arch ;;
	opensuse*|sles|sled) DISTRO=suse ;;
	*) case " $ID_LIKE " in
		*" alpine "*) DISTRO=alpine ;;
		*" debian "*|*" ubuntu "*) DISTRO=debian ;;
		*" rhel "*|*" fedora "*|*" centos "*) DISTRO=fedora ;;
		*" suse "*|*" opensuse "*) DISTRO=suse ;;
		*" arch "*) DISTRO=arch ;;
		*) DISTRO=unknown ;;
	   esac ;;
esac

INIT=unknown
if [ -n "${VIRTDECK_INIT:-}" ]; then INIT=$VIRTDECK_INIT
elif [ -d /run/systemd/system ]; then INIT=systemd
elif have openrc || [ -x /sbin/openrc-run ]; then INIT=openrc
elif [ -d /run/runit ] || [ -d /etc/runit/runsvdir ] || [ -d /var/service ]; then INIT=runit
elif have s6-rc && [ -d /etc/s6 ]; then INIT=s6
elif have dinitctl; then INIT=dinit
fi
# Artix: trust the running PID 1 over installed tools
if [ "$DISTRO" = artix ] && [ -z "${VIRTDECK_INIT:-}" ] && [ -r /proc/1/comm ]; then
	case $(cat /proc/1/comm) in
		runit) INIT=runit ;; s6-svscan) INIT=s6 ;; dinit) INIT=dinit ;; openrc-init|init) have openrc && INIT=openrc ;;
	esac
fi
if [ "$INIT" = runit ] && [ -z "${SVDIR:-}" ]; then
	for d in /var/service /run/runit/service; do [ -d "$d" ] && { export SVDIR=$d; break; }; done
fi
SVROOT=/etc/sv; [ "$DISTRO" = artix ] && SVROOT=/etc/runit/sv
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$SRC_DIR/virtdeck/__init__.py")
step "VirtDeck v${VERSION:-?} installer"
step "Detected distro: $DISTRO (${PRETTY_NAME:-$ID}), init: $INIT"
[ "$INIT" = unknown ] && die "Could not detect systemd/OpenRC/runit/s6/dinit"
[ "$DISTRO" = unknown ] && [ $DO_PKGS -eq 1 ] && die "Unsupported distro '$ID'. Install libvirt, QEMU and the Python libvirt bindings yourself, then re-run with --no-packages."
[ "$PLAN" = 1 ] || [ -e /dev/kvm ] || warn "/dev/kvm not present — enable VT-x/AMD-V in firmware. VMs will run in slow TCG emulation."

# ---------------------------------------------------------------- packages
APT_UPDATED=0
PKGLOG=$(mktemp 2>/dev/null || echo /tmp/virtdeck-pkg.log)
pkg_try() { # quietly install packages as one transaction; non-zero if any is missing
	case $DISTRO in
		alpine) apk add --no-cache "$@" ;;
		void)   xbps-install -Sy "$@" ;;
		artix|arch) pacman -S --needed --noconfirm "$@" ;;
		debian) [ $APT_UPDATED = 1 ] || { apt-get update -qq; APT_UPDATED=1; }
			# Keep the admin's edited config files (e.g. qemu.conf) instead of stopping at dpkg's prompt.
			DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
				-o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold "$@" ;;
		fedora) dnf install -y -q "$@" ;;
		suse)   zypper --non-interactive --quiet install --no-recommends "$@" ;;
	esac >"$PKGLOG" 2>&1
}
pkg_install() { # all at once; on failure one-by-one so a renamed package doesn't abort
	if [ "$PLAN" = 1 ]; then echo "   packages: $*"; return 0; fi
	pkg_try "$@" && return 0
	warn "package install failed; the package manager said:"
	tail -n 4 "$PKGLOG" | sed 's/^/      /' >&2
	warn "retrying one package at a time"
	for p in "$@"; do pkg_try "$p" || warn "could not install package '$p'"; done
}
pkg_any() { # install the first available of several alternative names
	if [ "$PLAN" = 1 ]; then echo "   one of:   $*"; return 0; fi
	for p in "$@"; do pkg_try "$p" && return 0; done
	warn "none of these packages could be installed: $*"
}

ARCH=$(uname -m)
if [ $DO_PKGS -eq 1 ]; then
	step "Installing packages (this can take a few minutes)"
	case $DISTRO in
		alpine)
			[ "$PLAN" = 1 ] || grep -Eq '^[^#].*/community' /etc/apk/repositories || warn "Enable the 'community' repo in /etc/apk/repositories"
			QEMU_SYS=qemu-system-$ARCH; [ "$ARCH" = aarch64 ] && QEMU_SYS=qemu-system-aarch64
			pkg_install python3 py3-pip py3-libvirt libvirt-daemon libvirt-qemu libvirt-client \
				qemu-img "$QEMU_SYS" qemu-hw-display-virtio-vga qemu-hw-display-virtio-gpu \
				qemu-hw-usb-host qemu-chardev-spice ovmf dnsmasq iptables ip6tables ebtables dbus iproute2 openssl
			;;
		void)
			pkg_install python3 libvirt-python3 libvirt qemu qemu-img edk2-ovmf dnsmasq iptables dbus iproute2 openssl
			have qemu-system-x86_64 || have qemu-system-aarch64 || pkg_install qemu-system-amd64
			;;
		artix)
			pkg_install python libvirt-python libvirt qemu-base edk2-ovmf dnsmasq nftables dmidecode iproute2 openssl \
				"libvirt-$INIT"
			pkg_install dbus "dbus-$INIT"
			;;
		debian)
			if [ "$ARCH" = aarch64 ]; then QEMU_PKG=qemu-system-arm; FW_PKG=qemu-efi-aarch64; else QEMU_PKG=qemu-system-x86; FW_PKG=ovmf; fi
			pkg_install python3 python3-venv python3-libvirt libvirt-daemon-system libvirt-clients \
				"$QEMU_PKG" qemu-utils "$FW_PKG" dnsmasq-base iproute2 openssl
			pkg_any polkitd policykit-1
			pkg_any dhcpcd-base dhcpcd dhcpcd5 isc-dhcp-client
			;;
		fedora)
			FW_PKG=edk2-ovmf; [ "$ARCH" = aarch64 ] && FW_PKG=edk2-aarch64
			pkg_install python3 python3-libvirt libvirt-daemon-kvm libvirt-client qemu-img "$FW_PKG" dnsmasq iproute polkit openssl
			pkg_any dhcpcd dhcp-client
			;;
		arch)
			pkg_install python libvirt-python libvirt qemu-base edk2-ovmf dnsmasq nftables iproute2 polkit dhcpcd openssl
			;;
		suse)
			QEMU_PKG=qemu-x86; FW_PKG=qemu-ovmf-x86_64; [ "$ARCH" = aarch64 ] && { QEMU_PKG=qemu-arm; FW_PKG=qemu-uefi-aarch64; }
			pkg_install python3 python3-libvirt-python libvirt-daemon-qemu libvirt-client "$QEMU_PKG" qemu-tools \
				"$FW_PKG" dnsmasq iproute2 polkit openssl
			pkg_any dhcpcd dhcp-client
			;;
	esac
	case $DISTRO in artix|arch) [ "$PLAN" = 1 ] || have virsh || warn "If pacman failed, run 'pacman -Syu' first and re-run the installer." ;; esac
fi

# ------------------------------------------------------- kubernetes extras
TOFU_VERSION=1.13.11
fetch() { # url file
	if have curl; then curl -fsSL -o "$2" "$1"
	elif have wget; then wget -q -O "$2" "$1"
	else return 1; fi
}
install_tofu_release() { # official OpenTofu release, checksum-verified, into /usr/local/bin
	case $(uname -m) in
		x86_64) arch=amd64 ;; aarch64|arm64) arch=arm64 ;; armv7*|armhf) arch=arm ;;
		*) warn "No OpenTofu release for $(uname -m); install 'tofu' yourself"; return 0 ;;
	esac
	base="https://github.com/opentofu/opentofu/releases/download/v$TOFU_VERSION"
	zip="tofu_${TOFU_VERSION}_linux_${arch}.zip"
	tmp=$(mktemp -d)
	if ! fetch "$base/$zip" "$tmp/$zip" || ! fetch "$base/tofu_${TOFU_VERSION}_SHA256SUMS" "$tmp/SUMS"; then
		warn "Could not download OpenTofu (needs curl or wget and access to github.com)"; rm -rf "$tmp"; return 0
	fi
	want=$(grep " $zip\$" "$tmp/SUMS" | cut -d' ' -f1)
	got=$(sha256sum "$tmp/$zip" | cut -d' ' -f1)
	if [ -z "$want" ] || [ "$want" != "$got" ]; then
		warn "OpenTofu download failed its checksum — not installed"; rm -rf "$tmp"; return 0
	fi
	if have unzip; then unzip -q -o "$tmp/$zip" tofu -d "$tmp"
	else python3 -c 'import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extract("tofu", sys.argv[2])' "$tmp/$zip" "$tmp"; fi
	install -m 755 "$tmp/tofu" /usr/local/bin/tofu
	rm -rf "$tmp"
}
if [ $WITH_K8S = 1 ]; then
	if [ "$PLAN" = 1 ]; then
		echo "   k8s:      ssh-keygen; OpenTofu from the distro (Alpine, Arch, Void) or the official v$TOFU_VERSION release → /usr/local/bin/tofu"
	else
		step "Kubernetes support: OpenTofu and ssh-keygen"
		if ! have ssh-keygen; then
			case $DISTRO in
				alpine) pkg_install openssh-keygen ;;
				debian) pkg_install openssh-client ;;
				*) pkg_install openssh ;;
			esac
		fi
		if have tofu; then
			echo "   OpenTofu already installed: $(tofu version 2>/dev/null | head -n1)"
		else
			case $DISTRO in alpine|arch|artix|void) pkg_try opentofu || true ;; esac
			have tofu || install_tofu_release
			have tofu && echo "   $(tofu version 2>/dev/null | head -n1)"
		fi
	fi
fi

# ------------------------------------------------------------- plan output
if [ "$PLAN" = 1 ]; then
	echo "   web UI:   https://<host>:${BIND##*:} (self-signed certificate; TLS=off in the config for plain HTTP)"
	case $INIT in
		systemd)
			echo "   libvirt:  systemd units — modular virtqemud/virtnetworkd/virtstoraged sockets if present"
			echo "             and libvirtd isn't already in use, else libvirtd (+ virtlogd/virtlockd)"
			echo "   access:   polkit rule for user 'virtdeck' (/etc/polkit-1/rules.d/50-virtdeck.rules)"
			echo "   services: virtdeck.service, virtdeck-net.service (/etc/systemd/system)"
			echo "   firewall: open the UI port in firewalld/ufw if active" ;;
		*)
			echo "   libvirt:  $INIT services dbus virtlogd virtlockd libvirtd"
			echo "   access:   libvirtd.conf unix_sock_group=libvirt, 0770, auth_unix_rw=none"
			echo "   services: virtdeck + virtdeck-net ($INIT)" ;;
	esac
	exit 0
fi

PY=$(command -v python3 || true)
[ -n "$PY" ] || die "python3 not found"
"$PY" -c 'import libvirt' 2>/dev/null || die "Python libvirt bindings missing (py3-libvirt / python3-libvirt / libvirt-python3 / libvirt-python)"

# ---------------------------------------------------------- kernel modules
for m in kvm tun vhost_net bonding 8021q bridge; do modprobe "$m" 2>/dev/null || true; done
if grep -q vmx /proc/cpuinfo 2>/dev/null; then modprobe kvm_intel 2>/dev/null || true; KVM_MOD=kvm_intel
elif grep -q svm /proc/cpuinfo 2>/dev/null; then modprobe kvm_amd 2>/dev/null || true; KVM_MOD=kvm_amd
else KVM_MOD=""; fi
if [ "$DISTRO" = alpine ]; then
	for m in kvm $KVM_MOD tun vhost_net bonding 8021q bridge; do grep -qx "$m" /etc/modules 2>/dev/null || echo "$m" >> /etc/modules; done
elif [ -d /etc/modules-load.d ] || mkdir -p /etc/modules-load.d 2>/dev/null; then
	printf '%s\n' kvm $KVM_MOD tun vhost_net bonding 8021q bridge > /etc/modules-load.d/virtdeck.conf
fi

# ------------------------------------------------------------ users/groups
step "Creating service account"
if ! getent group libvirt >/dev/null 2>&1; then
	if have addgroup && [ "$DISTRO" = alpine ]; then addgroup -S libvirt; else groupadd -r libvirt; fi
fi
if ! id virtdeck >/dev/null 2>&1; then
	if [ "$DISTRO" = alpine ]; then
		addgroup -S virtdeck 2>/dev/null || true
		adduser -S -D -H -h /var/lib/virtdeck -s /sbin/nologin -G virtdeck virtdeck
	else
		useradd -r -M -d /var/lib/virtdeck -s /sbin/nologin -U virtdeck 2>/dev/null \
			|| useradd -r -M -d /var/lib/virtdeck -s /usr/bin/nologin virtdeck
	fi
fi
if [ "$DISTRO" = alpine ]; then addgroup virtdeck libvirt 2>/dev/null || true
else usermod -aG libvirt virtdeck; fi
mkdir -p /var/lib/virtdeck && chown virtdeck:virtdeck /var/lib/virtdeck && chmod 750 /var/lib/virtdeck

# ---------------------------------------------------------- libvirtd config
set_lv() { # key value file
	f=$3
	if grep -Eq "^[#[:space:]]*$1[[:space:]]*=" "$f"; then
		sed -i -E "s|^[#[:space:]]*$1[[:space:]]*=.*|$1 = $2|" "$f"
	else
		echo "$1 = $2" >> "$f"
	fi
}
if [ $DO_LVCFG -eq 1 ] && [ "$INIT" = systemd ]; then
	# systemd socket activation usually leaves the libvirt socket world-accessible and
	# relies on polkit — so never set auth_unix_rw=none here. Grant just our account.
	step "Allowing the 'virtdeck' account to manage libvirt (polkit rule)"
	mkdir -p /etc/polkit-1/rules.d
	install -m 644 "$SRC_DIR/init/systemd/50-virtdeck.rules" /etc/polkit-1/rules.d/50-virtdeck.rules
elif [ $DO_LVCFG -eq 1 ]; then
	f=/etc/libvirt/libvirtd.conf
	if [ -f "$f" ]; then
		[ -f "$f.virtdeck.bak" ] || cp "$f" "$f.virtdeck.bak"
		step "Allowing group 'libvirt' on the libvirt socket ($f)"
		set_lv unix_sock_group '"libvirt"' "$f"
		set_lv unix_sock_rw_perms '"0770"' "$f"
		# No polkit agent on headless non-systemd boxes: rely on socket group permissions.
		set_lv auth_unix_rw '"none"' "$f"
	fi
fi

# --------------------------------------------------------- libvirt services
svc_enable() { # name...
	for s in "$@"; do
		case $INIT in
			openrc) [ -x "/etc/init.d/$s" ] || continue
				rc-update add "$s" default >/dev/null 2>&1 || true
				rc-service "$s" restart >/dev/null 2>&1 || rc-service "$s" start >/dev/null 2>&1 || warn "could not start $s" ;;
			runit)
				for d in /etc/sv /etc/runit/sv; do
					[ -d "$d/$s" ] || continue
					for live in /var/service /run/runit/service /etc/runit/runsvdir/default; do
						[ -d "$live" ] && { [ -e "$live/$s" ] || ln -s "$d/$s" "$live/$s"; break; }
					done
				done
				sleep 1; sv restart "$s" >/dev/null 2>&1 || true ;;
			s6)
				for n in "$s" "$s-srv"; do
					[ -d "/etc/s6/sv/$n" ] || continue
					touch "/etc/s6/adminsv/default/contents.d/$n" 2>/dev/null || true
					s6-db-reload >/dev/null 2>&1 || true
					s6-rc -u change "$n" >/dev/null 2>&1 || warn "could not start $n"
				done ;;
			dinit)
				[ -f "/etc/dinit.d/$s" ] || continue
				dinitctl enable "$s" >/dev/null 2>&1 || dinitctl start "$s" >/dev/null 2>&1 || warn "could not start $s" ;;
		esac
	done
}
unit_exists() { systemctl cat "$1" >/dev/null 2>&1; }
sd_enable() { # enable --now each unit that exists
	for u in "$@"; do
		unit_exists "$u" || continue
		systemctl enable --now "$u" >/dev/null 2>&1 || warn "could not enable $u"
	done
}
step "Enabling libvirt services"
if [ "$INIT" = systemd ]; then
	if ! systemctl is-enabled -q libvirtd.service 2>/dev/null && ! systemctl is-active -q libvirtd.service 2>/dev/null \
			&& unit_exists virtqemud.socket; then
		LV_MODE=modular
		for d in qemu network storage nodedev nwfilter secret; do
			sd_enable "virt${d}d.socket" "virt${d}d-ro.socket" "virt${d}d-admin.socket"
		done
		sd_enable virtlogd.socket virtlockd.socket
		# Enable (not just socket-activate) the daemons that autostart VMs/networks/pools at boot.
		for u in virtqemud.service virtnetworkd.service virtstoraged.service; do
			unit_exists "$u" && systemctl enable "$u" >/dev/null 2>&1 && systemctl restart "$u" >/dev/null 2>&1 || true
		done
	else
		LV_MODE=libvirtd
		sd_enable libvirtd.socket libvirtd-ro.socket libvirtd-admin.socket virtlogd.socket virtlockd.socket
		systemctl enable libvirtd.service >/dev/null 2>&1 || warn "could not enable libvirtd.service"
		systemctl restart libvirtd.service >/dev/null 2>&1 || warn "could not start libvirtd.service"
	fi
	step "libvirt daemons: $LV_MODE"
else
	svc_enable dbus virtlogd virtlockd libvirtd
fi

# wait until libvirt answers
lv_ok() {
	if have virsh; then virsh -c qemu:///system uri >/dev/null 2>&1
	else [ -S /run/libvirt/libvirt-sock ] || [ -S /run/libvirt/virtqemud-sock ] || [ -S /var/run/libvirt/libvirt-sock ]; fi
}
i=0; while [ $i -lt 30 ] && ! lv_ok; do sleep 1; i=$((i+1)); done
[ $i -lt 30 ] || warn "libvirt is not answering on qemu:///system — check its service status"

# -------------------------------------------------- default network & pool
if have virsh && [ $i -lt 30 ]; then
	V="virsh -c qemu:///system"
	if ! $V net-info default >/dev/null 2>&1; then
		step "Creating NAT network 'default' (192.168.122.0/24)"
		tmp=$(mktemp)
		cat > "$tmp" <<'EOF'
<network><name>default</name><forward mode='nat'/><bridge name='virbr0' stp='on' delay='0'/>
<ip address='192.168.122.1' netmask='255.255.255.0'><dhcp><range start='192.168.122.2' end='192.168.122.254'/></dhcp></ip></network>
EOF
		$V net-define "$tmp" >/dev/null && rm -f "$tmp"
	fi
	$V net-autostart default >/dev/null 2>&1 || true
	$V net-start default >/dev/null 2>&1 || true

	if ! $V pool-info default >/dev/null 2>&1; then
		step "Creating storage pool 'default' (/var/lib/libvirt/images)"
		mkdir -p /var/lib/libvirt/images
		$V pool-define-as default dir --target /var/lib/libvirt/images >/dev/null
		$V pool-build default >/dev/null 2>&1 || true
	fi
	$V pool-autostart default >/dev/null 2>&1 || true
	$V pool-start default >/dev/null 2>&1 || true
	if ! $V pool-info isos >/dev/null 2>&1; then
		mkdir -p /var/lib/libvirt/isos
		$V pool-define-as isos dir --target /var/lib/libvirt/isos >/dev/null && $V pool-autostart isos >/dev/null && $V pool-start isos >/dev/null || true
	fi
fi

# --------------------------------------------------------------- app files
step "Installing VirtDeck to $PREFIX"
mkdir -p "$PREFIX"
rm -rf "$PREFIX/virtdeck"
cp -r "$SRC_DIR/virtdeck" "$PREFIX/"
cp "$SRC_DIR/requirements.txt" "$PREFIX/"
if [ ! -x "$PREFIX/venv/bin/python" ]; then
	"$PY" -m venv --system-site-packages "$PREFIX/venv" 2>/dev/null \
		|| "$PY" -m venv --system-site-packages --without-pip "$PREFIX/venv"
fi
if [ -x "$PREFIX/venv/bin/pip" ]; then
	"$PREFIX/venv/bin/pip" install -q --disable-pip-version-check -r "$PREFIX/requirements.txt"
else
	"$PY" -m pip --python "$PREFIX/venv/bin/python" install -q --disable-pip-version-check -r "$PREFIX/requirements.txt"
fi
"$PREFIX/venv/bin/python" -c 'import libvirt, flask, flask_sock, gunicorn' || die "Python dependencies failed to import"
find "$PREFIX/virtdeck" -type d -exec chmod 755 {} +; find "$PREFIX/virtdeck" -type f -exec chmod 644 {} +

cat > /usr/local/bin/virtdeck-passwd <<EOF
#!/bin/sh
exec $PREFIX/venv/bin/python -m virtdeck.passwd "\$@"
EOF
chmod 755 /usr/local/bin/virtdeck-passwd
# make `python -m virtdeck.*` resolvable from any cwd
SITE=$("$PREFIX/venv/bin/python" -c 'import sysconfig;print(sysconfig.get_paths()["purelib"])')
echo "$PREFIX" > "$SITE/virtdeck.pth"

# ------------------------------------------------------------------ config
mkdir -p "$CONF_DIR"
conf_set() { # key value — replace (or uncomment) a KEY=... line, else append it
	if grep -Eq "^[#[:space:]]*$1=" "$CONF"; then
		sed -i -E "s|^[#[:space:]]*$1=.*|$1=$2|" "$CONF"
	else
		printf '%s=%s\n' "$1" "$2" >> "$CONF"
	fi
}
if [ ! -f "$CONF" ]; then
	sed "s|^BIND=.*|BIND=$BIND|" "$SRC_DIR/virtdeck.conf.example" > "$CONF"
else
	OLD_BIND=$(sed -n 's/^BIND=//p' "$CONF" | tr -d '"' | tail -n 1)
	if [ $BIND_SET -eq 1 ]; then
		[ "$OLD_BIND" = "$BIND" ] || { conf_set BIND "$BIND"; step "Listen address set to $BIND"; }
	elif [ "$OLD_BIND" = "0.0.0.0:8080" ] || [ -z "$OLD_BIND" ]; then
		conf_set BIND "$BIND"   # the old default; move to the new default port
		step "Moved the web UI from port 8080 to ${BIND##*:} (the new default; use --bind to choose)"
	else
		BIND=$OLD_BIND           # an address the admin chose: keep it
	fi
	if ! grep -Eq '^TLS=' "$CONF"; then
		case $BIND in
			127.*|localhost:*|\[::1\]:*)
				# Upgrading an install bound to localhost: almost certainly behind a reverse
				# proxy that speaks plain HTTP to us. Keep it working.
				conf_set TLS off
				step "Bound to $BIND (reverse proxy?): keeping plain HTTP (TLS=off)" ;;
			*)
				conf_set TLS self-signed
				step "The web UI now uses HTTPS with a self-signed certificate (TLS=off to disable)" ;;
		esac
	fi
fi
chown root:virtdeck "$CONF"; chmod 640 "$CONF"

if ! grep -Eq '^PASSWORD_HASH="?[a-z]' "$CONF"; then
	NEWPW=${VIRTDECK_PASSWORD:-}
	if [ -z "$NEWPW" ] && [ $YES -eq 0 ] && [ -t 0 ]; then
		step "Set the admin password for the web UI"
		VIRTDECK_CONFIG=$CONF /usr/local/bin/virtdeck-passwd admin
	else
		[ -n "$NEWPW" ] || { NEWPW=$(head -c 18 /dev/urandom | base64 | tr -d '/+=' | cut -c1-16); GEN=1; }
		VIRTDECK_CONFIG=$CONF VIRTDECK_NEW_PASSWORD=$NEWPW /usr/local/bin/virtdeck-passwd admin >/dev/null
	fi
	chown root:virtdeck "$CONF"; chmod 640 "$CONF"
fi

# --------------------------------------------------------------------- TLS
TLS_ON=0; FPR=""
if TLS_OUT=$(VIRTDECK_CONFIG=$CONF "$PREFIX/venv/bin/python" -m virtdeck.tls 2>&1); then
	if printf '%s' "$TLS_OUT" | grep -q '^certificate:'; then
		TLS_ON=1
		FPR=$(printf '%s\n' "$TLS_OUT" | sed -n 's/^fingerprint: *//p')
		step "TLS: $(printf '%s\n' "$TLS_OUT" | head -n 1 | sed 's/; SHA-256.*//')"
	fi
else
	warn "TLS: $TLS_OUT"
	warn "The web UI will fall back to plain HTTP. Install openssl, or set CERTFILE/KEYFILE."
fi

# --------------------------------------------------------------- port check
PORT=${BIND##*:}
if have ss; then
	HOLDER=$(ss -Hltnp "sport = :$PORT" 2>/dev/null | sed -n 's/.*users:((\"\([^\"]*\)\".*/\1/p' | head -n 1)
	if [ -n "$HOLDER" ] && ! ss -Hltnp "sport = :$PORT" 2>/dev/null | grep -q "gunicorn\|virtdeck\|python"; then
		warn "Port $PORT is already in use by '$HOLDER'${HOLDER:+ }$( [ "$HOLDER" = systemd ] && echo '(cockpit.socket also uses 9090)')."
		warn "Re-run with --bind 0.0.0.0:<free-port>, or stop the other service."
	fi
fi

# ------------------------------------------------------------- service unit
step "Installing $INIT service"
case $INIT in
	systemd)
		install -m 644 "$SRC_DIR/init/systemd/virtdeck.service" /etc/systemd/system/virtdeck.service
		install -m 644 "$SRC_DIR/init/systemd/virtdeck-net.service" /etc/systemd/system/virtdeck-net.service
		systemctl daemon-reload || warn "systemctl daemon-reload failed"
		systemctl enable virtdeck-net.service >/dev/null 2>&1 || warn "could not enable virtdeck-net.service"
		systemctl enable virtdeck.service >/dev/null 2>&1 || warn "could not enable virtdeck.service"
		systemctl restart virtdeck.service || warn "could not start virtdeck.service (see: journalctl -u virtdeck)" ;;
	openrc)
		install -m 755 "$SRC_DIR/init/openrc/virtdeck" /etc/init.d/virtdeck
		rc-update add virtdeck default >/dev/null
		rc-service virtdeck restart >/dev/null 2>&1 || rc-service virtdeck start ;;
	runit)
		mkdir -p "$SVROOT/virtdeck/log"
		install -m 755 "$SRC_DIR/init/runit/run" "$SVROOT/virtdeck/run"
		install -m 755 "$SRC_DIR/init/runit/log/run" "$SVROOT/virtdeck/log/run"
		for live in /var/service /run/runit/service; do
			[ -d "$live" ] && { [ -e "$live/virtdeck" ] || ln -s "$SVROOT/virtdeck" "$live/virtdeck"; break; }
		done
		sleep 2; sv restart virtdeck >/dev/null 2>&1 || true ;;
	s6)
		mkdir -p /etc/s6/sv/virtdeck
		install -m 755 "$SRC_DIR/init/s6/virtdeck/run" /etc/s6/sv/virtdeck/run
		install -m 644 "$SRC_DIR/init/s6/virtdeck/type" /etc/s6/sv/virtdeck/type
		touch /etc/s6/adminsv/default/contents.d/virtdeck
		s6-db-reload >/dev/null 2>&1 || warn "s6-db-reload failed; run it manually"
		s6-rc -u change virtdeck ;;
	dinit)
		install -m 644 "$SRC_DIR/init/dinit/virtdeck" /etc/dinit.d/virtdeck
		dinitctl enable virtdeck >/dev/null 2>&1 || dinitctl restart virtdeck ;;
esac

# ------------------------------------------------- host network boot apply
step "Installing host-network boot hook ($INIT)"
case $INIT in
	systemd) : ;;  # virtdeck-net.service, installed above
	openrc)
		install -m 755 "$SRC_DIR/init/openrc/virtdeck-net" /etc/init.d/virtdeck-net
		rc-update add virtdeck-net default >/dev/null ;;
	runit)
		if [ -d /etc/runit/core-services ]; then
			install -m 644 "$SRC_DIR/init/runit-net/core-service.sh" /etc/runit/core-services/99-virtdeck-net.sh
		else
			mkdir -p "$SVROOT/virtdeck-net"
			install -m 755 "$SRC_DIR/init/runit-net/run" "$SVROOT/virtdeck-net/run"
			for live in /var/service /run/runit/service; do
				[ -d "$live" ] && { [ -e "$live/virtdeck-net" ] || ln -s "$SVROOT/virtdeck-net" "$live/virtdeck-net"; break; }
			done
		fi ;;
	s6)
		mkdir -p /etc/s6/sv/virtdeck-net
		install -m 644 "$SRC_DIR/init/s6/virtdeck-net/type" /etc/s6/sv/virtdeck-net/type
		install -m 644 "$SRC_DIR/init/s6/virtdeck-net/up" /etc/s6/sv/virtdeck-net/up
		touch /etc/s6/adminsv/default/contents.d/virtdeck-net
		s6-db-reload >/dev/null 2>&1 || true ;;
	dinit)
		install -m 644 "$SRC_DIR/init/dinit/virtdeck-net" /etc/dinit.d/virtdeck-net
		[ -f /etc/dinit.d/libvirtd ] && echo "before          = libvirtd" >> /etc/dinit.d/virtdeck-net
		dinitctl enable virtdeck-net >/dev/null 2>&1 || true ;;
esac

# ---------------------------------------------------------------- firewall
case $BIND in 127.*|localhost:*|\[::1\]:*) DO_FW=0 ;; esac
if [ $DO_FW -eq 1 ]; then
	if have firewall-cmd && firewall-cmd --state >/dev/null 2>&1; then
		step "Opening port $PORT/tcp in firewalld"
		firewall-cmd --quiet --permanent --add-port="$PORT/tcp" && firewall-cmd --quiet --reload || warn "firewalld: could not open $PORT/tcp"
	elif have ufw && ufw status 2>/dev/null | grep -q "Status: active"; then
		step "Opening port $PORT/tcp in ufw"
		ufw allow "$PORT/tcp" >/dev/null || warn "ufw: could not open $PORT/tcp"
	fi
fi

# ------------------------------------------------------------ access check
if have runuser && [ $i -lt 30 ]; then
	if runuser -u virtdeck -- "$PREFIX/venv/bin/python" -c 'import libvirt,sys; libvirt.registerErrorHandler(lambda *a: None, None); libvirt.open("qemu:///system").getHostname()' 2>/dev/null; then
		step "Verified: the virtdeck account can manage libvirt"
	else
		warn "The virtdeck account can't connect to qemu:///system yet."
		if [ "$INIT" = systemd ]; then warn "Check that polkit is running: systemctl status polkit"
		else warn "Restart libvirtd so it picks up the socket permissions, then restart virtdeck."; fi
	fi
fi

# ------------------------------------------------------------------- done
sleep 2
BIND_HOST=${BIND%:*}
case $BIND_HOST in
	""|0.0.0.0|"[::]"|"::") IP=$(ip -4 route get 1.1.1.1 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p') ;;
	*) IP=$BIND_HOST ;;   # bound to one address (e.g. 127.0.0.1 behind a proxy): show that
esac
echo
printf '%s✔ VirtDeck v%s is installed.%s\n' "$c_g$c_b" "${VERSION:-?}" "$c_0"
if [ $TLS_ON -eq 1 ]; then
	echo "   URL:      https://${IP:-<server-ip>}:$PORT"
	echo "   TLS:      self-signed — your browser will warn once. Fingerprint to compare:"
	[ -n "$FPR" ] && echo "             $FPR"
else
	echo "   URL:      http://${IP:-<server-ip>}:$PORT"
fi
echo "   User:     admin"
[ "${GEN:-0}" = 1 ] && echo "   Password: $NEWPW   (change with: virtdeck-passwd)"
echo "   Config:   $CONF"
case $INIT in
	systemd) echo "   Logs:     journalctl -u virtdeck   (systemctl restart virtdeck)";;
	openrc) echo "   Logs:     /var/log/virtdeck.log   (rc-service virtdeck restart)";;
	runit)  echo "   Logs:     /var/log/virtdeck/current   (sv restart virtdeck)";;
	s6)     echo "   Logs:     s6 catch-all logger   (s6-svc -r /run/service/virtdeck)";;
	dinit)  echo "   Logs:     /var/log/virtdeck.log   (dinitctl restart virtdeck)";;
esac
echo "   Host network: bridges/bonds/VLANs under 'Host network' (changes auto-revert unless confirmed)"
echo "   Tip: use your own certificate with CERTFILE/KEYFILE in the config; renew the"
echo "        self-signed one any time with: $PREFIX/venv/bin/python -m virtdeck.tls --renew"
