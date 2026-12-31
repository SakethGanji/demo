"""The Windows counterpart of strace.py: a real-time consumer of Event Tracing
for Windows (ETW), using only ctypes and the providers that ship with Windows.

Starting a kernel trace needs an elevated (administrator) process. Without it
the tracer reports itself unavailable and no effects are recorded.

Only the app's own process tree is attributed: the app must be started by this
process, and work handed to a service or an already running program is not seen.
Writes through memory-mapped files and UDP traffic are not recorded.

The ctypes layouts were checked against pywintrace (Apache-2.0), see NOTICE.
"""
from __future__ import annotations

import atexit
import contextlib
import ctypes as ct
import itertools
import ntpath
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time

from ..model import Effect
from .base import Tracer

SESSION_PREFIX = "appmap-etw-"
PROCESS = "22fb2cd6-0e7b-422b-a0c7-2fad1fd0e716"   # Microsoft-Windows-Kernel-Process
FILE = "edd08927-9cc4-4e65-b970-c2560fb5c289"      # Microsoft-Windows-Kernel-File
# Not Kernel-Network: that reports only connections that succeed, and this also has the refused ones.
TCPIP = "2f07e2ee-15db-40f1-90ef-9d7ba282188a"     # Microsoft-Windows-TCPIP
# Keywords: processes; create, write, file IO, operation end, delete, rename, new file; connect path.
PROVIDERS = {PROCESS: 0x10, FILE: 0x80 | 0x200 | 0x20 | 0x40 | 0x400 | 0x800 | 0x1000, TCPIP: 0x400000000}

# Event id -> the properties read from it.
_FILE_OBJECT = ("Irp", "FileObject")
WANTED = {
    (PROCESS, 1): ("ProcessID", "ParentProcessID", "ImageName"),
    (PROCESS, 2): ("ProcessID",),
    (FILE, 12): (*_FILE_OBJECT, "CreateOptions", "FileName"),        # Create (open)
    (FILE, 14): ("FileObject",),                                     # Close
    (FILE, 16): _FILE_OBJECT,                                        # Write
    (FILE, 17): (*_FILE_OBJECT, "InfoClass"),                        # SetInformation
    (FILE, 24): ("Irp", "Status"),                                   # OperationEnd
    (FILE, 26): (*_FILE_OBJECT, "FilePath"),                         # DeletePath
    (FILE, 27): (*_FILE_OBJECT, "FilePath"),                         # RenamePath
    (FILE, 28): (*_FILE_OBJECT, "FilePath"),                         # SetLinkPath
    (FILE, 30): (*_FILE_OBJECT, "CreateOptions", "FileName"),        # CreateNewFile
    (TCPIP, 1002): ("RemoteAddress",),                               # TCP connect requested
}
_STRINGS = {"ImageName", "FileName", "FilePath"}

# Windows' and PowerShell's own housekeeping.
_NOISE_PATH = re.compile(
    r"\\Microsoft\\Windows\\(PowerShell|Caches|INetCache|Explorer)(\\|$)"
    r"|\\Microsoft\\CLR_[^\\]*(\\|$)|ModuleAnalysisCache|__PSScriptPolicyTest_|\\__pycache__(\\|$)"
    r"|^[a-z]:\\\$|^[a-z]:\\Windows\\(Prefetch|ServiceProfiles)\\",
    re.IGNORECASE)
_NOISE_EXEC = re.compile(r"\\(conhost|WerFault)\.exe$", re.IGNORECASE)


