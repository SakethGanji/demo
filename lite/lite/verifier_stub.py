#!/usr/bin/env python3
"""verifier_stub: a COMPLETE, standalone (stdlib only) example verifier that follows docs/VERIFIER-CONTRACT.md. Copy it as the starting point for an external UI / E2E tester.
    verifier_stub.py --original SPEC.json --rewrite SPEC.json --cases CASES.json --out REPORT.json
SPEC (how to reach one side; env NAMES only):
    {"kind":"cli","command":["prog","arg"],"cwd":".","env_names":[]}                   -> case {"id","argv":[...],"stdin":""}: runs command + argv
    {"kind":"http","start":["cmd","..."],"url":"http://127.0.0.1:PORT","env_names":[]}   -> case {"id","method","path","body"}: optional `start` command is launched, then polled until url answers
An external E2E tool would replace run_cli()/run_http() with its own driver (browser, mobile, ...) and keep everything else: per-case verdicts, counts, not_covered, sandbox, tool identity, input hashes.
Exit codes: 0 = report written (divergences are NOT an error), 2 = bad usage/spec, 3 = unsupported spec kind. Never claims equivalence.
Test knob (tests only): STUB_FLAKY=1 makes it report UNRESOLVED for every case."""
import argparse, hashlib, json, os, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path

NAME, VERSION = "verifier_stub", "1"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run_cli(spec, case, timeout=30):
    p = subprocess.run(list(spec["command"]) + list(case.get("argv", [])), input=case.get("stdin", ""), capture_output=True, text=True, timeout=timeout, cwd=spec.get("cwd") or None)
    return {"exit": p.returncode, "stdout": p.stdout}


def run_http(spec, case, timeout=15):
    req = urllib.request.Request(spec["url"] + case["path"], method=case.get("method", "GET"), data=(case.get("body") or "").encode() or None)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return {"status": r.status, "body": r.read().decode(errors="replace")}
    except urllib.error.HTTPError as e:
        return {"status": e.code, "body": e.read().decode(errors="replace")}


def start(spec):
    if spec["kind"] != "http" or not spec.get("start"):
        return None
    proc = subprocess.Popen(spec["start"], cwd=spec.get("cwd") or None, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(100):
        try:
            urllib.request.urlopen(spec["url"] + "/", timeout=1)
            break
        except urllib.error.HTTPError:
            break
        except Exception:
            time.sleep(0.1)
    return proc


def main():
    ap = argparse.ArgumentParser()
    for k in ("original", "rewrite", "cases", "out"):
        ap.add_argument("--" + k, required=True)
    try:
        a = ap.parse_args()
        orig, rw = json.loads(Path(a.original).read_text()), json.loads(Path(a.rewrite).read_text())
        cases = json.loads(Path(a.cases).read_text())["cases"]
    except (SystemExit, ValueError, OSError) as e:
        print(f"usage/spec error: {e}", file=sys.stderr)
        return 2
    kinds = {orig.get("kind"), rw.get("kind")}
    if kinds - {"cli", "http"} or len(kinds) != 1:
        print(f"unsupported spec kind(s) {sorted(map(str, kinds))}", file=sys.stderr)
        return 3
    kind = kinds.pop()
    run = run_cli if kind == "cli" else run_http
    procs = [start(orig), start(rw)]
    res = []
    try:
        for c in cases:
            if os.environ.get("STUB_FLAKY"):
                res.append({"id": c["id"], "verdict": "UNRESOLVED", "reason": "STUB_FLAKY"})
                continue
            try:
                o = run(orig, c)
            except Exception as e:
                res.append({"id": c["id"], "verdict": "UNRESOLVED", "reason": f"original failed: {type(e).__name__}"})
                continue
            try:
                r = run(rw, c)
            except Exception as e:
                res.append({"id": c["id"], "verdict": "DIVERGENT", "classes": ["rewrite_exception"], "reason": type(e).__name__})
                continue
            if o == r:
                res.append({"id": c["id"], "verdict": "EXACT"})
            else:
                bad = [k for k in o if o[k] != r.get(k)]
                res.append({"id": c["id"], "verdict": "DIVERGENT", "classes": [f"{k}_mismatch" for k in bad], "fields": bad})
    finally:
        for p in procs:
            if p:
                p.terminate()
    cnt = {k: sum(r["verdict"] == k for r in res) for k in ("EXACT", "NORMALISED_EQUAL", "DIVERGENT", "UNRESOLVED")}
    rep = cnt["EXACT"] + cnt["NORMALISED_EQUAL"]
    classes = {}
    for r in res:
        for c in r.get("classes", []):
            classes[c] = classes.get(c, 0) + 1
    report = {"schema": 1, "tool": {"name": NAME, "version": VERSION, "sha256": sha(__file__)},
              "statement": f"{rep} of {len(res)} recorded behaviours reproduced ({cnt['DIVERGENT']} divergent, {cnt['UNRESOLVED']} unresolved); not a proof of equivalence",
              "counts": cnt, "reproduced": rep, "total": len(res), "divergence_classes": classes, "cases": res,
              "not_covered": ["only the listed cases were run", "compared: " + ("exit code + stdout" if kind == "cli" else "status + body") + " only; headers, timing, side effects, concurrency are not compared"],
              "sandbox": {"isolated": False, "audit": [f"stub ran both sides as plain subprocess/HTTP ({kind}); no isolation"]},
              "inputs": {"original_sha256": sha(a.original), "rewrite_sha256": sha(a.rewrite), "cases_sha256": sha(a.cases)}}
    Path(a.out).write_text(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
