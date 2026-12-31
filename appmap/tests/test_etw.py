"""The Windows tracer. The event model runs anywhere; the rest needs an elevated
process on Windows."""
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

from appmap import containerize
from appmap.model import Effect
from appmap.tracing import etw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEVICES = {"\\Device\\HarddiskVolume3": "C:"}
NT = "\\Device\\HarddiskVolume3\\"
OWN, APP, CHILD_PID, OTHER = 100, 200, 300, 400


def model_with_app() -> etw.Model:
    model = etw.Model(OWN)
    model.expect("App.exe")
    process(model, 1, APP, OWN, NT + "bin\\app.exe")
    return model


def process(model, when, pid, parent, image):
    model.feed(when, etw.PROCESS, 1, 0, {"ProcessID": pid, "ParentProcessID": parent, "ImageName": image})


def create(model, when, handle, path, disposition=1, options=0, pid=APP, event=12):
    model.feed(when, etw.FILE, event, pid, {"Irp": handle, "FileObject": handle, "FileName": NT + path,
                                             "CreateOptions": disposition << 24 | options})


def on_file(model, when, event, handle, **data):
    model.feed(when, etw.FILE, event, APP, {"Irp": 1000 + handle, "FileObject": handle, **data})


def effects(model, mark=0):
    return model.effects(mark, lambda p: etw.dos_path(p, DEVICES), lambda p: True)


class ModelTest(unittest.TestCase):
    def test_only_the_apps_tree_counts(self):
        model = model_with_app()
        process(model, 2, 500, OWN, NT + "tools\\freefall-windows.exe")   # our own helper, not the app
        process(model, 3, CHILD_PID, APP, NT + "Windows\\System32\\cmd.exe")
        process(model, 4, 301, APP, NT + "Windows\\System32\\conhost.exe")
        self.assertTrue(model.wants(etw.FILE, 16, CHILD_PID))
        self.assertFalse(model.wants(etw.FILE, 16, 500))
        self.assertFalse(model.wants(etw.FILE, 16, OTHER))
        self.assertEqual(effects(model, mark=2), [Effect("exec", "C:\\Windows\\System32\\cmd.exe")])
        model.feed(5, etw.PROCESS, 2, 0, {"ProcessID": CHILD_PID})
        self.assertFalse(model.wants(etw.FILE, 16, CHILD_PID))

    def test_writes_deletes_renames_and_failures(self):
        model = model_with_app()
        create(model, 10, 1, "w\\read.txt")                     # opened, not changed
        create(model, 11, 2, "w\\out.txt")
        on_file(model, 12, 16, 2)                               # written
        create(model, 13, 3, "w\\cut.txt", disposition=5)       # truncated on open
        create(model, 14, 4, "w\\save.tmp", disposition=2)
        on_file(model, 15, 16, 4)
        on_file(model, 16, 27, 4, FilePath=NT + "w\\saved.txt")
        create(model, 17, 5, "w\\victim")
        on_file(model, 18, 26, 5, FilePath=NT + "w\\victim")
        create(model, 19, 6, "w\\denied", disposition=5)
        model.feed(20, etw.FILE, 24, 0, {"Irp": 6, "Status": 0xC0000022})
        create(model, 21, 7, "w\\temp", options=0x1000)         # delete on close
        create(model, 22, 8, "w\\new", disposition=2, event=30)
        self.assertEqual([(e.kind, e.target[5:]) for e in effects(model, mark=10)], [
            ("file_write", "out.txt"), ("file_write", "cut.txt"), ("file_write", "saved.txt"),
            ("file_delete", "victim"), ("file_delete", "temp"), ("file_write", "new")])

    def test_connects_and_paths(self):
        model = model_with_app()
        v4 = b"\2\0" + (9).to_bytes(2, "big") + socket.inet_aton("127.0.0.1") + bytes(8)
        v6 = b"\x17\0\1\xbb" + bytes(4) + bytes(15) + b"\1" + bytes(4)
        for when, address in ((5, v4), (6, v6)):
            self.assertTrue(model.wants(etw.TCPIP, 1002, APP))
            model.feed(when, etw.TCPIP, 1002, APP, {"RemoteAddress": address})
        self.assertFalse(model.wants(etw.TCPIP, 1002, OTHER))
        self.assertEqual(effects(model, 2), [Effect("connect", "127.0.0.1:9"), Effect("connect", "[::1]:443")])
        self.assertEqual(etw.dos_path("\\??\\C:\\x", DEVICES), "C:\\x")
        self.assertEqual(etw.dos_path("\\Device\\Mup\\server\\share\\x", DEVICES), "\\\\server\\share\\x")
        self.assertEqual(etw.dos_path("\\Device\\NamedPipe\\x", DEVICES), "")