class Model:
    """Turns decoded events into the app's effects. Knows nothing about ctypes."""

    def __init__(self, own_pid: int):
        self.own_pid = own_pid
        self.app_name = ""                            # image name of the app being started
        self.roots = 0                                # app processes seen since expect()
        self.pids: set[int] = set()                   # the app and its children
        self.events: list[list] = []                  # [time, op, args, failed]
        self.objects: dict[int, str] = {}             # file object -> NT path
        self.pending: dict[int, list] = {}            # irp -> events awaiting their status
        self.sentinel, self.seen = "", False
        self.last = 0.0                               # when an event of the app last arrived

    def expect(self, app_name: str) -> None:
        self.app_name, self.roots = app_name.lower(), 0

    def wants(self, provider: str, event: int, header_pid: int) -> bool:
        """Whether the event is worth decoding."""
        if (provider, event) not in WANTED:
            return False
        if provider == TCPIP:
            return header_pid in self.pids            # raised by the connecting thread
        if provider == FILE:
            if event == 24:
                return bool(self.pending)
            return header_pid in self.pids or (event == 12 and header_pid == self.own_pid)
        return True

    def feed(self, when: int, provider: str, event: int, pid: int, data: dict) -> None:
        if provider == PROCESS:
            self._process(when, event, data)
        elif provider == TCPIP:
            target = endpoint(data["RemoteAddress"])
            if target:
                self._add(when, "connect", target)
        elif pid == self.own_pid:
            if event == 12 and self.sentinel and data["FileName"].endswith(self.sentinel):
                self.seen = True
        else:
            self._file(when, event, data)

    def _process(self, when: int, event: int, data: dict) -> None:
        pid = data["ProcessID"]
        if event == 2:
            self.pids.discard(pid)
            return
        parent, image = data["ParentProcessID"], data["ImageName"]
        self.pids.discard(pid)                        # a reused number
        if parent == self.own_pid and ntpath.basename(image).lower() == self.app_name:
            self.roots += 1
        elif parent not in self.pids:
            return
        self.pids.add(pid)
        self._add(when, "exec", image)

    def _file(self, when: int, event: int, data: dict) -> None:
        if event == 24:
            waiting = self.pending.pop(data["Irp"], ())
            if data["Status"] >= 0xC0000000:          # the operation failed
                for entry in waiting:
                    entry[3] = True
            return
        handle = data["FileObject"]
        if event == 14:
            self.objects.pop(handle, None)
            return
        irp, entry = data["Irp"], None
        self.pending.pop(irp, None)
        if event in (12, 30):
            path = self.objects[handle] = data["FileName"]
            options = data["CreateOptions"]
            # The top byte is the disposition: supersede, overwrite and overwrite-if truncate.
            if event == 30 or options >> 24 in (0, 4, 5):
                entry = self._add(when, "write", path)
            else:
                entry = self._add(when, "opened", path)   # nothing changed yet; only for the status
            self.pending[irp] = [entry]
            if options & 0x1000:                      # FILE_DELETE_ON_CLOSE
                self.pending[irp].append(self._add(when, "delete", path))
            return
        path = self.objects.get(handle)
        # A write, or SetInformation changing the allocation size or end of file.
        if path and (event == 16 or event == 17 and data["InfoClass"] in (19, 20)):
            entry = self._add(when, "write", path)
        elif event == 26:
            entry = self._add(when, "delete", data["FilePath"])
        elif event == 27:
            entry = (self._add(when, "rename", path, data["FilePath"]) if path
                     else self._add(when, "write", data["FilePath"]))
        elif event == 28:
            entry = self._add(when, "write", data["FilePath"])
        if entry:
            self.pending[irp] = [entry]

    def _add(self, when: int, op: str, *args: str) -> list:
        entry = [when, op, args, False]
        if op != "opened":
            self.events.append(entry)
            self.last = time.monotonic()
        return entry

    def effects(self, mark: int, path_of, visible) -> list[Effect]:
        """path_of turns an NT path into a normal one, or "" if it is not a file."""
        found: dict[Effect, None] = {}                # insertion-ordered set

        def add(kind: str, target: str) -> None:
            found.setdefault(Effect(kind, target))

        for when, op, args, failed in sorted(self.events, key=lambda e: e[0]):
            if when < mark or failed:
                continue
            if op == "connect":
                add("connect", args[0])
                continue
            paths = [path_of(a) for a in args]
            if op == "exec":
                if paths[0] and not _NOISE_EXEC.search(paths[0]):
                    add("exec", paths[0])
            elif op == "rename":
                src, dst = paths
                # Atomic save: a temp file written then renamed is just a write of dst.
                if Effect("file_write", src) in found:
                    del found[Effect("file_write", src)]
                elif src and visible(src):
                    add("file_delete", src)
                if dst and visible(dst):
                    add("file_write", dst)
            elif paths[0] and visible(paths[0]):
                add(f"file_{op}", paths[0])
        return list(found)


def endpoint(sockaddr: bytes) -> str:
    """"host:port" from a SOCKADDR_IN or SOCKADDR_IN6, "" for anything else."""
    family, port = int.from_bytes(sockaddr[:2], "little"), int.from_bytes(sockaddr[2:4], "big")
    if family == 2 and len(sockaddr) >= 8:                       # AF_INET on Windows
        return f"{socket.inet_ntoa(sockaddr[4:8])}:{port}"
    if family == 23 and len(sockaddr) >= 24:                     # AF_INET6 on Windows
        return f"[{socket.inet_ntop(socket.AF_INET6, sockaddr[8:24])}]:{port}"
    return ""


