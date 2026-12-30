"""Linux driver: reads and drives an app through AT-SPI, the desktop accessibility API.

The role table, the list of press actions, the password handling and the walk
limits follow Freefall's Linux client (MIT, see NOTICE).

Needs a private display (Xvfb, because it moves the mouse) and a D-Bus session. Uses the system GObject bindings.
"""
from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import time

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, GLib  # noqa: E402

from ..model import Element, Screen  # noqa: E402
from .base import Driver, DriverError  # noqa: E402

ROLES = {
    "push button": "button", "button": "button", "toggle button": "button",
    "check box": "checkbox", "radio button": "radio", "switch": "checkbox",
    "page tab": "tab", "menu": "menu", "menu item": "menuitem",
    "check menu item": "menuitem", "radio menu item": "menuitem",
    "list item": "listitem", "table cell": "listitem", "tree item": "listitem",
    "text": "textbox", "entry": "textbox", "password text": "password",
    "label": "label", "static": "label", "frame": "window", "dialog": "dialog",
    "alert": "dialog", "file chooser": "dialog", "link": "link",
    "combo box": "combobox", "table row": "listitem", "editbar": "textbox",
    "slider": "slider", "spin button": "textbox", "terminal": "terminal",
    "paragraph": "label", "heading": "label", "caption": "label",
}
CLICKABLE = {"button", "checkbox", "radio", "tab", "menu", "menuitem", "listitem", "link", "combobox"}
# Only actions that mean "press this". Any other first action could do anything.
PRESS_ACTIONS = ("click", "press", "activate", "toggle", "jump", "open")
MAX_NODES = 3000
MAX_DEPTH = 48
MAX_TEXT = 500


