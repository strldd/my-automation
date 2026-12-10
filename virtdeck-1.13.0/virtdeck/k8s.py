"""Kubernetes clusters on libvirt, built with OpenTofu (dmacvicar/libvirt 0.9) and kubeadm.

Each cluster lives in its own directory under K8S_DIR:

    cluster.json            what the user asked for + status (VirtDeck's record)
    main.tf                 the OpenTofu project (copied from virtdeck/k8s/main.tf)
    terraform.tfvars.json   generated values: network, node sizes, cloud-init per node
    terraform.tfstate       OpenTofu state
    pki/                    cluster CA (pre-seeded into kubeadm) + VirtDeck's admin client cert
    ssh/                    SSH key pair for the nodes' "ubuntu" user
    tofu.log                everything OpenTofu printed, plus VirtDeck's own steps

VirtDeck generates the cluster CA itself, so it knows the CA hash for `kubeadm join`
and can write an admin kubeconfig without logging in to a node. The bootstrap token and
certificate key are generated up front as well, so every node's cloud-init is complete
before any VM boots: the first control plane runs `kubeadm init`, the others join as soon
as the API answers.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import ipaddress
import json
import os
import re
import secrets
import shlex
import shutil
import ssl
import string
import subprocess
import threading
import time
import urllib.request
import zipfile

from .common import VirtError

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(HERE, "k8s")

KUBERNETES_VERSIONS = ["1.37", "1.36", "1.35"]
DEFAULT_KUBERNETES = "1.36"
CALICO_VERSION = "v3.33.1"
FLANNEL_VERSION = "v0.28.11"
LOCAL_PATH_VERSION = "v0.0.38"
KUBE_VIP_VERSION = "v1.3.2"
POD_CIDR = "10.244.0.0/16"
SERVICE_CIDR = "10.96.0.0/12"

IMAGES = {
    "ubuntu-24.04": {
        "label": "Ubuntu 24.04 LTS (Noble) cloud image",
        "url": "https://cloud-images.ubuntu.com/noble/current/noble-server-cloudimg-amd64.img",
    },
}
DEFAULT_IMAGE = "ubuntu-24.04"

BUSY = ("creating", "updating", "destroying")
NAME_RE = re.compile(r"^[a-z][a-z0-9-]{0,18}[a-z0-9]$")
SSH_KEY_RE = re.compile(r"^(ssh-(ed25519|rsa|dss)|ecdsa-sha2-nistp(256|384|521)|sk-[a-z0-9@.-]+) [A-Za-z0-9+/=]+( .*)?$")
MAX_WORKERS = 50

# Address plan inside a NAT network (host numbers in the /24 or larger subnet).
NAT_GATEWAY, NAT_VIP, NAT_CP_BASE, NAT_WORKER_BASE = 1, 5, 10, 20


class K8sError(VirtError):
    pass


def _rand(n: int, alphabet: str = string.ascii_lowercase + string.digits) -> str:
    return "".join(secrets.choice(alphabet) for _ in range(n))


def _run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=kw.pop("timeout", 60), **kw)


# ======================================================================= PKI
def _openssl() -> str:
    exe = shutil.which("openssl")
    if not exe:
        raise K8sError("openssl is needed to create the cluster certificates")
    return exe


def make_ca(pki: str) -> None:
    """Cluster CA, given to kubeadm on the first control plane (it keeps an existing CA)."""
    os.makedirs(pki, mode=0o700, exist_ok=True)
    r = _run([_openssl(), "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-sha256", "-days", "3650",
              "-subj", "/CN=kubernetes",
              "-addext", "basicConstraints=critical,CA:TRUE",
              "-addext", "keyUsage=critical,digitalSignature,keyEncipherment,keyCertSign",
              "-keyout", os.path.join(pki, "ca.key"), "-out", os.path.join(pki, "ca.crt")])
    if r.returncode:
        raise K8sError(f"Could not create the cluster CA: {r.stderr.strip()[-300:]}")
    os.chmod(os.path.join(pki, "ca.key"), 0o600)


def ca_hash(ca_crt: str) -> str:
    """`sha256:<hex>` of the CA's SubjectPublicKeyInfo — what `kubeadm join` pins."""
    pub = _run([_openssl(), "x509", "-in", ca_crt, "-noout", "-pubkey"])
    der = subprocess.run([_openssl(), "pkey", "-pubin", "-outform", "DER"], input=pub.stdout.encode(),
                         capture_output=True, timeout=30)
    if pub.returncode or der.returncode or not der.stdout:
        raise K8sError("Could not read the cluster CA public key")
    return "sha256:" + hashlib.sha256(der.stdout).hexdigest()


def make_admin_cert(pki: str) -> None:
    """Client certificate in system:masters, signed by the cluster CA: VirtDeck's kubeconfig."""
    key, csr, crt = (os.path.join(pki, f) for f in ("admin.key", "admin.csr", "admin.crt"))
    ext = os.path.join(pki, "admin.ext")
    with open(ext, "w") as f:
        f.write("basicConstraints=CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\n"
                "extendedKeyUsage=clientAuth\n")
    for cmd in (
        [_openssl(), "req", "-new", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", csr,
         "-subj", "/O=system:masters/CN=virtdeck-admin"],
        [_openssl(), "x509", "-req", "-in", csr, "-CA", os.path.join(pki, "ca.crt"),
         "-CAkey", os.path.join(pki, "ca.key"), "-CAcreateserial", "-sha256", "-days", "3650",
         "-extfile", ext, "-out", crt],
    ):
        r = _run(cmd)
        if r.returncode:
            raise K8sError(f"Could not create the admin certificate: {r.stderr.strip()[-300:]}")
    os.chmod(key, 0o600)
    for f in (csr, ext):
        os.unlink(f)


