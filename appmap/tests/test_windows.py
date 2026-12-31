"""Windows. The environment test runs anywhere; the rest drive demo_app/shop.ps1
on a real Windows desktop with the built Freefall client."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from appmap.drivers.freefall import FreefallDriver, default_binary
from appmap.session import _windows_env, isolated_env

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(ROOT, "demo_app", "shop.ps1")]
READY = sys.platform == "win32" and os.path.isfile(default_binary())


class Environment(unittest.TestCase):
    def test_throwaway_profile_keeps_what_windows_needs_and_no_secrets(self):
        outer = {"SystemRoot": r"C:\Windows", "Path": "x", "USERPROFILE": "real", "APPDATA": "real",
                 "GITHUB_TOKEN": "secret", "PSModulePath": "p", "MINE": "1"}
        with (tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home,
              mock.patch.dict(os.environ, outer, clear=True)):
            env = _windows_env(home, ("mine",))
            upper = {k.upper(): v for k, v in env.items()}
            self.assertEqual((upper["SYSTEMROOT"], upper["PATH"], upper["MINE"]), (r"C:\Windows", "x", "1"))
            self.assertNotIn("GITHUB_TOKEN", upper)
            self.assertNotIn("PSMODULEPATH", upper)
            for name in ("USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP"):
                self.assertTrue(env[name].startswith(home), name)
            self.assertTrue(os.path.isdir(env["TEMP"]))


@unittest.skipUnless(READY, "needs Windows and the built Freefall client")
class Driver(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(home.cleanup)
        self.home = home.name
        self.driver = FreefallDriver()
        self.addCleanup(self.driver.close)
        self.driver.launch(APP, isolated_env(self.home))

    def press(self, name, action="click", text=""):
        screen = self.driver.snapshot()
        found = [e for e in screen.elements if e.name == name and action in e.actions]
        self.assertTrue(found, f"no {name!r} on {screen}")
        self.driver.act(found[0], action, text)
        return self.driver.snapshot()

    def test_reads_types_saves_into_the_throwaway_profile_and_handles_a_dialog(self):
        self.assertEqual(self.driver.snapshot().title, "Shop Desk")
        dialog = self.press("About")
        self.assertEqual((dialog.title, dialog.elements[0].role), ("About", "dialog"), dialog)
        self.assertEqual(self.press("OK").title, "Shop Desk")
        self.press("Settings")
        self.press("Server name", "type", 'db "1"')
        self.press("Save")
        with open(os.path.join(self.home, "AppData", "Roaming", "ShopDesk", "settings.json"), "rb") as handle:
            self.assertEqual(json.load(handle)["server"], 'db "1"')
        app = self.driver.proc
        self.driver.close()
        self.assertIsNotNone(app.poll())


def appmap(*args):
    return [sys.executable, "-u", "-m", "appmap", *args, "--", *APP]


def run(*args):
    done = subprocess.run(appmap(*args), cwd=ROOT, capture_output=True, text=True, timeout=600, errors="replace")
    return done.returncode, done.stdout + done.stderr[-3000:]


def record(out, choices):
    """Drive `appmap record` as a person would: pick controls by name."""
    process = subprocess.Popen(appmap("record", "tour", "--out", out), cwd=ROOT, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    said = ""
    try:
        for name, text in [*choices, ("q", "")]:
            listing = ""
            while not listing.endswith("> "):
                char = process.stdout.read(1)
                if not char:
                    raise AssertionError(f"record stopped before {name!r}:\n{said}{listing}")
                listing += char
            said += listing
            if name != "q":
                found = re.search(rf"^\s*(\d+)  \w+ {re.escape(repr(name))}", listing, re.M)
                if not found:
                    raise AssertionError(f"{name!r} is not offered:\n{listing}")
                name = f"{found[1]} {text}".strip()
            process.stdin.write(name + "\n")
            process.stdin.flush()
        said += process.communicate(timeout=120)[0]
    finally:
        process.kill()
        process.wait()
        process.stdin.close()
        process.stdout.close()
    return process.returncode, said


def effects(found, name):
    return [tuple(effect) for e in found["edges"] if e["name"] == name for effect in e["effects"]]


@unittest.skipUnless(READY, "needs Windows and the built Freefall client")
class CommandLine(unittest.TestCase):
    def setUp(self):
        out = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(out.cleanup)
        self.out = out.name

    def test_explore_finds_every_screen_and_never_presses_delete(self):
        code, said = run("explore", "--out", self.out)
        self.assertEqual(code, 0, said)
        with open(os.path.join(self.out, "map.json"), encoding="utf-8") as handle:
            found = json.load(handle)
        titles = sorted(s["title"] for s in found["screens"])
        self.assertEqual(titles, ["About", "Customer: Alice Martin", "Customers", "Settings", "Shop Desk"], said)
        self.assertIn("replay_failures=0", said)
        self.assertEqual(effects(found, "Back"), [], said)
        self.assertIn(("file_write", r"~\AppData\Roaming\ShopDesk\settings.json"), effects(found, "Save"), said)
        self.assertIn(("file_write", r"~\AppData\Roaming\ShopDesk\last_viewed.txt"),
                      effects(found, "Alice Martin"), said)
        export = effects(found, "Export report")
        self.assertIn(("file_write", r"~\AppData\Roaming\ShopDesk\report.csv"), export, said)
        self.assertIn("cmd.exe", [os.path.basename(t).lower() for k, t in export if k == "exec"], said)
        self.assertIn(("connect", "127.0.0.1:9"), effects(found, "Check for updates"), said)
        delete = [(e["status"], e["source"] == e["target"]) for e in found["edges"] if e["name"] == "Delete customer"]
        self.assertEqual(delete, [("blocked", True)])
        self.assertEqual([e for e in found["edges"] if e["status"] not in ("ok", "blocked")], [], said)

    def test_record_then_verify_and_verify_notices_a_change(self):
        code, said = record(self.out, [
            ("Customers", ""), ("Alice Martin", ""), ("Export report", ""), ("Back to list", ""), ("Back", ""),
            ("Settings", ""), ("Server name", "db1"), ("Save", ""), ("Home", ""), ("About", ""), ("OK", "")])
        self.assertEqual(code, 0, said)
        self.assertIn("saved 11 steps", said)
        path = os.path.join(self.out, "flows", "tour.json")
        code, said = run("verify", path, "--out", self.out)
        self.assertEqual(code, 0, said)
        self.assertIn("tour: PASS (11 steps", said)
        self.assertNotIn("NOT checked", said)
        with open(path, encoding="utf-8") as handle:
            flow = json.load(handle)
        self.assertTrue(flow["steps"][2]["effects"], flow["steps"][2])
        flow["steps"][4]["effects"].append({"kind": "file_delete", "target": "never"})
        flow["steps"][1]["shows"].append("something that is not there")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(flow, handle)
        code, said = run("verify", path, "--out", self.out)
        self.assertEqual(code, 1, said)
        self.assertIn("DIFF step 2", said)
        self.assertIn("missing file_delete never", said)


if __name__ == "__main__":
    unittest.main()
