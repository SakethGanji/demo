"""py_disasm: static analysis of Python bytecode (.pyc, wheel, zipapp, directory) WITHOUT executing delivered code.
Code objects are read by an own bounded marshal reader (3.8-3.14 layouts; nothing is imported or executed). When the pyc magic equals the running interpreter's, marshal.loads +
dis give opcode-level facts (calls, comparisons, decorators, env reads, Alembic/SQLAlchemy ops); for any other version only code-object facts (names, line numbers, constants) are
available and the result is partial with a machine-readable reason."""
from __future__ import annotations
import dis, importlib.util, json, marshal, os, re, shutil, struct, subprocess, sys, types, zipfile
from pathlib import Path
from types import SimpleNamespace as NS
from .common import ToolError, make_evidence
from .masking import mask_literal, mask_value, set_reveal_keys, with_masked

MAX_PYC, MAX_ENTRIES, MAX_TOTAL, MAX_OBJS, MAX_DEPTH, MAX_FILES = 16 << 20, 5000, 256 << 20, 3_000_000, 120, 2000
HTTP = {"get", "post", "put", "delete", "patch", "head", "options", "websocket", "route", "api_route"}
DB = re.compile(r"^(?:op|batch_op)\.(\w+)$|^(?:sa|sqlalchemy)\.(Column|Table|ForeignKey|Index|UniqueConstraint|text)$|^(?:Column|Table|ForeignKey|text|create_engine|select|insert|update|delete)$")
BARE_DECOS = {"property", "staticmethod", "classmethod", "dataclass", "cached_property", "abstractmethod", "contextmanager", "asynccontextmanager", "wraps", "cache", "lru_cache", "setter"}
ENVRX = re.compile(r"^[A-Z][A-Z0-9_]{2,}$")


def version_of(magic: bytes):
    """minor version for a pyc magic (3.8-3.14) or None"""
    if magic[2:4] != b"\r\n":
        return None
    n = struct.unpack("<H", magic[:2])[0]
    for lo, hi, v in ((3400, 3413, 8), (3420, 3425, 9), (3430, 3439, 10), (3450, 3495, 11), (3500, 3531, 12), (3550, 3599, 13), (3600, 3699, 14)):
        if lo <= n <= hi:
            return v
    return None


class Bad(Exception):
    pass