def make_ssh_key(d: str) -> str | None:
    """ed25519 key for the nodes' ubuntu user; None when ssh-keygen isn't installed."""
    exe = shutil.which("ssh-keygen")
    if not exe:
        return None
    os.makedirs(d, mode=0o700, exist_ok=True)
    path = os.path.join(d, "id_ed25519")
    if not os.path.exists(path):
        r = _run([exe, "-q", "-t", "ed25519", "-N", "", "-C", "virtdeck-k8s", "-f", path])
        if r.returncode:
            return None
    with open(path + ".pub") as f:
        return f.read().strip()


# ================================================================ cloud-init
def _yaml(obj) -> str:
    """JSON is valid YAML; cloud-init and kubeadm read it fine and it needs no YAML library."""
    return json.dumps(obj, indent=1)


def mac_for(cluster: str, node: str) -> str:
    h = hashlib.sha256(f"{cluster}/{node}".encode()).digest()
    return "52:54:00:%02x:%02x:%02x" % (h[0], h[1], h[2])


def kubeadm_init_config(c: dict, node: dict) -> str:
    docs = [
        {
            "apiVersion": "kubeadm.k8s.io/v1beta4",
            "kind": "InitConfiguration",
            "bootstrapTokens": [{
                "token": c["secrets"]["token"],
                "ttl": "0s",  # never expires, so workers can be added later
                "groups": ["system:bootstrappers:kubeadm:default-node-token"],
                "usages": ["signing", "authentication"],
            }],
            "certificateKey": c["secrets"]["cert_key"],
            "localAPIEndpoint": {"advertiseAddress": node["ip"], "bindPort": 6443},
            "nodeRegistration": {"name": node["name"]},
        },
        {
            "apiVersion": "kubeadm.k8s.io/v1beta4",
            "kind": "ClusterConfiguration",
            "kubernetesVersion": "__KVER__",
            "clusterName": c["name"],
            "controlPlaneEndpoint": f"{c['endpoint']}:6443",
            "networking": {"podSubnet": POD_CIDR, "serviceSubnet": SERVICE_CIDR},
            "apiServer": {"certSANs": sorted({c["endpoint"], node["ip"], c["name"]})},
        },
    ]
    return "\n---\n".join(_yaml(d) for d in docs) + "\n"


def kube_vip_manifest(c: dict) -> str:
    """Static pod giving the control planes a floating API address (ARP). Same shape as
    `kube-vip manifest pod --controlplane --arp`; the kubeconfig path is filled in on the node."""
    env = [
        {"name": "vip_arp", "value": "true"},
        {"name": "port", "value": "6443"},
        {"name": "vip_nodename", "valueFrom": {"fieldRef": {"fieldPath": "spec.nodeName"}}},
        {"name": "vip_interface", "value": "eth0"},
        {"name": "vip_subnet", "value": "32"},
        {"name": "cp_enable", "value": "true"},
        {"name": "cp_namespace", "value": "kube-system"},
        {"name": "vip_leaderelection", "value": "true"},
        {"name": "vip_leasename", "value": "plndr-cp-lock"},
        {"name": "vip_leaseduration", "value": "5"},
        {"name": "vip_renewdeadline", "value": "3"},
        {"name": "vip_retryperiod", "value": "1"},
        {"name": "address", "value": c["endpoint"]},
    ]
    pod = {
        "apiVersion": "v1",
        "kind": "Pod",
        "metadata": {"name": "kube-vip", "namespace": "kube-system"},
        "spec": {
            "containers": [{
                "name": "kube-vip",
                "image": f"ghcr.io/kube-vip/kube-vip:{KUBE_VIP_VERSION}",
                "imagePullPolicy": "IfNotPresent",
                "args": ["manager"],
                "env": env,
                "securityContext": {"capabilities": {"add": ["NET_ADMIN", "NET_RAW"], "drop": ["ALL"]}},
                "volumeMounts": [{"mountPath": "/etc/kubernetes/admin.conf", "name": "kubeconfig"}],
            }],
            "hostAliases": [{"hostnames": ["kubernetes"], "ip": "127.0.0.1"}],
            "hostNetwork": True,
            "volumes": [{"name": "kubeconfig", "hostPath": {"path": "__KUBECONFIG__"}}],
        },
    }
    return _yaml(pod) + "\n"


def node_cloud_init(c: dict, node: dict, files: dict) -> dict:
    """user_data / meta_data / net_config strings for one node."""
    net = c["network"]
    env = {
        "ROLE": node["boot_role"],
        "NODE": node["name"],
        "NODE_IP": node["ip"],
        "K8S_MINOR": c["kubernetes"],
        "ENDPOINT": c["endpoint"],
        "VIP": c["endpoint"] if c["control_planes"] > 1 else "",
        "TOKEN": c["secrets"]["token"],
        "CA_HASH": c["secrets"]["ca_hash"],
        "CERT_KEY": c["secrets"]["cert_key"] if node["role"] == "controlplane" else "",
        "POD_CIDR": POD_CIDR,
        "CNI": c["cni"],
        "WORKERS": str(c["workers"]),
        "LOCAL_PATH": "1" if c["local_path"] else "0",
        "CALICO_VERSION": CALICO_VERSION,
        "FLANNEL_VERSION": FLANNEL_VERSION,
        "LOCAL_PATH_VERSION": LOCAL_PATH_VERSION,
        "REPORT_URL": c.get("report_url") or "",
        "REPORT_TOKEN": c["secrets"]["report_token"],
    }
    wf = [
        {"path": "/etc/virtdeck-k8s/env", "permissions": "0600",
         "content": "".join(f"{k}={shlex.quote(v)}\n" for k, v in env.items())},
        {"path": "/etc/virtdeck-k8s/bootstrap.sh", "permissions": "0755", "content": files["bootstrap"]},
    ]
    if node["role"] == "controlplane":
        wf += [
            {"path": "/etc/kubernetes/pki/ca.crt", "permissions": "0644", "content": files["ca_crt"]},
            {"path": "/etc/kubernetes/pki/ca.key", "permissions": "0600", "content": files["ca_key"]},
        ]
        if c["control_planes"] > 1:
            wf.append({"path": "/etc/virtdeck-k8s/kube-vip.yaml", "permissions": "0600",
                       "content": kube_vip_manifest(c)})
    if node["boot_role"] == "init":
        wf.append({"path": "/etc/virtdeck-k8s/kubeadm-init.yaml", "permissions": "0600",
                   "content": kubeadm_init_config(c, node)})

    keys = [k for k in [c.get("ssh_public_key")] + c.get("ssh_keys", []) if k]
    user = {"name": "ubuntu", "groups": ["sudo"], "shell": "/bin/bash", "sudo": "ALL=(ALL) NOPASSWD:ALL",
            "lock_passwd": False, "ssh_authorized_keys": keys}
    ud = {
        "hostname": node["name"],
        "manage_etc_hosts": True,
        "users": [user],
        "chpasswd": {"expire": False, "users": [{"name": "ubuntu", "password": c["secrets"]["password"],
                                                 "type": "text"}]},
        "ssh_pwauth": False,
        "write_files": wf,
        "runcmd": [["/etc/virtdeck-k8s/bootstrap.sh"]],
        "final_message": "VirtDeck: cloud-init finished after $UPTIME seconds",
    }
    nc = {
        "version": 2,
        "ethernets": {"eth0": {
            "match": {"macaddress": node["mac"]},
            "set-name": "eth0",
            "addresses": [f"{node['ip']}/{net['prefix']}"],
            "routes": [{"to": "default", "via": net["gateway"]}],
            "nameservers": {"addresses": net["dns"]},
        }},
    }
    md = f"instance-id: {node['name']}-{c['secrets']['instance']}\nlocal-hostname: {node['name']}\n"
    return {"user_data": "#cloud-config\n" + _yaml(ud) + "\n", "meta_data": md, "net_config": _yaml(nc) + "\n"}


