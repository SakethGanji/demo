"""V3: record/replay determinism. Two independent complete runs (fresh sandboxes, fresh oracles) of golden-case record + replay of K and B1 on the 7 apps must give identical oracle ids and verdict digests."""
import json, sys
from pathlib import Path
sys.path.insert(0, "/home/user/demo/lite")
src = Path(__file__).parent / "modern2.py"
ns = {"__name__": "m2", "__file__": str(src)}
exec(compile(src.read_text().replace("\nmain()\n", "\n"), str(src), "exec"), ns)
from lite.difftest import runner
runs = []
for k in (1, 2):
    d = {}
    for n in ns["APPS"]:
        orc, _ = runner.record(ns["APPS"][n], ns["cases_for"](n), ns["OUT"] / f"v3-run{k}")
        d[n] = {"oracle": orc["oracle_id"]}
        for s in ("K", "B1"):
            rep = runner.replay(ns["APPS"][n], orc, ns["rewrite_path"](s, n))
            d[n][s] = rep["verdict_digest"][:16] + f" {rep['reproduced']}/{rep['total']}"
    runs.append(d)
same = runs[0] == runs[1]
for n in runs[0]:
    print(n, runs[0][n], "==" if runs[0][n] == runs[1][n] else "!= " + str(runs[1][n]))
print("V3 identical:", same)
