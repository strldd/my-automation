#!/bin/sh
# Removes VirtDeck. Leaves libvirt, your VMs, disks, networks and pools untouched.
#   ./uninstall.sh          keep /etc/virtdeck
#   ./uninstall.sh --purge  also remove config and the virtdeck user
set -u
[ "$(id -u)" -eq 0 ] || { echo "Run as root" >&2; exit 1; }
PURGE=0; [ "${1:-}" = --purge ] && PURGE=1
have() { command -v "$1" >/dev/null 2>&1; }

if [ -f /etc/systemd/system/virtdeck.service ] || [ -f /etc/systemd/system/virtdeck-net.service ]; then
	systemctl disable --now virtdeck.service virtdeck-net.service 2>/dev/null
	for u in $(systemctl list-units --plain --no-legend 'virtdeck-dhcp-*' 2>/dev/null | awk '{print $1}'); do
		systemctl stop "$u" 2>/dev/null   # DHCP clients VirtDeck started for its bridges
	done
	rm -f /etc/systemd/system/virtdeck.service /etc/systemd/system/virtdeck-net.service
	systemctl daemon-reload 2>/dev/null
fi
rm -f /etc/polkit-1/rules.d/50-virtdeck.rules
# hand interfaces back to NetworkManager / systemd-networkd
if [ -f /etc/NetworkManager/conf.d/90-virtdeck.conf ]; then
	rm -f /etc/NetworkManager/conf.d/90-virtdeck.conf
	have nmcli && nmcli general reload conf 2>/dev/null
fi
if [ -f /etc/systemd/network/00-virtdeck-unmanaged.network ]; then
	rm -f /etc/systemd/network/00-virtdeck-unmanaged.network
	have networkctl && networkctl reload 2>/dev/null
fi
if [ -x /etc/init.d/virtdeck ]; then
	rc-service virtdeck stop 2>/dev/null; rc-update del virtdeck default 2>/dev/null; rm -f /etc/init.d/virtdeck
fi
for live in /var/service /run/runit/service; do
	[ -e "$live/virtdeck" ] && { SVDIR=$live sv stop virtdeck 2>/dev/null; rm -f "$live/virtdeck"; }
done
rm -rf /etc/sv/virtdeck /etc/runit/sv/virtdeck
if [ -d /etc/s6/sv/virtdeck ]; then
	s6-rc -d change virtdeck 2>/dev/null
	rm -rf /etc/s6/sv/virtdeck /etc/s6/adminsv/default/contents.d/virtdeck
	have s6-db-reload && s6-db-reload
fi
if [ -f /etc/dinit.d/virtdeck ]; then
	dinitctl disable virtdeck 2>/dev/null; dinitctl stop virtdeck 2>/dev/null; rm -f /etc/dinit.d/virtdeck
fi

# host-network boot hook (live interfaces are left as they are)
if [ -x /etc/init.d/virtdeck-net ]; then rc-update del virtdeck-net default 2>/dev/null; rm -f /etc/init.d/virtdeck-net; fi
rm -f /etc/runit/core-services/99-virtdeck-net.sh
for live in /var/service /run/runit/service; do [ -e "$live/virtdeck-net" ] && rm -f "$live/virtdeck-net"; done
rm -rf /etc/sv/virtdeck-net /etc/runit/sv/virtdeck-net
if [ -d /etc/s6/sv/virtdeck-net ]; then rm -rf /etc/s6/sv/virtdeck-net /etc/s6/adminsv/default/contents.d/virtdeck-net; have s6-db-reload && s6-db-reload; fi
[ -f /etc/dinit.d/virtdeck-net ] && { dinitctl disable virtdeck-net 2>/dev/null; rm -f /etc/dinit.d/virtdeck-net; }
if [ -f /etc/dhcpcd.conf ] && grep -q "BEGIN virtdeck" /etc/dhcpcd.conf; then
	sed -i '/# BEGIN virtdeck/,/# END virtdeck/d' /etc/dhcpcd.conf
fi
[ -s /etc/virtdeck/network.json ] && echo "Note: bridges/bonds/VLANs created by VirtDeck stay up until reboot; they will no longer be re-created at boot. Export them first (Host network → Export) if you want to keep them."

rm -rf /opt/virtdeck /usr/local/bin/virtdeck-passwd /etc/modules-load.d/virtdeck.conf
if [ $PURGE -eq 1 ]; then
	rm -rf /etc/virtdeck /var/log/virtdeck /var/log/virtdeck.log /var/lib/virtdeck
	if have deluser; then deluser virtdeck 2>/dev/null; else userdel virtdeck 2>/dev/null; fi
	[ -f /etc/libvirt/libvirtd.conf.virtdeck.bak ] && echo "Original libvirtd.conf saved at /etc/libvirt/libvirtd.conf.virtdeck.bak (not restored automatically)."
fi
echo "VirtDeck removed. Virtual machines and libvirt were left alone."
