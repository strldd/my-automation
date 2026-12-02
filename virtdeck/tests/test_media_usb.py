"""Offline tests for flexible ISO ejecting and USB sharing.

    python -m unittest discover -s tests -v

No libvirt, KVM or network needed: tests/fake_libvirt.py stands in for the bindings.
"""
import os
import sys
import tempfile
import time
import types
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fake_libvirt as fake  # noqa: E402  (must come before virtdeck: it installs the fake `libvirt`)

from virtdeck import power, usb  # noqa: E402
from virtdeck.common import VirtError, resolve_scope  # noqa: E402
from virtdeck.virt import Virt  # noqa: E402

KB_VID, KB_PID = 0x046D, 0xC31C      # a keyboard
STICK_VID, STICK_PID = 0x0951, 0x1666  # two identical flash drives
HUB_VID, HUB_PID = 0x05E3, 0x0610


def hostdevs(dom, live=True):
    root = dom.live if live else dom.cfg
    return root.findall("./devices/hostdev[@type='usb']")


def cd_sources(dom, live=True):
    root = dom.live if live else dom.cfg
    out = {}
    for d in root.findall("./devices/disk[@device='cdrom']"):
        s = d.find("source")
        out[d.find("target").get("dev")] = s.get("file") if s is not None else None
    return out


class Base(unittest.TestCase):
    def setUp(self):
        self.c = fake.reset()
        self.v = Virt("fake:///")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def iso(self, name):
        p = os.path.join(self.tmp.name, name)
        with open(p, "wb") as f:
            f.write(b"x")
        return p

    def vm(self, name, isos=(), active=True, persistent=True, locked=(), **kw):
        d = fake.Domain(self.c, name, fake.vm_xml(name, isos=isos, **kw), active, persistent, locked)
        self.c.domains.append(d)
        return d


# =========================================================== scope resolution
class ScopeTests(unittest.TestCase):
    def test_auto(self):
        self.assertEqual(resolve_scope("auto", True, True), (True, True))
        self.assertEqual(resolve_scope("auto", False, True), (False, True))
        self.assertEqual(resolve_scope(None, True, False), (True, False))

    def test_explicit(self):
        self.assertEqual(resolve_scope("live", True, True), (True, False))
        self.assertEqual(resolve_scope("config", True, True), (False, True))

    def test_errors(self):
        with self.assertRaises(VirtError):
            resolve_scope("live", False, True)      # not running
        with self.assertRaises(VirtError):
            resolve_scope("config", True, False)    # transient
        with self.assertRaises(VirtError):
            resolve_scope("bogus", True, True)
        with self.assertRaises(VirtError):
            resolve_scope("auto", False, False)


