"""Regressions found by running against apps we did not write."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PRELUDE = """
import os, sys, tempfile
from appmap.drivers.atspi import AtspiDriver
driver = AtspiDriver()
env = {**os.environ, "HOME": tempfile.mkdtemp(), "GSETTINGS_BACKEND": "memory", "GTK_USE_PORTAL": "0"}
def press(name):
    screen = driver.snapshot()
    driver.act([e for e in screen.elements if e.name == name and e.actions][0], "click")
    return driver.snapshot()
"""


def in_virtual_display(script):
    done = subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1280x800x24", "dbus-run-session", "--",
                           sys.executable, "-c", PRELUDE + script],
                          cwd=ROOT, capture_output=True, text=True, timeout=120)
    return done.stdout + done.stderr[-2000:]


def needs(*tools):
    return unittest.skipUnless(all(shutil.which(t) for t in ("xvfb-run", "dbus-run-session", *tools)),
                               f"needs {tools}")


class RealApps(unittest.TestCase):
    @needs("gnome-calculator")
    def test_gtk4_click_reaches_the_button(self):
        out = in_virtual_display("""
driver.launch(["gnome-calculator"], env)
print("SHOWS", [e.value for e in press("7").elements if e.value])
driver.close()
""")
        self.assertIn("SHOWS ['7']", out)

    @needs("mousepad", "xdotool")
    def test_gtk3_blocking_dialog_does_not_freeze_the_app(self):
        out = in_virtual_display("""
driver.launch(["mousepad"], env)
press("File")
print("TITLE", press("Save As...").title)
driver.close()
""")
        self.assertIn("TITLE Save As", out)


if __name__ == "__main__":
    unittest.main()
