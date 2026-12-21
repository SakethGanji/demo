"""lite.sup - Linux process supervision for Lite (spike). Stdlib only.

Model: every external command runs under a small *guard* process (python -m lite.sup guard ...):
  parent --Popen(new session)--> guard --Popen--> command (+ whatever it forks)
 * guard is a session leader, child-subreaper and has PR_SET_PDEATHSIG=SIGTERM: if the owner dies (even by SIGKILL) the
   kernel tells the guard, which kills the whole tree it owns (descendants found through the ppid tree, which cannot be
   escaped by setsid/double-fork because orphans reparent to the subreaper). The command itself has PDEATHSIG=SIGKILL
   toward the guard, so a SIGKILLed guard cannot leave the direct child behind either.
 * limits (wall time, tree RSS, output bytes) are enforced by the guard; rlimits (CPU/FSIZE/CORE/AS) are a kernel backstop.
 * every process carries LITE_RUNS=<chain of run ids> in its environment (ownership token). All signalling goes through
   pidfds after re-checking the /proc start time, so a recycled PID can never be hit; processes are frozen (SIGSTOP) before
   SIGKILL so they cannot fork during cleanup. No group is ever signalled as a whole (mixed groups are safe).
 * a registry record per run lets a later instance (reap_orphans) kill leftovers whose owner is dead: it only kills
   processes that carry that run's token.
"""
from __future__ import annotations
import ctypes, json, os, queue, resource, shutil, signal, subprocess, sys, tempfile, threading, time, uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

ENV = "LITE_RUNS"
_libc = ctypes.CDLL(None, use_errno=True)
PAGE = os.sysconf("SC_PAGE_SIZE")


def home() -> Path:
    return Path(os.environ.get("LITE_HOME", Path.home() / ".cache" / "rea-lite"))


def runs_dir() -> Path:
    d = home() / "runs"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ------------------------------------------------------------------ /proc identity
class P(NamedTuple):
    pid: int
    state: str
    ppid: int
    sid: int
    start: int     # clock ticks since boot: (pid, start) is the identity of a process
    rss: int       # pages
    runs: tuple    # token chain from the initial environment ((), unless snapshot(env=True))


def pstat(pid):
    try:
        raw = Path(f"/proc/{pid}/stat").read_text()
        f = raw[raw.rindex(")") + 2:].split()
        return f[0], int(f[1]), int(f[3]), int(f[19]), int(f[21])
    except (OSError, ValueError, IndexError):
        return None


def _runs_of(pid) -> tuple:
    try:
        for kv in Path(f"/proc/{pid}/environ").read_bytes().split(b"\0"):
            if kv.startswith(b"LITE_RUNS="):
                return tuple(kv[10:].decode().split(":"))
    except OSError:
        pass
    return ()


def snapshot(env=False) -> dict:
    out = {}
    for d in os.listdir("/proc"):
        if d.isdigit() and (st := pstat(int(d))):
            out[int(d)] = P(int(d), *st, _runs_of(d) if env and st[0] not in "ZX" else ())
    return out


def alive(pid, start) -> bool:
    st = pstat(pid)
    return bool(st and st[3] == start and st[0] not in "ZX")


def tree(root: int) -> list:
    """live descendants of root (zombies excluded)"""
    snap, kids = snapshot(), {}
    for p in snap.values():
        kids.setdefault(p.ppid, []).append(p)
    out, todo = [], [root]
    while todo:
        for c in kids.get(todo.pop(), []):
            out.append(c)
            todo.append(c.pid)
    return [p for p in out if p.state not in "ZX"]


def by_token(run_id: str) -> list:
    me = os.getpid()
    return [p for p in snapshot(env=True).values() if run_id in p.runs and p.state not in "ZX" and p.pid != me]


def _signal(members, sig) -> None:
    for p in members:
        try:
            fd = os.pidfd_open(p.pid)
        except OSError:
            continue
        try:
            st = pstat(p.pid)
            if st and st[3] == p.start:          # same process as when it was observed: PID not recycled
                signal.pidfd_send_signal(fd, sig)
        except OSError:
            pass
        finally:
            os.close(fd)


