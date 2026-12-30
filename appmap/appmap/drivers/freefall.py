"""Driver built on Freefall's unmodified desktop client (github.com/walidboulanouar/freefall, MIT).

The client reads and presses the app through the OS accessibility API. Here
Python takes the place of Freefall's "brain": a loopback WebSocket server, with
no model, that the client connects to. Setup and limits: docs/freefall-driver.md.

Tested on Linux (X11) and on a Windows CI runner.
"""
from __future__ import annotations

import base64
import contextlib
import hashlib
import hmac
import json
import os
import secrets
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from ..model import CLICK, TYPE, Element, Screen
from .base import Driver, DriverError

WINDOWS = sys.platform == "win32"
PINNED_COMMIT = "07f946267b24154658c5506bef07ae13e83a074e"
BINARY_ENV = "APPMAP_FREEFALL_BIN"
BUILD_DIR = Path(__file__).resolve().parents[2] / "build" / "freefall"
SESSION_PATH = "/v1/session"
MAX_MESSAGE = 32 * 1024 * 1024

# Freefall role -> appmap role. Anything else that is listed becomes "group".
ROLES = {
    "button": "button", "checkbox": "checkbox", "radio": "radio", "tab": "tab", "menuitem": "menuitem",
    "row": "listitem", "cell": "listitem", "link": "link", "field": "textbox", "password": "password",
    "text": "label", "terminal": "label",
}
CLICKABLE = {"button", "checkbox", "radio", "tab", "menuitem", "listitem", "link"}


def default_binary() -> str:
    name = "freefall-windows.exe" if WINDOWS else "freefall-linux"
    return os.environ.get(BINARY_ENV) or str(BUILD_DIR / "clients" / "target" / "release" / name)


# -- protocol ----------------------------------------------------------------
def proof(token: str, role: str, nonce: str) -> str:
    """Freefall's owner proof (clients/core/src/owner.rs). role: "app" or "brain"."""
    return hmac.new(token.encode(), f"freefall owner {role}\n{nonce}".encode(), hashlib.sha256).hexdigest()


def accept_key(key: str) -> str:
    return base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()


def frame(opcode: int, payload: bytes) -> bytes:
    """One unmasked (server to client) WebSocket frame."""
    size = len(payload)
    if size < 126:
        head = bytes([0x80 | opcode, size])
    elif size < 65536:
        head = bytes([0x80 | opcode, 126]) + struct.pack(">H", size)
    else:
        head = bytes([0x80 | opcode, 127]) + struct.pack(">Q", size)
    return head + payload


def _exactly(stream, count: int) -> bytes:
    data = stream.read(count)
    if data is None or len(data) != count:
        raise ConnectionError("the client closed the connection")
    return data