# ============================================================== ISO ejecting
class EjectTests(Base):
    def test_eject_now_and_after_restart(self):
        a = self.iso("a.iso")
        d = self.vm("m", isos=[("sdb", a)])
        r = self.v.change_media("m", "sdb", None)
        self.assertEqual((r["live"], r["config"]), (True, True))
        self.assertEqual(cd_sources(d, True), {"sdb": None})
        self.assertEqual(cd_sources(d, False), {"sdb": None})

    def test_eject_live_only_config_keeps_disc(self):
        a = self.iso("a.iso")
        d = self.vm("m", isos=[("sdb", a)])
        self.v.change_media("m", "sdb", None, scope="live")
        self.assertEqual(cd_sources(d, True), {"sdb": None})
        self.assertEqual(cd_sources(d, False), {"sdb": a})  # comes back after a restart
        # …and the UI is told about the difference
        disk = [x for x in self.v.domain("m")["disks"] if x["device"] == "cdrom"][0]
        self.assertIsNone(disk["source"])
        self.assertEqual(disk["config_source"], a)

    def test_eject_config_only_live_keeps_disc(self):
        a = self.iso("a.iso")
        d = self.vm("m", isos=[("sdb", a)])
        self.v.change_media("m", "sdb", None, scope="config")
        self.assertEqual(cd_sources(d, True), {"sdb": a})
        self.assertEqual(cd_sources(d, False), {"sdb": None})

    def test_stopped_machine_only_touches_config(self):
        a = self.iso("a.iso")
        d = self.vm("m", isos=[("sdb", a)], active=False)
        r = self.v.change_media("m", "sdb", None)
        self.assertEqual((r["live"], r["config"]), (False, True))
        self.assertEqual(cd_sources(d, False), {"sdb": None})
        with self.assertRaises(VirtError):
            self.v.change_media("m", "sdb", None, scope="live")

    def test_transient_machine_only_touches_live(self):
        a = self.iso("a.iso")
        d = self.vm("t", isos=[("sdb", a)], persistent=False)
        r = self.v.change_media("t", "sdb", None)
        self.assertEqual((r["live"], r["config"]), (True, False))
        self.assertEqual(cd_sources(d, True), {"sdb": None})

    def test_locked_tray_needs_force(self):
        a = self.iso("a.iso")
        d = self.vm("m", isos=[("sdb", a)], locked=["sdb"])
        with self.assertRaises(VirtError) as cm:
            self.v.change_media("m", "sdb", None)
        self.assertEqual(cm.exception.code, "tray_locked")
        self.assertEqual(cd_sources(d, True), {"sdb": a})        # nothing half-done
        self.assertEqual(cd_sources(d, False), {"sdb": a})
        self.v.change_media("m", "sdb", None, force=True)
        self.assertEqual(cd_sources(d, True), {"sdb": None})

    def test_locked_tray_not_flagged_for_config_only(self):
        a = self.iso("a.iso")
        d = self.vm("m", isos=[("sdb", a)], locked=["sdb"])
        self.v.change_media("m", "sdb", None, scope="config")     # the lock is irrelevant to the saved config
        self.assertEqual(cd_sources(d, False), {"sdb": None})

    def test_insert_replaces_and_validates(self):
        a, b = self.iso("a.iso"), self.iso("b.iso")
        d = self.vm("m", isos=[("sdb", a)])
        self.v.change_media("m", "sdb", b)
        self.assertEqual(cd_sources(d, True), {"sdb": b})
        self.assertEqual(cd_sources(d, False), {"sdb": b})
        with self.assertRaises(VirtError):
            self.v.change_media("m", "sdb", os.path.join(self.tmp.name, "missing.iso"))
        with self.assertRaises(VirtError):
            self.v.change_media("m", "sdz", None)                 # no such drive

    def test_eject_all_reports_per_drive(self):
        a, b = self.iso("a.iso"), self.iso("b.iso")
        d = self.vm("m", isos=[("sda", a), ("sdb", b), ("sdc", None)], locked=["sdb"])
        r = self.v.eject_all("m")
        self.assertEqual((r["ejected"], r["failed"]), (1, 1))     # empty sdc is skipped, sdb is locked
        bad = [x for x in r["results"] if not x["ok"]][0]
        self.assertEqual((bad["target"], bad["code"]), ("sdb", "tray_locked"))
        r = self.v.eject_all("m", force=True)
        self.assertEqual((r["ejected"], r["failed"]), (1, 0))
        self.assertEqual(cd_sources(d, True), {"sda": None, "sdb": None, "sdc": None})
        self.assertEqual(self.v.eject_all("m")["results"], [])    # idempotent

    def test_eject_iso_everywhere_only_touches_matching_slot(self):
        x, y = self.iso("x.iso"), self.iso("y.iso")
        a = self.vm("a", isos=[("sdb", x)])
        b = self.vm("b", isos=[("sdb", x)])
        b.cfg.find(".//disk[@device='cdrom']/source").set("file", y)   # b: X live, Y saved
        c = self.vm("c", isos=[("sdb", y)])
        r = self.v.eject_iso_everywhere(x)
        self.assertEqual((r["ejected"], r["failed"]), (2, 0))
        self.assertEqual((cd_sources(a, True), cd_sources(a, False)), ({"sdb": None}, {"sdb": None}))
        self.assertEqual(cd_sources(b, True), {"sdb": None})
        self.assertEqual(cd_sources(b, False), {"sdb": y})        # untouched: it didn't hold X
        self.assertEqual(cd_sources(c, True), {"sdb": y})
        self.assertEqual(self.v.eject_iso_everywhere(x)["results"], [])

    def test_iso_users_index(self):
        x = self.iso("x.iso")
        self.vm("a", isos=[("sdb", x)])
        self.vm("off", isos=[("sdb", x)], active=False)
        names = sorted(u["name"] for u in self.v.iso_users(x))
        self.assertEqual(names, ["a", "off"])
        self.assertEqual(self.v.iso_users(x + ".nope"), [])


