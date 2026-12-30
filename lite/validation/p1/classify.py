"""Classify V2 survivors by the cause that kept them alive (heuristic, source-line based; NOT a proof of equivalence). Reads out/mutation.json + out/mutation3.json."""
import json, re, collections, sys
from pathlib import Path
O = Path(__file__).parent / "out"
m1, m3 = json.loads((O / "mutation.json").read_text()), json.loads((O / "mutation3.json").read_text())
R = Path("/home/user/eval/modern2/run1")
SRC = {"app1_servlet": "K1", "app5_kotlin": "K1", "app2_dotnet": "K2", "app6_native": "K2", "app3_node": "K3", "app4_py": "K3", "app7_php": "K3"}
cats = collections.Counter(); per = {}
for n, v in m3.items():
    tot = m1[n]["mutants"]; killed = tot - len(v["survivors_out"])
    c = collections.Counter()
    for s in v["survivors_out"]:
        line, ln = s["line"], int(s["desc"].split("@")[1])
        if n == "app6_native" and ln >= 125:
            k = "unreachable_by_adapter: rewrite-only run(argv) wrapper (harness drives handle_stream; original CLI flags untested)"
        elif re.search(r"raise (Fail|PhpFatal)\(|USAGE|usage:|_html\(|_bad_request|_ise\(|return 500|return 404|return 1, \"\"", line):
            k = "error/usage text or exit path (stderr not compared; error pages need more error-path cases)"
        elif re.search(r"HOLIDAYS|WIRES|SEG\b|FX\b|STATUS|PROTO_KEYS|PRIME|BLOCK_AT|REVIEW_FLOOR", line):
            k = "data table / threshold constant not hit by any generated input"
        elif n in ("app5_kotlin", "app6_native", "app2_dotnet") and re.search(r"split|strip|startswith|lstrip|\.read\(|lines|ln\[|re\.(sub|split|match)|\[0\]|_cint|zoned|dsl|rules", line):
            k = "input-FILE parsing (rules/conf/extract file): needs file-content mutation cases"
        elif n == "app3_node" and 25 <= ln <= 115:
            k = "numeric/time STRING parsing forms (hex/binary/exponent/tz/fractional): needs a string-form generator"
        else:
            k = "other: needs manual inspection (equivalent or gap)"
        c[k] += 1
    per[n] = {"mutants": tot, "killed": killed, "survivors": len(v["survivors_out"]), "by_cause": dict(c)}
    cats.update(c)
print(json.dumps(per, indent=1))
print()
for k, v in cats.most_common():
    print(v, k)
T = sum(p["mutants"] for p in per.values()); K = sum(p["killed"] for p in per.values())
print("TOTAL", T, K, f"{K / T:.1%}")
