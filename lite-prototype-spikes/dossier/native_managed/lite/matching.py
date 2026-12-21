"""Cross-build function matching: Ghidra Version Tracking correlators first, then a feature matcher + call-graph propagation. Never applies markup."""
from __future__ import annotations
import collections
from .common import ToolError
from .dossier import fragments, mfacts, parts_of, ready, user_functions
from .native import _ev, get_session

IMPORT_CLASS = {"atoi": "strtol", "atol": "strtol", "atoll": "strtol", "strtoll": "strtol", "strtoul": "strtol", "strtoull": "strtol",
                "puts": "printf", "putchar": "printf", "fprintf": "printf", "vprintf": "printf", "sprintf": "printf", "snprintf": "printf",
                "fputs": "printf", "mempcpy": "memcpy", "memmove": "memcpy", "strncpy": "strcpy", "strncmp": "strcmp", "strcasecmp": "strcmp",
                "memcmp": "strcmp", "calloc": "malloc", "realloc": "malloc"}
OPCLASS = {"DIV": "div", "IDIV": "div", "MUL": "mul", "IMUL": "mul", "SHL": "shift", "SHR": "shift", "SAR": "shift", "ROL": "shift", "ROR": "shift",
           "XOR": "xor", "UDIV": "div", "SDIV": "div", "MADD": "mul", "LSL": "shift", "LSR": "shift", "EOR": "xor"}
W = {"S": 3.0, "I": 2.0, "T": 3.0, "K": 1.5, "B": 2.5, "C": 3.0, "N": 3.0, "M": 1.2}   # evidence weights by feature kind

def _node(s, f):
    return {"name": f.getName(), "addr": str(f.getEntryPoint())}

def vt_stage(sa, sb, symbols):
    """Run Version Tracking correlators in a throw-away VT session; accept 1:1 matches so reference correlators can use them as seeds."""
    from ghidra.feature.vt.api.db import VTSessionDB
    from ghidra.feature.vt.api.correlator.program import (SymbolNameProgramCorrelatorFactory as Sym, ExactDataMatchProgramCorrelatorFactory as XD,
        ExactMatchBytesProgramCorrelatorFactory as XB, ExactMatchInstructionsProgramCorrelatorFactory as XI, ExactMatchMnemonicsProgramCorrelatorFactory as XM,
        CombinedFunctionAndDataReferenceProgramCorrelatorFactory as CR, DataReferenceProgramCorrelatorFactory as DR, FunctionReferenceProgramCorrelatorFactory as FR,
        VTAbstractReferenceProgramCorrelatorFactory as Ref)
    from ghidra.util.task import ConsoleTaskMonitor
    mon, found = ConsoleTaskMonitor(), {}
    vt = VTSessionDB("lite", sa.prog, sb.prog, sa.prog)
    tx = vt.startTransaction("lite")
    ss, ds = sa.prog.getMemory().getLoadedAndInitializedAddressSet(), sb.prog.getMemory().getLoadedAndInitializedAddressSet()
    try:
        def run(name, F, **opt):
            o = F.createDefaultOptions()
            for k, v in opt.items():
                (o.setDouble if isinstance(v, float) else o.setInt)(getattr(F, k) if hasattr(F, k) else getattr(Ref, k), v)
            ms = F.createCorrelator(sa.prog, ss, sb.prog, ds, o).correlate(vt, mon)
            m = list(ms.getMatches())
            cs, cd = collections.Counter(str(x.getSourceAddress()) for x in m), collections.Counter(str(x.getDestinationAddress()) for x in m)
            for x in m:
                u = cs[str(x.getSourceAddress())] == 1 and cd[str(x.getDestinationAddress())] == 1
                if not u:
                    continue
                try:
                    x.getAssociation().setAccepted()
                except Exception:
                    continue
                if x.getAssociation().getType().name() == "FUNCTION":
                    sa_, da_ = str(x.getSourceAddress()), str(x.getDestinationAddress())
                    if sa_ not in found and da_ not in {v[0] for v in found.values()}:
                        found[sa_] = (da_, "vt:" + name, round(float(x.getSimilarityScore().getScore()), 2))
        if symbols:
            run("symbol", Sym(), MIN_SYMBOL_NAME_LENGTH=3)
        run("exact_data", XD(), DATA_MINIMUM_SIZE=5)
        for n, F in (("exact_bytes", XB()), ("exact_insn", XI()), ("exact_mnemonics", XM())):
            run(n, F, FUNCTION_MINIMUM_SIZE=10)
        run("data_ref", DR(), SIMILARITY_THRESHOLD=0.8, CONFIDENCE_THRESHOLD=5.0)
        run("function_ref", FR(), SIMILARITY_THRESHOLD=0.8, CONFIDENCE_THRESHOLD=5.0)
        run("function+data_ref", CR(), SIMILARITY_THRESHOLD=0.7, CONFIDENCE_THRESHOLD=5.0)
    finally:
        vt.endTransaction(tx, True)
        vt.release(sa.prog)
    return found

