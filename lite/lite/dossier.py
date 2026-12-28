"""Function dossier: control flow, callees/callers WITH coverage flags, constants, strings, imports, paged decompile, 'what is this function' record."""
from __future__ import annotations
import re, collections
from .common import ToolError, canon
from .native import _J, _ev, NOISE_BLOCKS

TRIVIAL = {0, 1, -1}
LIBCALL = {  # imported-API -> what a caller of it is probably doing (evidence for the identity record, not proof)
    "printf|puts|fprintf|putchar|snprintf|sprintf": "formats/prints text", "strcmp|strncmp|memcmp|strcasecmp": "compares strings/bytes",
    "atoi|atol|strtol|strtoul|sscanf|atoll|strtoll": "parses numeric text", "fopen|fread|fgets|fclose|open|read": "file I/O",
    "malloc|calloc|realloc|free": "manages heap memory", "exit|abort|__stack_chk_fail": "terminates/aborts", "strlen|strncpy|strcpy|memcpy|strchr": "string handling",
    "isdigit|isalpha|isspace|ctype_b_loc|toupper|tolower": "character classification"}

def ready(s):
    """pyghidra leaves a 'Batch Processing' transaction open on every program; end it so analysis objects can be joined/queried."""
    p = s.prog
    if p.getCurrentTransactionInfo() is not None:
        n = p.startTransaction("probe"); p.endTransaction(n, True)
        for i in range(n - 1, 0, -1):
            try: p.endTransaction(i, True)
            except Exception: continue
            if p.getCurrentTransactionInfo() is None: break
    return s

def user_functions(s): return [f for f in s.fm.getFunctions(True) if not (f.isExternal() or f.isThunk())]

def _target(s, f):
    t = f
    while t is not None and t.isThunk(): t = t.getThunkedFunction(False)
    return t or f

def _data_at(s, a):
    """('string', text, addr) | ('data', {label,size,bytes}, base_addr) for a referenced non-code address, else None.
    Undefined data (stripped tables) is read as a window up to the next defined data / 192 bytes: extent is a heuristic, flagged by size=0."""
    blk = s.prog.getMemory().getBlock(a)
    if blk is None or blk.isExecute() or not blk.isInitialized() or NOISE_BLOCKS.search(blk.getName()):
        return None
    d = s.listing.getDataContaining(a)
    if d is not None and d.hasStringValue():
        return "string", str(d.getValue())[:120], d.getMinAddress()
    base = d.getMinAddress() if d is not None else a
    sym = s.prog.getSymbolTable().getPrimarySymbol(base)
    size = int(d.getLength()) if d is not None and d.isDefined() else 0
    info = {"label": sym.getName() if sym else f"DAT_{base}", "size": size}
    if blk.getName() not in (".bss",):
        end = min(base.getOffset() + (size if 1 < size <= 192 else 192), blk.getEnd().getOffset() + 1)
        if not size > 1:
            nxt = s.listing.getDefinedDataAfter(base)
            if nxt is not None and base.getOffset() < nxt.getMinAddress().getOffset() < end and blk.contains(nxt.getMinAddress()):
                end = nxt.getMinAddress().getOffset()
        if end > base.getOffset():
            jp = _J["jpype"]; buf = jp.JArray(jp.JByte)(int(end - base.getOffset()))
            try:
                s.prog.getMemory().getBytes(base, buf); info["bytes"] = bytes(buf).rstrip(b"\x00").hex() or "00"
            except Exception:
                pass
    return "data", info, base

