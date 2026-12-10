"""Web terminal: the root helper runs login(1) on a pty and hands the master fd to the web app."""
import os
import select
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from virtdeck import netd  # noqa: E402

FAKE_LOGIN = """#!/bin/sh
echo "fake-login args:$*"
echo "size:$(stty size) term:$TERM"
IFS= read -r line
echo "got:$line"
sleep 30 &
wait
"""


def read_until(fd, needle, timeout=5.0):
    buf = b""
    end = time.time() + timeout
    while needle not in buf and time.time() < end:
        r, _, _ = select.select([fd], [], [], 0.2)
        if r:
            try:
                chunk = os.read(fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            buf += chunk
    return buf


class TestTerminal(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.login = os.path.join(self.d, "login")
        with open(self.login, "w") as f:
            f.write(FAKE_LOGIN)
        os.chmod(self.login, 0o755)
        self._paths, netd.LOGIN_PATHS = netd.LOGIN_PATHS, (self.login,)
        self._sock, self._rundir, self._pending = netd.SOCK, netd.RUNDIR, netd.PENDING
        netd.RUNDIR = self.d
        netd.SOCK = os.path.join(self.d, "netd.sock")
        netd.PENDING = os.path.join(self.d, "pending.json")
        self.helper = netd.NetD()
        threading.Thread(target=self.helper.serve, args=({os.getuid()}, None), daemon=True).start()
        for _ in range(50):
            if os.path.exists(netd.SOCK):
                break
            time.sleep(0.05)

    def tearDown(self):
        for pid in list(self.helper.terminals.procs):
            self.helper.terminals.close(pid)
        netd.LOGIN_PATHS, netd.SOCK, netd.RUNDIR, netd.PENDING = self._paths, self._sock, self._rundir, self._pending

    def test_open_passes_pty_with_size_and_remote_host(self):
        pid, fd = netd.open_terminal(30, 100, "192.0.2.7", "admin")
        try:
            out = read_until(fd, b"term:")
            self.assertIn(b"fake-login args:-h 192.0.2.7", out)
            self.assertIn(b"size:30 100 term:xterm-256color", out)
            os.write(fd, b"hello\n")
            self.assertIn(b"got:hello", read_until(fd, b"got:"))
            self.assertIn(pid, self.helper.terminals.procs)
        finally:
            os.close(fd)

    def test_resize_on_the_master(self):
        pid, fd = netd.open_terminal(24, 80, "", "admin")
        try:
            read_until(fd, b"term:")
            netd._set_winsize(fd, 50, 132)
            import fcntl
            import struct
            import termios
            rows, cols, _, _ = struct.unpack("HHHH", fcntl.ioctl(fd, termios.TIOCGWINSZ, b"\0" * 8))
            self.assertEqual((rows, cols), (50, 132))
        finally:
            os.close(fd)

    def test_bad_remote_is_not_passed_to_login(self):
        pid, fd = netd.open_terminal(24, 80, "-f root", "admin")
        try:
            out = read_until(fd, b"term:")
            self.assertIn(b"fake-login args:\r\n", out)  # no "-h", and certainly no "-f root"
        finally:
            os.close(fd)

    def test_close_ends_the_whole_session(self):
        pid, fd = netd.open_terminal(24, 80, "", "admin")
        read_until(fd, b"term:")
        os.write(fd, b"x\n")
        read_until(fd, b"got:")
        for _ in range(50):  # wait for login's background job to start
            if len(netd._session_pids(pid)) >= 2:
                break
            time.sleep(0.05)
        self.assertGreaterEqual(len(netd._session_pids(pid)), 2)  # login + its background sleep
        netd.call({"op": "terminal-close", "pid": pid}, 10)
        os.close(fd)
        for _ in range(50):
            if pid not in self.helper.terminals.procs and not netd._session_pids(pid):
                break
            time.sleep(0.1)
        self.assertNotIn(pid, self.helper.terminals.procs)
        self.assertEqual(netd._session_pids(pid), [])

    def test_hangup_when_web_app_closes_fd(self):
        pid, fd = netd.open_terminal(24, 80, "", "admin")
        read_until(fd, b"term:")
        os.close(fd)
        for _ in range(60):
            if pid not in self.helper.terminals.procs:
                break
            time.sleep(0.1)
        self.assertNotIn(pid, self.helper.terminals.procs)

    def test_close_ignores_foreign_pids(self):
        netd.call({"op": "terminal-close", "pid": os.getpid()}, 10)  # must not kill us
        self.assertTrue(True)

    def test_session_limit(self):
        fds = []
        try:
            for _ in range(netd.TERM_MAX):
                fds.append(netd.open_terminal(24, 80, "", "admin")[1])
            with self.assertRaisesRegex(netd.NetError, "Too many terminals"):
                netd.open_terminal(24, 80, "", "admin")
        finally:
            for fd in fds:
                os.close(fd)

    def test_no_login_binary(self):
        netd.LOGIN_PATHS = ("/nonexistent/login",)
        with self.assertRaisesRegex(netd.NetError, "login"):
            netd.open_terminal(24, 80, "", "admin")

    def test_peer_uid_checked(self):
        # the helper only serves the uids it was started for
        self.helper2 = netd.NetD()
        path = os.path.join(self.d, "other.sock")
        orig = netd.SOCK
        netd.SOCK = path
        threading.Thread(target=self.helper2.serve, args=({os.getuid() + 12345}, None), daemon=True).start()
        for _ in range(50):
            if os.path.exists(path):
                break
            time.sleep(0.05)
        s = socket.socket(socket.AF_UNIX)
        s.connect(path)
        s.sendall(b'{"op":"terminal"}\n')
        self.assertIn(b"permission denied", s.recv(1000))
        s.close()
        netd.SOCK = orig


if __name__ == "__main__":
    unittest.main()
