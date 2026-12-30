"""Git-primary conversion workflow tests. LOCAL temp git repos + a LOCAL bare remote only: no network, no GitHub. Secret-shaped values are generated at run time.
Run: python tests/test_conv.py   (PASS/FAIL lines; exit 1 on any FAIL)"""
import json, os, secrets, shutil, signal, subprocess, sys, tempfile, threading, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp(prefix="lite-conv-home-"))
os.environ["CONV_NO_NETWORK"] = "1"
os.environ.pop("CONV_ALLOWED_GITHUB_REPO", None)
from lite import convrepo as C, convgate as G, convdriver as D
from lite.convrepo import git

PY = sys.executable
T = ROOT / "tests"
bad = 0
def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}")

TMP = Path(tempfile.mkdtemp(prefix="conv-test-"))
PLAN = {"version": 1, "root": "/src", "units": [
    {"id": "a", "name": "a-util", "files": ["util/a.py"], "loc": 40, "deps": [], "risk": [], "playbook": ["python.md"]},
    {"id": "b", "name": "b-calc", "files": ["calc/b.py"], "loc": 60, "deps": ["a"], "risk": ["money"], "playbook": ["python.md"]},
    {"id": "c", "name": "c-io", "files": ["io/c.py"], "loc": 30, "deps": ["a"], "risk": [], "playbook": ["python.md"]},
    {"id": "d", "name": "d-main", "files": ["main.py"], "loc": 20, "deps": ["b", "c"], "risk": [], "playbook": ["python.md"]}]}


def mkrepo(name, plan=PLAN):
    """-> (bare remote path, control clone path) with the plan committed and pushed"""
    bare = TMP / f"{name}.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    ctl = TMP / f"{name}-ctl"
    pf = TMP / f"{name}-plan.json"
    pf.write_text(json.dumps(plan))
    d = C.init(ctl, plan=str(pf), remote=str(bare))
    return bare, ctl


def clone(bare, name):
    p = TMP / name
    subprocess.run(["git", "clone", "-q", str(bare), str(p)], check=True, capture_output=True)
    return p


def mkreport(path, rep=3, tot=3):
    Path(path).write_text(json.dumps({"reproduced": rep, "total": tot, "counts": {"EXACT": rep, "NORMALISED_EQUAL": 0, "DIVERGENT": tot - rep, "UNRESOLVED": 0},
                                      "divergence_classes": {"stdout_numeric_value": tot - rep} if tot > rep else {}, "not_covered": ["nothing real was run"]}))
    return str(path)


def walk(c, uid, upto="verified", rep=3, tot=3, owner="worker-1"):
    """claim + advance a unit in clone c with the library API (as a worker would via the CLI)"""
    r = C.claim(c, uid, owner)
    assert r["won"], r
    C.advance(c, uid, "analyzed", claim_text="fact", evidence="cmd:x")
    (c / f"conversion/units/{uid}/spec").mkdir(exist_ok=True)
    (c / f"conversion/units/{uid}/spec/spec.md").write_text("- x [cmd:x]\n")
    C.advance(c, uid, "specified")
    (c / "converted").mkdir(exist_ok=True)
    (c / "converted" / f"{uid}.py").write_text("x = 1\n")
    C.advance(c, uid, "rewritten")
    if upto == "rewritten":
        return
    extra = {"unknown": "one case left", "classified_ok": True, "threshold": 0.7} if rep < tot else {}
    C.advance(c, uid, "verified", report=mkreport(TMP / f"{uid}-{owner}-rep.json", rep, tot), push=True, **extra)


def review(c, uid, who="Pat Reviewer"):
    C.advance(c, uid, "reviewed", reviewer=who, check="all", push=True)


def failed(res):
    return {x["check"] for x in res["failed"]}


# ---------------------------------------------------------------- 1. claim race
bare, ctl = mkrepo("race")
wins = []
for uid in "abcd"[:1] * 1:
    pass
