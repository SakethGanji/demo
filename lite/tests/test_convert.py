"""END-TO-END entry point + pluggable verifier contract tests. LOCAL temp git repos + LOCAL bare remotes, fake worker, fake verifiers: no network, no GitHub, no real AI.
Run: python tests/test_convert.py   (PASS/FAIL lines; exit 1 on any FAIL)"""
import json, os, shutil, signal, subprocess, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp(prefix="lite-convert-home-"))
os.environ["CONV_NO_NETWORK"] = "1"
os.environ["GIT_TERMINAL_PROMPT"] = "0"
os.environ.pop("CONV_ALLOWED_GITHUB_REPO", None)
from lite import convert as K, convrepo as C, convgate as G, verifiers as V
from lite.convrepo import git

PY, T = sys.executable, ROOT / "tests"
STUB, BAD = str(ROOT / "lite/verifier_stub.py"), str(T / "bad_verifier.py")
bad = 0
def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {str(note).replace(chr(10), ' ')[:200]}")

TMP = Path(tempfile.mkdtemp(prefix="convert-test-"))
quiet = lambda *a, **k: None
env_pp = {**os.environ, "PYTHONPATH": str(ROOT)}

def mksrc(name):
    d = TMP / name
    for rel, txt in {"util/a.py": "def f(x):\n    return x + 1\n", "calc/b.py": "from util.a import f\ndef g(x):\n    return f(x) * 2\n", "io/c.py": "from util.a import f\ndef h(x):\n    return f(x) - 1\n",
                     "main.py": "from calc.b import g\nfrom io.c import h\nprint(g(1), h(2))\n"}.items():
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(txt)
    return d

def mkregistry(name, verifiers, required):
    reg = V.default_registry(required)
    reg["verifiers"] = verifiers
    reg["rules"] = []
    p = TMP / f"{name}-registry.json"
    p.write_text(json.dumps(reg))
    return str(p)

STUB_ENTRY = {"cmd": ["{python}", STUB], "kinds": ["cli", "http"], "stacks": ["*"], "description": "verifier_stub example"}
REG_STUB = mkregistry("stub", {"stub": STUB_ENTRY}, ["stub"])
WORKER = f"{PY} {T}/fake_convert_worker.py {{unit}} {{brief}} {{repo}}"
REVIEW = f"{PY} {T}/fake_reviewer.py {{unit}} {{repo}}"

# ---------------------------------------------------------------- 1. verifier contract + qualification
d = TMP / "v"; d.mkdir()
for kind in ("cli", "http"):
    o, r, c = V.probe_files(kind, d, False)
    res = V.run_verifier(STUB_ENTRY, o, r, c, d / f"{kind}-eq.json")
    check(f"contract: stub report conforms ({kind}, equal pair)", res["ok"] and res["report"]["counts"]["DIVERGENT"] == 0 and res["report"]["reproduced"] == 6, str(res["errors"]))
    o, r, c = V.probe_files(kind, d, True)
    res = V.run_verifier(STUB_ENTRY, o, r, c, d / f"{kind}-bug.json")
    check(f"contract: stub detects the seeded-wrong pair ({kind})", res["ok"] and res["report"]["counts"]["DIVERGENT"] == 1, str(res["errors"]))
q = V.qualify(STUB_ENTRY, "stub")
check("qualify: example stub verifier is QUALIFIED (cli + http probes)", q["passed"] and len(q["probes"]) == 4 and q["tool"]["name"] == "verifier_stub", json.dumps(q["probes"])[:200])
for mode, why in (("alwaysequal", "seeded bug not detected"), ("alwaysdiverge", "known-equal pair must not diverge"), ("badschema", "schema"), ("claimsequiv", "claims equivalence")):
    qb = V.qualify({"cmd": ["{python}", BAD, "--mode", mode], "kinds": ["cli"]}, "bad")
    check(f"qualify: bad verifier ({mode}) is NOT qualified", not qb["passed"], "; ".join(p["detail"] for p in qb["probes"] if not p["ok"])[:100])
