"""Record what a traced process does (files, execs, connects) using strace."""
from __future__ import annotations

import codecs
import os
import re
import shutil
import subprocess
import tempfile
import time

from ..model import Effect
from .base import Tracer

# "?" lets strace ignore syscalls that do not exist on this architecture.
_SYSCALLS = [
    "open", "openat", "openat2", "creat", "truncate", "mkdir", "mkdirat", "rmdir", "unlink", "unlinkat",
    "rename", "renameat", "renameat2", "link", "linkat", "symlink", "symlinkat", "execve", "execveat",
    "connect", "chdir", "fchdir", "clone", "clone3", "fork", "vfork",
]

_LINE = re.compile(r"^(\d+)\s+(.*)$")
_RESUMED = re.compile(r"^<\.\.\. (\w+) resumed>\s?(.*)$")
_CALL = re.compile(r"^(\w+)\((.*)\)\s+= (.*)$")
_TOKEN = re.compile(r'(?:AT_FDCWD|\b\d+)<((?:[^>\\]|\\.)*)>|"((?:[^"\\]|\\.)*)"')
_UNFINISHED = "<unfinished ...>"

_NOISE_PATH = re.compile(
    r"^/(proc|sys|dev)(/|$)"
    r"|^/run/user/\d+/(bus|at-spi|dconf|gvfs|doc|wayland|pulse|pipewire|keyring|ICEauthority)"
    r"|^/tmp/(\.X11-unix|\.ICE-unix|\.X\d+-lock|dbus-)"
    r"|/(\.cache|var/cache)/(fontconfig|mesa_shader_cache[^/]*|gtk-[^/]*|icon[^/]*|thumbnails)(/|$)"
    r"|/\.fontconfig(/|$)|/icon-theme\.cache|/__pycache__(/|$)"
    r"|/at-spi2?-|/dconf(/|$)|/\.Xauthority|/\.ICEauthority|/recently-used\.xbel"
)
_NOISE_SOCKET = re.compile(
    r"X11-unix|ICE-unix|dbus|at-spi|dconf|wayland-|pipewire|/pulse/|nscd/socket"
    r"|^/run/user/\d+/(bus$|gvfs|keyring)|^/(var/)?run/systemd/"
)
_NOISE_EXEC = re.compile(r"/(dbus-launch|dbus-daemon|dconf-service|at-spi[^/]*)$")


def _unescape(text: str) -> str:
    return codecs.escape_decode(text.encode())[0].decode("utf-8", "replace")


