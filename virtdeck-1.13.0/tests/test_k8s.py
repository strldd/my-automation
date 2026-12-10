"""Kubernetes clusters: OpenTofu project, PKI, address plan, cloud-init, lifecycle with a fake tofu."""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from virtdeck import k8s  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA = os.path.join(HERE, "data", "libvirt-provider-schema.json")
HAVE_OPENSSL = bool(shutil.which("openssl"))


class FakeConn:
    def __init__(self):
        self.domains = {}

    def lookupByName(self, name):
        if name not in self.domains:
            raise Exception("no domain")
        return self.domains[name]

    def listAllDomains(self):
        return list(self.domains.values())


class FakeVirt:
    def __init__(self):
        self.conn = FakeConn()
        self.nets = [{"name": "default", "address": "192.168.122.1", "netmask": "255.255.255.0"}]

    def networks(self):
        return self.nets

    def pools(self):
        return [{"name": "default", "active": True, "available": 10 << 40}]

    def nic_sources(self):
        return {"bridges": [{"name": "br0", "addresses": ["10.20.0.2/24"]}]}


def spec(**kw):
    s = {"name": "lab", "kubernetes": "1.36", "control_planes": 1, "workers": 2, "cni": "calico",
         "network": {"mode": "nat", "cidr": "192.168.150.0/24"}, "image": "ubuntu-24.04"}
    s.update(kw)
    return s


def cluster(**kw):
    """A validated cluster dict with dummy secrets (no openssl needed)."""
    m = k8s.Clusters(FakeVirt(), {}, root=tempfile.mkdtemp())
    c = m._validate(spec(**kw))
    c["secrets"] = {"token": "abcdef.0123456789abcdef", "cert_key": "00" * 32, "ca_hash": "sha256:" + "ab" * 32,
                    "password": "pw", "report_token": "rt", "instance": "i1"}
    c["ssh_public_key"] = "ssh-ed25519 AAAA test"
    c["report_url"] = "https://192.168.150.1:9090/api/k8s/report/lab"
    return c


# ---------------------------------------------------------------- OpenTofu project
class TestTofuProject(unittest.TestCase):
    """main.tf only uses attributes that exist in the libvirt provider 0.9 schema."""

    @classmethod
    def setUpClass(cls):
        try:
            import hcl2  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("python-hcl2 not installed")
        with open(os.path.join(k8s.TEMPLATE_DIR, "main.tf")) as f:
            cls.tf = hcl2.load(f)
        with open(SCHEMA) as f:
            cls.schema = json.load(f)

    def walk(self, rtype, obj, prefix, bad):
        if isinstance(obj, list):
            for x in obj:
                self.walk(rtype, x, prefix, bad)
            return
        if not isinstance(obj, dict):
            return
        for k, v in obj.items():
            k = k.strip('"')
            if k in ("for_each", "count", "depends_on", "lifecycle", "__is_block__") or k.startswith("__"):
                continue
            path = f"{prefix}.{k}" if prefix else k
            if path not in self.schema[rtype]:
                bad.append(f"{rtype}: {path}")
                continue
            self.walk(rtype, v, path, bad)

    def test_attributes_exist_in_provider_schema(self):
        bad = []
        n = 0
        for block in self.tf["resource"]:
            for rtype, insts in block.items():
                rtype = rtype.strip('"')
                for _, body in insts.items():
                    n += 1
                    self.walk(rtype, body, "", bad)
        self.assertGreaterEqual(n, 6)
        self.assertEqual(bad, [], "attributes not in the provider schema")

    def test_expressions_in_nested_objects_also_checked(self):
        # hcl2 keeps object literals inside ${...} as strings; check the ones we rely on by text
        src = open(os.path.join(k8s.TEMPLATE_DIR, "main.tf")).read()
        for path in ("devices.interfaces.source.network.network", "devices.interfaces.source.bridge.bridge",
                     "devices.interfaces.mac.address", "devices.channels.source.unix.mode",
                     "devices.channels.target.virt_io.name", "devices.graphics.vnc.auto_port"):
            self.assertIn(path, self.schema["libvirt_domain"], path)
        self.assertNotIn("type  = \"network\"", src)  # interfaces have no `type` in 0.9

    def test_provider_pinned_to_0_9(self):
        src = open(os.path.join(k8s.TEMPLATE_DIR, "main.tf")).read()
        self.assertIn('source  = "dmacvicar/libvirt"', src)
        self.assertIn('version = "~> 0.9.9"', src)


