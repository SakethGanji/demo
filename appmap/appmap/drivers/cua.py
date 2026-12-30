"""Driver over trycua's cua-driver (MCP on stdio). Tested on Linux/X11 only, with 0.87.0.

See docs/cua-evaluation.md. Needs a window manager: tabs, rows and combo boxes
are clicked with real input, which cua refuses without one.
"""
from __future__ import annotations

import json
import os
import queue
import re
import shutil
import signal
import subprocess
import threading
import time

from ..model import Element, Screen
from .base import Driver, DriverError

# Set last, so a caller's env cannot turn telemetry back on.
_NO_TELEMETRY = {"DO_NOT_TRACK": "1", "CUA_TELEMETRY": "0", "CUA_DRIVER_RS_TELEMETRY_ENABLED": "0"}

_ROLES = {
    "push button": "button", "toggle button": "button", "check box": "checkbox",
    "radio button": "radio", "text": "textbox", "entry": "textbox", "password text": "textbox",
    "page tab": "tab", "menu": "menuitem", "menu item": "menuitem",
    "check menu item": "menuitem", "radio menu item": "menuitem", "list item": "listitem",
    "table cell": "listitem", "tree item": "listitem", "combo box": "combobox",
    "frame": "window", "alert": "dialog", "file chooser": "dialog",
    "panel": "group", "filler": "group",
}
_CLICKABLE = {"button", "checkbox", "radio", "tab", "menuitem", "listitem", "combobox"}
_ROW = re.compile(r"^( *)- (?:\[(\d+)\] )?([a-z][a-z \-]*[a-z])(.*)$", re.DOTALL)
_NAME = re.compile(r'^(?: =)? "(.*)"$', re.DOTALL)


class CuaDriver(Driver):
    def __init__(self, binary: str | None = None, timeout: float = 30.0) -> None:
        # Point at the native binary (cua_driver/bin/cua-driver in the wheel).
        self._binary = binary or os.environ.get("CUA_DRIVER_BIN") or shutil.which("cua-driver")
        self._timeout = timeout
        self._app: subprocess.Popen | None = None
        self._mcp: subprocess.Popen | None = None
        self._lines: queue.Queue = queue.Queue()
        self._id = 0
        self._window: tuple[int, int] | None = None  # pid, window_id
        self._tokens: dict[int, str] = {}

    # -- Driver -----------------------------------------------------------

    def launch(self, argv: list[str], env: dict[str, str]) -> None:
        if not self._binary:
            raise DriverError("cua-driver not found; set CUA_DRIVER_BIN")
        full = {**os.environ, **env, **_NO_TELEMETRY}
        try:
            self._mcp = subprocess.Popen(
                [self._binary, "mcp", "--legacy-mcp"], env=full, text=True,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            threading.Thread(target=self._pump, args=(self._mcp, self._lines), daemon=True).start()
            self._rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                     "clientInfo": {"name": "appmap", "version": "0"}})
            self._app = subprocess.Popen(argv, env=full, start_new_session=True)
            deadline = time.monotonic() + self._timeout
            while True:
                try:
                    if self.snapshot().elements:
                        return
                except DriverError:
                    if time.monotonic() > deadline or self._app.poll() is not None:
                        raise
                if time.monotonic() > deadline:
                    raise DriverError("app window never became readable")
                time.sleep(0.2)
        except BaseException:
            self.close()
            raise

    def snapshot(self) -> Screen:
        """Read until two consecutive reads agree."""
        deadline = time.monotonic() + 5.0
        previous = None
        while True:
            screen, tokens = self._read()
            if screen == previous or time.monotonic() > deadline:
                self._tokens = tokens
                return screen
            previous = screen
            time.sleep(0.2)

    def act(self, element: Element, action: str, text: str = "") -> None:
        if action not in ("click", "type"):
            raise DriverError(f"unknown action {action!r}")
        # Tokens die on every read, so look the element up again.
        now = next((e for e in self.snapshot().elements if e.path == element.path), None)
        if now is None or (now.role, now.name) != (element.role, element.name):
            raise DriverError(f"element gone or changed: {element.role} {element.name!r}")
        if not now.enabled or action not in now.actions:
            raise DriverError(f"cannot {action} {now.role} {now.name!r}")
        token = self._tokens[now.id]
        if action == "type":
            # Replaces the content; cua's type_text would insert at the caret.
            self._call("set_value", element_token=token, value=text)
            return
        result = self._tool("click", element_token=token)
        if result.get("structuredContent", {}).get("code") == "background_unavailable":
            # The refusal sent nothing, but take a fresh token before retrying.
            self.snapshot()
            result = self._tool("click", element_token=self._tokens[now.id], delivery_mode="foreground")
        self._check("click", result)

    def close(self) -> None:
        if self._app:
            # Its own session, so the group holds only what we started.
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(self._app.pid, sig)
                    self._app.wait(3)
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    pass
            self._app = None
        if self._mcp:
            try:
                self._mcp.stdin.close()
                self._mcp.wait(5)
            except (OSError, subprocess.TimeoutExpired):
                self._mcp.kill()
                self._mcp.wait()
            self._mcp = None
        self._lines = queue.Queue()
        self._window, self._tokens = None, {}

    def screenshot(self, path: str) -> bool:
        if not self._window:
            return False
        pid, window_id = self._window
        try:
            self._call("get_window_state", pid=pid, window_id=window_id, display_only=True,
                       include_accessibility_tree=False, screenshot_out_file=os.path.abspath(path))
        except DriverError:
            return False
        return os.path.exists(path)

    # -- reading ----------------------------------------------------------

    def _front_window(self) -> tuple[int, int]:
        if not self._app:
            raise DriverError("no app launched")
        pids, todo = [], [self._app.pid]
        while todo:
            pid = todo.pop()
            pids.append(pid)
            try:
                with open(f"/proc/{pid}/task/{pid}/children") as f:
                    todo += map(int, f.read().split())
            except OSError:
                pass  # not Linux, or the process exited
        windows = [w for pid in pids
                   for w in self._call("list_windows", pid=pid).get("windows", [])]
        if not windows:
            raise DriverError("app has no window")
        front = max(windows, key=lambda w: -1 if w.get("z_index") is None else w["z_index"])
        return front["pid"], front["window_id"]

    def _read(self) -> tuple[Screen, dict[int, str]]:
        self._window = pid, window_id = self._front_window()
        state = self._call("get_window_state", pid=pid, window_id=window_id, include_screenshot=False,
                           tree_format="both", max_elements=5000, timeout_ms=4000)
        if state.get("truncated"):
            raise DriverError("element tree was truncated")
        return _parse(state)

    # -- MCP --------------------------------------------------------------

    @staticmethod
    def _pump(proc: subprocess.Popen, lines: queue.Queue) -> None:
        for line in proc.stdout:
            lines.put(line)
        lines.put(None)

    def _rpc(self, method: str, params: dict) -> dict:
        if not self._mcp:
            raise DriverError("cua-driver is not running")
        self._id += 1
        try:
            self._mcp.stdin.write(json.dumps(
                {"jsonrpc": "2.0", "id": self._id, "method": method, "params": params}) + "\n")
            self._mcp.stdin.flush()
            while True:
                line = self._lines.get(timeout=self._timeout)
                if line is None:
                    raise DriverError("cua-driver exited")
                message = json.loads(line)
                if message.get("id") == self._id:
                    break
        except (OSError, queue.Empty, ValueError) as e:
            raise DriverError(f"cua-driver {method} failed: {e!r}") from e
        if "error" in message:
            raise DriverError(f"cua-driver {method}: {message['error']}")
        return message["result"]

    def _tool(self, name: str, **arguments) -> dict:
        return self._rpc("tools/call", {"name": name, "arguments": arguments})

    @staticmethod
    def _check(name: str, result: dict) -> dict:
        if result.get("isError"):
            detail = " ".join(c.get("text", "") for c in result.get("content", []))
            raise DriverError(f"{name}: {detail}")
        return result.get("structuredContent", {})

    def _call(self, name: str, **arguments) -> dict:
        return self._check(name, self._tool(name, **arguments))


