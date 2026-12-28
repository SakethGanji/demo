"""Generic wrapper framework: one declarative Spec per external tool, one `run` that does the rest.

Safe by construction: the target is only ever DATA for an analyser (never executed); the analyser runs as a
subprocess (GPL/AGPL isolation), in its own process group, in an empty network namespace, with timeout / RSS /
output caps; every call yields a Lite evidence record (tool, version, input sha256, argv, limits, partial) that
is budgeted to 8 KB and pageable with `lite page`."""
from __future__ import annotations
import mmap, re, shutil, subprocess, tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable
from .common import BUDGET, HOME, ToolError, make_evidence, run_supervised, sha256_bytes, sha256_file

# ---------------------------------------------------------------- input kinds (magic bytes, never execution)
_MAGIC = [("pe", b"MZ", 0), ("elf", b"\x7fELF", 0), ("ole", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", 0),
          ("zip", b"PK\x03\x04", 0), ("zip", b"PK\x05\x06", 0), ("cab", b"MSCF", 0), ("rpm", b"\xed\xab\xee\xdb", 0),
          ("7z", b"7z\xbc\xaf\x27\x1c", 0), ("class", b"\xca\xfe\xba\xbe", 0), ("mdb", b"Standard Jet DB", 4),
          ("mdb", b"Standard ACE DB", 4), ("ishield", b"ISc(", 0), ("tar", b"ustar", 257), ("rar", b"Rar!", 0), ("gz", b"\x1f\x8b", 0)]


def sniff(path) -> set:
    """Set of kind names a file matches. 'msi' = OLE + .msi/.msp/.msm name; 'nsis' = PE containing the NSIS marker."""
    p = Path(path)
    try:
        with open(p, "rb") as f:
            head = f.read(1 << 16)
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - (1 << 20)))
            tail = f.read()
    except OSError as e:
        raise ToolError("input_unreadable", f"cannot read {path}: {e.strerror}")
    kinds = {k for k, m, off in _MAGIC if head[off:off + len(m)] == m}
    if "ole" in kinds and p.suffix.lower() in (".msi", ".msp", ".msm"):
        kinds.add("msi")
    if "pe" in kinds and size < (256 << 20):
        with open(p, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            if mm.find(b"NullsoftInst") >= 0:
                kinds.add("nsis")
            if mm.find(b"Inno Setup Setup Data (") >= 0:    # setup header ID string (stored uncompressed before the compressed blocks)
                kinds.add("inno")
    if "zip" in kinds and p.suffix.lower() in (".jar", ".war", ".ear"):
        kinds.add("jar")
    if kinds & {"pe", "elf"}:
        kinds.add("binary")
    return kinds or {"unknown"}


# ---------------------------------------------------------------- declarative spec
@dataclass
class Spec:
    name: str                    # evidence tool name, e.g. "capa"
    exe: str                     # binary name or absolute path (resolved with shutil.which)
    argv: list                   # template: str with {input} {out} {param}; ("key", "tmpl"...) tuple = only if params[key]
    parse: Callable              # (RunResult, ctx) -> dict(summary=, items=|text=|data=, limitations=, partial=, unknown=)
    kinds: tuple = ()            # accepted input kinds; empty = anything
    license: str = ""            # SPDX-ish, verified from package metadata where possible
    license_note: str = ""       # how the licence constrains us (subprocess-only etc.)
    version_argv: tuple = ("--version",)
    version_cmd: tuple = ()      # full command that prints the version when the tool has no --version (e.g. pip metadata)
    version_re: str = r"(\d+(?:\.\d+)+\w*)"
    timeout: int = 120
    mem_mb: int = 2048
    max_out: int = 32 << 20
    ok_rc: tuple = (0,)
    outdir: bool = False         # allocate a temp {out} dir (cleaned after parse, unless ctx["keep"])
    env: dict = field(default_factory=dict)
    no_net: bool = True
    fsize_mb: int | None = None  # RLIMIT_FSIZE for each file the tool writes
    watch_mb: int | None = None  # kill when {out} grows beyond this (extractors)
    inputs2: tuple = ()          # param names that are extra input files (hashed into the evidence)
    pre: Callable | None = None  # (spec, exe, ctx) -> dict(refuse=, items=, limitations=) run before the tool (listing/limits)
    extra_version: Callable | None = None   # (params) -> dict, e.g. rule-set hash; recorded in engine
    install_hint: str = ""


_VCACHE: dict = {}
_NETNS = None


def _netns_ok() -> bool:
    global _NETNS
    if _NETNS is None:
        _NETNS = bool(shutil.which("unshare")) and subprocess.run(["unshare", "-rn", "true"], capture_output=True).returncode == 0
    return _NETNS


def resolve(spec: Spec) -> str:
    exe = shutil.which(spec.exe) or (spec.exe if Path(spec.exe).is_file() else None)
    if not exe:
        raise ToolError("engine_unavailable", f"{spec.name}: executable {spec.exe!r} not found", spec.install_hint)
    return exe


def probe_version(spec: Spec, exe: str) -> str:
    """Version string from the tool itself (cached per binary path + mtime)."""
    key = (exe, Path(exe).stat().st_mtime_ns)
    if key not in _VCACHE:
        r = run_supervised(list(spec.version_cmd) or [exe, *spec.version_argv], timeout=30, mem_mb=512, env=spec.env, max_out=1 << 16)
        text = "\n".join(l for l in (r.stdout + "\n" + r.stderr).splitlines() if "JAVA_TOOL_OPTIONS" not in l)
        m = re.search(spec.version_re, text)
        _VCACHE[key] = m.group(1) if m else "unknown"
    return _VCACHE[key]


def build_argv(spec: Spec, ctx: dict) -> list:
    out = []
    for a in spec.argv:
        if isinstance(a, tuple):
            if ctx.get(a[0]) in (None, False, ""):
                continue
            out += [x.format(**ctx) for x in a[1:]]
        else:
            out.append(a.format(**ctx))
    return out


def run(spec: Spec, path, budget: int = BUDGET, keep: bool = False, **params) -> dict:
    """Run a wrapped tool on `path`; returns the budgeted evidence view (full result at raw_output)."""
    kinds = sniff(path)
    if spec.kinds and not kinds & set(spec.kinds):
        raise ToolError("wrong_input_kind", f"{spec.name} accepts {'/'.join(spec.kinds)}; input looks like {'/'.join(sorted(kinds))}",
                        "run `identify` first and pick the matching tool")
    exe = resolve(spec)
    version = probe_version(spec, exe)
    base = Path(tempfile.mkdtemp(prefix=f"{spec.name}-", dir=HOME)) if spec.outdir else None
    out = base / "root" if base else None
    if out:
        out.mkdir()
    ctx = {"input": str(path), "out": str(out) if out else "", "base": str(base or ""), "keep": keep, "exe": exe, **params}
    argv = [exe, *build_argv(spec, ctx)]
    iso = spec.no_net and _netns_ok()
    for k in spec.inputs2:
        params[k + "_sha256"] = sha256_file(params[k])
    try:
        lims, partial, pre = [], False, (spec.pre(spec, exe, ctx) if spec.pre else {})
        if pre.get("refuse"):   # the pre-check refused to run the tool: honest partial evidence, nothing extracted
            ok = pre.get("partial", True) is False   # list-only requests are not refusals
            res = {"summary": f"{spec.name}: {'listing only' if ok else 'REFUSED to run: ' + pre['refuse']}", "items": pre.get("items", [])}
            return _evidence(spec, exe, version, path, argv, params, res, lims + pre.get("limitations", []), not ok, iso, None, budget)
        lims += pre.get("limitations", [])
        r = run_supervised(argv, timeout=spec.timeout, mem_mb=spec.mem_mb, env=spec.env, max_out=spec.max_out, no_net=iso,
                           watch=(out, spec.watch_mb << 20) if spec.watch_mb else None, fsize_mb=spec.fsize_mb)
        if r.killed:
            partial = True
            lims.append(f"{spec.name} killed ({r.killed}) after {r.elapsed:.0f}s; output is incomplete")
        elif r.rc not in spec.ok_rc:
            if not (r.stdout.strip() or spec.outdir):   # nothing salvageable: fail loudly
                raise ToolError(f"{spec.name}_failed", f"{spec.name} exited {r.rc}: " + _clean(r.stderr or r.stdout)[-400:])
            partial = True
            lims.append(f"{spec.name} exited {r.rc} (output kept as partial): " + _clean(r.stderr or r.stdout)[-200:].strip())
        ctx["rc"] = r.rc
        try:
            res = spec.parse(r, ctx)
        except Exception as e:  # parser failure must never lose the raw output: keep it as text
            res = {"summary": f"{spec.name}: output could not be parsed ({type(e).__name__}: {e})", "text": _clean(r.stdout),
                   "partial": True, "limitations": ["parser failed; raw tool output returned as text"]}
        lims += res.pop("limitations", [])
        partial = partial or res.get("partial", False)
        return _evidence(spec, exe, version, path, argv, params, res, lims, partial, iso, r, budget)
    finally:
        if base and not keep:
            shutil.rmtree(base, ignore_errors=True)


def _evidence(spec, exe, version, path, argv, params, res, lims, partial, iso, r, budget):
    if spec.no_net and not iso:
        lims.append("network namespace unavailable: tool ran without network isolation")
    if spec.license_note:
        lims.append(f"licence {spec.license}: {spec.license_note}")
    engine = {"name": spec.name, "binary": exe, "version": version, "license": spec.license,
              **(spec.extra_version(params) if spec.extra_version else {})}
    limits = {"timeout_s": spec.timeout, "mem_mb": spec.mem_mb, "max_out_bytes": spec.max_out, "fsize_mb": spec.fsize_mb,
              "disk_mb": spec.watch_mb, "network": "none" if iso else "host"}
    body = {k: res[k] for k in ("items", "text", "data") if k in res}
    if not params.get("reveal"):        # wrapped third-party tools echo source lines / matched values: credential-shaped text is masked by the shared rules
        from .masking import mask_deep, mask_text
        body = {k: (mask_text(v, flags=False) if isinstance(v, str) else mask_deep(v)) for k, v in body.items()}
        lims.append("credential-shaped text in the wrapped tool's output is masked by the shared masker")
    return make_evidence(spec.name, engine=engine, input_path=path, command=argv, summary=res.get("summary", ""),
                         params={"limits": limits, "exit": r.rc if r else None, "elapsed_s": round(r.elapsed, 2) if r else 0,
                                 **_plain(params)}, limitations=lims, partial=partial, unknown=res.get("unknown", []),
                         budget=budget, **body)


def _clean(s: str) -> str:
    return "\n".join(l for l in s.splitlines() if "JAVA_TOOL_OPTIONS" not in l)


def _plain(params: dict) -> dict:
    return {k: v for k, v in params.items() if isinstance(v, (str, int, float, bool, type(None)))}


def digest_dir(d, pattern="*") -> str:
    """Stable content hash of a rules/signature directory or file, recorded so results are reproducible."""
    p = Path(d)
    files = [p] if p.is_file() else sorted(x for x in p.rglob(pattern) if x.is_file())
    return sha256_bytes(b"".join(x.name.encode() + x.read_bytes() for x in files))[:16]


REGISTRY: dict[str, Spec] = {}


def register(spec: Spec) -> Spec:
    REGISTRY[spec.name] = spec
    return spec


def lines(text: str, *, skip=lambda l: False):
    return [l for l in _clean(text).splitlines() if l.strip() and not skip(l)]
