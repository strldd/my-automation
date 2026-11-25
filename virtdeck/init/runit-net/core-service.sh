# Sourced by runit stage 1 (Void /etc/runit/core-services): apply VirtDeck host
# network config (bridges/bonds/VLANs) before stage-2 services such as libvirtd start.
if [ -x /opt/virtdeck/venv/bin/python ] && [ -f /etc/virtdeck/network.json ]; then
	msg "Applying VirtDeck host network configuration..."
	/opt/virtdeck/venv/bin/python -m virtdeck.netd --boot || msg_warn "VirtDeck network apply reported errors"
fi