def features(s, f, fmap):
    """Weighted feature set of a function (plus its recovered fragments). fmap: callee address -> matched-pair id."""
    d = mfacts(s, f)
    out = {}
    for v in d["strings"].values():
        out["S:" + v] = W["S"]
    for n in d["imports"]:
        n = n.lstrip("_").removesuffix("_chk")
        out["I:" + IMPORT_CLASS.get(n, n)] = W["I"]
    consts = set(d["consts"])
    for v in d["data"].values():
        if v.get("bytes"):   # a table read through its address at -O0 shows up as immediates when the optimiser unrolls the loop: compare both ways
            out["T:" + v["bytes"]] = W["T"]
            raw = bytes.fromhex(v["bytes"])
            consts |= {int.from_bytes(raw[i:i + n], "little", signed=True) for n in (4, 8) for i in range(0, len(raw) - n + 1, n)} - {0, 1, -1}
    for c in consts:
        out[f"K:{c}"] = W["B"] if abs(c) > 0xFFFF else W["K"]
    for mn, k in d["mnemonics"].items():
        if mn in OPCLASS:
            out["M:" + OPCLASS[mn]] = W["M"]
    for n, a in d["call_addrs"].items():
        a = fragments(s).get(a, a)
        if a and n not in d["imports"] and a in fmap:
            out["C:" + fmap[a]] = W["C"]
    return out

def sim(x, y):
    """0.5*weighted Jaccard + 0.5*containment of the smaller side: inlining makes the optimised function a superset."""
    inter = sum(min(x[k], y[k]) for k in x.keys() & y.keys())
    wx, wy = sum(x.values()), sum(y.values())
    if not inter:
        return 0.0, 0.0
    return 0.5 * inter / (wx + wy - inter) + 0.5 * inter / min(wx, wy), inter

def feature_stage(sa, sb, found, thr, margin=0.08):
    """Greedy one-to-one assignment by feature similarity, repeated while new matches enlarge the matched-callee evidence."""
    fa = {k: f for k, f in ((str(f.getEntryPoint()), f) for f in user_functions(sa)) if k not in fragments(sa)}
    fb = {k: f for k, f in ((str(f.getEntryPoint()), f) for f in user_functions(sb)) if k not in fragments(sb)}
    for rnd in range(4):
        fmap_a = {a: a for a in found}
        fmap_b = {b: a for a, (b, _, _) in found.items()}
        free_a = [a for a in fa if a not in found]
        used_b = {v[0] for v in found.values()}
        free_b = [b for b in fb if b not in used_b]
        if not free_a or not free_b:
            break
        xa = {a: features(sa, fa[a], fmap_a) for a in free_a}
        xb = {b: features(sb, fb[b], fmap_b) for b in free_b}
        idx = collections.defaultdict(list)
        for b, x in xb.items():
            for k in x:
                idx[k].append(b)
        cand = []
        for a in free_a:
            near = {b for k in xa[a] if len(idx.get(k, ())) <= 40 for b in idx[k]}   # skip near-universal features (e.g. K:3)
            sc = sorted(((sim(xa[a], xb[b]), b) for b in near), reverse=True)
            for i, ((sv, inter), b) in enumerate(sc[:3]):
                nxt = sc[i + 1][0][0] if i + 1 < len(sc) else 0.0
                if sv >= thr and inter >= 1.2:
                    cand.append((sv, sv - nxt, a, b))
        cand.sort(reverse=True)
        new, ua, ub = 0, set(), set()
        for sv, gap, a, b in cand:
            if a in ua or b in ub or gap < margin and sv < 0.9:
                continue
            kinds = "".join(sorted({k[0] for k in xa[a].keys() & xb[b].keys()}))
            found[a] = (b, f"features:{kinds}" + ("" if sv >= 0.6 and inter >= 3.0 else ":weak"), round(sv, 2)); ua.add(a); ub.add(b); new += 1
        if not new:
            break
    return found

def propagate(sa, sb, found):
    """Unique-callee propagation: if matched f->g and exactly one internal callee of each is still unmatched, they correspond."""
    fa = {str(f.getEntryPoint()): f for f in user_functions(sa)}
    fb = {str(f.getEntryPoint()): f for f in user_functions(sb)}
    for _ in range(3):
        used_b, grew = {v[0] for v in found.values()}, False
        for a, (b, _, _) in list(found.items()):
            if a not in fa or b not in fb:
                continue
            ca = [x for n, x in mfacts(sa, fa[a])["call_addrs"].items() if x in fa and x not in found and x != a]
            cb = [x for n, x in mfacts(sb, fb[b])["call_addrs"].items() if x in fb and x not in used_b and x != b]
            if len(ca) == 1 and len(cb) == 1 and ca[0] not in found and cb[0] not in used_b:
                found[ca[0]] = (cb[0], "callgraph", 0.5); used_b.add(cb[0]); grew = True
        if not grew:
            break