class _Parser:
    """Incremental strace log parser. Produces (offset, op, args) tuples."""

    def __init__(self, default_cwd: str):
        self.default_cwd = default_cwd
        self.pos = 0
        self.events: list[tuple[int, str, tuple[str, ...]]] = []
        self.pending: dict[str, str] = {}
        self.group: dict[str, str] = {}   # pid -> key of the cwd it shares
        self.cwds: dict[str, str] = {}

    def feed(self, data: bytes) -> None:
        end = data.rfind(b"\n") + 1       # a partial last line waits for more
        for raw in data[:end].split(b"\n")[:-1]:
            self._line(raw.decode("utf-8", "replace"), self.pos)
            self.pos += len(raw) + 1

    def _line(self, line: str, offset: int) -> None:
        m = _LINE.match(line)
        if not m:
            return
        pid, body = m.groups()
        if body.endswith(_UNFINISHED):
            self.pending[pid] = body[: -len(_UNFINISHED)].rstrip()
            return
        r = _RESUMED.match(body)
        if r:
            name, rest = r.groups()
            head = self.pending.pop(pid, None)
            if head is None and name == "execve":
                # execve from a non-leader thread resumes under the leader's pid
                other = next((p for p, h in self.pending.items()
                              if h.startswith("execve(")), None)
                head = self.pending.pop(other, None) if other else None
            if head is None:
                return
            body = head + rest
        call = _CALL.match(body)
        if call:
            self._call(pid, *call.groups(), offset)

    def _cwd(self, pid: str) -> str:
        key = self.group.get(pid, pid)
        if key not in self.cwds:
            # A child can log before its parent's clone() line completes.
            for parent, head in self.pending.items():
                if head.startswith(("clone", "fork(", "vfork(")):
                    return self.cwds.get(self.group.get(parent, parent), self.default_cwd)
        return self.cwds.get(key, self.default_cwd)

    def _set_cwd(self, pid: str, cwd: str) -> None:
        self.cwds[self.group.get(pid, pid)] = cwd

    def _call(self, pid: str, name: str, args: str, ret: str, offset: int) -> None:
        paths: list[str] = []
        dirfd = None
        for deco, string in _TOKEN.findall(args):
            if deco:
                dirfd = _unescape(deco)
                if f"AT_FDCWD<{deco}>" in args:
                    self._set_cwd(pid, dirfd)
                continue
            path = _unescape(string)
            if path and not path.startswith("/"):
                base = dirfd if dirfd and dirfd.startswith("/") else self._cwd(pid)
                path = os.path.join(base, path)
            paths.append(os.path.normpath(path) if path else (dirfd or ""))
            dirfd = None

        if name == "connect":
            self._connect(pid, args, ret, offset)
            return
        if ret.startswith(("-1", "?")):
            return
        if name in ("clone", "clone3", "fork", "vfork"):
            child = ret.split()[0].split("<")[0]
            if "CLONE_THREAD" in args or "CLONE_FS" in args:
                self.group[child] = self.group.get(pid, pid)
            else:
                self.cwds.setdefault(child, self._cwd(pid))
        elif name == "chdir" and paths:
            self._set_cwd(pid, paths[0])
        elif name == "fchdir" and dirfd:
            self._set_cwd(pid, dirfd)
        elif not paths:
            return
        elif name in ("open", "openat", "openat2", "creat"):
            if name != "creat" and not re.search(r"O_(WRONLY|RDWR|CREAT|TRUNC)", args):
                return
            fd = re.match(r"\d+<((?:[^>\\]|\\.)*)>", ret)
            real = _unescape(fd.group(1)) if fd else ""
            self._add(offset, "write", real if real.startswith("/") else paths[0])
        elif name in ("truncate", "mkdir", "mkdirat", "link", "linkat", "symlink", "symlinkat"):
            self._add(offset, "write", paths[-1])
        elif name in ("unlink", "unlinkat", "rmdir"):
            self._add(offset, "delete", paths[0])
        elif name.startswith("rename") and len(paths) >= 2:
            self._add(offset, "rename", paths[0], paths[1])
        elif name in ("execve", "execveat"):
            self._add(offset, "exec", paths[0])

    def _connect(self, pid: str, args: str, ret: str, offset: int) -> None:
        failed = ret.startswith("-1") and not ret.startswith(("-1 EINPROGRESS", "-1 ECONNREFUSED",
                                                              "-1 ETIMEDOUT"))
        if "sa_family=AF_UNIX" in args:
            m = re.search(r'sun_path=(@?)"((?:[^"\\]|\\.)*)"', args)
            if not m or ret.startswith("-1"):
                return
            path = _unescape(m.group(2))
            if m.group(1):
                path = "@" + path
            elif not path.startswith("/"):
                path = os.path.join(self._cwd(pid), path)
            self._add(offset, "connect", path)
        elif "sa_family=AF_INET" in args and not failed:
            port = re.search(r"sin6?_port=htons\((\d+)\)", args)
            addr = (re.search(r'inet_addr\("([^"]+)"\)', args)
                    or re.search(r'inet_pton\(AF_INET6, "([^"]+)"', args))
            if port and addr and port.group(1) != "0":   # port 0: resolver probes
                host = addr.group(1)
                if ":" in host:
                    host = f"[{host}]"
                self._add(offset, "connect", f"{host}:{port.group(1)}")

    def _add(self, offset: int, op: str, *args: str) -> None:
        self.events.append((offset, op, args))