rc = subprocess.run([PY, "-m", "lite.verifier_check", "--cmd", json.dumps([PY, STUB]), "--kinds", "cli,http"], capture_output=True, text=True, env=env_pp).returncode
rc2 = subprocess.run([PY, "-m", "lite.verifier_check", "--cmd", json.dumps([PY, BAD, "--mode", "alwaysequal"])], capture_output=True, text=True, env=env_pp).returncode
check("verifier_check CLI: exit 0 for the stub, exit 1 for the always-equal verifier", rc == 0 and rc2 == 1, f"rc={rc},{rc2}")
rep = json.loads((d / "cli-eq.json").read_text())
rep["claims_equivalence"] = True
check("schema: a report that claims equivalence is rejected", any("never claim" in e for e in V.validate_report(rep)))
rep = json.loads((d / "cli-eq.json").read_text()); rep["cases"].pop()
check("schema: a report that drops a case (counts/total mismatch) is rejected", bool(V.validate_report(rep)))
check("spec: env VALUES in a SPEC are rejected (names only)", bool(V.validate_spec({"kind": "cli", "command": ["x"], "env": {"A": "b"}})))
ddt = V.qualify(V.default_registry()["verifiers"]["difftest"], "difftest")
check("qualify: built-in difftest adapter is QUALIFIED (sandboxed, cli)", ddt["passed"], json.dumps(ddt["probes"])[:200])

# ---------------------------------------------------------------- 2. gate: qualified verifiers required, multiple must all pass, registry read from main
def mkgate(name, reg_extra=None):
    bare = TMP / f"{name}.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    ctl = TMP / f"{name}-ctl"
    plan = TMP / f"{name}-plan.json"
    plan.write_text(json.dumps({"version": 1, "root": "/src", "units": [{"id": "a", "name": "a-util", "files": ["a.py"], "loc": 10, "deps": [], "risk": [], "playbook": ["python.md"]}]}))
    C.init(ctl, plan=str(plan), remote=str(bare))
    reg = V.default_registry(["stub"])
    reg["verifiers"] = {"stub": STUB_ENTRY, "stub2": STUB_ENTRY}
    reg["rules"] = []
    reg["default_require"] = ["stub", "stub2"] if reg_extra == "both" else ["stub"]
    reg["qualified"] = {"stub": q, "stub2": q}
    (ctl / "conversion").mkdir(exist_ok=True)
    (ctl / V.REGISTRY_PATH).write_text(json.dumps(reg))
    (ctl / "conversion/convert.json").write_text(json.dumps({"target_stack": "python"}))
    C.commit(ctl, "registry", [("Conv", "plan")])
    git(ctl, "push", "-q", "origin", "HEAD:refs/heads/main")
    return bare, ctl

def unit_with(bare, name, reports, thr=1.0, extra=None):
    w = TMP / name
    subprocess.run(["git", "clone", "-q", str(bare), str(w)], check=True, capture_output=True)
    assert C.claim(w, "a", "w1")["won"]
    C.advance(w, "a", "analyzed", claim_text="f", evidence="cmd:x")
    (w / "conversion/units/a/spec").mkdir(exist_ok=True); (w / "conversion/units/a/spec/s.md").write_text("- x [cmd:x]\n")
    C.advance(w, "a", "specified")
    (w / "converted").mkdir(exist_ok=True); (w / "converted/a.py").write_text("x = 1\n")
    C.advance(w, "a", "rewritten")
    for i, (kind, p) in enumerate(reports):
        last = i == len(reports) - 1
        kw = {"unknown": "left", "classified_ok": True, "threshold": 0.7} if (last and thr < 1) else {}
        C.advance(w, "a", "verified" if last else None, report=str(p), kind=kind, push=last, **kw)
    if extra:
        extra(w)
    return w

def vreport(name, bug=False, mutate=None):
    o, r, c = V.probe_files("cli", d, bug)
    p = d / f"{name}.json"
    assert V.run_verifier(STUB_ENTRY, o, r, c, p)["ok"]
    if mutate:
        j = json.loads(p.read_text()); mutate(j); p.write_text(json.dumps(j))
    return p

