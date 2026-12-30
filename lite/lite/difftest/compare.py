"""Comparator with typed verdicts: EXACT / NORMALISED_EQUAL / DIVERGENT / UNRESOLVED, flake detection, divergence classes.
UNRESOLVED = the ORIGINAL is the problem (crashed, timed out, could not be recorded, or two runs of it disagree after normalisation): no claim either way."""
from __future__ import annotations
import difflib, json
from .normalize import compare_text, NUM

FIELDS = {"http": ["status", "body"], "cli": ["exit", "stdout"], "bytes": ["resp_hex"], "jsonl_cmd": ["resp"]}
RANK = {"EXACT": 0, "NORMALISED_EQUAL": 1}


def fields_of(adapter, cfg):
    return cfg.get("compare") or FIELDS[adapter]


def _field(out, f):
    """Besides raw fields: stderr_empty ('empty'|'nonempty'), exit_class ('zero'|'nonzero'): coarse comparisons that ignore message wording. A rewrite that does not report stderr counts as ''."""
    o = out or {}
    if f == "stderr_empty":
        return "nonempty" if str(o.get("stderr") or "").strip() else "empty"
    if f == "exit_class":
        return "zero" if o.get("exit") == 0 else "nonzero"
    if f == "stderr":
        return str(o.get("stderr") or "")
    v = o.get(f)
    return v if isinstance(v, str) else json.dumps(v)


def diff_fields(a_out, b_out, adapter, cfg):
    """-> (worst verdict among fields, {field: (verdict, rules_used)}, [differing fields])"""
    rules = cfg.get("normalise", [])
    per, worst = {}, "EXACT"
    for f in fields_of(adapter, cfg):
        v, used = compare_text(_field(a_out, f), _field(b_out, f), rules if f in ("body", "stdout", "resp", "stderr") else [])
        per[f] = (v, used)
        if v == "DIFFERENT":
            worst = "DIFFERENT"
        elif worst != "DIFFERENT" and RANK[v] > RANK[worst]:
            worst = v
    return worst, per, [f for f, (v, _) in per.items() if v == "DIFFERENT"]


def classify(a_out, b_out, fields, err):
    cl = []
    if err:
        cl.append("rewrite_timeout" if str(err).startswith("timeout") else "rewrite_exception")
    for f in fields:
        a, b = _field(a_out, f), _field(b_out, f)
        if f in ("status", "exit", "exit_class"):
            cl.append(f + "_mismatch")
        elif NUM.sub("#", a) == NUM.sub("#", b):
            cl.append(f + "_numeric_value")
        elif a.strip() == "" or b.strip() == "":
            cl.append(f + "_empty_vs_nonempty")
        else:
            cl.append(f + "_text")
    return cl or ["unknown"]


def short_diff(a, b, n=360):
    d = "\n".join(list(difflib.unified_diff(a.splitlines(), b.splitlines(), "original", "rewrite", lineterm="", n=0))[2:8])
    return d[:n] if d else f"original={a[:140]!r} rewrite={b[:140]!r}"


def judge(case, adapter, cfg, o1, o2, rw):
    """o1/o2: original result dicts {out,error} from two fresh runs (o2 may be None); rw: rewrite result dict or None."""
    base = {"id": case["id"], "provenance": case.get("provenance", "")}
    if o1 is None or o1.get("error") or o1.get("out") is None:
        return {**base, "verdict": "UNRESOLVED", "reason": "original_failed: " + str((o1 or {}).get("error") or "no result")[:120]}
    if isinstance(o1["out"].get("exit"), int) and o1["out"]["exit"] < 0:
        return {**base, "verdict": "UNRESOLVED", "reason": f"original_killed_by_signal_{-o1['out']['exit']} (limit hit or crash)"}
    if o2 is not None:
        if o2.get("error") or o2.get("out") is None:
            return {**base, "verdict": "UNRESOLVED", "reason": "original_failed_on_second_run: " + str(o2.get("error"))[:120]}
        w, per, bad = diff_fields(o1["out"], o2["out"], adapter, cfg)
        if w == "DIFFERENT":
            return {**base, "verdict": "UNRESOLVED", "reason": "flaky_original", "flaky_fields": bad, "proposed_rules": ["review fields: " + ", ".join(bad)]}
    if rw is None:
        return {**base, "verdict": "UNRESOLVED", "reason": "no_rewrite_result"}
    if rw.get("error"):
        return {**base, "verdict": "DIVERGENT", "classes": classify(o1["out"], None, [], rw["error"]), "error": rw["error"]}
    w, per, bad = diff_fields(o1["out"], rw["out"], adapter, cfg)
    if w == "DIFFERENT":
        diffs = {f: short_diff(_field(o1["out"], f), _field(rw["out"], f)) for f in bad}
        return {**base, "verdict": "DIVERGENT", "classes": classify(o1["out"], rw["out"], bad, None), "fields": bad, "diffs": diffs}
    used = sorted({r for _, u in per.values() for r in u})
    return {**base, "verdict": w, **({"rules_used": used} if used else {})}
