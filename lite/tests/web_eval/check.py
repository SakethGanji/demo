"""Web accuracy regression: re-score the web tools on the spike's fresh / r2 / real corpora (samples under LITE_SPIKES, ground truth gt*.json here)
and require the per-app scoreboard to equal the one recorded from the web spike (expected-*.txt). Prints PASS/FAIL per corpus; SKIP if samples absent."""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
SP = os.environ.get("LITE_SPIKES", "/home/user/demo/lite-prototype-spikes")
if not os.path.isdir(SP + "/fresh"):
    print("SKIP web eval samples not present:", SP + "/fresh"); sys.exit(0)
bad = 0
for s in ("fresh", "r2", "real"):
    d = tempfile.mkdtemp(prefix="webeval-")
    r = subprocess.run(["node", HERE + "/run-lite.mjs", ROOT + "/web/cli.js", "merged", s], capture_output=True, text=True, env={**os.environ, "LITE_HOME": d, "LITE_EVAL_OUT": d, "LITE_WEB_REVEAL": "1"})
    ok = r.returncode == 0 and r.stdout == open(f"{HERE}/expected-{s}.txt").read()
    bad += not ok
    print(("PASS" if ok else "FAIL"), "web eval scoreboard", s, "" if ok else r.stderr[-300:])
sys.exit(1 if bad else 0)