def inlined_candidates(sa, sb, found):
    """For functions of A with no counterpart: which unmatched-or-matched B function contains most of their evidence (likely inlined there)."""
    fb = {str(f.getEntryPoint()): f for f in user_functions(sb)}
    xb = {b: features(sb, f, {}) for b, f in fb.items()}
    out = {}
    for f in user_functions(sa):
        a = str(f.getEntryPoint())
        if a in found:
            continue
        x = features(sa, f, {})
        x = {k: v for k, v in x.items() if not k.startswith("C:")}
        tot = sum(x.values())
        best = max(((sum(min(v, xb[b].get(k, 0)) for k, v in x.items()) / tot, b) for b in xb), default=(0, None)) if tot >= 3 else (0, None)
        if best[0] >= 0.6:
            out[a] = {"host": fb[best[1]].getName(), "host_addr": best[1], "evidence_share": round(best[0], 2)}
    return out

def main_of(s):
    """Address of main: a function named main, else the function whose address the entry code passes to __libc_start_main."""
    f = next((g for g in s.fm.getFunctions(True) if g.getName() == "main" and not g.isExternal()), None)
    if f is not None:
        return str(f.getEntryPoint())
    ep = [s.fm.getFunctionContaining(x) for x in s.prog.getSymbolTable().getExternalEntryPointIterator()]
    ef = next((e for e in ep if e is not None and any("libc_start_main" in n for n in mfacts(s, e)["imports"])), None)
    for ins in (s.listing.getInstructions(ef.getBody(), True) if ef else []):
        for r in ins.getReferencesFrom():
            g = s.fm.getFunctionAt(r.getToAddress())
            if g is not None and g != ef and not g.isThunk() and not g.isExternal() and r.getReferenceType().isData():
                return str(g.getEntryPoint())

def match(sa, sb, use_symbols=False, min_score=0.35):
    found = vt_stage(sa, sb, use_symbols)
    ma, mb = main_of(sa), main_of(sb)
    if ma and mb:
        found = {a: v for a, v in found.items() if a != ma and v[0] != mb}
        found[ma] = (mb, "anchor:main", 1.0)
    ua, ub = ({str(f.getEntryPoint()) for f in user_functions(x)} - set(fragments(x)) for x in (sa, sb))
    found = {a: v for a, v in found.items() if a in ua and v[0] in ub}
    feature_stage(sa, sb, found, min_score)
    propagate(sa, sb, found)
    return found

def native_match(a, b, use_symbols=False, min_score=0.35, include_library=True):
    """Match functions of build A to build B (any opt level, stripped or not, v1 vs v2): Ghidra VT correlators + feature matcher."""
    sa, sb = ready(get_session(a)), ready(get_session(b))
    found = match(sa, sb, use_symbols, min_score)
    fa = {str(f.getEntryPoint()): f for f in user_functions(sa)}
    fb = {str(f.getEntryPoint()): f for f in user_functions(sb)}
    pairs = [{"a": _node(sa, fa[x]), "b": _node(sb, fb[v[0]]), "method": v[1], "score": v[2], "confidence": "low" if v[1].endswith("weak") else "high"}
             for x, v in sorted(found.items())]
    only_a = [_node(sa, f) for x, f in fa.items() if x not in found]
    inl = inlined_candidates(sa, sb, found)
    meth = collections.Counter(p["method"] for p in pairs)
    lim = ["matches are statistical evidence of correspondence, not proof of identical behaviour (use native_diff for what changed)",
           "functions inlined by the optimiser have no counterpart; see inlined_into for likely host functions",
           "names in the output come from each binary; on stripped builds they are FUN_ addresses or recovered 'main'"]
    if not use_symbols:
        lim.append("symbol-name matching was OFF: this is a purely structural match")
    return _ev(sa, "native_match", "Ghidra VT correlators + feature matcher", {"a": a, "b": b, "use_symbols": use_symbols, "min_score": min_score},
               summary=f"{len(pairs)} matched of {len(fa)} (A) / {len(fb)} (B) functions; unmatched in A: {len(only_a)}; likely inlined: {len(inl)}",
               items=pairs, data={"methods": dict(meth), "unmatched_a": only_a, "unmatched_b": [_node(sb, f) for x, f in fb.items() if x not in {v[0] for v in found.values()}],
                                  "inlined_into": inl}, limitations=lim, partial=bool(only_a))