# ============================================================== auto-eject
class AutoEjectTests(Base):
    def flag(self, d, on=True):
        power.write_settings(d, {**power.read_settings(d), "auto_eject": on})

    def test_setting_roundtrip(self):
        d = self.vm("m")
        self.assertFalse(power.read_settings(d)["auto_eject"])
        self.v.set_settings("m", {"auto_eject": True})
        self.assertTrue(power.read_settings(d)["auto_eject"])
        self.assertEqual(power.read_settings(d)["power_timeout"], 90)   # other settings preserved

    def test_reboot_ejects_once_and_clears_flag(self):
        a = self.iso("a.iso")
        d = self.vm("m", isos=[("sdb", a)], locked=["sdb"])      # installers lock the tray
        self.flag(d)
        self.v._auto_eject(d.uuid, "reboot")
        self.assertEqual(cd_sources(d, True), {"sdb": None})
        self.assertEqual(cd_sources(d, False), {"sdb": None})
        self.assertFalse(power.read_settings(d)["auto_eject"])   # one-shot
        # a later insert survives the next reboot
        self.v.change_media("m", "sdb", a)
        self.v._auto_eject(d.uuid, "reboot")
        self.assertEqual(cd_sources(d, True), {"sdb": a})

    def test_flag_off_does_nothing(self):
        a = self.iso("a.iso")
        d = self.vm("m", isos=[("sdb", a)])
        self.v._auto_eject(d.uuid, "reboot")
        self.assertEqual(cd_sources(d, True), {"sdb": a})

    def test_early_boot_reset_is_ignored(self):
        a = self.iso("a.iso")
        d = self.vm("m", isos=[("sdb", a)])
        self.flag(d)
        self.v._started[d.uuid] = time.time() - 2
        self.v._auto_eject(d.uuid, "reboot")
        self.assertEqual(cd_sources(d, True), {"sdb": a})
        self.assertTrue(power.read_settings(d)["auto_eject"])    # still armed
        self.v._started[d.uuid] = time.time() - 60
        self.v._auto_eject(d.uuid, "reboot")
        self.assertEqual(cd_sources(d, True), {"sdb": None})

    def test_poweroff_ejects_saved_config(self):
        a = self.iso("a.iso")
        d = self.vm("m", isos=[("sdb", a)])
        self.flag(d)
        d.live = None                                            # the guest has stopped
        self.v._auto_eject(d.uuid, "stopped")
        self.assertEqual(cd_sources(d, False), {"sdb": None})
        self.assertFalse(power.read_settings(d)["auto_eject"])

    def test_events_are_wired_to_the_hook(self):
        a = self.iso("a.iso")
        d = self.vm("m", isos=[("sdb", a)])
        self.flag(d)
        _ = self.v.conn  # connect → registers callbacks
        self.c.fire(fake.consts["VIR_DOMAIN_EVENT_ID_REBOOT"], d)
        for _i in range(100):                                    # runs on a worker thread
            if cd_sources(d, True) == {"sdb": None}:
                break
            time.sleep(0.02)
        self.assertEqual(cd_sources(d, True), {"sdb": None})