def _parse(state: dict) -> tuple[Screen, dict[int, str]]:
    """Nesting comes from tree_markdown, details from the structured elements.

    Paths count the nodes cua shows (it drops anonymous containers), so they are
    not raw accessibility child indexes.
    """
    rows = {e["element_index"]: e for e in state.get("elements", [])}
    nodes: list[dict] = []
    stack: list[tuple[int, dict]] = []  # indent, node
    # A name can contain newlines, so split only where the next row starts.
    for line in re.split(r"\n(?= *- )", state.get("tree_markdown", "").rstrip("\n")):
        match = _ROW.match(line)
        if not match:
            continue
        indent, index, role, rest = len(match[1]), match[2], match[3], match[4]
        row = rows.get(int(index), {}) if index is not None else {}
        name = _NAME.match(rest)
        node = {"role": _ROLES.get(role, role.replace(" ", "")), "row": row, "children": [],
                "name": row.get("label", "") if index is not None else (name[1] if name else "")}
        while stack and stack[-1][0] >= indent:
            stack.pop()
        if stack:
            stack[-1][1]["children"].append(node)
        else:
            nodes.append(node)
        stack.append((indent, node))

    screen = Screen(title=state.get("window_title", ""))
    tokens: dict[int, str] = {}

    def text_of(node: dict) -> str:
        return " ".join(filter(None, (c["name"] or text_of(c) for c in node["children"])))

    def walk(node: dict, path: tuple[int, ...]) -> None:
        row, role = node["row"], node["role"]
        # Hidden notebook pages are listed without a frame.
        if row and "frame" not in row and row.get("description", "").startswith("off-screen"):
            return
        number = len(screen.elements)
        actions = ()
        if row and role == "textbox":
            actions = ("type",)
        elif row and (role in _CLICKABLE or row.get("actions")):
            actions = ("click",)
        name = node["name"] or (text_of(node) if role == "listitem" else "")
        screen.elements.append(Element(
            id=number, role=role, name=name, path=path, depth=len(path),
            enabled=row.get("enabled", True),
            # cua does not report check box state.
            checked=row.get("selected") if role == "radio" else None,
            actions=actions, value=row.get("value", "")))
        if row:
            tokens[number] = row["element_token"]
        for i, child in enumerate(node["children"]):
            walk(child, path + (i,))

    for root in nodes:
        walk(root, ())
    return screen, tokens
