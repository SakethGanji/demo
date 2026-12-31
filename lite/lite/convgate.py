"""conv_gate (merge / work gate, usable as a CI check: `python -m lite.convgate --repo . --unit U`, exit 1 on failure), conv_pr (PR packet), conv_brief (worker brief).
The gate recomputes everything from the repo at a ref (counts from the report file itself, hashes, trailers, diff scan); it trusts no number stored in state.json."""
from __future__ import annotations
import json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from .convrepo import (ConvError, MERGED_STATES, CHECKLIST, STATES, _b, _chk, _ev, _wrap, audit_unit, base_ref, git, is_merged, load_plan, load_state, replay_into, _ref_reader, sha256,
                       show, unit_commits, ucfg_dir, parse_trailers)
from .ledger import Ledger

SECRET_NAME = r"(?:pass(?:word|wd)?|secret|token|api[_-]?key|private[_-]?key|credential|auth[_-]?key|access[_-]?key)"
KV_RX = re.compile(r"(?i)\b[\w.-]*" + SECRET_NAME + r"[\w.-]*[\"']?\s*[:=]\s*[\"']?([A-Za-z0-9+/_=.\-]{12,})")
SHAPES = [re.compile(p) for p in (r"AKIA[0-9A-Z]{16}", r"gh[pousr]_[A-Za-z0-9]{30,}", r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"xox[abp]-[A-Za-z0-9-]{20,}")]
PLACEHOLDER = re.compile(r"(?i)example|changeme|placeholder|dummy|xxxx|\$\{|<|redacted|\*\*\*|^env|getenv|from_env")


def scan_text(text):
    """-> list of (line_no, kind) for secret-shaped values (values are never returned)."""
    hits = []
    for n, line in enumerate(text.splitlines(), 1):
        for m in KV_RX.finditer(line):
            v = m.group(1)
            if PLACEHOLDER.search(v) or not (re.search(r"\d", v) and re.search(r"[A-Za-z]", v)):
                continue
            hits.append((n, "secret-named assignment"))
        for rx in SHAPES:
            if rx.search(line):
                hits.append((n, "token/key shape"))
    return hits


def changed_files(repo, base, ref):
    r = git(repo, "diff", "--name-only", "--diff-filter=AM", f"{base}...{ref}", check=False)
    out = r.stdout if hasattr(r, "stdout") else r
    return [l for l in out.splitlines() if l.strip()]


