#!/usr/bin/env python3
"""Fake worker for the END-TO-END tests: fake_convert_worker.py UNIT BRIEF REPO. Like fake_worker.py, but verification goes through the pluggable verifier contract:
it writes original/rewrite SPEC + cases (the built-in probe app) and runs `python -m lite.verifiers run`, then commits each report with `conv_advance --report --kind NAME`.
Env: FAKE_MODE=slow:SEC (sleep after `analyzed`, pid -> FAKE_PIDFILE) | FAKE_BUG_UNITS=u002,.. (those units get a seeded-wrong rewrite -> verifier reports DIVERGENT) | FAKE_NOREPORT_UNITS=.. (stop at rewritten)"""
import json, os, subprocess, sys, time
from pathlib import Path
unit, brief, repo = sys.argv[1:4]
py = os.environ.get("CONV_PYTHON", sys.executable)
R = Path(repo)
sys.path.insert(0, os.environ.get("PYTHONPATH", "").split(os.pathsep)[0])
from lite.verifiers import probe_files
def adv(*a):
    r = subprocess.run([py, "-m", "lite", "conv_advance", "--repo", str(R), "--unit", unit, *a, "--brief", "true"], capture_output=True, text=True, cwd=R)
    if r.returncode or json.loads(r.stdout).get("data", {}).get("refused"):
        print(r.stdout[-600:], r.stderr[-300:]); sys.exit(2)
st = lambda: json.loads((R / f"conversion/units/{unit}/state.json").read_text())
idx = ["discovered", "analyzed", "specified", "rewritten", "verified"]
cur = idx.index(st()["state"])
files = st()["files"]
mode = os.environ.get("FAKE_MODE", "ok")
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
    (R / "converted" / f"{unit}.py").write_text(f"# converted {unit}\ndef run():\n    return {len(files)}\n")
    adv("--to", "rewritten")
if unit in os.environ.get("FAKE_NOREPORT_UNITS", "").split(","):
    sys.exit(1)
if cur < 4:
    vd = R / f"conversion/units/{unit}/verify"; vd.mkdir(parents=True, exist_ok=True)
    o, rw, c = probe_files("cli", vd, False)
    if unit in os.environ.get("FAKE_BUG_UNITS", "").split(","):
        rw = probe_files("cli", vd, True)[1]
    out = R.parent / f"{unit}-vrep"
    p = subprocess.run([py, "-m", "lite.verifiers", "run", "--repo", str(R), "--unit", unit, "--original", str(o), "--rewrite", str(rw), "--cases", str(c), "--out", str(out)], capture_output=True, text=True, cwd=R)
    if p.returncode:
        print(p.stdout[-800:], p.stderr[-300:]); sys.exit(3)
    res = json.loads(p.stdout)["results"]
    for i, x in enumerate(res):
        last = i == len(res) - 1
        adv("--report", x["report_path"], "--kind", x["verifier"], *(["--to", "verified", "--push", "true"] if last else []))
