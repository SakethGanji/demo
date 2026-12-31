"""Pluggable verifier contract (docs/VERIFIER-CONTRACT.md): registry, report schema validation, runner, qualification, and the gate hook.
A verifier is ANY executable invoked as   VERIFIER --original SPEC.json --rewrite SPEC.json --cases CASES.json --out REPORT.json
and writes a report that follows the difftest report schema (per-case verdicts EXACT / NORMALISED_EQUAL / DIVERGENT / UNRESOLVED, counts, not_covered, sandbox, tool name+version+hash).
It never claims equivalence. A verifier's reports are only accepted by the gate after it was QUALIFIED (two sanity probes, see qualify()).
CLI:  python -m lite.verifiers run --repo R --unit U --original SPEC --rewrite SPEC --cases FILE [--out DIR] [--only NAME...]
      python -m lite.verifiers validate REPORT.json          (python -m lite.verifier_check ... qualifies a verifier)"""
from __future__ import annotations
import hashlib, json, os, re, shlex, socket, subprocess, sys, tempfile, time
from pathlib import Path

LITE_ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = "conversion/verifiers.json"
VERDICTS = ("EXACT", "NORMALISED_EQUAL", "DIVERGENT", "UNRESOLVED")
SPEC_KINDS = ("cli", "http", "other")
PROBE_APP = Path(__file__).resolve().parent / "verifier_probe_app.py"
BASE_ENV = ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR")


class VerifierError(Exception):
    pass


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    return sha256_bytes(Path(p).read_bytes())


def tool_info(name, version, *files):
    """Helper for verifier authors: {name, version, sha256} where sha256 hashes the given source files (sorted by path)."""
    h = hashlib.sha256()
    for f in sorted(str(x) for x in files):
        h.update(Path(f).read_bytes())
    return {"name": name, "version": str(version), "sha256": h.hexdigest()}


# ---------------------------------------------------------------- report schema
def validate_report(rep, case_ids=None, inputs=None):
    """-> list of schema problems (empty = conforms). case_ids: ids from the cases file (each must be reported, nothing invented); inputs: {original,rewrite,cases} file paths whose sha256 must match rep['inputs']."""
    e = []
    if not isinstance(rep, dict):
        return ["report is not a JSON object"]
    if rep.get("schema") != 1:
        e.append("schema must be 1")
    t = rep.get("tool")
    if not (isinstance(t, dict) and all(isinstance(t.get(k), str) and t.get(k) for k in ("name", "version", "sha256")) and re.fullmatch(r"[0-9a-f]{64}", str(t.get("sha256", "")))):
        e.append("tool must be {name, version, sha256 (64 hex)}")
    cases = rep.get("cases")
    if not isinstance(cases, list):
        e.append("cases must be a list")
        cases = []
    seen, tally = set(), {k: 0 for k in VERDICTS}
    for c in cases:
        if not isinstance(c, dict) or not isinstance(c.get("id"), str) or c.get("verdict") not in VERDICTS:
            e.append(f"bad case entry {str(c)[:60]} (needs id and verdict in {VERDICTS})")
            continue
        if c["id"] in seen:
            e.append(f"duplicate case id {c['id']}")
        seen.add(c["id"])
        tally[c["verdict"]] += 1
    if case_ids is not None and seen != set(case_ids):
        e.append(f"reported case ids differ from the cases file (missing {sorted(set(case_ids) - seen)[:3]}, extra {sorted(seen - set(case_ids))[:3]})")
    cnt = rep.get("counts")
    if not (isinstance(cnt, dict) and all(isinstance(cnt.get(k), int) for k in VERDICTS)):
        e.append(f"counts must hold int {VERDICTS}")
    elif cnt != {k: tally[k] for k in VERDICTS} and cases:
        e.append(f"counts {cnt} do not match the per-case verdicts {tally}")
    if rep.get("total") != len(cases):
        e.append("total must equal the number of cases")
    if rep.get("reproduced") != tally["EXACT"] + tally["NORMALISED_EQUAL"]:
        e.append("reproduced must equal EXACT + NORMALISED_EQUAL")
    st = rep.get("statement")
    if not isinstance(st, str) or not st:
        e.append("statement missing")
    elif re.search(r"equivalen", st, re.I) and "not a proof of equivalence" not in st.lower():
        e.append("statement mentions equivalence without 'not a proof of equivalence'")
    if rep.get("claims_equivalence") not in (None, False):
        e.append("a verifier must never claim equivalence")
    nc = rep.get("not_covered")
    if not (isinstance(nc, list) and nc and all(isinstance(x, str) for x in nc)):
        e.append("not_covered must be a non-empty list of strings (what was NOT checked)")
    sb = rep.get("sandbox")
    if not (isinstance(sb, dict) and isinstance(sb.get("isolated"), bool) and sb.get("audit")):
        e.append("sandbox must be {isolated: bool, audit: <non-empty list|string|object>}")
    inp = rep.get("inputs")
    if not (isinstance(inp, dict) and all(isinstance(inp.get(k), str) for k in ("original_sha256", "rewrite_sha256", "cases_sha256"))):
        e.append("inputs must hold original_sha256, rewrite_sha256, cases_sha256")
    elif inputs:
        for k, f in (("original_sha256", "original"), ("rewrite_sha256", "rewrite"), ("cases_sha256", "cases")):
            if f in inputs and inp[k] != sha256_file(inputs[f]):
                e.append(f"inputs.{k} does not match the file given to the verifier")
    return e


