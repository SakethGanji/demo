"""difftest orchestration: record (original, sandbox, twice) -> oracle file; replay (rewrite, sandbox) -> compare -> report (JSON + Markdown).
The report never says 'equivalent': it says 'N of M recorded behaviours reproduced' and lists what was not covered."""
from __future__ import annotations
import hashlib, json, os, sys, time
from collections import Counter
from pathlib import Path
from .sandbox import Sandbox, selfcheck
from .compare import judge, fields_of

DRIVER = str(Path(__file__).with_name("driver.py"))
NOT_COVERED = ["only the recorded/generated inputs were run; behaviour on any other input is unknown", "stderr, response headers and timing are not compared unless configured",
               "no database/file side-effects, concurrency, or wall-clock dependence (time is not frozen); state is carried only through the case order",
               "the original ran in one sandbox build: environment-specific behaviour (locale, TZ=UTC, empty HOME) is what was recorded"]


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def make_sandbox(cfg, audit=None):
    lim = cfg.get("limits", {})
    return Sandbox(cpu_s=lim.get("cpu_s", 300), fsize_mb=lim.get("fsize_mb", 2048), nofile=lim.get("nofile", 1024), mem_mb=lim.get("mem_mb"), wall_s=lim.get("wall_s", 600),
                   audit=audit, env=cfg.get("sandbox_env"), overlay=cfg.get("overlay"))


def run_side(cfg, cases, side, sb, module=None):
    app = {"root": cfg["root"], "orig": cfg.get("orig"), "rewrite": {**cfg.get("rewrite", {}), **({"module": str(module)} if module else {})}}
    ct = cfg.get("case_timeout", 30)
    spec = {"side": side, "adapter": cfg["adapter"], "app": app, "cases": cases, "case_timeout": ct}
    r = sb.run([sys.executable, "-I", DRIVER], cwd=cfg["root"], stdin=json.dumps(spec).encode(), wall_s=min(3000, 60 + len(cases) * (ct + 2) + cfg.get("orig", {}).get("ready_s", 30) + (8 * ct if cfg["adapter"] == "jsonl_cmd" else 0)), label=f"{side}:{cfg['name']}")
    try:
        d = json.loads(r.out.decode().strip().splitlines()[-1])
    except (ValueError, IndexError):
        d = {"results": [{"id": c["id"], "out": None, "error": f"driver failed rc={r.code} timed_out={r.timed_out} stderr={r.err.decode(errors='replace')[-200:]}", "elapsed": 0} for c in cases], "info": {"driver_failed": True}}
    d["wall"] = r.wall
    return d


