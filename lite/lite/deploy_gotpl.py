"""Small Go-template subset interpreter for helm_read / deploy_graph: text, {{- -}} trim, comments, if/else if/else, with, range (maps sorted by key), define/template/block/include/tpl,
variables ($x := ..., $), pipelines and ~60 sprig/helm functions. Pure data evaluation: no file, network or process access. Unsupported functions render as a marker and are reported."""
from __future__ import annotations
import base64, hashlib, json, re
import yaml


class TplError(Exception):
    pass


class Unsupported:
    def __init__(self, fn):
        self.fn = fn

    def __str__(self):
        return f"<unsupported:{self.fn}>"


TOK = re.compile(r'\s*(?:(?P<str>"(?:\\.|[^"\\])*")|(?P<raw>`[^`]*`)|(?P<num>-?\d+(?:\.\d+)?)(?![\w.])|(?P<asg>:=|=(?!=))|(?P<var>\$\w*(?:\.\w+)*)|(?P<fld>\.\w+(?:\.\w+)*|\.(?!\w))|(?P<id>[A-Za-z_]\w*)|(?P<p>[()|,]))')


def lex(src):
    """-> [("text", s, line) | ("act", body, line)]"""
    out, pos, line = [], 0, 1
    for m in re.finditer(r"\{\{(-\s)?(.*?)(\s-)?\}\}", src, re.S):
        txt = src[pos:m.start()]
        if m.group(1):
            txt = txt.rstrip()
        if out and out[-1][0] == "trimnext":
            out.pop()
            txt = txt.lstrip()
        if txt:
            out.append(("text", txt, line))
        line += src.count("\n", pos, m.start())
        body = m.group(2).strip()
        if body.startswith("/*"):
            body = ""
        if body or True:
            out.append(("act", body, line))
        line += src.count("\n", m.start(), m.end())
        pos = m.end()
        if m.group(3):
            out.append(("trimnext", "", line))
    tail = src[pos:]
    if out and out[-1][0] == "trimnext":
        out.pop()
        tail = tail.lstrip()
    if tail:
        out.append(("text", tail, line))
    return out


def tokenize(body):
    toks, i = [], 0
    while i < len(body):
        m = TOK.match(body, i)
        if not m or m.end() == i:
            if not body[i:].strip():
                break
            raise TplError(f"bad token near {body[i:i + 20]!r}")
        k = m.lastgroup
        toks.append((k, m.group(k)))
        i = m.end()
    return toks


def parse(items, defs, i=0, stop=("end",)):
    """-> (nodes, next_index, terminator_body)"""
    nodes = []
    while i < len(items):
        kind, val, line = items[i]
        if kind == "text":
            nodes.append(("text", val, line))
        elif kind == "act":
            w = val.split(None, 1)
            head = w[0] if w else ""
            rest = w[1] if len(w) > 1 else ""
            if head in ("end", "else") or (head == "else" and rest.startswith("if")):
                if head == "end" or head == "else":
                    return nodes, i, val
            if head in ("if", "with", "range"):
                body, j, term = parse(items, defs, i + 1)
                els = []
                while term.split(None, 1)[0] == "else":
                    t2 = term.split(None, 1)[1] if len(term.split(None, 1)) > 1 else ""
                    if t2.startswith("if ") or t2.startswith("with "):
                        sub, j, term = parse(items, defs, j + 1)
                        els = [(t2.split()[0], t2.split(None, 1)[1], sub, [], line)]
                        # chained else-if: remaining else belongs to the sub node
                        while term.split(None, 1)[0] == "else":
                            e2, j, term = parse(items, defs, j + 1)
                            els[0] = (els[0][0], els[0][1], els[0][2], e2, line)
                        break
                    els, j, term = parse(items, defs, j + 1)
                nodes.append((head, rest, body, els, line))
                i = j
            elif head in ("define", "block"):
                name = tokenize(rest)[0][1][1:-1]
                body, j, _ = parse(items, defs, i + 1)
                defs[name] = body
                if head == "block":
                    nodes.append(("template", rest, [], [], line))
                i = j
            elif head == "break" or head == "continue":
                nodes.append((head, "", [], [], line))
            elif val:
                nodes.append(("act", val, [], [], line))
        i += 1
    return nodes, i, "end"