def facts(s, f):
    """Per-function facts shared by dossier, matching and diff (cached on the session)."""
    c = s.__dict__.setdefault("_facts", {})
    key = str(f.getEntryPoint())
    if key in c:
        return c[key]
    from ghidra.program.model.lang import OperandType as OT
    d = {"ninsn": 0, "consts": collections.Counter(), "strings": {}, "data": {}, "calls": collections.Counter(), "call_addrs": {},
         "imports": set(), "indirect_calls": 0, "indirect_jumps": 0, "branches": [], "mnemonics": collections.Counter()}
    last_cmp, body = None, f.getBody()
    for ins in s.listing.getInstructions(body, True):
        d["ninsn"] += 1
        mn, ft = ins.getMnemonicString(), ins.getFlowType()
        d["mnemonics"][mn] += 1
        scal = []
        for k in range(ins.getNumOperands()):
            t = ins.getOperandType(k)
            if OT.isScalar(t) and not OT.isDynamic(t) and not OT.isAddress(t):
                scal += [o.getSignedValue() for o in ins.getOpObjects(k) if hasattr(o, "getSignedValue")]
        stack_adj = mn in ("SUB", "ADD", "AND") and str(ins.getRegister(0)) in ("RSP", "ESP", "SP", "sp")
        if not stack_adj:
            for v in scal:
                if v not in TRIVIAL and not (-0x10000 < v < -16):   # drop frame offsets like -0x14
                    d["consts"][int(v)] += 1
        if mn.startswith(("CMP", "TEST", "CMN", "CCMP")):
            last_cmp = scal[0] if scal else None
        if ft.isConditional():
            d["branches"].append((mn, last_cmp))
        if ft.isJump() and ft.isComputed():
            d["indirect_jumps"] += 1
        resolved = False
        for r in ins.getReferencesFrom():
            to, rt = r.getToAddress(), r.getReferenceType()
            if r.isStackReference() or r.getToAddress().isStackAddress() or r.getToAddress().isRegisterAddress():
                continue
            if rt.isCall() or (rt.isJump() and not rt.isConditional() and not body.contains(to) and s.fm.getFunctionAt(to) is not None):
                g = s.fm.getFunctionAt(to)
                if g is None and r.isExternalReference():
                    nm = r.getExternalLocation().getLabel()
                    d["imports"].add(nm); d["calls"][nm] += 1; d["call_addrs"][nm] = None; resolved = True
                elif g is not None:
                    t = _target(s, g)
                    imp = g.isThunk() and t.isExternal()
                    nm = t.getName() if imp else g.getName()
                    d["calls"][nm] += 1; d["call_addrs"][nm] = str(g.getEntryPoint()); resolved = True
                    if imp or g.isExternal() or (g.getBody().getMinAddress().getAddressSpace().isExternalSpace()):
                        d["imports"].add(nm)
            elif rt.isData() and not rt.isFlow():
                x = _data_at(s, to)
                if x and x[0] == "string":
                    d["strings"][str(x[2])] = x[1]
                elif x:
                    d["data"].setdefault(str(x[2]), x[1])
        if ft.isCall() and not resolved:
            d["indirect_calls"] += 1
    spans = sorted((int(k, 16), v) for k, v in d["data"].items())
    keep, hi = {}, -1
    for off, v in spans:          # refs into the window of an earlier ref are the same table
        if off >= hi:
            keep[f"{off:08x}"] = v
            hi = off + len(v.get("bytes", "")) // 2
    d["data"] = keep
    c[key] = d
    return d

def fragments(s):
    """{fragment_entry: host_entry}: recovered nameless code that a directly preceding function jumps/falls into (stripped -O2 splits functions at cold paths)."""
    if "_frag" not in s.__dict__:
        s._frag = {}
        for r in s.meta["recovered"]:
            if r["name"] is None and r.get("address") and str(r.get("how", "")).startswith("disassembled code outside"):
                f = s.fm.getFunctionAt(s.addr("0x" + r["address"]))
                h = next((g for g in s.fm.getFunctions(f.getEntryPoint(), False) if g != f), None)
                if h is not None and f.getEntryPoint().subtract(h.getBody().getMaxAddress()) <= 16 and any(
                        f.getBody().contains(x.getToAddress()) for i in s.listing.getInstructions(h.getBody(), True)
                        for x in i.getReferencesFrom() if x.getReferenceType().isFlow() and not x.getReferenceType().isCall()):
                    s._frag[str(f.getEntryPoint())] = str(h.getEntryPoint())
    return s._frag

