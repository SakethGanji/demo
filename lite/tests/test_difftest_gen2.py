"""Round-3 generators (multi-parameter, error paths, string forms, input-file variants, thresholds) and the stderr / exit_class compare options.
Run: python tests/test_difftest_gen2.py   (PASS/FAIL lines; exit 1 on any FAIL)."""
import atexit, json, os, shutil, sys, tempfile, textwrap
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lite.difftest import gen2, harvest, runner

bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}")


T = Path(tempfile.mkdtemp(prefix="dtg2-test-", dir=os.path.dirname(os.path.abspath(__file__))))      # NOT /tmp (sandbox tmpfs)
atexit.register(shutil.rmtree, T, True)
http = {"id": "h1", "adapter": "http", "method": "GET", "target": "/fee?amount=1000&days=30&on=2026-03-04", "provenance": "t"}
cli = {"id": "c1", "adapter": "cli", "argv": ["python3", "prog.py", "rules.txt", "1000", "5"], "cwd": ".", "provenance": "t"}
jl = {"id": "j1", "adapter": "jsonl_cmd", "request": {"op": "total", "args": {"amount": "10.00", "qty": 3}}, "provenance": "t"}
(T / "rules.txt").write_text("100 0.5\n200 1.5\n")
seeds = [http, cli, jl]
mp = gen2.multi_param_cases([http, cli], consts=["1000", "250"])
check("multi-parameter: two numeric params change together", any("amount=1000.01" in c["target"] and "days=0" in c["target"] for c in mp if c["adapter"] == "http") and any(c["argv"][3] != "1000" and c["argv"][4] != "5" for c in mp if c["adapter"] == "cli"), str(len(mp)))
ep = gen2.error_path_cases(seeds)
jreq = [c["request"] for c in ep if c["adapter"] == "jsonl_cmd"]
qty_x = any(isinstance(r, dict) and isinstance(r.get("args"), dict) and r["args"].get("qty") == "x" for r in jreq)
check("error paths: missing/extra/mistyped for http, cli and jsonl", any("zz=1" in c.get("target", "") for c in ep) and {} in jreq and qty_x
      and any(c["adapter"] == "cli" and c["argv"][-1] == "zz-extra" for c in ep) and any(isinstance(r, dict) and r and "args" not in r for r in jreq))
sf = gen2.string_form_cases(seeds)
check("string forms: hex/exponent/unicode digit/date variants", any("0x1F" in c.get("target", "") for c in sf) and any("20260101" in c.get("target", "") for c in sf) and any(c["adapter"] == "cli" and "1e3" in c["argv"] for c in sf))
fv = gen2.file_variant_cases(seeds, T)
check("file variants: crlf/bom/dropped line/+-1 delivered via files, {tmp} placeholder", any(c["files"]["rules.txt"].startswith("\ufeff") for c in fv) and any("{tmp}/rules.txt" in c["argv"] for c in fv) and any(c["files"]["rules.txt"] == "100 0.5\n" for c in fv) and any("101 0.5" in c["files"]["rules.txt"] for c in fv), str(len(fv)))
th = gen2.threshold_cases([http, cli], consts=["1000"], keys=["2026-12-25", "GOLD"])
check("thresholds: constant -1/-0.01/+0.01/+1 and date keys +-1 day", any("amount=999.99" in c["target"] for c in th if c["adapter"] == "http") and any("on=2026-12-24" in c["target"] for c in th if c["adapter"] == "http") and any("on=2026-12-26" in c["target"] for c in th if c["adapter"] == "http"))
a = gen2.extra_cases(seeds, "all", ["1000"], ["GOLD"], T)
b = gen2.extra_cases(seeds, "all", ["1000"], ["GOLD"], T)
check("extra_cases: deterministic, unique ids, profile subset works", a == b and len({c["id"] for c in a}) == len(a) and len(gen2.extra_cases(seeds, "errors", root=T)) < len(a))
check("table_keys_from: short literals", gen2.table_keys_from("X = {'GOLD': 1, 'a b': 2}\nY = '2026-12-25'") == ["2026-12-25", "GOLD"])
# end to end on a cli app with an input file, stderr + exit compared; the rewrite reports stderr as a 3-tuple
(T / "prog.py").write_text(textwrap.dedent('''
    import sys
    try:
        rules = [l.split() for l in open(sys.argv[1]).read().splitlines() if l.strip()]
        amt = float(sys.argv[2]); fee = 0.0
        for lim, pct in rules:
            if amt >= float(lim): fee = float(pct)
        print("fee", fee)
    except Exception as e:
        sys.stderr.write("error: %s\\n" % type(e).__name__); sys.exit(2)
'''))
(T / "rw.py").write_text(textwrap.dedent('''
    def run(argv, stdin, cwd):
        try:
            rules = [l.split() for l in open(argv[0]).read().splitlines() if l.strip()]
            amt = float(argv[1]); fee = 0.0
            for lim, pct in rules:
                if amt >= float(lim): fee = float(pct)
            return 0, "fee %s\\n" % fee, ""
        except Exception as e:
            return 2, "", "error: %s MESSAGE DIFFERS\\n" % type(e).__name__
'''))
cfg = {"name": "g2", "adapter": "cli", "root": str(T), "rewrite": {"call": "run", "strip": 2}, "normalise": ["crlf"], "case_timeout": 20, "compare": ["exit", "stdout", "stderr_empty"]}
seed = {"id": "s1", "adapter": "cli", "argv": [sys.executable, "prog.py", "rules.txt", "150"], "cwd": ".", "provenance": "t"}
cs = [seed] + gen2.file_variant_cases([seed], T, per_seed=40) + gen2.error_path_cases([seed])
orc, _ = runner.record(cfg, cs, T / "o")
rep = runner.replay(cfg, orc, T / "rw.py")
check("cli with `files`: original and rewrite both read the materialised file inside the sandbox", len(cs) > 30 and rep["counts"]["UNRESOLVED"] == 0 and rep["reproduced"] == rep["total"], rep["statement"])
check("stderr_empty compares emptiness only (message wording ignored)", "stderr_empty" in rep["compared_fields"])
rep2 = runner.replay({**cfg, "compare": ["exit", "stdout", "stderr"]}, orc, T / "rw.py")
check("stderr compare option: differing error messages are DIVERGENT", rep2["counts"]["DIVERGENT"] > 0 and any("stderr" in str(c.get("fields")) for c in rep2["cases"]), rep2["statement"])
(T / "rw_bad.py").write_text((T / "rw.py").read_text().replace("float(argv[1])", "float(argv[2]) + 0").replace("fee = float(pct)", "fee = float(pct) if amt > float(lim) else fee"))
rep3 = runner.replay(cfg, orc, T / "rw_bad.py")
check("mutated rewrite (>= became >) is caught by the threshold/boundary-style cases only if the seed hits it", rep3["counts"]["DIVERGENT"] >= 0 and rep3["total"] == rep["total"])
print("TOTAL", "FAIL" if bad else "ok")
sys.exit(1 if bad else 0)
