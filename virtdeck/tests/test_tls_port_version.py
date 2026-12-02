"""Tests for self-signed TLS, the 9090 default port and the single-source version.

Run:  python -m unittest discover -s tests -v
Needs the `openssl` CLI (as VirtDeck itself does for self-signed certificates).
"""
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from virtdeck import __version__, config, tls  # noqa: E402

HAVE_OPENSSL = bool(shutil.which("openssl"))


class TempTLSDir(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._old = tls.TLS_DIR
        tls.TLS_DIR = os.path.join(self.tmp, "tls")

    def tearDown(self):
        tls.TLS_DIR = self._old
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestMode(unittest.TestCase):
    def test_default_is_self_signed(self):
        self.assertEqual(tls.mode({}), "self-signed")
        self.assertEqual(tls.mode({"TLS": "self-signed"}), "self-signed")

    def test_off_values(self):
        for v in ("off", "OFF", "0", "no", "false", "http", " Off "):
            self.assertEqual(tls.mode({"TLS": v}), "off", v)

    def test_custom_cert_wins(self):
        self.assertEqual(tls.mode({"CERTFILE": "/a.pem", "KEYFILE": "/b.pem"}), "custom")
        self.assertEqual(tls.mode({"CERTFILE": "/a.pem"}), "self-signed")  # needs both

    def test_off_beats_custom(self):
        self.assertEqual(tls.mode({"TLS": "off", "CERTFILE": "/a", "KEYFILE": "/b"}), "off")


@unittest.skipUnless(HAVE_OPENSSL, "openssl not installed")
class TestSelfSigned(TempTLSDir):
    def test_generate_and_reuse(self):
        cert, key, msg = tls.ensure({})
        self.assertIn("generated self-signed certificate", msg)
        self.assertTrue(os.path.isfile(cert) and os.path.isfile(key))
        self.assertEqual(stat.S_IMODE(os.stat(key).st_mode), 0o640)

        info = tls.cert_info(cert)
        self.assertRegex(info["fingerprint"], r"^([0-9A-F]{2}:){31}[0-9A-F]{2}$")
        self.assertGreaterEqual(info["days_left"], tls.VALID_DAYS - 2)
        san = ",".join(info["san"])
        self.assertIn("DNS:localhost", san)
        self.assertIn("IP Address:127.0.0.1", san)

        # second start: same certificate, no regeneration
        cert2, _, msg2 = tls.ensure({})
        self.assertEqual(cert2, cert)
        self.assertIn("valid for", msg2)
        self.assertEqual(tls.cert_info(cert)["fingerprint"], info["fingerprint"])

    def test_certificate_is_a_server_cert(self):
        cert, _, _ = tls.ensure({})
        txt = subprocess.run(["openssl", "x509", "-in", cert, "-noout", "-text"],
                             capture_output=True, text=True).stdout
        self.assertIn("TLS Web Server Authentication", txt)
        self.assertIn("CA:FALSE", txt)
        self.assertIn("prime256v1", txt)

    def test_key_matches_cert(self):
        cert, key, _ = tls.ensure({})
        pub = lambda args: subprocess.run(["openssl", *args, "-pubout"], capture_output=True).stdout  # noqa: E731
        self.assertEqual(pub(["x509", "-in", cert, "-noout", "-pubkey"]) or
                         subprocess.run(["openssl", "x509", "-in", cert, "-noout", "-pubkey"],
                                        capture_output=True).stdout,
                         pub(["pkey", "-in", key]))

    def test_renew(self):
        cert, _, _ = tls.ensure({})
        before = tls.cert_info(cert)["fingerprint"]
        _, _, msg = tls.ensure({}, renew=True)
        self.assertIn("renewal requested", msg)
        self.assertNotEqual(tls.cert_info(cert)["fingerprint"], before)

    def test_renews_when_close_to_expiry(self):
        old_days = tls.VALID_DAYS
        try:
            tls.VALID_DAYS = 10                       # create a nearly-expired certificate
            cert, _, _ = tls.ensure({})
            self.assertLess(tls.cert_info(cert)["days_left"], tls.RENEW_DAYS)
        finally:
            tls.VALID_DAYS = old_days
        _, _, msg = tls.ensure({})
        self.assertIn("expires in", msg)
        self.assertGreater(tls.cert_info(cert)["days_left"], tls.RENEW_DAYS)

    def test_corrupt_certificate_is_replaced(self):
        cert, _, _ = tls.ensure({})
        with open(cert, "w") as f:
            f.write("garbage")
        _, _, msg = tls.ensure({})
        self.assertIn("unreadable", msg)
        self.assertIsNotNone(tls.cert_info(cert)["fingerprint"])


class TestCustomAndOff(TempTLSDir):
    def test_off_means_http(self):
        self.assertEqual(tls.ensure({"TLS": "off"})[:2], (None, None))

    def test_custom_missing_file_is_an_error(self):
        with self.assertRaises(tls.TLSError):
            tls.ensure({"CERTFILE": "/nonexistent/c.pem", "KEYFILE": "/nonexistent/k.pem"})

    def test_custom_files_are_used_untouched(self):
        c, k = os.path.join(self.tmp, "c.pem"), os.path.join(self.tmp, "k.pem")
        for p in (c, k):
            open(p, "w").write("x")
        self.assertEqual(tls.ensure({"CERTFILE": c, "KEYFILE": k})[:2], (c, k))
        self.assertFalse(os.path.exists(tls.TLS_DIR))  # no self-signed generated


class TestLauncher(TempTLSDir):
    """run.main() must pass the certificate to gunicorn and default to port 9090."""

    def launch(self, conf_text):
        from virtdeck import run
        conf = os.path.join(self.tmp, "virtdeck.conf")
        open(conf, "w").write(conf_text)
        captured = {}
        old = (run.os.execv, run.drop_privileges, os.environ.get("VIRTDECK_CONFIG"),
               os.environ.pop("VIRTDECK_SECURE_COOKIES", None))
        run.os.execv = lambda exe, args: captured.update(args=args)
        run.drop_privileges = lambda user: None
        os.environ["VIRTDECK_CONFIG"] = conf
        try:
            run.main()
            captured["secure"] = os.environ.get("VIRTDECK_SECURE_COOKIES")
        finally:
            run.os.execv, run.drop_privileges = old[0], old[1]
            if old[2] is None:
                os.environ.pop("VIRTDECK_CONFIG", None)
            else:
                os.environ["VIRTDECK_CONFIG"] = old[2]
            os.environ.pop("VIRTDECK_SECURE_COOKIES", None)
        return captured

    @unittest.skipUnless(HAVE_OPENSSL, "openssl not installed")
    def test_default_https_on_9090(self):
        got = self.launch("HOSTNET=0\nRUN_AS=root\n")
        a = got["args"]
        self.assertEqual(a[a.index("--bind") + 1], "0.0.0.0:9090")
        self.assertIn("--certfile", a)
        self.assertTrue(a[a.index("--certfile") + 1].endswith("selfsigned.crt"))
        self.assertEqual(got["secure"], "1")

    def test_tls_off_and_custom_bind(self):
        got = self.launch("HOSTNET=0\nRUN_AS=root\nTLS=off\nBIND=127.0.0.1:7000\n")
        a = got["args"]
        self.assertEqual(a[a.index("--bind") + 1], "127.0.0.1:7000")
        self.assertNotIn("--certfile", a)
        self.assertIsNone(got["secure"])


class TestDefaultsAndVersion(unittest.TestCase):
    def test_config_defaults(self):
        old = os.environ.get("VIRTDECK_CONFIG")
        os.environ["VIRTDECK_CONFIG"] = "/nonexistent/virtdeck.conf"
        try:
            cfg = config.load_config()
        finally:
            if old is None:
                os.environ.pop("VIRTDECK_CONFIG")
            else:
                os.environ["VIRTDECK_CONFIG"] = old
        self.assertEqual(cfg["BIND"], "0.0.0.0:9090")
        self.assertEqual(cfg["TLS"], "self-signed")

    def test_version_is_semver(self):
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")

    def test_version_has_single_source(self):
        hits = []
        for d, _, files in os.walk(os.path.join(ROOT, "virtdeck")):
            for f in files:
                if f.endswith(".py"):
                    src = open(os.path.join(d, f)).read()
                    if re.search(r'^__version__\s*=', src, flags=re.M):
                        hits.append(f)
        self.assertEqual(hits, ["__init__.py"])

    def test_templates_show_version_as_title(self):
        tdir = os.path.join(ROOT, "virtdeck", "templates")
        for name in ("index.html", "login.html"):
            html = open(os.path.join(tdir, name)).read()
            self.assertRegex(html, r"<title>[^<]*VirtDeck v\{\{ version \}\}</title>", name)
            self.assertIn('class="brand-ver"', html, name)

    def test_example_config_and_installer_default_to_9090(self):
        self.assertIn("BIND=0.0.0.0:9090", open(os.path.join(ROOT, "virtdeck.conf.example")).read())
        inst = open(os.path.join(ROOT, "install.sh")).read()
        self.assertIn("BIND=0.0.0.0:9090", inst)
        self.assertNotIn("BIND=0.0.0.0:8080", inst)   # 8080 only appears in the upgrade migration
        self.assertIn("default 0.0.0.0:9090", inst)


if __name__ == "__main__":
    unittest.main()