failed = lambda g: " | ".join(c["check"] for c in g["failed"])
bare, ctl = mkgate("g1")
w = unit_with(bare, "g1-w", [("stub", vreport("ok1"))])
g = G.gate(w, "a", "HEAD", 1.0, "work")
check("gate: report from a QUALIFIED verifier passes", g["ok"], failed(g))
bare, ctl = mkgate("g2")
w = unit_with(bare, "g2-w", [("stub", vreport("tamp", mutate=lambda j: j["tool"].update(sha256="0" * 64)))])
g = G.gate(w, "a", "HEAD", 1.0, "work")
check("gate: report whose tool hash differs from the qualification is REJECTED", not g["ok"] and "at least one qualified verifier report" in failed(g), failed(g)[:140])
bare, ctl = mkgate("g3")
w = unit_with(bare, "g3-w", [("mystery", vreport("my1"))])
g = G.gate(w, "a", "HEAD", 1.0, "work")
check("gate: report from a verifier not in the registry is REJECTED", not g["ok"], failed(g)[:140])
bare, ctl = mkgate("g4")
def selfqualify(w):                                      # the worker edits the registry on its own branch to qualify a bad verifier
    reg = json.loads((w / V.REGISTRY_PATH).read_text()); reg["qualified"]["stub"]["tool"]["sha256"] = "0" * 64
    (w / V.REGISTRY_PATH).write_text(json.dumps(reg)); C.git(w, "add", "-A"); C.git(w, "commit", "-q", "-m", "edit registry")
w = unit_with(bare, "g4-w", [("stub", vreport("tamp2", mutate=lambda j: j["tool"].update(sha256="0" * 64)))], extra=selfqualify)
g = G.gate(w, "a", "HEAD", 1.0, "work")
check("gate: a worker cannot self-qualify (registry is read from main, not the unit branch)", not g["ok"] and "at least one qualified verifier report" in failed(g), failed(g)[:120])
bare, ctl = mkgate("g5", "both")
w = unit_with(bare, "g5-w", [("stub", vreport("one"))])
g = G.gate(w, "a", "HEAD", 1.0, "work")
check("gate: a required second verifier with no report fails the gate", not g["ok"] and "every required verifier has a qualified report" in failed(g), failed(g)[:120])
bare, ctl = mkgate("g6", "both")
w = unit_with(bare, "g6-w", [("stub", vreport("m1")), ("stub2", vreport("m2"))])
g = G.gate(w, "a", "HEAD", 1.0, "work")
check("gate: multiple qualified verifiers, all passing -> accepted", g["ok"], failed(g))
bare, ctl = mkgate("g7", "both")
w = unit_with(bare, "g7-w", [("stub", vreport("n1")), ("stub2", vreport("n2", bug=True))], thr=0.7)
g = G.gate(w, "a", "HEAD", 1.0, "work")
check("gate: with several verifiers ALL must pass (one failing verifier fails the unit)", not g["ok"] and any("reproduced >=" in c["check"] and "stub2" in c["check"] or "reproduced >=" in c["check"] for c in g["failed"]), failed(g)[:140])

# ---------------------------------------------------------------- 3. full end-to-end: plan gate -> approval -> driver -> FINAL-REPORT (one unit blocked by a failing verifier)
src = mksrc("src1")
repo = TMP / "e2e"
s = K.start(str(src), str(repo), "python-3.12", WORKER, verifier=["stub"], parallel=2, registry=REG_STUB, review_cmd=REVIEW, timeout=120, retries=1, log=quiet)
rem = Path(s["remote"])
bran = git(repo, "ls-remote", "--heads", str(rem))
check("start: plan committed on a `plan` branch, nothing on main, stopped at the approval gate", "refs/heads/plan" in bran and "refs/heads/main" not in bran and s["stage"] == "awaiting-approval", bran.replace("\n", " ")[:120])
pm = git(repo, "show", "origin/plan:PLAN.md") if git(repo, "rev-parse", "--verify", "-q", "origin/plan", check=False).returncode == 0 else (repo / "PLAN.md").read_text()
check("PLAN.md lists all 4 units with order, deps, size, verifiers, unknowns, qualification", all(f"u00{i}" in pm for i in (1, 2, 3, 4)) and "est. size" in pm and "QUALIFIED" in pm and "Unknowns" in pm and "verifiers that apply" in pm and "NOT claimed" in pm)
try:
    K.run(repo, log=quiet); check("run before approval is REFUSED", False)
except C.ConvError as e:
    check("run before approval is REFUSED", "not approved" in str(e), str(e)[:80])