def scan_changed(repo, base, ref):
    findings, files = [], changed_files(repo, base, ref)
    tmp = Path(tempfile.mkdtemp(prefix="conv-scan-"))
    try:
        for f in files:
            blob = show(repo, ref, f)
            if blob is None or b"\0" in blob[:4096] or len(blob) > 2_000_000:
                continue
            dst = tmp / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(blob)
            for n, kind in scan_text(blob.decode("utf-8", "replace")):
                findings.append(f"{f}:{n} {kind}")
        try:                                                       # existing Lite scanner for script-like files (masked output)
            from .trackb_secrets import script_secrets
            r = script_secrets(str(tmp))
            for it in r.get("items") or []:
                if it.get("kind") == "secret" and it.get("confidence") in ("high", "medium") and not it.get("commented"):
                    findings.append(f"{it['file']}:{it['line']} script_secrets {it['name']} ({it['confidence']}, fp {it.get('fp')})")
        except Exception as e:                                       # scanner trouble must not silently pass the gate
            findings.append(f"script_secrets failed: {type(e).__name__}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return sorted(set(findings)), files


def gate(repo, uid, ref=None, threshold=1.0, stage="merge", main="main", remote="origin", allow_self_review=False, do_fetch=True):
    repo = Path(repo)
    if ref is None:
        ref = "HEAD"
    base = base_ref(repo, main, remote, do_fetch)
    checks = []

    def add(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})
    st = load_state(repo, uid, ref)
    if st is None:
        add("state.json exists", False, f"no conversion/units/{uid}/state.json at {ref}")
        return _gate_result(uid, ref, stage, checks)
    add("state.json exists", True)
    # 1. log consistency + ledger preconditions
    errs = audit_unit(repo, ref, uid)
    add("state history matches the commit log", not errs, "; ".join(errs[:4]))
    L = Ledger(":memory:")
    errs = replay_into(L, st, _ref_reader(repo, ref))
    add("ledger rules replay cleanly", not errs, "; ".join(errs[:4]))
    # 2. state level for the stage
    ok_state = STATES.index(st["state"]) >= STATES.index("verified") if stage == "work" else st["state"] in MERGED_STATES
    add(f"state is {'>= verified' if stage == 'work' else 'reviewed/approved'}", ok_state, f"state={st['state']}")
    if st.get("status") != "active":
        add("unit is active", False, f"status={st.get('status')}")
    # 3. difftest report: exists, hash, ratio, unknowns listed
    reps = st.get("reports", [])
    add("difftest report exists", bool(reps), "no report attached" if not reps else f"{len(reps)} report(s)")
    unit_commit_list = unit_commits(repo, ref, uid)
    for r in reps:
        blob = show(repo, ref, r["path"])
        if blob is None:
            add(f"report file {r['path']}", False, "missing at ref")
            continue
        add(f"report hash {r['path']}", sha256(blob) == r["sha256"], f"recorded {r['sha256'][:12]} actual {sha256(blob)[:12]}")
        trail = [t["Report"][0] for _, _, t in unit_commit_list if "Report" in t and t["Report"][0].startswith(r["path"] + " ")]
        add(f"report hash in commit trailer {r['path']}", bool(trail) and f"sha256:{sha256(blob)}" in trail[-1], trail[-1][:90] if trail else "no Report: trailer")
        try:
            d = json.loads(blob)
            rep, tot, c = int(d["reproduced"]), int(d["total"]), d["counts"]
        except (ValueError, KeyError, TypeError) as e:
            add(f"report parses {r['path']}", False, str(e))
            continue
        ratio = rep / tot if tot else 0.0
        add(f"reproduced >= {threshold:.0%} {r['path']}", ratio >= float(threshold), f"{rep} of {tot} recorded behaviours reproduced ({ratio:.1%})")
        left = tot - rep + c.get("UNRESOLVED", 0)
        if left or c.get("DIVERGENT") or c.get("UNRESOLVED"):
            add("remaining divergences/unresolved listed as unknowns", bool(st["unknowns"]), f"{c.get('DIVERGENT', 0)} divergent, {c.get('UNRESOLVED', 0)} unresolved; {len(st['unknowns'])} unknown(s) listed")
    # 3b. pluggable verifiers (only when the repo carries conversion/verifiers.json on main): schema-valid reports from QUALIFIED verifiers, every required verifier present
    from .verifiers import gate_checks
    for name, ok, detail in gate_checks(repo, ref, base, st, [(r, show(repo, ref, r["path"])) for r in reps]):
        add(name, ok, detail)
    # 4. secrets in changed files
    findings, files = scan_changed(repo, base, ref)
    add("no secret-shaped values in changed files", not findings, f"{len(files)} changed file(s); " + ("; ".join(findings[:5]) if findings else "clean"))
    # 5. review (merge stage)
    if stage == "merge":
        add("review checklist complete", all(st["checklist"].get(k) for k in CHECKLIST), "missing: " + ", ".join(k for k in CHECKLIST if not st["checklist"].get(k)) if not all(st["checklist"].get(k) for k in CHECKLIST) else "")
        rv = (st.get("reviewer") or "").strip()
        add("named reviewer recorded", bool(rv), rv or "none")
        by_state = {}
        for sha, au, tr in unit_commit_list:
            for s in tr.get("State", []):
                by_state[s] = (sha, au, tr)
        rev, work = by_state.get("reviewed") or by_state.get("approved"), by_state.get("rewritten")
        if rv and rev:
            add("reviewer trailer on the review commit", rv in rev[2].get("Reviewer", []), f"trailers={rev[2].get('Reviewer')}")
            if work:
                same = rev[1] == work[1] or rv == work[1]
                add("reviewer differs from the author of the rewrite", (not same) or allow_self_review, f"rewrite author {work[1]!r}, review commit author {rev[1]!r}, reviewer {rv!r}")
    # 6. dependencies merged
    pl = load_plan(repo, base)
    deps = next((u.get("deps", []) for u in pl["units"] if u["id"] == uid), st.get("deps", []))
    bad = [d for d in deps if not is_merged(load_state(repo, d, base))]
    add("declared dependencies merged into main", not bad, f"not merged: {bad}" if bad else f"{len(deps)} dependency(ies) merged")
    return _gate_result(uid, ref, stage, checks)