# ============================================================== address plan
def plan_nodes(c: dict) -> list[dict]:
    """Names, roles, IPs and MACs, stable across scaling (workers are w1..wN)."""
    net = c["network"]
    sub = ipaddress.ip_network(f"{net['gateway']}/{net['prefix']}", strict=False)
    nodes = []

    def ip(n: int) -> str:
        if net["mode"] == "nat":
            return str(sub.network_address + n)
        return str(ipaddress.ip_address(net["first_ip"]) + n)

    if net["mode"] == "nat":
        cp_ip = lambda i: ip(NAT_CP_BASE + i)  # noqa: E731
        w_ip = lambda i: ip(NAT_WORKER_BASE + i)  # noqa: E731
    else:  # bridge: [VIP] cp1..cpN w1..wM from first_ip upwards
        off = 1 if c["control_planes"] > 1 else 0
        cp_ip = lambda i: ip(off + i - 1)  # noqa: E731
        w_ip = lambda i: ip(off + c["control_planes"] + i - 1)  # noqa: E731
    for i in range(1, c["control_planes"] + 1):
        nodes.append({"name": f"{c['name']}-cp{i}", "role": "controlplane",
                      "boot_role": "init" if i == 1 else "controlplane", "ip": cp_ip(i)})
    for i in range(1, c["workers"] + 1):
        nodes.append({"name": f"{c['name']}-w{i}", "role": "worker", "boot_role": "worker", "ip": w_ip(i)})
    for n in nodes:
        n["mac"] = mac_for(c["name"], n["name"])
        size = c["sizes"][n["role"]]
        n.update(vcpus=size["vcpus"], memory_mib=size["memory_mib"], disk_gib=size["disk_gib"])
        a = ipaddress.ip_address(n["ip"])
        if a not in sub or a in (sub.network_address, sub.broadcast_address) or str(a) == net["gateway"]:
            raise K8sError(f"{n['name']} would get {a}, which is not a usable address in {sub}. "
                           "Pick another first address, a bigger subnet or fewer nodes.")
    return nodes


def endpoint_for(c: dict) -> str:
    net = c["network"]
    if c["control_planes"] > 1:
        if net["mode"] == "nat":
            sub = ipaddress.ip_network(f"{net['gateway']}/{net['prefix']}", strict=False)
            return str(sub.network_address + NAT_VIP)
        return net["first_ip"]
    return plan_nodes(c)[0]["ip"]


# ================================================================== tofu
def tofu_path(cfg: dict) -> str | None:
    """TOFU_BIN from the config, else `tofu` on PATH or in the usual places (service PATHs vary)."""
    if cfg.get("TOFU_BIN"):
        cands = [cfg["TOFU_BIN"]]
    else:
        cands = [shutil.which("tofu"), "/usr/local/bin/tofu", "/usr/bin/tofu"]
    return next((p for p in cands if p and os.access(p, os.X_OK)), None)


_tofu_version_cache: dict[str, str] = {}


def tofu_version(path: str) -> str:
    if path not in _tofu_version_cache:
        try:
            r = _run([path, "version", "-json"], timeout=20)
            _tofu_version_cache[path] = json.loads(r.stdout).get("terraform_version", "?")
        except (OSError, ValueError, subprocess.SubprocessError):
            _tofu_version_cache[path] = "?"
    return _tofu_version_cache[path]


