"""difftest jsonl_cmd adapter: external-command original/rewrite speaking JSONL (one request line in, one response line out). Programs are generated at run time; no Tryton venv needed.
Run: python tests/test_difftest_jsonl.py   (PASS/FAIL lines; exit 1 on any FAIL)."""
import atexit, json, os, shutil, subprocess, sys, tempfile, textwrap
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lite.difftest import harvest, runner
from lite.ledger import Ledger, LedgerError

bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}")


T = Path(tempfile.mkdtemp(prefix="dtj-test-", dir=os.path.dirname(os.path.abspath(__file__))))      # NOT /tmp: the sandbox mounts a fresh tmpfs over /tmp
atexit.register(shutil.rmtree, T, True)
py = sys.executable
(T / "orig.py").write_text(textwrap.dedent('''
    import sys, json
    for l in sys.stdin:
        r = json.loads(l)
        if r.get("boom"):
            print(json.dumps({"error": "Boom"}), flush=True); continue
        print(json.dumps({"result": {"sum": "%.2f" % (r["a"] + r["b"]), "n": r["a"]}}, sort_keys=True), flush=True)
'''))
# rewrites: variant selected by argv[1]
(T / "rw.py").write_text(textwrap.dedent('''
    import sys, json
    mode, n = sys.argv[1], 0
    if mode == "hang":
        import time
    for l in sys.stdin:
        n += 1
        r = json.loads(l)
        if mode == "crash" and n == 6: sys.exit(5)
        if mode == "hang" and n == 4: time.sleep(60)
        if r.get("boom"):
            print(json.dumps({"error": "Boom"}), flush=True); continue
        s = "%.2f" % (r["a"] + r["b"])
        if mode == "seven" and n % 7 == 0: s = "%.2f" % (r["a"] + r["b"] + 0.01)
        if mode == "dec": s = s.rstrip("0").rstrip(".") if s.endswith("0") else s
        d = {"n": r["a"], "sum": s}
        print(json.dumps({"result": d if mode != "order" else dict(reversed(list(d.items())))}), flush=True)
'''))
cases = [{"id": f"c{i:02d}", "adapter": "jsonl_cmd", "request": {"a": i, "b": 0.5 * i, **({"boom": 1} if i == 3 else {})}, "provenance": "t"} for i in range(1, 22)]
(T / "cases.jsonl").write_text("".join(json.dumps({"id": c["id"], "request": c["request"]}) + "\n" for c in cases))
cfg = {"name": "jl", "adapter": "jsonl_cmd", "root": str(T), "orig": {"argv": [py, "-I", str(T / "orig.py")]}, "rewrite": {"argv": [py, "-I", str(T / "orig.py")]}, "normalise": [], "case_timeout": 3}
rw = lambda mode, **kw: {**cfg, "rewrite": {"argv": [py, "-I", str(T / "rw.py"), mode], **kw}}
loaded = harvest.load_cases(T / "cases.jsonl")
check("ingest: .jsonl case file -> jsonl_cmd cases, ids kept", len(loaded) == 21 and loaded[0]["adapter"] == "jsonl_cmd" and loaded[2]["id"] == "c03")
orc, p = runner.record(cfg, loaded, T / "o")
check("record: original run twice in the sandbox, oracle stored", len(orc["cases"]) == 21 and orc["cases"][0]["run1"]["out"]["resp"].startswith('{"result"'), p)
check("record: error response is a recorded result, not a failure", json.loads(orc["cases"][2]["run1"]["out"]["resp"]) == {"error": "Boom"})
self_rep = runner.replay(cfg, orc, None)
check("original as its own rewrite: all EXACT", self_rep["counts"]["EXACT"] == 21 and self_rep["reproduced"] == 21, self_rep["statement"])
r = runner.replay(rw("order"), orc, None)
check("key order differs -> DIVERGENT without json_order", r["counts"]["DIVERGENT"] >= 18)
r = runner.replay({**rw("order"), "normalise": ["json_order"]}, orc, None)
check("key order differs + json_order -> NORMALISED_EQUAL (rule listed)", r["counts"]["NORMALISED_EQUAL"] >= 18 and r["reproduced"] == 21 and any("json_order" in c.get("rules_used", []) for c in r["cases"]))
r = runner.replay(rw("dec"), orc, None)
n_dec = r["counts"]["DIVERGENT"]
check("decimal string policy exact: '1.50' vs '1.5' is DIVERGENT", n_dec > 0, str(n_dec))
r = runner.replay({**rw("dec"), "normalise": ["dec_numeric"]}, orc, None)
check("decimal string policy numeric-equal: forgiven, rule recorded", r["reproduced"] == 21 and r["counts"]["NORMALISED_EQUAL"] == n_dec)
r = runner.replay({**rw("seven"), "normalise": ["json_order"]}, orc, None)
dv = [c["id"] for c in r["cases"] if c["verdict"] == "DIVERGENT"]
check("seeded wrong rewrite (every 7th) flagged on exactly those cases", dv == ["c07", "c14", "c21"] and "resp_numeric_value" in r["divergence_classes"], str(dv))
r = runner.replay({**rw("crash"), "normalise": ["json_order"]}, orc, None)
bd = [c for c in r["cases"] if c["verdict"] == "DIVERGENT"]
check("rewrite crash mid-run: cases 6.. DIVERGENT rewrite_exception with reason", [c["id"] for c in bd] == [f"c{i:02d}" for i in range(6, 22)] and "crash" in bd[0]["error"] and "rewrite_exception" in r["divergence_classes"])
r = runner.replay({**rw("hang"), "normalise": ["json_order"], "case_timeout": 2}, orc, None)
bd = [c for c in r["cases"] if c["verdict"] == "DIVERGENT"]
check("rewrite hang: timeout -> DIVERGENT rewrite_timeout (not a hang of the harness)", bool(bd) and bd[0]["id"] == "c04" and "rewrite_timeout" in r["divergence_classes"])
# hang isolation: one hanging case must not take the rest of the batch with it
(T / "rw_hang1.py").write_text("import sys, json, time\nfor l in sys.stdin:\n    r = json.loads(l)\n    if r['a'] == 4: time.sleep(60)\n    print(json.dumps({'result': {'n': r['a'], 'sum': '%.2f' % (r['a'] + r['b'])}}) if not r.get('boom') else json.dumps({'error': 'Boom'}), flush=True)\n")
t0 = __import__("time").time()
r = runner.replay({**cfg, "rewrite": {"argv": [py, "-I", str(T / "rw_hang1.py")]}, "normalise": ["json_order"], "case_timeout": 2}, orc, None)
bd = [c["id"] for c in r["cases"] if c["verdict"] == "DIVERGENT"]
check("hang isolation: only the hanging case is DIVERGENT rewrite_timeout, the other 20 reproduced", bd == ["c04"] and r["reproduced"] == 20 and "rewrite_timeout" in r["divergence_classes"], f"{bd} {r['statement']}")
check("hang isolation: events reported, batch not aborted in a loop (bounded time)", bool(r.get("isolation_events")) and __import__("time").time() - t0 < 40, str(r.get("isolation_events")))
(T / "orig_hang1.py").write_text("import sys, json, time\nfor l in sys.stdin:\n    r = json.loads(l)\n    if r['a'] in (5, 6): time.sleep(60)\n    print(json.dumps({'result': {'n': r['a'], 'sum': '%.2f' % (r['a'] + r['b'])}}) if not r.get('boom') else json.dumps({'error': 'Boom'}), flush=True)\n")
ho, _ = runner.record({**cfg, "name": "oh", "orig": {"argv": [py, "-I", str(T / "orig_hang1.py")]}, "case_timeout": 2}, loaded[:9], T / "o")
hr = runner.replay({**cfg, "name": "oh"}, ho, None)
check("hang isolation (original): the 2 hanging cases UNRESOLVED, the other 7 recorded and reproduced", hr["counts"]["UNRESOLVED"] == 2 and hr["reproduced"] == 7 and {c["id"] for c in hr["cases"] if c["verdict"] == "UNRESOLVED"} == {"c05", "c06"}, hr["statement"])
rc = runner.replay({**rw("crash"), "normalise": ["json_order"], "isolate": "all"} if False else {**cfg, "rewrite": {**rw("crash")["rewrite"], "isolate": "all"}, "normalise": ["json_order"]}, orc, None)
check("isolate=all: a crash is charged to its own case, later cases restart and are answered", 0 < sum(c["verdict"] == "DIVERGENT" for c in rc["cases"]) < 16, rc["statement"])
pc = {**cfg, "orig": {**cfg["orig"], "per_case": True}, "rewrite": {**cfg["rewrite"], "per_case": True}}
o2, _ = runner.record(pc, loaded[:6], T / "o2")
check("per_case mode (one process per request) works", runner.replay(pc, o2, None)["counts"]["EXACT"] == 6)
(T / "orig_flaky.py").write_text("import sys,random,json\nfor l in sys.stdin:\n    print(json.dumps({'result': random.random()}), flush=True)\n")
fo, _ = runner.record({**cfg, "name": "fl", "orig": {"argv": [py, "-I", str(T / "orig_flaky.py")]}}, loaded[:3], T / "o")
check("flaky original is UNRESOLVED", runner.replay(cfg, fo, None)["counts"]["UNRESOLVED"] == 3)
(T / "orig_dead.py").write_text("import sys\nsys.exit(2)\n")
do, _ = runner.record({**cfg, "name": "dd", "orig": {"argv": [py, "-I", str(T / "orig_dead.py")]}}, loaded[:3], T / "o")
check("crashed original is UNRESOLVED, never a verdict", runner.replay(cfg, do, None)["counts"]["UNRESOLVED"] == 3)
# expected cross-check
exp_cases = [{**c, "expected": json.loads(orc["cases"][i]["run1"]["out"]["resp"])} for i, c in enumerate(loaded[:4])]
exp_cases[1]["expected"] = {"result": "wrong"}
(T / "e.jsonl").write_text("".join(json.dumps({"id": c["id"], "request": c["request"], "expected": c["expected"]}) + "\n" for c in exp_cases))
eo, _ = runner.record(cfg, harvest.load_cases(T / "e.jsonl"), T / "o")
check("expected cross-check: mismatch with externally recorded `expected` is reported", eo["meta"]["expected_crosscheck"] == {"checked": 4, "mismatch": 1, "mismatch_ids": ["c02"]})
# overlay: app state written inside the sandbox never reaches the host copy
(T / "state").mkdir()
(T / "state/f.txt").write_text("host")
(T / "w.py").write_text(f"import sys, json\nopen({str(T / 'state/f.txt')!r}, 'w').write('sandbox')\nfor l in sys.stdin:\n    print(json.dumps({{'result': open({str(T / 'state/f.txt')!r}).read()}}), flush=True)\n")
ov = {**cfg, "name": "ov", "orig": {"argv": [py, "-I", str(T / "w.py")]}, "overlay": [str(T / "state")]}
oo, _ = runner.record(ov, loaded[:2], T / "o")
check("overlay: writable tmpfs copy of app state inside the sandbox; host file untouched", json.loads(oo["cases"][0]["run1"]["out"]["resp"]) == {"result": "sandbox"} and (T / "state/f.txt").read_text() == "host")
# ledger link
rp = T / "report.json"
rp.write_text(json.dumps(self_rep))
L = Ledger(str(T / "l.db"))
L.add_unit("u", risk="money")
for s in ("analyzed", "specified", "rewritten"):
    L.advance("u", s)
