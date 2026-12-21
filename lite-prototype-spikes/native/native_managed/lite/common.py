"""Shared plumbing: config, hashing, supervised child processes, evidence records, paging."""
from __future__ import annotations
import hashlib, json, os, re, shutil, signal, subprocess, tempfile, time
from dataclasses import dataclass
from pathlib import Path

HOME = Path(os.environ.get("LITE_HOME", Path.home() / ".cache" / "rea-lite"))
TOOLS = Path(os.environ.get("LITE_TOOLS", "/home/user/tools"))
EVAL = Path("/home/user/eval/managed/tools")
CFG = {  # every external dependency is overridable by env var
    "ghidra_dir": os.environ.get("LITE_GHIDRA_DIR", str(TOOLS / "ghidra/ghidra_12.2_DEV")),
    "ghidra_java": os.environ.get("LITE_GHIDRA_JAVA", str(TOOLS / "jdk")),
    "pyg_python": os.environ.get("LITE_PYG_PYTHON", str(TOOLS / "pyg-venv/bin/python")),
    "java": os.environ.get("LITE_JAVA", "java"),
    "ilspycmd": os.environ.get("LITE_ILSPYCMD", str(EVAL / "ilspy/ilspycmd")),
    "vineflower": os.environ.get("LITE_VINEFLOWER", str(EVAL / "vineflower-1.11.1.jar")),
    "cfr": os.environ.get("LITE_CFR", str(EVAL / "cfr-0.152.jar")),
}
BUDGET = 8192
EVID_DIR = HOME / "evidence"


class ToolError(Exception):
    def __init__(self, code: str, message: str, hint: str = ""):
        super().__init__(message)
        self.code, self.message, self.hint = code, message, hint

    def to_dict(self):
        return {"error": {"code": self.code, "message": self.message, "hint": self.hint}}


def canon(o) -> str:
    return json.dumps(o, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


_sha_cache: dict = {}


def sha256_file(path) -> str:
    p = Path(path)
    try:
        st = p.stat()
    except OSError as e:
        raise ToolError("input_unreadable", f"cannot read {path}: {e.strerror}")
    if not p.is_file():
        raise ToolError("input_not_file", f"{path} is not a regular file")
    key = (str(p.resolve()), st.st_size, st.st_mtime_ns)
    if key not in _sha_cache:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        _sha_cache[key] = h.hexdigest()
    return _sha_cache[key]


# ---------------------------------------------------------------- supervised processes
@dataclass
class RunResult:
    rc: int | None
    stdout: str
    stderr: str
    elapsed: float
    killed: str = ""   # "", "timeout", "memory"
    command: tuple = ()


def _group_rss_mb(pgid: int) -> float:
    pages = 0
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                s = open(f"/proc/{d}/stat").read()
                rest = s[s.rindex(")") + 2:].split()
                if int(rest[2]) == pgid:
                    pages += int(rest[21])
            except (OSError, ValueError, IndexError):
                pass
    return pages * os.sysconf("SC_PAGE_SIZE") / 2**20


def run_supervised(cmd, timeout=120, mem_mb=4096, env=None, cwd=None, max_out=32 << 20) -> RunResult:
    """Run an external tool in its own process group. Never executes targets: callers only pass
    analysers. Kills the whole group on timeout / RSS limit / exit, caps output size on disk."""
    cmd = [str(c) for c in cmd]
    full_env = {**os.environ, "JAVA_TOOL_OPTIONS": "", "_JAVA_OPTIONS": "", "DOTNET_ROLL_FORWARD": "Major",
                "DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1", **(env or {})}
    HOME.mkdir(parents=True, exist_ok=True)
    t0, killed = time.time(), ""
    with tempfile.TemporaryFile(dir=HOME) as fo, tempfile.TemporaryFile(dir=HOME) as fe:
        try:
            p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=fo, stderr=fe, cwd=cwd, env=full_env,
                                 start_new_session=True)
        except OSError as e:
            raise ToolError("engine_unavailable", f"cannot start {cmd[0]}: {e.strerror}",
                            "check the LITE_* environment variables / install paths")
        pgid = p.pid
        try:
            tick = 0
            while p.poll() is None:
                time.sleep(0.1)
                tick += 1
                if time.time() - t0 > timeout:
                    killed = "timeout"
                elif tick % 5 == 0 and _group_rss_mb(pgid) > mem_mb:
                    killed = "memory"
                elif max_out and fo.tell() > max_out:
                    killed = "output_limit"
                if killed:
                    break
        finally:
            try:
                os.killpg(pgid, signal.SIGKILL)   # also reaps stray grandchildren
            except (ProcessLookupError, PermissionError):
                pass
            p.wait()
        rd = lambda f: (f.seek(0), f.read(max_out or -1).decode("utf-8", "replace"))[1]
        return RunResult(p.returncode, rd(fo), rd(fe), time.time() - t0, killed, tuple(cmd))


def require_ok(r: RunResult, what: str, timeout: int):
    if r.killed:
        raise ToolError(f"{what}_{r.killed}", f"{what} was killed ({r.killed}) after {r.elapsed:.0f}s "
                        f"(limit {timeout}s)", "input may be huge, malformed or adversarial")
    if r.rc != 0:
        raise ToolError(f"{what}_failed", f"{what} exited {r.rc}: " + (r.stderr or r.stdout)[-400:].strip())


# ---------------------------------------------------------------- evidence + paging
_META = ("id", "tool", "engine", "input", "command", "params", "limitations", "partial", "unknown", "raw_output")


