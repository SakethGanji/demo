"""V2: mutation test of the harness. For each passing rewrite (Lite-run K set) generate AST mutants, replay each against the recorded oracle, count kills.
Round 1 oracle = golden cases only; round 2 oracle = golden + generated boundary cases (the generator under test), replayed on round-1 survivors only.
usage: python3 mutation.py [limit_per_app] [app ...]      out: out/mutation-*.json"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, "/home/user/demo/lite"); sys.path.insert(0, str(Path(__file__).parent))
import importlib.util
spec = importlib.util.spec_from_file_location("m2", Path(__file__).parent / "modern2.py")
src = Path(__file__).parent / "modern2.py"
code = src.read_text().replace("\nmain()\n", "\n")          # import the config tables without running main
ns = {"__name__": "m2", "__file__": str(src)}
exec(compile(code, str(src), "exec"), ns)
from lite.difftest import runner, mutate

OUT = ns["OUT"]; APPS = ns["APPS"]; rewrite_path = ns["rewrite_path"]; record = ns["record"]
limit = int(sys.argv[1]) if len(sys.argv) > 1 else 130
names = sys.argv[2:] or [a for a in APPS]
MD = OUT / "mutants"
audit = str(OUT / "audit-mutation.jsonl")
res = {}
for n in names:
    base = rewrite_path("K", n)
    text = base.read_text()
    ms = mutate.mutants(text, limit=limit)
    d = MD / n
    d.mkdir(parents=True, exist_ok=True)
    orc1, _ = record(n)
    orc2, _ = record(n, generate=8)
    t0 = time.time()
    rows = []
    base1 = {c["id"] for c in runner.replay(APPS[n], orc1, base, audit=audit)["cases"] if c["verdict"] != "EXACT" and c["verdict"] != "NORMALISED_EQUAL"}
    base2 = {c["id"] for c in runner.replay(APPS[n], orc2, base, audit=audit)["cases"] if c["verdict"] != "EXACT" and c["verdict"] != "NORMALISED_EQUAL"}
    print(n, "control (unmutated rewrite) not reproduced: golden", len(base1), "with generated", len(base2), sorted(base2)[:6], flush=True)
    for i, kind, msrc, desc in ms:
        f = d / f"m{i:04d}.py"
        f.write_text(msrc)
        r1 = runner.replay(APPS[n], orc1, f, audit=audit)
        newdiv = lambda r, b: [c for c in r["cases"] if c["verdict"] == "DIVERGENT" and c["id"] not in b]
        killed = bool(newdiv(r1, base1))
        by = "golden"
        crash = killed and all("rewrite_exception" in c.get("classes", []) or "rewrite_timeout" in c.get("classes", []) for c in newdiv(r1, base1))
        if not killed:
            r2 = runner.replay(APPS[n], orc2, f, audit=audit)
            if newdiv(r2, base2):
                killed, by = True, "generated"
        rows.append({"idx": i, "kind": kind, "desc": desc, "killed": killed, "by": by if killed else None, "crash_only": crash if killed and by == "golden" else False,
                     "line": text.splitlines()[int(desc.split("@")[1]) - 1][:100] if desc.split("@")[1].isdigit() else ""})
    res[n] = {"mutants": len(rows), "killed": sum(r["killed"] for r in rows), "killed_golden": sum(r["killed"] and r["by"] == "golden" for r in rows), "killed_generated": sum(r["by"] == "generated" for r in rows),
              "crash_only": sum(r["crash_only"] for r in rows), "survivors": [r for r in rows if not r["killed"]], "control_not_reproduced_golden": len(base1), "control_not_reproduced_generated": len(base2), "cases_golden": len(orc1["cases"]), "cases_with_generated": len(orc2["cases"]), "secs": round(time.time() - t0)}
    print(n, {k: v for k, v in res[n].items() if k != "survivors"}, flush=True)
    (OUT / "mutation.json").write_text(json.dumps(res, indent=1, sort_keys=True))
tot = sum(r["mutants"] for r in res.values()); k1 = sum(r["killed_golden"] for r in res.values()); k2 = sum(r["killed"] for r in res.values())
print(f"TOTAL mutants={tot} killed_by_golden={k1} ({k1 / tot:.1%}) killed_with_generated={k2} ({k2 / tot:.1%}) survivors={tot - k2}")