def parts_of(s, f):
    """f plus the recovered fragments that belong to it."""
    return [f] + [s.fm.getFunctionAt(s.addr("0x" + k)) for k, h in fragments(s).items() if h == str(f.getEntryPoint())]

def mfacts(s, f):
    """facts() of f merged with those of its recovered fragments."""
    ps = parts_of(s, f)
    if len(ps) == 1:
        return facts(s, f)
    out = {}
    for p in ps:
        for k, v in facts(s, p).items():
            if k not in out:
                out[k] = type(v)(v)
            elif isinstance(v, (int, collections.Counter)):
                out[k] = out[k] + v
            elif isinstance(v, dict):
                out[k].update(v)
            elif isinstance(v, set):
                out[k] |= v
            else:
                out[k] = out[k] + v
    return out

def cfg(s, f, max_blocks=16):
    """Basic blocks and edges (SimpleBlockModel). Loops = edges back to an earlier-or-same block."""
    from ghidra.program.model.block import BasicBlockModel
    mon, m, entry = _J["Monitor"](), BasicBlockModel(s.prog), f.getEntryPoint()
    body, blocks, edges, exits = _J["AddressSet"](), [], 0, 0
    for p in parts_of(s, f):
        body.add(p.getBody())
    for b in m.getCodeBlocksContaining(body, mon):
        succ = []
        it = b.getDestinations(mon)
        while it.hasNext():
            r = it.next()
            if body.contains(r.getDestinationAddress()):
                succ.append(int(r.getDestinationAddress().subtract(entry)))
        edges += len(succ)
        exits += not succ
        blocks.append({"at": int(b.getMinAddress().subtract(entry)), "n": int(b.getNumAddresses()), "to": succ})
    blocks.sort(key=lambda x: x["at"])
    loops = sum(1 for b in blocks for t in b["to"] if t <= b["at"])
    out = {"blocks": len(blocks), "edges": edges, "cyclomatic": edges - len(blocks) + 2, "loops": loops, "exits": exits,
           "block_list": blocks[:max_blocks]}
    if len(blocks) > max_blocks:
        out["block_list_truncated"] = f"{len(blocks) - max_blocks} more blocks in raw_output"
    return out

def call_scan(s):
    """Independent x86 byte scan for E8 rel32 call sites that point into executable memory: finds callers Ghidra did not disassemble."""
    if "_e8" in s.__dict__:
        return s._e8
    tgt = collections.defaultdict(list)
    if str(s.prog.getLanguage().getProcessor()) == "x86":
        ex = [(b.getStart().getOffset(), b.getEnd().getOffset()) for b in s.prog.getMemory().getBlocks() if b.isExecute()]
        for blk, buf in s.blocks_bytes():
            va = blk.getStart().getOffset()
            for m in re.finditer(b"\xe8(?=(.{4}))", buf, re.S) if blk.isExecute() else ():
                t = va + m.start() + 5 + int.from_bytes(m.group(1), "little", signed=True)
                if any(lo <= t <= hi for lo, hi in ex): tgt[t].append(va + m.start())
    s._e8 = tgt
    return tgt

def entry_refs(s):
    """Addresses inside the program entry function (where main's address is handed to __libc_start_main)."""
    if "_entry" not in s.__dict__:
        ep = [s.fm.getFunctionContaining(x) for x in s.prog.getSymbolTable().getExternalEntryPointIterator()]
        ef = next((e for e in ep if e is not None and any("libc_start_main" in n for n in facts(s, e)["imports"])), None)
        s._entry = {a.getOffset() for a in ef.getBody().getAddresses(True)} if ef else set()
    return s._entry