def dos_path(path: str, devices: dict[str, str]) -> str:
    """\\Device\\HarddiskVolume3\\x -> C:\\x. "" for pipes, consoles and other devices."""
    path = path.removeprefix("\\??\\")
    if len(path) > 1 and path[1] == ":":
        return path
    lower = path.lower()
    if lower.startswith("\\device\\mup\\"):
        return "\\\\" + path[len("\\device\\mup\\"):]
    for device, drive in devices.items():
        if lower.startswith(device.lower() + "\\"):
            return drive + path[len(device):]
    return ""


def under(path: str, root: str) -> bool:
    path, root = path.lower(), root.lower().rstrip("\\")
    return path == root or path.startswith(root + "\\")


class EtwTracer(Tracer):
    """An ETW session of its own. With watch_root, file effects are limited to that tree."""

    def __init__(self, log_dir: str, watch_root: str | None = None):
        self.log_dir = os.path.abspath(log_dir)
        os.makedirs(self.log_dir, exist_ok=True)
        self.watch_root = watch_root
        self.name = f"{SESSION_PREFIX}{os.getpid()}"
        self.model = Model(os.getpid())
        self.lock = threading.Lock()
        self.cwd = ""
        self.reason = ""                      # why it is unavailable
        self._session: _Session | None = None
        self._available: bool | None = None
        self._lost = 0
        self._tokens = itertools.count(1)
        self._devices: dict[str, str] = {}

    def available(self) -> bool:
        if self._available is None:
            self.reason = self._start()
            self._available = not self.reason
            if self.reason:
                print(f"etw: {self.reason}", file=sys.stderr)
        return self._available

    def _start(self) -> str:
        if sys.platform != "win32":
            return "ETW exists only on Windows"
        try:
            _stop_stale()
            self._devices = _devices()
            self._session = _Session(self.name, self._event)
            # A crash cannot run atexit, and Windows keeps the session: another process watches this one.
            self._session.watch()
            atexit.register(self.close)
            self._drain()                     # proves that events really arrive
        except OSError as error:
            self.close()
            return str(error)
        return ""

    def close(self) -> None:
        session, self._session = self._session, None
        if session:
            session.stop()
            atexit.unregister(self.close)
        self._available = None if self._available else self._available

    def wrap(self, argv: list[str]) -> list[str]:
        """Nothing to wrap: the app is recognised as our child with this image name."""
        if self.available():
            program = shutil.which(argv[0]) or argv[0]
            name = os.path.basename(program)
            if name.lower().endswith((".bat", ".cmd")):
                name = "cmd.exe"
            with self.lock:
                self.model.expect(name if "." in name else name + ".exe")
        return list(argv)

    def set_cwd(self, path: str) -> None:
        self.cwd = path

    def _event(self, when: int, provider: str, event: int, pid: int, read) -> None:
        with self.lock:
            if self.model.wants(provider, event, pid):
                self.model.feed(when, provider, event, pid, read(WANTED[provider, event]))

    def _drain(self) -> None:
        """Wait until everything that has happened so far has been delivered."""
        if not self._session:
            return
        token = f"appmap-sentinel-{os.getpid()}-{next(self._tokens)}"
        with self.lock:
            self.model.sentinel, self.model.seen = token, False
        start = time.monotonic()
        while True:
            with contextlib.suppress(OSError):   # it does not exist: the attempt is the event
                os.close(os.open(os.path.join(self.log_dir, token), os.O_RDONLY))
            self._session.flush()
            time.sleep(0.05)
            if self.model.seen:
                break
            if self._session.failed or time.monotonic() > start + 10:
                raise OSError(f"ETW stopped delivering events {self._session.failed}; effects are incomplete")
        settled = time.monotonic()
        while time.monotonic() < settled + 1.0 and time.monotonic() < self.model.last + 0.2:
            self._session.flush()
            time.sleep(0.05)

    def mark(self) -> int:
        if not self._session:
            return 0
        self._drain()
        self._lost = self._session.lost()
        return _now()

    def effects_since(self, mark: int) -> list[Effect]:
        if not self._session:
            return []
        self._drain()
        if self._session.lost() > self._lost:
            raise OSError("ETW lost events; effects are incomplete")
        with self.lock:
            if self.model.app_name and not self.model.roots:
                raise OSError(f"the app's process ({self.model.app_name}) was not seen; effects are not checked")
            home = _long(self.cwd) if self.cwd else ""

            def path_of(path: str) -> str:
                found = dos_path(path, self._devices)
                if not found:
                    return ""
                found = _long(found)
                # Show the app's folder as it was spelled, not as Windows expands it.
                return self.cwd + found[len(home):] if home and under(found, home) else found

            return self.model.effects(mark, path_of, self._visible)

    def _visible(self, path: str) -> bool:
        if under(path, self.log_dir):
            return False
        if self.watch_root:                   # an explicitly watched tree is never treated as noise
            return under(path, _long(os.path.abspath(self.watch_root))) or under(path, self.watch_root)
        return not _NOISE_PATH.search(path)


