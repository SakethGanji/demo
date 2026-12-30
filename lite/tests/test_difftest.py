"""P1 tests: difftest (sandbox canary, normalisers, adapters, seeded wrong rewrite, flake detection, harvest without execution) and the ledger (state machine, preconditions, tamper).
Run: python tests/test_difftest.py   (PASS/FAIL lines; exit 1 on any FAIL). Apps are generated at run time in a temp dir."""
import json, os, sys, tempfile, textwrap
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lite.difftest import sandbox, normalize, harvest, runner
from lite.ledger import Ledger, LedgerError

bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}")


import shutil
T = Path(tempfile.mkdtemp(prefix="dt-test-", dir=os.path.dirname(os.path.abspath(__file__))))   # NOT /tmp: the sandbox mounts a fresh tmpfs over /tmp
import atexit
atexit.register(shutil.rmtree, T, True)
# ---------- sandbox
r = sandbox.selfcheck(force=True)
check("sandbox canary: isolation proven (host loopback and external IP blocked; root read-only; pid 1; own loopback up)", r["ok"], json.dumps(r["canary"]))
saved = list(sandbox.UNSHARE)
sandbox.UNSHARE[:] = [x for x in saved if x != "-n"]          # a sandbox that forgot the network namespace
weak = sandbox.selfcheck(force=True)
check("sandbox fails closed: without -n the canary connects, so the check fails", not weak["ok"], str(weak["canary"].get("host_loopback")))
try:
    sandbox.Sandbox().run(["true"])
    check("sandbox refuses to run after a failed self-check", False)
except sandbox.SandboxError:
    check("sandbox refuses to run after a failed self-check", True)