# ================================================================== USB: parsing
class UsbParseTests(unittest.TestCase):
    def test_parse_nodedev(self):
        n = fake.usb_nodedev(1, 6, KB_VID, KB_PID, "Logitech, Inc.", "Keyboard K120")
        d = usb.parse_nodedev(n.XMLDesc())
        self.assertEqual((d["id"], d["bus"], d["device"], d["port"]), ("046d:c31c", 1, 6, "1-6"))
        self.assertEqual(d["label"], "Logitech, Inc. Keyboard K120")
        self.assertFalse(d["hub"])

    def test_root_hub_and_hub_detection(self):
        root = usb.parse_nodedev(fake.usb_nodedev(1, 1, 0x1D6B, 2, "Linux Foundation", "2.0 root hub").XMLDesc())
        self.assertTrue(root["root_hub"] and root["hub"])
        h = usb.parse_nodedev(fake.usb_nodedev(1, 2, HUB_VID, HUB_PID, "Genesys", "USB2.0 Hub").XMLDesc())
        self.assertTrue(h["hub"] and not h["root_hub"])
        # "Hub" inside another word is not a hub
        self.assertFalse(usb.parse_nodedev(fake.usb_nodedev(1, 3, 1, 2, "", "Hubsan Drone").XMLDesc())["hub"])

    def test_nameless_device_has_a_label(self):
        d = usb.parse_nodedev(fake.usb_nodedev(2, 3, 0x1234, 0x5678).XMLDesc())
        self.assertEqual(d["label"], "USB device")

    def test_garbage_is_ignored(self):
        self.assertIsNone(usb.parse_nodedev("<not xml"))
        self.assertIsNone(usb.parse_nodedev("<device><capability type='pci'/></device>"))

    def test_norm_id(self):
        for raw in ("046D", "0x046d", "46d", 0x46D):
            self.assertEqual(usb.norm_id(raw), "0x046d")
        for bad in ("", "xyz", "12345", None, -1, "0x"):
            with self.assertRaises(VirtError):
                usb.norm_id(bad)

    def test_hostdev_xml_is_wellformed_and_escaped_by_construction(self):
        x = ET.fromstring(usb.hostdev_xml("0x046d", "0xc31c", 1, 6, True))
        self.assertEqual(x.find("source").get("startupPolicy"), "optional")
        self.assertEqual(x.find("source/address").get("device"), "6")
        self.assertIsNone(ET.fromstring(usb.hostdev_xml("0x046d", "0xc31c")).find("source/address"))

    def test_same_device_and_pick(self):
        live = {"vendor": "0x0951", "product": "0x1666", "bus": 1, "device": 7}
        cfg = {"vendor": "0x0951", "product": "0x1666", "bus": None, "device": None}
        self.assertTrue(usb.same_device(live, "0x0951", "0x1666", 1, 7))
        self.assertFalse(usb.same_device(live, "0x0951", "0x1666", 1, 8))   # look-alike on another port
        self.assertTrue(usb.same_device(live, "0x0951", "0x1666", None, None))
        self.assertTrue(usb.same_device(cfg, "0x0951", "0x1666", 1, 8))     # saved config matches any
        self.assertFalse(usb.same_device(cfg, "0x046d", "0xc31c", None, None))
        # a pinned request must never pick a look-alike
        self.assertIsNone(usb.pick([live], "0x0951", "0x1666", 1, 8))
        self.assertIs(usb.pick([live, cfg], "0x0951", "0x1666", 1, 8), cfg)
        self.assertIs(usb.pick([live], "0x0951", "0x1666", None, None), live)