for rnd, uid in enumerate(["a"]):
    c1, c2 = clone(bare, f"race-c1-{rnd}"), clone(bare, f"race-c2-{rnd}")
    bar = threading.Barrier(2)
    out = {}
    def go(c, who):
        bar.wait()
        out[who] = C.claim(c, uid, who)
    ts = [threading.Thread(target=go, args=(c1, "drv-1")), threading.Thread(target=go, args=(c2, "drv-2"))]
    [t.start() for t in ts]; [t.join() for t in ts]
    won = [w for w, r in out.items() if r["won"]]
    check("claim race: exactly one of two drivers wins", len(won) == 1, f"{out}")
    heads = C.remote_claims(ctl)
    check("claim race: remote has exactly one unit/a branch", list(heads) == ["a"])
    loser = c2 if won == ["drv-1"] else c1
    check("claim race: loser left with a clean checkout, no local unit branch", "unit/a" not in git(loser, "branch", "--list", "unit/a") and not git(loser, "status", "--porcelain"))
    r3 = C.claim(clone(bare, "race-c3"), "a", "drv-3")
    check("claim race: a third claim of a claimed unit is refused", not r3["won"] and "claimed by" in r3["why"], r3.get("why"))
# stale takeover
time.sleep(1.2)
c4 = clone(bare, "race-c4")
r4 = C.claim(c4, "a", "drv-4", ttl=1)
check("stale claim (tip older than ttl) is taken over", r4["won"] and r4["resumed"] == "stale-takeover", str(r4))
check("conv_next hides a fresh claim and offers none while a is claimed", [n["unit"] for n in C.next_units(ctl, "someone-else")] == [])

# ---------------------------------------------------------------- 2. next + dependency ordering (library level)
bare, ctl = mkrepo("order")
check("conv_next: leaves first, only 'a' eligible at start", [n["unit"] for n in C.next_units(ctl)] == ["a"])
w = clone(bare, "order-w")
walk(w, "a")
check("conv_next: a verified-but-unmerged unit does not release dependents", C.next_units(ctl) == [])
review(w, "a")
check("conv_next: reviewed-but-unmerged still not merged", C.next_units(ctl) == [])
C.merge_local(w, "a")
nx = C.next_units(ctl)
check("conv_next: after a is merged, b and c are eligible, d is not", [n["unit"] for n in nx] == ["b", "c"], str([n["unit"] for n in nx]))
check("claim refuses a unit whose deps are not merged", not C.claim(clone(bare, "order-w2"), "d", "w2")["won"])

# ---------------------------------------------------------------- 3. gate
bare, ctl = mkrepo("gate")
w = clone(bare, "gate-w")
walk(w, "a", "rewritten")
g = G.gate(w, "a", "HEAD", 1.0, "work")
check("gate: missing difftest report fails", not g["ok"] and "difftest report exists" in failed(g), str(failed(g)))
try:
    C.advance(w, "a", "verified")
    check("advance: verified without report refused", False)
except C.ConvError as e:
    check("advance: verified without report refused", "report" in str(e))