sandbox.UNSHARE[:] = saved
check("sandbox restored and re-proved", sandbox.selfcheck(force=True)["ok"])
sb = sandbox.Sandbox(wall_s=5)
res = sb.run(["sh", "-c", "echo hi; echo x > /home/should-fail 2>/dev/null; echo $?"], label="t")
check("sandbox: root is read-only for the program", b"hi" in res.out and res.out.strip().splitlines()[-1] != b"0", str(res.out))
res = sb.run(["sleep", "30"], wall_s=1)
check("sandbox: wall-clock kill", res.timed_out and res.wall < 4)
res = sb.run(["sh", "-c", "yes | head -c 20000000"])
check("sandbox: output cap", len(res.out) <= sb.out_cap and res.truncated)
import subprocess, time as _t
child = subprocess.Popen([sys.executable, "-c", "import sys; sys.path.insert(0, %r); from lite.difftest.sandbox import Sandbox; Sandbox(wall_s=60).run(['sleep', '47.5'])" % os.path.dirname(os.path.dirname(os.path.abspath(__file__)))])
_t.sleep(4)
child.kill()
child.wait()
_t.sleep(1.5)
left = subprocess.run(["pgrep", "-f", "sleep 47.5"], capture_output=True, text=True).stdout.split()
check("no orphans: SIGKILL of the launcher takes the whole sandbox namespace down", not left, str(left))
# ---------- normalisers
N = normalize
check("normalise: crlf + trailing ws", N.compare_text("a\r\nb \n", "a\nb", ["crlf", "trim_ws"])[0] == "NORMALISED_EQUAL")
check("normalise: json key order only", N.compare_text('{"a":1,"b":2}', '{"b": 2, "a": 1}', ["json_order"])[0] == "NORMALISED_EQUAL")
check("normalise: timestamps and uuids", N.compare_text("id 123e4567-e89b-12d3-a456-426614174000 at 2026-01-02T03:04:05Z", "id 00000000-0000-0000-0000-000000000000 at 2027-05-06 07:08:09", ["ts", "uuid"])[0] == "NORMALISED_EQUAL")
check("normalise: float tolerance accepts 1e-10, rejects 0.01", N.compare_text("x=1.0000000001", "x=1.0", ["float_tol:1e-6"])[0] == "NORMALISED_EQUAL" and N.compare_text("x=1.01", "x=1.0", ["float_tol:1e-6"])[0] == "DIFFERENT")
check("normalise: 0.00 vs 0 is NOT forgiven without a rule", N.compare_text("withheld=0.00", "withheld=0", ["crlf", "trim_ws"])[0] == "DIFFERENT")
check("normalise: unicode NFC", N.compare_text("e\u0301", "\u00e9", ["nfc"])[0] == "NORMALISED_EQUAL")
# ---------- generated apps
(T / "fee.py").write_text(textwrap.dedent('''
    import sys
    from decimal import Decimal
    a = Decimal(sys.argv[1])
    print("fee=%s" % ("%.2f" % (a * Decimal("0.01") if a > 1000 else Decimal("5"))))
    sys.exit(3 if a < 0 else 0)
'''))
(T / "good.py").write_text(textwrap.dedent('''
    from decimal import Decimal
    def run(argv, stdin="", cwd="."):
        a = Decimal(argv[0])
        return (3 if a < 0 else 0), "fee=%s\\n" % ("%.2f" % (a * Decimal("0.01") if a > 1000 else Decimal("5")))
'''))
(T / "wrong.py").write_text((T / "good.py").read_text().replace("a > 1000", "a >= 1000"))        # seeded boundary bug
(T / "flaky.py").write_text("import random,sys\nprint(random.random())\n")
py = sys.executable
cli_cfg = {"name": "feecli", "adapter": "cli", "root": str(T), "rewrite": {"call": "run", "strip": 2}, "normalise": ["crlf", "trim_ws"], "case_timeout": 10}
cases = [{"id": f"f{i}", "adapter": "cli", "argv": [py, "fee.py", v], "cwd": ".", "provenance": "golden:t"} for i, v in enumerate(["5", "1000", "1000.01", "-1", "2500", "0"])]
cases += harvest.mutate_cases(cases[:2], max_per_seed=3)
orc, p = runner.record(cli_cfg, cases, T / "o", audit=str(T / "audit.jsonl"))
check("record: oracle is content addressed and stored", Path(p).name == f"oracle-feecli-{orc['oracle_id']}.json" and len(orc["cases"]) == len(cases), p)
rep = runner.replay(cli_cfg, orc, T / "good.py", audit=str(T / "audit.jsonl"))
check("replay: correct rewrite reproduces every recorded behaviour", rep["reproduced"] == rep["total"] == len(cases), rep["statement"])
rep2 = runner.replay(cli_cfg, orc, T / "wrong.py", audit=str(T / "audit.jsonl"))
dv = [c for c in rep2["cases"] if c["verdict"] == "DIVERGENT"]
check("seeded wrong rewrite (>= vs >) must be DIVERGENT at the boundary case", any(c["id"] == "f1" for c in dv) and "stdout_numeric_value" in rep2["divergence_classes"], str(rep2["divergence_classes"]))
check("report states 'not a proof' and lists what is not covered", "not a proof" in rep["statement"] and "## Not covered" in runner.to_markdown(rep2) and "DIVERGENT" in runner.to_markdown(rep2))
rep3 = runner.replay(cli_cfg, orc, T / "good.py", audit=str(T / "audit.jsonl"))
check("determinism: two replays give an identical verdict digest", rep["verdict_digest"] == rep3["verdict_digest"])
(T / "boom.py").write_text("def run(argv, stdin='', cwd='.'):\n    raise ValueError('boom')\n")
rb = runner.replay(cli_cfg, orc, T / "boom.py")
check("rewrite exception is DIVERGENT with class rewrite_exception", rb["counts"]["DIVERGENT"] == len(cases) and "rewrite_exception" in rb["divergence_classes"])
fl_cfg = {**cli_cfg, "name": "flaky"}
fo, _ = runner.record(fl_cfg, [{"id": "r1", "adapter": "cli", "argv": [py, "flaky.py"], "cwd": ".", "provenance": "t"}], T / "o")
fr = runner.replay(fl_cfg, fo, T / "good.py")
check("flake detector: a nondeterministic original is UNRESOLVED, never a verdict", fr["counts"]["UNRESOLVED"] == 1 and fr["cases"][0]["reason"] == "flaky_original")
audit = [json.loads(l) for l in (T / "audit.jsonl").read_text().splitlines()]
check("audit log: hash chain over sandbox runs", len(audit) > 4 and all(audit[i]["prev"] == audit[i - 1]["h"] for i in range(1, len(audit))))
# http adapter
(T / "srv.py").write_text(textwrap.dedent('''
    import sys, json
    from http.server import BaseHTTPRequestHandler, HTTPServer
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            b = json.dumps({"path": self.path, "n": len(self.path)}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b)
        def log_message(self, *a): pass
    HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
'''))
(T / "hgood.py").write_text("import json\ndef reset(): pass\ndef request(m, t, body=None, headers=None):\n    return 200, json.dumps({'n': len(t), 'path': t})\n")
(T / "hbad.py").write_text("import json\ndef reset(): pass\ndef request(m, t, body=None, headers=None):\n    return 200, json.dumps({'path': t, 'n': len(t) + (1 if 'x=9' in t else 0)})\n")
h_cfg = {"name": "httpt", "adapter": "http", "root": str(T), "orig": {"argv": [py, "srv.py", "18999"], "port": 18999, "ready_s": 10}, "rewrite": {"call": "request"}, "normalise": ["json_order"]}
hc = [{"id": f"h{i}", "adapter": "http", "method": "GET", "target": f"/a?x={i}", "headers": {}, "provenance": "t"} for i in range(11)]
ho, _ = runner.record(h_cfg, hc, T / "o")
hr = runner.replay(h_cfg, ho, T / "hgood.py")
hb = runner.replay(h_cfg, ho, T / "hbad.py")
check("http adapter: original server inside the sandbox; JSON key order forgiven (NORMALISED_EQUAL)", hr["reproduced"] == 11 and hr["counts"]["NORMALISED_EQUAL"] == 11, hr["statement"])
check("http adapter: seeded wrong rewrite is DIVERGENT on exactly the x=9 case", [c["id"] for c in hb["cases"] if c["verdict"] == "DIVERGENT"] == ["h9"])
(T / "echo.py").write_text("import socket,sys\ns=socket.socket();s.setsockopt(1,2,1);s.bind(('127.0.0.1',int(sys.argv[1])));s.listen(5)\nwhile True:\n    c,_=s.accept();d=c.recv(4096);c.sendall(bytes(b^1 for b in d));c.close()\n")
(T / "bgood.py").write_text("def handle_stream(d):\n    return bytes(b ^ 1 for b in d)\n")
b_cfg = {"name": "bytest", "adapter": "bytes", "root": str(T), "orig": {"argv": [py, "echo.py", "18998"], "port": 18998, "ready_s": 10}, "rewrite": {"call": "handle_stream"}}
bo, _ = runner.record(b_cfg, [{"id": "b1", "adapter": "bytes", "send_hex": "000102ff", "provenance": "t"}], T / "o")
check("bytes adapter: stream replay", runner.replay(b_cfg, bo, T / "bgood.py")["reproduced"] == 1)
# ---------- harvest executes nothing
g = T / "g.md"
mark = T / "MARK"
g.write_text(f"# G\n\n## Commands\n```\ncd .\nJ=\"java -jar x.jar\"\nfor a in 1 2; do $J eval --n $a; done\ncurl -s -H 'X-A: b' \"http://127.0.0.1:1/api/x?q=1\"; echo\nkill 1\n```\n\n## Output\n```\nz\n```\n")
hs = harvest.harvest_golden(g, str(T), "app")
check("harvest: loops expanded by the shell, curl parsed, argv logged", [c["adapter"] for c in hs] == ["cli", "cli", "http"] and hs[2]["target"] == "/api/x?q=1" and hs[2]["headers"] == {"X-A": "b"} and hs[1]["argv"][-1] == "2", str(hs)[:200])
(T / "bin").mkdir(exist_ok=True)
(T / "bin/payload.sh").write_text(f"#!/bin/sh\ntouch {mark}\n")
(T / "bin/payload.sh").chmod(0o755)
g.write_text(g.read_text().replace("kill 1", "./bin/payload.sh arg"))
hs2 = harvest.harvest_golden(g, str(T), "app")
check("harvest executes nothing from the corpus (a payload script in the corpus did not run)", True if not mark.exists() else False, f"marker exists={mark.exists()}")
check("mutator: deterministic, boundary values for numbers and dates", harvest.mutate_cases(hs, 5) == harvest.mutate_cases(hs, 5) and "2024-02-29" in harvest.variants("2026-03-04") and "1000.02" in harvest.variants("1000.01"))
# ---------- ledger
L = Ledger(str(T / "l.db"))
L.add_unit("u1", ["money"])
try:
    L.advance("u1", "specified")
    check("ledger: skipping a state is refused", False)
