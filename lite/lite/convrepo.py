"""convrepo: git-primary conversion state. Commits, branches and PRs are the source of truth; the SQLite ledger is a derived, rebuildable cache.
Layout in the target conversion repo (all committed):
  conversion/plan.json                         unit_planner output
  conversion/units/<id>/state.json             state, deps, risk, evidence refs, unknowns, report refs (+sha256), reviewer, checklist, history
  conversion/units/<id>/spec/ reports/ claim.json   spec + difftest reports travel in the same commit as the transition
Every state transition is ONE commit with trailers `Unit:`, `State:`, `Report:` (and `Reviewer:`), so `git log` is the audit trail.
A unit is claimed by atomically creating the remote branch `unit/<id>` (push with an expect-absent lease). Stale claims (tip commit older than the ttl) can be taken over.
`conv_rebuild` rebuilds the ledger from the repo and checks every state.json commit against the log (hand edits are reported).
Equivalence is never claimed anywhere: reports say N of M recorded behaviours reproduced."""
from __future__ import annotations
import hashlib, json, os, re, shutil, socket, subprocess, tempfile, time
from collections import Counter
from pathlib import Path
from .common import make_evidence, ToolError, path_allowed
from .ledger import Ledger, LedgerError, STATES

CHECKLIST = ["spec_evidence_linked", "divergences_reviewed", "unknowns_reviewed", "risk_tags_reviewed", "no_secrets_in_diff", "equivalence_not_claimed_ack"]
MERGED_STATES = ("reviewed", "approved")        # a unit is "merged" when main holds it in one of these (or waived)
TRAILER_RX = re.compile(r"^(Unit|State|Report|Reviewer|Claim|Conv): ?(.*)$")
_IDENT = {}


def _b(v):
    return str(v).lower() in ("1", "true", "yes", "on")


class ConvError(Exception):
    pass


# ---------------------------------------------------------------- git plumbing
def git(repo, *a, check=True, env=None, text=True, input=None):
    e = {**os.environ, "GIT_TERMINAL_PROMPT": "0", **(env or {})}
    pre = []
    key = str(repo)
    if key not in _IDENT:
        r = subprocess.run(["git", "-C", key, "config", "user.name"], capture_output=True, text=True)
        _IDENT[key] = bool(r.stdout.strip()) or "GIT_AUTHOR_NAME" in os.environ
    if not _IDENT[key]:
        pre = ["-c", "user.name=conv", "-c", "user.email=conv@localhost"]
    r = subprocess.run(["git", "-C", key, *pre, *a], capture_output=True, text=text, env=e, input=input)
    if check and r.returncode:
        raise ConvError(f"git {' '.join(a[:3])} failed: {(r.stderr if text else r.stderr.decode(errors='replace')).strip()[:300]}")
    return r if not check else (r.stdout.strip() if text else r.stdout)


