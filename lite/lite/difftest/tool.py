"""Registry tool `difftest` (one line in lite/tools.py). Ops: selfcheck | harvest | record | replay | run | report.
A config is a JSON file (see docs/DIFFTEST-USAGE.md): name, adapter (http|cli|bytes), root, orig{argv,cwd,port}, rewrite{call,strip,...}, normalise[], compare[], limits."""
from __future__ import annotations
import json
from pathlib import Path


def difftest(op="selfcheck", config=None, golden=None, cases=None, oracle=None, rewrite=None, out=None, app=None, corpus=None, generate=None, audit=None):
    """Differential verification: run the ORIGINAL only inside the unshare sandbox (user+mount+net+pid ns, no network, read-only root, tmpfs scratch, rlimits, audit log), record its behaviour as a
    content-addressed oracle, replay a REWRITE (module path) and report EXACT / NORMALISED_EQUAL / DIVERGENT / UNRESOLVED per case. ops: selfcheck (canary: sandbox must isolate or nothing runs) |
    harvest (golden=GOLDEN.md, corpus=dir holding delivered/, app=subdir, generate=N boundary cases per seed -> cases=out json) | record (config, cases, out=dir) | replay (config, oracle, rewrite, out=dir) |
    run (record + replay). Says 'N of M recorded behaviours reproduced', never 'equivalent'."""
    from lite.common import make_evidence
    from . import runner, harvest, sandbox
    outd = Path(out or ".")
    if op == "selfcheck":
        r = sandbox.selfcheck(force=True)
        return make_evidence("difftest", engine="unshare", params={"op": op}, summary=f"sandbox isolation {'OK' if r['ok'] else 'FAILED (nothing will run)'}", data=r)
    if op == "harvest":
        cs = harvest.harvest_golden(golden, corpus, app)
        if generate:
            cs += harvest.mutate_cases(cs, max_per_seed=int(generate))
        harvest.save_cases(cases or outd / f"{app}-cases.json", cs)
        return make_evidence("difftest", engine="harvest", params={"op": op, "golden": golden}, summary=f"{len(cs)} cases written to {cases or outd / (app + '-cases.json')}", data={"cases": len(cs)})
    cfg = json.loads(Path(config).read_text())
    if op in ("record", "run"):
        orc, p = runner.record(cfg, harvest.load_cases(cases), outd, audit)
        if op == "record":
            return make_evidence("difftest", engine="unshare", params={"op": op}, summary=f"oracle {orc['oracle_id']} with {len(orc['cases'])} cases -> {p}", data={"oracle": p})
    else:
        orc = json.loads(Path(oracle).read_text())
    rep = runner.replay(cfg, orc, rewrite, audit)
    outd.mkdir(parents=True, exist_ok=True)
    jp, mp = outd / f"report-{cfg['name']}.json", outd / f"report-{cfg['name']}.md"
    jp.write_text(json.dumps(rep, indent=1, sort_keys=True))
    mp.write_text(runner.to_markdown(rep))
    return make_evidence("difftest", engine="unshare", params={"op": op}, summary=rep["statement"], data={"report_json": str(jp), "report_md": str(mp), "counts": rep["counts"], "classes": rep["divergence_classes"],
                         "verdict_digest": rep["verdict_digest"]}, limitations=rep["not_covered"])
