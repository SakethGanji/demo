"""conv_driver: loop over a conversion repo's units with a pluggable WORKER COMMAND TEMPLATE (any CLI; nothing is hardcoded).
For each unit: conv_next -> conv_claim (in its own fresh clone) -> conv_brief -> run the worker (timeout) -> push -> gate (work stage) -> retry up to N with the gate feedback in the brief
-> else release + block. State lives only in the repo (remote branches + commits), so a restarted driver with the same --owner resumes its own claims and takes over stale ones.
Template placeholders: {unit} {brief} {repo} {playbook} {owner} (values are shell-quoted, the template is split with shlex, no shell involved). Env also carries CONV_UNIT/CONV_BRIEF/CONV_REPO/CONV_PYTHON.
merge=none (default): stop at 'verified, branch pushed' (humans review + merge the PR). merge=local: POC/demo only; with review_cmd (a command that records the human review) the driver merges unit/<id> into main of the (local) remote."""
from __future__ import annotations
import concurrent.futures as cf, json, os, shlex, shutil, signal, socket, subprocess, sys, time
from pathlib import Path
from .convrepo import ConvError, STATES, _b, _ev, _wrap, claim, git, has_remote, load_state, merge_local, next_units, release, unit_table, is_merged
from .convgate import brief, gate, pr

LITE_ROOT = Path(__file__).resolve().parent.parent


def run_cmd(template, values, cwd, timeout, extra_env=None):
    argv = shlex.split(template.format(**{k: shlex.quote(str(v)) for k, v in values.items()}))
    env = {**os.environ, "CONV_PYTHON": sys.executable, "PYTHONPATH": str(LITE_ROOT) + os.pathsep + os.environ.get("PYTHONPATH", ""), **{f"CONV_{k.upper()}": str(v) for k, v in values.items()}, **(extra_env or {})}
    p = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        out, _ = p.communicate(timeout=timeout)
        return p.returncode, out[-4000:], False
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, _ = p.communicate()
        return -9, (out or "")[-2000:], True


def _push(clone, uid):
    return git(clone, "push", "-q", "origin", f"HEAD:refs/heads/unit/{uid}", check=False).returncode == 0


def process_unit(uid, clone, o):
    """One unit in its own clone. -> result dict {unit, outcome, attempts, note}"""
    t0, feedback, attempts, note = time.time(), None, 0, ""
    g = gate(clone, uid, "HEAD", o["threshold"], "work", o["main"], do_fetch=True)            # resume: already good?
    for attempt in range(1, o["retries"] + 2):
        if g["ok"]:
            break
        attempts = attempt
        bf = Path(o["workdir"]) / "briefs" / f"{uid}.md"
        brief(clone, uid, bf, "HEAD", feedback, o["main"])
        rc, out, timed_out = run_cmd(o["worker"], {"unit": uid, "brief": bf, "repo": clone, "playbook": LITE_ROOT / "playbooks" / "loop.md", "owner": o["owner"]}, clone, o["timeout"])
        _push(clone, uid)
        g = gate(clone, uid, "HEAD", o["threshold"], "work", o["main"], do_fetch=True)
        if not g["ok"]:
            feedback = f"worker rc={rc}{' (timed out)' if timed_out else ''}; gate failures:\n" + "\n".join(f"- {c['check']}: {c['detail']}" for c in g["failed"]) + (f"\nworker output tail:\n{out[-800:]}" if rc else "")
            note = feedback.splitlines()[1][:90] if len(feedback.splitlines()) > 1 else feedback[:90]
    if not g["ok"]:
        rel = release(clone, uid, o["owner"], block=True, reason=(feedback or "gate failed")[:300], main=o["main"])
        return {"unit": uid, "outcome": "blocked", "attempts": attempts, "note": note, "secs": time.time() - t0}
    _push(clone, uid)
    outcome = "verified (branch pushed, awaiting review/PR)"
    pr_file = Path(o["workdir"]) / "pr" / f"{uid}.md"
    pr_file.parent.mkdir(parents=True, exist_ok=True)
    pr(clone, uid, "HEAD", pr_file, False, None, o["main"], o["main"])
    if o.get("review_cmd"):
        rc, out, _ = run_cmd(o["review_cmd"], {"unit": uid, "repo": clone, "owner": o["owner"], "brief": pr_file, "playbook": ""}, clone, o["timeout"])
        _push(clone, uid)
        mg = gate(clone, uid, "HEAD", o["threshold"], "merge", o["main"], do_fetch=True)
        if mg["ok"] and o["merge"] == "local":
            merge_local(clone, uid, o["main"])
            outcome = "merged into main (local)"
        elif mg["ok"]:
            outcome = "reviewed (merge gate passed; open the PR)"
        else:
            outcome = "verified; merge gate FAILED"
            note = "; ".join(f"{c['check']}" for c in mg["failed"])[:90]
    return {"unit": uid, "outcome": outcome, "attempts": attempts, "note": note, "secs": time.time() - t0}