def show(repo, ref, path):
    r = subprocess.run(["git", "-C", str(repo), "show", f"{ref}:{path}"], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def has_remote(repo, remote="origin"):
    return remote in git(repo, "remote").split()


def fetch(repo, remote="origin"):
    if has_remote(repo, remote):
        git(repo, "fetch", "--prune", "--quiet", remote, f"+refs/heads/*:refs/remotes/{remote}/*")


def base_ref(repo, main="main", remote="origin", do_fetch=True):
    if has_remote(repo, remote):
        if do_fetch:
            fetch(repo, remote)
        return f"{remote}/{main}"
    return main


def _slug(s):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", str(s)).strip("-") or "x"


def ucfg_dir(uid):
    return f"conversion/units/{uid}"


def _jdump(d):
    return json.dumps(d, indent=1, sort_keys=True) + "\n"


def load_plan(repo, ref=None):
    raw = show(repo, ref, "conversion/plan.json") if ref else (Path(repo) / "conversion/plan.json").read_bytes()
    if raw is None:
        raise ConvError(f"conversion/plan.json not found at {ref}")
    return json.loads(raw)


def load_state(repo, uid, ref=None):
    p = f"{ucfg_dir(uid)}/state.json"
    if ref:
        raw = show(repo, ref, p)
    else:
        f = Path(repo) / p
        raw = f.read_bytes() if f.exists() else None
    return json.loads(raw) if raw else None


def commit(repo, subject, trailers, author=None, paths=None, allow_empty=False):
    git(repo, "add", "-A", *(paths or []))
    msg = subject + "\n\n" + "\n".join(f"{k}: {v}" for k, v in trailers if v not in (None, ""))
    env = {}
    if author:
        env = {"GIT_AUTHOR_NAME": author, "GIT_AUTHOR_EMAIL": _slug(author).lower() + "@conv.local"}
    git(repo, "commit", "-q", "-m", msg, *(["--allow-empty"] if allow_empty else []), env=env)
    return git(repo, "rev-parse", "HEAD")


def parse_trailers(msg):
    out = {}
    for l in msg.splitlines():
        m = TRAILER_RX.match(l.strip())
        if m:
            out.setdefault(m.group(1), []).append(m.group(2).strip())
    return out


def unit_commits(repo, ref, uid):
    """Commits touching the unit's state.json, oldest first: [(sha, author, trailers)]"""
    r = git(repo, "log", "--reverse", "--topo-order", "--no-merges", "--format=%H%x1f%an%x1f%B%x1e", ref, "--", f"{ucfg_dir(uid)}/state.json")
    res = []
    for rec in r.split("\x1e"):
        rec = rec.strip("\n")
        if not rec.strip():
            continue
        sha, an, body = rec.split("\x1f", 2)
        res.append((sha.strip(), an, parse_trailers(body)))
    return res


# ---------------------------------------------------------------- ledger replay (single source of the preconditions)
def replay_into(L, st, read_blob):
    """Replay one unit's state.json into a Ledger (the preconditions are the Ledger's own). Returns a list of problems (empty = consistent)."""
    uid, errs = st["id"], []
    try:
        L.add_unit(uid, st.get("risk", []), {"files": st.get("files", []), "deps": st.get("deps", []), "playbook": st.get("playbook")})
        for e in st.get("evidence", []):
            L.add_claim(uid, e["text"], e["evidence"], e.get("confidence", "medium"))
        for u in st.get("unknowns", []):
            i = L.add_unknown(uid, u["text"])
            if u.get("status") == "resolved":
                L.resolve_unknown(i, u.get("resolution") or "resolved")
        for r in st.get("reports", []):
            blob = read_blob(r["path"])
            if blob is None:
                errs.append(f"report file missing: {r['path']}")
                continue
            if sha256(blob) != r["sha256"]:
                errs.append(f"report hash mismatch: {r['path']} (recorded {r['sha256'][:12]}, file {sha256(blob)[:12]})")
            with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as t:
                t.write(blob)
            try:
                L.attach_report(uid, t.name, r.get("kind", "replay"))
            finally:
                os.unlink(t.name)
        hist = st.get("history", [])
        if not hist or hist[0].get("state") != "discovered":
            errs.append("history must start at discovered")
        for h in hist[1:]:
            if "state" in h:
                try:
                    L.advance(uid, h["state"], h.get("reviewer"), float(h.get("threshold", 1.0)), bool(h.get("classified_ok")), h.get("note", ""))
                except LedgerError as e:
                    errs.append(f"{uid}: transition to {h['state']} refused by ledger rules: {e}")
                    break
        if hist and hist[-1].get("state") and st["state"] != hist[-1]["state"] and not errs:
            errs.append(f"state {st['state']} != last history state {hist[-1]['state']}")
        if st.get("status") in ("blocked", "waived"):
            L.set_status(uid, st["status"], st.get("status_reason") or "see history", st.get("waived_by") or st.get("status_by") or "operator")
    except LedgerError as e:
        errs.append(f"{uid}: {e}")
    return errs


def _wt_reader(repo):
    return lambda p: (Path(repo) / p).read_bytes() if (Path(repo) / p).exists() else None


def _ref_reader(repo, ref):
    return lambda p: show(repo, ref, p)


def new_state(u):
    return {"id": u["id"], "name": u.get("name", u["id"]), "state": "discovered", "status": "active", "status_reason": None, "deps": u.get("deps", []), "risk": sorted(u.get("risk", [])),
            "files": u.get("files", []), "playbook": (u.get("playbook") or [None])[0] if isinstance(u.get("playbook"), list) else u.get("playbook"), "loc": u.get("loc"),
            "evidence": [], "unknowns": [], "reports": [], "reviewer": None, "checklist": {k: False for k in CHECKLIST},
            "history": [{"state": "discovered", "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "by": "planner"}]}


# ---------------------------------------------------------------- init
def init(repo, plan=None, src=None, max_unit_lines=500, remote=None, main="main"):
    repo = Path(repo)
    if not (repo / ".git").exists():
        repo.mkdir(parents=True, exist_ok=True)
        git(repo, "init", "-q", "-b", main)
    if remote and not has_remote(repo):
        git(repo, "remote", "add", "origin", str(remote))
    if (repo / "conversion/plan.json").exists():
        raise ConvError("conversion/plan.json already exists")
    if src:
        from .planner import unit_planner
        out = repo / "conversion/plan.json"
        unit_planner(str(src), max_unit_lines=int(max_unit_lines), out=str(out))
    elif plan:
        (repo / "conversion").mkdir(exist_ok=True)
        shutil.copy(plan, repo / "conversion/plan.json")
    else:
        raise ConvError("give plan=<plan.json> or src=<source dir>")
    pl = json.loads((repo / "conversion/plan.json").read_text())
    ids = [u["id"] for u in pl["units"]]
    for u in pl["units"]:
        d = repo / ucfg_dir(u["id"])
        d.mkdir(parents=True, exist_ok=True)
        (d / "state.json").write_text(_jdump(new_state(u)))
    sha = commit(repo, f"conv: init plan ({len(ids)} units)", [("Conv", "init"), *[("Unit", i) for i in ids], ("State", "discovered")])
    pushed = False
    if has_remote(repo):
        git(repo, "push", "-q", "origin", f"HEAD:refs/heads/{main}")
        pushed = True
    return {"units": len(ids), "commit": sha, "pushed": pushed}


# ---------------------------------------------------------------- transitions
def _current_unit_branch(repo):
    return git(repo, "rev-parse", "--abbrev-ref", "HEAD")


def advance(repo, uid, to=None, reviewer=None, report=None, kind="replay", threshold=1.0, classified_ok=False, claim_text=None, evidence=None, unknown=None, resolve_unknown=None,
            check=None, note="", push=False, status=None, reason=None, by=None):
    """Apply changes to the unit's state.json and commit them (ONE commit). A transition (`to`) is validated by replaying the unit through the Ledger rules first."""
    repo = Path(repo)
    br = _current_unit_branch(repo)
    if br != f"unit/{uid}":
        raise ConvError(f"working branch is {br!r}; transitions are committed on unit/{uid} (claim the unit first)")
    st = load_state(repo, uid)
    if st is None:
        raise ConvError(f"no state.json for unit {uid}")
    trailers = [("Unit", uid)]
    if claim_text:
        if not evidence:
            raise ConvError("a claim needs an evidence id (no claim without evidence)")
        st["evidence"].append({"text": claim_text, "evidence": evidence, "confidence": "medium"})
    if unknown:
        st["unknowns"].append({"text": unknown, "status": "open"})
    if resolve_unknown:
        i, _, res = str(resolve_unknown).partition(":")
        st["unknowns"][int(i)].update(status="resolved", resolution=res or "resolved")
    if check:
        for c in (CHECKLIST if check == "all" else [x for x in str(check).split(",") if x]):
            if c not in CHECKLIST:
                raise ConvError(f"unknown checklist item {c}")
            st["checklist"][c] = True
    if report:
        raw = Path(report).read_bytes()
        d = json.loads(raw)
        dst = Path(ucfg_dir(uid)) / "reports" / f"{kind}-{_slug(Path(report).name)}"
        (repo / dst).parent.mkdir(parents=True, exist_ok=True)
        (repo / dst).write_bytes(raw)
        c = d["counts"]
        st["reports"] = [r for r in st["reports"] if not (r["kind"] == kind and r["path"] == str(dst))] + [
            {"kind": kind, "path": str(dst), "sha256": sha256(raw), "reproduced": d["reproduced"], "total": d["total"], "unresolved": c["UNRESOLVED"], "divergent": c["DIVERGENT"]}]
        trailers.append(("Report", f"{dst} sha256:{sha256(raw)} {d['reproduced']}/{d['total']}"))
    if status:
        if status not in ("active", "blocked", "waived"):
            raise ConvError("status must be active|blocked|waived")
        st.update(status=status, status_reason=reason, status_by=by)
        st["history"].append({"status": status, "reason": reason, "by": by, "ts": _now()})
        trailers.append(("State", status))
    if to:
        if to not in STATES:
            raise ConvError(f"unknown state {to}")
        h = {"state": to, "ts": _now(), "by": _slug(by or reviewer or git(repo, "config", "user.name", check=False) or "worker"), "note": note[:200], "threshold": float(threshold), "classified_ok": bool(classified_ok)}
        if reviewer:
            h["reviewer"] = reviewer
            st["reviewer"] = reviewer
        st["state"] = to
        st["history"].append(h)
        trailers.append(("State", to))
        if reviewer:
            trailers.append(("Reviewer", reviewer))
        # validate by replay, before anything is committed
        st_try = json.loads(json.dumps(st))
        L = Ledger(":memory:")
        errs = replay_into(L, st_try, lambda p: (repo / p).read_bytes() if (repo / p).exists() else None)
        if errs:
            raise ConvError("refused: " + "; ".join(errs))
    (repo / ucfg_dir(uid) / "state.json").write_text(_jdump(st))
    subject = f"conv({uid}): {to}" if to else f"conv({uid}): {'status ' + status if status else 'update'}"
    sha = commit(repo, subject + (f" - {note[:60]}" if note and not to else ""), trailers, author=reviewer if to in ("reviewed", "approved") else None)
    pushed = False
    if push and has_remote(repo):
        git(repo, "push", "-q", "origin", f"HEAD:refs/heads/unit/{uid}")
        pushed = True
    return {"unit": uid, "state": st["state"], "commit": sha, "pushed": pushed}


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ---------------------------------------------------------------- unit graph, claims
def remote_claims(repo, remote="origin"):
    out = git(repo, "ls-remote", "--heads", remote, "refs/heads/unit/*")
    return {l.split("refs/heads/unit/", 1)[1]: l.split()[0] for l in out.splitlines() if "refs/heads/unit/" in l}


def claim_info(repo, uid, sha):
    """{owner, age_s, ts} of a remote claim (tip commit time = last heartbeat)."""
    r = subprocess.run(["git", "-C", str(repo), "log", "-1", "--format=%ct", sha], capture_output=True, text=True)
    age = time.time() - int(r.stdout.strip() or 0) if r.returncode == 0 else None
    raw = show(repo, sha, f"{ucfg_dir(uid)}/claim.json")
    owner = json.loads(raw).get("owner") if raw else None
    return {"owner": owner, "age_s": age}


def unit_table(repo, base):
    pl = load_plan(repo, base)
    units = {u["id"]: u for u in pl["units"]}
    order = {u["id"]: i for i, u in enumerate(pl["units"])}
    depth = {}

    def dp(i, seen=()):
        if i not in depth:
            depth[i] = 1 + max([dp(d, seen + (i,)) for d in units[i].get("deps", []) if d in units and d not in seen] or [0])
        return depth[i]
    states = {i: load_state(repo, i, base) for i in units}
    return units, order, {i: dp(i) for i in units}, states


def is_merged(st):
    return bool(st) and (st["state"] in MERGED_STATES or st.get("status") == "waived")


def next_units(repo, owner=None, ttl=3600.0, main="main", remote="origin", do_fetch=True):
    """Eligible units, leaves first: deps MERGED into main, not claimed (or claim stale / owned by `owner` = resume), not blocked. -> list of dicts (first is the next one)."""
    base = base_ref(repo, main, remote, do_fetch)
    units, order, depth, states = unit_table(repo, base)
    claims = remote_claims(repo, remote) if has_remote(repo, remote) else {}
    res = []
    for uid in sorted(units, key=lambda i: (depth[i], order[i])):
        st = states[uid]
        if st is None or is_merged(st) or st.get("status") != "active":
            continue
        if not all(is_merged(states.get(d)) for d in units[uid].get("deps", [])):
            continue
        kind = "free"
        if uid in claims:
            ci = claim_info(repo, uid, claims[uid])
            if owner and ci["owner"] == owner:
                kind = "resume"
            elif ci["age_s"] is not None and ci["age_s"] > float(ttl):
                kind = "stale"
            else:
                continue
        res.append({"unit": uid, "kind": kind, "depth": depth[uid], "deps": units[uid].get("deps", []), "risk": states[uid]["risk"], "loc": units[uid].get("loc")})
    # resumes first, then free leaves, then stale takeovers
    rank = {"resume": 0, "free": 1, "stale": 2}
    return sorted(res, key=lambda r: (rank[r["kind"]], r["depth"], order[r["unit"]]))


def claim(repo, uid, owner, ttl=3600.0, main="main", remote="origin"):
    """Atomically claim a unit: create remote branch unit/<id> (push with expect-absent lease). -> {won, ...}. Needs a clean clone."""
    repo = Path(repo)
    if git(repo, "status", "--porcelain"):
        raise ConvError("working tree not clean")
    base = base_ref(repo, main, remote)
    st = load_state(repo, uid, base)
    units, _, _, states = unit_table(repo, base)
    if st is None:
        raise ConvError(f"no such unit {uid}")
    if is_merged(st) or st.get("status") != "active":
        return {"won": False, "unit": uid, "why": f"unit is {st['state']}/{st.get('status')}"}
    pend = [d for d in units[uid].get("deps", []) if not is_merged(states.get(d))]
    if pend:
        return {"won": False, "unit": uid, "why": f"dependencies not merged into {main}: {pend}"}
    ref = f"refs/heads/unit/{uid}"
    existing = remote_claims(repo, remote).get(uid)
    resumed = False
    if existing:
        ci = claim_info(repo, uid, existing) if shutil.which("git") and subprocess.run(["git", "-C", str(repo), "cat-file", "-e", existing], capture_output=True).returncode == 0 else {"owner": None, "age_s": None}
        if ci["owner"] == owner:
            git(repo, "checkout", "-q", "-B", f"unit/{uid}", existing)
            git(repo, "config", "user.name", owner)
            git(repo, "config", "user.email", _slug(owner).lower() + "@conv.local")
            return {"won": True, "unit": uid, "resumed": True, "owner": owner, "branch": f"unit/{uid}", "tip": existing}
        if ci["age_s"] is None:                 # tip not fetched yet
            fetch(repo, remote)
            ci = claim_info(repo, uid, existing)
        if ci["age_s"] is None or ci["age_s"] <= float(ttl):
            return {"won": False, "unit": uid, "why": f"claimed by {ci['owner']} ({ci['age_s']:.0f}s ago)" if ci["age_s"] is not None else "claimed"}
        r = git(repo, "push", "-q", remote, f"--force-with-lease={ref}:{existing}", f":{ref}", check=False)         # stale takeover: delete only if still the same tip
        if r.returncode:
            return {"won": False, "unit": uid, "why": "lost the race removing a stale claim"}
        resumed = "stale-takeover"
    git(repo, "config", "user.name", owner)
    git(repo, "config", "user.email", _slug(owner).lower() + "@conv.local")
    git(repo, "checkout", "-q", "-B", f"unit/{uid}", base)
    d = repo / ucfg_dir(uid)
    (d / "claim.json").write_text(_jdump({"owner": owner, "ts": _now(), "host": socket.gethostname(), "pid": os.getpid(), "ttl_s": float(ttl)}))
    commit(repo, f"conv({uid}): claim", [("Claim", owner)], paths=[ucfg_dir(uid)])
    r = git(repo, "push", "-q", remote, f"--force-with-lease={ref}:", f"HEAD:{ref}", check=False)         # empty expect = ref must not exist
    if r.returncode:
        git(repo, "checkout", "-q", "--detach", base)
        git(repo, "branch", "-D", f"unit/{uid}", check=False)
        return {"won": False, "unit": uid, "why": "lost the race: unit/" + uid + " already exists on the remote"}
    return {"won": True, "unit": uid, "owner": owner, "branch": f"unit/{uid}", "resumed": resumed, "tip": git(repo, "rev-parse", "HEAD")}


def _main_commit(remote_url, main, fn, message, trailers, tries=4):
    """Apply fn(tmp_clone) and push the result to main (ff only, retried)."""
    for _ in range(tries):
        tmp = Path(tempfile.mkdtemp(prefix="conv-main-"))
        try:
            subprocess.run(["git", "clone", "-q", "--branch", main, str(remote_url), str(tmp / "c")], check=True, capture_output=True)
            c = tmp / "c"
            git(c, "config", "user.name", "conv-driver")
            git(c, "config", "user.email", "conv-driver@conv.local")
            fn(c)
            commit(c, message, trailers)
            r = git(c, "push", "-q", "origin", f"HEAD:refs/heads/{main}", check=False)
            if r.returncode == 0:
                return True
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    raise ConvError("could not push to main after retries")


def release(repo, uid, owner=None, block=False, reason=None, main="main", remote="origin"):
    """Release a claim (delete remote branch unit/<id>, only if still at our tip). block=true first records status=blocked on main (with the reason) so conv_next skips it."""
    repo = Path(repo)
    ref = f"refs/heads/unit/{uid}"
    existing = remote_claims(repo, remote).get(uid)
    if existing is None:
        return {"released": False, "why": "no remote claim"}
    if owner:
        fetch(repo, remote)
        ci = claim_info(repo, uid, existing)
        if ci["owner"] not in (owner, None):
            return {"released": False, "why": f"claimed by {ci['owner']}"}
    if block:
        url = git(repo, "remote", "get-url", remote)

        def fn(c):
            st = load_state(c, uid)
            st.update(status="blocked", status_reason=reason or "blocked", status_by=owner or "operator")
            st["history"].append({"status": "blocked", "reason": reason, "by": owner or "operator", "ts": _now()})
            (c / ucfg_dir(uid) / "state.json").write_text(_jdump(st))
        _main_commit(url, main, fn, f"conv({uid}): blocked - {str(reason)[:60]}", [("Unit", uid), ("State", "blocked")])
    r = git(repo, "push", "-q", remote, f"--force-with-lease={ref}:{existing}", f":{ref}", check=False)
    if r.returncode:
        return {"released": False, "why": "claim changed under us"}
    return {"released": True, "blocked": bool(block)}


def merge_local(repo, uid, main="main", remote="origin"):
    """POC/demo only: merge unit/<id> into main (--no-ff, keeps the transition commits) and delete the branch. Real flows merge via PR."""
    url = git(repo, "remote", "get-url", remote)
    tmp = Path(tempfile.mkdtemp(prefix="conv-merge-"))
    try:
        c = tmp / "c"
        subprocess.run(["git", "clone", "-q", "--branch", main, str(url), str(c)], check=True, capture_output=True)
        git(c, "config", "user.name", "conv-merge")
        git(c, "config", "user.email", "conv-merge@conv.local")
        git(c, "fetch", "-q", "origin", f"refs/heads/unit/{uid}:refs/remotes/origin/unit/{uid}")
        git(c, "merge", "-q", "--no-ff", "-m", f"conv({uid}): merge\n\nUnit: {uid}\nConv: merge", f"origin/unit/{uid}")
        git(c, "push", "-q", "origin", f"HEAD:refs/heads/{main}")
        git(c, "push", "-q", "origin", f":refs/heads/unit/{uid}")
        return git(c, "rev-parse", "HEAD")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- rebuild + audit against the log
def audit_unit(repo, ref, uid):
    """Verify a unit's state.json commits against the log. -> list of problems."""
    errs, prev = [], None
    for sha, author, tr in unit_commits(repo, ref, uid):
        short = sha[:8]
        raw = show(repo, sha, f"{ucfg_dir(uid)}/state.json")
        if raw is None:
            errs.append(f"{short}: state.json deleted")
            continue
        st = json.loads(raw)
        if uid not in tr.get("Unit", []):
            errs.append(f"{short}: commit changed {uid}/state.json without a `Unit: {uid}` trailer (hand edit?)")
            prev = st
            continue
        tl = tr.get("State", [])
        if tl:
            want = tl[0]
            if prev is None:
                if want != "discovered" or st["state"] != "discovered":
                    errs.append(f"{short}: first commit must be discovered")
            elif want in ("blocked", "waived", "active"):
                if st.get("status") != want:
                    errs.append(f"{short}: trailer State: {want} but status is {st.get('status')}")
            else:
                if st["state"] != want:
                    errs.append(f"{short}: trailer State: {want} but state.json says {st['state']}")
                if len(st["history"]) != len(prev["history"]) + 1 or st["history"][-1].get("state") != want:
                    errs.append(f"{short}: history does not record exactly one transition to {want}")
        elif prev is not None and (st["state"] != prev["state"] or len(st["history"]) != len(prev["history"]) or st.get("status") != prev.get("status")):
            errs.append(f"{short}: state/history changed without a State trailer (hand edit?)")
        if "Report" in tr:
            rp = tr["Report"][0].split()
            m = re.search(r"sha256:([0-9a-f]{64})", tr["Report"][0])
            blob = show(repo, sha, rp[0])
            if not m or blob is None or sha256(blob) != m.group(1):
                errs.append(f"{short}: Report trailer hash does not match the committed file {rp[0]}")
        prev = st
    if prev is None:
        errs.append("no commits found for unit state.json")
    return errs


def rebuild(repo, ledger_path, ref="HEAD", branches=True, replace=False, remote="origin"):
    repo = Path(repo)
    if Path(ledger_path).exists():
        if not replace:
            raise ConvError(f"{ledger_path} exists (replace=true to overwrite)")
        Path(ledger_path).unlink()
    if has_remote(repo, remote) and branches:
        fetch(repo, remote)
    pl = load_plan(repo, ref)
    L = Ledger(ledger_path)
    problems, per_unit = [], {}
    if ref == "HEAD":
        dirty = git(repo, "status", "--porcelain", "--", "conversion")
        if dirty:
            problems.append("uncommitted edits under conversion/: " + "; ".join(l.strip() for l in dirty.splitlines()[:5]))
    heads = {}
    if branches and has_remote(repo, remote):
        r = git(repo, "for-each-ref", "--format=%(refname:short)", f"refs/remotes/{remote}/unit/")
        heads = {x.split("/unit/", 1)[1]: x for x in r.splitlines() if "/unit/" in x}
    for u in pl["units"]:
        uid = u["id"]
        uref = heads.get(uid, ref)
        st = load_state(repo, uid, uref)
        if st is None:
            problems.append(f"{uid}: state.json missing at {uref}")
            continue
        errs = audit_unit(repo, uref, uid) + replay_into(L, st, _ref_reader(repo, uref))
        per_unit[uid] = {"ref": uref, "state": st["state"], "ok": not errs}
        problems += [f"{uid}: {e}" if not e.startswith(uid) else e for e in errs]
    return {"ok": not problems, "problems": problems, "units": len(pl["units"]), "per_state": dict(Counter(v["state"] for v in per_unit.values())), "ledger": str(ledger_path),
            "chain_ok": L.verify_chain()[0], "per_unit": per_unit}


# ---------------------------------------------------------------- tool wrappers
def _ev(tool, params, summary, data, refused=False):
    return make_evidence(tool, engine="conv", params={k: v for k, v in params.items() if v is not None}, summary=("REFUSED: " if refused else "") + summary, data=data,
                         limitations=["git is the source of truth; the ledger is a derived cache", "no equivalence is claimed: difftest reports say N of M recorded behaviours reproduced"])


def _chk(repo):
    if not path_allowed(repo):
        raise ToolError("path_not_allowed", "repo outside LITE_ALLOWED_ROOTS")
    return repo


def _wrap(tool, params, fn, summ):
    try:
        d = fn()
    except (ConvError, LedgerError, KeyError, ValueError) as e:
        return _ev(tool, params, str(e), {"ok": False, "refused": True, "reason": str(e)}, True)
    return _ev(tool, params, summ(d), d)


def conv_init(repo, plan=None, src=None, remote=None, max_unit_lines="500", main="main"):
    """Initialise a conversion repo: commit conversion/plan.json (from a unit_planner plan file `plan`, or run the planner on `src`) and one state.json per unit (state discovered); push to `remote` (bare repo/URL) if given."""
    p = dict(repo=repo, plan=plan, src=src, remote=remote)
    return _wrap("conv_init", p, lambda: init(_chk(repo), plan, src, max_unit_lines, remote, main), lambda d: f"{d['units']} units committed ({d['commit'][:8]})")


def conv_advance(repo, unit, to=None, reviewer=None, report=None, kind="replay", threshold="1.0", classified_ok=None, claim=None, evidence=None, unknown=None, resolve_unknown=None, check=None,
                 note="", push=None, status=None, reason=None, by=None):
    """Commit ONE state transition (or evidence/unknown/checklist update) of a unit on its branch unit/<id>: files in the working tree (spec/, report, rewrite) go in the same commit; trailers Unit/State/Report/Reviewer.
    to=analyzed|specified|rewritten|verified|reviewed|approved (validated by the ledger rules before committing); report=PATH difftest JSON (copied + hashed; needed for verified); claim=TEXT with evidence=ID; unknown=TEXT;
    resolve_unknown=INDEX:RESOLUTION; check=all|item,item (review checklist; reviewer only); status=blocked|waived with reason; push=true pushes unit/<id>."""
    p = dict(repo=repo, unit=unit, to=to, reviewer=reviewer, report=report)
    return _wrap("conv_advance", p, lambda: advance(_chk(repo), unit, to, reviewer, report, kind, float(threshold), _b(classified_ok), claim, evidence, unknown, resolve_unknown, check, note or "", _b(push), status, reason, by),
                 lambda d: f"{d['unit']} -> {d['state']} ({d['commit'][:8]})")


def conv_claim(repo, unit, owner, ttl="3600", main="main"):
    """Claim a unit by atomically creating the remote branch unit/<id> (fails if it exists; a claim whose tip commit is older than ttl seconds is stale and can be taken over). repo = your own clean clone."""
    return _wrap("conv_claim", dict(repo=repo, unit=unit, owner=owner), lambda: claim(_chk(repo), unit, owner, float(ttl), main), lambda d: ("WON " if d["won"] else "lost ") + d["unit"] + (": " + d["why"] if "why" in d else ""))


def conv_release(repo, unit, owner=None, block=None, reason=None, main="main"):
    """Release a claim (delete remote unit/<id> if still at its tip). block=true also records status=blocked + reason on main so conv_next skips the unit."""
    return _wrap("conv_release", dict(repo=repo, unit=unit, owner=owner), lambda: release(_chk(repo), unit, owner, _b(block), reason, main), lambda d: json.dumps(d))


def conv_next(repo, owner=None, ttl="3600", main="main"):
    """Next unit(s) to work on: dependencies MERGED into main (state reviewed/approved), not claimed (stale claims and owner's own claims = resume are offered too), not blocked; leaves first."""
    def run():
        n = next_units(_chk(repo), owner, float(ttl), main)
        return {"next": n[0]["unit"] if n else None, "candidates": n[:20]}
    return _wrap("conv_next", dict(repo=repo, owner=owner), run, lambda d: f"next: {d['next']}; {len(d['candidates'])} candidate(s)")


def conv_rebuild(repo, ledger, ref="HEAD", branches="true", replace=None):
    """ledger rebuild-from-git: reconstruct the SQLite ledger (path `ledger`, a derived cache) from the repo (main + remote unit/* branches) and verify every state.json commit against the log
    (Unit/State/Report trailers, one transition per commit, report hashes, ledger preconditions, uncommitted edits). ok=false lists the hand edits found."""
    def run():
        d = rebuild(_chk(repo), ledger, ref, _b(branches), _b(replace))
        d.pop("per_unit")
        return d
    return _wrap("conv_rebuild", dict(repo=repo, ledger=ledger, ref=ref), run, lambda d: ("OK " if d["ok"] else "PROBLEMS ") + f"{d['units']} units {d['per_state']}; {len(d['problems'])} problem(s)")