def validate_spec(spec):
    """SPEC = how to start/reach one side. Env NAMES only, never values."""
    e = []
    if not isinstance(spec, dict) or spec.get("kind") not in SPEC_KINDS:
        return [f"spec.kind must be one of {SPEC_KINDS}"]
    if spec["kind"] == "cli" and not (isinstance(spec.get("command"), list) and spec["command"]):
        e.append("cli spec needs command: [argv...]")
    if spec["kind"] == "http" and not isinstance(spec.get("url"), str):
        e.append("http spec needs url")
    if "env" in spec:
        e.append("spec must not carry env values; use env_names (names of variables the verifier may read)")
    if not all(isinstance(n, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", n) for n in spec.get("env_names", [])):
        e.append("env_names must be a list of variable names")
    return e


# ---------------------------------------------------------------- registry
def default_registry(required=("difftest",)):
    return {"version": 1,
            "verifiers": {"difftest": {"cmd": ["{python}", "-m", "lite.verifier_difftest"], "kinds": ["cli"], "stacks": ["*"], "description": "built-in sandboxed differential tester (cli programs; rewrite is a command)"}},
            "default_require": list(required),
            "rules": [{"when": {"risk": ["money", "auth", "data-migration"]}, "require": ["difftest"], "note": "high-risk units must be verified by at least the built-in tester"}],
            "qualified": {}}


def load_registry(repo, ref=None):
    """Registry at a git ref (the gate reads it from main, never from the unit branch) or from the working tree. None if absent."""
    from .convrepo import show
    raw = show(repo, ref, REGISTRY_PATH) if ref else (Path(repo) / REGISTRY_PATH).read_bytes() if (Path(repo) / REGISTRY_PATH).exists() else None
    return json.loads(raw) if raw else None


def required_for(reg, risk=(), stack=None):
    req = list(reg.get("default_require", []))
    for r in reg.get("rules", []):
        w = r.get("when", {})
        if (not w.get("risk") or set(w["risk"]) & set(risk)) and (not w.get("stack") or stack in w["stack"]):
            req += [x for x in r.get("require", []) if x not in req]
    return req


def applicable(reg, stack=None):
    return [n for n, v in reg["verifiers"].items() if "*" in v.get("stacks", ["*"]) or stack in v.get("stacks", [])]


def is_qualified(reg, name, tool):
    q = (reg.get("qualified") or {}).get(name)
    return bool(q) and q.get("passed") is True and all(q.get("tool", {}).get(k) == (tool or {}).get(k) for k in ("name", "version", "sha256"))


# ---------------------------------------------------------------- running a verifier
def _argv(entry, original, rewrite, cases, out):
    cmd = [str(x).replace("{python}", sys.executable) for x in entry["cmd"]]
    return cmd + ["--original", str(original), "--rewrite", str(rewrite), "--cases", str(cases), "--out", str(out)]


def _env(*specs):
    env = {k: os.environ[k] for k in BASE_ENV if k in os.environ}
    env["PYTHONPATH"] = str(LITE_ROOT)
    for s in specs:
        for n in s.get("env_names", []):
            if n in os.environ:
                env[n] = os.environ[n]
    return env


def run_verifier(entry, original, rewrite, cases, out, timeout=600):
    """Run one verifier executable. -> {ok, errors, report, rc, out_tail}. ok only when exit 0 AND the report conforms to the schema (and matches the input hashes)."""
    original, rewrite, cases, out = map(Path, (original, rewrite, cases, out))
    specs = [json.loads(original.read_text()), json.loads(rewrite.read_text())]
    errs = [f"original spec: {x}" for x in validate_spec(specs[0])] + [f"rewrite spec: {x}" for x in validate_spec(specs[1])]
    if errs:
        return {"ok": False, "errors": errs, "report": None, "rc": None, "out_tail": ""}
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    try:
        p = subprocess.run(_argv(entry, original, rewrite, cases, out), capture_output=True, text=True, timeout=timeout, env=_env(*specs), cwd=str(out.parent), start_new_session=True)
    except subprocess.TimeoutExpired:
        return {"ok": False, "errors": [f"verifier timed out after {timeout}s"], "report": None, "rc": None, "out_tail": ""}
    except OSError as ex:
        return {"ok": False, "errors": [f"cannot execute verifier: {ex}"], "report": None, "rc": None, "out_tail": ""}
    tail = (p.stdout + p.stderr)[-400:]
    if p.returncode != 0:
        return {"ok": False, "errors": [f"verifier exit code {p.returncode} (0 = report written; 2 = bad usage/spec; 3 = unsupported kind)"], "report": None, "rc": p.returncode, "out_tail": tail}
    if not out.exists():
        return {"ok": False, "errors": ["verifier exited 0 but wrote no report"], "report": None, "rc": 0, "out_tail": tail}
    try:
        rep = json.loads(out.read_text())
    except ValueError as ex:
        return {"ok": False, "errors": [f"report is not JSON: {ex}"], "report": None, "rc": 0, "out_tail": tail}
    ids = [c["id"] for c in json.loads(cases.read_text()).get("cases", [])]
    errs = validate_report(rep, ids, {"original": original, "rewrite": rewrite, "cases": cases})
    return {"ok": not errs, "errors": errs, "report": rep, "rc": 0, "out_tail": tail}


# ---------------------------------------------------------------- qualification (sanity probes)
def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def probe_files(kind, d, bug):
    """Write specs + cases for the built-in probe app (fee rule: amount >= 1000 -> amount // 100, else 0). bug=True seeds the wrong rewrite (> instead of >=; differs at exactly 1000)."""
    d = Path(d)
    amounts = [0, 10, 999, 1000, 1001, 5000]
    py = sys.executable
    if kind == "cli":
        o = {"kind": "cli", "command": [py, str(PROBE_APP), "cli"], "cwd": str(d), "env_names": []}
        r = {"kind": "cli", "command": [py, str(PROBE_APP), *(["--bug"] if bug else []), "cli"], "cwd": str(d), "env_names": []}
        cases = {"cases": [{"id": f"fee-{a}", "argv": [str(a)], "stdin": ""} for a in amounts]}
        notes = ""
    elif kind == "http":
        po, pr = _free_port(), _free_port()
        o = {"kind": "http", "start": [py, str(PROBE_APP), "serve", str(po)], "url": f"http://127.0.0.1:{po}", "env_names": []}
        r = {"kind": "http", "start": [py, str(PROBE_APP), *(["--bug"] if bug else []), "serve", str(pr)], "url": f"http://127.0.0.1:{pr}", "env_names": []}
        cases = {"cases": [{"id": f"fee-{a}", "method": "GET", "path": f"/fee?amount={a}"} for a in amounts]}
    else:
        raise VerifierError(f"no probe for kind {kind!r}")
    for n, v in (("original.json", o), ("rewrite.json", r), ("cases.json", cases)):
        (d / f"{kind}-{'bug-' if bug else ''}{n}").write_text(json.dumps(v, indent=1))
    pre = f"{kind}-{'bug-' if bug else ''}"
    return d / f"{pre}original.json", d / f"{pre}rewrite.json", d / f"{pre}cases.json"


def qualify(entry, name="verifier", timeout=120):
    """Qualify a verifier: for every kind it declares, (1) the report must conform to the schema, (2) a known-EQUAL pair must not DIVERGE (and something must be decided), (3) a seeded-WRONG pair must DIVERGE.
    -> {passed, name, tool, kinds, probes:[...], qualified_at}. A verifier that cannot tell the seeded bug from the truth (e.g. always says EXACT) is rejected."""
    probes, tool = [], None
    with tempfile.TemporaryDirectory(prefix="vqual-") as td:
        for kind in entry.get("kinds", ["cli"]):
            for bug in (False, True):
                o, r, c = probe_files(kind, td, bug)
                out = Path(td) / f"{kind}-{'bug-' if bug else ''}report.json"
                res = run_verifier(entry, o, r, c, out, timeout)
                p = {"kind": kind, "probe": "seeded-wrong" if bug else "known-equal", "ok": False, "detail": ""}
                if not res["ok"]:
                    p["detail"] = "; ".join(res["errors"])[:200]
                else:
                    rep, cnt = res["report"], res["report"]["counts"]
                    tool = tool or rep["tool"]
                    if tool != rep["tool"]:
                        p["detail"] = "tool identity changed between probes"
                    elif bug:
                        p["ok"] = cnt["DIVERGENT"] >= 1
                        p["detail"] = f"{cnt['DIVERGENT']} divergent of {rep['total']}" + ("" if p["ok"] else " (seeded bug NOT detected)")
                    else:
                        p["ok"] = cnt["DIVERGENT"] == 0 and rep["reproduced"] > 0
                        p["detail"] = f"{rep['reproduced']} of {rep['total']} reproduced, {cnt['DIVERGENT']} divergent" + ("" if p["ok"] else " (known-equal pair must not diverge and must decide something)")
                probes.append(p)
    return {"passed": bool(probes) and all(p["ok"] for p in probes), "name": name, "tool": tool, "kinds": entry.get("kinds", ["cli"]), "probes": probes, "qualified_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


# ---------------------------------------------------------------- gate hook
def gate_checks(repo, ref, base, st, unit_report_blobs):
    """Extra gate checks when the conversion repo carries a verifier registry on main. unit_report_blobs: [(report_state_entry, bytes|None)].
    -> [(check, ok, detail)]. Requires >= 1 report from a QUALIFIED verifier (tool name+version+hash must equal the qualification record), every required verifier (default + risk/stack rules) present, every report schema-valid."""
    reg = load_registry(repo, base)
    if reg is None:
        return []
    out, got = [], {}
    for r, blob in unit_report_blobs:
        try:
            d = json.loads(blob) if blob else None
        except ValueError:
            d = None
        name = r.get("kind")
        errs = ["unreadable"] if d is None else validate_report(d)
        out.append((f"report {r['path']} follows the verifier report schema", not errs, "; ".join(errs[:3])))
        if d is None:
            continue
        known = name in reg["verifiers"]
        q = known and is_qualified(reg, name, d.get("tool"))
        out.append((f"report {r['path']} comes from a qualified verifier", bool(q) and not errs,
                    f"verifier {name!r} " + ("is not in the registry on main" if not known else "has no passing qualification matching tool " + json.dumps({k: (d.get('tool') or {}).get(k) for k in ('name', 'version')}) if not q else "qualified")))
        if q and not errs:
            got[name] = d
    out.append(("at least one qualified verifier report", bool(got), f"{len(got)} qualified report(s): {', '.join(sorted(got)) or 'none'}"))
    need = required_for(reg, st.get("risk", []), (load_plan_stack(repo, base)))
    miss = [n for n in need if n not in got]
    out.append(("every required verifier has a qualified report", not miss, f"required {need}; missing {miss}" if miss else f"required {need}: all present"))
    return out


def load_plan_stack(repo, base):
    from .convrepo import show
    raw = show(repo, base, "conversion/convert.json")
    return json.loads(raw).get("target_stack") if raw else None


def verify_unit(repo, unit, original, rewrite, cases, out_dir, only=None, timeout=600):
    """Worker helper: run every verifier REQUIRED for this unit (registry + unit risk tags + stack), validate each report.
    -> {unit, required, results:[{verifier, ok, report_path, errors, statement}]}. The worker then commits each report with `conv_advance --report P --kind NAME`."""
    from .convrepo import load_state
    reg = load_registry(repo)
    if reg is None:
        raise VerifierError("no conversion/verifiers.json in the repo")
    st = load_state(repo, unit)
    if st is None:
        raise VerifierError(f"unknown unit {unit}")
    sk = load_plan_stack(repo, "HEAD") if (Path(repo) / "conversion/convert.json").exists() else None
    need = list(only) if only else required_for(reg, st.get("risk", []), sk)
    res = []
    for n in need:
        if n not in reg["verifiers"]:
            res.append({"verifier": n, "ok": False, "errors": ["not in the registry"], "report_path": None})
            continue
        p = Path(out_dir) / f"report-{n}.json"
        r = run_verifier(reg["verifiers"][n], original, rewrite, cases, p, timeout)
        res.append({"verifier": n, "ok": r["ok"], "errors": r["errors"], "report_path": str(p) if r["ok"] else None, "statement": (r["report"] or {}).get("statement")})
    return {"unit": unit, "required": need, "results": res}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="python -m lite.verifiers")
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("run")
    r.add_argument("--repo", default=".")
    r.add_argument("--unit", required=True)
    r.add_argument("--original", required=True)
    r.add_argument("--rewrite", required=True)
    r.add_argument("--cases", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--only", nargs="*")
    r.add_argument("--timeout", type=float, default=600)
    v = sp.add_parser("validate")
    v.add_argument("report")
    a = ap.parse_args(argv)
    if a.cmd == "validate":
        errs = validate_report(json.loads(Path(a.report).read_text()))
        print("\n".join(errs) or "report conforms to the verifier report schema")
        return 1 if errs else 0
    d = verify_unit(a.repo, a.unit, a.original, a.rewrite, a.cases, a.out, a.only, a.timeout)
    print(json.dumps(d, indent=1))
    return 0 if d["results"] and all(x["ok"] for x in d["results"]) else 1


if __name__ == "__main__":
    sys.exit(main())