cp = subprocess.run([PY, "-m", "lite.convert", "resume", "--repo", str(repo), "--worker-cmd", WORKER], capture_output=True, text=True, env=env_pp)
check("CLI resume before approval exits 1 with REFUSED", cp.returncode == 1 and "REFUSED" in cp.stderr and "plan not approved" in cp.stderr, cp.stderr[-100:])
# forged approval on main without the approval commit trailer
f = TMP / "forge"
subprocess.run(["git", "clone", "-q", str(rem), str(f)], check=True, capture_output=True)
git(f, "checkout", "-q", "-B", "main", "origin/plan")
(f / "conversion/APPROVAL.json").write_text(json.dumps({"approver": "Mallory", "mode": "human", "plan_sha256": C.sha256((f / "conversion/plan.json").read_bytes())}))
C.commit(f, "sneaky", [("Conv", "x")]); git(f, "push", "-q", "origin", "HEAD:refs/heads/main")
try:
    K.require_approval(repo); check("forged APPROVAL.json (no approval commit) is refused", False)
except C.ConvError as e:
    check("forged APPROVAL.json (no approval commit) is refused", "not backed" in str(e), str(e)[:80])
git(f, "push", "-q", "-f", "origin", "origin/plan:refs/heads/main") if False else subprocess.run(["git", "-C", str(rem), "update-ref", "-d", "refs/heads/main"], check=True)
K.approve(repo, "Alice Approver", "human", log=quiet)
al = git(repo, "log", "-1", "--format=%an|%B", "main")
check("approve-plan: approver recorded in a commit (author + trailers), main now carries the plan", al.startswith("Alice Approver|") and "Approver: Alice Approver" in al and "Conv: plan-approved" in al and "Approval-Mode: human" in al, al[:80])
st0 = K.status_text(K.collect(repo))
check("status (git only) before work: approved, 4 units not started", "approved by Alice Approver" in st0 and st0.count("NOT STARTED") == 4, st0[:160])
os.environ["FAKE_BUG_UNITS"] = "u002"
r = K.run(repo, log=quiet)
del os.environ["FAKE_BUG_UNITS"]
fr = git(repo, "show", "origin/main:FINAL-REPORT.md")
check("driver: units u001,u003 reviewed; u002 BLOCKED by the failing verifier; u004 never started", r["driver"]["merged"] == 2, str(r["driver"]))
check("FINAL-REPORT.md lists EVERY unit", all(f"| u00{i} " in fr for i in (1, 2, 3, 4)), "")
check("report: blocked unit with its reason, dependent not started because of it", "## Blocked units\n- **u002**" in fr and "depends on blocked unit(s) ['u002']" in fr, "")
check("report: never marks the blocked/not-started units done", "| u002 " in fr and not any(l.startswith("| u002") and "REVIEWED" in l for l in fr.splitlines()) and not any(l.startswith("| u004") and "REVIEWED" in l for l in fr.splitlines()))
check("report: states equivalence is not claimed, INCOMPLETE overall, per-verifier reproduced counts", "Equivalence is not claimed" in fr and "Overall: INCOMPLETE" in fr and "stub: 6 of 6" in fr)
check("report: what was NOT verified + human attention + automated reviewer flagged", "## What was NOT verified" in fr and "no verification at all" in fr and "## Items needing human attention" in fr and "automated demo reviewer" in fr and "unblock or waive: u002" in fr)
check("report: does not use the word 'equivalent' as a claim", "is equivalent" not in fr and "are equivalent" not in fr)
uh = C.load_state(repo, "u002", "origin/main")
check("failing verifier blocked verification (u002 never reached verified, blocked on main)", uh["status"] == "blocked" and uh["state"] != "verified" and not uh["reports"], f"{uh['state']}/{uh['status']}")
clone = TMP / "e2e-fresh"
subprocess.run(["git", "clone", "-q", str(rem), str(clone)], check=True, capture_output=True)
st1 = K.status_text(K.collect(clone))
check("status from a FRESH clone (git alone) matches", "BLOCKED" in st1 and st1.count("REVIEWED") >= 2 and "NOT STARTED" in st1 and "stub: 6 of 6" in st1, st1[:200])
cp = subprocess.run([PY, "-m", "lite.convert", "status", "--repo", str(clone)], capture_output=True, text=True, env=env_pp)
check("CLI status works", cp.returncode == 0 and "u002" in cp.stdout, cp.stderr[-80:])
rb = C.rebuild(clone, str(TMP / "l.db"), "origin/main", True, True)
check("audit: conv_rebuild of the result is clean (derived ledger matches git)", rb["ok"], str(rb["problems"][:2]))

