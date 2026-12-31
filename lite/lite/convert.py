"""convert: the END-TO-END entry point. One command takes a source tree to a plan, STOPS at a human plan-approval gate, drives units through conv_driver with a pluggable worker and pluggable
verifiers, and ends with FINAL-REPORT.md. Git (commits, branches) is the only state: `convert status` / `convert resume` work from the repo alone. See docs/END-TO-END.md.
  python -m lite.convert start --source DIR --repo REPO --target-stack S [--worker-cmd TEMPLATE] [--verifier NAME...] [--parallel K] [--auto-approve]
  python -m lite.convert approve-plan --repo REPO --approver NAME
  python -m lite.convert resume|run --repo REPO [--worker-cmd TEMPLATE]     (run == resume; both refuse without a recorded plan approval)
  python -m lite.convert status --repo REPO        python -m lite.convert report --repo REPO
Equivalence is never claimed anywhere: results are 'N of M recorded behaviours reproduced' per qualified verifier."""
from __future__ import annotations
import argparse, json, re, shutil, subprocess, sys, time
from pathlib import Path
from . import verifiers as V
from .convrepo import ConvError, MERGED_STATES, STATES, _main_commit, commit, fetch, git, has_remote, init, is_merged, load_plan, load_state, remote_claims, sha256, show, unit_table
from .convgate import gate
from .convdriver import driver

MAIN, PLAN = "main", "plan"
EQ_NOT_CLAIMED = "Equivalence is NOT claimed. Every number below is 'N of M recorded behaviours reproduced' by the rewrite, per verifier; anything not recorded is unknown."


def _cfg(repo, ref):
    raw = show(repo, ref, "conversion/convert.json")
    if raw is None:
        raise ConvError(f"{repo} is not a convert repo at {ref} (no conversion/convert.json)")
    return json.loads(raw)


def _size(loc):
    return "S" if (loc or 0) < 100 else "M" if (loc or 0) < 300 else "L"


# ---------------------------------------------------------------- stage 1: inventory + plan -> `plan` branch + PLAN.md
def plan_md(repo):
    repo = Path(repo)
    pl = json.loads((repo / "conversion/plan.json").read_text())
    reg = json.loads((repo / V.REGISTRY_PATH).read_text())
    cfg = json.loads((repo / "conversion/convert.json").read_text())
    units, order, depth, _ = {u["id"]: u for u in pl["units"]}, {u["id"]: i for i, u in enumerate(pl["units"])}, {}, None
    def dp(i, seen=()):
        if i not in depth:
            depth[i] = 1 + max([dp(d, seen + (i,)) for d in units[i].get("deps", []) if d in units and d not in seen] or [0])
        return depth[i]
    [dp(i) for i in units]
    seq = sorted(units, key=lambda i: (depth[i], order[i]))
    inv = pl.get("inventory", {})
    L = [f"# Conversion plan (awaiting approval)", "", f"- source: `{pl.get('root')}`  target stack: **{cfg['target_stack']}**  units: {len(units)}  parallel workers: {cfg['parallel']}",
         f"- inventory: {inv.get('source_files')} source files, {inv.get('loc')} LOC, languages {json.dumps({k: v['loc'] for k, v in (inv.get('languages') or {}).items()})}",
         f"- verifiers required by default: {', '.join(reg['default_require']) or 'none'}  (registry: `{V.REGISTRY_PATH}`)", "",
         f"> {EQ_NOT_CLAIMED}", "> Nothing runs until a named human approves this plan: `python -m lite.convert approve-plan --repo REPO --approver NAME`.", "",
         "## Units in execution order (leaves first; a unit starts only after its dependencies are reviewed and merged)", "",
         "| order | unit | deps | risk tags | LOC | est. size | verifiers that apply | files |", "|---|---|---|---|---|---|---|---|"]
    for n, i in enumerate(seq, 1):
        u = units[i]
        need = V.required_for(reg, u.get("risk", []), cfg["target_stack"])
        L.append(f"| {n} | {i} {u.get('name', '')} | {', '.join(u.get('deps', [])) or '-'} | {', '.join(u.get('risk', [])) or '-'} | {u.get('loc')} | {_size(u.get('loc'))} | {', '.join(need)} | {len(u['files'])} |")
    L += ["", "Size buckets are a rough LOC estimate only (S < 100, M < 300, L otherwise); no time estimate is made."]
    unk = []
    for i in seq:
        u = units[i]
        if u.get("cycles"):
            unk.append(f"{i}: part of a dependency cycle {u['cycles']}; ordering inside it is arbitrary")
        for f in u.get("flags", []):
            unk.append(f"{i}: planner flag `{f}`")
    if pl.get("graph", {}).get("cycles"):
        unk.append(f"{pl['graph']['cycles']} dependency cycle(s) in the source graph")
    if inv.get("other_extensions"):
        unk.append(f"files not analysed (no language support): {json.dumps(inv['other_extensions'])}")
    if inv.get("entry_points_total"):
        unk.append(f"{inv['entry_points_total']} entry point(s) found; behaviour reachable only through them needs cases from the owner")
    L += ["", "## Unknowns known at planning time", ""] + ([f"- {x}" for x in unk] or ["- none flagged by the planner (this is not evidence there are none)"])
    L += ["", "## Verifiers", ""]
    for n, v in reg["verifiers"].items():
        q = (reg.get("qualified") or {}).get(n)
        L.append(f"- `{n}` kinds {v.get('kinds')}: {v.get('description', '')} - " + ("QUALIFIED " + f"({q['tool']['name']} {q['tool']['version']} sha256:{q['tool']['sha256'][:12]}), probes: " + "; ".join(f"{p['probe']}[{p['kind']}] {'ok' if p['ok'] else 'FAIL'}" for p in q["probes"]) if q and q["passed"] else "NOT QUALIFIED" + (" (" + "; ".join(f"{p['probe']}[{p['kind']}]: {p['detail']}" for p in q["probes"] if not p["ok"]) + ")" if q else "")))
    L += ["", "The gate accepts a unit's reports only from qualified verifiers (tool name+version+hash must match) and requires every verifier listed for the unit. Approval is refused while a required verifier is not qualified.", "",
          "## Worker", "", f"- command template: `{cfg.get('worker_cmd') or '(none given yet: pass --worker-cmd to resume)'}`", f"- unit review: " + ("automated demo reviewer (NOT a human)" if cfg.get("review_cmd") else "human only (units stop at `verified` and wait for a named reviewer + merge)"), ""]
    return "\n".join(L) + "\n"


