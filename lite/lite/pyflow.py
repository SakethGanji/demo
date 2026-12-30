"""pyflow: annotated basic-block / branch view of ONE function's bytecode, plus module-level constant collections. Standalone (no lite imports) so it can also run
under another CPython minor version (python3.11 / python3.12 -I pyflow.py FUNCTION < pyc): marshal.loads builds code objects from data only, nothing delivered is executed.
Strings are emitted between \\x01 ... \\x02 (a key name and \\x03 before the value when it belongs to a dict key / name) so the caller applies the shared masker to values only."""
import dis, json, marshal, operator, re, sys

HTTP = {"get", "post", "put", "delete", "patch", "head", "options", "websocket", "route", "api_route"}
OPS = {"+": operator.add, "-": operator.sub, "*": operator.mul, "//": operator.floordiv, "%": operator.mod, "|": operator.or_, "&": operator.and_}


class E(str):
    """expression text (not a constant)"""


class Call(E):
    name, args, kw = "", (), {}


class CodeRef(E):
    qual = ""


class S(list):
    """set / frozenset literal (kept as an ordered list)"""
    fz = False


class N:
    """module-level constant referenced by name"""
    def __init__(self, name, val):
        self.name, self.val = name, val


class Func:
    def __init__(self, qual):
        self.qual = qual


NULL = E("<NULL>")


def U(x):
    return x.val if isinstance(x, N) else x


def unwrap(v):
    v = U(v)
    if isinstance(v, S):
        s = S(unwrap(x) for x in v); s.fz = v.fz
        return s
    if isinstance(v, (list, tuple)):
        return type(v)(unwrap(x) for x in v)
    if isinstance(v, dict):
        return {k: unwrap(x) for k, x in v.items()}
    return v


def plain(v):
    v = U(v)
    if isinstance(v, (E, Func)):
        return False
    return all(plain(x) for x in (v.values() if isinstance(v, dict) else v)) if isinstance(v, (list, tuple, dict)) else True


def R(v, key=None, d=0):
    if isinstance(v, N):
        return f"{v.name}={R(v.val, v.name, d)}"
    if isinstance(v, E):
        return str(v)
    if isinstance(v, Func):
        return f"<function {v.qual}>"
    if isinstance(v, str):
        v = v[:200].replace("\x01", "").replace("\x02", "").replace("\x03", "")
        return "\x01" + (str(key).replace("\x03", "") + "\x03" if key else "") + v + "\x02"
    if isinstance(v, (bytes, bytearray)):
        return f"bytes[{len(v)}]"
    if isinstance(v, dict) and d < 4:
        it = [f"{R(k, None, d + 1)}: {R(x, k if isinstance(k, str) else key, d + 1)}" for k, x in list(v.items())[:40]]
        return "{" + ", ".join(it) + (f", ...(+{len(v) - 40})" if len(v) > 40 else "") + "}"
    if isinstance(v, (list, tuple, S, set, frozenset)) and d < 4:
        o, c = ("[", "]") if type(v) is list else ("(", ")") if type(v) is tuple else ("{", "}")
        seq = list(v)
        return ("frozenset" if getattr(v, "fz", False) or isinstance(v, frozenset) else "") + o + ", ".join(R(x, key, d + 1) for x in seq[:60]) + (f", ...(+{len(seq) - 60})" if len(seq) > 60 else "") + c
    return repr(v)[:60]


def hk(k):
    k = unwrap(k)
    try:
        hash(k)
        return k
    except TypeError:
        return str(k)


class Ctx:
    def __init__(self, ver):
        self.ver, self.consts, self.decos = ver, {}, {}


