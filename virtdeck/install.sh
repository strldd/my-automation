#!/bin/sh
# VirtDeck installer for non-systemd distros: Alpine (OpenRC), Void (runit),
# Artix (OpenRC / runit / s6 / dinit).
#
#   sudo ./install.sh                 # interactive
#   VIRTDECK_PASSWORD=secret ./install.sh --yes
#
# Options:
#   --yes            non-interactive (random password printed if none given)
#   --no-packages    skip installing distro packages
#   --no-libvirt-cfg don't touch /etc/libvirt/libvirtd.conf
#   --bind ADDR:PORT listen address (default 0.0.0.0:8080)
set -eu

PREFIX=/opt/virtdeck
CONF_DIR=/etc/virtdeck
CONF=$CONF_DIR/virtdeck.conf
SRC_DIR=$(cd "$(dirname "$0")" && pwd)
YES=0; DO_PKGS=1; DO_LVCFG=1; BIND=0.0.0.0:8080

while [ $# -gt 0 ]; do
	case $1 in
		--yes|-y) YES=1 ;;
		--no-packages) DO_PKGS=0 ;;
		--no-libvirt-cfg) DO_LVCFG=0 ;;
		--bind) shift; BIND=$1 ;;
		-h|--help) sed -n '2,14p' "$0"; exit 0 ;;
		*) echo "Unknown option: $1" >&2; exit 2 ;;
	esac
	shift
done

c_b=$(printf '\033[1m'); c_g=$(printf '\033[32m'); c_y=$(printf '\033[33m'); c_r=$(printf '\033[31m'); c_0=$(printf '\033[0m')
step() { printf '%s==>%s %s%s%s\n' "$c_g" "$c_0" "$c_b" "$*" "$c_0"; }
warn() { printf '%s!!%s  %s\n' "$c_y" "$c_0" "$*" >&2; }
die()  { printf '%sxx%s  %s\n' "$c_r" "$c_0" "$*" >&2; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }

[ "$(id -u)" -eq 0 ] || die "Run as root (sudo/doas ./install.sh)"
[ -f "$SRC_DIR/virtdeck/app.py" ] || die "Run from the extracted virtdeck directory"

# ------------------------------------------------------------------ detect
. /etc/os-release 2>/dev/null || true
DISTRO=${ID:-unknown}
case "$DISTRO" in
	alpine|void|artix) ;;
	*) case "${ID_LIKE:-}" in
		*alpine*) DISTRO=alpine ;;
		*arch*) [ -d /etc/runit ] || [ -d /etc/s6 ] || [ -d /etc/dinit.d ] || have openrc && DISTRO=artix ;;
	   esac ;;
esac

INIT=unknown
if have openrc || [ -x /sbin/openrc-run ]; then INIT=openrc
elif [ -d /run/runit ] || [ -d /etc/runit/runsvdir ] || [ -d /var/service ]; then INIT=runit
elif have s6-rc && [ -d /etc/s6 ]; then INIT=s6
elif have dinitctl; then INIT=dinit
fi
# Artix: trust the running PID 1 over installed tools
if [ "$DISTRO" = artix ] && [ -r /proc/1/comm ]; then
	case $(cat /proc/1/comm) in
		runit) INIT=runit ;; s6-svscan) INIT=s6 ;; dinit) INIT=dinit ;; openrc-init|init) have openrc && INIT=openrc ;;
	esac
fi
if [ "$INIT" = runit ] && [ -z "${SVDIR:-}" ]; then
	for d in /var/service /run/runit/service; do [ -d "$d" ] && { export SVDIR=$d; break; }; done
fi
SVROOT=/etc/sv; [ "$DISTRO" = artix ] && SVROOT=/etc/runit/sv
step "Detected distro: $DISTRO, init: $INIT"
[ "$INIT" = unknown ] && die "Could not detect OpenRC/runit/s6/dinit"
[ -e /dev/kvm ] || warn "/dev/kvm not present — enable VT-x/AMD-V in firmware. VMs will run in slow TCG emulation."

# ---------------------------------------------------------------- packages
pkg_install() {
	# try everything at once, fall back to one-by-one so a renamed package doesn't abort
	case $DISTRO in
		alpine) apk add --no-cache "$@" >/dev/null 2>&1 && return 0
			for p in "$@"; do apk add --no-cache "$p" >/dev/null 2>&1 || warn "apk: could not install $p"; done ;;
		void) xbps-install -Sy "$@" >/dev/null 2>&1 && return 0
			for p in "$@"; do xbps-install -y "$p" >/dev/null 2>&1 || warn "xbps: could not install $p"; done ;;
		artix) pacman -Sy --needed --noconfirm "$@" >/dev/null 2>&1 && return 0
			for p in "$@"; do pacman -S --needed --noconfirm "$p" >/dev/null 2>&1 || warn "pacman: could not install $p"; done ;;
	esac
}