# ---------------------------------------------------------------- 4. unqualified verifier stops the plan; custom registry accepted
src = mksrc("src2")
regbad = mkregistry("bad", {"stub": STUB_ENTRY, "cheat": {"cmd": ["{python}", BAD, "--mode", "alwaysequal"], "kinds": ["cli"], "stacks": ["*"]}}, ["cheat"])
repo2 = TMP / "e2e-bad"
s = K.start(str(src), str(repo2), "python-3.12", WORKER, registry=regbad, log=quiet)
pm = (repo2 / "PLAN.md").read_text()
check("start: a verifier that fails qualification is shown as NOT QUALIFIED in PLAN.md", "NOT QUALIFIED" in pm and "seeded bug NOT detected" in pm)
try:
    K.approve(repo2, "Alice", "human", log=quiet); check("approve-plan refused while a required verifier is not qualified", False)
except C.ConvError as e:
    check("approve-plan refused while a required verifier is not qualified", "not qualified" in str(e), str(e)[:90])
try:
    K.approve(repo2, "  ", "human", log=quiet); check("approve-plan refused without a named approver", False)
except C.ConvError as e:
    check("approve-plan refused without a named approver", True)

# ---------------------------------------------------------------- 5. auto-approve is recorded as such; resume after kill -9 of the whole run
src = mksrc("src3")
pid = TMP / "pid"
env = {**env_pp, "FAKE_MODE": "slow:90", "FAKE_PIDFILE": str(pid)}
repo3 = TMP / "e2e-kill"
cmd = [PY, "-m", "lite.convert", "start", "--source", str(src), "--repo", str(repo3), "--target-stack", "python-3.12", "--worker-cmd", WORKER, "--registry", REG_STUB, "--verifier", "stub", "--auto-approve", "--review-cmd", REVIEW, "--timeout", "120", "--parallel", "1"]
p = subprocess.Popen(cmd, env=env, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
t0 = time.time()
while not pid.exists() and time.time() - t0 < 60:
    time.sleep(0.2)
time.sleep(1)
check("kill test: first run reached a worker (analyzed pushed)", pid.exists())
os.killpg(p.pid, signal.SIGKILL); p.wait()
try:
    os.kill(int(pid.read_text()), signal.SIGKILL)
except (ProcessLookupError, ValueError):
    pass
midst = K.collect(repo3)
check("kill test: after kill -9 git alone says u001 is IN PROGRESS (claimed) and nothing else started", midst["units"][0]["status"].startswith("IN PROGRESS") and sum(r["status"] == "NOT STARTED" for r in midst["units"]) == 3, [r["status"] for r in midst["units"]].__str__()[:120])
ap = K.read_approval(repo3, "origin/main")
check("auto-approve is recorded as 'auto-approve (tests/demos only)'", ap and "tests/demos only" in ap["mode"], str(ap)[:80])
pid.unlink()
cp = subprocess.run([PY, "-m", "lite.convert", "resume", "--repo", str(repo3)], capture_output=True, text=True, env={**env_pp, "FAKE_MODE": "ok"}, timeout=300)
fr3 = git(repo3, "show", "origin/main:FINAL-REPORT.md")
nan = git(repo3, "log", "origin/main", "--format=%B").count("State: analyzed")
check("resume after kill: all 4 units reviewed (from the repo alone, worker-cmd read from the plan)", cp.returncode == 0 and "ALL 4 UNITS REACHED" in fr3, (cp.stderr[-200:] if cp.returncode else ""))
check("resume after kill: exactly one `analyzed` commit per unit (no redo)", nan == 4, f"{nan}")
check("final report records auto-approval and the automated reviewer", "auto-approve" in fr3 and "automated demo reviewer" in fr3 and "Equivalence is not claimed" in fr3)
check("resume with no-op rerun is idempotent (report unchanged)", K.write_final_report(repo3, log=quiet)["written"] is False)

shutil.rmtree(TMP, ignore_errors=True)
print(f"{'FAIL' if bad else 'OK'}: {bad} failure(s)")
sys.exit(1 if bad else 0)