def table(rows):
    w = [max(len(str(r[i])) for r in rows) for i in range(len(rows[0]))]
    return "\n".join(" | ".join(str(c).ljust(w[i]) for i, c in enumerate(r)) for r in rows)


def driver(remote, worker, workdir, owner=None, parallel=1, max_units=0, timeout=600.0, retries=2, ttl=3600.0, threshold=1.0, merge="none", review_cmd=None, main="main", log=print):
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    owner = owner or f"driver-{socket.gethostname()}"
    if merge not in ("none", "local"):
        raise ConvError("merge must be none|local")
    if merge == "local" and str(remote).startswith(("http://", "https://", "git@", "ssh://")):
        raise ConvError("merge=local is for local bare remotes only")
    control = workdir / "control"
    if not control.exists():
        subprocess.run(["git", "clone", "-q", str(remote), str(control)], check=True, capture_output=True)
    o = dict(worker=worker, workdir=str(workdir), owner=owner, timeout=float(timeout), retries=int(retries), threshold=float(threshold), merge=merge, review_cmd=review_cmd, main=main)
    done, inflight, results, started, lost = {}, {}, [], 0, 0
    ex = cf.ThreadPoolExecutor(max_workers=max(1, int(parallel)))
    try:
        while True:
            while len(inflight) < int(parallel) and (not int(max_units) or started < int(max_units)):
                cands = [c for c in next_units(control, owner, float(ttl), main) if c["unit"] not in done and c["unit"] not in inflight.values()]
                picked = None
                for c in cands:
                    clone = workdir / "w" / owner / c["unit"]
                    shutil.rmtree(clone, ignore_errors=True)
                    clone.parent.mkdir(parents=True, exist_ok=True)
                    subprocess.run(["git", "clone", "-q", str(remote), str(clone)], check=True, capture_output=True)
                    r = claim(clone, c["unit"], owner, float(ttl), main)
                    if r["won"]:
                        picked = (c["unit"], clone, r)
                        break
                    lost += 1
                    shutil.rmtree(clone, ignore_errors=True)
                if not picked:
                    break
                started += 1
                log(f"[driver {owner}] claimed {picked[0]}" + (f" ({picked[2]['resumed']})" if picked[2].get("resumed") else ""))
                inflight[ex.submit(process_unit, picked[0], picked[1], o)] = picked[0]
            if not inflight:
                break
            fin, _ = cf.wait(list(inflight), return_when=cf.FIRST_COMPLETED)
            for f in fin:
                uid = inflight.pop(f)
                try:
                    r = f.result()
                except Exception as e:                      # a crash in the driver's handling of one unit must not kill the loop
                    r = {"unit": uid, "outcome": f"error {type(e).__name__}", "attempts": 0, "note": str(e)[:90], "secs": 0}
                done[uid] = r
                results.append(r)
                log(f"[driver {owner}] {uid}: {r['outcome']}")
    finally:
        ex.shutdown(wait=True)
    base = f"origin/{main}"
    git(control, "fetch", "-q", "--prune", "origin", "+refs/heads/*:refs/remotes/origin/*")
    units, order, depth, states = unit_table(control, base)
    heads = git(control, "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin/unit/").splitlines()
    rows = [("unit", "deps", "main state", "claimed", "this run", "attempts")]
    for uid in sorted(units, key=lambda i: (depth[i], order[i])):
        r = done.get(uid)
        rows.append((uid, ",".join(units[uid].get("deps", [])) or "-", states[uid]["state"] + ("/" + states[uid]["status"] if states[uid]["status"] != "active" else ""), "yes" if f"origin/unit/{uid}" in heads else "", r["outcome"] if r else "", r["attempts"] if r else ""))
    return {"owner": owner, "units_started": started, "claims_lost": lost, "results": results, "table": table(rows), "merged": sum(is_merged(s) for s in states.values()), "total": len(units)}


def conv_driver(remote, worker, workdir, owner=None, parallel="1", max_units="0", timeout="600", retries="2", ttl="3600", threshold="1.0", merge="none", review_cmd=None, main="main"):
    """Drive a conversion repo unit by unit: pick next (deps merged, leaves first), claim, brief, run `worker` (command template with {unit} {brief} {repo} {playbook} {owner}; told to follow lite/playbooks/loop.md), wait (timeout s),
    gate the worker's commits, retry up to `retries`, else release+block. parallel=K workers (each in its own clone), max_units limit, resume after a crash (same `owner`; re-reads repo state only).
    remote = the (bare) remote of the conversion repo; workdir holds the clones. merge=none stops at verified+pushed; merge=local (+review_cmd) is demo-only. Prints a progress table."""
    return _wrap("conv_driver", dict(remote=remote, worker=worker, owner=owner), lambda: driver(remote, worker, workdir, owner, int(parallel), int(max_units), float(timeout), int(retries), float(ttl), float(threshold), merge, review_cmd, main, log=lambda s: print(s, file=sys.stderr)),
                 lambda d: f"{d['units_started']} unit(s) started, {d['merged']}/{d['total']} merged; " + ", ".join(f"{r['unit']}={r['outcome'].split(' ')[0]}" for r in d["results"]))