def sweep(find, grace=0.0, timeout=8.0):
    """Kill everything find() returns, repeatedly, until it returns nothing. SIGTERM for `grace` seconds first (if >0),
    then freeze (SIGSTOP) + SIGKILL. Returns (set of (pid,start) killed, number still alive when we gave up)."""
    t0, killed = time.monotonic(), set()
    if grace and (m := find()):
        _signal(m, signal.SIGTERM)
        while find() and time.monotonic() - t0 < grace:
            time.sleep(0.02)
    while True:
        m = find()
        if not m:
            return killed, 0
        if time.monotonic() - t0 > timeout:
            return killed, len(m)
        _signal(m, signal.SIGSTOP)
        _signal(m, signal.SIGKILL)
        killed.update((p.pid, p.start) for p in m)
        time.sleep(0.02)


def _reap_children():
    try:
        while os.waitpid(-1, os.WNOHANG)[0]:
            pass
    except ChildProcessError:
        pass


# ------------------------------------------------------------------ guard (runs as its own process)
def _dir_mb(d) -> int:
    n = 0
    for root, _dirs, files in os.walk(d):
        for f in files:
            try:
                n += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
    return n >> 20


def _child_setup(sp, guard_pid):
    _libc.prctl(1, signal.SIGKILL, 0, 0, 0)               # PR_SET_PDEATHSIG: die with the guard
    if os.getppid() != guard_pid:
        os._exit(113)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    for res, v in ((resource.RLIMIT_FSIZE, sp["fsize_mb"] and sp["fsize_mb"] << 20),
                   (resource.RLIMIT_AS, sp["as_mb"] and sp["as_mb"] << 20)):
        if v:
            resource.setrlimit(res, (v, v))
    if sp["cpu_s"]:
        resource.setrlimit(resource.RLIMIT_CPU, (sp["cpu_s"], sp["cpu_s"] + 5))


def guard(spec_file: str) -> None:
    sp = json.loads(Path(spec_file).read_text())
    rid, me, rdir = sp["id"], os.getpid(), Path(spec_file).parent
    _libc.prctl(1, signal.SIGTERM, 0, 0, 0)               # owner died -> SIGTERM to us (handler below)
    _libc.prctl(36, 1, 0, 0, 0)                           # PR_SET_CHILD_SUBREAPER: orphans of our tree come to us
    why = [""]

    def on_signal(n, _f):
        why[0] = why[0] or ("parent_gone" if os.getppid() != sp["owner_pid"] else "cancel")
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, on_signal)
    if os.getppid() != sp["owner_pid"]:
        why[0] = "parent_gone"
    rec = rdir.parent / f"{rid}.json"
    rec.write_text(json.dumps({"id": rid, "owner_pid": sp["owner_pid"], "owner_start": sp["owner_start"], "guard_pid": me,
                               "cmd": sp["cmd"][:3], "t": time.time()}))
    t0, peak, rc, child, lastchk, lastdir = time.monotonic(), 0, None, None, 0.0, 0.0
    fo, fe = open(rdir / "out", "wb"), open(rdir / "err", "wb")
    if not why[0]:
        try:
            child = subprocess.Popen(sp["cmd"], stdin=subprocess.DEVNULL, stdout=fo, stderr=fe, cwd=sp["cwd"],
                                     env={**os.environ, **sp["env"]}, preexec_fn=lambda: _child_setup(sp, me))
        except OSError as e:
            why[0], rc = "spawn_failed", 127
            fe.write(f"cannot start {sp['cmd'][0]}: {e.strerror}\n".encode()); fe.flush()
    while child and not why[0]:
        try:
            while (r := os.waitpid(-1, os.WNOHANG))[0]:
                if r[0] == child.pid:
                    rc = os.waitstatus_to_exitcode(r[1])
        except ChildProcessError:
            pass
        if rc is not None:
            break
        now = time.monotonic()
        if sp["timeout"] and now - t0 > sp["timeout"]:
            why[0] = "timeout"
        elif now - lastchk > 0.1:
            lastchk = now
            peak = max(peak, sum(p.rss for p in tree(me)) * PAGE >> 20)
            if peak > sp["mem_mb"]:
                why[0] = "memory"
            elif sp["max_out"] and fo.tell() + fe.tell() > sp["max_out"]:
                why[0] = "output_limit"
            elif sp["watch"] and now - lastdir > 0.5 and (lastdir := now) and _dir_mb(sp["watch"]) > sp["max_dir_mb"]:
                why[0] = "output_limit"
        time.sleep(0.03)
    # ---- cleanup: further cancel signals are ignored, the work is idempotent
    t1 = time.monotonic()
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, signal.SIG_IGN)
    grace = sp["grace"] if why[0] in ("timeout", "cancel") else 0.0
    killed, left = sweep(lambda: tree(me), grace=grace)
    _reap_children()
    res = {"id": rid, "rc": rc, "why": why[0], "elapsed": round(time.monotonic() - t0, 3), "peak_rss_mb": peak,
           "out_bytes": fo.tell() + fe.tell(), "stragglers_killed": len([k for k in killed if not child or k[0] != child.pid]),
           "left": left, "cleanup_s": round(time.monotonic() - t1, 3)}
    (rdir / "result.tmp").write_text(json.dumps(res))
    os.replace(rdir / "result.tmp", rdir / "result.json")
    if not left:
        rec.unlink(missing_ok=True)


