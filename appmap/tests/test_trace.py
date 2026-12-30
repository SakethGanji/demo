import os
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from appmap.model import Effect
from appmap.tracing.strace import StraceTracer as Tracer

CHILD = r"""
import os, socket, subprocess, sys, threading
os.chdir(sys.argv[1])
with open("out é>.txt", "w") as f:
    f.write("x")
with open("save.tmp", "w") as f:
    f.write("y")
os.rename("save.tmp", "saved.txt")
os.remove("victim")
open("readonly").close()
subprocess.run(["/bin/sh", "-c", "cd sub && echo hi > nested && rm nested"], check=True)
def work():
    s = socket.create_connection(("127.0.0.1", int(sys.argv[2])))
    s.close()
t = threading.Thread(target=work); t.start(); t.join()
"""


@unittest.skipIf(sys.platform == "win32", "strace is Linux only")
class RealStraceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root = os.path.realpath(tmp.name)
        self.work = os.path.join(self.root, "work")
        os.makedirs(os.path.join(self.work, "sub"))
        for name in ("victim", "readonly"):
            open(os.path.join(self.work, name), "w").close()
        self.logs = os.path.join(self.root, "logs")
        self.server = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(self.server.close)
        self.port = self.server.getsockname()[1]

    def run_child(self, tracer):
        argv = [sys.executable, "-B", "-c", CHILD, self.work, str(self.port)]
        subprocess.run(tracer.wrap(argv), check=True, timeout=60)

    def test_effects(self):
        tracer = Tracer(self.logs, watch_root=self.work)
        if not tracer.available():
            self.skipTest("strace/ptrace not available")
        start = tracer.mark()
        self.run_child(tracer)
        effects = tracer.effects_since(start)
        def p(name):
            return os.path.join(self.work, name)
        files = [e for e in effects if e.kind.startswith("file_")]
        self.assertEqual(files, [
            Effect("file_write", p("out é>.txt")),
            Effect("file_write", p("saved.txt")),
            Effect("file_delete", p("victim")),
            Effect("file_write", p("sub/nested")),
            Effect("file_delete", p("sub/nested")),
        ])
        execs = [os.path.basename(e.target) for e in effects if e.kind == "exec"]
        self.assertIn("sh", execs)
        self.assertIn("rm", execs)
        self.assertIn(Effect("connect", f"127.0.0.1:{self.port}"), effects)
        self.assertEqual(len(effects), len(set(effects)))
        self.assertEqual(tracer.effects_since(tracer.mark()), [])

    def test_marks_across_launches(self):
        tracer = Tracer(self.logs)
        if not tracer.available():
            self.skipTest("strace/ptrace not available")
        first, second = (os.path.join(self.work, n) for n in ("a", "b"))
        subprocess.run(tracer.wrap(["touch", first]), check=True)
        mark = tracer.mark()
        subprocess.run(tracer.wrap(["touch", second]), check=True)
        targets = [e.target for e in tracer.effects_since(mark)]
        self.assertIn(second, targets)
        self.assertNotIn(first, targets)


@unittest.skipIf(sys.platform == "win32", "strace and its paths are Linux only")
class ParserTest(unittest.TestCase):
    def test_unfinished_relative_and_noise(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            tracer = Tracer(d)
            log = [
                '10 chdir("/srv/app") = 0',
                '10 clone(child_stack=NULL, flags=SIGCHLD <unfinished ...>',
                '11 unlink("early") = 0',
                '10 <... clone resumed>) = 11',
                '10 openat(AT_FDCWD</srv/app>, "data", O_WRONLY|O_CREAT, 0644 <unfinished ...>',
                '11 connect(3<socket:[1]>, {sa_family=AF_UNIX, sun_path="/tmp/.X11-unix/X0"}, 110) = 0',
                '11 connect(3<socket:[1]>, {sa_family=AF_UNIX, sun_path="/srv/app.sock"}, 110) = 0',
                '11 connect(4<socket:[2]>, {sa_family=AF_INET6, sin6_port=htons(443), '
                'sin6_flowinfo=htonl(0), inet_pton(AF_INET6, "::1", &sin6_addr), '
                'sin6_scope_id=0}, 28) = -1 EINPROGRESS (Operation now in progress)',
                '10 <... openat resumed>) = 5</srv/app/data>',
                '10 openat(AT_FDCWD</srv/app>, "/dev/shm/x", O_RDWR|O_CREAT, 0600) = 6</dev/shm/x>',
                '10 openat(AT_FDCWD</srv/app>, "gone", O_WRONLY) = -1 ENOENT (No such file or directory)',
            ]
            with open(tracer.log_path, "w") as f:
                f.write("\n".join(log) + "\n10 unlink(\"partial")
            self.assertEqual(tracer.effects_since(0), [
                Effect("file_delete", "/srv/app/early"),
                Effect("connect", "/srv/app.sock"),
                Effect("connect", "[::1]:443"),
                Effect("file_write", "/srv/app/data"),
            ])

    def test_unavailable(self):
        with (tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d,
              mock.patch("shutil.which", return_value=None)):
            tracer = Tracer(d)
            self.assertFalse(tracer.available())
            self.assertEqual(tracer.wrap(["app", "-x"]), ["app", "-x"])
            self.assertEqual(tracer.effects_since(tracer.mark()), [])


if __name__ == "__main__":
    unittest.main()
