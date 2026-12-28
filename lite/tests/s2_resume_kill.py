"""Session 2 test (needs Ghidra): SIGKILL the supervised worker midway through native_decompile_all; run again; finished functions are not redone."""
import json, os, signal, subprocess, tempfile
from pathlib import Path
from s2_common import *

OUT = build.build(tempfile.mkdtemp(prefix="lite-s2-fx-"))
BIG = str(OUT / "big")
PY = os.environ.get("LITE_PYG_PYTHON", "/home/user/tools/pyg-venv/bin/python")
env = {**os.environ, "LITE_HOME": str(HOME), "LITE_TEST": "1", "LITE_TEST_BULK_DELAY": "0.15", "PYTHONPATH": str(ROOT)}
# warm up: import + analysis once (no export), so the kill lands inside the export loop
subprocess.run([PY, "-m", "lite", "native_functions", BIG, "--filter", "fn_1"], env=env, capture_output=True, timeout=600)
idx = None
cli = subprocess.Popen([PY, "-m", "lite", "native_decompile_all", BIG, "--limit", "1"], cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
t0 = time.time()
while time.time() - t0 < 120:
    found = list((HOME / "bulk").glob("*/index.jsonl"))
    if found and len(found[0].read_text().splitlines()) >= 25:
        idx = found[0]
        break
    time.sleep(0.1)
check("export started and is writing the index", idx is not None)
workers = [p for p, c in procs_of_home() if "lite.worker" in c]
check("exactly one supervised worker found", len(workers) == 1, str(workers))
src = idx.parent / "src"
before = {p.name: p.stat().st_mtime_ns for p in src.glob("*.c")}
os.kill(workers[0], signal.SIGKILL)
try:
    out, err = cli.communicate(timeout=60)
except subprocess.TimeoutExpired:
    cli.kill(); out = err = ""
check("client gets a worker_died error (not a hang)", "worker_died" in out, out[:200])
done1 = len(before)
lines = [json.loads(l) for l in idx.read_text().splitlines() if l.strip().startswith("{") and l.strip().endswith("}")]
check("killed midway: some, not all, functions finished", 20 <= done1 < 320, f"{done1} files")
check("every file on disk is complete (sha matches its index line)", all(sha(src / e["file"]) == e["sha256"] for e in lines if e.get("status") == "ok" and (src / e["file"]).exists()) and all((src / e["file"]).exists() for e in lines if e.get("status") == "ok"))
env2 = {k: v for k, v in env.items() if k not in ("LITE_TEST", "LITE_TEST_BULK_DELAY")}
r = subprocess.run([PY, "-m", "lite", "native_decompile_all", BIG, "--limit", "1"], cwd=ROOT, env=env2, capture_output=True, text=True, timeout=600)
res = json.loads(r.stdout)
d = res.get("data", {})
check("rerun completes all functions", d.get("ok") == d.get("selected") and d.get("failed") == 0 and d.get("pending") == 0, res.get("error") or res.get("summary"))
check("rerun did NOT redo the finished functions", d.get("resumed_not_redone", 0) >= done1 - 1 and d.get("done_this_run", 999) <= d.get("selected", 0) - done1 + 1, f"resumed {d.get('resumed_not_redone')} done_now {d.get('done_this_run')} (finished before kill {done1})")
after = {p.name: p.stat().st_mtime_ns for p in src.glob("*.c")}
check("files finished before the kill are byte-for-byte untouched (mtime)", all(after.get(n) == m for n, m in before.items()), "")
check("index compacted: one line per function, no torn lines", len({json.loads(l)["address"] for l in idx.read_text().splitlines()}) == len(idx.read_text().splitlines()))
orphan_check("s2_resume_kill")
finish()
