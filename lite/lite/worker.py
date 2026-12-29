"""Ghidra worker: the old daemon body (JVM + open programs), now a *supervised, killable child* of the front daemon.
Listens on a private unix socket (LITE_WORKER_SOCK), one request at a time. Any call may be abandoned by killing this process."""
from __future__ import annotations
import json, os, socket, time, traceback
from .common import ToolError

IDLE_EXIT = 1800


def serve():
    from . import native
    native.start_jvm()
    from .tools import NATIVE_TOOLS
    path = os.environ["LITE_WORKER_SOCK"]
    srv = socket.socket(socket.AF_UNIX)
    srv.bind(path); os.chmod(path, 0o600); srv.listen(4); srv.settimeout(5)
    last = time.time()
    while time.time() - last < IDLE_EXIT:
        try:
            c, _ = srv.accept()
        except socket.timeout:
            continue
        last = time.time()
        with c:
            try:
                req = json.loads(c.makefile().readline())
                if req["tool"] == "__jvm_hang__" and os.environ.get("LITE_TEST"):   # test hook: an uncancellable JVM call
                    native._J["jpype"].JClass("java.lang.Thread").sleep(600000)
                from .masking import clear_secrets
                clear_secrets(req["params"])        # same per-call secret set / reveal flag as tools.dispatch (the output scrub runs in make_evidence)
                res = {"ok": True, "result": NATIVE_TOOLS[req["tool"]](**{k: v for k, v in req["params"].items() if k not in ("mask_policy", "reveal_leaf")})}
            except ToolError as e:
                res = {"ok": True, "result": e.to_dict()}
            except Exception as e:  # noqa - a bad request must never kill the worker
                res = {"ok": True, "result": {"error": {"code": "internal_error", "message": f"{type(e).__name__}: {e}",
                                                       "hint": traceback.format_exc()[-600:]}}}
            try:
                c.sendall((json.dumps(res, default=str) + "\n").encode())
            except OSError:
                pass
    for sess in list(native._sessions.values()):
        sess.close()
    os._exit(0)


if __name__ == "__main__":
    serve()