class Reader:
    """bounded marshal reader producing plain data; code objects become SimpleNamespace with the co_* fields used here"""
    def __init__(self, d, ver):
        self.d, self.p, self.v, self.refs, self.n = d, 0, ver, [], 0

    def take(self, n):
        if n < 0 or self.p + n > len(self.d):
            raise Bad("truncated marshal data")
        self.p += n
        return self.d[self.p - n:self.p]

    def i32(self):
        return struct.unpack("<i", self.take(4))[0]

    def obj(self, depth=0):
        if depth > MAX_DEPTH:
            raise Bad("marshal nesting too deep")
        self.n += 1
        if self.n > MAX_OBJS:
            raise Bad("too many marshal objects")
        t = self.take(1)[0]
        flag, t = t & 0x80, chr(t & 0x7F)
        if t == "r":
            i = self.i32()
            if not 0 <= i < len(self.refs):
                raise Bad("bad back-reference")
            return self.refs[i]
        slot = None
        if flag:
            slot = len(self.refs)
            self.refs.append(None)
        v = self.value(t, depth + 1)
        if slot is not None:
            self.refs[slot] = v
        return v

    def count(self, n):
        if n > len(self.d) - self.p:
            raise Bad("collection length exceeds data")
        return n

    def value(self, t, dp):
        if t in "0NFTS.":
            return {"0": None, "N": None, "F": False, "T": True, "S": StopIteration, ".": ...}[t]
        if t == "i":
            return self.i32()
        if t == "l":
            n = self.i32()
            digs = struct.unpack(f"<{abs(n)}H", self.take(2 * self.count(abs(n)))) if n else ()
            return sum(x << (15 * k) for k, x in enumerate(digs)) * (1 if n >= 0 else -1)
        if t == "g":
            return struct.unpack("<d", self.take(8))[0]
        if t == "y":
            return complex(*struct.unpack("<dd", self.take(16)))
        if t == "f":
            return float(self.take(self.take(1)[0]).decode("ascii", "replace") or 0)
        if t in "satuAzZ":
            raw = self.take(self.count(self.take(1)[0] if t in "zZ" else self.i32()))
            return raw if t == "s" else raw.decode("utf-8", "replace")
        if t in "([<>)":
            n = self.take(1)[0] if t == ")" else self.i32()
            items = [self.obj(dp) for _ in range(self.count(n))]
            return {"<": set, ">": frozenset}.get(t, tuple if t in "()" else list)(map(_h, items)) if t in "<>" else (tuple(items) if t in "()" else items)
        if t == "{":
            out = {}
            while True:
                k = self.obj(dp)
                if k is None and self.d[self.p - 1:self.p] == b"0":
                    return out
                out[_h(k)] = self.obj(dp)
        if t == "c":
            return self.code(dp)
        raise Bad(f"unsupported marshal type {t!r}")

    def code(self, dp):
        if self.v >= 11:
            ac, po, ko, _st, fl = (self.i32() for _ in range(5))
            code, consts, names, lpn, _k, fn, name, qn = (self.obj(dp) for _ in range(8))
            line = self.i32()
            self.obj(dp), self.obj(dp)
            varnames = lpn if isinstance(lpn, tuple) else ()
        else:
            ac, po, ko, _nl, _st, fl = (self.i32() for _ in range(6))
            code, consts, names, varnames, _fv, _cv, fn, name = (self.obj(dp) for _ in range(8))
            line, qn = self.i32(), name
            self.obj(dp)
        if not isinstance(code, bytes) or not isinstance(consts, tuple) or not isinstance(names, tuple):
            raise Bad("malformed code object")
        return NS(co_argcount=ac, co_posonlyargcount=po, co_kwonlyargcount=ko, co_flags=fl, co_code=code, co_consts=consts, co_names=names, co_varnames=varnames,
                  co_filename=fn, co_name=name, co_qualname=qn, co_firstlineno=line)


def _h(x):
    try:
        hash(x)
        return x
    except TypeError:
        return repr(x)


def load_pyc(data: bytes):
    """-> (code, minor_version, native: bool, reasons). Raises ToolError-free Bad for unusable input."""
    if len(data) > MAX_PYC:
        raise Bad("pyc larger than size limit")
    ver = version_of(data[:4])
    if ver is None or len(data) < 16:
        raise Bad(f"unknown or unsupported pyc magic {data[:4].hex()} (supported: CPython 3.8-3.14)")
    reasons, cur = [], sys.version_info[1] if sys.version_info[0] == 3 else 0
    if data[:4] == importlib.util.MAGIC_NUMBER:
        try:
            c = marshal.loads(data[16:])      # data only: marshal builds code objects, it never runs them
            if isinstance(c, types.CodeType):
                return c, ver, True, reasons
        except (ValueError, EOFError, TypeError, RecursionError, MemoryError) as e:
            reasons.append(f"pyd.marshal_failed: {type(e).__name__}; fell back to own parser")
    if ver > cur:
        reasons.append(f"pyd.magic_newer_than_runtime: pyc is CPython 3.{ver}, runtime is 3.{cur}; parsed with own marshal reader (code-object facts only, no opcode analysis)")
    elif ver != cur:
        reasons.append(f"pyd.opcode_analysis_unavailable: pyc is CPython 3.{ver}, runtime is 3.{cur}; names/constants/lines only")
    r = Reader(data[16:], ver)
    c = r.obj()
    if not hasattr(c, "co_code"):
        raise Bad("top-level object is not a code object")
    return c, ver, False, reasons