def relations(s, f):
    """callers/callees with coverage: explicit reasons why either list may be incomplete."""
    fa, d = f.getEntryPoint(), mfacts(s, f)
    fn, frag = _target(s, f), fragments(s)
    mine = {str(p.getEntryPoint()) for p in parts_of(s, f)}
    callees = [{"name": n, "addr": d["call_addrs"].get(n), "sites": k, "kind": "import" if n in d["imports"] else "internal"}
               for n, k in d["calls"].most_common()]
    cal, notes, addr_taken, seen_sites, from_none = {}, [], 0, set(), 0
    for r in s.refs.getReferencesTo(fa):
        rt, fr = r.getReferenceType(), r.getFromAddress()
        if rt.isCall() or (rt.isJump() and not f.getBody().contains(fr)):
            seen_sites.add(fr.getOffset())
            g = s.fm.getFunctionContaining(fr)
            if g is not None and str(g.getEntryPoint()) in frag:
                g = s.fm.getFunctionAt(s.addr("0x" + frag[str(g.getEntryPoint())]))
            if g is not None and str(g.getEntryPoint()) in mine:
                continue
            if g is None:
                from_none += 1
            else:
                e = cal.setdefault(g.getName(), {"name": g.getName(), "addr": str(g.getEntryPoint()), "sites": 0})
                e["sites"] += 1
        elif rt.isData() and not r.isEntryPointReference() and not fr.isExternalAddress():
            blk = s.prog.getMemory().getBlock(fr)
            ef = s.fm.getFunctionContaining(fr)
            if ef is not None and fr.getOffset() in entry_refs(s):
                notes.append("address passed by entry code to __libc_start_main (called by the C runtime)")
            else:
                addr_taken += not (blk is None or NOISE_BLOCKS.search(blk.getName()) or blk.getName().startswith('_elf'))
    cov_c, cov_e = [], []
    if from_none: cov_c.append(f"{from_none} call/jump reference(s) come from instructions inside no function (boundaries unresolved)")
    miss = [hex(x) for x in call_scan(s).get(fa.getOffset(), []) if x not in seen_sites and
            (s.listing.getInstructionContaining(s.addr(hex(x))) is None or s.listing.getInstructionAt(s.addr(hex(x))) is not None and not s.listing.getInstructionAt(s.addr(hex(x))).getFlowType().isCall())]
    if miss: cov_c.append(f"byte scan found {len(miss)} possible call site(s) to this entry that Ghidra has no reference for: {miss[:4]}")
    if addr_taken: cov_c.append(f"function address is taken {addr_taken}x (function pointer/vtable): indirect callers are not enumerable statically")
    if s.orphans: cov_c.append(f"{len(s.orphans)}+ disassembled instructions lie outside any function: callers inside them are invisible")
    if not cal and not from_none and fn.getName() not in ("main", "_start", "entry") and str(fa) not in s.recovered:
        cov_c.append("no callers found: callback, dead code, or callers missed (see above)")
    if str(fa) in s.recovered: cov_c.append("this function was recovered by Lite heuristics, its caller edges rely on that recovery")
    if d["indirect_calls"]: cov_e.append(f"{d['indirect_calls']} indirect call(s) with no resolved target (function pointers/virtual calls)")
    if d["indirect_jumps"]: cov_e.append(f"{d['indirect_jumps']} computed jump(s) (switch/jump table or tail dispatch) may hide callees")
    nb = f.getBody().getNumAddressRanges()
    bound = [f"function continues in {len(mine) - 1} recovered fragment(s) {sorted(mine - {str(fa)})}: merged here, but the fragment boundary is a heuristic"] if len(mine) > 1 else []
    if nb > 1:
        bound.append(f"body has {nb} disjoint address ranges (cold split or noncontiguous code)")
    nxt, end = s.listing.getInstructionAfter(f.getBody().getMaxAddress()), f.getBody().getMaxAddress()
    if nxt is not None and s.fm.getFunctionContaining(nxt.getAddress()) is None and nxt.getAddress().subtract(end) <= 16:
        bound.append("code immediately after the function end belongs to no function: the end may be mis-detected")
    st = lambda l: "partial" if l else "complete-as-far-as-ghidra-knows"
    return callees, list(cal.values()), {"callers": {"status": st(cov_c), "reasons": cov_c, **({"notes": sorted(set(notes))} if notes else {})},
                                         "callees": {"status": st(cov_e), "reasons": cov_e}, "function_boundary": {"status": "uncertain" if bound else "ok", "reasons": bound}}

