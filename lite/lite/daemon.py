"""Front daemon (plain Python, no JVM) + client. The front daemon owns a *supervised Ghidra worker* (lite.worker) and proxies
requests to it. It notices client disconnects and call deadlines and answers both by killing the worker (cancellation of an
uncancellable JVM call = kill + lazy restart). Protocol: {"tool","params","deadline_s"} -> {"ok":true,"result":...} (JSON lines)."""
from __future__ import annotations
import fcntl, json, os, select, signal, socket, sys, threading, time
from pathlib import Path
from . import sup
from .common import CFG, HOME, ToolError

SOCK = HOME / "daemon.sock"
WSOCK = HOME / "worker.sock"
IDLE_EXIT = 1800
def _call_timeout():
    """Per-call wall-clock limit for Ghidra-backed operations: LITE_CALL_TIMEOUT seconds (default 600). Read at call time so tests/clients can change it."""
    try:
        return max(1.0, float(os.environ.get("LITE_CALL_TIMEOUT") or 600))
    except ValueError:
        return 600.0


DEFAULT_DEADLINE = _call_timeout()


def _err(code, msg, hint=""):
    r = ToolError(code, msg, hint).to_dict()
    if code == "call_timeout":      # a clean, machine-readable partial result: the call produced nothing, the worker was killed
        r.update(partial=True, partial_reasons=[f"native.call_timeout: {msg[:160]}"], limitations=["no result: the analysis worker was killed at the per-call limit (LITE_CALL_TIMEOUT)"])
    return {"ok": True, "result": r}


def _eof(c) -> bool:
    try:
        r, _, _ = select.select([c], [], [], 0)
        return bool(r) and c.recv(1, socket.MSG_PEEK) == b""
    except OSError:
        return True


class Worker:
    def __init__(self):
        self.lock, self.run = threading.Lock(), None

    def _env(self):
        return {"JAVA_HOME": CFG["ghidra_java"], "GHIDRA_INSTALL_DIR": CFG["ghidra_dir"], "LITE_WORKER_SOCK": str(WSOCK),
                "PYTHONPATH": str(Path(__file__).parent.parent)}

    def stop(self, why="stop"):
        r, self.run = self.run, None
        if r:
            r.cancel()
            res = r.wait()
            with open(HOME / "daemon.log", "a") as f:
                f.write(f"{time.strftime('%T')} worker stopped ({why}): clean={not res.left} cleanup_s={res.cleanup_s} "
                        f"peak_rss_mb={res.peak_rss_mb} killed={res.killed} stragglers={res.stragglers_killed}\n")
            WSOCK.unlink(missing_ok=True)
            return res

    def ensure(self, csock, t_end):
        if self.run and not self.run.alive():
            self.stop("worker_died")
        if self.run:
            return None
        WSOCK.unlink(missing_ok=True)
        self.run = sup.Run([CFG["pyg_python"], "-m", "lite.worker"], timeout=None, mem_mb=11000, max_out=512 << 20,
                           env=self._env(), grace=3)
        while time.time() < t_end:
            if _eof(csock):
                self.stop("client_disconnect_during_start"); return _err("cancelled", "client went away while the worker started")
            if not self.run.alive():
                self.stop("start_failed"); return _err("worker_unavailable", "Ghidra worker exited during start", f"see {HOME / 'daemon.log'}")
            try:
                s = socket.socket(socket.AF_UNIX); s.connect(str(WSOCK)); s.close(); return None
            except OSError:
                time.sleep(0.1)
        self.stop("start_timeout")
        return _err("worker_unavailable", "Ghidra worker did not start in time")

    def call(self, req, csock):
        t_end = time.time() + float(req.get("deadline_s") or _call_timeout())
        while not self.lock.acquire(timeout=0.1):                   # one in-flight call; queued calls can still be abandoned
            if _eof(csock):
                return None
            if time.time() > t_end:
                return _err("call_timeout", "timed out waiting for the analysis worker")
        closers = []
        try:
            if _eof(csock):
                return None
            if (e := self.ensure(csock, t_end)):
                return e
            ws = socket.socket(socket.AF_UNIX); ws.connect(str(WSOCK)); closers.append(ws)
            ws.sendall((json.dumps({"tool": req["tool"], "params": req["params"]}) + "\n").encode())
            buf = b""
            while True:
                r, _, _ = select.select([ws, csock], [], [], 0.1)
                if ws in r:
                    d = ws.recv(1 << 20)
                    if not d:
                        self.stop("worker_died_mid_call")
                        return _err("worker_died", "the analysis worker died during the call (memory/time limit or crash); it restarts on the next call")
                    buf += d
                    if b"\n" in buf:
                        return json.loads(buf.split(b"\n", 1)[0])
                elif _eof(csock):
                    res = self.stop("client_disconnect")
                    return None
                elif time.time() > t_end:
                    res = self.stop("call_deadline")
                    return _err("call_timeout", f"call exceeded its {req.get('deadline_s') or _call_timeout():g}s limit; worker killed "
                                f"(clean={not res.left}, {res.cleanup_s}s) and restarts on the next call", "work in the JVM was abandoned, not resumed; raise LITE_CALL_TIMEOUT (seconds) for large binaries")
                elif not self.run or not self.run.alive():
                    self.stop("worker_died_mid_call")
                    return _err("worker_died", "the analysis worker died during the call; it restarts on the next call")
        finally:
            for x in closers:
                x.close()
            self.lock.release()


