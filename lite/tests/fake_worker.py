#!/usr/bin/env python3
"""Fake conversion worker for tests/demo: usage fake_worker.py UNIT BRIEF REPO. Does a trivial 'conversion' and commits each transition via `lite conv_advance`.
FAKE_MODE: ok | noreport (stops at rewritten, exit 1) | slow:SEC (sleeps after pushing `analyzed`, writes pid to FAKE_PIDFILE) | secret (leaks a run-time generated secret-shaped value) | partial (3 of 4 reproduced + unknown)."""
import json, os, secrets, subprocess, sys, time
from pathlib import Path
unit, brief, repo = sys.argv[1:4]
mode = os.environ.get("FAKE_MODE", "ok")
py = os.environ.get("CONV_PYTHON", sys.executable)
R = Path(repo)
def adv(*a):
    r = subprocess.run([py, "-m", "lite", "conv_advance", "--repo", str(R), "--unit", unit, *a, "--brief", "true"], capture_output=True, text=True, cwd=R)
    if r.returncode or json.loads(r.stdout).get("data", {}).get("refused"):
        print(r.stdout[-600:], r.stderr[-300:]); sys.exit(2)
st = lambda: json.loads((R / f"conversion/units/{unit}/state.json").read_text())
idx = ["discovered", "analyzed", "specified", "rewritten", "verified"]
cur = idx.index(st()["state"])
files = st()["files"]
if cur < 1:
    adv("--to", "analyzed", "--claim", f"unit {unit} has {len(files)} file(s)", "--evidence", f"cmd:wc-l:{unit}", "--push", "true")
    if mode.startswith("slow:"):
        Path(os.environ.get("FAKE_PIDFILE", "/dev/null")).write_text(str(os.getpid()))
        time.sleep(float(mode.split(":")[1]))
if cur < 2:
    d = R / f"conversion/units/{unit}/spec"; d.mkdir(parents=True, exist_ok=True)
    (d / "spec.md").write_text(f"# {unit}\n- reads {', '.join(files)} [cmd:wc-l:{unit}]\n- rounding unknown [UNKNOWN]\n")
    adv("--to", "specified")
if cur < 3:
    (R / "converted").mkdir(exist_ok=True)
    body = f"# converted {unit}\ndef run():\n    return {len(files)}\n"
    if mode == "secret":
        body += 'API_TOKEN = "' + secrets.token_hex(16) + '"\n'      # generated at run time, never a literal in the repo
    (R / "converted" / f"{unit}.py").write_text(body)
    adv("--to", "rewritten")
if mode == "noreport":
    sys.exit(1)
if cur < 4:
    tot = 4 if mode == "partial" else 3
    rep = tot - 1 if mode == "partial" else tot
    rp = R.parent / f"{unit}-report.json"
    rp.write_text(json.dumps({"reproduced": rep, "total": tot, "counts": {"EXACT": rep, "NORMALISED_EQUAL": 0, "DIVERGENT": tot - rep, "UNRESOLVED": 0},
                              "statement": f"{rep} of {tot} recorded behaviours reproduced; not a proof of equivalence", "divergence_classes": {"stdout_numeric_value": tot - rep} if tot - rep else {}, "not_covered": ["fake worker: nothing real was run"]}))
    extra = ["--unknown", "one divergent case left for review", "--classified_ok", "true", "--threshold", "0.7"] if mode == "partial" else []
    adv("--to", "verified", "--report", str(rp), "--push", "true", *extra)