def sim(code, ctx, ins_list, init=()):
    """symbolic stack walk over a list of instructions; returns info about calls, comparisons, returns, raises and caught exception classes"""
    ver, st = ctx.ver, list(init)
    info = {"calls": [], "cmp": None, "catches": [], "rets": [], "raises": [], "names": []}
    kwn = ()

    def pop(n=1):
        return [st.pop() if st else E("?") for _ in range(n)][::-1]
    for ins in ins_list:
        op, a = ins.opname, ins.argval
        if op in ("LOAD_CONST", "LOAD_SMALL_INT"):
            if hasattr(a, "co_code"):
                c = CodeRef(f"<code {a.co_name}>"); c.qual = getattr(a, "co_qualname", a.co_name); st.append(c)
            else:
                st.append(a)
        elif op in ("LOAD_FAST", "LOAD_FAST_CHECK", "LOAD_DEREF", "LOAD_CLASSDEREF", "LOAD_FAST_AND_CLEAR", "LOAD_CLOSURE"):
            st.append(E(a))
        elif op == "LOAD_FAST_LOAD_FAST":
            st += [E(x) for x in a]
        elif op in ("LOAD_GLOBAL", "LOAD_NAME"):
            v = ctx.consts.get(a)
            if v is not None and not isinstance(v, (Func, E)):
                info["names"].append(a)
                st.append(N(a, v))
            else:
                st.append(E(a))
            if op == "LOAD_GLOBAL" and ver >= 11 and ins.arg & 1:
                st.append(NULL)
        elif op == "PUSH_NULL":
            st.append(NULL)
        elif op in ("LOAD_ATTR", "LOAD_METHOD"):
            o = pop()[0]
            st.append(E(f"{o.name if isinstance(o, N) else R(o)}.{a}"))
            if op == "LOAD_METHOD" or (ver >= 12 and ins.arg & 1):
                st.append(NULL)
        elif op == "BINARY_OP":
            x, y = pop(2)
            sym = ins.argrepr.rstrip("=") or "?"
            try:
                if sym in OPS and plain(x) and plain(y):
                    st.append(OPS[sym](unwrap(x), unwrap(y)))
                    continue
            except Exception:
                pass
            st.append(E(f"({R(x)} {sym} {R(y)})"[:200]))
        elif op == "BINARY_SUBSCR":
            x, y = pop(2)
            try:
                st.append(unwrap(x)[unwrap(y)] if plain(x) and plain(y) and isinstance(unwrap(x), (list, tuple, dict, str)) else E(f"{R(x)}[{R(y)}]"))
            except Exception:
                st.append(E(f"{R(x)}[{R(y)}]"))
        elif op in ("BUILD_LIST", "BUILD_TUPLE", "BUILD_SET"):
            it = pop(ins.arg) if ins.arg else []
            st.append(tuple(it) if op == "BUILD_TUPLE" else S(it) if op == "BUILD_SET" else list(it))
        elif op == "BUILD_MAP":
            kv = pop(2 * ins.arg) if ins.arg else []
            st.append({hk(kv[i]): kv[i + 1] for i in range(0, len(kv), 2)})
        elif op == "BUILD_CONST_KEY_MAP":
            keys = pop()[0]
            vals = pop(ins.arg)
            st.append(dict(zip(keys, vals)) if isinstance(keys, tuple) else E("{...}"))
        elif op in ("LIST_EXTEND", "SET_UPDATE", "DICT_UPDATE", "DICT_MERGE"):
            it = unwrap(pop()[0])
            tgt = st[-ins.arg] if 0 < ins.arg <= len(st) else None
            if isinstance(tgt, list) and isinstance(it, (list, tuple, set, frozenset)):
                tgt.extend(it)
            elif isinstance(tgt, dict) and isinstance(it, dict):
                tgt.update(it)
        elif op in ("LIST_APPEND", "SET_ADD", "MAP_ADD"):
            pop(2 if op == "MAP_ADD" else 1)
        elif op == "BUILD_STRING":
            parts = pop(ins.arg)
            st.append("".join(parts) if all(isinstance(p, str) and not isinstance(p, E) for p in parts) else E("f-string(" + ", ".join(R(p) for p in parts) + ")"))
        elif op == "KW_NAMES":
            kwn = a
        elif op in ("CALL", "CALL_KW", "CALL_FUNCTION", "CALL_FUNCTION_KW"):
            if op in ("CALL_KW", "CALL_FUNCTION_KW"):
                kwn = pop()[0]
            args = pop(ins.arg or 0)
            raw = pop(2)
            if not ins.arg and isinstance(raw[1], Func) and raw[0] is not NULL:       # decorator application: @deco def f  ->  CALL 0 with the function in the self slot
                ctx.decos.setdefault(raw[1].qual, []).append(raw[0])
                st.append(raw[1])
                continue
            slots = [s for s in raw if s is not NULL]
            fn = slots[-1] if slots else E("?")
            kws = dict(zip(kwn, args[len(args) - len(kwn):])) if kwn and isinstance(kwn, tuple) else {}
            pos = args[:len(args) - len(kws)]
            kwn = ()
            name = fn.name if isinstance(fn, N) else R(fn)
            if len(pos) == 1 and not kws and isinstance(pos[0], Func):
                ctx.decos.setdefault(pos[0].qual, []).append(fn)       # decorator application: @fn  def f
                st.append(pos[0])
                continue
            if name in ("set", "frozenset", "list", "tuple") and len(pos) == 1 and plain(pos[0]) and isinstance(unwrap(pos[0]), (list, tuple, set, frozenset)):
                v = unwrap(pos[0])
                s = S(v) if name in ("set", "frozenset") else tuple(v) if name == "tuple" else list(v)
                if name == "frozenset":
                    s.fz = True
                st.append(s)
                continue
            c = Call(f"{name}({', '.join([R(x) for x in pos] + [k + '=' + R(v, k) for k, v in kws.items()])})"[:300])
            c.name, c.args, c.kw = name, [unwrap(x) for x in pos], {k: unwrap(v) for k, v in kws.items()}
            info["calls"].append(c)
            st.append(c)
        elif op == "COMPARE_OP":
            l, r = pop(2)
            sym = re.sub(r"^bool[(](.*)[)]$", r"\1", ins.argrepr)
            c = E(f"compare({R(l)}, {sym}, {R(r)})")
            info["cmp"] = c
            st.append(c)
        elif op in ("CONTAINS_OP", "IS_OP"):
            l, r = pop(2)
            sym = ("not in" if a else "in") if op == "CONTAINS_OP" else ("is not" if a else "is")
            c = E(f"compare({R(l)}, {sym}, {R(r)})")
            info["cmp"] = c
            st.append(c)
        elif op == "UNARY_NOT":
            st.append(E(f"not({R(pop()[0])})"))
        elif op == "CHECK_EXC_MATCH":
            l, r = pop(2)
            info["catches"].append(R(r))
            st.append(E("exc_match"))
        elif op == "MAKE_FUNCTION":
            c = pop()[0]
            if ver < 13:
                pop(sum(bool((ins.arg or 0) & b) for b in (1, 2, 4, 8)))
            st.append(Func(getattr(c, "qual", "?")))
        elif op == "SET_FUNCTION_ATTRIBUTE":
            f = pop(2)[1]
            st.append(f)
        elif op == "LOAD_BUILD_CLASS":
            st += [E("build_class"), NULL]
        elif op in ("STORE_NAME", "STORE_GLOBAL"):
            v = pop()[0]
            if code.co_name == "<module>" and not isinstance(v, (E, Func)) and not a.startswith("__") and plain(v):
                ctx.consts[a] = unwrap(v)
        elif op == "RETURN_CONST":
            info["rets"].append(a)
        elif op == "RETURN_VALUE":
            info["rets"].append(pop()[0])
        elif op == "RAISE_VARARGS":
            info["raises"].append(R(pop(min(ins.arg, 1))[0]) if ins.arg else "reraise")
        elif op == "COPY":
            st.append(st[-ins.arg] if len(st) >= ins.arg else E("?"))
        elif op == "FOR_ITER":
            info["iter"] = st[-1] if st else E("?")
            st.append(E("<item>"))
        elif "POP_JUMP" in op:
            info["cond"] = pop()[0]
        elif op in ("PRECALL", "TO_BOOL", "FORMAT_VALUE", "FORMAT_SIMPLE", "CONVERT_VALUE", "NOP", "RESUME", "CACHE"):
            pass
        elif op == "POP_TOP":
            pop()
        else:
            try:
                ef = dis.stack_effect(ins.opcode, ins.arg if ins.opcode >= dis.HAVE_ARGUMENT else None, jump=False)
            except Exception:
                ef = 0
            if ef < 0:
                pop(-ef)
            else:
                st.extend([E("?")] * ef)
    info["top"] = st[-1] if st else None
    info["stack"] = st
    return info