# -- the Windows API ---------------------------------------------------------
_U8, _U16, _U32, _U64 = ct.c_uint8, ct.c_uint16, ct.c_uint32, ct.c_uint64
_ERRORS = {5: "access denied: run as administrator to record effects", 1450: "too many ETW sessions are running"}


class GUID(ct.Structure):
    _fields_ = [("Data1", _U32), ("Data2", _U16), ("Data3", _U16), ("Data4", _U8 * 8)]

    @classmethod
    def of(cls, text: str) -> GUID:
        import uuid
        return cls.from_buffer_copy(uuid.UUID(text).bytes_le)


class _Wnode(ct.Structure):
    _fields_ = [("BufferSize", _U32), ("ProviderId", _U32), ("HistoricalContext", _U64), ("TimeStamp", _U64),
                ("Guid", GUID), ("ClientContext", _U32), ("Flags", _U32)]


class _Properties(ct.Structure):   # EVENT_TRACE_PROPERTIES, followed by room for the name
    _fields_ = [("Wnode", _Wnode), ("BufferSize", _U32), ("MinimumBuffers", _U32), ("MaximumBuffers", _U32),
                ("MaximumFileSize", _U32), ("LogFileMode", _U32), ("FlushTimer", _U32), ("EnableFlags", _U32),
                ("AgeLimit", _U32), ("NumberOfBuffers", _U32), ("FreeBuffers", _U32), ("EventsLost", _U32),
                ("BuffersWritten", _U32), ("LogBuffersLost", _U32), ("RealTimeBuffersLost", _U32),
                ("LoggerThreadId", ct.c_void_p), ("LogFileNameOffset", _U32), ("LoggerNameOffset", _U32),
                ("Name", ct.c_uint16 * 1024)]


class _EventHeader(ct.Structure):
    _fields_ = [("Size", _U16), ("HeaderType", _U16), ("Flags", _U16), ("EventProperty", _U16), ("ThreadId", _U32),
                ("ProcessId", _U32), ("TimeStamp", ct.c_int64), ("ProviderId", GUID), ("Id", _U16),
                ("Version", _U8), ("Channel", _U8), ("Level", _U8), ("Opcode", _U8), ("Task", _U16),
                ("Keyword", _U64), ("ProcessorTime", _U64), ("ActivityId", GUID)]


class _EventRecord(ct.Structure):
    _fields_ = [("EventHeader", _EventHeader), ("BufferContext", _U32), ("ExtendedDataCount", _U16),
                ("UserDataLength", _U16), ("ExtendedData", ct.c_void_p), ("UserData", ct.c_void_p),
                ("UserContext", ct.c_void_p)]


class _Logfile(ct.Structure):      # EVENT_TRACE_LOGFILEW; the two large members are never read
    _fields_ = [("LogFileName", ct.c_void_p), ("LoggerName", ct.c_wchar_p), ("CurrentTime", ct.c_int64),
                ("BuffersRead", _U32), ("ProcessTraceMode", _U32), ("CurrentEvent", _U64 * 11),
                ("LogfileHeader", _U64 * 35), ("BufferCallback", ct.c_void_p), ("BufferSize", _U32),
                ("Filled", _U32), ("EventsLost", _U32), ("EventRecordCallback", ct.c_void_p),
                ("IsKernelTrace", _U32), ("Context", ct.c_void_p)]


class _Property(ct.Structure):     # PROPERTY_DATA_DESCRIPTOR
    _fields_ = [("PropertyName", _U64), ("ArrayIndex", _U32), ("Reserved", _U32)]


def _dll(name: str, functions: dict):
    library = ct.WinDLL(name, use_last_error=True)
    for function, (result, *arguments) in functions.items():
        getattr(library, function).restype = result
        getattr(library, function).argtypes = arguments
    return library


