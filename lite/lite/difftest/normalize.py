"""Configurable normalisers. A rule list is part of the per-app config, e.g. ["crlf","trim_ws","json_order","ts","uuid","float_tol:1e-9"].
Rules turn a text into a canonical text; `float_tol` is applied by compare_text (numbers inside otherwise identical text may differ by a tolerance).
A normaliser can hide a real difference: every NORMALISED_EQUAL verdict lists the rules that were needed (rules_used) so a reviewer sees what was forgiven."""
from __future__ import annotations
import json, math, re, unicodedata

TS = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:?\d\d)?|\b\d{10,13}\b")
UUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
NUM = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?")


def _json_order(t):
    try:
        return json.dumps(json.loads(t), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    except ValueError:
        return t


DEC = re.compile(r"-?\d+(?:\.\d+)?\Z")


def _dec_numeric(t):
    """Decimal formatting policy 'numeric-equal': every JSON string that is a plain decimal literal becomes its canonical numeric form ("100.00" == "100.0" == "100"). Off by default: exact string is the default policy."""
    from decimal import Decimal
    try:
        o = json.loads(t)
    except ValueError:
        return t
    def w(x):
        if isinstance(x, dict):
            return {k: w(v) for k, v in x.items()}
        if isinstance(x, list):
            return [w(v) for v in x]
        if isinstance(x, str) and DEC.match(x):
            d = Decimal(x).normalize()
            return "0" if d == 0 else format(d, "f")
        return x
    return json.dumps(w(o), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


STEPS = [("crlf", lambda t: t.replace("\r\n", "\n").replace("\r", "\n")),
         ("nfc", lambda t: unicodedata.normalize("NFC", t)),
         ("uuid", lambda t: UUID.sub("<UUID>", t)),
         ("ts", lambda t: TS.sub("<TS>", t)),
         ("json_order", _json_order),
         ("dec_numeric", _dec_numeric),
         ("collapse_ws", lambda t: re.sub(r"\s+", " ", t).strip()),
         ("trim_ws", lambda t: "\n".join(l.rstrip() for l in t.strip().split("\n")))]


def normalise(t, rules):
    """-> (text, rules that changed it). Rules like 'regex:<pat>=><repl>' are also accepted."""
    used = []
    for name, fn in STEPS:
        if name in rules:
            n = fn(t)
            if n != t:
                used.append(name)
            t = n
    for r in rules:
        if r.startswith("regex:") and "=>" in r:
            pat, rep = r[6:].split("=>", 1)
            n = re.sub(pat, rep, t)
            if n != t:
                used.append(r)
            t = n
    return t, used


def float_close(a, b, tol):
    """Same text skeleton and every number within tol (absolute or relative) -> True."""
    sa, sb = NUM.sub("#", a), NUM.sub("#", b)
    if sa != sb:
        return False
    na, nb = NUM.findall(a), NUM.findall(b)
    return len(na) == len(nb) and all(math.isclose(float(x), float(y), rel_tol=tol, abs_tol=tol) for x, y in zip(na, nb))


def tol_of(rules):
    for r in rules:
        if r.startswith("float_tol:"):
            return float(r.split(":", 1)[1])
    return None


def compare_text(a, b, rules):
    """-> ('EXACT'|'NORMALISED_EQUAL'|'DIFFERENT', rules_used)"""
    if a == b:
        return "EXACT", []
    na, ua = normalise(a, rules)
    nb, ub = normalise(b, rules)
    if na == nb:
        return "NORMALISED_EQUAL", sorted(set(ua + ub))
    t = tol_of(rules)
    if t is not None and float_close(na, nb, t):
        return "NORMALISED_EQUAL", sorted(set(ua + ub + [f"float_tol:{t}"]))
    return "DIFFERENT", []
