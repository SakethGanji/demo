"""cache_purge: delete the LITE_HOME working caches (decompiler sources, unpacked JS, Ghidra C/projects, node store) and the evidence records of one artifact, or of everything.
These caches hold raw artifact-derived content in clear text (they are re-masked only when served): they are exactly as sensitive as the artifact."""
from __future__ import annotations
import shutil
from pathlib import Path
from .common import EVID_DIR, HOME, ToolError, ghidra_root, sha256_file

SHA_DIRS = ("java", "javaextract", "ilspy", "bulk", "unpack")


def _rm(p: Path, removed: dict, kind: str):
    if p.is_dir() and not p.is_symlink():
        shutil.rmtree(p, ignore_errors=True)
    else:
        p.unlink(missing_ok=True)
    removed[kind] = removed.get(kind, 0) + 1


def cache_purge(path="", all=False, evidence=True):
    """Delete Lite's working caches and (evidence=true) evidence records: for the artifact at `path` (matched by SHA-256) or, with all=true, everything under LITE_HOME except the change ledger. Caches are not masked at rest: treat them as sensitive as the artifact."""
    if not all and not path:
        raise ToolError("bad_params", "give path=<artifact> or all=true", "nothing is deleted without one of them")
    removed: dict = {}
    if all:
        try:
            from .daemon import stop
            stop()
        except Exception:      # noqa - best effort: a daemon that is not running needs no stop
            pass
        for k in (*SHA_DIRS, "web", "runs"):
            if (HOME / k).exists():
                _rm(HOME / k, removed, k)
        gr = ghidra_root()
        for c in list(gr.iterdir()):
            _rm(c, removed, "ghidra")
        if evidence and EVID_DIR.exists():
            for f in EVID_DIR.glob("*.json"):
                _rm(f, removed, "evidence")
        who = "everything"
    else:
        sha = sha256_file(path)
        for k in SHA_DIRS:
            for c in (HOME / k).glob(sha + "*") if (HOME / k).exists() else []:
                _rm(c, removed, k)
        for c in ghidra_root().glob(sha + "*"):
            _rm(c, removed, "ghidra")
        needle = sha.encode()
        for base, kind, pat in ((HOME / "web", "web", "*.raw.json"), (EVID_DIR, "evidence", "*.json")):
            if kind == "evidence" and not evidence or not base.exists():
                continue
            for f in base.glob(pat):
                try:
                    if needle in f.read_bytes():
                        if kind == "web":
                            wd = base / "work" / f.name[: -len(".raw.json")]
                            _rm(wd, removed, "web") if wd.exists() else None
                        _rm(f, removed, kind)
                except OSError:
                    pass
        who = f"{Path(path).name} (sha256 {sha[:12]})"
    return {"summary": f"cache_purge: removed {sum(removed.values())} cache entries for {who}", "data": {"removed": removed, "ledger_kept": True},
            "limitations": ["the change ledger (native_changes) is an audit record and is kept", "copies already returned to a client, a model host or a log are not reached by this command"]}