def walk(code):
    yield code
    for c in code.co_consts:
        if hasattr(c, "co_code"):
            yield from walk(c)


def prepare(module, ver):
    """run the module body first (constants), then every nested body (decorators); returns Ctx"""
    ctx = Ctx(ver)
    for c in walk(module):
        try:
            sim(c, ctx, list(dis.get_instructions(c)))
        except Exception:
            pass
    return ctx


def module_collections(module, ver):
    ctx = prepare(module, ver)
    return {k: R(v, k) for k, v in ctx.consts.items() if isinstance(v, (list, tuple, dict, S, set, frozenset)) and v}


def cond_polarity(op):
    return "IF_FALSE" in op and "false" or "IF_TRUE" in op and "true" or op.endswith("IF_NONE") and "none" or op.endswith("IF_NOT_NONE") and "notnone" or None


def flow(module, target, ver):
    """-> dict for the function whose qualname/name/suffix matches target, or None"""
    ctx = prepare(module, ver)
    code = next((c for c in walk(module) if c is not module and (getattr(c, "co_qualname", c.co_name) == target or c.co_name == target or getattr(c, "co_qualname", "").endswith("." + target))), None)
    if code is None:
        return None
    qual = getattr(code, "co_qualname", code.co_name)
    ins = list(dis.get_instructions(code))
    by_off = {i.offset: k for k, i in enumerate(ins)}
    entries = list(getattr(dis.Bytecode(code), "exception_entries", []))
    lead = {0} | {e.target for e in entries} | {e.start for e in entries} | {e.end for e in entries if e.end in by_off}
    for k, i in enumerate(ins):
        jmp = "JUMP" in i.opname or i.opname == "FOR_ITER"
        if jmp and isinstance(i.argval, int):
            lead.add(i.argval)
        if (jmp or i.opname.startswith("RETURN") or i.opname in ("RAISE_VARARGS", "RERAISE")) and k + 1 < len(ins):
            lead.add(ins[k + 1].offset)
    starts = sorted(o for o in lead if o in by_off)
    bid = {o: f"B{n}" for n, o in enumerate(starts)}
    blocks, handlers, prev = [], {e.target for e in entries}, None
    for n, s in enumerate(starts):
        end = starts[n + 1] if n + 1 < len(starts) else ins[-1].offset + 2
        seg = [i for i in ins[by_off[s]:] if i.offset < end]
        info = sim(code, ctx, seg, prev["stack"] if prev and prev["fall"] == bid[s] else ())
        last, nxt = seg[-1], bid.get(end)
        succ, term = [], None
        pol = cond_polarity(last.opname) if "POP_JUMP" in last.opname or "JUMP_IF" in last.opname else None
        if last.opname == "FOR_ITER":
            lv = next((x.argval for x in ins[by_off[last.offset] + 1:by_off[last.offset] + 4] if x.opname.startswith("STORE_")), "?")
            term = f"for {lv} in {R(info.get('iter', E('?')))}"
            succ = [("body", nxt), ("exhausted", bid.get(last.argval))]
        elif pol:
            cv = info.get("cond")
            ctext = str(cv) if isinstance(cv, E) and cv.startswith("compare(") else f"compare({R(cv)}, {'is not' if pol == 'notnone' else 'is'}, None)" if pol in ("none", "notnone") else f"test({R(cv)})"
            tgt = bid.get(last.argval)
            ft, jt = ("true", "false") if pol == "false" else ("false", "true")
            term = f"if {ctext}"
            succ = [(ft, nxt), (jt, tgt)]
        elif "JUMP" in last.opname and isinstance(last.argval, int):
            succ = [("jump", bid.get(last.argval))]
            if last.argval <= last.offset:
                term = "loop back-edge"
        elif last.opname.startswith("RETURN") or last.opname in ("RAISE_VARARGS", "RERAISE"):
            pass
        elif nxt:
            succ = [("next", nxt)]
        prev = {"stack": info["stack"], "fall": nxt if (last.opname == "FOR_ITER" or not (pol or "JUMP" in last.opname or last.opname.startswith("RETURN") or last.opname in ("RAISE_VARARGS", "RERAISE"))) else None}
        blocks.append({"id": bid[s], "offset": s, "lines": sorted({getattr(i, "line_number", None) or getattr(i, "positions", None) and i.positions.lineno for i in seg} - {None}) or None,
                       "terminator": term, "successors": [{"on": o, "to": t} for o, t in succ if t], "calls": [str(c) for c in info["calls"]][:12],
                       "returns": [R(x) for x in info["rets"]], "raises": info["raises"], "catches": info["catches"],
                       "handler": s in handlers, "covered_by": sorted({bid[e.target] for e in entries if e.start <= s < e.end and e.target in bid}),
                       "_ret_const": [x for x in info["rets"] if plain(x)], "names": info["names"]})
    for b in blocks:
        if b["lines"]:
            b["lines"] = [b["lines"][0], b["lines"][-1]]
    loops = {}
    for b in blocks:
        for sc in b["successors"]:
            if next(x for x in blocks if x["id"] == sc["to"])["offset"] <= b["offset"]:
                loops.setdefault(sc["to"], []).append(b["id"])
    for b in blocks:
        b["loop_header"] = b["id"] in loops
        b["back_edges_from"] = loops.get(b["id"], [])
        if b["handler"] and not b["catches"]:
            b["handler_kind"] = "cleanup (finally / with / bare except)"
    decos = ctx.decos.get(qual, [])[::-1]
    routes = []
    for d in decos:
        last = getattr(d, "name", "").rsplit(".", 1)[-1]
        if isinstance(d, Call) and last in HTTP:
            path = next((x for x in d.args if isinstance(x, str)), None)
            methods = d.kw.get("methods") or ([last.upper()] if last not in ("route", "api_route", "websocket") else [])
            routes.append({"decorator": d.name, "path": path, "methods": list(methods) if isinstance(methods, (list, tuple, S)) else [str(methods)]})
    used = {n for b in blocks for n in b["names"]}
    return {"function": qual, "line": code.co_firstlineno, "blocks": blocks, "decorators": [R(d) for d in decos], "routes": routes,
            "return_constants": [R(x) for b in blocks for x in b["_ret_const"]], "raises": [r for b in blocks for r in b["raises"]],
            "loops": sorted(loops), "handlers": [b["id"] for b in blocks if b["handler"]],
            "module_constants_used": {n: R(ctx.consts[n], n) for n in sorted(used)}}