C.advance(w, "a", "verified", report=mkreport(TMP / "g-rep.json"), push=True)
g = G.gate(w, "a", "HEAD", 1.0, "work")
check("gate work stage: verified unit with report passes", g["ok"], str(failed(g)))
g = G.gate(w, "a", "HEAD", 1.0, "merge")
check("gate merge stage: missing reviewer / not reviewed fails", not g["ok"] and "named reviewer recorded" in failed(g), str(failed(g)))
# tampered report
rp = w / [r for r in C.load_state(w, "a")["reports"]][0]["path"]
orig = rp.read_text()
rp.write_text(orig.replace('"reproduced": 3', '"reproduced": 3 ').replace("nothing real was run", "tampered"))
C.git(w, "add", "-A"); C.git(w, "commit", "-q", "-m", "tweak report")
g = G.gate(w, "a", "HEAD", 1.0, "work")
check("gate: tampered report (hash mismatch) fails", not g["ok"] and any("report hash" in f for f in failed(g)), str(sorted(failed(g))))
C.git(w, "reset", "-q", "--hard", "HEAD~1")
# secret generated at run time
tok = secrets.token_hex(16)
(w / "converted" / "leak.py").write_text(f'API_TOKEN = "{tok}"\n')
C.git(w, "add", "-A"); C.git(w, "commit", "-q", "-m", "add leak")
g = G.gate(w, "a", "HEAD", 1.0, "work")
check("gate: secret-shaped value in a changed file fails", not g["ok"] and "no secret-shaped values in changed files" in failed(g), str(failed(g)))
check("gate: the secret value is never echoed in the result", tok not in json.dumps(g))
C.git(w, "reset", "-q", "--hard", "HEAD~1")
# self review fails, other reviewer passes
C.advance(w, "a", "reviewed", reviewer="worker-1", check="all")
g = G.gate(w, "a", "HEAD", 1.0, "merge")
check("gate: reviewer == author of the rewrite fails", not g["ok"] and "reviewer differs from the author of the rewrite" in failed(g), str(failed(g)))
C.git(w, "reset", "-q", "--hard", "HEAD~1")
C.advance(w, "a", "reviewed", reviewer="Pat Reviewer")
g = G.gate(w, "a", "HEAD", 1.0, "merge")
check("gate: incomplete review checklist fails", not g["ok"] and "review checklist complete" in failed(g), str(failed(g)))
C.git(w, "reset", "-q", "--hard", "HEAD~1")
C.advance(w, "a", "reviewed", reviewer="Pat Reviewer", check="all", push=True)
g = G.gate(w, "a", "HEAD", 1.0, "merge")
check("gate: complete, independent review passes (all checks)", g["ok"], str(failed(g)))
# low ratio
C.merge_local(w, "a")
w2 = clone(bare, "gate-w2")
walk(w2, "b", rep=3, tot=4)
g = G.gate(w2, "b", "HEAD", 1.0, "work")
check("gate: reproduced 3 of 4 below threshold 1.0 fails", not g["ok"] and any("reproduced >=" in f for f in failed(g)), str(failed(g)))
g = G.gate(w2, "b", "HEAD", 0.7, "work")
check("gate: 3 of 4 with threshold 0.7 and unknown listed passes", g["ok"], str(failed(g)))
# dependency not merged
bare2, ctl2 = mkrepo("gate2")
wa = clone(bare2, "g2-a")
walk(wa, "a")
review(wa, "a")                                  # a NOT merged into main
# force-claim b around the dependency check, to prove the gate catches it independently
wb = clone(bare2, "g2-b")
git(wb, "config", "user.name", "w-b")
git(wb, "checkout", "-q", "-b", "unit/b", "origin/main")
check("gate: unit whose dependency is unmerged fails the deps check", not G.gate(wb, "b", "HEAD", 1.0, "work")["ok"] and "declared dependencies merged into main" in failed(G.gate(wb, "b", "HEAD", 1.0, "work")))

