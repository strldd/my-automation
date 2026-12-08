"""Tests for changing a machine's network interfaces after creation (virtdeck/nics.py).

No libvirt, KVM or network needed: tests/fake_libvirt.py stands in for the bindings and
mimics what QEMU allows on a *running* NIC (verified against QEMU 8.2 / libvirt 10).
Run:  python -m unittest discover -s tests -v
"""
import os
import sys
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import fake_libvirt as fake  # noqa: E402  (must come before virtdeck)

from virtdeck import nics  # noqa: E402
from virtdeck.common import VirtError  # noqa: E402
from virtdeck.virt import Virt  # noqa: E402

MAC1, MAC2 = "52:54:00:00:00:01", "52:54:00:00:00:02"


def nic(mac, typ="network", source="default", model="virtio", slot=None, extra=""):
    attr = {"network": "network", "bridge": "bridge", "direct": "dev"}[typ]
    mode = " mode='bridge'" if typ == "direct" else ""
    addr = (f"<address type='pci' domain='0x0000' bus='0x0{slot}' slot='0x00' function='0x0'/>"
            if slot else "")
    return (f"<interface type='{typ}'><mac address='{mac}'/><source {attr}='{source}'{mode}/>"
            f"<model type='{model}'/>{extra}{addr}</interface>")


class Base(unittest.TestCase):
    def setUp(self):
        self.c = fake.reset()
        self.v = Virt("fake:///")

    def vm(self, name="fw", active=True, persistent=True, interfaces=(nic(MAC1, slot=1),)):
        d = fake.Domain(self.c, name, fake.vm_xml(name, extra="".join(interfaces)), active, persistent)
        self.c.domains.append(d)
        return d

    def rows(self, name="fw"):
        return {r["mac"]: r for r in self.v.nics.domain_nics(self.c.lookupByName(name))}

    @staticmethod
    def find(root, mac):
        for el in root.findall("./devices/interface"):
            if el.find("mac").get("address") == mac:
                return el
        return None


class TestNormalize(unittest.TestCase):
    def test_defaults(self):
        n = nics.normalize({"type": "bridge", "source": "br0"})
        self.assertEqual(n, {"type": "bridge", "source": "br0", "model": "virtio", "link": "up"})

    def test_direct_mode_and_queues(self):
        n = nics.normalize({"type": "direct", "source": "enp1s0f0", "mode": "passthrough", "queues": 4}, vcpus=4)
        self.assertEqual((n["mode"], n["queues"]), ("passthrough", 4))

    def test_rejects(self):
        bad = [
            ({"type": "vhostuser", "source": "x"}, "Connection must be"),
            ({"type": "network", "source": ""}, "Pick a virtual network"),
            ({"type": "bridge", "source": "br0; rm -rf /"}, "Invalid name"),
            ({"type": "bridge", "source": "br0", "model": "pcnet"}, "Unknown NIC model"),
            ({"type": "direct", "source": "eno1", "mode": "weird"}, "macvtap mode"),
            ({"type": "bridge", "source": "br0", "mac": "52:54:00:zz:00:01"}, "MAC address must"),
            ({"type": "bridge", "source": "br0", "mac": "01:00:5e:00:00:01"}, "multicast"),
            ({"type": "bridge", "source": "br0", "model": "e1000e", "queues": 2}, "need the virtio"),
        ]
        for spec, msg in bad:
            with self.assertRaises(VirtError) as cm:
                nics.normalize(spec, vcpus=4)
            self.assertIn(msg, str(cm.exception), spec)

    def test_queues_limited_by_vcpus(self):
        with self.assertRaises(VirtError):
            nics.normalize({"type": "bridge", "source": "br0", "queues": 8}, vcpus=4)
        self.assertNotIn("queues", nics.normalize({"type": "bridge", "source": "br0", "queues": 1}, vcpus=4))


