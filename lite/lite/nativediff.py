"""'What changed' between two builds: match functions, then per pair changed constants, strings, calls, branches, tables, decompile diff."""
from __future__ import annotations
import difflib, re
from .dossier import cfg, mfacts as facts, ready, user_functions
from .matching import match, _node
from .native import _J, _ev, get_session

VAR = re.compile(r"\b(?:local|param|[iulcdsb]?Var|pcVar|puVar|plVar|piVar|lVar|uVar|iVar|in)_?[0-9a-fA-F]*\b|\bFUN_[0-9a-f]+\b|\bDAT_[0-9a-f]+\b|\bLAB_[0-9a-f]+\b")

def _delta(a, b):
    return sorted(set(b) - set(a)), sorted(set(a) - set(b))

def _words(hexs):
    raw = bytes.fromhex(hexs)
    return [int.from_bytes(raw[i:i + 8], "little", signed=True) for i in range(0, len(raw) - 7, 8)]

def _decomp(s, f):
    r = s.dec.decompileFunction(f, 30, _J["Monitor"]())
    return [VAR.sub("v", ln).strip() for ln in r.getDecompiledFunction().getC().splitlines() if ln.strip()] if r.decompileCompleted() else []

def compare(sa, sb, fa, fb, found_names, with_decompile):
    """Change record for one matched pair, or None when nothing observable changed."""
    da, db = facts(sa, fa), facts(sb, fb)
    ch = {}
    add, rem = _delta(da["consts"], db["consts"])
    if add or rem:
        ch["constants"] = {"added": add[:10], "removed": rem[:10]}
    add, rem = _delta(da["strings"].values(), db["strings"].values())
    if add or rem:
        ch["strings"] = {"added": add[:6], "removed": rem[:6]}
    ca = {(found_names.get(da["call_addrs"].get(n)) or n) for n in da["calls"]}
    cb = set(db["calls"])
    add, rem = _delta(ca, cb)
    if add or rem:
        ch["calls"] = {"added": add, "removed": rem}
    sm = difflib.SequenceMatcher(None, da["branches"], db["branches"], autojunk=False)
    br = [{"op": t, "was": [list(x) for x in da["branches"][i1:i2]], "now": [list(x) for x in db["branches"][j1:j2]]}
          for t, i1, i2, j1, j2 in sm.get_opcodes() if t != "equal"]
    if br:
        ch["branches"] = br[:6]
    tabs = []
    for (_, x), (_, y) in zip(sorted(da["data"].items()), sorted(db["data"].items())):
        if x.get("bytes") and y.get("bytes") and x["bytes"] != y["bytes"]:
            wa, wb = _words(x["bytes"]), _words(y["bytes"])
            tabs.append({"table": x["label"], "changed_words": [{"index": i, "was": p, "now": q} for i, (p, q) in enumerate(zip(wa, wb)) if p != q][:8],
                         **({"length": [len(wa), len(wb)]} if len(wa) != len(wb) else {})})
    if tabs:
        ch["tables"] = tabs
    if da["ninsn"] != db["ninsn"]:
        ca_, cb_ = cfg(sa, fa, 0), cfg(sb, fb, 0)
        ch["shape"] = {"instructions": [da["ninsn"], db["ninsn"]], "blocks": [ca_["blocks"], cb_["blocks"]], "cyclomatic": [ca_["cyclomatic"], cb_["cyclomatic"]]}
    if ch and with_decompile:
        la, lb = _decomp(sa, fa), _decomp(sb, fb)
        d = [x for x in difflib.unified_diff(la, lb, lineterm="", n=0) if not x.startswith(("---", "+++", "@@"))]
        if d:
            ch["decompile_diff"] = d[:14] + ([f"... {len(d) - 14} more lines"] if len(d) > 14 else [])
    return ch or None

def native_diff(a, b, use_symbols=False, with_decompile=True, min_score=0.35, reveal=False, reveal_keys=None):
    """What changed between build A (old) and build B (new): matched functions with per-function changes in constants, strings, calls,
    branch conditions, referenced tables and decompiled lines; plus added/removed functions."""
    from .masking import mask_literal, mask_source, set_reveal_keys, with_masked
    set_reveal_keys(reveal_keys)
    sa, sb = ready(get_session(a)), ready(get_session(b))
    found = match(sa, sb, use_symbols, min_score)
    fa = {str(f.getEntryPoint()): f for f in user_functions(sa)}
    fb = {str(f.getEntryPoint()): f for f in user_functions(sb)}
    names = {x: fb[v[0]].getName() for x, v in found.items() if v[0] in fb}
    items, same = [], 0
    for x, (y, how, sc) in sorted(found.items()):
        if x not in fa or y not in fb:
            continue
        ch = compare(sa, sb, fa[x], fb[y], names, with_decompile)
        if ch and not reveal:
            if "strings" in ch:
                ch["strings"] = {k: [mask_literal(v) if isinstance(v, str) else v for v in vs] for k, vs in ch["strings"].items()}
            if "decompile_diff" in ch:
                ch["decompile_diff"] = [mask_source(v) for v in ch["decompile_diff"]]
        if ch:
            items.append({"a": _node(sa, fa[x]), "b": _node(sb, fb[y]), "match": how, "score": sc, "changes": ch})
        else:
            same += 1
    ub = {v[0] for v in found.values()}
    added = [_node(sb, f) for k, f in fb.items() if k not in ub]
    removed = [_node(sa, f) for k, f in fa.items() if k not in found]
    lim = ["a function match is statistical: changes listed for a pair that is really a different function are noise (see match + score)",
           "O2 builds fold constants/inline callees: a source change can surface in a different function than the one edited",
           "tables are compared word-by-word only when both sides expose them as data; unrolled tables appear as constant changes"]
    return _ev(sa, "native_diff", "lite.matching + per-function fact comparison", {"a": a, "b": b, "use_symbols": use_symbols},
               summary=f"{len(found)} matched ({same} unchanged, {len(items)} changed), {len(added)} only in B, {len(removed)} only in A",
               items=items, data=with_masked({"added_in_b": added[:30], "removed_from_a": removed[:30], "unchanged": same}), limitations=lim, partial=bool(added or removed))