def sources(path, reasons):
    """yield (id, bytes) for each pyc in a file / zip-like / directory, with guards"""
    p, total = Path(path), 0
    files = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file())[:MAX_FILES] if p.is_dir() else []
    if not files:
        raise ToolError("input_not_found", f"{path} is not a file or directory")
    stats = {"py_sources": 0, "pyc": 0, "archives": 0}
    for f in files:
        head = f.open("rb").read(4)
        rel = f.name if p.is_file() else str(f.relative_to(p))
        if zipfile.is_zipfile(f):
            stats["archives"] += 1
            with zipfile.ZipFile(f) as z:
                for zi in z.infolist()[:MAX_ENTRIES]:
                    n = zi.filename
                    if n.endswith(".py"):
                        stats["py_sources"] += 1
                    if not n.endswith(".pyc") or zi.is_dir():
                        continue
                    if zi.file_size > MAX_PYC or total + zi.file_size > MAX_TOTAL or (zi.compress_size and zi.file_size / zi.compress_size > 200):
                        reasons.append(f"pyd.entry_skipped: {rel}!{n} size/ratio guard")
                        continue
                    total += zi.file_size
                    with z.open(zi) as fh:
                        yield f"{rel}!{n}", fh.read(MAX_PYC + 1)
                if len(z.infolist()) > MAX_ENTRIES:
                    reasons.append(f"pyd.entries_capped: {len(z.infolist())} entries, first {MAX_ENTRIES} read")
        elif f.suffix == ".pyc" or version_of(head) is not None:
            if f.stat().st_size > MAX_PYC:
                reasons.append(f"pyd.file_skipped: {rel} over size limit")
                continue
            yield rel, f.read_bytes()
        elif f.suffix == ".py":
            stats["py_sources"] += 1
    sources.stats = stats


def lit(v, key=None):
    if isinstance(v, str):
        return (mask_value(key, v) if key else mask_literal(v))[:300]
    if isinstance(v, (bytes, bytearray)):
        return f"bytes[{len(v)}]"
    if isinstance(v, (tuple, list, frozenset, set)):
        return [lit(x, key) for x in list(v)[:20]]
    return v if isinstance(v, (int, float, bool, type(None))) else repr(v)[:40]


def walk(code, qual=""):
    """code and nested code objects with their dotted names"""
    q = (getattr(code, "co_qualname", None) or code.co_name) if qual is not None else code.co_name
    yield q, code
    for c in code.co_consts:
        if hasattr(c, "co_code"):
            yield from walk(c)