# ================================================================ USB: behaviour
class UsbTests(Base):
    def setUp(self):
        super().setUp()
        fake.add_usb(self.c, 1, 1, 0x1D6B, 2, "Linux Foundation", "2.0 root hub")
        fake.add_usb(self.c, 1, 6, KB_VID, KB_PID, "Logitech", "Keyboard K120")
        fake.add_usb(self.c, 1, 2, HUB_VID, HUB_PID, "Genesys", "USB2.0 Hub")

    def test_host_list_hides_root_hubs_and_flags_hubs(self):
        r = self.v.usb_devices()
        self.assertTrue(r["supported"])
        self.assertEqual([d["id"] for d in r["devices"]], ["05e3:0610", "046d:c31c"])  # sorted by bus/device
        self.assertTrue(r["devices"][0]["hub"])

    def test_attach_running_persistent_does_both_and_pins_live_only(self):
        d = self.vm("m")
        r = self.v.usb_attach("m", {"vendor": "046d", "product": "C31C", "bus": 1, "device": 6})
        self.assertEqual((r["live"], r["config"]), (True, True))
        live, cfg = hostdevs(d, True)[0], hostdevs(d, False)[0]
        self.assertEqual(live.find("source/address").get("device"), "6")
        self.assertIsNone(cfg.find("source/address"))                      # re-plug safe
        self.assertEqual(cfg.find("source").get("startupPolicy"), "optional")
        # shows as assigned on the host list and on the VM
        dev = [x for x in self.v.usb_devices()["devices"] if x["id"] == "046d:c31c"][0]
        self.assertEqual([(u["name"], u["live"], u["config"]) for u in dev["used_by"]], [("m", True, True)])
        vm_usb = self.v.domain("m")["usb"]
        self.assertEqual(len(vm_usb), 1)
        self.assertEqual((vm_usb[0]["live"], vm_usb[0]["config"], vm_usb[0]["present"], vm_usb[0]["label"]),
                         (True, True, True, "Logitech Keyboard K120"))

    def test_attach_live_only_leaves_config_alone(self):
        d = self.vm("m")
        r = self.v.usb_attach("m", {"vendor": "046d", "product": "c31c", "scope": "live"})
        self.assertEqual((r["live"], r["config"]), (True, False))
        self.assertEqual((len(hostdevs(d, True)), len(hostdevs(d, False))), (1, 0))
        self.assertEqual([(e["live"], e["config"]) for e in self.v.domain("m")["usb"]], [(True, False)])

    def test_attach_to_stopped_machine_saves_config(self):
        d = self.vm("m", active=False)
        r = self.v.usb_attach("m", {"vendor": "046d", "product": "c31c"})
        self.assertEqual((r["live"], r["config"]), (False, True))
        self.assertEqual(len(hostdevs(d, False)), 1)
        e = self.v.domain("m")["usb"][0]
        self.assertEqual((e["live"], e["config"], e["present"]), (False, True, True))

    def test_saved_device_not_plugged_in_is_shown_as_missing(self):
        d = self.vm("m", active=False)
        self.v.usb_attach("m", {"vendor": "dead", "product": "beef"})
        e = self.v.domain("m")["usb"][0]
        self.assertEqual((e["present"], e["id"], e["config"]), (False, "dead:beef", True))

    def test_duplicate_attach_rejected_but_missing_half_is_filled_in(self):
        d = self.vm("m")
        self.v.usb_attach("m", {"vendor": "046d", "product": "c31c", "scope": "live"})
        with self.assertRaisesRegex(VirtError, "already assigned"):
            self.v.usb_attach("m", {"vendor": "046d", "product": "c31c", "scope": "live"})
        r = self.v.usb_attach("m", {"vendor": "046d", "product": "c31c"})   # auto: only saving is missing
        self.assertEqual((r["live"], r["config"]), (False, True))
        self.assertEqual((len(hostdevs(d, True)), len(hostdevs(d, False))), (1, 1))
        self.assertEqual(len(self.v.domain("m")["usb"]), 1)                 # merged into one row

    def test_device_in_use_by_other_running_machine(self):
        a, b = self.vm("a"), self.vm("b")
        self.v.usb_attach("a", {"vendor": "046d", "product": "c31c", "bus": 1, "device": 6})
        with self.assertRaises(VirtError) as cm:
            self.v.usb_attach("b", {"vendor": "046d", "product": "c31c", "bus": 1, "device": 6})
        self.assertEqual(cm.exception.code, "usb_busy")
        self.assertIn("a", str(cm.exception))
        self.assertEqual((len(hostdevs(b, True)), len(hostdevs(b, False))), (0, 0))   # nothing half-done
        # take it over
        r = self.v.usb_attach("b", {"vendor": "046d", "product": "c31c", "bus": 1, "device": 6, "move": True})
        self.assertEqual(r["moved_from"], ["a"])
        self.assertEqual((len(hostdevs(a, True)), len(hostdevs(b, True))), (0, 1))
        self.assertEqual(len(hostdevs(a, False)), 1)                       # a keeps its saved assignment

    def test_stopped_machine_may_hold_it_in_config(self):
        self.vm("off", active=False)
        self.v.usb_attach("off", {"vendor": "046d", "product": "c31c"})
        self.vm("on")
        self.v.usb_attach("on", {"vendor": "046d", "product": "c31c", "bus": 1, "device": 6})  # no conflict
        dev = [x for x in self.v.usb_devices()["devices"] if x["id"] == "046d:c31c"][0]
        self.assertEqual(sorted((u["name"], u["live"]) for u in dev["used_by"]), [("off", False), ("on", True)])

    def test_identical_devices_are_told_apart_by_port(self):
        fake.add_usb(self.c, 1, 7, STICK_VID, STICK_PID, "Kingston", "DataTraveler")
        fake.add_usb(self.c, 1, 8, STICK_VID, STICK_PID, "Kingston", "DataTraveler")
        a, b = self.vm("a"), self.vm("b")
        with self.assertRaisesRegex(VirtError, "Multiple"):                  # ambiguous without a port
            self.v.usb_attach("a", {"vendor": "0951", "product": "1666", "scope": "live"})
        self.v.usb_attach("a", {"vendor": "0951", "product": "1666", "bus": 1, "device": 7, "scope": "live"})
        self.v.usb_attach("b", {"vendor": "0951", "product": "1666", "bus": 1, "device": 8, "scope": "live"})
        devs = {x["device"]: x for x in self.v.usb_devices()["devices"] if x["id"] == "0951:1666"}
        self.assertEqual([u["name"] for u in devs[7]["used_by"]], ["a"])     # not both
        self.assertEqual([u["name"] for u in devs[8]["used_by"]], ["b"])
        # detaching port 8 from b must leave a alone, and a pinned detach never hits the look-alike
        with self.assertRaises(VirtError):
            self.v.usb_detach("a", {"vendor": "0951", "product": "1666", "bus": 1, "device": 8})
        self.assertEqual(len(hostdevs(a, True)), 1)
        self.v.usb_detach("b", {"vendor": "0951", "product": "1666", "bus": 1, "device": 8})
        self.assertEqual((len(hostdevs(a, True)), len(hostdevs(b, True))), (1, 0))

    def test_saved_assignment_skipped_when_identical_devices_would_make_it_ambiguous(self):
        fake.add_usb(self.c, 1, 7, STICK_VID, STICK_PID, "Kingston", "DataTraveler")
        fake.add_usb(self.c, 1, 8, STICK_VID, STICK_PID, "Kingston", "DataTraveler")
        run, off = self.vm("run"), self.vm("off", active=False)
        r = self.v.usb_attach("run", {"vendor": "0951", "product": "1666", "bus": 1, "device": 8})   # scope auto
        self.assertEqual((r["live"], r["config"]), (True, False))
        self.assertIn("2 identical devices", r["config_skipped"])
        self.assertEqual((len(hostdevs(run, True)), len(hostdevs(run, False))), (1, 0))   # no start-time trap
        with self.assertRaisesRegex(VirtError, "2 identical devices"):                      # nothing live to fall back on
            self.v.usb_attach("off", {"vendor": "0951", "product": "1666"})
        self.assertEqual(len(hostdevs(off, False)), 0)
        # a unique device is saved as usual and reports nothing skipped
        self.assertIsNone(self.v.usb_attach("run", {"vendor": "046d", "product": "c31c"})["config_skipped"])

    def test_detach_removes_live_and_saved(self):
        d = self.vm("m")
        self.v.usb_attach("m", {"vendor": "046d", "product": "c31c", "bus": 1, "device": 6})
        r = self.v.usb_detach("m", {"vendor": "046d", "product": "c31c"})
        self.assertEqual((r["live"], r["config"]), (True, True))
        self.assertEqual((len(hostdevs(d, True)), len(hostdevs(d, False))), (0, 0))
        with self.assertRaisesRegex(VirtError, "isn't assigned"):
            self.v.usb_detach("m", {"vendor": "046d", "product": "c31c"})

    def test_detach_live_only_keeps_saved(self):
        d = self.vm("m")
        self.v.usb_attach("m", {"vendor": "046d", "product": "c31c"})
        self.v.usb_detach("m", {"vendor": "046d", "product": "c31c", "scope": "live"})
        self.assertEqual((len(hostdevs(d, True)), len(hostdevs(d, False))), (0, 1))
        e = self.v.domain("m")["usb"][0]
        self.assertEqual((e["live"], e["config"]), (False, True))

    def test_usb_disabled_machine_gets_a_helpful_error(self):
        self.vm("m", usb_model="none")
        with self.assertRaisesRegex(VirtError, "USB is switched off"):
            self.v.usb_attach("m", {"vendor": "046d", "product": "c31c"})

    def test_input_validation(self):
        self.vm("m")
        for body in ({"vendor": "zz", "product": "1"}, {"vendor": "046d"}, {"vendor": "046d", "product": "c31c", "bus": 1},
                     {"vendor": "046d", "product": "c31c", "bus": "x", "device": 1}, {"vendor": "046d", "product": "c31c", "scope": "x"}):
            with self.assertRaises(VirtError, msg=str(body)):
                self.v.usb_attach("m", body)

    def test_clone_drops_usb_devices(self):
        d = self.vm("m", active=False)
        self.v.usb_attach("m", {"vendor": "046d", "product": "c31c"})
        new = self.v.clone("m", "m2")
        clone = self.c.lookupByUUIDString(new)
        self.assertEqual(len(hostdevs(clone, False)), 0)
        self.assertEqual(len(hostdevs(d, False)), 1)

    def test_nodedev_failure_is_reported_not_raised(self):
        def boom(_f=0):
            raise fake.libvirtError("node device driver not available")
        self.c.listAllDevices = boom
        r = self.v.usb_devices()
        self.assertFalse(r["supported"])
        self.assertIn("not available", r["error"])
        self.assertEqual(r["devices"], [])


