"""Merge-level regression test for the dossier spike's tools (native_dossier, native_match, native_diff, native_trace), driven through the
merged registry/daemon (the spike itself shipped only an eval library, tests/eval_match.py). Assertions are the ground truth stated in
validation/25 (known source edits between v1 and v2, source call graphs). Builds come from the spike dir (LITE_DOSSIER_BUILDS) and are not copied.
Run with the pyghidra venv python: python tests/test_dossier.py"""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from lite.tools import dispatch

B = os.environ.get("LITE_DOSSIER_BUILDS", "/home/user/demo/lite-prototype-spikes/dossier/builds/bin") + "/"
bad = 0
def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}", flush=True)
def call(tool, **kw):
    r = dispatch(tool, kw)
    if "error" in r:
        print("   ERROR", tool, r["error"])
    return r
def changed(r):
    return {i["a"]["name"] for i in r.get("items", []) if i.get("changes")}

# --- dossier: callees/callers vs the source call graph, coverage flags, size budget
r = call("native_dossier", path=B + "loan_v1_O0", target="monthly_interest"); d = r.get("data", {})
check("dossier: callees == source call graph", {c["name"] for c in d.get("callees", [])} == {"lookup_rate_bp", "round_half_even_div"})
check("dossier: callers == {main}", {c["name"] for c in d.get("callers", [])} == {"main"})
check("dossier: coverage complete, boundary ok", d.get("coverage", {}).get("callers", {}).get("status", "").startswith("complete") and d["coverage"]["function_boundary"]["status"] == "ok")
check("dossier: inline record within 8 KB budget", r.get("bytes_returned", 1 << 30) <= 8192, f"({r.get('bytes_returned')} B)")
r = call("native_dossier", path=B + "loan_v1_O0", target="main"); d = r.get("data", {})
check("dossier: main calls monthly_interest", "monthly_interest" in {c["name"] for c in d.get("callees", [])})
r = call("native_dossier", path=B + "loan_v1_O2_stripped", target="entry"); d = r.get("data", {})
check("dossier: stripped -O2 entry yields a record with coverage flags", "coverage" in d)

# --- match: O0 vs O2 of the same source, symbols OFF; every user function present in both must pair with its own name
r = call("native_match", a=B + "loan_v1_O0", b=B + "loan_v1_O2")
users = {"lookup_rate_bp", "monthly_interest", "round_half_even_div", "main"}
pairs = [(i["a"]["name"], i["b"]["name"]) for i in r.get("items", [])]
um = [(a, b) for a, b in pairs if a in users or b in users]
check("match O0->O2: >= 4 user functions paired", len(um) >= 4, f"({len(um)} pairs)")
check("match O0->O2: zero wrong user pairs", all(a == b for a, b in um), f"wrong={[p for p in um if p[0] != p[1]]}")
r = call("native_match", a=B + "loan_v1_O0_stripped", b=B + "loan_v1_O2_stripped")
check("match stripped O0->O2: >= 10 matched (report 25: 10/10/0)", int((r.get("summary") or "0").split()[0]) >= 10, r.get("summary", ""))

# --- diff: expected edits between v1 and v2 (validation/25 section 4)
r = call("native_diff", a=B + "loan_v1_O0", b=B + "loan_v2_O0")
check("diff loan O0: changed == {lookup_rate_bp, monthly_interest, main}", changed(r) == {"lookup_rate_bp", "monthly_interest", "main"}, str(changed(r)))
check("diff loan O0: new function quarterly_interest reported as added", "quarterly_interest" in json.dumps(r.get("data", {}).get("added_in_b")))
mi = next((i for i in r.get("items", []) if i["a"]["name"] == "monthly_interest"), {})
check("diff loan O0: constant 300 -> 350 with actual values", 300 in mi.get("changes", {}).get("constants", {}).get("removed", []) and 350 in mi["changes"]["constants"]["added"])
r = call("native_diff", a=B + "license_v1_O0", b=B + "license_v2_O0")
check("diff license O0: check_license only", changed(r) == {"check_license"}, str(changed(r)))
r = call("native_diff", a=B + "feesched_v1_O0", b=B + "feesched_v2_O0")
check("diff feesched O0: is_holiday, maint_fee, txn_fee, main", changed(r) == {"is_holiday", "maint_fee", "txn_fee", "main"}, str(changed(r)))
r = call("native_diff", a=B + "recparse_v1_O0", b=B + "recparse_v2_O0")
check("diff recparse O0: parse_record only", changed(r) == {"parse_record"}, str(changed(r)))

# --- trace: value flow (validation/25 section 5, Q1 and Q8)
r = call("native_trace", path=B + "loan_v1_O0", function="monthly_interest", seed="const:300")
fns = {i["fn"] for i in r.get("items", [])}
check("trace const:300 reaches round_half_even_div", "round_half_even_div" in fns, f"fns={sorted(fns)}")
check("trace const:300 returns to caller main (REA missed this)", "main" in fns, f"fns={sorted(fns)}")
check("trace: call_arg step into callee", any(i["kind"] == "call_arg" and "round_half_even_div" in i.get("note", "") for i in r.get("items", [])))
r = call("native_trace", path=B + "license_v1_O0", function="check_license", seed="const:0x5a17c0de")
check("trace: folded constant reported as 0 steps, not invented", r.get("summary", "").startswith("0 seed use(s)") and not r.get("items"), r.get("summary", ""))
print("TOTAL", "ok" if not bad else f"{bad} failed")
sys.exit(1 if bad else 0)