class Tracker:
    """tiny abstract interpreter over dis instructions: tokens since the last statement boundary -> call targets, decorators, comparisons, subscripts"""
    def __init__(self, code, rows, mod):
        self.code, self.rows, self.mod, self.cur, self.decos, self.classes = code, rows, mod, [], {}, {}
        self.kw, self.fn = (), (getattr(code, "co_qualname", None) or code.co_name)
        self.last_const_by_name, self.annotated = {}, []

    def row(self, kind, line, **kw):
        self.rows.append({"module": self.mod, "kind": kind, "function": self.fn, "line": line, **kw})

    def chain(self, toks):
        i = max((k for k, t in enumerate(toks) if t[0] == "n"), default=None)
        if i is None:
            return "", toks
        parts, j = [toks[i][1]], i + 1
        while j < len(toks) and toks[j][0] == "a":
            parts.append(toks[j][1])
            j += 1
        return ".".join(parts), toks[i:]

    def run(self):
        line = self.code.co_firstlineno
        for ins in dis.get_instructions(self.code):
            line = getattr(ins, "line_number", None) or line
            op, a, cur = ins.opname, ins.argval, self.cur
            if op in ("LOAD_GLOBAL", "LOAD_NAME", "LOAD_FAST", "LOAD_DEREF", "LOAD_FAST_CHECK", "LOAD_FAST_AND_CLEAR", "LOAD_FAST_LOAD_FAST", "LOAD_CLOSURE"):
                for nm in (a if isinstance(a, tuple) else (a,)):
                    cur.append(("n", nm))
            elif op in ("LOAD_ATTR", "LOAD_METHOD"):
                cur.append(("a", a) if cur else ("n", a))
            elif op == "LOAD_CONST":
                if hasattr(a, "co_code") and not any(t[0] == "b" for t in cur):
                    self.decorators(cur, a, line)
                cur.append(("k", a) if hasattr(a, "co_code") else ("c", a))
            elif op == "LOAD_BUILD_CLASS":
                cur.append(("b", None))
            elif op in ("BUILD_LIST", "BUILD_TUPLE") and isinstance(a, int):
                if a == 0:
                    cur.append(("c", []))
                elif len(cur) >= a and all(t[0] == "c" for t in cur[-a:]):
                    vals = [t[1] for t in cur[-a:]]
                    del cur[-a:]
                    cur.append(("c", vals))
            elif op == "LIST_EXTEND" and len(cur) >= 2 and cur[-2][1] == [] and cur[-1][0] == "c":
                cur[-2:] = [("c", list(cur[-1][1]))]
            elif op in ("CALL", "CALL_KW", "CALL_FUNCTION", "CALL_FUNCTION_KW", "CALL_METHOD", "CALL_FUNCTION_EX"):
                self.call(cur, line, op)
            elif op == "COMPARE_OP" or op == "CONTAINS_OP" or op == "IS_OP":
                sym = re.sub(r"^bool\((.*)\)$", r"\1", ins.argrepr) if op == "COMPARE_OP" else ("not in" if a else "in") if op == "CONTAINS_OP" else ("is not" if a else "is")
                ops = cur[-2:]
                consts = [lit(t[1]) for t in ops if t[0] == "c"]
                if consts:
                    left = [t[1] for t in ops if t[0] in "na"]
                    self.row("compare", line, op=sym, constants=consts, other=left[:2])
                del cur[-2:]
                cur.append(("r", None))
            elif op == "BINARY_SUBSCR":
                if len(cur) >= 2 and cur[-1][0] == "c":
                    ch, _ = self.chain(cur[:-1])
                    if ch.endswith("environ") and isinstance(cur[-1][1], str):
                        self.row("env", line, name=cur[-1][1], via=ch + "[]", default=None)
                del cur[-2:]
                cur.append(("r", None))
            elif op == "STORE_SUBSCR":
                if len(cur) >= 3 and cur[-2] == ("n", "__annotations__") and cur[-1][0] == "c":
                    self.annotated.append(cur[-1][1])
                cur.clear()
            elif op in ("STORE_NAME", "STORE_GLOBAL", "STORE_FAST", "STORE_ATTR", "POP_TOP", "RETURN_VALUE", "RETURN_CONST", "STORE_DEREF"):
                if op == "STORE_NAME" and cur and cur[-1][0] == "c" and not a.startswith("__"):
                    self.last_const_by_name[a] = (cur[-1][1], line)
                elif op == "STORE_NAME" and cur and cur[-1][0] == "r" and not a.startswith("__"):
                    self.last_const_by_name[a] = (cur[-1][1], line)
                cur.clear()
        return self

    def call(self, cur, line, op):
        kwn = ()
        if op in ("CALL_KW", "CALL_FUNCTION_KW") and cur and cur[-1][0] == "c" and isinstance(cur[-1][1], tuple):
            kwn = cur.pop()[1]
        ch, tail = self.chain(cur)
        args = [t[1] for t in tail if t[0] == "c"]
        kws = dict(zip(kwn, args[len(args) - len(kwn):])) if kwn and len(args) >= len(kwn) else {}
        args = args[:len(args) - len(kws)]
        k = next((t for t in cur if t[0] == "k"), None)
        if cur and any(t[0] == "b" for t in cur) and k is not None:          # class statement: build_class(<body>, 'Name', *bases)
            i = cur.index(k)
            bases, rest = [], cur[i + 2:]
            while rest:
                nm, sub = self.chain(rest)
                if not nm:
                    break
                bases.append(nm)
                rest = [t for t in rest if t not in sub]
            self.classes[k[1].co_name] = {"bases": bases, "decorators": self.deco_list(cur[:cur.index(("b", None))])}
            del cur[:]
            cur.append(("r", None))
            return
        if not ch:
            cur[:] = [("r", None)]
            return
        info = {"chain": ch, "args": args + list(kws.values()), "kw": kws}
        strs = [lit(x) for x in args]
        low = ch.rsplit(".", 1)[-1]
        if ch in ("os.getenv", "getenv") or ch.endswith("environ.get") or ch.endswith("environ.pop") or low in ("getenv",):
            self.row("env", line, name=args[0] if args and isinstance(args[0], str) else None, via=ch, default=lit(args[1], args[0] if isinstance(args[0], str) else None) if len(args) > 1 else None)
        elif DB.match(ch):
            self.row("dbop", line, call=ch, args=strs[:8])
        if ch not in ("os.getenv", "getenv") and not ch.endswith("environ.get"):
            self.row("call", line, target=ch, args=strs[:6], **({"kwargs": {k: lit(v, k) for k, v in kws.items()}} if kws else {}))
        cur[:] = cur[:len(cur) - len(tail)] + [("r", info)]

    def decorators(self, cur, fcode, line):
        for d in self.deco_list(cur):
            ch, args, last = d["chain"], d["args"], d["chain"].rsplit(".", 1)[-1]
            if last in HTTP and not d.get("bare"):
                path = next((x for x in args if isinstance(x, str)), None)
                meth = [m for x in (d.get("kw", {}).get("methods") or []) for m in ([x] if isinstance(x, str) else x if isinstance(x, (list, tuple)) else []) if isinstance(m, str)] or ([last.upper()] if last not in ("route", "api_route") else [])
                self.row("route", line, target=fcode.co_name, decorator=ch, path=path, methods=meth)
            elif not d.get("bare") or last in BARE_DECOS:
                self.row("decorator", line, target=fcode.co_name, decorator=ch, args=[lit(x) for x in args][:4])

    def deco_list(self, toks):
        out, cur = [], []
        for t in toks:
            if t[0] == "n" and cur:
                out.append(cur)
                cur = []
            cur.append(t)
        out.append(cur)
        res = []
        for g in out:
            ch, _ = self.chain(g)
            r = next((t[1] for t in g if t[0] == "r" and t[1]), None)
            if ch or r:
                res.append(r or {"chain": ch, "args": [], "bare": True})
        return res


