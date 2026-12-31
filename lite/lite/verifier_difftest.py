#!/usr/bin/env python3
"""Adapter: the built-in difftest (sandboxed record+replay) behind the verifier contract.
    python -m lite.verifier_difftest --original SPEC --rewrite SPEC --cases CASES --out REPORT.json
Supports kind=cli on both sides. cases: {"cases":[{"id","argv":[...],"stdin":""}]}; each case runs `command + argv` on both sides. The ORIGINAL runs only inside difftest's sandbox (fails closed);
the rewrite command also runs inside it, through a generated wrapper module. NOTE: the sandbox mounts a fresh /tmp, so the wrapper lives under ~/.cache/lite-verifier (override: LITE_VERIFIER_WORK).
Exit 3 for non-cli kinds. Difftest normalise rules: none (exact exit + stdout)."""
import argparse, hashlib, json, os, shutil, sys, tempfile
from pathlib import Path

NAME, VERSION = "difftest", "1"
WRAP = '''import json, subprocess
CMD = json.loads(%r)
CWD = %r
def run(argv, stdin, cwd):
    p = subprocess.run(CMD + list(argv), input=stdin, capture_output=True, text=True, timeout=60, cwd=CWD or cwd)
    return p.returncode, p.stdout
'''


def main(argv=None):
    ap = argparse.ArgumentParser()
    for k in ("original", "rewrite", "cases", "out"):
        ap.add_argument("--" + k, required=True)
    a = ap.parse_args(argv)
    try:
        orig, rw = json.loads(Path(a.original).read_text()), json.loads(Path(a.rewrite).read_text())
        cases = json.loads(Path(a.cases).read_text())["cases"]
    except (ValueError, OSError) as e:
        print(f"usage/spec error: {e}", file=sys.stderr)
        return 2
    if orig.get("kind") != "cli" or rw.get("kind") != "cli":
        print("difftest adapter supports kind=cli only", file=sys.stderr)
        return 3
    from lite.difftest import runner
    from lite.difftest.harvest import load_cases
    here = Path(__file__).resolve().parent
    sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    work = Path(os.environ.get("LITE_VERIFIER_WORK") or Path.home() / ".cache" / "lite-verifier")
    work.mkdir(parents=True, exist_ok=True)
    td = Path(tempfile.mkdtemp(prefix="vdt-", dir=work))
    try:
        (td / "rewrite_cmd.py").write_text(WRAP % (json.dumps(rw["command"]), (rw.get("cwd") if not str(rw.get("cwd") or "").startswith("/tmp") else "") or ""))
        dcases = [{"id": c["id"], "adapter": "cli", "argv": list(orig["command"]) + list(c.get("argv", [])), "stdin": c.get("stdin", ""), "cwd": ".", "provenance": "verifier-cases"} for c in cases]
        root = orig.get("cwd") if orig.get("cwd") and not str(orig["cwd"]).startswith("/tmp") else str(td)      # the sandbox hides /tmp
        cfg = {"name": "vdt", "adapter": "cli", "root": root, "orig": {}, "rewrite": {"call": "run", "strip": len(orig["command"])}, "compare": ["exit", "stdout"], "limits": {"cpu_s": 120, "wall_s": 300}}
        orc, _ = runner.record(cfg, dcases, td)
        rep = runner.replay(cfg, orc, str(td / "rewrite_cmd.py"))
    except Exception as e:
        print(f"difftest failed (fails closed): {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(td, ignore_errors=True)
    files = sorted(list((here / "difftest").glob("*.py")) + [Path(__file__)])
    h = hashlib.sha256()
    for f in files:
        h.update(f.read_bytes())
    cs = [{k: v for k, v in c.items() if k in ("id", "verdict", "classes", "reason", "fields", "rules_used")} for c in rep["cases"]]
    out = {"schema": 1, "tool": {"name": NAME, "version": VERSION, "sha256": h.hexdigest()}, "statement": rep["statement"], "counts": rep["counts"], "reproduced": rep["reproduced"], "total": rep["total"],
           "divergence_classes": rep["divergence_classes"], "cases": cs, "not_covered": rep["not_covered"],
           "sandbox": {"isolated": True, "flags": rep["sandbox"]["flags"], "audit": {"canary": rep["sandbox"]["canary"]}},
           "inputs": {"original_sha256": sha(a.original), "rewrite_sha256": sha(a.rewrite), "cases_sha256": sha(a.cases)}, "verdict_digest": rep["verdict_digest"]}
    Path(a.out).write_text(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
