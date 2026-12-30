"""Crawl the bundled test app for real and compare with what it actually does."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "demo_app", "shop.py")
READY = all(shutil.which(t) for t in ("xvfb-run", "dbus-run-session", "xdotool", "strace"))


def crawl(out):
    done = subprocess.run([sys.executable, "-m", "appmap", "explore", "--out", out, "--", sys.executable, APP],
                          cwd=ROOT, capture_output=True, text=True, timeout=240)
    with open(os.path.join(out, "map.json")) as handle:
        return done, json.load(handle)


@unittest.skipUnless(READY, "needs xvfb-run, dbus-run-session, xdotool and strace")
class Crawl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.done, cls.map = crawl(os.path.join(cls.dir.name, "a"))
        cls.titles = {s["id"]: s["title"] for s in cls.map["screens"]}

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def edge(self, name):
        matches = [e for e in self.map["edges"] if e["name"] == name]
        self.assertEqual(len(matches), 1, name)
        return matches[0]

    def test_finds_every_screen(self):
        self.assertEqual(sorted(self.titles.values()),
                         ["Customer: Alice Martin", "Customers", "Information", "Settings", "Shop Desk"],
                         self.done.stdout)
        self.assertIn("replay_failures=0", self.done.stdout)

    def test_never_presses_delete(self):
        edge = self.edge("Delete customer")
        self.assertEqual((edge["status"], edge["effects"]), ("blocked", []))
        for e in self.map["edges"]:
            self.assertNotIn("DELETED", json.dumps(e["effects"]))

    def test_effects_are_on_the_right_action(self):
        def effects(name):
            return [tuple(x) for x in self.edge(name)["effects"]]
        self.assertIn(("file_write", "~/.shop/settings.json"), effects("Save"))
        self.assertIn(("connect", "127.0.0.1:9"), effects("Check for updates"))
        self.assertIn(("file_write", "~/.shop/report.csv"), effects("Export report"))
        self.assertIn(("exec", "/bin/sh"), effects("Export report"))
        self.assertIn(("file_write", "~/.shop/last_viewed.txt"), effects("Alice Martin"))
        self.assertEqual(effects("Back"), [])

    def test_two_runs_give_the_same_map(self):
        _, again = crawl(os.path.join(self.dir.name, "b"))

        def normal(data):
            return (sorted(s["id"] for s in data["screens"]),
                    sorted(json.dumps(e, sort_keys=True) for e in data["edges"]))
        self.assertEqual(normal(self.map), normal(again))


if __name__ == "__main__":
    unittest.main()