# ---------------------------------------------------------------- 4. rebuild-from-git + hand edits
bare, ctl = mkrepo("rb")
w = clone(bare, "rb-w")
walk(w, "a"); review(w, "a"); C.merge_local(w, "a")
git(ctl, "pull", "-q", "origin", "main")
walk(clone(bare, "rb-w2"), "b")
db = TMP / "rebuilt.db"
r = C.rebuild(ctl, db)
check("rebuild: clean repo rebuilds, no problems", r["ok"] and not r["problems"], str(r["problems"]))
check("rebuild: ledger states match git (a reviewed, b verified from its branch, c/d discovered)", r["per_state"] == {"reviewed": 1, "verified": 1, "discovered": 2}, str(r["per_state"]))
from lite.ledger import Ledger
L = Ledger(str(db))
check("rebuild: ledger chain verifies and holds the claims/reports", L.verify_chain()[0] and len(L.reports("a")) == 1 and L.status()["claims"] == 2)
# (1) uncommitted edit
sp = ctl / "conversion/units/c/state.json"
st = json.loads(sp.read_text()); st["state"] = "approved"; sp.write_text(json.dumps(st, indent=1))
r = C.rebuild(ctl, TMP / "rb1.db")
check("rebuild: uncommitted hand edit is detected", not r["ok"] and any("uncommitted" in p for p in r["problems"]), str(r["problems"][:2]))
git(ctl, "checkout", "--", ".")
# (2) committed hand edit without trailers
st = json.loads(sp.read_text()); st["state"] = "specified"; sp.write_text(json.dumps(st, indent=1))
git(ctl, "add", "-A"); git(ctl, "commit", "-q", "-m", "fix up c")
r = C.rebuild(ctl, TMP / "rb2.db")
check("rebuild: committed edit without Unit/State trailers is detected", not r["ok"] and any("without a `Unit: c` trailer" in p for p in r["problems"]), str(r["problems"][:2]))
git(ctl, "reset", "-q", "--hard", "HEAD~1")
# (3) forged trailers + skipped states
st = json.loads(sp.read_text()); st["state"] = "approved"; st["history"].append({"state": "approved", "ts": "2026-01-01T00:00:00Z", "reviewer": "Mallory"}); sp.write_text(json.dumps(st, indent=1))
git(ctl, "add", "-A"); git(ctl, "commit", "-q", "-m", "conv(c): approved\n\nUnit: c\nState: approved")
r = C.rebuild(ctl, TMP / "rb3.db")
check("rebuild: forged trailer + skipped states is detected (ledger rules)", not r["ok"] and any("refused by ledger rules" in p or "history does not record" in p for p in r["problems"]), str(r["problems"][:2]))
git(ctl, "reset", "-q", "--hard", "HEAD~1")
# (4) report tampered after the fact in history of a branch-less main edit
rpath = next((ctl / "conversion/units/a/reports").glob("*.json"))
rpath.write_text(rpath.read_text() + " ")
git(ctl, "add", "-A"); git(ctl, "commit", "-q", "-m", "reformat report")
r = C.rebuild(ctl, TMP / "rb4.db")
check("rebuild: a report file changed after its transition (hash mismatch) is detected", not r["ok"] and any("hash mismatch" in p for p in r["problems"]), str(r["problems"][:2]))
git(ctl, "reset", "-q", "--hard", "HEAD~1")
r = C.rebuild(ctl, TMP / "rb5.db")
check("rebuild: clean again after undoing the edits", r["ok"], str(r["problems"]))

# ---------------------------------------------------------------- 5. PR packet dry run
bare, ctl = mkrepo("pr")
w = clone(bare, "pr-w")
walk(w, "a", rep=3, tot=4)
out = TMP / "pr-a.md"
res = G.pr(w, "a", "HEAD", out)
body = out.read_text()
for needle, label in [("3 of 4 recorded behaviours reproduced", "N of M"), ("Equivalence is NOT claimed", "not-claimed statement"), ("divergences left: stdout_numeric_value x1", "divergences left"),
                      ("one case left", "open unknowns"), ("Risk tags", "risk tags"), ("Review checklist", "checklist"), ("spec: `conversion/units/a/spec/spec.md`", "spec link"), ("[cmd:x]", "evidence ids")]:
    check(f"pr dry run: body has {label}", needle in body)
check("pr dry run: nothing created, file written", not res["created"] and res["dry_run"] and out.exists())
try:
    G.pr(w, "a", "HEAD", out, create=True, github_repo="owner/name")
    check("pr create refused without the operator allow-list env", False)
except C.ConvError as e:
    check("pr create refused without the operator allow-list env", "CONV_ALLOWED_GITHUB_REPO" in str(e))