def _gate_result(uid, ref, stage, checks):
    ok = all(c["ok"] for c in checks)
    return {"ok": ok, "unit": uid, "ref": ref, "stage": stage, "checks": checks, "failed": [c for c in checks if not c["ok"]]}


def conv_gate(repo, unit, ref=None, threshold="1.0", stage="merge", main="main", allow_self_review=None):
    """Pre-merge / CI gate for one unit at a ref (default HEAD). stage=merge (reviewed, reviewer + checklist) | work (>= verified). Fails unless: difftest report present with matching hash (file, state and commit trailer),
    reproduced% >= threshold with leftovers listed as unknowns, no secret-shaped values in files changed vs main, checklist complete, named reviewer different from the rewrite author, dependencies merged, log consistent."""
    def run():
        d = gate(_chk(repo), unit, ref, float(threshold), stage, main, allow_self_review=_b(allow_self_review))
        return d
    r = _wrap("conv_gate", dict(repo=repo, unit=unit, ref=ref, stage=stage), run, lambda d: ("PASS " if d["ok"] else "FAIL ") + f"{d['unit']}: {len(d['checks']) - len(d['failed'])}/{len(d['checks'])} checks" + ("; failed: " + ", ".join(c["check"] for c in d["failed"]) if d["failed"] else ""))
    return r


# ---------------------------------------------------------------- PR packet
def pr_body(repo, uid, ref, base):
    st = load_state(repo, uid, ref)
    if st is None:
        raise ConvError(f"no state for {uid} at {ref}")
    spec = [l for l in git(repo, "ls-tree", "-r", "--name-only", ref, "--", f"{ucfg_dir(uid)}/spec").splitlines() if l]
    L = [f"## Unit `{uid}` - {st.get('name', uid)}", "", f"State: **{st['state']}**. Risk tags: {', '.join(st['risk']) or 'none'}. Depends on: {', '.join(st['deps']) or 'none (leaf)'}. Files: {len(st['files'])}.", "",
         "> **Equivalence is NOT claimed.** The numbers below are N of M *recorded* behaviours reproduced by the rewrite; anything not recorded is unknown.", "", "### Spec and evidence"]
    L += [f"- spec: `{s}`" for s in spec] or ["- (no spec files committed)"]
    L += [f"- {e['text']}  `[{e['evidence']}]`" for e in st["evidence"]] or ["- (no evidence-backed claims recorded)"]
    L += ["", "### Difftest"]
    ratios = []
    for r in st["reports"]:
        blob = show(repo, ref, r["path"])
        d = json.loads(blob) if blob else {}
        c = d.get("counts", {})
        ratios.append((d.get("reproduced"), d.get("total")))
        L += [f"- `{r['path']}` ({r['kind']}, sha256 `{r['sha256'][:16]}`): **{d.get('reproduced')} of {d.get('total')} recorded behaviours reproduced**; {c.get('DIVERGENT', 0)} divergent, {c.get('UNRESOLVED', 0)} unresolved"]
        if d.get("divergence_classes"):
            L.append(f"  - divergences left: {', '.join(f'{k} x{v}' for k, v in d['divergence_classes'].items())}")
        L += [f"  - not covered: {x}" for x in (d.get("not_covered") or [])[:6]]
    if not st["reports"]:
        L.append("- NO difftest report attached")
    L += ["", "### Open unknowns"]
    L += [f"- [{'x' if u.get('status') == 'resolved' else ' '}] {u['text']}" + (f" (resolved: {u.get('resolution')})" if u.get("resolution") else "") for u in st["unknowns"]] or ["- none listed"]
    L += ["", "### Risk tags", ", ".join(st["risk"]) or "none"]
    if set(st["risk"]) & {"money", "auth", "data-migration"}:
        L.append("(second sign-off required for money/auth/data-migration)")
    L += ["", "### Review checklist"] + [f"- [{'x' if st['checklist'].get(k) else ' '}] {k.replace('_', ' ')}" for k in CHECKLIST]
    L += ["", f"Reviewer: {st.get('reviewer') or '(none yet)'}", "", "### Audit trail", "Transitions are commits with `Unit:` / `State:` / `Report:` trailers on this branch: `git log --format='%h %an %s' " + f"{base}..{ref}`", ""]
    title = f"conv({uid}): {st.get('name', uid)}" + (f" - {ratios[0][0]} of {ratios[0][1]} recorded behaviours reproduced" if ratios and ratios[0][1] is not None else "")
    return title, "\n".join(L)


