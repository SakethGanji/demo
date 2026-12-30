"""V2 round 3: replay the round-2 survivors (mutants saved by mutation.py) against an oracle recorded with the full generator (golden + boundary + structural + date sweep + constant-guided).
Also replays the baseline (unmutated K rewrite) to list cases where the real rewrite already disagrees with the original (generator findings, excluded from kill decisions).
usage: python3 mutation3.py [app ...]    out: out/mutation3.json"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, "/home/user/demo/lite")
src = Path(__file__).parent / "modern2.py"
ns = {"__name__": "m2", "__file__": str(src)}
exec(compile(src.read_text().replace("\nmain()\n", "\n"), str(src), "exec"), ns)
from lite.difftest import runner
OUT, APPS = ns["OUT"], ns["APPS"]
prev = json.loads((OUT / "mutation.json").read_text())
names = sys.argv[1:] or list(prev)
res = json.loads((OUT / "mutation3.json").read_text()) if (OUT / "mutation3.json").exists() else {}
audit = str(OUT / "audit-mutation.jsonl")
for n in names:
    t0 = time.time()
    orc, _ = ns["record_full"](n)
    base = ns["rewrite_path"]("K", n)
    br = runner.replay(APPS[n], orc, base, audit=audit)
    b = {c["id"] for c in br["cases"] if c["verdict"] not in ("EXACT", "NORMALISED_EQUAL")}
    surv, rows = prev[n]["survivors"], []
    for s in surv:
        r = runner.replay(APPS[n], orc, OUT / "mutants" / n / f"m{s['idx']:04d}.py", audit=audit)
        new = [c for c in r["cases"] if c["verdict"] == "DIVERGENT" and c["id"] not in b]
        rows.append({**s, "killed3": bool(new), "by_case": new[0]["id"] if new else None})
    res[n] = {"cases": len(orc["cases"]), "control_not_reproduced": len(b), "control_examples": sorted(b)[:5], "control_classes": br["divergence_classes"], "survivors_in": len(surv), "killed_round3": sum(r["killed3"] for r in rows),
              "survivors_out": [r for r in rows if not r["killed3"]], "secs": round(time.time() - t0)}
    print(n, {k: v for k, v in res[n].items() if k != "survivors_out"}, flush=True)
    (OUT / "mutation3.json").write_text(json.dumps(res, indent=1, sort_keys=True))