class AtspiDriver(Driver):
    def __init__(self, timeout: float = 15.0, quiet: float = 0.25):
        self.timeout = timeout
        self.quiet = quiet
        self.proc: subprocess.Popen | None = None
        self._nodes: dict[int, object] = {}

    # -- lifecycle -----------------------------------------------------------
    def launch(self, argv: list[str], env: dict[str, str]) -> None:
        self.close()
        Atspi.init()
        # Its own process group: that is how we recognize the app's windows and
        # how close() stops exactly what was started here.
        try:
            # Start in the throwaway HOME, so a relative "Save" lands there.
            self.proc = subprocess.Popen(argv, env=env, cwd=env.get("HOME"), start_new_session=True,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as error:
            raise DriverError(f"could not start {argv[0]!r}: {error.strerror}") from error
        end = time.monotonic() + self.timeout
        while time.monotonic() < end:
            if self.proc.poll() is not None:
                raise DriverError(f"app exited with code {self.proc.returncode} during startup")
            if self._window() is not None:
                return
            time.sleep(0.1)
        self.close()
        raise DriverError("no accessible window appeared; the app may not expose accessibility data")

    def close(self) -> None:
        if self.proc is None:
            return
        try:
            os.killpg(self.proc.pid, signal.SIGTERM)
            self.proc.wait(timeout=3)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            pass
        # Always, even if the main process has gone: children may ignore SIGTERM.
        with contextlib.suppress(ProcessLookupError):
            os.killpg(self.proc.pid, signal.SIGKILL)
        self.proc.wait(timeout=3)
        self.proc = None
        self._nodes = {}

    def alive(self) -> bool:
        if self.proc is None:
            return False
        try:  # a closing app needs a moment to actually exit
            self.proc.wait(timeout=1)
            return False
        except subprocess.TimeoutExpired:
            return True

    # -- reading -------------------------------------------------------------
    def _pump(self) -> None:
        context = GLib.MainContext.default()
        while context.iteration(False):
            pass

    def _ours(self, pid: int) -> bool:
        try:
            return self.proc is not None and os.getpgid(pid) == self.proc.pid
        except (ProcessLookupError, PermissionError):
            return False

    def _window(self):
        """The frontmost window of our app: a dialog wins over the main window."""
        self._pump()
        found = []
        try:
            desktop = Atspi.get_desktop(0)
            desktop.clear_cache_single()
            for i in range(desktop.get_child_count()):
                app = desktop.get_child_at_index(i)
                if app is None or not self._ours(app.get_process_id()):
                    continue
                app.clear_cache_single()
                for j in range(app.get_child_count()):
                    win = app.get_child_at_index(j)
                    if win is None:
                        continue
                    win.clear_cache_single()
                    states = win.get_state_set()
                    if not states.contains(Atspi.StateType.SHOWING):
                        continue
                    rank = (ROLES.get(win.get_role_name()) == "dialog" or states.contains(Atspi.StateType.MODAL),
                            states.contains(Atspi.StateType.ACTIVE), j)
                    found.append((rank, win))
        except GLib.Error:
            return None
        return max(found, key=lambda f: f[0])[1] if found else None

    def _read(self) -> Screen:
        window = self._window()
        if window is None:
            raise DriverError("the app has no visible window")
        elements: list[Element] = []
        nodes: dict[int, object] = {}
        truncated = False

        def walk(node, path, depth):
            nonlocal truncated
            if len(elements) >= MAX_NODES or depth > MAX_DEPTH:
                truncated = True
                return
            node.clear_cache_single()
            states = node.get_state_set()
            if depth and not states.contains(Atspi.StateType.SHOWING):
                return
            # The numeric role too, so a translated name can't expose a password.
            secret = node.get_role() == Atspi.Role.PASSWORD_TEXT
            role = "password" if secret else ROLES.get(node.get_role_name(), "group")
            editable = states.contains(Atspi.StateType.EDITABLE)
            if role == "textbox" and not editable:
                role = "label"
            name = (node.get_name() or "").strip()
            if not name and role in CLICKABLE:
                # Icon-only buttons often say what they do only in the description.
                name = self._child_text(node) or (node.get_description() or "").strip()[:120]
            enabled = states.contains(Atspi.StateType.SENSITIVE)
            actions = ()
            if enabled and role in CLICKABLE:
                actions = ("click",)
            elif enabled and role == "textbox" and editable:
                actions = ("type",)
            checked = states.contains(Atspi.StateType.CHECKED) if role in ("checkbox", "radio") else None
            value = ""
            if role == "textbox":
                text = node.get_text_iface()
                if text is not None:
                    value = Atspi.Text.get_text(node, 0, -1)[:MAX_TEXT]
            eid = len(elements)
            elements.append(Element(eid, role, name, path, depth, enabled, checked, actions, value))
            nodes[eid] = node
            if secret:
                return   # nothing under a password field is read
            for i in range(node.get_child_count()):
                child = node.get_child_at_index(i)
                if child is not None:
                    walk(child, path + (i,), depth + 1)

        try:
            walk(window, (), 0)
            title = window.get_name() or ""
        except GLib.Error as error:
            raise DriverError(f"window changed while reading: {error.message}") from error
        self._nodes = nodes
        return Screen(title, elements, truncated)

    def _child_text(self, node, depth: int = 0) -> str:
        """Rows and some buttons carry their text in child labels."""
        parts = []
        for i in range(min(node.get_child_count(), 6)):
            child = node.get_child_at_index(i)
            if child is None:
                continue
            text = (child.get_name() or "").strip()
            if not text and depth < 3:
                text = self._child_text(child, depth + 1)
            if text:
                parts.append(text)
        return " ".join(parts)[:120]

    def snapshot(self) -> Screen:
        """Read until two reads in a row agree, so half-drawn screens are not recorded."""
        end = time.monotonic() + self.timeout
        previous = None
        while True:
            time.sleep(self.quiet)
            try:
                current = self._read()
            except DriverError:
                if self.proc is None or self.proc.poll() is not None or time.monotonic() > end:
                    raise
                previous = None
                continue
            if previous is not None and previous == current:
                return current
            if time.monotonic() > end:
                return current
            previous = current

    # -- acting --------------------------------------------------------------
    def act(self, element: Element, action: str, text: str = "") -> None:
        node = self._nodes.get(element.id)
        if node is None or action not in element.actions:
            raise DriverError(f"cannot {action} {element.role} {element.name!r}")
        try:
            node.clear_cache_single()
            states = node.get_state_set()
            if not (states.contains(Atspi.StateType.SHOWING) and states.contains(Atspi.StateType.SENSITIVE)):
                raise DriverError(f"{element.name!r} is no longer available")
            if action == "type":
                if not Atspi.EditableText.set_text_contents(node, text):
                    raise DriverError(f"could not type into {element.name!r}")
            elif not self._mouse_click(node):
                # A real click first: pressing through the accessibility API
                # freezes apps that open a blocking dialog from the handler.
                self._press(node, element.name)
        except GLib.Error as error:
            raise DriverError(f"{action} failed: {error.message}") from error
        except (OSError, subprocess.SubprocessError) as error:
            raise DriverError(f"{action} failed: {error}") from error

    def _press(self, node, name: str) -> None:
        count = Atspi.Action.get_n_actions(node) if node.get_action_iface() is not None else 0
        names = [(Atspi.Action.get_action_name(node, i) or "").lower() for i in range(count)]
        for wanted in PRESS_ACTIONS:
            if wanted in names:
                Atspi.Action.do_action(node, names.index(wanted))
                return
        raise DriverError(f"{name!r} has no usable position or press action")

    def _mouse_click(self, node) -> bool:
        # Only GTK 3 positions have been verified. GTK 4 reports every control at
        # 0,0, and clicking a wrong position could press something destructive.
        app = node.get_application()
        if app.get_toolkit_name().lower() != "gtk" or not app.get_toolkit_version().startswith("3."):
            return False
        box = Atspi.Component.get_extents(node, Atspi.CoordType.SCREEN)
        x, y = box.x + box.width // 2, box.y + box.height // 2
        if box.width <= 0 or box.height <= 0 or box.x < 0 or box.y < 0 or (box.x, box.y) == (0, 0):
            return False
        if not self._in_view(node, x, y):
            return False
        # No check of which window is on top: the CLI always uses a private display.
        subprocess.run(["xdotool", "mousemove", str(x), str(y), "click", "1"], check=True, timeout=10)
        return True

    def _in_view(self, node, x: int, y: int) -> bool:
        """A scrolled-away control still reports a position, and whatever is drawn
        there instead would receive the click. Require the point to be inside
        every scrolling area and the window that contain the control."""
        parent = node.get_parent()
        for _ in range(MAX_DEPTH):
            if parent is None:
                return True
            role = parent.get_role_name()
            if role == "application" or role == "menu":
                return True  # popup menus are drawn outside their parents
            if role in ("scroll pane", "viewport", "frame", "dialog", "file chooser", "alert"):
                area = Atspi.Component.get_extents(parent, Atspi.CoordType.SCREEN)
                if not (area.x <= x < area.x + area.width and area.y <= y < area.y + area.height):
                    return False
            parent = parent.get_parent()
        return False

    def screenshot(self, path: str) -> bool:
        try:
            return subprocess.run(["import", "-window", "root", path], timeout=15,
                                  stderr=subprocess.DEVNULL).returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False