ARCH=$(uname -m)
if [ $DO_PKGS -eq 1 ]; then
	step "Installing packages (this can take a minute)"
	case $DISTRO in
		alpine)
			grep -Eq '^[^#].*/community' /etc/apk/repositories || warn "Enable the 'community' repo in /etc/apk/repositories"
			QEMU_SYS=qemu-system-$ARCH; [ "$ARCH" = aarch64 ] && QEMU_SYS=qemu-system-aarch64
			pkg_install python3 py3-pip py3-libvirt libvirt-daemon libvirt-qemu libvirt-client \
				qemu-img "$QEMU_SYS" qemu-hw-display-virtio-vga qemu-hw-display-virtio-gpu \
				qemu-hw-usb-host qemu-chardev-spice ovmf dnsmasq iptables ip6tables ebtables dbus iproute2
			;;
		void)
			pkg_install python3 libvirt-python3 libvirt qemu qemu-img edk2-ovmf dnsmasq iptables dbus iproute2
			have qemu-system-x86_64 || have qemu-system-aarch64 || pkg_install qemu-system-amd64
			;;
		artix)
			pkg_install python libvirt-python libvirt qemu-base edk2-ovmf dnsmasq nftables dmidecode iproute2 \
				"libvirt-$INIT"
			pkg_install dbus "dbus-$INIT"
			;;
		*) warn "Unknown distro '$DISTRO' — skipping packages. Install libvirt, qemu and python3-libvirt yourself." ;;
	esac
fi

PY=$(command -v python3 || true)
[ -n "$PY" ] || die "python3 not found"
"$PY" -c 'import libvirt' 2>/dev/null || die "Python libvirt bindings missing (py3-libvirt / libvirt-python3 / libvirt-python)"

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

# ---------------------------------------------------------- libvirtd config
set_lv() { # key value file
	f=$3
	if grep -Eq "^[#[:space:]]*$1[[:space:]]*=" "$f"; then
		sed -i -E "s|^[#[:space:]]*$1[[:space:]]*=.*|$1 = $2|" "$f"
	else
		echo "$1 = $2" >> "$f"
	fi
}
if [ $DO_LVCFG -eq 1 ]; then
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
step "Enabling libvirt services"
svc_enable dbus virtlogd virtlockd libvirtd

# wait for the socket
i=0; while [ $i -lt 20 ] && ! [ -S /run/libvirt/libvirt-sock ] && ! [ -S /var/run/libvirt/libvirt-sock ]; do sleep 1; i=$((i+1)); done
[ $i -lt 20 ] || warn "libvirtd socket did not appear — check that libvirtd is running"

# -------------------------------------------------- default network & pool
if have virsh && [ $i -lt 20 ]; then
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
if [ ! -f "$CONF" ]; then
	sed "s|^BIND=.*|BIND=$BIND|" "$SRC_DIR/virtdeck.conf.example" > "$CONF"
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

# ------------------------------------------------------------- service unit
step "Installing $INIT service"
case $INIT in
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

# ------------------------------------------------------------------- done
sleep 2
PORT=${BIND##*:}
IP=$(ip -4 route get 1.1.1.1 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p')
echo
printf '%s✔ VirtDeck is installed.%s\n' "$c_g$c_b" "$c_0"
echo "   URL:      http://${IP:-<server-ip>}:$PORT"
echo "   User:     admin"
[ "${GEN:-0}" = 1 ] && echo "   Password: $NEWPW   (change with: virtdeck-passwd)"
echo "   Config:   $CONF"
case $INIT in
	openrc) echo "   Logs:     /var/log/virtdeck.log   (rc-service virtdeck restart)";;
	runit)  echo "   Logs:     /var/log/virtdeck/current   (sv restart virtdeck)";;
	s6)     echo "   Logs:     s6 catch-all logger   (s6-svc -r /run/service/virtdeck)";;
	dinit)  echo "   Logs:     /var/log/virtdeck.log   (dinitctl restart virtdeck)";;
esac
echo "   Host network: bridges/bonds/VLANs under 'Host network' (changes auto-revert unless confirmed)"
echo "   Tip: put it behind TLS (CERTFILE/KEYFILE in the config, or a reverse proxy)."