# ------------------------------------------------------------------ owner side
class _Spawner(threading.Thread):
    """PR_SET_PDEATHSIG fires when the *thread* that forked exits, so every spawn happens on one immortal thread."""
    def __init__(self):
        super().__init__(daemon=True, name="lite-spawner")
        self.q = queue.Queue()
        self.start()

    def run(self):
        while True:
            fn, box, ev = self.q.get()
            try:
                box.append(fn())
            except BaseException as e:  # noqa
                box.append(e)
            ev.set()

    def do(self, fn):
        box, ev = [], threading.Event()
        self.q.put((fn, box, ev))
        ev.wait()
        if isinstance(box[0], BaseException):
            raise box[0]
        return box[0]


_spawner, _slock = None, threading.Lock()


def _on_spawner(fn):
    global _spawner
    with _slock:
        if _spawner is None:
            _spawner = _Spawner()
    return _spawner.do(fn)


@dataclass
class Result:
    rc: int | None
    stdout: str
    stderr: str
    elapsed: float
    killed: str = ""        # "", timeout, memory, output_limit, cancel, parent_gone, guard_died, spawn_failed
    peak_rss_mb: int = 0
    out_bytes: int = 0
    stragglers_killed: int = 0   # processes still alive after the command itself exited (or was killed), killed by the guard
    left: int = 0           # processes we could NOT kill (honest failure signal; 0 = verified clean)
    cleanup_s: float = 0.0
    command: tuple = ()
    notes: list = field(default_factory=list)


