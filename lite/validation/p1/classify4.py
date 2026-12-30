"""Classify the round-4 survivors (out/mutation4.json). Heuristic on the mutated source line + mutant kind; 'equivalent' = I can argue the mutant cannot change observable behaviour through the harness's adapter,
'adapter' = outside the harness surface (not the original's behaviour), 'gap' = reachable behaviour the generators did not hit (or I could not argue equivalence). NOT a proof; the list is printed per survivor for review.
usage: python3 classify4.py [--list]"""
import json, re, sys, collections
from pathlib import Path
O = Path(__file__).parent / "out"
m1, m3, m4 = (json.loads((O / f).read_text()) for f in ("mutation.json", "mutation3.json", "mutation4.json"))
cats, per, rows = collections.Counter(), {}, []
for n, v in m4.items():
    c = collections.Counter()
    for s in v["survivors_out"]:
        line, kind, ln = s["line"], s["kind"], int(s["desc"].split("@")[1])
        if n == "app6_native" and ln >= 125:
            k = "adapter: rewrite-only run(argv) wrapper (harness drives handle_stream; original daemon CLI flags not exercised)"
        elif re.search(r"\+ target - target|- target \+ target|\bj = 0\b|\bi = 0\b|^\s*(n|k|s|total|acc|count) = 0\b", line):
            k = "equivalent: algebraically neutral / initial value"
        elif re.search(r"def \w+\(.*=\s*[\w.\"']+\)", line) and kind == "const":
            k = "equivalent: default argument never used by any caller"
        elif re.search(r"c\.prec = |d = \[\[0\] \*", line):
            k = "equivalent (argued): working precision / DP-table initial value overwritten before use"
        elif re.search(r"mutated string only in a comment|#\s*original: unhandled", line):
            k = "gap: exit code/guess for a path the original handles as an unhandled exception (needs a case hitting it)"
        elif re.search(r'"HEAD"|"OPTIONS"|HEAD|OPTIONS', line):
            k = "adapter: HEAD/OPTIONS are wire-level methods request() cannot express"
        elif re.search(r"quantize|rounding=|ROUND_", line) and kind == "const":
            k = "gap-or-equivalent: rounding quantum (needs inputs with sub-cent digits at that step; review)"
        elif kind in ("ret", "branch_drop") and re.search(r"return 500|_ise\(|return _json\(500|return 404", line):
            k = "gap: error response path (needs a case that reaches the internal-error/404 branch of the ORIGINAL)"
        else:
            k = "gap-or-equivalent: not classified automatically (see list)"
        c[k] += 1
        rows.append((n, s["idx"], kind, ln, k, line.strip()[:110]))
    per[n] = {"mutants": m1[n]["mutants"], "survivors": len(v["survivors_out"]), "killed": m1[n]["mutants"] - len(v["survivors_out"]), "by_cause": dict(c)}
    cats.update(c)
T = sum(p["mutants"] for p in per.values()); K = sum(p["killed"] for p in per.values())
for n, p in per.items():
    print(n, p["killed"], "/", p["mutants"], p["survivors"], "survivors")
print()
for k, v in cats.most_common():
    print(v, k)
print("TOTAL", T, K, f"{K / T:.1%}")
eq = sum(v for k, v in cats.items() if k.startswith(("equivalent", "adapter")))
print(f"survivors argued equivalent or outside the adapter surface: {eq}; adjusted rate = {K}/{T - eq} = {K / (T - eq):.1%} (every other survivor stays counted as a miss)")
if "--list" in sys.argv:
    for r in rows:
        print(*r, sep=" | ")