def analyze(code, mod, native, rows):
    """rows for one module: modules, classes, functions, constants, plus opcode-level facts when native"""
    items, tr_by = [], {}
    for q, c in walk(code):
        is_cls = False
        if native:
            try:
                tr_by[q] = Tracker(c, rows, mod).run()
            except Exception as e:  # noqa
                rows.append({"module": mod, "kind": "unparsed", "function": q, "line": c.co_firstlineno, "reason": f"pyd.code_object_failed: {type(e).__name__}: {str(e)[:80]}"})
        items.append((q, c))
    cls_info = {}
    for tr in tr_by.values():
        cls_info.update(tr.classes)
    for q, c in items:
        nm = c.co_name
        kind = "module" if nm == "<module>" else "class" if nm in cls_info or not c.co_flags & 3 else "function"
        row = {"module": mod, "kind": kind, "name": q, "line": c.co_firstlineno, "args": c.co_argcount + c.co_kwonlyargcount}
        if kind == "class":
            row.update({"bases": cls_info[nm]["bases"]} if cls_info.get(nm, {}).get("bases") else {})
        rows.append(row)
        strs = [x for x in c.co_consts if isinstance(x, str)]
        nums = [x for x in c.co_consts if isinstance(x, (int, float)) and not isinstance(x, bool)]
        if strs or nums:
            rows.append({"module": mod, "kind": "constants", "function": q, "line": c.co_firstlineno, "strings": [lit(s) for s in strs[:150]], "numbers": nums[:100]})
        if not native:      # coarse fallback without opcodes: env-name-shaped strings next to environ/getenv names
            if {"environ", "getenv"} & set(c.co_names):
                for s in strs:
                    if ENVRX.match(s):
                        rows.append({"module": mod, "kind": "env", "function": q, "line": c.co_firstlineno, "name": s, "via": "candidate (no opcode analysis)"})
        tr = tr_by.get(q)
        if kind == "class" and tr is not None:
            ann = set(tr.annotated)
            for n_, (v, ln) in tr.last_const_by_name.items():
                rows.append({"module": mod, "kind": "field", "class": q, "name": n_, "line": ln, "annotated": n_ in ann,
                             "default": lit(v, n_) if not isinstance(v, dict) else {"call": v["chain"], "args": [lit(x, n_) for x in v["args"]][:6]}})
            for n_ in ann - set(tr.last_const_by_name):
                rows.append({"module": mod, "kind": "field", "class": q, "name": n_, "line": c.co_firstlineno, "annotated": True, "default": None})