def start(source, repo, target_stack, worker_cmd=None, verifier=None, parallel=1, auto_approve=False, remote=None, registry=None, review_cmd=None, timeout=600, retries=2, max_units=0, log=print):
    repo = Path(repo)
    if (repo / "conversion/plan.json").exists():
        raise ConvError(f"{repo} already holds a plan; use `convert status` / `convert resume`")
    remote = Path(remote) if remote else Path(str(repo).rstrip("/") + "-origin.git")
    if not str(remote).startswith(("http", "git@", "ssh:")) and not remote.exists():
        subprocess.run(["git", "init", "-q", "--bare", "-b", MAIN, str(remote)], check=True)
    reg = json.loads(Path(registry).read_text()) if registry else V.default_registry()
    if verifier:
        reg["default_require"] = list(verifier)
    bad = [n for n in reg["default_require"] + [x for r in reg.get("rules", []) for x in r.get("require", [])] if n not in reg["verifiers"]]
    if bad:
        raise ConvError(f"verifier(s) not in the registry: {sorted(set(bad))}")
    init(repo, src=source, remote=remote, main=PLAN)
    cfg = {"source": str(Path(source).resolve()), "target_stack": target_stack, "worker_cmd": worker_cmd, "parallel": int(parallel), "review_cmd": review_cmd, "timeout": float(timeout), "retries": int(retries),
           "max_units": int(max_units), "owner": "convert-" + re.sub(r"[^A-Za-z0-9]+", "-", repo.resolve().name).strip("-"), "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    need = sorted({n for n in reg["default_require"] + [x for r in reg.get("rules", []) for x in r.get("require", [])]})
    for n in need:
        log(f"[convert] qualifying verifier {n} (two sanity probes) ...")
        reg.setdefault("qualified", {})[n] = V.qualify(reg["verifiers"][n], n)
        log(f"[convert]   {n}: {'QUALIFIED' if reg['qualified'][n]['passed'] else 'NOT QUALIFIED'}")
    (repo / "conversion/convert.json").write_text(json.dumps(cfg, indent=1, sort_keys=True))
    (repo / V.REGISTRY_PATH).write_text(json.dumps(reg, indent=1, sort_keys=True))
    (repo / "PLAN.md").write_text(plan_md(repo))
    commit(repo, "convert: plan for approval", [("Conv", "plan"), ("Target-Stack", target_stack)])
    git(repo, "push", "-q", "origin", f"HEAD:refs/heads/{PLAN}")
    res = {"repo": str(repo), "remote": str(remote), "plan_branch": PLAN, "stage": "awaiting-approval", "units": len(json.loads((repo / "conversion/plan.json").read_text())["units"])}
    log(f"[convert] plan committed on branch `{PLAN}` with PLAN.md; STOPPED at the plan-approval gate")
    if auto_approve:
        approve(repo, "auto-approve", "auto-approve (tests/demos only)", log=log)
        res["stage"] = "approved (auto-approve)"
        if worker_cmd:
            res["run"] = run(repo, log=log)
            res["stage"] = "finished-or-halted"
        else:
            log("[convert] approved, but no --worker-cmd: nothing to run; `convert resume --worker-cmd ...`")
    return res


# ---------------------------------------------------------------- stage 2: approval gate
def read_approval(repo, ref):
    raw = show(repo, ref, "conversion/APPROVAL.json")
    return json.loads(raw) if raw else None


def approve(repo, approver, mode="human", log=print):
    repo = Path(repo)
    fetch(repo)
    if git(repo, "rev-parse", "--verify", "-q", f"origin/{PLAN}", check=False).returncode:
        raise ConvError("no plan branch on the remote; run `convert start` first")
    if read_approval(repo, f"origin/{MAIN}") if git(repo, "rev-parse", "--verify", "-q", f"origin/{MAIN}", check=False).returncode == 0 else None:
        raise ConvError("plan already approved")
    if not (approver or "").strip():
        raise ConvError("an approver name is required (the approval is recorded in a commit)")
    git(repo, "checkout", "-q", PLAN)
    git(repo, "merge", "-q", "--ff-only", f"origin/{PLAN}", check=False)
    reg = json.loads((repo / V.REGISTRY_PATH).read_text())
    pl = json.loads((repo / "conversion/plan.json").read_text())
    need = sorted({n for n in reg["default_require"] + [x for r in reg.get("rules", []) for x in r.get("require", [])]})
    unq = [n for n in need if not (reg.get("qualified", {}).get(n) or {}).get("passed")]
    if unq:
        raise ConvError(f"cannot approve: required verifier(s) not qualified: {unq} (see PLAN.md; fix or replace them, then restart the plan)")
    (repo / "conversion/APPROVAL.json").write_text(json.dumps({"approver": approver, "mode": mode, "plan_sha256": sha256((repo / "conversion/plan.json").read_bytes()), "units": len(pl["units"]),
                                                              "approved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, indent=1, sort_keys=True))
    commit(repo, f"convert: plan approved by {approver}", [("Conv", "plan-approved"), ("Approver", approver), ("Approval-Mode", mode)], author=approver)
    git(repo, "push", "-q", "origin", f"HEAD:refs/heads/{PLAN}")
    git(repo, "push", "-q", "origin", f"HEAD:refs/heads/{MAIN}")
    git(repo, "checkout", "-q", "-B", MAIN)
    git(repo, "branch", "-q", f"--set-upstream-to=origin/{MAIN}", MAIN, check=False)
    log(f"[convert] plan approved by {approver} ({mode}); main now carries the plan")
    return {"approver": approver, "mode": mode}


def require_approval(repo):
    fetch(repo)
    if git(repo, "rev-parse", "--verify", "-q", f"origin/{MAIN}", check=False).returncode:
        raise ConvError("plan not approved: no `main` on the remote. Review PLAN.md on the plan branch, then `convert approve-plan --repo REPO --approver NAME`")
    ap = read_approval(repo, f"origin/{MAIN}")
    if not ap or not str(ap.get("approver", "")).strip():
        raise ConvError("plan not approved: conversion/APPROVAL.json missing or has no approver on main")
    if ap["plan_sha256"] != sha256(show(repo, f"origin/{MAIN}", "conversion/plan.json") or b""):
        raise ConvError("plan changed after approval (plan.json hash differs from the approved one); approve again")
    log = git(repo, "log", "-1", "--format=%B", f"origin/{MAIN}", "--", "conversion/APPROVAL.json")
    if "Conv: plan-approved" not in log:
        raise ConvError("APPROVAL.json on main is not backed by a `Conv: plan-approved` commit")
    return ap


# ---------------------------------------------------------------- stage 3: drive
def run(repo, worker_cmd=None, parallel=None, log=print):
    repo = Path(repo)
    ap = require_approval(repo)
    cfg = _cfg(repo, f"origin/{MAIN}")
    worker = worker_cmd or cfg.get("worker_cmd")
    if not worker:
        raise ConvError("no worker command: pass --worker-cmd 'TEMPLATE' (placeholders {unit} {brief} {repo} {playbook} {owner})")
    remote = git(repo, "remote", "get-url", "origin")
    workdir = Path(str(repo).rstrip("/") + "-work")
    log(f"[convert] driving units (plan approved by {ap['approver']}, {ap['mode']}); owner {cfg['owner']}")
    d = driver(remote, worker, workdir, owner=cfg["owner"], parallel=int(parallel or cfg["parallel"]), max_units=cfg.get("max_units", 0), timeout=cfg["timeout"], retries=cfg["retries"],
               merge="local" if cfg.get("review_cmd") else "none", review_cmd=cfg.get("review_cmd"), main=MAIN, log=lambda s: log(s))
    rep = write_final_report(repo, log=log)
    return {"driver": {k: d[k] for k in ("units_started", "claims_lost", "merged", "total")}, "report": rep, "table": d["table"]}


# ---------------------------------------------------------------- git-only state collection
def collect(repo):
    """Everything status and the final report say, computed from git alone (fetch + refs + commits + files at refs)."""
    repo = Path(repo)
    fetch(repo)
    has = lambda ref: git(repo, "rev-parse", "--verify", "-q", ref, check=False).returncode == 0
    base = f"origin/{MAIN}" if has(f"origin/{MAIN}") else None
    tip = base or (f"origin/{PLAN}" if has(f"origin/{PLAN}") else None)
    if tip is None:
        raise ConvError("no plan found on the remote (run `convert start`)")
    cfg, approval = _cfg(repo, tip), (read_approval(repo, base) if base else None)
    stage = "approved" if approval else "awaiting-approval"
    units, order, depth, mstates = unit_table(repo, tip)
    heads = remote_claims(repo)
    reg = V.load_registry(repo, tip)
    rows = []
    for uid in sorted(units, key=lambda i: (depth[i], order[i])):
        ms = mstates[uid]
        ref = f"origin/unit/{uid}" if uid in heads else None
        bs = load_state(repo, uid, ref) if ref else None
        eff, effref = (bs, ref) if bs and not is_merged(ms) else (ms, tip)
        row = {"unit": uid, "name": units[uid].get("name", uid), "deps": units[uid].get("deps", []), "risk": eff["risk"], "main_state": ms["state"], "state": eff["state"], "claimed": uid in heads, "unknowns": eff["unknowns"],
               "loc": units[uid].get("loc"), "reports": [], "gate": None, "not_covered": [], "divergences": {}, "reason": eff.get("status_reason")}
        if stage == "approved" and STATES.index(eff["state"]) >= STATES.index("verified"):
            try:
                g = gate(repo, uid, effref, 1.0, "work", MAIN, do_fetch=False)
                row["gate"] = {"ok": g["ok"], "failed": [f"{c['check']}: {c['detail']}"[:200] for c in g["failed"]]}
            except Exception as e:                      # a gate crash is reported, never swallowed into 'ok'
                row["gate"] = {"ok": False, "failed": [f"gate error {type(e).__name__}: {e}"[:200]]}
        for r in eff["reports"]:
            blob = show(repo, effref, r["path"])
            try:
                d = json.loads(blob)
            except (ValueError, TypeError):
                row["reports"].append({"verifier": r["kind"], "error": "report unreadable"})
                continue
            tool = d.get("tool") if isinstance(d.get("tool"), dict) else {"name": str(d.get("tool")), "version": "?", "sha256": ""}
            row["reports"].append({"verifier": r["kind"], "tool": f"{tool.get('name')} {tool.get('version')}", "reproduced": d.get("reproduced"), "total": d.get("total"), "counts": d.get("counts"),
                                   "qualified": bool(reg) and r["kind"] in reg["verifiers"] and V.is_qualified(reg, r["kind"], tool), "isolated": (d.get("sandbox") or {}).get("isolated"), "path": r["path"]})
            row["not_covered"] += [f"[{r['kind']}] {x}" for x in d.get("not_covered", [])]
            for k, v in (d.get("divergence_classes") or {}).items():
                row["divergences"][f"{r['kind']}:{k}"] = v
        ms_blocked = ms.get("status") == "blocked"
        if ms.get("status") == "waived":
            row["status"], row["why"] = "WAIVED", f"waived by {ms.get('waived_by') or ms.get('status_by')}: {ms.get('status_reason')}"
        elif ms_blocked:
            row["status"], row["why"] = "BLOCKED", ms.get("status_reason") or "blocked"
            row["reason"] = row["why"]
        elif is_merged(ms):
            ok = row["gate"] and row["gate"]["ok"]
            auto = bool(cfg.get("review_cmd"))
            row["status"] = ("REVIEWED (by the automated demo reviewer, NOT a human)" if auto else "REVIEWED") if ok else "REVIEWED BUT THE GATE NO LONGER PASSES"
            row["why"] = "" if ok else "; ".join((row["gate"] or {"failed": ["gate not run"]})["failed"][:3])
        elif eff["state"] in ("verified", "reviewed", "approved") and row["gate"] and row["gate"]["ok"]:
            row["status"], row["why"] = "VERIFIED, AWAITING HUMAN REVIEW", "verified on branch unit/%s; needs a named reviewer and a merge into main" % uid
        elif STATES.index(eff["state"]) >= STATES.index("verified"):
            row["status"], row["why"] = "VERIFIED CLAIM REJECTED BY THE GATE", "; ".join((row["gate"] or {"failed": ["gate not run"]})["failed"][:3])
        elif uid in heads:
            row["status"], row["why"] = f"IN PROGRESS (state {eff['state']}, claimed)", "a worker holds the claim; resume takes over a stale one"
        else:
            deps = units[uid].get("deps", [])
            blocked = [d for d in deps if mstates[d].get("status") == "blocked"]
            waiting = [d for d in deps if not is_merged(mstates[d]) and d not in blocked]
            if blocked:
                row["status"], row["why"] = "NOT STARTED", f"depends on blocked unit(s) {blocked}"
            elif waiting:
                row["status"], row["why"] = "NOT STARTED", f"waiting for dependency(ies) {waiting} to be reviewed and merged"
            else:
                row["status"], row["why"] = "NOT STARTED", "ready; no worker has claimed it yet" if stage == "approved" else "plan not approved yet"
        rows.append(row)
    return {"stage": stage, "approval": approval, "cfg": cfg, "registry": reg, "units": rows, "tip": git(repo, "rev-parse", tip), "source": load_plan(repo, tip).get("root")}


def _line(r):
    reps = "; ".join(f"{x['verifier']}: {x.get('reproduced')} of {x.get('total')} reproduced" for x in r["reports"] if "error" not in x) or "no verifier report"
    return f"{r['unit']:<6} {r['status'][:46]:<46} {reps}" + (f"  [{r['why'][:80]}]" if r.get("why") else "")


def status_text(d):
    done = sum(r["status"].startswith("REVIEWED") and "NO LONGER" not in r["status"] for r in d["units"])
    L = [f"stage: {d['stage']}" + (f" (approved by {d['approval']['approver']}, {d['approval']['mode']})" if d["approval"] else "  -> review PLAN.md on branch `plan`, then `convert approve-plan`"),
         f"units: {len(d['units'])}; reviewed {done}; blocked {sum(r['status'] == 'BLOCKED' for r in d['units'])}; awaiting human review {sum(r['status'].startswith('VERIFIED, AWAITING') for r in d['units'])}; "
         f"not started {sum(r['status'] == 'NOT STARTED' for r in d['units'])}", ""]
    return "\n".join(L + [_line(r) for r in d["units"]]) + "\n"


# ---------------------------------------------------------------- stage 4: final report
def final_report_md(d):
    U, cfg, ap = d["units"], d["cfg"], d["approval"]
    rev = [r for r in U if r["status"].startswith("REVIEWED") and "NO LONGER" not in r["status"]]
    blk = [r for r in U if r["status"] == "BLOCKED"]
    pend = [r for r in U if r["status"].startswith("VERIFIED, AWAITING")]
    ns = [r for r in U if r["status"] == "NOT STARTED"]
    other = [r for r in U if r not in rev + blk + pend + ns]
    head = ("ALL %d UNITS REACHED `reviewed` with qualified verifier reports" % len(U)) if len(rev) == len(U) else "INCOMPLETE"
    L = [f"# Final report: {d['source']} -> {cfg['target_stack']}", "", f"**Overall: {head}.** {len(rev)} of {len(U)} units reviewed; {len(pend)} verified and awaiting human review; {len(blk)} blocked; {len(ns)} not started; {len(other)} other.", "",
         f"> **{EQ_NOT_CLAIMED}** A reviewed unit means: its recorded behaviours were reproduced as shown, its report came from a qualified verifier, and a reviewer signed off. It does not establish equivalence with the original.", "",
         "## Provenance", f"- plan approved by **{ap['approver']}** ({ap['mode']}) at {ap['approved_at']}; plan sha256 `{ap['plan_sha256'][:16]}`" if ap else "- plan NOT approved", "- all status below is recomputed from git (commits, branches, files at refs); `git log origin/main` is the audit trail",
         "- unit review: " + ("**automated demo reviewer (not a human)**: treat every 'REVIEWED' below as unreviewed by a person" if cfg.get("review_cmd") else "human reviewers only"),
         "- verifiers (registry on main): " + ", ".join(f"{n} [{'qualified' if (d['registry'].get('qualified', {}).get(n) or {}).get('passed') else 'NOT qualified'}]" for n in d["registry"]["verifiers"]), "",
         "## Every unit", "", "| unit | status | deps | risk | per-verifier result (reproduced N of M recorded) | divergences left | open unknowns |", "|---|---|---|---|---|---|---|"]
    for r in U:
        reps = "<br>".join(f"{x['verifier']}: {x.get('reproduced')} of {x.get('total')}" + ("" if x.get("qualified") else " (UNQUALIFIED)") for x in r["reports"] if "error" not in x) or "none"
        dv = ", ".join(f"{k} x{v}" for k, v in r["divergences"].items()) or ("none recorded" if r["reports"] else "n/a")
        L.append(f"| {r['unit']} {r['name']} | {r['status']} | {', '.join(r['deps']) or '-'} | {', '.join(r['risk']) or '-'} | {reps} | {dv} | {sum(u.get('status') != 'resolved' for u in r['unknowns'])} |")
    L += ["", "## Blocked units"] + ([f"- **{r['unit']}**: {r['reason']}" for r in blk] or ["- none"])
    L += ["", "## Not started"] + ([f"- **{r['unit']}**: {r['why']}" for r in ns] or ["- none"])
    L += ["", "## Verified but not reviewed / other states"] + ([f"- **{r['unit']}**: {r['status']} - {r['why']}" for r in pend + other] or ["- none"])
    L += ["", "## Divergences left"] + ([f"- {r['unit']}: " + ", ".join(f"{k} x{v}" for k, v in r["divergences"].items()) for r in U if r["divergences"]] or ["- none recorded by any verifier (this says nothing about unrecorded behaviour)"])
    L += ["", "## Unknowns"] + ([f"- {r['unit']}: {u['text']}" + (" (resolved)" if u.get("status") == "resolved" else "") for r in U for u in r["unknowns"]] or ["- none recorded"])
    L += ["", "## What was NOT verified"]
    nv = [f"- {r['unit']}: no verification at all ({r['status'].lower()})" for r in U if r["status"] in ("BLOCKED", "NOT STARTED") or r["status"].startswith("IN PROGRESS")]
    nv += [f"- {r['unit']}: " + x for r in U for x in dict.fromkeys(r["not_covered"])]
    kinds = {n for r in U for x in r["reports"] for n in [x["verifier"]]}
    nv += [f"- verifiers that ran: {', '.join(sorted(kinds)) or 'none'}. Anything those do not exercise (e.g. UI/E2E flows if only a CLI tester ran, performance, concurrency, data migration, deployment, non-recorded inputs) is NOT verified."]
    nv += [f"- {r['unit']}: verifier report(s) from an unsandboxed verifier ({', '.join(x['verifier'] for x in r['reports'] if x.get('isolated') is False)}): the original ran without isolation" for r in U if any(x.get("isolated") is False for x in r["reports"])]
    L += nv
    L += ["", "## Items needing human attention"]
    att = [f"- review and merge: {r['unit']} (verified, gate passes)" for r in pend] + [f"- unblock or waive: {r['unit']} ({r['reason']})" for r in blk] + [f"- gate no longer passes / claim rejected: {r['unit']}: {r['why']}" for r in U if "GATE" in r["status"]]
    att += [f"- second sign-off required for risk-tagged unit {r['unit']} ({', '.join(set(r['risk']) & {'money', 'auth', 'data-migration'})})" for r in U if set(r["risk"]) & {"money", "auth", "data-migration"}]
    att += [f"- resolve unknown in {r['unit']}: {u['text']}" for r in U for u in r["unknowns"] if u.get("status") != "resolved"]
    if cfg.get("review_cmd"):
        att.append("- a person must replace the automated demo review before anything here is relied on")
    if ap and "auto-approve" in ap["mode"]:
        att.append("- the plan was auto-approved (tests/demos only): no human approved the plan")
    L += att or ["- none"]
    L += ["", "## Equivalence", "", "**Equivalence is not claimed for any unit or for the whole.** The evidence is the per-verifier 'N of M recorded behaviours reproduced' above, the spec and unknowns committed per unit, and the commit history (`git log --format='%h %an %s' main` and `unit/*`).", ""]
    return "\n".join(L)


def write_final_report(repo, log=print):
    repo = Path(repo)
    d = collect(repo)
    md = final_report_md(d)
    old = show(repo, f"origin/{MAIN}", "FINAL-REPORT.md")
    changed = old is None or old.decode() != md
    if changed:
        url = git(repo, "remote", "get-url", "origin")
        _main_commit(url, MAIN, lambda c: (c / "FINAL-REPORT.md").write_text(md), "convert: final report", [("Conv", "final-report")])
        if git(repo, "rev-parse", "--abbrev-ref", "HEAD") == MAIN:
            git(repo, "pull", "-q", "--ff-only", "origin", MAIN, check=False)
    log("[convert] FINAL-REPORT.md " + ("written to main" if changed else "unchanged"))
    return {"written": changed, "path": str(repo / "FINAL-REPORT.md"), "units": len(d["units"]), "reviewed": sum(r["status"].startswith("REVIEWED") and "NO LONGER" not in r["status"] for r in d["units"])}


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m lite.convert", description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("start")
    s.add_argument("--source", required=True)
    s.add_argument("--repo", required=True)
    s.add_argument("--target-stack", required=True)
    s.add_argument("--worker-cmd")
    s.add_argument("--verifier", nargs="+")
    s.add_argument("--parallel", type=int, default=1)
    s.add_argument("--auto-approve", action="store_true", help="tests/demos only; recorded as such in the approval commit and the final report")
    s.add_argument("--remote")
    s.add_argument("--registry", help="a verifiers.json to start from (custom verifiers)")
    s.add_argument("--review-cmd", help="demo only: command template that records a review (replaces the human)")
    s.add_argument("--timeout", type=float, default=600)
    s.add_argument("--retries", type=int, default=2)
    s.add_argument("--max-units", type=int, default=0)
    p = sp.add_parser("approve-plan")
    p.add_argument("--repo", required=True)
    p.add_argument("--approver")
    for n in ("run", "resume"):
        r = sp.add_parser(n)
        r.add_argument("--repo", required=True)
        r.add_argument("--worker-cmd")
        r.add_argument("--parallel", type=int)
    for n in ("status", "report"):
        sp.add_parser(n).add_argument("--repo", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "start":
            r = start(a.source, a.repo, a.target_stack, a.worker_cmd, a.verifier, a.parallel, a.auto_approve, a.remote, a.registry, a.review_cmd, a.timeout, a.retries, a.max_units, log=lambda s: print(s, file=sys.stderr))
            print(json.dumps({k: v for k, v in r.items() if k != "run"}, indent=1))
            if "run" in r:
                print(r["run"]["table"])
        elif a.cmd == "approve-plan":
            who = a.approver or git(a.repo, "config", "user.name", check=False)
            print(json.dumps(approve(a.repo, who, "human", log=lambda s: print(s, file=sys.stderr))))
        elif a.cmd in ("run", "resume"):
            r = run(a.repo, a.worker_cmd, a.parallel, log=lambda s: print(s, file=sys.stderr))
            print(r["table"])
            print(json.dumps(r["report"]))
        elif a.cmd == "status":
            print(status_text(collect(a.repo)), end="")
        elif a.cmd == "report":
            print(json.dumps(write_final_report(a.repo, log=lambda s: print(s, file=sys.stderr))))
    except ConvError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