class TestXml(unittest.TestCase):
    def test_direct_with_queues_and_link_down(self):
        x = ET.fromstring(nics.nic_xml({"type": "direct", "source": "eno2", "mode": "bridge", "model": "virtio",
                                        "mac": MAC1, "queues": 4, "link": "down"}))
        self.assertEqual(x.get("type"), "direct")
        self.assertEqual(x.find("source").attrib, {"dev": "eno2", "mode": "bridge"})
        self.assertEqual(x.find("driver").attrib, {"name": "vhost", "queues": "4"})
        self.assertEqual(x.find("link").get("state"), "down")

    def test_keep_preserves_pci_slot(self):
        old = ET.fromstring(nic(MAC1, slot=3, extra="<target dev='vnet5'/><alias name='net0'/>"))
        x = ET.fromstring(nics.nic_xml({"type": "network", "source": "default", "model": "e1000e",
                                        "mac": MAC2, "link": "up"}, keep=old))
        self.assertEqual(x.find("address").get("bus"), "0x03")
        self.assertEqual(x.find("alias").get("name"), "net0")
        self.assertEqual(x.find("target").get("dev"), "vnet5")

    def test_parse(self):
        root = ET.fromstring(fake.vm_xml("x", extra=nic(MAC1, "bridge", "br0", extra="<link state='down'/>")
                                         + "<interface type='user'><mac address='52:54:00:00:00:09'/></interface>"))
        a, b = nics.parse_nics(root)
        self.assertEqual((a["type"], a["source"], a["link"], a["editable"]), ("bridge", "br0", "down", True))
        self.assertFalse(b["editable"])  # unsupported types are shown, not edited


class TestAdd(Base):
    def test_hotplug_running_and_saved(self):
        d = self.vm()
        r = self.v.nic_add(d.UUIDString(), {"type": "bridge", "source": "br0"})
        self.assertTrue(r["live"] and r["config"])
        self.assertEqual(r["notes"], [])
        self.assertTrue(r["mac"].startswith("52:54:00:"))
        self.assertIsNotNone(self.find(d.live, r["mac"]))
        self.assertIsNotNone(self.find(d.cfg, r["mac"]))

    def test_no_free_slot_saves_for_next_start(self):
        d = self.vm()
        d.hotplug_slots = 0
        r = self.v.nic_add(d.UUIDString(), {"type": "bridge", "source": "br0"})
        self.assertEqual((r["live"], r["config"]), (False, True))
        self.assertIn("no free PCIe hot-plug slot", r["notes"][0])
        self.assertIsNone(self.find(d.live, r["mac"]))

    def test_stopped_machine_config_only(self):
        d = self.vm(active=False)
        r = self.v.nic_add(d.UUIDString(), {"type": "network", "source": "default"})
        self.assertEqual((r["live"], r["config"]), (False, True))

    def test_scope_live_only(self):
        d = self.vm()
        r = self.v.nic_add(d.UUIDString(), {"type": "bridge", "source": "br0", "scope": "live"})
        self.assertEqual((r["live"], r["config"]), (True, False))
        self.assertIsNone(self.find(d.cfg, r["mac"]))

    def test_mac_must_be_unique_on_host(self):
        self.vm("other", interfaces=(nic(MAC2),))
        d = self.vm()
        with self.assertRaises(VirtError) as cm:
            self.v.nic_add(d.UUIDString(), {"type": "bridge", "source": "br0", "mac": MAC2})
        self.assertIn("already used", str(cm.exception))

    def test_generated_mac_avoids_existing(self):
        taken = {f"52:54:00:00:00:{i:02x}" for i in range(256)}
        for _ in range(50):
            self.assertNotIn(nics.random_mac(taken), taken)