def truthy(v):
    return not (v is None or v is False or v == 0 or v == "" or v == [] or v == {} or isinstance(v, Unsupported) and False)


def to_s(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return str(int(v)) if v == int(v) else f"{v:g}"
    if isinstance(v, (dict, list)):
        return json.dumps(v, sort_keys=True) if isinstance(v, dict) else "[" + " ".join(to_s(x) for x in v) + "]"
    return str(v)


def to_yaml(v):
    if v is None or v == {} or v == []:
        return "{}" if isinstance(v, dict) else "[]" if isinstance(v, list) else "null"
    return yaml.safe_dump(v, default_flow_style=False, sort_keys=True, allow_unicode=True, width=10**6).rstrip("\n")


def indent(n, s):
    pad = " " * int(n)
    return "\n".join(pad + l if l else l for l in to_s(s).split("\n"))


def _cmp(a, b):
    try:
        return (a > b) - (a < b)
    except TypeError:
        return (to_s(a) > to_s(b)) - (to_s(a) < to_s(b))


def _default(d, v=None, *_):
    return v if truthy(v) else d


def _dict(*a):
    return {to_s(a[i]): a[i + 1] if i + 1 < len(a) else None for i in range(0, len(a), 2)}


def _required(msg, v=None):
    if v is None or v == "":
        raise TplError(f"required: {msg}")
    return v


def _trunc(n, s):
    return to_s(s)[:int(n)] if int(n) >= 0 else to_s(s)[int(n):]


def _printf(f, *a):
    it = iter(a)
    def rep(m):
        c = m.group(2)
        if c == "%":
            return "%"
        v = next(it, None)
        if c in "dvs" and m.group(1) == "" or c in "dvsqt":
            return json.dumps(to_s(v)) if c == "q" else to_s(v)
        try:
            return ("%" + m.group(1) + c) % v
        except Exception:
            return to_s(v)
    return re.sub(r"%([-+# 0-9.]*)([a-zA-Z%])", rep, f)


FUNCS = {
    "default": _default, "quote": lambda *a: " ".join('"' + to_s(x).replace("\\", "\\\\").replace('"', '\\"') + '"' for x in a if x is not None), "squote": lambda *a: " ".join("'" + to_s(x) + "'" for x in a),
    "toYaml": to_yaml, "toJson": lambda v: json.dumps(v, sort_keys=True, separators=(",", ":")), "toPrettyJson": lambda v: json.dumps(v, sort_keys=True, indent=2),
    "fromYaml": lambda s: yaml.safe_load(to_s(s)) or {}, "fromJson": lambda s: json.loads(to_s(s)),
    "indent": indent, "nindent": lambda n, s: "\n" + indent(n, s), "required": _required, "upper": lambda s: to_s(s).upper(), "lower": lambda s: to_s(s).lower(), "title": lambda s: to_s(s).title(),
    "trim": lambda s: to_s(s).strip(), "trimAll": lambda c, s: to_s(s).strip(c), "trimSuffix": lambda x, s: to_s(s)[:-len(x)] if x and to_s(s).endswith(x) else to_s(s), "trimPrefix": lambda x, s: to_s(s)[len(x):] if x and to_s(s).startswith(x) else to_s(s),
    "replace": lambda a, b, s: to_s(s).replace(a, b), "printf": _printf, "print": lambda *a: "".join(to_s(x) for x in a), "println": lambda *a: " ".join(to_s(x) for x in a) + "\n",
    "eq": lambda a, *b: any(a == x for x in b), "ne": lambda a, b: a != b, "lt": lambda a, b: _cmp(a, b) < 0, "gt": lambda a, b: _cmp(a, b) > 0, "le": lambda a, b: _cmp(a, b) <= 0, "ge": lambda a, b: _cmp(a, b) >= 0,
    "not": lambda a: not truthy(a), "empty": lambda a: not truthy(a), "len": lambda a: len(a) if a is not None else 0, "hasKey": lambda m, k: isinstance(m, dict) and k in m,
    "list": lambda *a: list(a), "tuple": lambda *a: list(a), "dict": _dict, "b64enc": lambda s: base64.b64encode(to_s(s).encode()).decode(), "b64dec": lambda s: base64.b64decode(to_s(s)).decode("utf-8", "replace"),
    "sha256sum": lambda s: hashlib.sha256(to_s(s).encode()).hexdigest(), "toString": to_s, "int": lambda v: int(float(v)) if v not in (None, "") else 0, "int64": lambda v: int(float(v)) if v not in (None, "") else 0, "float64": lambda v: float(v),
    "ternary": lambda a, b, c: a if truthy(c) else b, "coalesce": lambda *a: next((x for x in a if truthy(x)), None), "join": lambda sep, l: sep.join(to_s(x) for x in (l or [])), "splitList": lambda sep, s: to_s(s).split(sep),
    "contains": lambda sub, s: sub in to_s(s), "hasPrefix": lambda p, s: to_s(s).startswith(p), "hasSuffix": lambda p, s: to_s(s).endswith(p), "keys": lambda m: sorted(m or {}), "values": lambda m: [m[k] for k in sorted(m or {})],
    "first": lambda l: l[0] if l else None, "last": lambda l: l[-1] if l else None, "has": lambda x, l: x in (l or []), "kindIs": lambda k, v: {"string": isinstance(v, str), "map": isinstance(v, dict), "slice": isinstance(v, list), "bool": isinstance(v, bool), "int": isinstance(v, int) and not isinstance(v, bool), "float64": isinstance(v, float), "invalid": v is None}.get(k, False),
    "typeOf": lambda v: type(v).__name__, "add": lambda *a: sum(int(x) for x in a), "sub": lambda a, b: int(a) - int(b), "mul": lambda *a: __import__("math").prod(int(x) for x in a), "div": lambda a, b: int(a) // int(b), "mod": lambda a, b: int(a) % int(b),
    "max": lambda *a: max(a), "min": lambda *a: min(a), "trunc": _trunc, "nospace": lambda s: re.sub(r"\s", "", to_s(s)), "regexMatch": lambda rx, s: re.search(rx, to_s(s)) is not None, "regexReplaceAll": lambda rx, s, r: re.sub(rx, r, to_s(s)),
    "merge": lambda d, *a: {**{k: v for x in reversed(a) for k, v in x.items()}, **d}, "mergeOverwrite": lambda d, *a: {**d, **{k: v for x in a for k, v in x.items()}}, "pick": lambda m, *k: {x: m[x] for x in k if x in m}, "omit": lambda m, *k: {x: v for x, v in m.items() if x not in k},
    "append": lambda l, v: [*(l or []), v], "prepend": lambda l, v: [v, *(l or [])], "uniq": lambda l: list(dict.fromkeys(l)), "sortAlpha": lambda l: sorted(to_s(x) for x in l), "reverse": lambda l: list(reversed(l)), "compact": lambda l: [x for x in l if truthy(x)],
    "kebabcase": lambda s: re.sub(r"[\s_]+", "-", re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", to_s(s))).lower(), "snakecase": lambda s: re.sub(r"[\s-]+", "_", re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", to_s(s))).lower(), "cat": lambda *a: " ".join(to_s(x) for x in a if x is not None),
    "semverCompare": None, "lookup": lambda *a: {}, "fail": lambda m: (_ for _ in ()).throw(TplError(f"fail: {m}")), "and": None, "or": None, "index": None, "get": lambda m, k: (m or {}).get(k, ""), "set": lambda m, k, v: m.__setitem__(k, v) or m,
    "abbrev": lambda n, s: to_s(s) if len(to_s(s)) <= int(n) else to_s(s)[:int(n) - 3] + "...", "html": to_s, "urlquote": lambda s: __import__("urllib.parse").parse.quote(to_s(s)), "base": lambda p: to_s(p).rstrip("/").rsplit("/", 1)[-1], "dir": lambda p: to_s(p).rsplit("/", 1)[0] if "/" in to_s(p) else ".", "ext": lambda p: "." + to_s(p).rsplit(".", 1)[-1] if "." in to_s(p) else "",
}
NONDET = {"now", "randAlphaNum", "randAlpha", "randNumeric", "uuidv4", "genPrivateKey", "genCA", "genSignedCert", "genSelfSignedCert", "bcrypt", "htpasswd", "derivePassword", "env", "expandenv", "getHostByName", "date", "dateInZone", "randAscii", "htmlDate", "ago"}
SKIP_SCAN = {"if", "else", "end", "with", "range", "define", "template", "block", "break", "continue", "include", "tpl", "true", "false", "nil", "and", "or", "index", "semverCompare", "lookup", "required", "fail", "print", "printf"}


