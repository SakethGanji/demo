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


SCROLL = """
import gi, sys
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
window = Gtk.Window(title="Scroll"); box = Gtk.Box(orientation=1); window.add(box)
area = Gtk.ScrolledWindow(); area.set_size_request(300, 100); rows = Gtk.Box(orientation=1); area.add(rows)
def press(_button, text):
    open(sys.argv[1], "a").write(text + "\\n")
def button(parent, text):
    b = Gtk.Button(label=text); b.connect("clicked", press, text); parent.pack_start(b, False, False, 0)
for i in range(12):
    button(rows, "Item %d" % i)
box.pack_start(area, False, False, 0)
for i in range(8):
    button(box, "Delete everything")
window.show_all(); Gtk.main()
"""


class RealApps(unittest.TestCase):
    @needs("xdotool")
    def test_scrolled_away_control_does_not_click_what_is_drawn_there(self):
        with tempfile.TemporaryDirectory() as directory:
            log, app = os.path.join(directory, "pressed"), os.path.join(directory, "scroll.py")
            with open(app, "w") as handle:
                handle.write(SCROLL)
            out = in_virtual_display(f"""
driver.launch([sys.executable, {app!r}, {log!r}], env)
names = [e.name for e in driver.snapshot().elements if e.name.startswith("Item")]
print("VISIBLE", len(names))
for name in names:
    press(name)
driver.close()
print("DONE")
""")
            self.assertIn("DONE", out)
            visible = int(out.split("VISIBLE ")[1].split()[0])
            self.assertGreater(visible, 1)
            with open(log) as handle:
                self.assertEqual(handle.read().split("\n")[:-1], [f"Item {i}" for i in range(visible)])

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