def serve():
    HOME.mkdir(parents=True, exist_ok=True)
    lockf = open(HOME / "daemon.lock", "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)   # exactly one daemon per LITE_HOME
    except OSError:
        return
    rep = sup.reap_orphans()                               # leftovers of a crashed predecessor (token + dead owner only)
    if rep:
        with open(HOME / "daemon.log", "a") as f:
            f.write(f"{time.strftime('%T')} orphan reaper: {json.dumps(rep)}\n")
    w, stop_ev = Worker(), threading.Event()
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, lambda *_: stop_ev.set())
    SOCK.unlink(missing_ok=True)
    srv = socket.socket(socket.AF_UNIX)
    srv.bind(str(SOCK)); os.chmod(SOCK, 0o600); srv.listen(16); srv.settimeout(0.5)

    def handle(c):
        with c:
            try:
                c.settimeout(10)
                req = json.loads(c.makefile().readline())
                c.settimeout(None)
                if req["tool"] == "__stop__":
                    c.sendall(b'{"ok":true}\n'); stop_ev.set(); return
                res = w.call(req, c)
            except Exception as e:  # noqa
                res = _err("internal_error", f"{type(e).__name__}: {e}")
            if res is not None:
                try:
                    c.sendall((json.dumps(res, default=str) + "\n").encode())
                except OSError:
                    pass
    last = time.time()
    while not stop_ev.is_set() and time.time() - last < IDLE_EXIT:
        try:
            c, _ = srv.accept()
        except socket.timeout:
            continue
        last = time.time()
        threading.Thread(target=handle, args=(c,), daemon=True).start()
    SOCK.unlink(missing_ok=True)
    w.stop("daemon_exit")
    os._exit(0)


def _connect():
    s = socket.socket(socket.AF_UNIX)
    s.connect(str(SOCK))
    return s


def ensure_daemon(wait=30):
    try:
        _connect().close(); return
    except OSError:
        pass
    import subprocess
    HOME.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).parent.parent)}
    log = open(HOME / "daemon.log", "ab")
    subprocess.Popen([sys.executable, "-m", "lite.daemon"], stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                     start_new_session=True, env=env)
    t0 = time.time()
    while time.time() - t0 < wait:
        try:
            _connect().close(); return
        except OSError:
            time.sleep(0.2)
    raise ToolError("daemon_unavailable", f"front daemon did not start within {wait}s", f"see {HOME / 'daemon.log'}")


def call(tool: str, params: dict, timeout=None):
    timeout = timeout or _call_timeout()
    ensure_daemon()
    try:
        s = _connect()
        s.sendall((json.dumps({"tool": tool, "params": params, "deadline_s": timeout}) + "\n").encode())
        line = s.makefile().readline()      # killing this process closes the socket: the daemon cancels the work
    except OSError as e:
        raise ToolError("daemon_failed", f"analysis daemon connection lost ({e}); it restarts on the next call")
    if not line:
        raise ToolError("daemon_failed", "analysis daemon closed the connection; it restarts on the next call")
    return json.loads(line)["result"]


def stop():
    try:
        s = _connect(); s.sendall(b'{"tool":"__stop__","params":{}}\n'); s.makefile().readline(); return True
    except OSError:
        return False


if __name__ == "__main__":
    serve()