def identify_role(s, f, d, g):
    """Rule-based 'what is this function': every claim carries the evidence that triggered it. Heuristic, never proof."""
    ev, role = [], []
    for pat, what in LIBCALL.items():
        hit = sorted(i for i in d["imports"] if re.fullmatch(pat, i.lstrip("_")))
        if hit:
            ev.append(f"calls {','.join(hit[:3])} -> {what}")
            role.append(what)
    cons = set(d["consts"])
    hashish = [c for c in cons if c in (0x1000193, 0x811C9DC5, 0x5BD1E995, 0x9E3779B9, 33, 31, 0x1F, 0xEDB88320, 0x04C11DB7)] if d["mnemonics"].get("XOR") else []
    if hashish and g["loops"]: role.insert(0, "hash/checksum loop"); ev.append(f"loop + XOR + constants {[hex(c) for c in hashish]}")
    magic = sorted({c for _, c in d["branches"] if c is not None and abs(c) >= 0xFFFF})
    if magic: role.insert(0, "threshold or magic-constant comparisons"); ev.append(f"compare against {[hex(m & 0xFFFFFFFF) for m in magic][:3]}")
    ndig = {0x30, 0x39, 0x2f, 0x3a} & cons
    if len(ndig) >= 2 and g["loops"]: role.insert(0, "character-class validation/parsing loop"); ev.append(f"loop with ASCII digit-range constants {[hex(c) for c in sorted(ndig)]}")
    if d["data"] and g["loops"] and not d["calls"]: role.insert(0, "table lookup/scan"); ev.append(f"loop over static data {[v['label'] for v in d['data'].values()][:2]} with no calls")
    if any(d["mnemonics"].get(m) for m in ("IDIV", "DIV", "CQO")):
        ev.append("signed/unsigned division/modulo present")
        if not d["calls"] and len(role) == 0:
            role.append("arithmetic helper (division/rounding)")
    if f.getName() == "main":
        role.insert(0, "program entry (main)")
    if d["mnemonics"].get("XOR") and (d["mnemonics"].get("IMUL") or d["mnemonics"].get("SHL")) and cons & {33, 31, 0x1000193, 0x5BD1E995} and "hash/checksum loop" not in role:
        role.insert(0, "multiply-xor mixing step (hash/checksum update)"); ev.append("XOR + multiply/shift with hash-style constant")
    inner = [n for n in d["calls"] if n not in d["imports"]]
    if not role and inner:
        role.append("coordinator of internal helpers"); ev.append(f"calls internal functions {inner[:4]} and uses constants {sorted(cons)[:4]}")
    if not role and not d["calls"]:
        role.append("leaf function without library calls")
        ev.append(f"{g['blocks']} blocks, {d['ninsn']} instructions, no calls")
    if d["strings"] and not any("string" in e for e in ev):
        ev.append(f"references {len(d['strings'])} string(s), e.g. {next(iter(d['strings'].values()))!r}")
    conf = "medium" if len(ev) >= 2 else "low"
    return {"label": role[0] if role else "unclassified", "also": role[1:4], "confidence": conf if role else "low", "evidence": ev[:6],
            "caveat": "rule-based inference from imports/constants/shape; decompile text is the ground for any decision"}

