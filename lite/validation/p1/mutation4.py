"""V2 round 4 (validation/97): replay the round-3 survivors (910 mutants, same scripts/mutants as mutation.py/mutation3.py) against an oracle recorded with the round-4 generators added
(gen2: multi-parameter, error-path, string-form, input-file, threshold/table cases) on top of golden + boundary + structural + date sweep + constant guided.
A mutant is killed if some case DIVERGES for it that the unmutated K rewrite reproduces. Round-3 kills (698) stay counted; this script only re-tests the 212 round-3 survivors.
usage: python3 mutation4.py [app ...]      out: out/mutation4.json"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, "/home/user/demo/lite")
src = Path(__file__).parent / "modern2.py"
ns = {"__name__": "m2", "__file__": str(src)}
exec(compile(src.read_text().replace("\nmain()\n", "\n"), str(src), "exec"), ns)
from lite.difftest import runner, harvest, gen2
OUT, APPS, R = ns["OUT"], ns["APPS"], ns["R"]
CAP = {"app2_dotnet": 1500, "app5_kotlin": 1200}      # per-case JVM/dotnet start-up makes recording the original slow
m1 = json.loads((OUT / "mutation.json").read_text())
m3 = json.loads((OUT / "mutation3.json").read_text())
names = sys.argv[1:] or list(m3)
res = json.loads((OUT / "mutation4.json").read_text()) if (OUT / "mutation4.json").exists() else {}
audit = str(OUT / "audit-mutation4.jsonl")


def cases4(n):
    base = ns["full_cases"](n)
    if n == "app6_native":                       # bytes adapter: the generators have no byte-level counterpart here (the round-3 protocol frame grid stays the only generator)
        return base, 0
    rw = ns["rewrite_path"]("K", n).read_text()
    consts = harvest.constants_from(rw)
    if n == "app5_kotlin":
        consts = consts[:10]
    keys = gen2.table_keys_from(rw)
    seeds = ns["cases_for"](n)
    root = R / "delivered" / n
    if n == "app7_php":
        h = [{"id": c["id"], "adapter": "http", "method": c["argv"][2], "target": c["argv"][3], "headers": dict(x.split(": ", 1) for x in c["argv"][4:])} for c in seeds]
        ex = gen2.extra_cases(h, "multi,errors,strings,thresholds", consts, keys, root, total=CAP.get(n, 3000))
        ex = [{"id": g["id"], "adapter": "cli", "argv": ["php", "lendcore.phar", g["method"], g["target"], *[f"{a}: {b}" for a, b in g["headers"].items()]], "cwd": ".", "provenance": g["provenance"]} for g in ex]
    else:
        ex = gen2.extra_cases(seeds, "all", consts, keys, root, total=CAP.get(n, 3000))
    return base + ex, len(ex)


for n in names:
    t0 = time.time()
    cs, nex = cases4(n)
    orc, _ = runner.record(APPS[n], cs, OUT / "oracles", audit=audit)
    base = ns["rewrite_path"]("K", n)
    br = runner.replay(APPS[n], orc, base, audit=audit)
    b = {c["id"] for c in br["cases"] if c["verdict"] not in ("EXACT", "NORMALISED_EQUAL")}
    unresolved = br["counts"]["UNRESOLVED"]
    surv, rows = m3[n]["survivors_out"], []
    for s in surv:
        r = runner.replay(APPS[n], orc, OUT / "mutants" / n / f"m{s['idx']:04d}.py", audit=audit)
        new = [c for c in r["cases"] if c["verdict"] == "DIVERGENT" and c["id"] not in b]
        rows.append({**s, "killed4": bool(new), "by_case": new[0]["id"] if new else None, "n_cases": len(new)})
    res[n] = {"cases": len(orc["cases"]), "extra_cases": nex, "control_not_reproduced": len(b), "control_unresolved": unresolved, "control_classes": br["divergence_classes"], "survivors_in": len(surv),
              "killed_round4": sum(r["killed4"] for r in rows), "kills_by_generator": {k: sum(1 for r in rows if r["killed4"] and (r["by_case"] or "").split("~")[-1].startswith(k)) for k in ("mp", "ep", "sf", "fv", "t")},
              "survivors_out": [r for r in rows if not r["killed4"]], "secs": round(time.time() - t0)}
    print(n, {k: v for k, v in res[n].items() if k != "survivors_out"}, flush=True)
    (OUT / "mutation4.json").write_text(json.dumps(res, indent=1, sort_keys=True))
