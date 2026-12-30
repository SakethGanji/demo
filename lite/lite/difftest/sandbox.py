"""Sandbox for running legacy (original) and generated (rewrite) code: unshare user+mount+net+pid namespaces, no network except an
in-namespace loopback, root remounted read-only, fresh tmpfs /tmp and HOME, scrubbed environment, rlimits, wall-clock kill, output cap, audit log.
Flags that worked here (Linux 6.18, util-linux unshare, uid 0 in a container):  unshare -r -n -m -p --fork --mount-proc
 -r user ns, uid 0 mapped to the caller;  -n empty net ns (only `lo`, DOWN until _boot.py brings it up with an ioctl: there is no `ip` binary);
 -m private mount ns (_boot.py: `mount --make-rprivate /`, then `remount,bind,ro` on every mount except /proc, then tmpfs on /tmp);
 -p --fork --mount-proc pid ns (the exec'd program is pid 1: when it dies the kernel kills every process of the namespace: no orphans).
NOT used: RLIMIT_AS by default (JVM/.NET reserve huge virtual ranges; pass mem_mb for lightweight code), cgroups (not delegated here), seccomp.
Fail closed: run() refuses to execute anything until selfcheck() proved isolation in this process (canary connections, read-only root, pid ns)."""
from __future__ import annotations
import hashlib, json, os, signal, socket, subprocess, sys, tempfile, threading, time
from pathlib import Path

BOOT = str(Path(__file__).with_name("_boot.py"))
UNSHARE = ["unshare", "-r", "-n", "-m", "-p", "--fork", "--mount-proc"]
_CHECK = {"ok": None, "detail": None}


def _die_with_parent():
    import ctypes
    ctypes.CDLL(None).prctl(1, 9)      # PR_SET_PDEATHSIG=SIGKILL on the unshare launcher


class SandboxError(RuntimeError):
    pass


class Result:
    def __init__(self, code, out, err, timed_out, wall, truncated):
        self.code, self.out, self.err, self.timed_out, self.wall, self.truncated = code, out, err, timed_out, wall, truncated


class Sandbox:
    def __init__(self, cpu_s=120, fsize_mb=2048, nofile=1024, mem_mb=None, wall_s=120, out_cap=8 << 20, audit=None, env=None, path=None, overlay=None):
        self.limits = {"cpu_s": cpu_s, "fsize_mb": fsize_mb, "nofile": nofile, "mem_mb": mem_mb}
        self.wall_s, self.out_cap, self.env = wall_s, out_cap, dict(env or {})
        self.overlay = [str(x) for x in (overlay or [])]
        self.path = path or os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin")
        self.audit = Path(audit) if audit else None

    def _cmd(self, argv, cwd):
        cfg = {"limits": self.limits, "env": self.env, "path": self.path, "cwd": cwd, "overlay": self.overlay}
        return [*UNSHARE, sys.executable, "-I", BOOT, json.dumps(cfg), "--", *map(str, argv)]

    def _log(self, rec):
        if self.audit:
            prev = "0" * 64
            if self.audit.exists():
                lines = self.audit.read_text().splitlines()
                prev = json.loads(lines[-1])["h"] if lines else prev
            rec = {**rec, "prev": prev}
            rec["h"] = hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()
            with open(self.audit, "a") as f:
                f.write(json.dumps(rec, sort_keys=True) + "\n")

    def run(self, argv, cwd=None, stdin=b"", wall_s=None, _check=True, label="") -> Result:
        if _check and not _CHECK["ok"]:
            if not selfcheck(self)["ok"]:
                raise SandboxError("sandbox self-check failed: refusing to run anything (fail closed): " + json.dumps(_CHECK["detail"]))
        wall = wall_s or self.wall_s
        t0 = time.time()
        with tempfile.TemporaryFile() as fo, tempfile.TemporaryFile() as fe:
            p = subprocess.Popen(self._cmd(argv, cwd), stdin=subprocess.PIPE, stdout=fo, stderr=fe, start_new_session=True, preexec_fn=_die_with_parent)
            timed_out = False
            t = threading.Thread(target=lambda: (p.stdin.write(stdin), p.stdin.close()) if stdin else p.stdin.close(), daemon=True)
            t.start()
            try:
                p.wait(timeout=wall)
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                p.wait()
            try:
                os.killpg(p.pid, signal.SIGKILL)       # stragglers of a group that exited normally
            except (ProcessLookupError, PermissionError):
                pass
            outs = []
            for f in (fo, fe):
                f.seek(0, 2)
                n = f.tell()
                f.seek(0)
                outs.append((f.read(self.out_cap), n > self.out_cap))
        res = Result(p.returncode, outs[0][0], outs[1][0], timed_out, round(time.time() - t0, 3), outs[0][1] or outs[1][1])
        self._log({"label": label, "argv": [str(a) for a in argv][:12], "cwd": cwd, "limits": self.limits, "flags": " ".join(UNSHARE[1:]), "code": res.code,
                   "timed_out": timed_out, "wall": res.wall, "stdout_bytes": len(res.out), "truncated": res.truncated, "canary_ok": _CHECK["ok"], "stdin_sha": hashlib.sha256(stdin).hexdigest()[:12]})
        return res