def _advapi32():
    return _dll("advapi32", {
        "StartTraceW": (_U32, ct.POINTER(_U64), ct.c_wchar_p, ct.c_void_p),
        "ControlTraceW": (_U32, _U64, ct.c_wchar_p, ct.c_void_p, _U32),
        "EnableTraceEx2": (_U32, _U64, ct.POINTER(GUID), _U32, _U8, _U64, _U64, _U32, ct.c_void_p),
        "OpenTraceW": (_U64, ct.POINTER(_Logfile)),
        "ProcessTrace": (_U32, ct.POINTER(_U64), _U32, ct.c_void_p, ct.c_void_p),
        "CloseTrace": (_U32, _U64)})


def _kernel32():
    return _dll("kernel32", {
        "QueryDosDeviceW": (_U32, ct.c_wchar_p, ct.c_wchar_p, _U32),
        "GetLongPathNameW": (_U32, ct.c_wchar_p, ct.c_wchar_p, _U32),
        "QueryPerformanceCounter": (ct.c_int, ct.POINTER(ct.c_int64)),
        "OpenProcess": (ct.c_void_p, _U32, ct.c_int, _U32),
        "WaitForSingleObject": (_U32, ct.c_void_p, _U32),
        "CloseHandle": (ct.c_int, ct.c_void_p)})


def _properties() -> _Properties:
    properties = _Properties()
    properties.Wnode.BufferSize = ct.sizeof(properties)
    properties.Wnode.Flags = 0x20000              # WNODE_FLAG_TRACED_GUID
    properties.Wnode.ClientContext = 1            # timestamps from QueryPerformanceCounter
    properties.LoggerNameOffset = _Properties.Name.offset
    return properties


def _control(advapi32, handle: int, name: str | None, code: int) -> _Properties | None:
    """Query (0), stop (1) or flush (3) a session, by handle or by name."""
    properties = _properties()
    return None if advapi32.ControlTraceW(handle, name, ct.byref(properties), code) else properties


class _Session:
    """One real-time ETW session and the thread that consumes it."""

    def __init__(self, name: str, on_event):
        self.name, self.on_event = name, on_event
        self.failed = ""
        self.advapi32 = _advapi32()
        self.tdh = _dll("tdh", {
            "TdhGetPropertySize": (_U32, ct.c_void_p, _U32, ct.c_void_p, _U32, ct.POINTER(_Property),
                                   ct.POINTER(_U32)),
            "TdhGetProperty": (_U32, ct.c_void_p, _U32, ct.c_void_p, _U32, ct.POINTER(_Property), _U32,
                               ct.c_void_p)})
        self.guids = {bytes(GUID.of(g)): g for g in PROVIDERS}
        self.names = {n: ct.create_unicode_buffer(n) for names in WANTED.values() for n in names}
        self.handle, self.trace, self.thread, self.watcher = 0, None, None, None
        properties = _properties()
        properties.BufferSize, properties.MinimumBuffers, properties.MaximumBuffers = 128, 32, 256   # KB
        properties.LogFileMode, properties.FlushTimer = 0x100, 1                                     # real time
        handle = _U64()
        self._check(self.advapi32.StartTraceW(ct.byref(handle), name, ct.byref(properties)), "start a trace")
        self.handle = handle.value
        try:
            for provider, keywords in PROVIDERS.items():
                self._check(self.advapi32.EnableTraceEx2(self.handle, ct.byref(GUID.of(provider)), 1, 5, keywords,
                                                         0, 0, None), f"enable provider {provider}")
            self.callback = ct.WINFUNCTYPE(None, ct.c_void_p)(self._record)
            logfile = _Logfile(LoggerName=name)
            logfile.ProcessTraceMode = 0x100 | 0x1000 | 0x10000000     # real time, raw timestamps, records
            logfile.EventRecordCallback = ct.cast(self.callback, ct.c_void_p)
            trace = self.advapi32.OpenTraceW(ct.byref(logfile))
            if trace in (0xFFFFFFFFFFFFFFFF, 0xFFFFFFFF):
                self._check(ct.get_last_error(), "read the trace")
            self.trace = _U64(trace)
            self.thread = threading.Thread(target=self._consume, daemon=True)
            self.thread.start()
        except OSError:
            self.stop()
            raise

    @staticmethod
    def _check(code: int, doing: str) -> None:
        if code:
            raise OSError(f"cannot {doing}: {_ERRORS.get(code, f'Windows error {code}')}")

    def _consume(self) -> None:
        code = self.advapi32.ProcessTrace(ct.byref(self.trace), 1, None, None)
        self.failed = f"(ProcessTrace returned {code})"

    def _record(self, pointer: int) -> None:
        try:
            header = _EventRecord.from_address(pointer).EventHeader
            provider = self.guids.get(bytes(header.ProviderId))
            if provider:
                self.on_event(header.TimeStamp, provider, header.Id, header.ProcessId,
                              lambda names: {n: self._read(pointer, n) for n in names})
        except Exception as error:   # an exception cannot cross back into Windows
            self.failed = f"({type(error).__name__}: {error})"

    def _read(self, record: int, name: str):
        wanted = _Property(ct.addressof(self.names[name]), 0xFFFFFFFF, 0)
        size = _U32()
        self._check(self.tdh.TdhGetPropertySize(record, 0, None, 1, ct.byref(wanted), ct.byref(size)),
                    f"size {name}")
        buffer = ct.create_string_buffer(size.value)
        self._check(self.tdh.TdhGetProperty(record, 0, None, 1, ct.byref(wanted), size.value, buffer),
                    f"read {name}")
        if name in _STRINGS:
            return buffer.raw.decode("utf-16-le", "replace").split("\0")[0]
        if name == "RemoteAddress":
            return buffer.raw
        return int.from_bytes(buffer.raw, "little")

    def flush(self) -> None:
        _control(self.advapi32, self.handle, None, 3)

    def lost(self) -> int:
        found = _control(self.advapi32, self.handle, None, 0)
        if found is None:
            raise OSError("the ETW session is gone; effects are incomplete")
        return found.EventsLost + found.RealTimeBuffersLost

    def watch(self) -> None:
        package = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        argv = [sys.executable, "-m", "appmap.tracing.etw", str(os.getpid()), self.name]
        self.watcher = subprocess.Popen(argv, cwd=package, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL,
                                        creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)

    def stop(self) -> None:
        _control(self.advapi32, self.handle, None, 1)
        if self.thread:
            self.thread.join(10)
        if self.trace:
            self.advapi32.CloseTrace(self.trace.value)
            self.trace = None
        if self.watcher:                       # nothing left for it to do
            self.watcher.kill()
            self.watcher.wait()
            self.watcher = None