class WebSocket:
    """The server side of one connection; just what the Freefall client uses."""

    def __init__(self, sock: socket.socket):
        self.sock, self.stream = sock, sock.makefile("rb")
        self.lock = threading.Lock()

    def handshake(self) -> None:
        lines, total = [], 0
        while (line := self.stream.readline(4096)) != b"\r\n":
            total += len(line)
            if not line or total > 16384:
                raise ConnectionError("not a WebSocket request")
            lines.append(line.decode("latin-1").strip())
        headers = {k.strip().lower(): v.strip() for k, _, v in (h.partition(":") for h in lines[1:])}
        if not lines or lines[0].split()[:2] != ["GET", SESSION_PATH] or "sec-websocket-key" not in headers:
            raise ConnectionError("not a Freefall session request")
        self.sock.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                           f"Sec-WebSocket-Accept: {accept_key(headers['sec-websocket-key'])}\r\n\r\n").encode())

    def receive(self) -> tuple[int, bytes]:
        """The next text (1) or binary (2) message."""
        message, kind = b"", 0
        while True:
            first, second = _exactly(self.stream, 2)
            size = second & 127
            if size == 126:
                size = struct.unpack(">H", _exactly(self.stream, 2))[0]
            elif size == 127:
                size = struct.unpack(">Q", _exactly(self.stream, 8))[0]
            if not second & 0x80 or size + len(message) > MAX_MESSAGE:
                raise ConnectionError("bad frame from the client")
            mask = _exactly(self.stream, 4)
            data = _exactly(self.stream, size)
            key = int.from_bytes((mask * (size // 4 + 1))[:size], "big")
            data = (int.from_bytes(data, "big") ^ key).to_bytes(size, "big")
            opcode = first & 15
            if opcode == 8:
                raise ConnectionError("the client closed the session")
            if opcode >= 8:
                if opcode == 9:
                    self.write(10, data)
                continue
            kind, message = kind or opcode, message + data
            if first & 0x80:
                return kind, message

    def write(self, opcode: int, payload: bytes) -> None:
        with self.lock:
            self.sock.sendall(frame(opcode, payload))

    def close(self) -> None:
        with contextlib.suppress(OSError):
            self.sock.shutdown(socket.SHUT_RDWR)
        self.sock.close()


class Brain:
    """One session with one client. It listens before the client is started, and
    speaks only to a client that proves it holds `token`."""

    def __init__(self, target_app: str):
        self.target_app = target_app
        self.token = secrets.token_hex(32)
        self.server = socket.create_server(("127.0.0.1", 0))
        self.url = f"ws://127.0.0.1:{self.server.getsockname()[1]}{SESSION_PATH}"
        self.ws: WebSocket | None = None
        self.changed = threading.Condition()
        self.table = ""                    # id of the newest element table
        self.elements: list[dict] | None = None
        self.table_frame = 0               # number of the frame the table was last seen on
        self.frame_seq = 0                 # number of the newest frame
        self.mark = 0                      # tables up to this frame predate the last command
        self.jpeg = b""
        self.truncated = False
        self.results: dict[str, dict] = {}
        self.queries: dict[str, list[dict]] = {}
        self.error = ""
        self.count = 0

    # -- connecting ------------------------------------------------------------
    def connect(self, timeout: float, client_alive=lambda: True) -> None:
        end = time.monotonic() + timeout
        self.server.settimeout(0.2)
        while True:
            if time.monotonic() > end or not client_alive():
                raise DriverError("the Freefall client did not open a verified session")
            try:
                sock, _ = self.server.accept()
            except TimeoutError:
                continue
            except OSError as error:
                raise DriverError(f"stopped listening for the Freefall client: {error}") from error
            sock.settimeout(3)
            ws = WebSocket(sock)
            try:
                ws.handshake()
                nonce = self._verify(ws.receive())
            except (OSError, ValueError, KeyError, TypeError):
                ws.close()   # someone else on this machine: tell it nothing
                continue
            break
        self.server.close()
        sock.settimeout(None)
        self.ws = ws
        self.send("session.created", {"session": "s1", "brain": "appmap", "provider": "none", "decider": "none",
                                      "voice_local": True, "screen_local": True,
                                      "owner_proof": proof(self.token, "brain", nonce)})
        threading.Thread(target=self._read, daemon=True).start()
        self._wait(lambda: self.started, end - time.monotonic(), "the client sent no request")
        self.send("task.updated", {"task_id": 1, "state": "active", "title": "appmap", "origin": "user"})

    started = False

    def _verify(self, message: tuple[int, bytes]) -> str:
        envelope = json.loads(message[1])
        data = envelope["data"]
        nonce = data["owner_nonce"]
        if envelope["type"] != "session.create" or not hmac.compare_digest(
                str(data["owner_proof"]).encode(), proof(self.token, "app", nonce).encode()):
            raise ValueError("unverified client")
        if data["mode"] != "background" or data.get("target_app") != self.target_app:
            raise ValueError("unexpected session")
        return nonce

    # -- messages --------------------------------------------------------------
    def send(self, kind: str, data: dict) -> None:
        if self.ws is None:
            raise DriverError("no Freefall session")
        self.count += 1
        envelope = {"type": kind, "id": str(self.count), "session": "s1", "ts": time.monotonic(), "data": data}
        try:
            self.ws.write(1, json.dumps(envelope).encode())
        except OSError as error:
            raise DriverError(f"lost the Freefall client: {error}") from error

    def _read(self) -> None:
        try:
            while True:
                kind, payload = self.ws.receive()
                with self.changed:
                    self.handle(kind, payload)
                    self.changed.notify_all()
        except (OSError, ValueError, KeyError, TypeError, struct.error) as error:
            with self.changed:
                self.error = str(error) or type(error).__name__
                self.changed.notify_all()

    def handle(self, kind: int, payload: bytes) -> None:
        if kind == 2:   # media: 13-byte header (kind, time, number), then JPEG
            media, _, number = struct.unpack(">BdI", payload[:13])
            if media == 1:
                self.frame_seq, self.jpeg = number, payload[13:]
            return
        envelope = json.loads(payload)
        event, data = envelope["type"], envelope["data"]
        if event == "ax.elements":
            if not data.get("unchanged"):
                self.table, self.elements = data["table"], data.get("elements") or []
                self.truncated = bool(data.get("truncated"))
            if data["table"] == self.table:
                self.table_frame = data["frame_seq"]
        elif event == "computer.command.results":
            self.mark = self.frame_seq
            for result in data["results"]:
                self.results[result["cmd_id"]] = result
        elif event == "ax.result":
            self.queries[data["query_id"]] = data["elements"]
        elif event == "input.text.append":
            self.started = True

    def _wait(self, ready, timeout: float, what: str):
        with self.changed:
            if not self.changed.wait_for(lambda: ready() or self.error, max(timeout, 0)):
                raise DriverError(what)
            if not ready():
                raise DriverError(f"lost the Freefall client: {self.error}")

    # -- requests --------------------------------------------------------------
    def fresh_table(self, timeout: float) -> list[dict]:
        """The newest table read after the last command."""
        self._wait(lambda: self.elements is not None and self.table_frame > self.mark, timeout,
                   "the client reported no window (is it still on screen?)")
        with self.changed:
            return self.elements

    def next_frame(self, timeout: float) -> None:
        seen = self.table_frame
        with contextlib.suppress(DriverError):
            self._wait(lambda: self.table_frame > seen, timeout, "no frame")

    def query(self, timeout: float) -> list[dict]:
        """Read the tree now, between frames."""
        query = f"q{self.count}"
        self.send("ax.query", {"query_id": query})
        self._wait(lambda: query in self.queries, timeout, "the client did not answer a read")
        with self.changed:
            return self.queries.pop(query)

    def command(self, line: str, number: int, timeout: float) -> dict:
        command = f"c{self.count}"
        self.send("computer.commands", {"cmds": [{"cmd_id": command, "line": line, "mode": "background",
                                                  "element": {"table": self.table, "n": number}}]})
        self._wait(lambda: command in self.results, timeout, "the client did not answer the command")
        with self.changed:
            return self.results.pop(command)

    def finish(self) -> None:
        """Ending the task is what makes the client exit on its own."""
        with contextlib.suppress(DriverError):
            self.send("task.updated", {"task_id": 1, "state": "done", "title": "appmap", "origin": "user"})

    def close(self) -> None:
        self.server.close()
        if self.ws:
            self.ws.close()
            self.ws = None


# -- the element table as an appmap screen -----------------------------------
def quote(text: str) -> str:
    """The text of a `type #N "..."` line."""
    for plain, escaped in (("\\", "\\\\"), ('"', '\\"'), ("\n", "\\n"), ("\t", "\\t")):
        text = text.replace(plain, escaped)
    return f'"{text}"'


def _name(item: dict) -> str:
    return (item.get("title") or item.get("label") or item.get("placeholder") or "").strip()


def _inside(inner: dict, outer: dict) -> bool:
    x, y = inner["x"] + inner["w"] // 2, inner["y"] + inner["h"] // 2
    return outer["x"] <= x < outer["x"] + outer["w"] and outer["y"] <= y < outer["y"] + outer["h"]


def without_window_buttons(table: list[dict]) -> list[dict]:
    """Windows lists the title bar's own buttons as if they were the app's. They
    have no automation id and share a row with Minimize. English names only."""
    bar = [i["y"] for i in table if i["role"] == "button" and not i.get("id") and i.get("title") == "Minimize"]
    if not bar:
        return table
    return [i for i in table
            if not (not i.get("id")
                    and ((i.get("title") in ("Minimize", "Maximize", "Restore", "Close") and i["y"] in bar)
                         or (i["role"] == "menuitem" and i.get("title") == "System")))]


def build_screen(table: list[dict], title: str = "",
                 toggled: frozenset = frozenset()) -> tuple[Screen, dict[int, dict]]:
    """Freefall's flat table as a Screen, plus element id -> table row. Text
    inside a list row becomes the row's child and its name; an open dialog
    hides everything else."""
    dialog = next((item["dialog"] for item in table if item.get("dialog")), "")
    items = [i for i in table if i["role"] != "image" and i["role"] != "window" and (not dialog or i.get("dialog"))]
    items.sort(key=lambda i: (i["y"], i["x"]))
    rows = [i for i in items if ROLES.get(i["role"]) == "listitem"]
    children: dict[int, list[dict]] = {id(row): [] for row in rows}
    top = []
    for item in items:
        row = None
        if item["role"] == "text":
            row = next((r for r in rows if _inside(item, r)), None)
        (children[id(row)] if row else top).append(item)

    elements = [Element(0, "dialog" if dialog else "window", title or dialog, (), 0)]
    sources: dict[int, dict] = {}

    def add(item: dict, path: tuple[int, ...]) -> None:
        role = ROLES.get(item["role"], "group")
        name = _name(item)
        if role == "listitem" and not name:
            name = " ".join(_name(c) for c in children[id(item)])[:120]
        enabled = item.get("enabled") is not False
        actions: tuple[str, ...] = ()
        if enabled and role in CLICKABLE:
            actions = (CLICK,)
        elif enabled and role in ("textbox", "password"):
            actions = (TYPE,)
        value = (item.get("value") or "")[:200] if role == "textbox" else ""
        # The client reports no checked state. Note a press, so that a screen
        # with a flipped toggle does not compare equal to the untouched one.
        if _toggle_key(item) in toggled:
            value = "pressed"
        number = len(elements)
        elements.append(Element(number, role, name, path, len(path), enabled, None, actions, value))
        sources[number] = item
        for index, child in enumerate(children.get(id(item), [])):
            add(child, (*path, index))

    for index, item in enumerate(top):
        add(item, (index,))
    return Screen(title or dialog, elements), sources


def _toggle_key(item: dict) -> tuple:
    return (item["role"], _name(item), item["x"], item["y"])


def _identity(item: dict) -> tuple:
    return tuple(item.get(k) for k in ("role", "title", "label", "placeholder", "id", "x", "y", "w", "h"))


def _win32_windows(pid: int) -> list[tuple[int, str]]:
    """The visible top-level windows of a process as (handle, title), topmost first."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32")
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [callback, wintypes.LPARAM]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    found = []

    def visit(window, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(window, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(window):
            title = ctypes.create_unicode_buffer(512)
            user32.GetWindowTextW(window, title, len(title))
            found.append((window, title.value))
        return True

    user32.EnumWindows(callback(visit), 0)
    return found


def _post_click(pid: int, name: str) -> bool:
    """Click a Win32 button of this process without waiting for it. Pressing
    through accessibility does not return while the message box it opens is up,
    and the client hangs with it. False unless exactly one button matches."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32")
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumChildWindows.argtypes = [wintypes.HWND, callback, wintypes.LPARAM]
    for function in (user32.IsWindowVisible, user32.IsWindowEnabled):
        function.argtypes = [wintypes.HWND]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    found = []

    def visit(window, _):
        text, kind = ctypes.create_unicode_buffer(256), ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(window, text, len(text))
        user32.GetClassNameW(window, kind, len(kind))
        if ("button" in kind.value.lower() and text.value.replace("&", "").strip() == name
                and user32.IsWindowVisible(window) and user32.IsWindowEnabled(window)):
            found.append(window)
        return True

    visitor = callback(visit)
    for window, _ in _win32_windows(pid):
        if user32.IsWindowEnabled(window):   # not the one behind a message box
            user32.EnumChildWindows(window, visitor, 0)
    return len(found) == 1 and bool(user32.PostMessageW(found[0], 0x00F5, 0, 0))   # BM_CLICK


# -- the driver --------------------------------------------------------------
class FreefallDriver(Driver):
    def __init__(self, timeout: float = 60.0 if WINDOWS else 15.0, quiet: float = 0.3, binary: str | None = None):
        self.timeout, self.quiet = timeout, quiet
        self.binary = binary or default_binary()
        self.proc: subprocess.Popen | None = None
        self.client: subprocess.Popen | None = None
        self.brain: Brain | None = None
        self.home: str | None = None
        self.app_pid = 0
        self._sources: dict[int, dict] = {}
        self._toggled: set = set()
        self._warned = False

    # -- lifecycle -------------------------------------------------------------
    def launch(self, argv: list[str], env: dict[str, str]) -> None:
        self.close()
        if not os.path.isfile(self.binary):
            raise DriverError(f"Freefall client not found at {self.binary}; run scripts/build_freefall.py")
        if WINDOWS:
            self._refuse_running(argv[0])
        try:
            # No console window on Windows: only the app's own windows belong to it.
            self.proc = subprocess.Popen(argv, env=env, cwd=env.get("HOME"), start_new_session=not WINDOWS,
                                         creationflags=subprocess.CREATE_NO_WINDOW if WINDOWS else 0,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as error:
            raise DriverError(f"could not start {argv[0]!r}: {error.strerror}") from error
        try:
            self._start_client(self._wait_for_window(argv), env)
        except BaseException:
            self.close()
            raise

    def _start_client(self, target: str, env: dict[str, str]) -> None:
        self.home = tempfile.mkdtemp(prefix="appmap-freefall-")
        self.brain = Brain(target)   # listening before the client exists, or Windows starts its own AI brain
        client_env = {k: v for k, v in env.items() if not k.startswith("FREEFALL_") and not k.endswith("_API_KEY")}
        client_env.update(HOME=self.home, USERPROFILE=self.home,
                          FREEFALL_OWNER_TOKEN=self.brain.token, FREEFALL_OWNER_BRAIN=self.brain.url)
        log = os.path.join(self.home, "client.log")
        with open(log, "wb") as output:
            try:
                # --yes: the only recipient of the screen is this process.
                self.client = subprocess.Popen(
                    [self.binary, "--brain", self.brain.url, "--mode", "background", "--private", target,
                     "--text", "appmap", "--yes", "--seconds", "86400"],
                    env=client_env, cwd=self.home, stdin=subprocess.DEVNULL, stdout=output, stderr=output,
                    start_new_session=not WINDOWS)
            except OSError as error:
                raise DriverError(f"could not start the Freefall client: {error.strerror}") from error
        try:
            self.brain.connect(self.timeout, lambda: self.client.poll() is None)
            self.brain.fresh_table(self.timeout)
        except DriverError as error:
            said = Path(log).read_text(errors="replace").strip().splitlines()[-3:]
            raise DriverError(f"{error}; client: {' | '.join(said) or 'no output'}") from error

    def _group(self) -> list[int]:
        """Processes in the app's process group (a tracer may wrap the app)."""
        found = []
        for entry in os.listdir("/proc"):
            if entry.isdigit():
                with contextlib.suppress(OSError):
                    if os.getpgid(int(entry)) == self.proc.pid:
                        found.append(int(entry))
        return sorted(found, reverse=True)

    def _windows_of(self, pid: int) -> list[str]:
        try:
            done = subprocess.run(["xdotool", "search", "--onlyvisible", "--pid", str(pid)],
                                  capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise DriverError(f"xdotool failed: {error}") from error
        return done.stdout.split()

    def _wait_for_window(self, argv: list[str]) -> str:
        """Returns what to pass to --private."""
        end = time.monotonic() + self.timeout
        while time.monotonic() < end:
            if self.proc.poll() is not None:
                raise DriverError(f"app exited with code {self.proc.returncode} during startup")
            if WINDOWS:   # the client matches the program name, not a pid
                if _win32_windows(self.proc.pid):
                    self.app_pid = self.proc.pid
                    return Path(argv[0]).stem
                time.sleep(0.1)
                continue
            for pid in self._group():
                if self._windows_of(pid):
                    self.app_pid = pid
                    return f"pid:{pid}"
            time.sleep(0.1)
        raise DriverError("no window appeared")

    def _refuse_running(self, program: str) -> None:
        """The client picks a window by program name, so a copy you
        already have open could be the one it binds."""
        image = Path(program).stem + ".exe"
        done = subprocess.run(["tasklist", "/NH", "/FI", f"IMAGENAME eq {image}"],
                              capture_output=True, text=True, timeout=20)
        if image.lower() in done.stdout.lower():
            raise DriverError(f"{image} is already running; close it first")

    def close(self) -> None:
        if self.brain:
            self.brain.finish()
        if self.client:
            try:
                self.client.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.client.kill()
                self.client.wait(timeout=3)
            self.client = None
        if self.brain:
            self.brain.close()
            self.brain = None
        if self.proc:
            self._stop_app()
            self.proc = None
        if self.home:
            shutil.rmtree(self.home, ignore_errors=True)
            self.home = None
        self._sources, self._toggled = {}, set()

    def _stop_app(self) -> None:
        if WINDOWS:
            if self.proc.poll() is None:   # the app and what it started
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.proc.pid)],
                               capture_output=True, timeout=20, check=False)
            with contextlib.suppress(subprocess.TimeoutExpired):
                self.proc.wait(timeout=3)
            return
        with contextlib.suppress(ProcessLookupError, subprocess.TimeoutExpired):
            os.killpg(self.proc.pid, signal.SIGTERM)
            self.proc.wait(timeout=3)
        with contextlib.suppress(ProcessLookupError):
            os.killpg(self.proc.pid, signal.SIGKILL)
        self.proc.wait(timeout=3)

    def alive(self) -> bool:
        if self.proc is None:
            return False
        try:
            self.proc.wait(timeout=1)
            return False
        except subprocess.TimeoutExpired:
            return True

    # -- reading ---------------------------------------------------------------
    def _title(self) -> str:
        """The protocol carries no window title; ask the system for the topmost one."""
        if not self.app_pid:
            return ""
        if WINDOWS:
            windows = _win32_windows(self.app_pid)
            return windows[0][1].strip() if windows else ""
        windows = self._windows_of(self.app_pid)
        if not windows:
            return ""
        done = subprocess.run(["xdotool", "getwindowname", windows[-1]], capture_output=True, text=True, timeout=10)
        return done.stdout.strip()

    def snapshot(self) -> Screen:
        """A table from a frame captured after the last command, confirmed by a
        second read a moment later."""
        if self.brain is None:
            raise DriverError("not running")
        end = time.monotonic() + self.timeout
        while True:
            if self.proc is None or self.proc.poll() is not None:
                raise DriverError("the app has exited")
            table = self.brain.fresh_table(self.timeout)
            time.sleep(self.quiet)
            if self.brain.query(self.timeout) == table or time.monotonic() > end:
                break
            self.brain.next_frame(2.0)
        if self.brain.truncated and not self._warned:
            self._warned = True
            print("warning: Freefall lists at most 150 elements; some were left out", file=sys.stderr)
        if WINDOWS:
            table = without_window_buttons(table)
        screen, self._sources = build_screen(table, self._title(), frozenset(self._toggled))
        return screen

    # -- acting ----------------------------------------------------------------
    def act(self, element: Element, action: str, text: str = "") -> None:
        source = self._sources.get(element.id)
        if self.brain is None or source is None or action not in element.actions:
            raise DriverError(f"cannot {action} {element.role} {element.name!r}")
        if element.role == "password":
            raise DriverError("Freefall does not type into password fields in background mode")
        if action == TYPE:
            current = source.get("value") or ""
            if current == text:
                return
            if current:
                raise DriverError(f"{element.name!r} is not empty, and Freefall can only insert text, not replace it")
        with self.brain.changed:
            number = next((i["n"] for i in self.brain.elements or [] if _identity(i) == _identity(source)), None)
        if number is None:
            raise DriverError(f"{element.name!r} is no longer available")
        line = f"press #{number}" if action == CLICK else f"type #{number} {quote(text)}"
        if WINDOWS and element.role == "button" and _post_click(self.app_pid, element.name):
            time.sleep(0.5)
            self.brain.mark = self.brain.table_frame   # read again from a later frame
            return
        result = self.brain.command(line, number, self.timeout)
        if not result.get("ok"):
            why = result.get("error", "unknown error")
            if element.role in ("listitem", "tab") and not WINDOWS:
                why += " (GTK rows and tabs offer no accessibility action, and Freefall on Linux cannot click)"
            raise DriverError(f"Freefall refused to {action} {element.name!r}: {why}")
        if element.role == "checkbox":
            self._toggled ^= {_toggle_key(source)}
        elif element.role == "radio":
            self._toggled.add(_toggle_key(source))

    def screenshot(self, path: str) -> bool:
        """The client's newest frame (only the app's windows), converted by ImageMagick."""
        convert = shutil.which("magick") or (None if WINDOWS else shutil.which("convert"))
        if not (self.brain and self.brain.jpeg and convert):
            return False
        try:
            return subprocess.run([convert, "jpg:-", path], input=self.brain.jpeg, timeout=15,
                                  stderr=subprocess.DEVNULL).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False
