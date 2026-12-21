"""Persistent analysis daemon (holds the Ghidra JVM + open programs) and its tiny client.
Protocol: one JSON line request {"tool","params"} -> one JSON line response, over a unix socket."""
from __future__ import annotations
import fcntl, json, os, socket, subprocess, sys, threading, time, traceback
from pathlib import Path
from .common import CFG, HOME, ToolError

SOCK = HOME / "daemon.sock"
IDLE_EXIT = 1800
HARD_OP_LIMIT = 1500   # a hung JVM call cannot be cancelled from Python: the watchdog kills the daemon instead


def serve():
    HOME.mkdir(parents=True, exist_ok=True)
    lockf = open(HOME / "daemon.lock", "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)   # exactly one daemon per LITE_HOME
    except OSError:
        return
    from . import native
    native.start_jvm()
    from .tools import NATIVE_TOOLS
    SOCK.unlink(missing_ok=True)
    srv = socket.socket(socket.AF_UNIX)
    srv.bind(str(SOCK)); os.chmod(SOCK, 0o600); srv.listen(4); srv.settimeout(5)
    busy = [0.0]
    def watchdog():
        while True:
            time.sleep(5)
            if busy[0] and time.time() - busy[0] > HARD_OP_LIMIT:
                os._exit(3)
    threading.Thread(target=watchdog, daemon=True).start()
    last = time.time()
    while time.time() - last < IDLE_EXIT:
        try:
            c, _ = srv.accept()
        except socket.timeout:
            continue
        last = time.time()
        with c:
            try:
                c.settimeout(10)
                req = json.loads(c.makefile().readline())
                c.settimeout(None)
                busy[0] = time.time()
                if req["tool"] == "__stop__":
                    c.sendall(b'{"ok":true}\n'); break
                res = {"ok": True, "result": NATIVE_TOOLS[req["tool"]](**req["params"])}
            except ToolError as e:
                res = {"ok": True, "result": e.to_dict()}
            except Exception as e:  # noqa - a bad request must never kill the daemon
                res = {"ok": True, "result": {"error": {"code": "internal_error", "message": f"{type(e).__name__}: {e}",
                                                       "hint": traceback.format_exc()[-600:]}}}
            finally:
                busy[0] = 0.0
            try:
                c.sendall((json.dumps(res, default=str) + "\n").encode())
            except OSError:
                pass
    SOCK.unlink(missing_ok=True)
    for sess in list(native._sessions.values()):
        sess.close()          # releases Ghidra project locks
    os._exit(0)               # the JVM's non-daemon threads would otherwise keep the process alive


def _connect():
    s = socket.socket(socket.AF_UNIX)
    s.connect(str(SOCK))
    return s


def ensure_daemon(wait=90):
    try:
        _connect().close(); return
    except OSError:
        pass
    HOME.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "JAVA_HOME": CFG["ghidra_java"], "GHIDRA_INSTALL_DIR": CFG["ghidra_dir"], "JAVA_TOOL_OPTIONS": "",
           "PYTHONPATH": str(Path(__file__).parent.parent)}
    log = open(HOME / "daemon.log", "ab")
    subprocess.Popen([CFG["pyg_python"], "-m", "lite.daemon"], stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                     start_new_session=True, env=env)
    t0 = time.time()
    while time.time() - t0 < wait:
        try:
            _connect().close(); return
        except OSError:
            time.sleep(0.3)
    raise ToolError("daemon_unavailable", f"analysis daemon did not start within {wait}s", f"see {HOME / 'daemon.log'}")


def call(tool: str, params: dict, timeout=1800):
    ensure_daemon()
    try:
        s = _connect()
        s.settimeout(timeout)
        s.sendall((json.dumps({"tool": tool, "params": params}) + "\n").encode())
        line = s.makefile().readline()
    except (OSError, socket.timeout) as e:
        raise ToolError("daemon_failed", f"analysis daemon connection lost ({e}); it restarts on the next call",
                        "an operation exceeded the hard time limit or the JVM died")
    if not line:
        raise ToolError("daemon_failed", "analysis daemon closed the connection (hard time limit hit or crash); it restarts on the next call")
    return json.loads(line)["result"]


def stop():
    try:
        s = _connect(); s.sendall(b'{"tool":"__stop__","params":{}}\n'); s.makefile().readline(); return True
    except OSError:
        return False


if __name__ == "__main__":
    serve()