# ---------------------------------------------------------------- PKI
@unittest.skipUnless(HAVE_OPENSSL, "openssl not installed")
class TestPki(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        k8s.make_ca(self.d)
        k8s.make_admin_cert(self.d)

    def test_ca_hash_matches_kubeadm_recipe(self):
        # the recipe from the kubeadm docs: openssl x509 -pubkey | openssl rsa -pubin -outform der | sha256sum
        crt = os.path.join(self.d, "ca.crt")
        pipe = subprocess.run(f"openssl x509 -pubkey -in {crt} | openssl rsa -pubin -outform der 2>/dev/null | sha256sum",
                              shell=True, capture_output=True, text=True).stdout.split()[0]
        self.assertEqual(k8s.ca_hash(crt), "sha256:" + pipe)

    def test_admin_cert_signed_by_ca_in_system_masters(self):
        r = subprocess.run(["openssl", "verify", "-CAfile", os.path.join(self.d, "ca.crt"),
                            os.path.join(self.d, "admin.crt")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        subj = subprocess.run(["openssl", "x509", "-noout", "-subject", "-ext", "extendedKeyUsage",
                               "-in", os.path.join(self.d, "admin.crt")], capture_output=True, text=True).stdout
        self.assertIn("O = system:masters", subj)
        self.assertIn("TLS Web Client Authentication", subj)

    def test_ca_is_a_ca_and_keys_private(self):
        txt = subprocess.run(["openssl", "x509", "-noout", "-text", "-in", os.path.join(self.d, "ca.crt")],
                             capture_output=True, text=True).stdout
        self.assertIn("CA:TRUE", txt)
        self.assertIn("Certificate Sign", txt)
        for f in ("ca.key", "admin.key"):
            self.assertEqual(stat.S_IMODE(os.stat(os.path.join(self.d, f)).st_mode), 0o600)


# ---------------------------------------------------------------- address plan
class TestPlan(unittest.TestCase):
    def test_nat_single(self):
        c = cluster()
        nodes = k8s.plan_nodes(c)
        self.assertEqual([(n["name"], n["ip"], n["boot_role"]) for n in nodes],
                         [("lab-cp1", "192.168.150.11", "init"), ("lab-w1", "192.168.150.21", "worker"),
                          ("lab-w2", "192.168.150.22", "worker")])
        self.assertEqual(c["endpoint"], "192.168.150.11")
        self.assertEqual(c["network"]["gateway"], "192.168.150.1")
        self.assertEqual(c["network"]["name"], "k8s-lab")

    def test_nat_ha_uses_vip(self):
        c = cluster(control_planes=3, workers=1)
        self.assertEqual(c["endpoint"], "192.168.150.5")
        roles = [(n["name"], n["boot_role"]) for n in k8s.plan_nodes(c)]
        self.assertEqual(roles, [("lab-cp1", "init"), ("lab-cp2", "controlplane"), ("lab-cp3", "controlplane"),
                                 ("lab-w1", "worker")])

    def test_bridge_sequential_from_first_ip(self):
        c = cluster(control_planes=3, workers=2, network={"mode": "bridge", "bridge": "br0", "first_ip": "10.20.0.200",
                                                         "prefix": 24, "gateway": "10.20.0.1", "dns": "1.1.1.1, 9.9.9.9"})
        self.assertEqual(c["endpoint"], "10.20.0.200")
        self.assertEqual([n["ip"] for n in k8s.plan_nodes(c)],
                         ["10.20.0.201", "10.20.0.202", "10.20.0.203", "10.20.0.204", "10.20.0.205"])
        self.assertEqual(c["network"]["dns"], ["1.1.1.1", "9.9.9.9"])

    def test_bridge_overflow_rejected(self):
        with self.assertRaisesRegex(k8s.K8sError, "not a usable address"):
            cluster(workers=10, network={"mode": "bridge", "bridge": "br0", "first_ip": "10.20.0.250",
                                         "prefix": 24, "gateway": "10.20.0.1"})

    def test_macs_stable_and_unique(self):
        c = cluster(workers=20)
        macs = [n["mac"] for n in k8s.plan_nodes(c)]
        self.assertEqual(len(set(macs)), len(macs))
        self.assertEqual(macs, [n["mac"] for n in k8s.plan_nodes(c)])
        self.assertTrue(all(m.startswith("52:54:00:") for m in macs))


class TestValidate(unittest.TestCase):
    def check(self, msg, **kw):
        with self.assertRaisesRegex(k8s.K8sError, msg):
            cluster(**kw)

    def test_errors(self):
        self.check("Name", name="Lab!")
        self.check("Control planes", control_planes=2)
        self.check("Workers", workers=51)
        self.check("version", kubernetes="1.20")
        self.check("overlaps the virtual network 'default'", network={"mode": "nat", "cidr": "192.168.122.0/24"})
        self.check("pod", network={"mode": "nat", "cidr": "10.244.5.0/24"})
        self.check("between /16 and /24", network={"mode": "nat", "cidr": "192.168.150.0/28"})
        self.check("host bridge", network={"mode": "bridge", "bridge": "nope", "first_ip": "1.2.3.4", "gateway": "1.2.3.1"})
        self.check("kubeadm requires 2", sizes={"controlplane": {"vcpus": 1}})
        self.check("Not an SSH public key", ssh_keys="hello")
        self.check("Image", image="ftp://x")

    def test_machine_name_clash(self):
        v = FakeVirt()
        v.conn.domains["lab-w1"] = type("D", (), {"name": lambda self: "lab-w1"})()
        with self.assertRaisesRegex(k8s.K8sError, "lab-w1"):
            k8s.Clusters(v, {}, root=tempfile.mkdtemp())._validate(spec())

    def test_free_cidr_skips_used(self):
        v = FakeVirt()
        v.nets.append({"name": "x", "address": "192.168.150.1", "netmask": "24"})
        self.assertEqual(k8s.Clusters(v, {}, root=tempfile.mkdtemp())._free_cidr(), "192.168.151.0/24")


# ---------------------------------------------------------------- cloud-init
class TestCloudInit(unittest.TestCase):
    files = {"bootstrap": "#!/bin/bash\n", "ca_crt": "CRT", "ca_key": "KEY"}

    def ci(self, c, idx):
        n = k8s.plan_nodes(c)[idx]
        out = k8s.node_cloud_init(c, n, self.files)
        self.assertTrue(out["user_data"].startswith("#cloud-config\n"))
        ud = json.loads(out["user_data"].split("\n", 1)[1])
        return n, ud, {f["path"]: f for f in ud["write_files"]}, out

    def env(self, wf):
        import shlex
        return dict(shlex.split(line)[0].split("=", 1) for line in wf["/etc/virtdeck-k8s/env"]["content"].splitlines())

    def test_init_node(self):
        c = cluster()
        n, ud, wf, out = self.ci(c, 0)
        self.assertEqual(wf["/etc/kubernetes/pki/ca.key"]["permissions"], "0600")
        env = self.env(wf)
        self.assertEqual((env["ROLE"], env["NODE_IP"], env["ENDPOINT"], env["VIP"]), ("init", "192.168.150.11", "192.168.150.11", ""))
        self.assertEqual(env["CERT_KEY"], "00" * 32)
        docs = [json.loads(d) for d in wf["/etc/virtdeck-k8s/kubeadm-init.yaml"]["content"].split("\n---\n")]
        self.assertEqual([d["kind"] for d in docs], ["InitConfiguration", "ClusterConfiguration"])
        self.assertTrue(all(d["apiVersion"] == "kubeadm.k8s.io/v1beta4" for d in docs))
        self.assertEqual(docs[0]["bootstrapTokens"][0]["token"], "abcdef.0123456789abcdef")
        self.assertEqual(docs[1]["controlPlaneEndpoint"], "192.168.150.11:6443")
        self.assertEqual(docs[1]["networking"]["podSubnet"], k8s.POD_CIDR)
        self.assertNotIn("/etc/virtdeck-k8s/kube-vip.yaml", wf)
        self.assertEqual(ud["users"][0]["ssh_authorized_keys"], ["ssh-ed25519 AAAA test"])
        self.assertIn("instance-id: lab-cp1-i1", out["meta_data"])
        nc = json.loads(out["net_config"])
        eth = nc["ethernets"]["eth0"]
        self.assertEqual((eth["match"]["macaddress"], eth["addresses"], eth["routes"][0]["via"]),
                         (n["mac"], ["192.168.150.11/24"], "192.168.150.1"))

    def test_worker_gets_no_ca_key(self):
        c = cluster()
        _, _, wf, _ = self.ci(c, 1)
        self.assertNotIn("/etc/kubernetes/pki/ca.key", wf)
        self.assertNotIn("/etc/virtdeck-k8s/kubeadm-init.yaml", wf)
        env = self.env(wf)
        self.assertEqual((env["ROLE"], env["CERT_KEY"]), ("worker", ""))

    def test_ha_control_planes_get_kube_vip(self):
        c = cluster(control_planes=3)
        _, _, wf, _ = self.ci(c, 1)
        self.assertEqual(self.env(wf)["ROLE"], "controlplane")
        pod = json.loads(wf["/etc/virtdeck-k8s/kube-vip.yaml"]["content"])
        envs = {e["name"]: e.get("value") for e in pod["spec"]["containers"][0]["env"]}
        self.assertEqual((envs["address"], envs["cp_enable"], envs["vip_arp"], envs["vip_interface"]),
                         ("192.168.150.5", "true", "true", "eth0"))
        self.assertEqual(pod["spec"]["volumes"][0]["hostPath"]["path"], "__KUBECONFIG__")
        self.assertTrue(pod["spec"]["containers"][0]["image"].endswith(k8s.KUBE_VIP_VERSION))

    def test_env_quotes_safely(self):
        c = cluster()
        c["secrets"]["password"] = "x'; rm -rf /"
        c["report_url"] = "https://h:1/a b"
        _, _, wf, _ = self.ci(c, 0)
        self.assertEqual(self.env(wf)["REPORT_URL"], "https://h:1/a b")


# ---------------------------------------------------------------- bootstrap.sh control flow
class TestBootstrapScript(unittest.TestCase):
    """Runs bootstrap.sh with every system command stubbed, paths moved into a scratch root."""

    STUBS = {
        "apt-get": "exit 0", "apt-mark": "exit 0", "systemctl": "exit 0", "modprobe": "exit 0", "sysctl": "exit 0",
        "swapoff": "exit 0", "gpg": "cat >/dev/null", "install": "exit 0", "id": "exit 1",
        "containerd": 'echo "    SystemdCgroup = false"; echo "    sandbox_image = \\"registry.k8s.io/pause:3.8\\""',
        "curl": 'for a; do case $prev in -o) : > "$a";; esac; prev=$a; done; '
                '[ -n "${FAIL_CURL:-}" ] && exit 22; exit 0',
        "kubeadm": 'echo "kubeadm $*" >> "$T/calls"; case "$1 $2" in "version -o") echo v1.36.4;; '
                   '"config images") [ "$3" = list ] && echo registry.k8s.io/pause:3.10;; esac; '
                   '[ "$1" = join ] && [ -n "${JOIN_FAILS:-}" ] && exit 1; exit 0',
        "kubectl": 'echo "kubectl $*" >> "$T/calls"; exit 0',
        "python3": 'cat > /dev/null; echo "report $*" >> "$T/calls"',
        "sleep": "exit 0",
    }

    def run_role(self, role, extra=None):
        t = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, t)
        bindir = os.path.join(t, "bin")
        os.makedirs(bindir)
        for name, body in self.STUBS.items():
            p = os.path.join(bindir, name)
            with open(p, "w") as f:
                f.write(f"#!/bin/bash\n{body}\n")
            os.chmod(p, 0o755)
        for d in ("etc/virtdeck-k8s", "etc/kubernetes/manifests", "etc/containerd", "etc/apt/sources.list.d",
                  "etc/modules-load.d", "etc/sysctl.d", "etc/default", "var/log", "tmp"):
            os.makedirs(os.path.join(t, d), exist_ok=True)
        with open(os.path.join(t, "etc/fstab"), "w") as f:
            f.write("/swap.img none swap sw 0 0\n")
        env = {"ROLE": role, "NODE": "lab-cp1", "NODE_IP": "10.0.0.11", "K8S_MINOR": "1.36", "ENDPOINT": "10.0.0.11",
               "VIP": "", "TOKEN": "abcdef.0123456789abcdef", "CA_HASH": "sha256:00", "CERT_KEY": "11",
               "POD_CIDR": "10.244.0.0/16", "CNI": "calico", "WORKERS": "0", "LOCAL_PATH": "1",
               "CALICO_VERSION": "v3.33.1", "FLANNEL_VERSION": "v0.28.11", "LOCAL_PATH_VERSION": "v0.0.38",
               "REPORT_URL": "https://x/report", "REPORT_TOKEN": "t", **(extra or {})}
        import shlex
        with open(os.path.join(t, "etc/virtdeck-k8s/env"), "w") as f:
            f.write("".join(f"{k}={shlex.quote(v)}\n" for k, v in env.items()))
        with open(os.path.join(t, "etc/virtdeck-k8s/kubeadm-init.yaml"), "w") as f:
            f.write('{"kubernetesVersion": "__KVER__"}\n')
        with open(os.path.join(t, "etc/virtdeck-k8s/kube-vip.yaml"), "w") as f:
            f.write("path: __KUBECONFIG__\n")
        src = open(os.path.join(k8s.TEMPLATE_DIR, "bootstrap.sh")).read()
        import re
        src = re.sub(r"(?<![\w.])/(etc|var/log|tmp|root|home)/", lambda m: f"{t}{m.group(0)}", src)
        script = os.path.join(t, "bootstrap.sh")
        with open(script, "w") as f:
            f.write(src)
        r = subprocess.run(["bash", script], capture_output=True, text=True, timeout=60,
                           env={"PATH": f"{bindir}:/usr/bin:/bin", "T": t, **{k: v for k, v in (extra or {}).items() if k in ("JOIN_FAILS", "FAIL_CURL")}})
        calls = open(os.path.join(t, "calls")).read() if os.path.exists(os.path.join(t, "calls")) else ""
        return r, calls, t

    def test_init_single_node(self):
        r, calls, t = self.run_role("init")
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
        self.assertIn("kubeadm init --config", calls)
        self.assertIn("kubectl apply --server-side --force-conflicts -f", calls)
        self.assertIn("kubectl taint nodes --all node-role.kubernetes.io/control-plane-", calls)
        self.assertIn("local-path-provisioner/v0.0.38", calls)
        self.assertIn("report - ready", calls)
        self.assertIn('"v1.36.4"', open(os.path.join(t, "etc/virtdeck-k8s/kubeadm-init.yaml")).read())
        cfg = open(os.path.join(t, "etc/containerd/config.toml")).read()
        self.assertIn("SystemdCgroup = true", cfg)
        self.assertIn('sandbox_image = "registry.k8s.io/pause:3.10"', cfg)
        self.assertIn("#/swap.img", open(os.path.join(t, "etc/fstab")).read())
        self.assertIn("--node-ip=10.0.0.11", open(os.path.join(t, "etc/default/kubelet")).read())

    def test_init_ha_writes_kube_vip_then_switches_to_admin_conf(self):
        r, calls, t = self.run_role("init", {"VIP": "10.0.0.5", "WORKERS": "2", "CNI": "flannel"})
        self.assertEqual(r.returncode, 0, r.stdout[-2000:])
        self.assertIn(f"{t}/etc/kubernetes/admin.conf", open(os.path.join(t, "etc/kubernetes/manifests/kube-vip.yaml")).read())
        self.assertIn("kube-flannel.yml", calls)
        self.assertNotIn("taint", calls)

    def test_worker_join(self):
        r, calls, _ = self.run_role("worker", {"NODE": "lab-w1"})
        self.assertEqual(r.returncode, 0, r.stdout[-2000:])
        self.assertIn("kubeadm join 10.0.0.11:6443 --token abcdef.0123456789abcdef --discovery-token-ca-cert-hash sha256:00 --node-name lab-w1", calls)
        self.assertNotIn("--control-plane", calls)

    def test_controlplane_join(self):
        r, calls, t = self.run_role("controlplane", {"NODE": "lab-cp2", "VIP": "10.0.0.5"})
        self.assertEqual(r.returncode, 0, r.stdout[-2000:])
        self.assertIn("--control-plane --certificate-key 11 --apiserver-advertise-address 10.0.0.11", calls)
        self.assertTrue(os.path.exists(os.path.join(t, "etc/kubernetes/manifests/kube-vip.yaml")))

    def test_failure_is_reported_and_exits_nonzero(self):
        r, calls, _ = self.run_role("worker", {"NODE": "lab-w1", "JOIN_FAILS": "1"})
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(calls.count("kubeadm join"), 30)  # retried
        self.assertIn("report - failed line", calls)


# ---------------------------------------------------------------- lifecycle with a fake tofu
FAKE_TOFU = textwrap.dedent("""\
    #!/bin/bash
    echo "fake tofu $*"
    case $1 in
      version) echo '{"terraform_version":"1.13.11"}';;
      init) mkdir -p .terraform;;
      apply) [ -f "$FAKE_FAIL" ] && { echo "Error: boom"; exit 1; }
             python3 -c 'import json;v=json.load(open("terraform.tfvars.json"));print("nodes:", sorted(v["nodes"]))'
             cp terraform.tfvars.json applied.json; echo '{}' > terraform.tfstate;;
      destroy) rm -f terraform.tfstate;;
    esac
    """)


@unittest.skipUnless(HAVE_OPENSSL, "openssl not installed")
class TestLifecycle(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        self.tofu = os.path.join(self.root, "tofu-bin")
        with open(self.tofu, "w") as f:
            f.write(FAKE_TOFU)
        os.chmod(self.tofu, 0o755)
        self.image = os.path.join(self.root, "base.img")
        open(self.image, "w").close()
        self.fail_flag = os.path.join(self.root, "fail")
        os.environ["FAKE_FAIL"] = self.fail_flag
        self.m = k8s.Clusters(FakeVirt(), {"TOFU_BIN": self.tofu, "BIND": "0.0.0.0:9090"}, root=os.path.join(self.root, "k8s"))

    def wait(self, name):
        t = self.m.threads.get(name)
        if t:
            t.join(30)

    def test_create_scale_destroy(self):
        s = self.m.create(spec(image=self.image))
        self.assertEqual(s["status"], "creating")
        self.wait("lab")
        c = self.m._get("lab")
        self.assertEqual(c["status"], "provisioned", self.m.log("lab", 0)["text"])
        d = os.path.join(self.root, "k8s", "lab")
        applied = json.load(open(os.path.join(d, "applied.json")))
        self.assertEqual(sorted(applied["nodes"]), ["lab-cp1", "lab-w1", "lab-w2"])
        self.assertEqual(applied["base_image"], self.image)
        self.assertEqual(applied["network"], {"mode": "nat", "name": "k8s-lab", "gateway": "192.168.150.1", "prefix": 24})
        self.assertEqual(c["report_url"], "https://192.168.150.1:9090/api/k8s/report/lab")
        self.assertTrue(c["secrets"]["ca_hash"].startswith("sha256:"))
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(d, "terraform.tfvars.json")).st_mode), 0o600)

        det = self.m.detail("lab")
        self.assertEqual(det["state"], "bootstrapping")  # API unreachable in tests
        # the list page shows the same live state as the detail page
        self.m._api = lambda c: {"reachable": True, "ready": 3, "nodes": []}
        self.assertEqual(self.m.detail("lab")["state"], "ready")
        self.assertEqual(self.m.info()["clusters"][0]["state"], "ready")
        del self.m._api
        self.assertEqual([n["name"] for n in det["nodes"]], ["lab-cp1", "lab-w1", "lab-w2"])
        kc_text = self.m.kubeconfig("lab")
        self.assertTrue(kc_text.startswith("apiVersion: v1\nkind: Config\n"))
        try:
            import yaml
        except ImportError:
            yaml = None
        if yaml:
            kc = yaml.safe_load(kc_text)
            self.assertEqual(kc["clusters"][0]["cluster"]["server"], "https://192.168.150.11:6443")
            self.assertEqual(kc["current-context"], "lab")
            self.assertEqual(kc["contexts"][0]["context"], {"cluster": "lab", "user": "virtdeck-admin@lab"})
            import base64
            self.assertIn(b"BEGIN CERTIFICATE", base64.b64decode(kc["users"][0]["user"]["client-certificate-data"]))
            self.assertIn(b"PRIVATE KEY", base64.b64decode(kc["users"][0]["user"]["client-key-data"]))
        self.assertTrue(self.m.project_zip("lab").startswith(b"PK"))
        self.assertIn("fake tofu apply", self.m.log("lab")["text"])

        self.m.scale("lab", 4)
        self.wait("lab")
        applied = json.load(open(os.path.join(d, "applied.json")))
        self.assertEqual(sorted(applied["nodes"]), ["lab-cp1", "lab-w1", "lab-w2", "lab-w3", "lab-w4"])
        self.assertEqual(applied["nodes"]["lab-w4"]["ip"], "192.168.150.24")
        self.m.scale("lab", 1)
        self.wait("lab")
        self.assertEqual(sorted(json.load(open(os.path.join(d, "applied.json")))["nodes"]), ["lab-cp1", "lab-w1"])
        self.assertIn("Could not delete node lab-w4 from Kubernetes", self.m.log("lab")["text"])

        self.m.destroy("lab")
        self.wait("lab")
        self.assertFalse(os.path.exists(d))
        self.assertEqual(self.m.list(), [])

    def test_failure_then_retry(self):
        open(self.fail_flag, "w").close()
        self.m.create(spec(image=self.image))
        self.wait("lab")
        c = self.m._get("lab")
        self.assertEqual(c["status"], "failed")
        self.assertIn("tofu apply failed", c["message"])
        self.assertIn("Error: boom", self.m.log("lab")["text"])
        os.unlink(self.fail_flag)
        self.m.retry("lab")
        self.wait("lab")
        self.assertEqual(self.m._get("lab")["status"], "provisioned")

    def test_restart_marks_interrupted(self):
        self.m.create(spec(image=self.image))
        self.wait("lab")
        self.m._update("lab", status="creating")
        m2 = k8s.Clusters(FakeVirt(), {"TOFU_BIN": self.tofu}, root=self.m.root)
        self.assertEqual(m2._get("lab")["status"], "interrupted")

    def test_report_requires_token(self):
        self.m.create(spec(image=self.image))
        self.wait("lab")
        with self.assertRaises(PermissionError):
            self.m.report("lab", "wrong", {"node": "lab-cp1", "phase": "init"})
        tok = self.m._get("lab")["secrets"]["report_token"]
        with self.assertRaises(k8s.K8sError):
            self.m.report("lab", tok, {"node": "other-cp1", "phase": "init"})
        self.m.report("lab", tok, {"node": "lab-w1", "phase": "failed", "detail": "apt broke"})
        self.assertEqual(self.m.detail("lab")["state"], "node-failed")
        self.assertIn("apt broke", self.m.log("lab")["text"])

    def test_no_tofu(self):
        m = k8s.Clusters(FakeVirt(), {"TOFU_BIN": "/nonexistent"}, root=os.path.join(self.root, "x"))
        with self.assertRaisesRegex(k8s.K8sError, "not installed"):
            m.create(spec(image=self.image))
        self.assertIsNone(m.info()["tofu"]) if not shutil.which("tofu") else None

    def test_report_url_absent_on_loopback_bind(self):
        m = k8s.Clusters(FakeVirt(), {"TOFU_BIN": self.tofu, "BIND": "127.0.0.1:9090"}, root=os.path.join(self.root, "y"))
        self.assertIsNone(m._report_url(cluster()))
        m = k8s.Clusters(FakeVirt(), {"BIND": "0.0.0.0:8443", "TLS": "off"}, root=os.path.join(self.root, "z"))
        c = cluster(network={"mode": "bridge", "bridge": "br0", "first_ip": "10.20.0.200", "gateway": "10.20.0.1"})
        self.assertEqual(m._report_url(c), "http://10.20.0.2:8443/api/k8s/report/lab")


if __name__ == "__main__":
    unittest.main()