def make_evidence(tool, *, engine, input_path=None, command=(), params=None, summary="", items=None, text=None,
                  data=None, limitations=(), partial=False, unknown=(), budget=BUDGET) -> dict:
    """Build an evidence record, persist the FULL result on disk, return the budgeted view."""
    inp = None
    if input_path:
        inp = {"path": str(input_path), "sha256": sha256_file(input_path), "size": Path(input_path).stat().st_size}
    body = {"summary": summary, "items": items, "text": text, "data": data}
    body = {k: v for k, v in body.items() if v is not None}
    eid = sha256_bytes(canon({"tool": tool, "engine": engine, "input": inp and inp["sha256"], "command": list(command),
                              "params": params or {}, "result": body}).encode())
    env = {"id": eid, "tool": tool, "engine": engine, "input": inp, "command": [str(x) for x in command] or None,
           "params": params or {}, "limitations": list(limitations), "partial": bool(partial),
           "unknown": list(unknown), "raw_output": str(EVID_DIR / f"{eid}.json"), **body}
    EVID_DIR.mkdir(parents=True, exist_ok=True)
    Path(env["raw_output"]).write_text(json.dumps(env, ensure_ascii=False, default=str))
    return view(env, 0, budget)


def _shrink(item, limit):
    if isinstance(item, str):
        return item[:limit] + f"...[+{len(item) - limit} chars on disk]" if len(item) > limit else item
    if isinstance(item, dict):
        return {k: _shrink(v, limit) for k, v in item.items()}
    if isinstance(item, list):
        return [_shrink(v, limit) for v in item]
    return item


def view(env: dict, offset: int, budget: int) -> dict:
    out = {"summary": env.get("summary", "")}
    out.update({k: env[k] for k in _META if k in env})
    out["limitations"] = env["limitations"]
    room = budget - len(canon(out)) - 400   # 400 B slack for paging + bytes_returned fields
    if "items" in env:
        items, n, used = env["items"], 0, 0
        while offset + n < len(items):
            sz = len(canon(items[offset + n])) + 1
            if used + sz > room and n:
                break
            if used + sz > room:  # single oversized item: shrink strings to fit
                lim = max(200, room // 2)
                items = list(items); items[offset] = _shrink(items[offset], lim); sz = len(canon(items[offset])) + 1
            used += sz
            n += 1
        out["items"] = items[offset:offset + n]
        out["page"] = {"offset": offset, "returned": n, "total": len(items)}
        nxt = offset + n if offset + n < len(items) else None
    elif "text" in env:
        t = env["text"].encode()
        chunk = t[offset:offset + room]
        if offset + room < len(t):  # cut at a line boundary when possible
            cut = chunk.rfind(b"\n")
            chunk = chunk[:cut + 1] if cut > room // 2 else chunk
        out["text"] = chunk.decode("utf-8", "ignore")
        out["page"] = {"offset": offset, "returned_bytes": len(chunk), "total_bytes": len(t)}
        nxt = offset + len(chunk) if offset + len(chunk) < len(t) else None
    else:
        out["data"] = env.get("data")
        nxt = None
    out["next_cursor"] = f"{env['id']}:{nxt}" if nxt is not None else None
    if nxt is not None:
        out["limitations"] = out["limitations"] + ["output truncated to budget; pass next_cursor to `page` for more"]
    out["bytes_returned"] = 0
    for _ in range(2):  # fixed point: the field's own digits count
        out["bytes_returned"] = len(canon(out).encode())
    return out


def page(cursor: str, budget: int = BUDGET) -> dict:
    try:
        eid, off = cursor.rsplit(":", 1)
        env = json.loads((EVID_DIR / f"{eid}.json").read_text())
        return view(env, int(off), budget)
    except (ValueError, OSError):
        raise ToolError("bad_cursor", f"unknown or malformed cursor {cursor!r}")


_GHIDRA_OK = re.compile(r"[A-Za-z0-9=@ _()\[\]~-][A-Za-z0-9.=@ _()\[\]~-]*\Z")   # ghidra.util.NamingUtilities.checkName: no leading '.', small charset


def ghidra_root() -> Path:
    """Directory for Ghidra projects. Ghidra validates EVERY element of the project path (NamingUtilities.checkName) and rejects '.'-prefixed
    or odd-character elements; JPype also resolves symlinks before Ghidra sees the path, so an alias does not help. The root cause of the
    old `ghidra_import_failed` under ~/.cache/... (a dot directory) is therefore that the PHYSICAL project path must be clean:
    use HOME/ghidra when it is, else a clean directory (~/lite-ghidra-cache/<hash of HOME>, else <tmp>/lite-ghidra-<uid>-<hash>), owner-only."""
    h = hashlib.sha256(str(HOME.absolute()).encode()).hexdigest()[:10]
    for base in (HOME.absolute() / "ghidra", Path.home() / "lite-ghidra-cache" / h, Path("/tmp") / f"lite-ghidra-{os.getuid()}-{h}"):
        if all(_GHIDRA_OK.match(p) for p in base.parts[1:]):
            base.mkdir(mode=0o700, parents=True, exist_ok=True)
            return base
    raise ToolError("no_clean_cache_dir", "no cache directory with Ghidra-acceptable path elements could be created", "set LITE_HOME to a path without '.'-prefixed directories")


def cache_dir(kind: str, sha: str) -> Path:
    d = (ghidra_root() if kind == "ghidra" else HOME / kind) / sha
    d.mkdir(parents=True, exist_ok=True)
    return d


def reset_dir(d: Path) -> Path:
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    return d