def pr(repo, uid, ref=None, out=None, create=False, github_repo=None, base="main", main="main"):
    repo = Path(repo)
    ref = ref or "HEAD"
    title, body = pr_body(repo, uid, ref, base)
    out = Path(out) if out else Path(tempfile.gettempdir()) / f"conv-pr-{uid}.md"
    out.write_text(f"# {title}\n\n{body}")
    res = {"title": title, "body_file": str(out), "created": False, "dry_run": not create}
    if not create:
        return res
    allowed = os.environ.get("CONV_ALLOWED_GITHUB_REPO", "")
    if not github_repo or github_repo != allowed:
        raise ConvError("PR creation refused: github_repo must be named AND equal to the operator's CONV_ALLOWED_GITHUB_REPO env var")
    if os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get("CONV_NO_NETWORK"):
        raise ConvError("PR creation refused in test mode")
    r = subprocess.run(["gh", "api", "-X", "POST", f"repos/{github_repo}/pulls", "-f", f"title={title}", "-f", f"head=unit/{uid}", "-f", f"base={base}", "-f", f"body={body}", "--jq", ".html_url"],
                       capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise ConvError("gh api failed: " + r.stderr.strip()[:300])
    res.update(created=True, url=r.stdout.strip())
    return res


def conv_pr(repo, unit, ref=None, out=None, create=None, github_repo=None, base="main"):
    """PR packet for a unit: title + markdown body (spec/evidence links, 'N of M recorded behaviours reproduced', divergences left, open unknowns, risk tags, review checklist, equivalence-NOT-claimed statement).
    Default is a dry run writing the body to `out`. Real creation needs create=true AND github_repo=owner/name that equals env CONV_ALLOWED_GITHUB_REPO; uses `gh api` REST only (never gh pr / GraphQL)."""
    return _wrap("conv_pr", dict(repo=repo, unit=unit, ref=ref, create=create), lambda: pr(_chk(repo), unit, ref, out, _b(create), github_repo, base), lambda d: f"{'created ' + d['url'] if d['created'] else 'dry run'}: {d['title']} -> {d['body_file']}")


# ---------------------------------------------------------------- brief
def brief(repo, uid, out=None, ref=None, feedback=None, main="main"):
    repo = Path(repo)
    ref = ref or "HEAD"
    st = load_state(repo, uid, ref)
    if st is None:
        raise ConvError(f"no state for {uid}")
    pb = st.get("playbook") or "loop.md"
    base = base_ref(repo, main, do_fetch=False)
    deps = []
    for d in st["deps"]:
        ds = load_state(repo, d, base)
        deps.append(f"- {d}: {ds['state'] if ds else '?'} on {main}" + ("" if is_merged(ds) else "  (NOT merged - should not be claimed)"))
    py = f"{sys.executable} -m lite"
    L = [f"# Brief: unit {uid} ({st.get('name', uid)})", "", f"You are converting ONE unit. Follow `lite/playbooks/loop.md` and the stack playbook `lite/playbooks/{pb}`. Work only on branch `unit/{uid}` in this clone.", "",
         f"- state now: **{st['state']}**; risk tags: {', '.join(st['risk']) or 'none'}; loc: {st.get('loc')}", "- files (source to convert):"] + [f"  - `{f}`" for f in st["files"][:60]]
    L += ["- dependencies (public signatures only):"] + (deps or ["  - none (leaf)"])
    if st["unknowns"]:
        L += ["- recorded unknowns:"] + [f"  - {u['text']}" for u in st["unknowns"]]
    if feedback:
        L += ["", "## Previous attempt FAILED the gate - fix these first", feedback]
    from .verifiers import load_registry, required_for, load_plan_stack
    reg = load_registry(repo, base)
    if reg:
        need = required_for(reg, st["risk"], load_plan_stack(repo, base))
        L += ["", "## Verifiers (pluggable; docs/VERIFIER-CONTRACT.md)", f"- REQUIRED for this unit: {', '.join(need)}. The gate rejects reports from verifiers that are not qualified in `conversion/verifiers.json` on main.",
              f"- write ORIGINAL/REWRITE spec JSON + a cases file, then: `{py}.verifiers run --repo . --unit {uid} --original O.json --rewrite R.json --cases C.json --out work/rep`",
              f"- commit each produced report: `{py} conv_advance --repo . --unit {uid} --report work/rep/report-NAME.json --kind NAME` (before the final `--to verified`, which takes the last report)"]
    try:
        L += ["", f"- source root of the original application: `{load_plan(repo, base).get('root')}`"]
    except ConvError:
        pass
    L += ["", "## Rules", "- Never write 'equivalent'. Write 'N of M recorded behaviours reproduced'; anything unobserved is an unknown.", "- No credentials in files, specs or commit messages.",
          "- Run the original ONLY inside difftest's sandbox (`difftest --op selfcheck` first).", "", "## Commit each transition (ONE commit per transition; spec/report/rewrite files in the working tree go into that commit)",
          f"```\n{py} conv_advance --repo . --unit {uid} --to analyzed --claim \"<fact>\" --evidence <evidence id>   # evidence/unknowns can be added with any transition\n"
          f"{py} conv_advance --repo . --unit {uid} --to specified      # spec in conversion/units/{uid}/spec/*.md, every line [evidence id] or [UNKNOWN]\n"
          f"{py} conv_advance --repo . --unit {uid} --to rewritten\n"
          f"{py} conv_advance --repo . --unit {uid} --unknown \"<what was not observed>\"\n"
          f"{py} conv_advance --repo . --unit {uid} --to verified --report PATH/report.json --push true\n```",
          "", "## Record and verify with difftest", f"```\n{py} difftest --op record --config CFG.json --cases CASES.json --out work/rec\n{py} difftest --op replay --config CFG.json --oracle work/rec/oracle.json --rewrite <your rewrite> --out work/rep\n```",
          "`verified` is refused unless the report's reproduced/total meets the threshold and leftovers are classified. After `verified` STOP: a named human reviewer moves it to `reviewed` (you must not).", "",
          f"Done = state `verified` committed and pushed to `unit/{uid}`. If blocked after 3 repair attempts: `{py} conv_advance --repo . --unit {uid} --status blocked --reason \"...\"` and exit non-zero."]
    text = "\n".join(L) + "\n"
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(text)
    return {"unit": uid, "brief": str(out) if out else None, "playbook": pb, "text": text if not out else None, "chars": len(text)}


def conv_brief(repo, unit, out=None, ref=None, feedback=None):
    """Worker brief for a unit (markdown): files, deps and whether merged, risk tags, playbook path, difftest record/replay commands and how to commit each state transition. Written to `out` (or returned inline)."""
    return _wrap("conv_brief", dict(repo=repo, unit=unit, out=out), lambda: brief(_chk(repo), unit, out, ref, feedback), lambda d: f"brief for {d['unit']} ({d['chars']} chars) -> {d['brief'] or 'inline'}")


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="conv gate as a CI check (exit 1 on failure)")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--unit")
    ap.add_argument("--ref", default="HEAD")
    ap.add_argument("--stage", default="merge")
    ap.add_argument("--threshold", type=float, default=1.0)
    a = ap.parse_args(argv)
    uid = a.unit or re.sub(r"^unit/", "", os.environ.get("GITHUB_HEAD_REF") or git(a.repo, "rev-parse", "--abbrev-ref", "HEAD"))
    d = gate(a.repo, uid, a.ref, a.threshold, a.stage)
    for c in d["checks"]:
        print(("PASS " if c["ok"] else "FAIL ") + c["check"] + (f" - {c['detail']}" if c["detail"] else ""))
    print("GATE " + ("PASS" if d["ok"] else "FAIL"), uid)
    return 0 if d["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