class StraceTracer(Tracer):
    """strace wrapper. With watch_root, file effects are limited to that tree."""

    def __init__(self, log_dir: str, watch_root: str | None = None):
        self.log_dir = os.path.abspath(log_dir)
        os.makedirs(self.log_dir, exist_ok=True)
        fd, self.log_path = tempfile.mkstemp(prefix="strace-", suffix=".log", dir=self.log_dir)
        os.close(fd)
        self.watch_roots = () if watch_root is None else tuple(
            {os.path.abspath(watch_root), os.path.realpath(watch_root)})
        self._parser = _Parser(os.getcwd())
        self._available: bool | None = None

    def _command(self, log: str, argv: list[str]) -> list[str]:
        # -D keeps the app as the direct child, so Popen.pid and signals refer to it.
        # -A appends, so several wrapped launches can share one log.
        return [shutil.which("strace") or "strace", "-D", "-f", "-qq", "-y", "-A",
                "-s", "4096", "-o", log, "-e", "signal=none",
                "-e", "trace=" + ",".join("?" + s for s in _SYSCALLS), "--", *argv]

    def available(self) -> bool:
        if self._available is None:
            self._available = self._probe()
        return self._available

    def _probe(self) -> bool:
        true = shutil.which("true")
        if not shutil.which("strace") or not true:
            return False
        fd, log = tempfile.mkstemp(prefix="probe-", dir=self.log_dir)
        os.close(fd)
        try:
            subprocess.run(self._command(log, [true]), capture_output=True, timeout=10)
            for _ in range(40):
                if os.path.getsize(log):
                    with open(log, "rb") as f:
                        if b"execve(" in f.read():
                            return True
                time.sleep(0.05)
            return False
        except (OSError, subprocess.SubprocessError):
            return False
        finally:
            os.unlink(log)

    def wrap(self, argv: list[str]) -> list[str]:
        if not self.available():
            return list(argv)
        return self._command(self.log_path, argv)

    def _update(self) -> None:
        """Parse new log data, after waiting (at most 1s) for writes to settle."""
        # Without strace nothing was wrapped, so there is nothing to wait for.
        deadline = time.monotonic() + 1.0 if self._available else 0.0
        size = os.path.getsize(self.log_path)
        while time.monotonic() < deadline:
            time.sleep(0.05)
            new = os.path.getsize(self.log_path)
            if new == size:
                break
            size = new
        with open(self.log_path, "rb") as f:
            f.seek(self._parser.pos)
            self._parser.feed(f.read())

    def set_cwd(self, path: str) -> None:
        """Where the next traced app starts, for resolving its relative paths."""
        self._parser.default_cwd = path

    def mark(self) -> int:
        self._update()
        return self._parser.pos

    def _visible(self, path: str) -> bool:
        if path == self.log_path:
            return False
        if self.watch_roots:
            # An explicitly watched tree is never treated as noise.
            return any(path == r or path.startswith(r.rstrip("/") + "/")
                       for r in self.watch_roots)
        return not _NOISE_PATH.search(path)

    def effects_since(self, mark: int) -> list[Effect]:
        self._update()
        found: dict[Effect, None] = {}      # insertion-ordered set

        def add(kind: str, target: str) -> None:
            found.setdefault(Effect(kind, target))

        for offset, op, args in self._parser.events:
            if offset < mark:
                continue
            if op == "write" and self._visible(args[0]):
                add("file_write", args[0])
            elif op == "delete" and self._visible(args[0]):
                add("file_delete", args[0])
            elif op == "rename":
                src, dst = args
                # Atomic save: a temp file written then renamed is just a write of dst.
                if Effect("file_write", src) in found:
                    del found[Effect("file_write", src)]
                elif self._visible(src):
                    add("file_delete", src)
                if self._visible(dst):
                    add("file_write", dst)
            elif op == "exec" and not _NOISE_EXEC.search(args[0]):
                add("exec", args[0])
            elif op == "connect" and not _NOISE_SOCKET.search(args[0]):
                add("connect", args[0])
        return list(found)