class Renderer:
    def __init__(self, root, defs=None):
        self.root, self.defs, self.unsupported, self.warnings, self.depth, self.steps = root, defs if defs is not None else {}, {}, [], 0, 0

    def add_defs(self, src):
        parse(lex(src), self.defs)

    # ---- expressions ----
    def field(self, v, names):
        for n in names:
            v = v.get(n) if isinstance(v, dict) else None
        return v

    def operand(self, toks, i, dot, env):
        k, s = toks[i]
        if k == "str":
            return json.loads(s) if "\\" in s else s[1:-1], i + 1
        if k == "raw":
            return s[1:-1], i + 1
        if k == "num":
            return (float(s) if "." in s else int(s)), i + 1
        if k == "var":
            parts = s.split(".")
            if parts[0] not in env:
                raise TplError(f"undefined variable {parts[0]}")
            return self.field(env[parts[0]], parts[1:]), i + 1
        if k == "fld":
            return (dot if s == "." else self.field(dot, s[1:].split("."))), i + 1
        if k == "p" and s == "(":
            v, i = self.pipeline(toks, i + 1, dot, env)
            if i >= len(toks) or toks[i][1] != ")":
                raise TplError("missing )")
            i += 1
            while i < len(toks) and toks[i][0] == "fld" and toks[i][1] != ".":
                v, i = self.field(v, toks[i][1][1:].split(".")), i + 1
            return v, i
        if k == "id":
            if s in ("true", "false"):
                return s == "true", i + 1
            if s == "nil":
                return None, i + 1
            return self.call(s, [], dot, env), i + 1
        raise TplError(f"unexpected {s!r}")

    def command(self, toks, i, dot, env, piped=()):
        if i >= len(toks):
            raise TplError("empty command")
        k, s = toks[i]
        if k == "id" and s not in ("true", "false", "nil"):
            args, i = [], i + 1
            while i < len(toks) and toks[i][1] not in ("|", ")") and toks[i][0] != "asg":
                if toks[i][0] == "id" and toks[i][1] in ("and", "or") and False:
                    break
                v, i = self.operand(toks, i, dot, env)
                args.append(v)
            return self.call(s, args + list(piped), dot, env, lazy=(toks, i)), i
        v, i = self.operand(toks, i, dot, env)
        return v, i

    def pipeline(self, toks, i, dot, env):
        decl = None
        if i + 1 < len(toks) and toks[i][0] == "var" and toks[i + 1][0] == "asg":
            decl = (toks[i][1], toks[i + 1][1])
            i += 2
        elif i + 3 < len(toks) and toks[i][0] == "var" and toks[i + 1][1] == "," and toks[i + 2][0] == "var" and toks[i + 3][0] == "asg":
            decl = ((toks[i][1], toks[i + 2][1]), toks[i + 3][1])
            i += 4
        v, i = self.command(toks, i, dot, env)
        while i < len(toks) and toks[i][1] == "|":
            v, i = self.command(toks, i + 1, dot, env, piped=(v,))
        if decl:
            if isinstance(decl[0], str):
                env[decl[0]] = v
        return v, i

    def call(self, fn, args, dot, env, lazy=None):
        self.steps += 1
        if self.steps > 200000:
            raise TplError("step budget exhausted")
        try:
            if fn in ("and", "or"):
                for a in args:
                    if (fn == "and") != truthy(a):
                        return a
                return args[-1] if args else None
            if fn == "index":
                v = args[0]
                for k in args[1:]:
                    v = v.get(k) if isinstance(v, dict) else (v[int(k)] if isinstance(v, list) and -len(v) <= int(k) < len(v) else None)
                return v
            if fn == "include":
                return self.include(args[0], args[1] if len(args) > 1 else None)
            if fn == "tpl":
                sub = Renderer(self.root, self.defs)
                sub.depth = self.depth + 1
                if sub.depth > 6:
                    raise TplError("tpl recursion limit")
                out = sub.render_string(to_s(args[0]), args[1] if len(args) > 1 else dot)
                self.unsupported.update(sub.unsupported)
                return out
            if fn == "semverCompare":
                self.unsupported.setdefault(fn, 0)
                self.unsupported[fn] += 1
                return True            # constraint not evaluated: assume satisfied, reported as partial
            if fn in FUNCS and FUNCS[fn]:
                return FUNCS[fn](*args)
            if fn in env.get("$fns", {}):
                return env["$fns"][fn](*args)
        except TplError:
            raise
        except Exception as e:
            raise TplError(f"{fn}: {type(e).__name__}: {e}")
        self.unsupported[fn] = self.unsupported.get(fn, 0) + 1
        return Unsupported(fn)

    def include(self, name, ctx):
        if name not in self.defs:
            raise TplError(f"template {name!r} not defined")
        self.depth += 1
        if self.depth > 30:
            raise TplError("include recursion limit")
        try:
            return "".join(t for t, *_ in self.exec(self.defs[name], ctx, {"$": ctx}))
        finally:
            self.depth -= 1

    # ---- execution ----
    def exec(self, nodes, dot, env):
        out = []
        for n in nodes:
            kind = n[0]
            if kind == "text":
                out.append((n[1], n[2], True))
            elif kind == "act":
                try:
                    toks = tokenize(n[1])
                    v, _ = self.pipeline(toks, 0, dot, env)
                    if toks and toks[0][0] == "var" and len(toks) > 1 and toks[1][0] == "asg":
                        continue
                    out.append((to_s(v), n[4], False))
                except TplError as e:
                    if str(e).startswith(("required", "fail")):
                        raise
                    self.warnings.append(f"line {n[4]}: {e}")
                    out.append((f"<error:{e}>", n[4], False))
            elif kind == "template":
                toks = tokenize(n[1])
                name = toks[0][1][1:-1]
                ctx = self.operand(toks, 1, dot, env)[0] if len(toks) > 1 else None
                out.append((self.include(name, ctx), n[4], False))
            elif kind in ("if", "with"):
                toks = tokenize(n[1])
                v, _ = self.pipeline(toks, 0, dot, env)
                if truthy(v) and not isinstance(v, Unsupported):
                    out += self.exec(n[2], v if kind == "with" else dot, env if kind == "if" else dict(env))
                elif n[3]:
                    out += self.exec(n[3], dot, env)
            elif kind == "range":
                toks = tokenize(n[1])
                kv = vv = None
                i = 0
                if toks and toks[0][0] == "var" and len(toks) > 1 and toks[1][0] == "asg":
                    vv, i = toks[0][1], 2
                elif len(toks) > 3 and toks[0][0] == "var" and toks[1][1] == "," and toks[3][0] == "asg":
                    kv, vv, i = toks[0][1], toks[2][1], 4
                coll, _ = self.pipeline(toks, i, dot, dict(env))
                if isinstance(coll, dict):
                    pairs = [(k, coll[k]) for k in sorted(coll)]
                elif isinstance(coll, list):
                    pairs = list(enumerate(coll))
                elif isinstance(coll, int) and not isinstance(coll, bool):
                    pairs = list(enumerate(range(coll)))
                else:
                    pairs = []
                if not pairs:
                    out += self.exec(n[3], dot, env) if n[3] else []
                for k, v in pairs[:5000]:
                    e = dict(env)
                    if vv:
                        e[vv] = v
                    if kv:
                        e[kv] = k
                    try:
                        out += self.exec(n[2], v, e)
                    except _Break:
                        break
                    except _Continue:
                        continue
            elif kind == "break":
                raise _Break()
            elif kind == "continue":
                raise _Continue()
        return out

    def render_string(self, src, ctx):
        defs = dict(self.defs)
        nodes, _, _ = parse(lex(src), defs)
        self.defs.update(defs)
        return "".join(t for t, *_ in self.exec(nodes, ctx, {"$": ctx}))

    def render_file(self, src, ctx):
        """-> (text, linemap) ; linemap[i] = template source line of output line i+1 (first piece that put visible text on it)"""
        nodes, _, _ = parse(lex(src), self.defs)
        pieces = self.exec(nodes, ctx, {"$": ctx})
        lm, found, text = [pieces[0][1] if pieces else 1], False, "".join(p[0] for p in pieces)
        for t, line, is_text in pieces:
            for k, seg in enumerate(t.split("\n")):
                if k:
                    lm.append(line + (k if is_text else 0))
                    found = False
                if seg.strip() and not found:
                    lm[-1] = line + (k if is_text else 0)
                    found = True
        return text, lm


class _Break(Exception):
    pass


class _Continue(Exception):
    pass