def _now() -> int:
    value = ct.c_int64()
    _kernel32().QueryPerformanceCounter(ct.byref(value))
    return value.value


def _devices() -> dict[str, str]:
    kernel32, found = _kernel32(), {}
    buffer = ct.create_unicode_buffer(1024)
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        if kernel32.QueryDosDeviceW(f"{letter}:", buffer, len(buffer)):
            found[buffer.value] = f"{letter}:"
    return found


def _long(path: str) -> str:
    """Expand 8.3 names (RUNNER~1), also for a file that no longer exists."""
    if "~" not in path:
        return path
    buffer = ct.create_unicode_buffer(32768)
    if _kernel32().GetLongPathNameW(path, buffer, len(buffer)):
        return buffer.value
    parent, name = ntpath.split(path)
    return ntpath.join(_long(parent), name) if name and parent != path else path


def _alive(pid: int) -> bool:
    kernel32 = _kernel32()
    handle = kernel32.OpenProcess(0x100000, False, pid)        # SYNCHRONIZE
    if not handle:
        return False
    running = kernel32.WaitForSingleObject(handle, 0) == 258   # WAIT_TIMEOUT
    kernel32.CloseHandle(handle)
    return running


def sessions() -> list[str]:
    """Names of this tool's ETW sessions that are running."""
    said = subprocess.run(["logman", "query", "-ets"], capture_output=True, text=True, errors="replace",
                          timeout=60, check=False).stdout
    return re.findall(rf"^({SESSION_PREFIX}\d+)\b", said, re.MULTILINE)


def _stop_stale() -> None:
    """Sessions whose owner (and watcher) died."""
    advapi32 = _advapi32()
    for name in sessions():
        if not _alive(int(name.removeprefix(SESSION_PREFIX))):
            _control(advapi32, 0, name, 1)


def _watch(pid: int, name: str) -> None:
    """Stop the session when its owner ends, however it ends."""
    kernel32 = _kernel32()
    handle = kernel32.OpenProcess(0x100000, False, pid)
    if handle:
        kernel32.WaitForSingleObject(handle, 0xFFFFFFFF)
    _control(_advapi32(), 0, name, 1)


if __name__ == "__main__":
    _watch(int(sys.argv[1]), sys.argv[2])