def render(f):
    out = [f"function {f['function']}  line {f['line']}"]
    out += [f"  decorator {d}" for d in f["decorators"]] + [f"  route {','.join(r['methods']) or '*'} {r['path']}" for r in f["routes"]]
    for b in f["blocks"]:
        tags = ["loop header (back-edges from " + ", ".join(b["back_edges_from"]) + ")" if b["loop_header"] else "", "exception handler" + (" for " + ", ".join(b["catches"]) if b["catches"] else f" [{b.get('handler_kind', '')}]") if b["handler"] else "",
                "inside try: handler " + ", ".join(b["covered_by"]) if b["covered_by"] else ""]
        out.append(f"{b['id']} @{b['offset']}" + (f" L{b['lines'][0]}" + (f"-{b['lines'][1]}" if b['lines'][1] != b['lines'][0] else "") if b["lines"] else "") + "".join(f"  [{t}]" for t in tags if t))
        out += [f"    call {c}" for c in b["calls"]]
        if b["terminator"]:
            out.append("    " + b["terminator"] + "  ->  " + "  ".join(f"{s['on']}:{s['to']}" for s in b["successors"]))
        elif b["successors"]:
            out.append("    -> " + "  ".join(f"{s['to']}" for s in b["successors"]))
        out += [f"    return {r}" for r in b["returns"]] + [f"    raise {r}" for r in b["raises"]]
    if f["module_constants_used"]:
        out.append("module constants used:")
        out += [f"  {k} = {v}" for k, v in f["module_constants_used"].items()]
    return "\n".join(out)


def main():            # helper entry: pyflow.py FUNCTION < pyc  (runs under any CPython 3.11-3.13)
    data = sys.stdin.buffer.read()
    mod = marshal.loads(data[16:])
    ver = sys.version_info[1]
    f = flow(mod, sys.argv[1], ver) if sys.argv[1] != "--collections" else None
    for b in (f or {}).get("blocks", []):
        b.pop("_ret_const", None)
    json.dump({"flow": f, "collections": module_collections(mod, ver), "version": ver}, sys.stdout)


if __name__ == "__main__":
    main()