_CANARY = r"""
import json, os, socket, sys
host_port = int(sys.argv[1]); r = {}
def tryc(addr):
    s = socket.socket(); s.settimeout(2)
    try: s.connect(addr); return "CONNECTED"
    except OSError as e: return "blocked:%s" % e.errno
    finally: s.close()
r["host_loopback"] = tryc(("127.0.0.1", host_port))
r["external_ip"] = tryc(("1.1.1.1", 53))
r["external_dns"] = tryc(("8.8.8.8", 53))
try: open("/home/dt-canary-write", "w"); r["write_root"] = "WROTE"
except OSError as e: r["write_root"] = "blocked:%s" % e.errno
try: open("/tmp/ok", "w").write("x"); r["write_tmp"] = "ok"
except OSError as e: r["write_tmp"] = "blocked:%s" % e.errno
r["pid"] = os.getpid()
srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1); a = srv.getsockname()
c = socket.socket(); c.settimeout(2)
try: c.connect(a); r["inner_loopback"] = "ok"
except OSError as e: r["inner_loopback"] = "blocked:%s" % e.errno
print(json.dumps(r))
"""


def selfcheck(sb: Sandbox | None = None, force=False) -> dict:
    """Canary: a listener on the HOST's loopback must be unreachable from inside, external IPs unreachable, root read-only, pid 1, own loopback works."""
    if _CHECK["ok"] is not None and not force:
        return {"ok": _CHECK["ok"], **_CHECK["detail"]}
    sb = sb or Sandbox(wall_s=30)
    srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(5)
    port = srv.getsockname()[1]
    srv.settimeout(0.2)
    try:
        r = sb.run([sys.executable, "-I", "-c", _CANARY, str(port)], _check=False, wall_s=30, label="canary")
        try:
            srv.accept()
            host_saw_connection = True
        except OSError:
            host_saw_connection = False
        try:
            d = json.loads(r.out.decode().strip().splitlines()[-1])
        except (ValueError, IndexError):
            d = {"error": "canary produced no result", "stderr": r.err.decode(errors="replace")[:300]}
    finally:
        srv.close()
    ok = (d.get("host_loopback", "").startswith("blocked") and d.get("external_ip", "").startswith("blocked") and d.get("external_dns", "").startswith("blocked")
          and d.get("write_root", "").startswith("blocked") and d.get("write_tmp") == "ok" and d.get("pid") == 1 and d.get("inner_loopback") == "ok" and not host_saw_connection)
    _CHECK["ok"], _CHECK["detail"] = ok, {"canary": d, "host_saw_connection": host_saw_connection, "flags": " ".join(UNSHARE[1:])}
    return {"ok": ok, **_CHECK["detail"]}