L.attach_report("u", str(rp))
L.advance("u", "verified")
check("ledger: verified accepted with the jsonl difftest report", True)
bad_rp = T / "bad.json"
bad_rp.write_text(json.dumps(runner.replay(rw("seven"), orc, None)))
L.add_unit("v", risk="money")
for s in ("analyzed", "specified", "rewritten"):
    L.advance("v", s)
L.attach_report("v", str(bad_rp))
try:
    L.advance("v", "verified")
    check("ledger: verified refused for the report with divergent cases", False)
except LedgerError:
    check("ledger: verified refused for the report with divergent cases", True)
# ledger: several reports per unit, prefix resolution
L2 = Ledger(str(T / "l3.db"))
for nm in ("pterm.alpha", "pterm.beta", "tax.compute"):
    L2.add_unit(nm)
for s_ in ("analyzed", "specified", "rewritten"):
    L2.advance("tax", s_)
check("ledger: unambiguous unit prefix resolves", L2.status()["per_state"]["rewritten"] == 1)
try:
    L2.advance("pterm", "analyzed")
    check("ledger: ambiguous prefix refused with candidates", False)
except LedgerError as e:
    check("ledger: ambiguous prefix refused with candidates", "pterm.alpha" in str(e) and "pterm.beta" in str(e), str(e))