class Degrading(unittest.TestCase):
    def test_without_administrator_rights_it_is_unavailable_and_says_why(self):
        denied = OSError("cannot start a trace: " + etw._ERRORS[5])
        with (tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory,
              mock.patch.object(sys, "platform", "win32"), mock.patch.object(etw, "_stop_stale"),
              mock.patch.object(etw, "_devices", return_value={}),
              mock.patch.object(etw, "_Session", side_effect=denied), mock.patch("sys.stderr") as stderr):
            tracer = etw.EtwTracer(directory)
            self.assertFalse(tracer.available())
            self.assertIn("run as administrator", tracer.reason)
            self.assertIn("administrator", "".join(c.args[0] for c in stderr.write.call_args_list))
            self.assertEqual(tracer.wrap(["app"]), ["app"])
            self.assertEqual(tracer.effects_since(tracer.mark()), [])

    def test_manifest_of_observed_dependencies(self):
        found = containerize.observed([{"effects": [["exec", "C:\\x.exe"], ["connect", "127.0.0.1:9"],
                                                    ["connect", "10.0.0.1:443"]]}], ["app"])
        self.assertEqual((found["programs_started"], found["local_services"], found["external_endpoints"]),
                         (["C:\\x.exe"], ["127.0.0.1:9"], ["10.0.0.1:443"]))


SCRIPT = r"""
import os, socket, subprocess, sys
os.chdir(sys.argv[1])
with open("out.txt", "w") as f:
    f.write("x")
with open("save.tmp", "w") as f:
    f.write("y")
os.replace("save.tmp", "saved.txt")
os.remove("victim")
open("readonly").close()
os.mkdir("made")
subprocess.run(["cmd", "/d", "/c", "echo hi> nested & del nested"], check=True)
socket.create_connection(("127.0.0.1", int(sys.argv[2]))).close()
with socket.socket() as sock:
    sock.settimeout(0.5)
    sock.connect_ex(("127.0.0.1", 9))
"""


@unittest.skipUnless(sys.platform == "win32", "ETW is Windows only")
class RealEtwTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.work = os.path.join(tmp.name, "work")       # may hold an 8.3 name, as HOME does
        os.makedirs(self.work)
        for name in ("victim", "readonly"):
            open(os.path.join(self.work, name), "w").close()
        self.tracer = etw.EtwTracer(os.path.join(tmp.name, "logs"), watch_root=self.work)
        self.addCleanup(self.tracer.close)
        if not self.tracer.available():
            self.skipTest(self.tracer.reason)
        self.tracer.set_cwd(self.work)
        self.server = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(self.server.close)
        self.port = self.server.getsockname()[1]

    def test_effects_of_the_app_and_its_child(self):
        self.assertIn(self.tracer.name, etw.sessions())
        argv = self.tracer.wrap([sys.executable, "-B", "-c", SCRIPT, self.work, str(self.port)])
        start = self.tracer.mark()
        subprocess.run(argv, check=True, timeout=60)
        found = self.tracer.effects_since(start)

        def p(name):
            return os.path.join(self.work, name)
        self.assertEqual([e for e in found if e.kind.startswith("file_")], [
            Effect("file_write", p("out.txt")), Effect("file_write", p("saved.txt")),
            Effect("file_delete", p("victim")), Effect("file_write", p("made")),
            Effect("file_write", p("nested")), Effect("file_delete", p("nested"))], found)
        self.assertIn("cmd.exe", [os.path.basename(e.target).lower() for e in found if e.kind == "exec"], found)
        self.assertIn(Effect("connect", f"127.0.0.1:{self.port}"), found)
        self.assertIn(Effect("connect", "127.0.0.1:9"), found)
        self.assertEqual(self.tracer.effects_since(self.tracer.mark()), [])
        self.tracer.close()
        self.assertNotIn(self.tracer.name, etw.sessions())

    def test_an_app_that_was_not_seen_is_an_error(self):
        self.tracer.wrap(["never-started.exe"])
        with self.assertRaises(OSError):
            self.tracer.effects_since(self.tracer.mark())

    def test_the_session_is_stopped_when_its_owner_is_killed(self):
        code = ("import sys, time; from appmap.tracing.etw import EtwTracer; t = EtwTracer(sys.argv[1]); "
                "print(t.name if t.available() else '', flush=True); time.sleep(120)")
        owner = subprocess.Popen([sys.executable, "-c", code, self.tracer.log_dir], cwd=ROOT,
                                 stdout=subprocess.PIPE, text=True)
        try:
            name = owner.stdout.readline().strip()
            self.assertIn(name, etw.sessions())
        finally:
            owner.kill()
            owner.wait()
            owner.stdout.close()
        end = time.monotonic() + 30
        while name in etw.sessions() and time.monotonic() < end:
            time.sleep(1)
        self.assertNotIn(name, etw.sessions())


if __name__ == "__main__":
    unittest.main()
