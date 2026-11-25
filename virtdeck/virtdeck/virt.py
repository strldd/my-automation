"""Thin, thread-safe wrapper around libvirt used by the VirtDeck web API."""
from __future__ import annotations

import os
import threading
import time
import uuid as uuidlib
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

import libvirt

# Silence libvirt's default stderr error handler; we surface errors via the API.
libvirt.registerErrorHandler(lambda *_: None, None)

STATE_NAMES = {
    libvirt.VIR_DOMAIN_NOSTATE: "unknown",
    libvirt.VIR_DOMAIN_RUNNING: "running",
    libvirt.VIR_DOMAIN_BLOCKED: "running",
    libvirt.VIR_DOMAIN_PAUSED: "paused",
    libvirt.VIR_DOMAIN_SHUTDOWN: "shutting-down",
    libvirt.VIR_DOMAIN_SHUTOFF: "shutoff",
    libvirt.VIR_DOMAIN_CRASHED: "crashed",
    libvirt.VIR_DOMAIN_PMSUSPENDED: "suspended",
}


class VirtError(Exception):
    pass


class Virt:
    def __init__(self, uri: str):
        self.uri = uri
        self._conn: libvirt.virConnect | None = None
        self._lock = threading.Lock()
        self._cpu_samples: dict[str, tuple[float, int]] = {}
        self._host_cpu_sample: tuple[int, int] | None = None
        self.jobs: dict[str, dict] = {}

    # ------------------------------------------------------------------ conn
    @property
    def conn(self) -> libvirt.virConnect:
        with self._lock:
            if self._conn is not None:
                try:
                    if self._conn.isAlive():
                        return self._conn
                except libvirt.libvirtError:
                    pass
            try:
                self._conn = libvirt.open(self.uri)
            except libvirt.libvirtError as e:
                raise VirtError(f"Cannot connect to {self.uri}: {e}") from e
            return self._conn

    def dom(self, ident: str) -> libvirt.virDomain:
        try:
            return self.conn.lookupByUUIDString(ident)
        except libvirt.libvirtError:
            try:
                return self.conn.lookupByName(ident)
            except libvirt.libvirtError as e:
                raise VirtError(f"Domain not found: {ident}") from e

    # ------------------------------------------------------------------ host
    def host(self) -> dict:
        c = self.conn
        info = c.getInfo()  # [model, memMB, cpus, mhz, nodes, sockets, cores, threads]
        try:
            mem = c.getMemoryStats(libvirt.VIR_NODE_MEMORY_STATS_ALL_CELLS)
            mem_total = mem.get("total", info[1] * 1024) * 1024
            mem_free = (mem.get("free", 0) + mem.get("buffers", 0) + mem.get("cached", 0)) * 1024
        except libvirt.libvirtError:
            mem_total = info[1] * 1024 * 1024
            try:
                mem_free = c.getFreeMemory()
            except libvirt.libvirtError:
                mem_free = 0
        cpu_pct = None
        try:
            s = c.getCPUStats(libvirt.VIR_NODE_CPU_STATS_ALL_CPUS)
            busy = s.get("kernel", 0) + s.get("user", 0)
            total = busy + s.get("idle", 0) + s.get("iowait", 0)
            if self._host_cpu_sample and total > self._host_cpu_sample[1]:
                pb, pt = self._host_cpu_sample
                cpu_pct = round(100 * (busy - pb) / (total - pt), 1)
            self._host_cpu_sample = (busy, total)
        except libvirt.libvirtError:
            pass
        lv = c.getLibVersion()
        try:
            hv = c.getVersion()
            hv_s = f"{hv // 1000000}.{hv // 1000 % 1000}.{hv % 1000}"
        except libvirt.libvirtError:
            hv_s = "?"
        doms = c.listAllDomains()
        running = sum(1 for d in doms if d.isActive())
        return {
            "hostname": c.getHostname(),
            "uri": self.uri,
            "hypervisor": c.getType(),
            "hypervisor_version": hv_s,
            "libvirt_version": f"{lv // 1000000}.{lv // 1000 % 1000}.{lv % 1000}",
            "cpu_model": info[0],
            "cpus": info[2],
            "mhz": info[3],
            "sockets": info[5],
            "cores": info[6],
            "threads": info[7],
            "mem_total": mem_total,
            "mem_free": mem_free,
            "cpu_pct": cpu_pct,
            "domains_total": len(doms),
            "domains_running": running,
            "kvm": os.path.exists("/dev/kvm"),
        }

    # --------------------------------------------------------------- domains
    def _cpu_pct(self, d: libvirt.virDomain, cpu_time: int, vcpus: int) -> float | None:
        key = d.UUIDString()
        now = time.monotonic()
        prev = self._cpu_samples.get(key)
        self._cpu_samples[key] = (now, cpu_time)
        if not prev or now <= prev[0]:
            return None
        pct = (cpu_time - prev[1]) / ((now - prev[0]) * 1e9 * max(vcpus, 1)) * 100
        return round(max(0.0, min(pct, 100.0)), 1)

    def _parse_xml(self, d: libvirt.virDomain, inactive=False) -> ET.Element:
        flags = libvirt.VIR_DOMAIN_XML_INACTIVE if inactive else 0
        return ET.fromstring(d.XMLDesc(flags))

    def domain_summary(self, d: libvirt.virDomain, detail=False) -> dict:
        state, _reason = d.state()
        info = d.info()  # state, maxMem KiB, mem KiB, vcpus, cpuTime ns
        active = d.isActive()
        root = self._parse_xml(d)
        disks, nics = [], []
        for disk in root.findall("./devices/disk"):
            src = disk.find("source")
            tgt = disk.find("target")
            drv = disk.find("driver")
            path = None
            if src is not None:
                path = src.get("file") or src.get("dev") or src.get("volume") or src.get("name")
            disks.append({
                "device": disk.get("device"),
                "target": tgt.get("dev") if tgt is not None else None,
                "bus": tgt.get("bus") if tgt is not None else None,
                "source": path,
                "format": drv.get("type") if drv is not None else None,
            })
        for nic in root.findall("./devices/interface"):
            src = nic.find("source")
            mac = nic.find("mac")
            model = nic.find("model")
            nics.append({
                "type": nic.get("type"),
                "source": (src.get("network") or src.get("bridge") or src.get("dev")) if src is not None else None,
                "mac": mac.get("address") if mac is not None else None,
                "model": model.get("type") if model is not None else None,
                "ips": [],
            })
        graphics = None
        g = root.find("./devices/graphics")
        if g is not None:
            graphics = {"type": g.get("type"), "port": g.get("port"), "listen": g.get("listen")}
        if active and nics:
            for source in (libvirt.VIR_DOMAIN_INTERFACE_ADDRESSES_SRC_AGENT,
                           libvirt.VIR_DOMAIN_INTERFACE_ADDRESSES_SRC_LEASE):
                try:
                    addrs = d.interfaceAddresses(source)
                except libvirt.libvirtError:
                    continue
                by_mac = {}
                for _ifname, v in (addrs or {}).items():
                    for a in v.get("addrs") or []:
                        by_mac.setdefault((v.get("hwaddr") or "").lower(), []).append(a["addr"])
                for n in nics:
                    n["ips"] = by_mac.get((n["mac"] or "").lower(), n["ips"])
                if any(n["ips"] for n in nics):
                    break
        try:
            autostart = bool(d.autostart())
        except libvirt.libvirtError:
            autostart = False
        os_el = root.find("./os")
        firmware = "uefi" if os_el is not None and (os_el.get("firmware") == "efi" or os_el.find("loader") is not None) else "bios"
        desc = root.findtext("./description") or ""
        out = {
            "uuid": d.UUIDString(),
            "name": d.name(),
            "state": STATE_NAMES.get(state, "unknown"),
            "active": bool(active),
            "persistent": bool(d.isPersistent()),
            "autostart": autostart,
            "vcpus": info[3],
            "memory": info[1] * 1024,
            "memory_used": info[2] * 1024 if active else 0,
            "cpu_pct": self._cpu_pct(d, info[4], info[3]) if active else None,
            "disks": disks,
            "nics": nics,
            "graphics": graphics,
            "firmware": firmware,
            "description": desc,
            "snapshot_count": self._safe(lambda: d.snapshotNum(), 0),
        }
        if detail:
            out["arch"] = (os_el.find("type").get("arch") if os_el is not None and os_el.find("type") is not None else None)
            out["machine"] = (os_el.find("type").get("machine") if os_el is not None and os_el.find("type") is not None else None)
        return out

    @staticmethod
    def _safe(fn, default):
        try:
            return fn()
        except libvirt.libvirtError:
            return default

    def domains(self) -> list[dict]:
        out = []
        for d in self.conn.listAllDomains():
            try:
                out.append(self.domain_summary(d))
            except libvirt.libvirtError:
                continue  # domain vanished mid-listing
        out.sort(key=lambda x: (not x["active"], x["name"].lower()))
        return out

    def domain(self, ident: str) -> dict:
        return self.domain_summary(self.dom(ident), detail=True)

    def action(self, ident: str, action: str) -> None:
        d = self.dom(ident)
        try:
            if action == "start":
                d.create()
            elif action == "shutdown":
                d.shutdown()
            elif action == "destroy":
                d.destroy()
            elif action == "reboot":
                d.reboot()
            elif action == "reset":
                d.reset()
            elif action == "suspend":
                d.suspend()
            elif action == "resume":
                d.resume()
            elif action == "autostart-on":
                d.setAutostart(1)
            elif action == "autostart-off":
                d.setAutostart(0)
            else:
                raise VirtError(f"Unknown action: {action}")
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def delete(self, ident: str, remove_storage: bool) -> None:
        d = self.dom(ident)
        root = self._parse_xml(d, inactive=True)
        try:
            if d.isActive():
                d.destroy()
            for snap in d.listAllSnapshots():
                try:
                    snap.delete(libvirt.VIR_DOMAIN_SNAPSHOT_DELETE_METADATA_ONLY)
                except libvirt.libvirtError:
                    pass
            flags = 0
            for f in ("VIR_DOMAIN_UNDEFINE_MANAGED_SAVE", "VIR_DOMAIN_UNDEFINE_NVRAM",
                      "VIR_DOMAIN_UNDEFINE_SNAPSHOTS_METADATA", "VIR_DOMAIN_UNDEFINE_CHECKPOINTS_METADATA"):
                flags |= getattr(libvirt, f, 0)
            try:
                d.undefineFlags(flags)
            except libvirt.libvirtError:
                d.undefine()
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e
        if remove_storage:
            for disk in root.findall("./devices/disk[@device='disk']"):
                src = disk.find("source")
                if src is None:
                    continue
                try:
                    if src.get("pool") and src.get("volume"):
                        vol = self.conn.storagePoolLookupByName(src.get("pool")).storageVolLookupByName(src.get("volume"))
                    elif src.get("file"):
                        vol = self.conn.storageVolLookupByPath(src.get("file"))
                    else:
                        continue
                    vol.delete(0)
                except libvirt.libvirtError:
                    pass  # not a managed volume; leave it alone

    def get_xml(self, ident: str) -> str:
        return self.dom(ident).XMLDesc(libvirt.VIR_DOMAIN_XML_INACTIVE | libvirt.VIR_DOMAIN_XML_SECURE)

    def set_xml(self, ident: str, xml: str) -> None:
        d = self.dom(ident)
        try:
            new_uuid = ET.fromstring(xml).findtext("uuid")
        except ET.ParseError as e:
            raise VirtError(f"Invalid XML: {e}") from e
        if new_uuid and new_uuid.lower() != d.UUIDString().lower():
            raise VirtError("UUID in XML does not match this domain")
        try:
            self.conn.defineXML(xml)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def update_resources(self, ident: str, vcpus: int | None, memory_mib: int | None) -> None:
        d = self.dom(ident)
        cfg = libvirt.VIR_DOMAIN_AFFECT_CONFIG
        try:
            if memory_mib:
                kib = int(memory_mib) * 1024
                d.setMemoryFlags(kib, cfg | libvirt.VIR_DOMAIN_MEM_MAXIMUM)
                d.setMemoryFlags(kib, cfg)
            if vcpus:
                d.setVcpusFlags(int(vcpus), cfg | libvirt.VIR_DOMAIN_VCPU_MAXIMUM)
                d.setVcpusFlags(int(vcpus), cfg)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def change_media(self, ident: str, target: str, path: str | None) -> None:
        d = self.dom(ident)
        root = self._parse_xml(d)
        for disk in root.findall("./devices/disk[@device='cdrom']"):
            t = disk.find("target")
            if t is None or t.get("dev") != target:
                continue
            src = disk.find("source")
            if src is not None:
                disk.remove(src)
            if path:
                ET.SubElement(disk, "source", {"file": path})
            flags = libvirt.VIR_DOMAIN_AFFECT_CONFIG | (libvirt.VIR_DOMAIN_AFFECT_LIVE if d.isActive() else 0)
            try:
                d.updateDeviceFlags(ET.tostring(disk, encoding="unicode"), flags)
            except libvirt.libvirtError as e:
                raise VirtError(str(e)) from e
            return
        raise VirtError(f"No CD-ROM drive {target}")

    def clone(self, ident: str, new_name: str) -> str:
        """Full clone: copies every managed disk volume and defines a new domain."""
        src = self.dom(ident)
        if src.isActive():
            raise VirtError("Shut the machine down before cloning")
        _validate_name(new_name)
        root = self._parse_xml(src, inactive=True)
        root.find("name").text = new_name
        u = root.find("uuid")
        if u is not None:
            root.remove(u)
        for iface in root.findall("./devices/interface"):
            m = iface.find("mac")
            if m is not None:
                iface.remove(m)
        nv = root.find("./os/nvram")
        if nv is not None:
            root.find("./os").remove(nv)
        for i, disk in enumerate(root.findall("./devices/disk[@device='disk']")):
            s = disk.find("source")
            if s is None or not s.get("file"):
                continue
            try:
                vol = self.conn.storageVolLookupByPath(s.get("file"))
            except libvirt.libvirtError:
                raise VirtError(f"Disk {s.get('file')} is not in a storage pool; cannot clone")
            pool = vol.storagePoolLookupByVolume()
            vroot = ET.fromstring(vol.XMLDesc(0))
            fmt = vroot.find("./target/format")
            fmt_t = fmt.get("type") if fmt is not None else "raw"
            ext = "qcow2" if fmt_t == "qcow2" else "img"
            newvol_xml = (f"<volume><name>{escape(new_name)}-disk{i}.{ext}</name>"
                          f"<capacity unit='bytes'>{vol.info()[1]}</capacity>"
                          f"<target><format type='{fmt_t}'/></target></volume>")
            try:
                newvol = pool.createXMLFrom(newvol_xml, vol, 0)
            except libvirt.libvirtError as e:
                raise VirtError(f"Disk copy failed: {e}") from e
            s.set("file", newvol.path())
        try:
            d = self.conn.defineXML(ET.tostring(root, encoding="unicode"))
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e
        return d.UUIDString()

    # ------------------------------------------------------------- snapshots
    def snapshots(self, ident: str) -> list[dict]:
        d = self.dom(ident)
        out = []
        try:
            current = d.snapshotCurrent().getName() if d.hasCurrentSnapshot() else None
        except libvirt.libvirtError:
            current = None
        for s in d.listAllSnapshots():
            r = ET.fromstring(s.getXMLDesc())
            out.append({
                "name": s.getName(),
                "description": r.findtext("description") or "",
                "state": r.findtext("state"),
                "created": int(r.findtext("creationTime") or 0),
                "parent": r.findtext("parent/name"),
                "current": s.getName() == current,
            })
        out.sort(key=lambda x: x["created"], reverse=True)
        return out

    def snapshot_create(self, ident: str, name: str, description: str) -> None:
        d = self.dom(ident)
        _validate_name(name)
        xml = (f"<domainsnapshot><name>{escape(name)}</name>"
               f"<description>{escape(description or '')}</description></domainsnapshot>")
        try:
            d.snapshotCreateXML(xml, 0)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def snapshot_revert(self, ident: str, name: str) -> None:
        d = self.dom(ident)
        try:
            d.revertToSnapshot(d.snapshotLookupByName(name), 0)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def snapshot_delete(self, ident: str, name: str) -> None:
        d = self.dom(ident)
        try:
            d.snapshotLookupByName(name).delete(0)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    # --------------------------------------------------------------- storage
    def pools(self) -> list[dict]:
        out = []
        for p in self.conn.listAllStoragePools():
            active = bool(p.isActive())
            if active:
                try:
                    p.refresh(0)
                except libvirt.libvirtError:
                    pass
            _st, cap, alloc, avail = p.info()
            root = ET.fromstring(p.XMLDesc(0))
            out.append({
                "name": p.name(),
                "uuid": p.UUIDString(),
                "type": root.get("type"),
                "path": root.findtext("./target/path"),
                "active": active,
                "autostart": bool(self._safe(p.autostart, 0)),
                "capacity": cap,
                "allocation": alloc,
                "available": avail,
                "volumes": self._safe(p.numOfVolumes, 0) if active else 0,
            })
        out.sort(key=lambda x: x["name"])
        return out

    def pool(self, name: str) -> libvirt.virStoragePool:
        try:
            return self.conn.storagePoolLookupByName(name)
        except libvirt.libvirtError as e:
            raise VirtError(f"Pool not found: {name}") from e

    def pool_action(self, name: str, action: str) -> None:
        p = self.pool(name)
        try:
            if action == "start":
                p.create(0)
            elif action == "stop":
                p.destroy()
            elif action == "refresh":
                p.refresh(0)
            elif action == "autostart-on":
                p.setAutostart(1)
            elif action == "autostart-off":
                p.setAutostart(0)
            elif action == "delete":
                if p.isActive():
                    p.destroy()
                p.undefine()
            else:
                raise VirtError(f"Unknown action: {action}")
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def pool_create_dir(self, name: str, path: str) -> None:
        _validate_name(name)
        if not path.startswith("/"):
            raise VirtError("Path must be absolute")
        xml = (f"<pool type='dir'><name>{escape(name)}</name>"
               f"<target><path>{escape(path)}</path></target></pool>")
        try:
            p = self.conn.storagePoolDefineXML(xml, 0)
            p.build(0)
            p.create(0)
            p.setAutostart(1)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def volumes(self, pool: str) -> list[dict]:
        p = self.pool(pool)
        if not p.isActive():
            return []
        used = self._volume_users()
        out = []
        for v in p.listAllVolumes():
            try:
                _t, cap, alloc = v.info()
                root = ET.fromstring(v.XMLDesc(0))
            except libvirt.libvirtError:
                continue
            fmt = root.find("./target/format")
            out.append({
                "name": v.name(),
                "path": v.path(),
                "capacity": cap,
                "allocation": alloc,
                "format": fmt.get("type") if fmt is not None else None,
                "used_by": used.get(v.path(), []),
            })
        out.sort(key=lambda x: x["name"].lower())
        return out

    def _volume_users(self) -> dict[str, list[str]]:
        users: dict[str, list[str]] = {}
        for d in self.conn.listAllDomains():
            try:
                root = self._parse_xml(d, inactive=True)
            except libvirt.libvirtError:
                continue
            for s in root.findall("./devices/disk/source"):
                f = s.get("file")
                if f:
                    users.setdefault(f, []).append(d.name())
        return users

    def isos(self) -> list[dict]:
        out = []
        for p in self.pools():
            if not p["active"]:
                continue
            for v in self.volumes(p["name"]):
                if v["name"].lower().endswith((".iso", ".img")) and v["format"] in (None, "raw", "iso"):
                    if v["name"].lower().endswith(".iso"):
                        out.append({"pool": p["name"], "name": v["name"], "path": v["path"], "size": v["capacity"]})
        return out

    def volume_create(self, pool: str, name: str, size_gib: float, fmt: str = "qcow2") -> str:
        p = self.pool(pool)
        if fmt not in ("qcow2", "raw"):
            raise VirtError("Format must be qcow2 or raw")
        if "/" in name or not name:
            raise VirtError("Invalid volume name")
        size = int(float(size_gib) * 1024 ** 3)
        alloc = 0
        xml = (f"<volume><name>{escape(name)}</name>"
               f"<capacity unit='bytes'>{size}</capacity><allocation unit='bytes'>{alloc}</allocation>"
               f"<target><format type='{fmt}'/></target></volume>")
        try:
            return p.createXML(xml, 0).path()
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def volume_delete(self, pool: str, name: str) -> None:
        try:
            v = self.pool(pool).storageVolLookupByName(name)
            users = self._volume_users().get(v.path())
            if users:
                raise VirtError(f"Volume is in use by: {', '.join(users)}")
            v.delete(0)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def volume_resize(self, pool: str, name: str, size_gib: float) -> None:
        try:
            v = self.pool(pool).storageVolLookupByName(name)
            v.resize(int(float(size_gib) * 1024 ** 3), 0)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def volume_upload(self, pool: str, name: str, size: int, chunks) -> str:
        """Stream bytes from `chunks` (iterable of bytes) into a new raw volume."""
        p = self.pool(pool)
        if "/" in name or not name:
            raise VirtError("Invalid volume name")
        xml = (f"<volume><name>{escape(name)}</name><capacity unit='bytes'>{int(size)}</capacity>"
               f"<target><format type='raw'/></target></volume>")
        try:
            vol = p.createXML(xml, 0)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e
        st = self.conn.newStream(0)
        try:
            vol.upload(st, 0, int(size), 0)
            for chunk in chunks:
                if chunk:
                    _send_all(st, chunk)
            st.finish()
        except Exception as e:
            try:
                st.abort()
            except libvirt.libvirtError:
                pass
            try:
                vol.delete(0)
            except libvirt.libvirtError:
                pass
            raise VirtError(f"Upload failed: {e}") from e
        return vol.path()

    def start_download(self, pool: str, name: str, url: str) -> str:
        """Download a URL into a pool in a background thread. Returns job id."""
        import urllib.request

        if not url.startswith(("http://", "https://")):
            raise VirtError("Only http(s) URLs are supported")
        if not name:
            name = url.rstrip("/").rsplit("/", 1)[-1].split("?")[0] or "download.iso"
        if "/" in name:
            raise VirtError("Invalid volume name")
        self.pool(pool)
        job_id = uuidlib.uuid4().hex[:12]
        job = {"id": job_id, "kind": "download", "pool": pool, "name": name, "url": url,
               "done": 0, "total": 0, "status": "running", "error": None, "started": time.time()}
        self.jobs[job_id] = job

        def run():
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "VirtDeck/1.0"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    total = int(r.headers.get("Content-Length") or 0)
                    if not total:
                        raise VirtError("Server did not report file size (Content-Length)")
                    job["total"] = total

                    def gen():
                        while True:
                            b = r.read(1024 * 1024)
                            if not b:
                                break
                            job["done"] += len(b)
                            yield b
                    self.volume_upload(pool, name, total, gen())
                job["status"] = "done"
            except Exception as e:  # noqa: BLE001
                job["status"] = "error"
                job["error"] = str(e)

        threading.Thread(target=run, daemon=True).start()
        return job_id

    # -------------------------------------------------------------- networks
    def networks(self) -> list[dict]:
        out = []
        for n in self.conn.listAllNetworks():
            root = ET.fromstring(n.XMLDesc(0))
            fwd = root.find("forward")
            ip = root.find("ip")
            dhcp = ip.find("dhcp/range") if ip is not None else None
            out.append({
                "name": n.name(),
                "uuid": n.UUIDString(),
                "active": bool(n.isActive()),
                "autostart": bool(self._safe(n.autostart, 0)),
                "bridge": self._safe(n.bridgeName, None) or (root.find("bridge").get("name") if root.find("bridge") is not None else None),
                "mode": fwd.get("mode", "nat") if fwd is not None else "isolated",
                "address": ip.get("address") if ip is not None else None,
                "netmask": ip.get("netmask") or ip.get("prefix") if ip is not None else None,
                "dhcp": f"{dhcp.get('start')} – {dhcp.get('end')}" if dhcp is not None else None,
            })
        out.sort(key=lambda x: x["name"])
        return out

    def network(self, name: str) -> libvirt.virNetwork:
        try:
            return self.conn.networkLookupByName(name)
        except libvirt.libvirtError as e:
            raise VirtError(f"Network not found: {name}") from e

    def network_action(self, name: str, action: str) -> None:
        n = self.network(name)
        try:
            if action == "start":
                n.create()
            elif action == "stop":
                n.destroy()
            elif action == "autostart-on":
                n.setAutostart(1)
            elif action == "autostart-off":
                n.setAutostart(0)
            elif action == "delete":
                if n.isActive():
                    n.destroy()
                n.undefine()
            else:
                raise VirtError(f"Unknown action: {action}")
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    def network_leases(self, name: str) -> list[dict]:
        n = self.network(name)
        if not n.isActive():
            return []
        try:
            return [{"mac": l.get("mac"), "ip": l.get("ipaddr"), "hostname": l.get("hostname"),
                     "expires": l.get("expirytime")} for l in n.DHCPLeases()]
        except libvirt.libvirtError:
            return []

    def network_create(self, name: str, mode: str, cidr: str | None, bridge: str | None) -> None:
        import ipaddress

        _validate_name(name)
        if mode in ("nat", "isolated", "route"):
            try:
                net = ipaddress.IPv4Network(cidr or "", strict=False)
            except ValueError as e:
                raise VirtError(f"Invalid subnet: {e}") from e
            hosts = list(net.hosts())
            if len(hosts) < 4:
                raise VirtError("Subnet too small")
            gw, start, end = hosts[0], hosts[1], hosts[-1]
            fwd = "" if mode == "isolated" else f"<forward mode='{mode}'/>"
            xml = (f"<network><name>{escape(name)}</name>{fwd}"
                   f"<bridge stp='on' delay='0'/>"
                   f"<ip address='{gw}' netmask='{net.netmask}'>"
                   f"<dhcp><range start='{start}' end='{end}'/></dhcp></ip></network>")
        elif mode == "bridge":
            if not bridge:
                raise VirtError("Host bridge name required (e.g. br0)")
            xml = (f"<network><name>{escape(name)}</name><forward mode='bridge'/>"
                   f"<bridge name='{escape(bridge)}'/></network>")
        else:
            raise VirtError("Unknown network mode")
        try:
            n = self.conn.networkDefineXML(xml)
            n.create()
            n.setAutostart(1)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e

    # ---------------------------------------------------------- create VM
    def create_domain(self, spec: dict) -> str:
        name = spec.get("name", "").strip()
        _validate_name(name)
        try:
            self.conn.lookupByName(name)
            raise VirtError(f"A machine named '{name}' already exists")
        except libvirt.libvirtError:
            pass
        mem_mib = int(spec.get("memory", 2048))
        vcpus = int(spec.get("vcpus", 2))
        os_type = spec.get("os", "linux")
        windows = os_type == "windows"
        firmware = spec.get("firmware", "bios")
        iso = spec.get("iso") or None
        network = spec.get("network") or None
        disk_path = spec.get("disk_path") or None

        if not disk_path and float(spec.get("disk_size", 0) or 0) > 0:
            pool = spec.get("pool") or "default"
            disk_path = self.volume_create(pool, f"{name}.qcow2", float(spec["disk_size"]), "qcow2")

        caps = ET.fromstring(self.conn.getCapabilities())
        arch = caps.findtext("./host/cpu/arch") or "x86_64"
        dom_type = "kvm" if self.conn.getType() == "QEMU" and os.path.exists("/dev/kvm") else (
            "test" if self.conn.getType() == "Test" else "qemu")

        bus = "sata" if windows else "virtio"
        nic_model = "e1000e" if windows else "virtio"
        devices = []
        if disk_path:
            fmt = "qcow2" if disk_path.endswith(".qcow2") else "raw"
            devices.append(
                f"<disk type='file' device='disk'><driver name='qemu' type='{fmt}' discard='unmap'/>"
                f"<source file='{escape(disk_path)}'/><target dev='{'sda' if windows else 'vda'}' bus='{bus}'/>"
                f"<boot order='2'/></disk>")
        cd_src = f"<source file='{escape(iso)}'/>" if iso else ""
        devices.append(
            f"<disk type='file' device='cdrom'><driver name='qemu' type='raw'/>{cd_src}"
            f"<target dev='sdb' bus='sata'/><readonly/><boot order='1'/></disk>")
        if network:
            kind, _, val = network.partition(":")
            if kind == "bridge":
                devices.append(f"<interface type='bridge'><source bridge='{escape(val)}'/><model type='{nic_model}'/></interface>")
            else:
                devices.append(f"<interface type='network'><source network='{escape(val or kind)}'/><model type='{nic_model}'/></interface>")
        devices += [
            "<controller type='usb' model='qemu-xhci'/>",
            "<input type='tablet' bus='usb'/>",
            "<graphics type='vnc' port='-1' autoport='yes' listen='127.0.0.1'><listen type='address' address='127.0.0.1'/></graphics>",
            f"<video><model type='{'vga' if windows else 'virtio'}'/></video>",
            "<channel type='unix'><target type='virtio' name='org.qemu.guest_agent.0'/></channel>",
            "<memballoon model='virtio'/>",
            "<rng model='virtio'><backend model='random'>/dev/urandom</backend></rng>",
            "<console type='pty'/>",
        ]
        features = "<acpi/><apic/>"
        clock = "<clock offset='utc'/>"
        if windows:
            features += "<hyperv><relaxed state='on'/><vapic state='on'/><spinlocks state='on' retries='8191'/></hyperv>"
            clock = "<clock offset='localtime'><timer name='hypervclock' present='yes'/></clock>"
        fw_attr = " firmware='efi'" if firmware == "uefi" else ""
        cpu = "<cpu mode='host-passthrough' check='none'/>" if dom_type == "kvm" else ""
        if dom_type == "test":
            devices = [x for x in devices if x.startswith(("<disk", "<interface"))]
        xml = f"""<domain type='{dom_type}'>
  <name>{escape(name)}</name>
  <description>{escape(spec.get('description', ''))}</description>
  <memory unit='MiB'>{mem_mib}</memory>
  <currentMemory unit='MiB'>{mem_mib}</currentMemory>
  <vcpu placement='static'>{vcpus}</vcpu>
  <os{fw_attr}><type arch='{arch}' machine='{'q35' if dom_type != 'test' else 'pc'}'>hvm</type></os>
  <features>{features}</features>
  {cpu}
  {clock}
  <on_poweroff>destroy</on_poweroff><on_reboot>restart</on_reboot><on_crash>destroy</on_crash>
  <devices>
    {''.join(devices)}
  </devices>
</domain>"""
        try:
            d = self.conn.defineXML(xml)
        except libvirt.libvirtError as e:
            raise VirtError(str(e)) from e
        if spec.get("autostart"):
            self._safe(lambda: d.setAutostart(1), None)
        if spec.get("start", True):
            try:
                d.create()
            except libvirt.libvirtError as e:
                raise VirtError(f"Machine defined but failed to start: {e}") from e
        return d.UUIDString()

    # ------------------------------------------------------------ console
    def vnc_target(self, ident: str) -> tuple[str, int]:
        d = self.dom(ident)
        if not d.isActive():
            raise VirtError("Machine is not running")
        g = self._parse_xml(d).find("./devices/graphics[@type='vnc']")
        if g is None:
            raise VirtError("Machine has no VNC display")
        port = int(g.get("port") or -1)
        if port <= 0:
            raise VirtError("VNC port not allocated yet")
        listen = g.get("listen") or "127.0.0.1"
        if listen in ("0.0.0.0", "::", ""):
            listen = "127.0.0.1"
        return listen, port


def _send_all(st: libvirt.virStream, data: bytes) -> None:
    view = memoryview(data)
    while view:
        n = st.send(bytes(view[:262144]))
        if n < 0:
            raise VirtError("stream send failed")
        view = view[n:]


def _validate_name(name: str) -> None:
    import re
    if not name or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,62}", name):
        raise VirtError("Names may contain letters, digits, '.', '_' and '-' (max 63 chars)")