# ============================================================= the manager
class Clusters:
    def __init__(self, virt, cfg: dict, root: str | None = None):
        self.virt = virt
        self.cfg = cfg
        self.root = root or cfg.get("K8S_DIR") or os.environ.get("VIRTDECK_K8S_DIR", "/var/lib/virtdeck/k8s")
        self.lock = threading.RLock()
        self.threads: dict[str, threading.Thread] = {}
        self._api_cache: dict[str, tuple[float, dict]] = {}
        self._init_lock = threading.Lock()
        if os.path.isdir(self.root):
            for name in os.listdir(self.root):
                c = self._load(name)
                if c and c.get("status") in BUSY:  # service restarted mid-run
                    c["status"], c["message"] = "interrupted", "VirtDeck restarted while OpenTofu was running. Retry to continue."
                    self._save(c)

    # ------------------------------------------------------------ storage
    def _dir(self, name: str) -> str:
        if not NAME_RE.match(name or ""):
            raise K8sError("Invalid cluster name")
        return os.path.join(self.root, name)

    def _load(self, name: str) -> dict | None:
        try:
            with open(os.path.join(self.root, name, "cluster.json")) as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def _get(self, name: str) -> dict:
        c = self._load(name) if NAME_RE.match(name or "") else None
        if not c:
            raise K8sError(f"No cluster named '{name}'")
        return c

    def _save(self, c: dict) -> None:
        d = os.path.join(self.root, c["name"])
        tmp = os.path.join(d, ".cluster.json.tmp")
        with open(tmp, "w") as f:
            json.dump(c, f, indent=1)
        os.chmod(tmp, 0o600)
        os.replace(tmp, os.path.join(d, "cluster.json"))

    def _update(self, name: str, **kw) -> dict:
        with self.lock:
            c = self._get(name)
            c.update(kw)
            self._save(c)
            return c

    def _log(self, name: str, text: str) -> None:
        with open(os.path.join(self.root, name, "tofu.log"), "a") as f:
            f.write(text if text.endswith("\n") else text + "\n")

    # ------------------------------------------------------------ info
    def info(self) -> dict:
        tofu = tofu_path(self.cfg)
        try:
            bridges = self.virt.nic_sources()["bridges"]
        except Exception:  # noqa: BLE001 — host bridges are optional here
            bridges = []
        return {
            "tofu": {"path": tofu, "version": tofu_version(tofu)} if tofu else None,
            "ssh_keygen": bool(shutil.which("ssh-keygen")),
            "versions": KUBERNETES_VERSIONS, "default_version": DEFAULT_KUBERNETES,
            "images": [{"id": k, "label": v["label"], "url": v["url"]} for k, v in IMAGES.items()],
            "addons": {"calico": CALICO_VERSION, "flannel": FLANNEL_VERSION, "local_path": LOCAL_PATH_VERSION,
                       "kube_vip": KUBE_VIP_VERSION},
            "pod_cidr": POD_CIDR, "service_cidr": SERVICE_CIDR,
            "suggested_cidr": self._free_cidr(),
            "bridges": bridges,
            "clusters": self.list(live=True),
        }

    def list(self, live: bool = False) -> list[dict]:
        """live=True asks each cluster's API (cached a few seconds) so the state matches the detail page."""
        out = []
        if os.path.isdir(self.root):
            for name in sorted(os.listdir(self.root)):
                c = self._load(name)
                if c:
                    out.append(self._summary(c, live=live))
        return out

    def _summary(self, c: dict, live: bool = True) -> dict:
        s = {k: c.get(k) for k in ("name", "kubernetes", "control_planes", "workers", "cni", "endpoint",
                                     "status", "message", "created", "local_path", "image")}
        s["network"] = {k: c["network"].get(k) for k in ("mode", "name", "cidr", "gateway", "prefix")}
        s["running"] = c["name"] in self.threads and self.threads[c["name"]].is_alive()
        s["phases"] = c.get("phases", {})
        s["state"] = self._state(c, self._api(c) if live else None)
        return s

    def _state(self, c: dict, api: dict | None) -> str:
        st = c.get("status")
        if st in BUSY or st in ("failed", "interrupted", "destroy-failed"):
            return st
        if any(p.get("phase") == "failed" for p in c.get("phases", {}).values()):
            return "node-failed"
        if api is None:
            return "provisioned" if st == "provisioned" else (st or "unknown")
        want = c["control_planes"] + c["workers"]
        if api.get("reachable") and api.get("ready") == want:
            return "ready"
        return "bootstrapping" if not api.get("reachable") or api.get("ready", 0) < want else "ready"

    def detail(self, name: str) -> dict:
        c = self._get(name)
        api = self._api(c)
        s = self._summary(c)
        s["state"] = self._state(c, api)
        s["api"] = {k: v for k, v in api.items() if k != "nodes"}
        live = {n["name"]: n for n in api.get("nodes", [])}
        nodes = []
        for n in plan_nodes(c) if c.get("status") != "destroyed" else []:
            vm = {"exists": False}
            try:
                d = self.virt.conn.lookupByName(n["name"])
                vm = {"exists": True, "active": bool(d.isActive()), "uuid": d.UUIDString()}
            except Exception:  # noqa: BLE001 — not created (yet)
                pass
            nodes.append({**{k: n[k] for k in ("name", "role", "ip", "mac", "vcpus", "memory_mib", "disk_gib")},
                          "vm": vm, "k8s": live.get(n["name"]), "phase": c.get("phases", {}).get(n["name"])})
        s["nodes"] = nodes
        s["ssh_key"] = os.path.exists(os.path.join(self.root, name, "ssh", "id_ed25519"))
        s["password"] = c["secrets"]["password"]
        s["sizes"] = c["sizes"]
        return s

    def log(self, name: str, offset: int = 0) -> dict:
        self._get(name)
        path = os.path.join(self.root, name, "tofu.log")
        try:
            size = os.path.getsize(path)
        except OSError:
            return {"offset": 0, "text": ""}
        if offset > size or offset < 0:
            offset = 0
        if not offset and size > 200_000:  # first load: only the tail
            offset = size - 200_000
        with open(path, "rb") as f:
            f.seek(offset)
            data = f.read()
        return {"offset": offset + len(data), "text": data.decode("utf-8", "replace")}

    # ------------------------------------------------------------ Kubernetes API
    def _kreq(self, c: dict, method: str, path: str, timeout: float = 4.0, body: dict | None = None):
        pki = os.path.join(self.root, c["name"], "pki")
        ctx = ssl.create_default_context(cafile=os.path.join(pki, "ca.crt"))
        ctx.check_hostname = False  # the API cert is for the cluster's IPs; the CA pins it
        ctx.load_cert_chain(os.path.join(pki, "admin.crt"), os.path.join(pki, "admin.key"))
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(f"https://{c['endpoint']}:6443{path}", data=data, method=method,
                                     headers={"Content-Type": "application/json"} if data else {})
        # Straight to the cluster: never through HTTP(S)_PROXY from the service environment.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=ctx))
        with opener.open(req, timeout=timeout) as r:
            raw = r.read()
            return json.loads(raw) if raw[:1] in (b"{", b"[") else raw.decode()

    def _api(self, c: dict) -> dict:
        if c.get("status") in ("creating", "destroying") or not c.get("provisioned_once"):
            return {"reachable": False}
        hit = self._api_cache.get(c["name"])
        if hit and time.time() - hit[0] < 4:
            return hit[1]
        out: dict = {"reachable": False}
        try:
            nodes = self._kreq(c, "GET", "/api/v1/nodes", timeout=2)
            out = {"reachable": True, "nodes": [], "ready": 0}
            for it in nodes.get("items", []):
                conds = {x["type"]: x["status"] for x in it.get("status", {}).get("conditions", [])}
                labels = it["metadata"].get("labels", {})
                info = it.get("status", {}).get("nodeInfo", {})
                addr = next((a["address"] for a in it.get("status", {}).get("addresses", [])
                             if a["type"] == "InternalIP"), None)
                ready = conds.get("Ready") == "True"
                out["ready"] += ready
                out["nodes"].append({
                    "name": it["metadata"]["name"], "ready": ready, "ip": addr,
                    "roles": sorted(k.split("/", 1)[1] for k in labels if k.startswith("node-role.kubernetes.io/")),
                    "version": info.get("kubeletVersion"), "runtime": info.get("containerRuntimeVersion"),
                    "os": info.get("osImage"), "unschedulable": bool(it.get("spec", {}).get("unschedulable")),
                })
            ver = self._kreq(c, "GET", "/version", timeout=2)
            out["version"] = ver.get("gitVersion") if isinstance(ver, dict) else None
        except Exception as e:  # noqa: BLE001 — not up yet, network, TLS...
            out = {"reachable": False, "error": str(e)[:200]}
        self._api_cache[c["name"]] = (time.time(), out)
        return out

    # ------------------------------------------------------------ create
    def _free_cidr(self) -> str:
        used = []
        try:
            for n in self.virt.networks():
                if n.get("address") and n.get("netmask"):
                    try:
                        used.append(ipaddress.ip_network(f"{n['address']}/{n['netmask']}", strict=False))
                    except ValueError:
                        pass
        except Exception:  # noqa: BLE001
            pass
        for c in self.list():
            if c["network"].get("cidr"):
                used.append(ipaddress.ip_network(c["network"]["cidr"]))
        for third in range(150, 250):
            cand = ipaddress.ip_network(f"192.168.{third}.0/24")
            if not any(cand.overlaps(u) for u in used):
                return str(cand)
        return "192.168.150.0/24"

    def _report_url(self, c: dict) -> str | None:
        """Where nodes can POST progress: the host's address on the cluster network."""
        bind = self.cfg.get("BIND") or "0.0.0.0:9090"
        host, _, port = bind.rpartition(":")
        if host in ("127.0.0.1", "localhost", "[::1]") or bind.startswith("unix:"):
            return None
        scheme = "http" if (self.cfg.get("TLS") or "self-signed").lower() == "off" else "https"
        net = c["network"]
        addr = None
        if net["mode"] == "nat":
            addr = net["gateway"]
        else:
            sub = ipaddress.ip_network(f"{net['gateway']}/{net['prefix']}", strict=False)
            for b in self.info_bridges():
                if b["name"] == net["name"]:
                    for a in b.get("addresses", []):
                        ip = ipaddress.ip_address(a.split("/")[0])
                        if ip in sub:
                            addr = str(ip)
        return f"{scheme}://{addr}:{port}/api/k8s/report/{c['name']}" if addr else None

    def info_bridges(self) -> list[dict]:
        try:
            return self.virt.nic_sources()["bridges"]
        except Exception:  # noqa: BLE001
            return []

    def _validate(self, spec: dict) -> dict:
        name = (spec.get("name") or "").strip().lower()
        if not NAME_RE.match(name):
            raise K8sError("Name: 2–20 characters, lowercase letters, digits and '-', starting with a letter")
        if os.path.exists(os.path.join(self.root, name)):
            raise K8sError(f"A cluster named '{name}' already exists")
        ver = str(spec.get("kubernetes") or DEFAULT_KUBERNETES)
        if ver not in KUBERNETES_VERSIONS:
            raise K8sError(f"Kubernetes version must be one of {', '.join(KUBERNETES_VERSIONS)}")
        cps = int(spec.get("control_planes") or 1)
        if cps not in (1, 3):
            raise K8sError("Control planes: 1, or 3 for high availability")
        workers = int(spec.get("workers") if spec.get("workers") is not None else 2)
        if not 0 <= workers <= MAX_WORKERS:
            raise K8sError(f"Workers: 0 to {MAX_WORKERS}")
        cni = spec.get("cni") or "calico"
        if cni not in ("calico", "flannel"):
            raise K8sError("Network plugin: calico or flannel")

        sizes = {}
        for role, mins, dflt in (("controlplane", (2, 2048, 15), (2, 4096, 30)), ("worker", (1, 1024, 10), (2, 4096, 40))):
            s = spec.get("sizes", {}).get(role, {})
            v = {"vcpus": int(s.get("vcpus") or dflt[0]), "memory_mib": int(s.get("memory_mib") or dflt[1]),
                 "disk_gib": int(s.get("disk_gib") or dflt[2])}
            label = "Control plane" if role == "controlplane" else "Worker"
            if v["vcpus"] < mins[0] or v["vcpus"] > 64:
                raise K8sError(f"{label}: at least {mins[0]} vCPU" + (" (kubeadm requires 2)" if mins[0] == 2 else ""))
            if v["memory_mib"] < mins[1] or v["memory_mib"] > 1048576:
                raise K8sError(f"{label}: at least {mins[1]} MiB of memory")
            if v["disk_gib"] < mins[2] or v["disk_gib"] > 4096:
                raise K8sError(f"{label}: disk at least {mins[2]} GiB")
            sizes[role] = v

        pool = spec.get("pool") or "default"
        pools = {p["name"]: p for p in self.virt.pools()}
        if pool not in pools:
            raise K8sError(f"Storage pool '{pool}' not found")
        if not pools[pool].get("active"):
            raise K8sError(f"Storage pool '{pool}' is not active")

        n = spec.get("network") or {}
        mode = n.get("mode") or "nat"
        reserved = [ipaddress.ip_network(POD_CIDR), ipaddress.ip_network(SERVICE_CIDR)]
        if mode == "nat":
            try:
                sub = ipaddress.ip_network((n.get("cidr") or self._free_cidr()).strip(), strict=False)
            except ValueError:
                raise K8sError("Network: enter a subnet like 192.168.150.0/24") from None
            if sub.version != 4 or not 16 <= sub.prefixlen <= 24:
                raise K8sError("Network: an IPv4 subnet between /16 and /24")
            for net in self.virt.networks():
                try:
                    other = ipaddress.ip_network(f"{net['address']}/{net['netmask']}", strict=False)
                except (ValueError, TypeError, KeyError):
                    continue
                if sub.overlaps(other):
                    raise K8sError(f"{sub} overlaps the virtual network '{net['name']}' ({other})")
            gw = str(sub.network_address + NAT_GATEWAY)
            netc = {"mode": "nat", "name": f"k8s-{name}", "cidr": str(sub), "gateway": gw,
                    "prefix": sub.prefixlen, "dns": [gw]}
            libvirt_names = {x["name"] for x in self.virt.networks()}
            if netc["name"] in libvirt_names:
                raise K8sError(f"A virtual network named '{netc['name']}' already exists")
        elif mode == "bridge":
            br = (n.get("bridge") or "").strip()
            if br not in {b["name"] for b in self.info_bridges()}:
                raise K8sError("Pick a host bridge (create one under Host network)")
            try:
                first = ipaddress.ip_address((n.get("first_ip") or "").strip())
                prefix = int(n.get("prefix") or 24)
                gw = ipaddress.ip_address((n.get("gateway") or "").strip())
                sub = ipaddress.ip_network(f"{gw}/{prefix}", strict=False)
                dns = [str(ipaddress.ip_address(x.strip())) for x in
                       re.split(r"[,\s]+", n.get("dns") or str(gw)) if x.strip()]
            except ValueError:
                raise K8sError("Bridge network: enter the first address, prefix length, gateway and DNS") from None
            if first.version != 4 or first not in sub:
                raise K8sError(f"First address {first} is not in {sub}")
            netc = {"mode": "bridge", "name": br, "cidr": str(sub), "gateway": str(gw), "prefix": prefix,
                    "first_ip": str(first), "dns": dns or [str(gw)]}
        else:
            raise K8sError("Network mode: nat or bridge")
        if any(sub.overlaps(r) for r in reserved):
            raise K8sError(f"{sub} overlaps the cluster's pod ({POD_CIDR}) or service ({SERVICE_CIDR}) network")

        img = spec.get("image") or DEFAULT_IMAGE
        if img in IMAGES:
            image = {"id": img, "source": IMAGES[img]["url"]}
        else:
            src = img.strip()
            if not (src.startswith(("https://", "http://")) or (src.startswith("/") and os.path.isfile(src))):
                raise K8sError("Image: choose Ubuntu 24.04, or give an https:// URL or a local file path")
            image = {"id": "custom", "source": src}

        keys = [k.strip() for k in (spec.get("ssh_keys") or "").splitlines() if k.strip()]
        for k in keys:
            if not SSH_KEY_RE.match(k):
                raise K8sError(f"Not an SSH public key: {k[:40]}…")

        c = {
            "name": name, "kubernetes": ver, "control_planes": cps, "workers": workers, "cni": cni,
            "local_path": bool(spec.get("local_path", True)), "sizes": sizes, "pool": pool, "network": netc,
            "image": image, "ssh_keys": keys, "autostart": bool(spec.get("autostart", True)),
        }
        c["endpoint"] = endpoint_for(c)
        nodes = plan_nodes(c)  # raises if the plan doesn't fit the subnet
        existing = set()
        try:
            existing = {d.name() for d in self.virt.conn.listAllDomains()}
        except Exception:  # noqa: BLE001
            pass
        clash = [x["name"] for x in nodes if x["name"] in existing]
        if clash:
            raise K8sError(f"Machines already exist with these names: {', '.join(clash)}")
        return c

    def create(self, spec: dict) -> dict:
        if not tofu_path(self.cfg):
            raise K8sError("OpenTofu (tofu) is not installed on this host")
        with self.lock:
            c = self._validate(spec)
            d = os.path.join(self.root, c["name"])
            os.makedirs(self.root, mode=0o750, exist_ok=True)
            os.makedirs(d, mode=0o700)
            try:
                pki = os.path.join(d, "pki")
                make_ca(pki)
                make_admin_cert(pki)
                c["secrets"] = {
                    "token": f"{_rand(6)}.{_rand(16)}",
                    "cert_key": secrets.token_hex(32),
                    "ca_hash": ca_hash(os.path.join(pki, "ca.crt")),
                    "password": _rand(16, string.ascii_letters + string.digits),
                    "report_token": secrets.token_urlsafe(24),
                    "instance": _rand(8),
                }
                c["ssh_public_key"] = make_ssh_key(os.path.join(d, "ssh"))
                c["report_url"] = self._report_url(c)
                c.update(status="creating", message="Queued", created=int(time.time()), phases={},
                         provisioned_once=False)
                self._save(c)
                shutil.copy(os.path.join(TEMPLATE_DIR, "main.tf"), os.path.join(d, "main.tf"))
            except Exception:
                shutil.rmtree(d, ignore_errors=True)
                raise
        self._start(c["name"], "apply")
        return self._summary(self._get(c["name"]), live=False)

    # ------------------------------------------------------------ operations
    def scale(self, name: str, workers: int) -> dict:
        workers = int(workers)
        if not 0 <= workers <= MAX_WORKERS:
            raise K8sError(f"Workers: 0 to {MAX_WORKERS}")
        with self.lock:
            c = self._get(name)
            if c["status"] in BUSY:
                raise K8sError("The cluster is busy — wait for the current operation to finish")
            old = c["workers"]
            if workers == old:
                return self._summary(c, live=False)
            trial = {**c, "workers": workers}
            plan_nodes(trial)  # validate addresses
            removed = [f"{name}-w{i}" for i in range(workers + 1, old + 1)]
            c.update(workers=workers, status="updating", message="Queued")
            for r in removed:
                c.get("phases", {}).pop(r, None)
            self._save(c)
        self._start(name, "apply", remove_nodes=removed)
        return self._summary(self._get(name), live=False)

    def retry(self, name: str) -> dict:
        with self.lock:
            c = self._get(name)
            if c["status"] in BUSY and self._running(name):
                raise K8sError("The cluster is busy")
            action = "destroy" if c["status"] == "destroy-failed" else "apply"
            c.update(status="destroying" if action == "destroy" else ("updating" if c.get("provisioned_once") else "creating"),
                     message="Queued")
            self._save(c)
        self._start(name, action)
        return self._summary(self._get(name), live=False)

    def destroy(self, name: str) -> dict:
        with self.lock:
            c = self._get(name)
            if c["status"] in BUSY and self._running(name):
                raise K8sError("The cluster is busy — wait for the current operation to finish")
            c.update(status="destroying", message="Queued")
            self._save(c)
        self._start(name, "destroy")
        return {"ok": True}

    def forget(self, name: str) -> None:
        """Drop VirtDeck's record without touching libvirt (for a cluster removed by hand)."""
        with self.lock:
            self._get(name)
            if self._running(name):
                raise K8sError("The cluster is busy")
            shutil.rmtree(self._dir(name))

    def kubeconfig(self, name: str) -> str:
        c = self._get(name)
        pki = os.path.join(self.root, name, "pki")

        def b64(f: str) -> str:
            with open(os.path.join(pki, f), "rb") as fh:
                return base64.b64encode(fh.read()).decode()
        user = f"virtdeck-admin@{name}"
        # Standard kubeconfig layout (what `kubectl config view --raw` prints), to paste on a client.
        return (
            "apiVersion: v1\n"
            "kind: Config\n"
            "clusters:\n"
            f"- name: {name}\n"
            "  cluster:\n"
            f"    server: https://{c['endpoint']}:6443\n"
            f"    certificate-authority-data: {b64('ca.crt')}\n"
            "contexts:\n"
            f"- name: {name}\n"
            "  context:\n"
            f"    cluster: {name}\n"
            f"    user: {user}\n"
            f"current-context: {name}\n"
            "users:\n"
            f"- name: {user}\n"
            "  user:\n"
            f"    client-certificate-data: {b64('admin.crt')}\n"
            f"    client-key-data: {b64('admin.key')}\n"
        )

    def ssh_private_key(self, name: str) -> str:
        self._get(name)
        try:
            with open(os.path.join(self.root, name, "ssh", "id_ed25519")) as f:
                return f.read()
        except OSError:
            raise K8sError("This cluster has no generated SSH key") from None

    def project_zip(self, name: str) -> bytes:
        """main.tf + tfvars + bootstrap.sh, to run or inspect OpenTofu by hand."""
        c = self._get(name)
        d = os.path.join(self.root, name)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for f in ("main.tf", "terraform.tfvars.json"):
                p = os.path.join(d, f)
                if os.path.exists(p):
                    z.write(p, f"{name}/{f}")
            z.write(os.path.join(TEMPLATE_DIR, "bootstrap.sh"), f"{name}/bootstrap.sh")
            z.writestr(f"{name}/README.txt", (
                f"OpenTofu project for the Kubernetes cluster '{name}', generated by VirtDeck.\n\n"
                "terraform.tfvars.json contains secrets (CA key, join token, node password): keep it safe.\n"
                "bootstrap.sh is embedded in the tfvars as cloud-init; the copy is here for reading.\n\n"
                "  tofu init && tofu plan\n\n"
                "The state (terraform.tfstate) stays on the VirtDeck host; don't apply this copy against the same\n"
                "libvirt host while VirtDeck still manages the cluster.\n"))
            z.writestr(f"{name}/kubeconfig", self.kubeconfig(name))
        _ = c
        return buf.getvalue()

    def report(self, name: str, token: str, data: dict) -> None:
        c = self._get(name)
        if not token or not hmac.compare_digest(token, c["secrets"]["report_token"]):
            raise PermissionError("bad token")
        node = str(data.get("node", ""))[:64]
        if not node.startswith(name + "-"):
            raise K8sError("unknown node")
        phase = re.sub(r"[^a-z-]", "", str(data.get("phase", "")))[:20]
        detail = str(data.get("detail", ""))[-3000:]
        with self.lock:
            c = self._get(name)
            c.setdefault("phases", {})[node] = {"phase": phase, "detail": detail, "at": int(time.time())}
            self._save(c)
        self._log(name, f"[{time.strftime('%H:%M:%S')}] node {node}: {phase}{' — ' + detail if detail and phase != 'failed' else ''}")
        if phase == "failed":
            self._log(name, f"----- {node} failed -----\n{detail}\n-----")
        self._api_cache.pop(name, None)

    # ------------------------------------------------------------ the worker thread
    def _running(self, name: str) -> bool:
        t = self.threads.get(name)
        return bool(t and t.is_alive())

    def _start(self, name: str, action: str, **kw) -> None:
        if self._running(name):
            raise K8sError("The cluster is busy")
        t = threading.Thread(target=self._job, args=(name, action), kwargs=kw, daemon=True, name=f"k8s-{name}")
        self.threads[name] = t
        t.start()

    def _job(self, name: str, action: str, remove_nodes: list[str] | None = None) -> None:
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        self._log(name, f"\n===== {stamp} · {action} =====")
        try:
            if action == "apply":
                self._apply(name, remove_nodes or [])
            else:
                self._destroy(name)
        except Exception as e:  # noqa: BLE001 — reported in the UI
            self._log(name, f"ERROR: {e}")
            try:
                self._update(name, status="destroy-failed" if action == "destroy" else "failed", message=str(e)[:500])
            except K8sError:
                pass
        finally:
            self._api_cache.pop(name, None)

    def _tofu(self, name: str, *args: str) -> None:
        exe = tofu_path(self.cfg)
        if not exe:
            raise K8sError("OpenTofu (tofu) is not installed on this host")
        d = os.path.join(self.root, name)
        env = dict(os.environ, TF_IN_AUTOMATION="1", TF_INPUT="0", CHECKPOINT_DISABLE="1",
                   TF_PLUGIN_CACHE_DIR=os.path.join(self.root, ".plugin-cache"))
        env.setdefault("HOME", self.root)
        os.makedirs(env["TF_PLUGIN_CACHE_DIR"], exist_ok=True)
        self._log(name, f"$ tofu {' '.join(args)}")
        with open(os.path.join(d, "tofu.log"), "a") as log:
            p = subprocess.Popen([exe, *args], cwd=d, env=env, stdout=log, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL)
            rc = p.wait()
        if rc:
            raise K8sError(f"tofu {args[0]} failed (exit {rc}) — see the log")

    def _base_image(self, name: str, c: dict) -> str:
        src = c["image"]["source"]
        if not src.startswith(("http://", "https://")):
            return src
        cache = os.path.join(self.root, ".images")
        os.makedirs(cache, exist_ok=True)
        fn = hashlib.sha1(src.encode()).hexdigest()[:10] + "-" + os.path.basename(src.split("?")[0])
        path = os.path.join(cache, fn)
        if os.path.exists(path):
            return path
        self._update(name, message="Downloading the base image")
        self._log(name, f"Downloading {src}")
        tmp = path + ".part"
        req = urllib.request.Request(src, headers={"User-Agent": "VirtDeck"})
        with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            got, last = 0, -10
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                got += len(chunk)
                pct = int(got * 100 / total) if total else -1
                if total and pct >= last + 10:
                    last = pct - pct % 10
                    self._log(name, f"  {pct}% of {total >> 20} MiB")
                    self._update(name, message=f"Downloading the base image · {pct}%")
        os.replace(tmp, path)
        self._log(name, f"Saved {path}")
        return path

    def _write_tfvars(self, name: str, c: dict, base_image: str) -> None:
        d = os.path.join(self.root, name)
        with open(os.path.join(TEMPLATE_DIR, "bootstrap.sh")) as f:
            bootstrap = f.read()
        with open(os.path.join(d, "pki", "ca.crt")) as f:
            ca_crt = f.read()
        with open(os.path.join(d, "pki", "ca.key")) as f:
            ca_key = f.read()
        files = {"bootstrap": bootstrap, "ca_crt": ca_crt, "ca_key": ca_key}
        nodes = {}
        for n in plan_nodes(c):
            ci = node_cloud_init(c, n, files)
            nodes[n["name"]] = {"role": n["role"], "ip": n["ip"], "mac": n["mac"], "vcpus": n["vcpus"],
                                "memory_mib": n["memory_mib"], "disk_gib": n["disk_gib"], **ci}
        net = c["network"]
        tfvars = {
            "libvirt_uri": self.cfg.get("LIBVIRT_URI") or "qemu:///system",
            "cluster_name": name,
            "pool": c["pool"],
            "base_image": base_image,
            "network": {"mode": net["mode"], "name": net["name"], "gateway": net["gateway"], "prefix": net["prefix"]},
            "nodes": nodes,
            "autostart": c.get("autostart", True),
        }
        p = os.path.join(d, "terraform.tfvars.json")
        with open(p + ".tmp", "w") as f:
            json.dump(tfvars, f, indent=1)
        os.chmod(p + ".tmp", 0o600)
        os.replace(p + ".tmp", p)

    def _apply(self, name: str, remove_nodes: list[str]) -> None:
        c = self._get(name)
        if remove_nodes and c.get("provisioned_once"):
            self._update(name, message=f"Removing {', '.join(remove_nodes)} from Kubernetes")
            for n in remove_nodes:
                try:
                    self._kreq(c, "DELETE", f"/api/v1/nodes/{n}", timeout=10)
                    self._log(name, f"Deleted node {n} from Kubernetes (its pods are rescheduled)")
                except Exception as e:  # noqa: BLE001 — the VM goes anyway
                    self._log(name, f"Could not delete node {n} from Kubernetes: {e}")
        base = self._base_image(name, c)
        self._write_tfvars(name, c, base)
        self._update(name, message="tofu init")
        with self._init_lock:  # the shared plugin cache doesn't like parallel inits
            self._tofu(name, "init", "-input=false", "-no-color")
        self._update(name, message="tofu apply — creating networks, volumes and machines")
        self._tofu(name, "apply", "-input=false", "-auto-approve", "-no-color")
        self._update(name, status="provisioned", provisioned_once=True,
                     message="Machines are up; the nodes are installing Kubernetes (a few minutes)")
        self._log(name, "OpenTofu finished. The nodes now install Kubernetes via cloud-init; progress follows.")

    def _destroy(self, name: str) -> None:
        d = os.path.join(self.root, name)
        if os.path.exists(os.path.join(d, "terraform.tfstate")):
            c = self._get(name)
            tfv = os.path.join(d, "terraform.tfvars.json")
            if not os.path.exists(tfv):
                self._write_tfvars(name, c, c["image"]["source"])
            with self._init_lock:
                self._tofu(name, "init", "-input=false", "-no-color")
            self._update(name, message="tofu destroy")
            self._tofu(name, "destroy", "-input=false", "-auto-approve", "-no-color")
        shutil.rmtree(d, ignore_errors=True)
        self.threads.pop(name, None)