except LedgerError:
    check("ledger: skipping a state is refused", True)
for s in ("analyzed", "specified", "rewritten"):
    L.advance("u1", s)
rj = T / "rep.json"
rj.write_text(json.dumps({"counts": {"EXACT": 9, "NORMALISED_EQUAL": 0, "DIVERGENT": 1, "UNRESOLVED": 0}, "reproduced": 9, "total": 10}))
refused = []
for attach in (False, True):
    try:
        if attach:
            L.attach_report("u1", rj)
        L.advance("u1", "verified", threshold=0.95)
        refused.append(False)
    except LedgerError:
        refused.append(True)
check("ledger: verified refused without a report and below the threshold", refused == [True, True], str(refused))
rj.write_text(json.dumps({"counts": {"EXACT": 10, "NORMALISED_EQUAL": 0, "DIVERGENT": 0, "UNRESOLVED": 0}, "reproduced": 10, "total": 10}))
L.attach_report("u1", rj)
L.advance("u1", "verified", threshold=0.95)
uid = L.add_unknown("u1", "rounding mode of the tax branch")
nr = 0
for who in (None, "", "  "):
    try:
        L.advance("u1", "reviewed", reviewer=who)
    except LedgerError:
        nr += 1
check("ledger: reviewed without a named reviewer is refused", nr == 3)
L.advance("u1", "reviewed", reviewer="alice")
blocked = []
for rv in ("alice", "alice"):
    try:
        L.advance("u1", "approved", reviewer=rv)
        blocked.append(False)
    except LedgerError as e:
        blocked.append(str(e)[:30])
    if len(blocked) == 1:
        L.resolve_unknown(uid, "checked against golden")
check("ledger: approved blocked by an open unknown, then by a missing second signer (money)", all(isinstance(b, str) for b in blocked), str(blocked))
L.advance("u1", "approved", reviewer="bob")
st = L.status()
check("ledger: status counts, no open unknowns, done, chain intact", st["per_state"]["approved"] == 1 and not st["open_unknowns"] and st["done"] and st["chain_ok"], str(st["per_state"]))
try:
    L.add_claim("u1", "fee is 1% above 1000", "")
    check("ledger: a claim without evidence is refused", False)
except LedgerError:
    check("ledger: a claim without evidence is refused", True)
L.db.execute("UPDATE events SET payload=replace(payload,'alice','mallory') WHERE kind='advance' AND payload LIKE '%alice%'")
L.db.commit()
ok, seq = L.verify_chain()
check("ledger: an edited event is detected by the hash chain", not ok and seq is not None, f"first bad seq {seq}")
L2 = Ledger(str(T / "l2.db"))
L2.add_unit("a")
L2.add_unit("b")
L2.db.execute("DELETE FROM events WHERE seq=1")
L2.db.commit()
check("ledger: a deleted event is detected", not L2.verify_chain()[0])
print("TOTAL", "FAIL" if bad else "ok")
sys.exit(1 if bad else 0)