def _prune(data, cap):
    """Shrink the inline record to <= cap bytes; the full record is always on disk (raw_output)."""
    full, data = data, dict(data)
    data["data_refs"] = [{**r, "bytes": r["bytes"][:96] + ("..." if len(r.get("bytes", "")) > 96 else "")} if "bytes" in r else r for r in data["data_refs"]]
    for key, lim in (("constants", 12), ("strings", 6), ("data_refs", 6), ("callees", 12), ("callers", 10)):
        if len(canon(data)) > cap and isinstance(data.get(key), list) and len(data[key]) > lim:
            data[key] = data[key][:lim] + [f"... {len(full[key]) - lim} more in raw_output"]
    while len(canon(data)) > cap and data["control_flow"]["block_list"]:
        data["control_flow"]["block_list"] = data["control_flow"]["block_list"][:len(data["control_flow"]["block_list"]) // 2]
        data["control_flow"]["block_list_truncated"] = "block list shortened to fit budget; full list in raw_output"
    return data

def native_dossier(path, target, max_blocks=16, inline_bytes=3800, reveal=False, reveal_keys=None):
    from .masking import mask_literal, mask_source, set_reveal_keys, with_masked
    set_reveal_keys(reveal_keys)
    s = ready(__import__("lite.native", fromlist=["x"]).get_session(path))
    a, f = s.resolve(target)
    if f is None or f.isExternal():
        raise ToolError("not_in_function", f"{a} is not inside a user function", "use native_functions to list function entries")
    d, g = mfacts(s, f), cfg(s, f, int(max_blocks))
    callees, callers, cov = relations(s, f)
    r = s.dec.decompileFunction(f, 30, _J["Monitor"]())
    text = r.getDecompiledFunction().getC() if r.decompileCompleted() else None
    for p in parts_of(s, f)[1:]:   # recovered fragments are decompiled separately; append so the text covers the whole function
        rp = s.dec.decompileFunction(p, 30, _J["Monitor"]())
        text = (text or "") + f"\n/* ---- fragment {p.getEntryPoint()} (recovered by Lite) ---- */\n" + (rp.getDecompiledFunction().getC() if rp.decompileCompleted() else "")
    lim = ["pseudo-C is decompiler inference; names/types are synthetic", "constants are scalar instruction operands (tables are under data_refs)"]
    if text is None:
        lim.append(f"decompile failed: {r.getErrorMessage()}")
    elif "halt_baddata" in text or "Bad instruction" in text:
        lim.append("decompiler hit undecodable bytes: text is incomplete")
        cov["function_boundary"]["status"] = "uncertain"; cov["function_boundary"]["reasons"].append("decompiler reported bad data inside the body")
    text = mask_source(text, reveal)
    d["strings"] = {k: mask_literal(v, reveal) for k, v in d["strings"].items()}
    ep = f.getEntryPoint()
    nfrag = len(parts_of(s, f)) - 1
    info = {"name": f.getName(), "address": str(ep), "size_bytes": int(f.getBody().getNumAddresses()), "instructions": d["ninsn"], **({"fragments": nfrag} if nfrag else {}),
            "named": not re.match(r"(FUN|UndefinedFunction)_", f.getName()), "recovered_by_lite": str(ep) in s.recovered,
            "signature": f.getPrototypeString(False, False)}
    data = {"function": info, "control_flow": g, "callees": callees, "callers": callers, "coverage": cov,
            "constants": [{"v": v, "hex": hex(v & 0xFFFFFFFFFFFFFFFF), "n": n} for v, n in sorted(d["consts"].items(), key=lambda kv: (-kv[1], kv[0]))],
            "strings": [{"at": k, "text": v} for k, v in d["strings"].items()], "data_refs": [{"at": k, **v} for k, v in d["data"].items()],
            "imports": sorted(d["imports"]), "branches": [list(b) for b in d["branches"]][:20],
            "what_is_this": identify_role(s, f, d, g)}
    data = {**data, "what_is_this": {**data["what_is_this"], **({"evidence": [mask_source(mask_literal(e, reveal), reveal) for e in data["what_is_this"]["evidence"]]} if isinstance(data["what_is_this"].get("evidence"), list) else {})}}
    dm = with_masked(data)
    partial = any(v["status"] in ("partial", "uncertain") for v in cov.values())
    lim += [x for v in cov.values() for x in v["reasons"]]
    ev = _ev(s, "native_dossier", f"dossier({f.getName()}@{ep})", {"target": target, "max_blocks": max_blocks},
             summary=f"{f.getName()}@{ep}: {g['blocks']} blocks, {len(callees)} callees, {len(callers)} callers"
                     f"{' (coverage partial)' if partial else ''}, {len(d['strings'])} strings, role: {data['what_is_this']['label']}",
             data=dm, data_inline=_prune(dm, int(inline_bytes)), text=text, limitations=lim, partial=partial)
    return ev