class TestUpdate(Base):
    def test_link_down_is_live(self):
        d = self.vm()
        r = self.v.nic_update(d.UUIDString(), MAC1, {"type": "network", "source": "default", "link": "down"})
        self.assertTrue(r["live"] and r["config"])
        self.assertEqual(self.find(d.live, MAC1).find("link").get("state"), "down")
        self.assertEqual(r["notes"], [])

    def test_switch_network_of_same_type_is_live(self):
        self.c.networks.add("lan")
        d = self.vm()
        r = self.v.nic_update(d.UUIDString(), MAC1, {"type": "network", "source": "lan"})
        self.assertTrue(r["live"])
        self.assertEqual(self.find(d.live, MAC1).find("source").get("network"), "lan")

    def test_network_to_bridge_waits_for_restart(self):
        """Regression: the new source must not be applied live with the old type."""
        d = self.vm()
        r = self.v.nic_update(d.UUIDString(), MAC1, {"type": "bridge", "source": "br0", "link": "down"})
        self.assertTrue(r["config"])
        self.assertEqual(self.find(d.cfg, MAC1).get("type"), "bridge")
        live = self.find(d.live, MAC1)
        self.assertEqual(live.get("type"), "network")                      # still the old type…
        self.assertEqual(live.find("link").get("state"), "down")           # …but the link change went live
        self.assertTrue(any("after the next restart" in n for n in r["notes"]))
        self.assertEqual(self.rows()[MAC1]["pending"], {"type": "bridge", "source": "br0"})

    def test_model_change_is_saved_not_live(self):
        d = self.vm()
        r = self.v.nic_update(d.UUIDString(), MAC1, {"type": "network", "source": "default", "model": "e1000e"})
        self.assertEqual((r["live"], r["config"]), (False, True))
        self.assertEqual(self.find(d.live, MAC1).find("model").get("type"), "virtio")
        self.assertIn("Model can't change while the machine is running", r["notes"][0])

    def test_mac_change_keeps_slot_and_shows_one_row(self):
        d = self.vm()
        r = self.v.nic_update(d.UUIDString(), MAC1, {"type": "network", "source": "default", "mac": MAC2,
                                                      "scope": "config"})
        self.assertTrue(r["config"])
        el = self.find(d.cfg, MAC2)
        self.assertEqual(el.find("address").get("bus"), "0x01")
        rows = self.rows()
        self.assertEqual(list(rows), [MAC1])  # one NIC, not a live-only + a config-only one
        self.assertEqual(rows[MAC1]["pending"], {"mac": MAC2})

    def test_editing_a_renamed_nic_keeps_its_new_mac(self):
        d = self.vm()
        self.v.nic_update(d.UUIDString(), MAC1, {"type": "network", "source": "default", "mac": MAC2, "scope": "config"})
        r = self.v.nic_update(d.UUIDString(), MAC1, {"type": "network", "source": "default", "mac": MAC2, "link": "down"})
        self.assertTrue(r["config"])  # no false "MAC already used"
        self.assertEqual(self.find(d.cfg, MAC2).find("link").get("state"), "down")

    def test_unknown_mac(self):
        d = self.vm(active=False)
        with self.assertRaises(VirtError):
            self.v.nic_update(d.UUIDString(), "52:54:00:ff:ff:ff", {"type": "bridge", "source": "br0"})


class TestRemove(Base):
    def test_remove_live_and_saved(self):
        d = self.vm(interfaces=(nic(MAC1, slot=1), nic(MAC2, "bridge", "br0", slot=2)))
        r = self.v.nic_remove(d.UUIDString(), MAC2, "auto")
        self.assertTrue(r["live"] and r["config"])
        self.assertIsNone(self.find(d.live, MAC2))
        self.assertIsNone(self.find(d.cfg, MAC2))
        self.assertIsNotNone(self.find(d.live, MAC1))

    def test_remove_renamed_nic_removes_its_saved_entry(self):
        d = self.vm()
        self.v.nic_update(d.UUIDString(), MAC1, {"type": "network", "source": "default", "mac": MAC2, "scope": "config"})
        r = self.v.nic_remove(d.UUIDString(), MAC1, "auto")
        self.assertTrue(r["config"])
        self.assertIsNone(self.find(d.cfg, MAC2))
        self.assertIsNone(self.find(d.live, MAC1))

    def test_unknown_mac(self):
        d = self.vm()
        with self.assertRaises(VirtError):
            self.v.nic_remove(d.UUIDString(), "52:54:00:ff:ff:ff", "auto")


class TestNewMachinesGetSpareSlots(unittest.TestCase):
    def test_create_domain_adds_ports_after_define(self):
        src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "virtdeck", "virt.py")).read()
        self.assertIn("index='0' model='pcie-root'", src)
        self.assertIn("self.nics._add_spare_ports(d)", src)
        self.assertNotIn("<controller type='pci' model='pcie-root-port'/>", src)


if __name__ == "__main__":
    unittest.main()