def disasm(code, native, ver):
    """annotated listing of one code object (opcode level needs a native-version pyc)"""
    if not native:
        return None
    out = [f"; {code.co_qualname}  line {code.co_firstlineno}  args={code.co_argcount}  names={list(code.co_names)[:30]}"]
    line = 0
    for ins in dis.get_instructions(code):
        ln = getattr(ins, "line_number", None)
        mark = f"L{ln}" if ln and ln != line else ""
        line = ln or line
        arg = ins.argrepr
        if ins.opname.startswith("LOAD_CONST") and isinstance(ins.argval, str):
            arg = repr(mask_literal(ins.argval)[:200])
        note = ("  ; -> " + str(ins.argval)) if ins.opname.startswith("JUMP") or "JUMP" in ins.opname else ""
        out.append(f"{mark:>6} {ins.offset:>5}{'>' if ins.is_jump_target else ' '} {ins.opname:<22} {arg}{note}")
    return "\n".join(out)


def deq(o):
    """turn pyflow's string sentinels into masked quoted literals (values masked, names never)"""
    if isinstance(o, str):
        return re.sub(r"\x01(?:([^\x01-\x03]*)\x03)?([^\x01-\x03]*)\x02", lambda m: repr((mask_value(m.group(1), m.group(2)) if m.group(1) else mask_literal(m.group(2)))[:120]), o)
    if isinstance(o, list):
        return [deq(x) for x in o]
    if isinstance(o, dict):
        return {k: deq(v) for k, v in o.items()}
    return o


def flow_view(code, data, ver, native, target, ident, reasons):
    """-> (flow dict | None, module collections dict). CPython 3.13 (the runtime) in process; other 3.11/3.12 pycs through a matching interpreter running pyflow.py on the pyc DATA (marshal only, never the delivered code)."""
    from . import pyflow
    if native:
        f = pyflow.flow(code, target, ver) if target else None
        for b in (f or {}).get("blocks", []):
            b.pop("_ret_const", None)
        return f, pyflow.module_collections(code, ver)
    py = shutil.which(f"python3.{ver}") if 11 <= ver <= 13 else None
    if not py:
        reasons.append(f"pyd.flow_unavailable: {ident}: control-flow view needs CPython 3.11-3.13; this pyc is 3.{ver} and no python3.{ver} is installed")
        return None, {}
    try:
        r = subprocess.run([py, "-I", pyflow.__file__, target or "--collections"], input=data, capture_output=True, timeout=60, env={"PATH": "/usr/bin:/bin"})
        out = json.loads(r.stdout)
    except (subprocess.SubprocessError, ValueError, OSError) as e:
        reasons.append(f"pyd.flow_failed: {ident}: {type(e).__name__}: {str(e)[:80]}")
        return None, {}
    reasons.append(f"pyd.flow_best_effort: {ident}: CPython 3.{ver} bytecode analysed through python3.{ver}; branch/constant resolution is best effort (full support: CPython 3.13)")
    return out.get("flow"), out.get("collections") or {}