os.environ["CONV_ALLOWED_GITHUB_REPO"] = "other/repo"
try:
    G.pr(w, "a", "HEAD", out, create=True, github_repo="owner/name")
    check("pr create refused for a repo the operator did not name", False)
except C.ConvError:
    check("pr create refused for a repo the operator did not name", True)
os.environ.pop("CONV_ALLOWED_GITHUB_REPO")
bf = G.brief(w, "a", TMP / "brief-a.md")
bt = (TMP / "brief-a.md").read_text()
check("brief: playbook, files, deps, commands, transition how-to", all(x in bt for x in ("loop.md", "util/a.py", "conv_advance", "difftest --op replay", "verified")), f"{bf['chars']} chars")

# ---------------------------------------------------------------- 6. driver: ordering, parallel, gate failure -> blocked, resume after kill
WORKER = f"{PY} {T / 'fake_worker.py'} {{unit}} {{brief}} {{repo}}"
REVIEW = f"{PY} {T / 'fake_reviewer.py'} {{unit}} {{repo}}"
quiet = lambda s: None
os.environ["FAKE_MODE"] = "ok"
bare, ctl = mkrepo("drv")
r = D.driver(bare, WORKER, TMP / "drv-work", owner="drv-A", parallel=2, merge="local", review_cmd=REVIEW, timeout=120, log=quiet)
order = [x["unit"] for x in r["results"]]
check("driver: all 4 units merged, dependency order respected (a first, d last)", r["merged"] == 4 and order[0] == "a" and order[-1] == "d" and set(order[1:3]) == {"b", "c"}, f"{order} merged={r['merged']}")
git(ctl, "pull", "-q", "origin", "main")
rb = C.rebuild(ctl, TMP / "drv.db")
check("driver result is audit-clean in git (rebuild ok, all reviewed)", rb["ok"] and rb["per_state"] == {"reviewed": 4}, str(rb["problems"][:3]))
log = git(ctl, "log", "--format=%an|%s", "--no-merges", "--", "conversion/units/d/state.json").splitlines()
check("git log is the audit trail: d has analyzed..verified by the worker and reviewed by the reviewer", log[0].startswith("Pat Reviewer|conv(d): reviewed") and any("conv(d): verified" in l for l in log), str(log[:3]))
print(r["table"])
gd = G.gate(ctl, "d", "origin/main", 1.0, "merge")
check("CI gate on the merged unit still passes at main", gd["ok"], str(failed(gd)))

# gate failure -> retries -> blocked, dependents never started
os.environ["FAKE_MODE"] = "noreport"
bare, ctl = mkrepo("blk")
r = D.driver(bare, WORKER, TMP / "blk-work", owner="drv-B", retries=1, merge="local", review_cmd=REVIEW, timeout=120, log=quiet)
git(ctl, "pull", "-q", "origin", "main")
sa = C.load_state(ctl, "a")
check("driver: worker that never produces a report -> retried, then unit blocked on main", [x["outcome"] for x in r["results"]] == ["blocked"] and r["results"][0]["attempts"] == 2 and sa["status"] == "blocked", str(r["results"]))
check("driver: blocked unit's claim released, dependents not started", C.remote_claims(ctl) == {} and r["units_started"] == 1)
check("driver: blocked state is a commit with State: blocked trailer", "State: blocked" in git(ctl, "log", "-1", "--format=%B", "--", "conversion/units/a/state.json"))
os.environ["FAKE_MODE"] = "secret"
bare, ctl = mkrepo("sec")
r = D.driver(bare, WORKER, TMP / "sec-work", owner="drv-S", retries=0, max_units=1, timeout=120, log=quiet)
check("driver: worker leaking a run-time secret is caught by the gate and blocked", r["results"][0]["outcome"] == "blocked" and "secret" in r["results"][0]["note"], str(r["results"]))