# ===================================================================== HTTP API
class ApiTests(Base):
    @classmethod
    def setUpClass(cls):
        # flask_sock isn't needed for these routes; stub it if it isn't installed.
        try:
            import flask_sock  # noqa: F401
        except ImportError:
            m = types.ModuleType("flask_sock")

            class Sock:
                def __init__(self, app=None): pass
                def route(self, *a, **k): return lambda f: f
            m.Sock = Sock
            sys.modules["flask_sock"] = m

    def setUp(self):
        super().setUp()
        from virtdeck import app as appmod
        cfg = os.path.join(self.tmp.name, "t.conf")
        with open(cfg, "w") as f:
            f.write("LIBVIRT_URI=fake:///\nPASSWORD_HASH=x\nSECRET_KEY=k\nHOSTNET=0\n")
        os.environ["VIRTDECK_CONFIG"] = cfg
        self.app = appmod.create_app()
        self.cl = self.app.test_client()
        with self.cl.session_transaction() as s:
            s["user"] = "admin"
        self.H = {"X-VirtDeck": "1"}
        fake.add_usb(self.c, 1, 6, KB_VID, KB_PID, "Logitech", "Keyboard")

    def test_media_endpoints_and_error_code(self):
        a = self.iso("a.iso")
        d = self.vm("m", isos=[("sdb", a), ("sdc", a)], locked=["sdb"])
        r = self.cl.post(f"/api/domains/{d.uuid}/media", json={"target": "sdb", "path": ""}, headers=self.H)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.get_json()["code"], "tray_locked")
        r = self.cl.post(f"/api/domains/{d.uuid}/media", json={"target": "sdb", "path": "", "force": True}, headers=self.H)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["source"], None)
        r = self.cl.post(f"/api/domains/{d.uuid}/media", json={"target": "sdc", "path": "", "scope": "live"}, headers=self.H)
        self.assertEqual(r.get_json()["config"], False)
        # sdb is already empty everywhere; only sdc's *saved* disc is left (its live eject was live-only)
        r = self.cl.post(f"/api/domains/{d.uuid}/media/eject-all", json={"scope": "config"}, headers=self.H)
        self.assertEqual([x["target"] for x in r.get_json()["results"]], ["sdc"])
        self.assertEqual(r.get_json()["ejected"], 1)

    def test_iso_eject_everywhere_endpoint(self):
        a = self.iso("a.iso")
        self.vm("m", isos=[("sdb", a)])
        r = self.cl.post("/api/isolib/eject", json={"path": a}, headers=self.H)
        self.assertEqual(r.get_json()["ejected"], 1)

    def test_usb_endpoints(self):
        d = self.vm("m")
        r = self.cl.get("/api/usb")
        self.assertEqual(r.get_json()["devices"][0]["id"], "046d:c31c")
        r = self.cl.post(f"/api/domains/{d.uuid}/usb", json={"vendor": "046d", "product": "c31c", "bus": 1, "device": 6}, headers=self.H)
        self.assertEqual(r.get_json()["live"], True)
        r = self.cl.get(f"/api/domains/{d.uuid}")
        self.assertEqual(r.get_json()["usb"][0]["id"], "046d:c31c")
        r = self.cl.post(f"/api/domains/{d.uuid}/usb/detach", json={"vendor": "046d", "product": "c31c"}, headers=self.H)
        self.assertEqual(r.status_code, 200)
        r = self.cl.post(f"/api/domains/{d.uuid}/usb/detach", json={"vendor": "046d", "product": "c31c"}, headers=self.H)
        self.assertEqual(r.status_code, 400)

    def test_busy_code_reaches_the_client(self):
        a, b = self.vm("a"), self.vm("b")
        body = {"vendor": "046d", "product": "c31c", "bus": 1, "device": 6}
        self.cl.post(f"/api/domains/{a.uuid}/usb", json=body, headers=self.H)
        r = self.cl.post(f"/api/domains/{b.uuid}/usb", json=body, headers=self.H)
        self.assertEqual((r.status_code, r.get_json()["code"]), (400, "usb_busy"))
        r = self.cl.post(f"/api/domains/{b.uuid}/usb", json={**body, "move": True}, headers=self.H)
        self.assertEqual(r.get_json()["moved_from"], ["a"])

    def test_auth_and_csrf_still_enforced(self):
        d = self.vm("m")
        self.assertEqual(self.app.test_client().get("/api/usb").status_code, 401)
        r = self.cl.post(f"/api/domains/{d.uuid}/usb", json={"vendor": "046d", "product": "c31c"})  # no CSRF header
        self.assertEqual(r.status_code, 403)

    def test_settings_put_accepts_auto_eject(self):
        d = self.vm("m")
        r = self.cl.put(f"/api/domains/{d.uuid}/settings", json={"auto_eject": True}, headers=self.H)
        self.assertTrue(r.get_json()["auto_eject"])


if __name__ == "__main__":
    unittest.main()