def py_disasm(path, kind="all", module="", function="", max_items=20000, reveal=False, reveal_keys=None):
    """Python bytecode (.pyc / .whl / .pyz / .zip / directory) analysed statically, NO execution of delivered code. kind=all|functions|classes|constants|compares|calls|routes|fields|env|dbops|modules|collections (collections = module-level lists/sets/dicts/tuples resolved to values);
    module= substring filter; function=NAME gives the annotated basic-block / branch view of that function (blocks with jump targets, compare(left, op, right) conditions with module constants resolved,
    returns/raises with constants, loops, exception handlers, decorator route paths); full for CPython 3.13, best effort for 3.11/3.12 (partial_reasons), other versions give names/constants/lines only. Rows: functions/classes/methods with lines, per-function constants, comparisons with constant operands, call targets, route decorators
    (path/method), pydantic/dataclass fields with defaults, env reads, Alembic/SQLAlchemy ops. Values are masked, names never. Paged with next_cursor; unparseable code objects/pycs are partial."""
    set_reveal_keys(reveal_keys)
    reasons, rows, texts, nmod, sourceless, flows = [], [], [], 0, False, []
    stats = {}
    try:
        for ident, data in sources(path, reasons):
            if module and module not in ident:
                continue
            nmod += 1
            try:
                code, ver, native, rs = load_pyc(data)
            except (Bad, struct.error, RecursionError, MemoryError, UnicodeError) as e:
                reasons.append(f"pyd.unparsed_pyc: {ident}: {str(e)[:100]}")
                continue
            reasons += [f"{r} [{ident}]" for r in rs]
            before = len(rows)
            analyze(code, ident, native, rows)
            if function or kind == "collections":
                f, cols = flow_view(code, data, ver, native, function, ident, reasons)
                if f:
                    from .pyflow import render
                    texts.append(f"== {ident}\n" + deq(render(f)))
                    flows.append({"module": ident, **deq(f)})
                if kind == "collections":
                    rows += [{"module": ident, "kind": "collection", "name": k, "value": deq(v)} for k, v in cols.items()]
                if function:
                    for q, c in walk(code):          # the opcode listing stays available under the block view (native version) or explains why it is not (other versions)
                        if q == function or c.co_name == function or q.endswith("." + function):
                            t = disasm(c, native, ver)
                            texts.append((f"-- opcode listing {q} --\n" + t) if t else f"; opcode listing unavailable for CPython 3.{ver} pyc on runtime 3.{sys.version_info[1]}; code size {len(c.co_code)} bytes, names={list(c.co_names)[:40]}")
                            if t is None and not f:
                                reasons.append(f"pyd.disasm_unavailable: {ident}:{q} (CPython 3.{ver})")
                            break
    except zipfile.BadZipFile as e:
        reasons.append(f"pyd.bad_zip: {e}")
    stats = getattr(sources, "stats", {})
    if stats.get("archives") and not stats.get("py_sources"):
        sourceless = True
    if not nmod:
        reasons.append("pyd.no_pyc_found: nothing with a supported pyc magic" + ("; the archive has no .py and no .pyc" if stats.get("archives") else ""))
    if function and not texts:
        raise ToolError("function_not_found", f"no function {function!r} in the analysed modules", "list names with kind=functions")
    want = {"all": None, "functions": {"function", "module"}, "classes": {"class"}, "constants": {"constants"}, "compares": {"compare"}, "calls": {"call"},
            "routes": {"route", "decorator"}, "fields": {"field"}, "env": {"env"}, "dbops": {"dbop"}, "modules": {"module"}, "collections": {"collection"}}.get(kind)
    if kind not in ("all", "functions", "classes", "constants", "compares", "calls", "routes", "fields", "env", "dbops", "modules", "collections"):
        raise ToolError("bad_param", "kind must be all|functions|classes|constants|compares|calls|routes|fields|env|dbops|modules|collections")
    rows.sort(key=lambda r: (r["module"], r.get("line", 0), r["kind"]))
    items = [r for r in rows if want is None or r["kind"] in want or r["kind"] == "unparsed"]
    for r in rows:
        if r["kind"] == "unparsed":
            reasons.append(r["reason"] + f" [{r['module']}:{r['function']}]")
    counts = {k: sum(r["kind"] == k for r in rows) for k in ("function", "class", "route", "env", "dbop", "field", "compare", "call")}
    capped = len(items) > int(max_items)
    reasons += [f"pyd.capped: {len(items)} rows, {int(max_items)} stored"] if capped else []
    ip = path if Path(path).is_file() else None
    return make_evidence("py_disasm", engine={"name": "lite-pydisasm", "version": "1"}, input_path=ip, command=["marshal reader + dis (no execution)"],
                         params={"path": str(path), "kind": kind, "module": module, "function": function, "max_items": max_items},
                         summary=f"{nmod} module(s); " + ", ".join(f"{v} {k}" for k, v in counts.items() if v) + ("; sourceless (no .py in archive)" if sourceless else ""),
                         items=items[:int(max_items)] if not function else None, text="\n".join(texts) if function else None,
                         data=with_masked({"modules": nmod, "counts": counts, **({"flow": flows} if flows else {}), "sourceless": sourceless, "container": stats, "runtime": f"3.{sys.version_info[1]}"}),
                         partial_reasons=reasons, limitations=["static facts only: calls/decorators/env reads come from a small stack-less token tracker over dis output (dynamic names, getattr, computed paths are not resolved)",
                                                                "string values masked by the shared rules (names of keys/variables/env variables are never masked); no delivered code is imported or executed"])