class Run:
    def __init__(self, cmd, *, timeout=120, mem_mb=4096, max_out=32 << 20, env=None, cwd=None, grace=1.0,
                 fsize_mb=None, cpu_s=None, as_mb=None, watch=None, max_dir_mb=2048):
        self.cmd = [str(c) for c in cmd]
        self.id = uuid.uuid4().hex[:16]
        self.dir = runs_dir() / self.id
        self.max_out, self.timeout, self.grace = max_out, timeout, grace
        self.chain = (os.environ.get(ENV) + ":" if os.environ.get(ENV) else "") + self.id
        full = {**os.environ, **(env or {}), ENV: self.chain}
        self.dir.mkdir()
        me = os.getpid()
        spec = {"id": self.id, "cmd": self.cmd, "cwd": cwd, "env": {k: str(v) for k, v in full.items()}, "timeout": timeout,
                "mem_mb": mem_mb, "max_out": max_out, "grace": grace, "fsize_mb": fsize_mb, "cpu_s": cpu_s, "as_mb": as_mb,
                "watch": watch and str(watch), "max_dir_mb": max_dir_mb,
                "owner_pid": me, "owner_start": pstat(me)[3]}
        (self.dir / "spec.json").write_text(json.dumps(spec))
        self.t0, self._cancelled = time.monotonic(), None
        gcmd = [sys.executable, "-m", "lite.sup", "guard", str(self.dir / "spec.json")]
        genv = {**full, "PYTHONPATH": str(Path(__file__).resolve().parent.parent)}
        self.guard = _on_spawner(lambda: subprocess.Popen(gcmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                                          stderr=subprocess.DEVNULL, env=genv, start_new_session=True))

    def alive(self) -> bool:
        return self.guard.poll() is None

    def cancel(self) -> None:
        """Idempotent; safe from any thread, and during cleanup (the guard ignores repeats)."""
        self._cancelled = self._cancelled or time.monotonic()
        try:
            self.guard.send_signal(signal.SIGTERM)
        except (ProcessLookupError, OSError):
            pass

    def wait(self, cancel: threading.Event | None = None) -> Result:
        hard = (self.timeout or 10 ** 9) + self.grace + 25      # the guard should long be done by then
        try:
            while self.guard.poll() is None:
                if cancel is not None and cancel.is_set() and not self._cancelled:
                    self.cancel()
                now = time.monotonic()
                if now - self.t0 > hard or (self._cancelled and now - self._cancelled > self.grace + 12):
                    break
                time.sleep(0.03)
        except BaseException:        # KeyboardInterrupt etc.: never leave the work running
            self.cancel()
            raise
        finally:
            res = self._finish()
        return res

    def _finish(self) -> Result:
        notes, rj = [], self.dir / "result.json"
        if self.guard.poll() is None:                 # guard hung: owner takes over
            notes.append("guard unresponsive; owner killed the run")
        g = json.loads(rj.read_text()) if rj.exists() else None
        if g is None:
            notes.append("guard died without a result; owner swept the run by token")
        sw, left = sweep(lambda: by_token(self.id), timeout=8)   # owner-side verification / fallback (token-checked)
        if sw:
            notes.append(f"owner-side sweep killed {len(sw)} leftover process(es)")
        if self.guard.poll() is None:
            self.guard.kill()
        self.guard.wait()
        rd = lambda n: (self.dir / n).read_bytes()[:self.max_out].decode("utf-8", "replace") if (self.dir / n).exists() else ""
        g = g or {"rc": None, "why": "guard_died", "elapsed": time.monotonic() - self.t0, "peak_rss_mb": 0, "out_bytes": 0,
                  "stragglers_killed": 0, "left": 0, "cleanup_s": 0}
        r = Result(g["rc"], rd("out"), rd("err"), time.monotonic() - self.t0, g["why"], g["peak_rss_mb"], g["out_bytes"],
                   g["stragglers_killed"] + len(sw), g["left"] + left, g["cleanup_s"], tuple(self.cmd), notes)
        if not r.left:
            (runs_dir() / f"{self.id}.json").unlink(missing_ok=True)
        shutil.rmtree(self.dir, ignore_errors=True)
        return r


def run(cmd, **kw) -> Result:
    cancel = kw.pop("cancel", None)
    return Run(cmd, **kw).wait(cancel)


def reap_orphans() -> list:
    """Startup reaper: for every registry record whose OWNER is dead (pid gone, or pid reused: start time differs), kill the
    processes carrying that run's token. Never signals by pid from the record, never kills a process without the token."""
    out = []
    for f in runs_dir().glob("*.json"):
        try:
            rec = json.loads(f.read_text())
        except (OSError, ValueError):
            f.unlink(missing_ok=True)
            continue
        if alive(rec["owner_pid"], rec["owner_start"]):
            continue                                   # a live Lite instance owns it: hands off
        killed, left = sweep(lambda: by_token(rec["id"]))
        out.append({"run": rec["id"], "killed": len(killed), "left": left})
        if not left:
            f.unlink(missing_ok=True)
            shutil.rmtree(runs_dir() / rec["id"], ignore_errors=True)
    return out


def allowed_path(path, roots) -> Path:
    """Resolve symlinks first, then require the target under one of the allowed roots (a policy check, not a sandbox)."""
    p = Path(path).resolve(strict=True)
    if not any(p == Path(r).resolve() or Path(r).resolve() in p.parents for r in roots):
        raise PermissionError(f"{p} is outside the allowed roots")
    return p


if __name__ == "__main__":
    if sys.argv[1] == "guard":
        guard(sys.argv[2])
    elif sys.argv[1] == "reap":
        print(json.dumps(reap_orphans()))