L2.attach_report("tax", str(rp), kind="replay")
fz = T / "fuzz.json"
fz.write_text(json.dumps(runner.replay(rw("seven"), orc, None)))
L2.attach_report("tax", str(fz), kind="fuzz")
check("ledger: two reports (replay + fuzz) kept for one unit", sorted(r["kind"] for r in L2.reports("tax.compute")) == ["fuzz", "replay"])
try:
    L2.advance("tax", "verified")
    check("ledger: verified refused when ANY attached report fails (fuzz has divergent cases)", False)
except LedgerError as e:
    check("ledger: verified refused when ANY attached report fails (fuzz has divergent cases)", "fuzz" in str(e), str(e))
fz.write_text(json.dumps(self_rep))
L2.attach_report("tax", str(fz), kind="fuzz")
L2.advance("tax", "verified")
check("ledger: re-attaching the fixed fuzz report replaces the failing numbers; verified accepted", L2.status()["per_state"]["verified"] == 1 and L2.verify_chain()[0])
# java (optional)
if shutil.which("javac") and shutil.which("java"):
    (T / "J.java").write_text('import java.io.*;public class J{public static void main(String[] a)throws Exception{BufferedReader r=new BufferedReader(new InputStreamReader(System.in));String l;while((l=r.readLine())!=null){System.out.println("{\\"result\\":{\\"n\\":"+l.length()+"}}");}}}')
    (T / "orig_len.py").write_text("import sys,json\nfor l in sys.stdin:\n    print(json.dumps({'result': {'n': len(l.rstrip(chr(10)))}}, sort_keys=True), flush=True)\n")
    cj = subprocess.run(["javac", "--release", "21", "-d", str(T / "jc"), str(T / "J.java")], capture_output=True, text=True)
    if cj.returncode == 0:
        jc = {**cfg, "name": "jv", "orig": {"argv": [py, "-I", str(T / "orig_len.py")]}, "rewrite": {"argv": ["java", "-Xshare:auto", "-cp", str(T / "jc"), "J"]}, "normalise": ["json_order"], "case_timeout": 30}
        jo, _ = runner.record(jc, [{**c, "request": {"k": c["id"]}} for c in loaded[:5]], T / "o")
        jr = runner.replay(jc, jo, None)
        check("java rewrite (javac --release 21, java -cp) verified in the sandbox", jr["reproduced"] == 5, jr["statement"])
    else:
        print("SKIP java: javac failed:", cj.stderr[-200:])
else:
    print("SKIP java: no javac/java on PATH")
sys.exit(1 if bad else 0)