# max-units + partial (3 of 4, threshold 0.7)
os.environ["FAKE_MODE"] = "partial"
bare, ctl = mkrepo("mx")
r = D.driver(bare, WORKER, TMP / "mx-work", owner="drv-M", max_units=1, threshold=0.7, timeout=120, log=quiet)
check("driver: max_units=1 stops after one unit; partial report accepted at threshold 0.7 with unknown", r["units_started"] == 1 and r["results"][0]["outcome"].startswith("verified"), str(r["results"]))

# resume after crash: kill the driver AND its worker mid-unit, restart with the same owner
os.environ["FAKE_MODE"] = "slow:120"
os.environ["FAKE_PIDFILE"] = str(TMP / "slow.pid")
bare, ctl = mkrepo("res")
code = ("import sys; sys.path.insert(0, %r); from lite import convdriver as D; D.driver(%r, %r, %r, owner='drv-R', merge='local', review_cmd=%r, timeout=300, log=lambda s: None)"
        % (str(ROOT), str(bare), WORKER, str(TMP / "res-work"), REVIEW))
p = subprocess.Popen([PY, "-c", code], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(100):
    if (TMP / "slow.pid").exists() and (TMP / "slow.pid").read_text().strip() and "a" in C.remote_claims(ctl):
        break
    time.sleep(0.2)
time.sleep(0.5)
os.killpg(p.pid, signal.SIGKILL)
try:
    os.kill(int((TMP / "slow.pid").read_text()), signal.SIGKILL)
except Exception:
    pass
p.wait()
check("crash: claim survives on the remote (branch unit/a, state analyzed pushed)", "a" in C.remote_claims(ctl))
os.environ["FAKE_MODE"] = "ok"
shutil.rmtree(TMP / "res-work")                       # a crash can lose the whole workdir: state is re-read from the repo only
r = D.driver(bare, WORKER, TMP / "res-work2", owner="drv-R", merge="local", review_cmd=REVIEW, timeout=120, log=quiet)
git(ctl, "pull", "-q", "origin", "main")
nan = len([l for l in git(ctl, "log", "--no-merges", "--format=%B", "--", "conversion/units/a/state.json").splitlines() if l == "State: analyzed"])
check("resume: restarted driver (same owner) resumes its claim and finishes all units", r["merged"] == 4 and nan == 1, f"merged={r['merged']} analyzed-commits={nan}")
check("resume: rebuilt ledger is clean after crash+resume", C.rebuild(ctl, TMP / "res.db")["ok"])
# a different owner can not take a fresh claim, but takes over a stale one
os.environ["FAKE_MODE"] = "ok"

# ---------------------------------------------------------------- 7. CI workflow template + CLI smoke
wf = ROOT / "deploy/ci/conv-gate.yml"
check("CI workflow template exists under deploy/ci/ and is not an active .github file", wf.exists() and "convgate" in wf.read_text() and not (ROOT / ".github").exists())
r = subprocess.run([PY, "-m", "lite.convgate", "--repo", str(w), "--unit", "a", "--stage", "work", "--threshold", "0.7"], capture_output=True, text=True, cwd=ROOT)
check("python -m lite.convgate exits 0 on a passing unit and prints checks", r.returncode == 0 and "GATE PASS" in r.stdout, r.stderr[-200:])
r = subprocess.run([PY, "-m", "lite.convgate", "--repo", str(w), "--unit", "a", "--stage", "merge"], capture_output=True, text=True, cwd=ROOT)
check("python -m lite.convgate exits 1 on a failing unit", r.returncode == 1 and "GATE FAIL" in r.stdout)
r = subprocess.run([PY, "-m", "lite", "conv_next", "--repo", str(ctl), "--brief", "true"], capture_output=True, text=True, cwd=ROOT)
check("CLI: lite conv_next runs through the registry", r.returncode == 0 and '"next"' in r.stdout, r.stdout[:200])

shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if bad else 0)