def record(cfg, cases, out_dir, audit=None, runs=2):
    """Run the ORIGINAL `runs` times in fresh sandboxes; store run 1 as the oracle plus the flake data. Returns (oracle dict, path)."""
    ids = [c["id"] for c in cases]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate case ids: " + str([i for i in set(ids) if ids.count(i) > 1][:5]))
    sb = make_sandbox(cfg, audit)
    chk = selfcheck(sb)
    if not chk["ok"]:
        raise RuntimeError("sandbox self-check failed; refusing to execute the original")
    ds = [run_side(cfg, cases, "original", sb) for _ in range(runs)]
    entries = []
    for i, c in enumerate(cases):
        e = {"case": c, "run1": ds[0]["results"][i]}
        if runs > 1:
            e["run2"] = ds[1]["results"][i]
        entries.append(e)
    body = {"app": cfg["name"], "adapter": cfg["adapter"], "cases": entries, "config_sha": sha(canon({k: v for k, v in cfg.items() if k not in ("limits",)}))}
    strip = lambda r: {k: v for k, v in r.items() if k != "elapsed"}      # timings are recorded but are not part of the content address
    oid = sha(canon({**body, "cases": [{k: (strip(v) if isinstance(v, dict) and k != "case" else v) for k, v in e.items()} for e in entries]}))[:16]
    exp = [(c["id"], c["expected"]) for c in cases if "expected" in c]
    xc = None
    if exp:      # cross-check of the fresh original recording against an externally supplied `expected` (informational: the oracle is always the fresh recording)
        byid = {e["case"]["id"]: e["run1"] for e in entries}
        def same(i, x):
            try:
                return canon(json.loads(byid[i]["out"]["resp"])) == canon(x)
            except Exception:
                return False
        bad = [i for i, x in exp if not same(i, x)]
        xc = {"checked": len(exp), "mismatch": len(bad), "mismatch_ids": bad[:20]}
    oracle = {"oracle_id": oid, **body, "meta": {"expected_crosscheck": xc, "runs": runs, "sandbox": {"flags": chk["flags"], "canary": chk["canary"]}, "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "wall": [d["wall"] for d in ds]}}
    p = Path(out_dir) / f"oracle-{cfg['name']}-{oid}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(oracle, indent=1, sort_keys=True))
    return oracle, str(p)


def replay(cfg, oracle, module, audit=None, gen_cases=None):
    """Run the REWRITE (sandboxed) on the oracle's cases and judge each. gen_cases are not needed: they were recorded into the oracle."""
    sb = make_sandbox(cfg, audit)
    chk = selfcheck(sb)
    if not chk["ok"]:
        raise RuntimeError("sandbox self-check failed; refusing to execute the rewrite")
    cases = [e["case"] for e in oracle["cases"]]
    rw = run_side(cfg, cases, "rewrite", sb, module=module)
    byid = {r["id"]: r for r in rw["results"]}
    res = [judge(e["case"], cfg["adapter"], cfg, e["run1"], e.get("run2"), byid.get(e["case"]["id"])) for e in oracle["cases"]]
    return build_report(cfg, oracle, module, res, chk, audit, rw)


def build_report(cfg, oracle, module, res, chk, audit, rw):
    cnt = Counter(r["verdict"] for r in res)
    total = len(res)
    repro = cnt["EXACT"] + cnt["NORMALISED_EQUAL"]
    classes = Counter(c for r in res for c in r.get("classes", []))
    prov = Counter(r["provenance"].split(":")[0] for r in res)
    rep = {"tool": "difftest", "schema": 1, "app": cfg["name"], "oracle_id": oracle["oracle_id"], "rewrite": {"module": str(module), "sha256": sha(Path(module).read_bytes()) if module and Path(module).exists() else None},
           "statement": f"{repro} of {total} recorded behaviours reproduced ({cnt['DIVERGENT']} divergent, {cnt['UNRESOLVED']} unresolved); not a proof of equivalence",
           "counts": {k: cnt.get(k, 0) for k in ("EXACT", "NORMALISED_EQUAL", "DIVERGENT", "UNRESOLVED")}, "reproduced": repro, "total": total,
           "reproduced_ratio": round(repro / total, 4) if total else None, "decided": total - cnt["UNRESOLVED"], "divergence_classes": dict(classes), "case_sources": dict(prov),
           "compared_fields": fields_of(cfg["adapter"], cfg), "normalise_rules": cfg.get("normalise", []),
           "sandbox": {"flags": chk["flags"], "canary": chk["canary"], "audit_log": str(audit) if audit else None, "recorded": oracle["meta"]["sandbox"]},
           "not_covered": NOT_COVERED + ([f"{cnt['UNRESOLVED']} case(s) UNRESOLVED (original flaky/crashed/timeout): excluded from any claim"] if cnt["UNRESOLVED"] else []),
           "cases": res}
    iso = (rw or {}).get("info", {}).get("isolation_events")
    if iso:
        rep["isolation_events"] = iso
        rep["not_covered"].append(f"{len(iso)} batch hang/crash isolation step(s): the batch process was restarted, state carried inside one process was reset at each restart")
    rep["verdict_digest"] = sha(canon([[r["id"], r["verdict"], r.get("classes"), r.get("fields")] for r in res]))
    return mask_report(rep)


def mask_report(rep):
    """Secret-shaped values in diffs / reasons are masked with the shared masking module (best effort, like every Lite output)."""
    from lite.masking import mask_text
    for r in rep["cases"]:
        for k in ("diffs",):
            if k in r:
                r[k] = {f: mask_text(v) for f, v in r[k].items()}
        for k in ("error", "reason"):
            if k in r:
                r[k] = mask_text(str(r[k]))
    return rep


def to_markdown(rep, limit=40):
    L = [f"# difftest report: {rep['app']}", "", f"**{rep['statement']}**", "", f"- oracle `{rep['oracle_id']}`; rewrite sha256 `{(rep['rewrite']['sha256'] or '-')[:16]}`; verdict digest `{rep['verdict_digest'][:16]}`",
         f"- counts: " + ", ".join(f"{k}={v}" for k, v in rep["counts"].items()), f"- compared fields: {', '.join(rep['compared_fields'])}; normalisers: {', '.join(rep['normalise_rules']) or 'none'}",
         f"- case sources: {rep['case_sources']}", f"- sandbox: `unshare {rep['sandbox']['flags']}`; canary {json.dumps(rep['sandbox']['canary'])}", ""]
    bad = [c for c in rep["cases"] if c["verdict"] in ("DIVERGENT", "UNRESOLVED")]
    if rep["divergence_classes"]:
        L += ["## Divergence classes", ""] + [f"- {k}: {v}" for k, v in sorted(rep["divergence_classes"].items())] + [""]
    if bad:
        L += [f"## Divergent / unresolved cases (first {limit} of {len(bad)})", ""]
        for c in bad[:limit]:
            L.append(f"- `{c['id']}` {c['verdict']} {c.get('classes') or c.get('reason', '')} ({c['provenance']})")
            for f, d in (c.get("diffs") or {}).items():
                L += [f"  - {f}:", "    ```", *("    " + x for x in d.splitlines()), "    ```"]
            if c.get("error"):
                L.append(f"  - rewrite error: {c['error']}")
        L.append("")
    L += ["## Not covered", ""] + [f"- {x}" for x in rep["not_covered"]]
    return "\n".join(L) + "\n"
