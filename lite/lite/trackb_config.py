"""Track B config files: config_read flattens INI/properties/YAML/XML(.config)/nginx/.env/TOML into key -> value with file:line and classifies keys.
Self-contained per file: no cross-file linking (bundle_map does that)."""
from __future__ import annotations
import re
from pathlib import Path
from .javaprops import parse_properties
from .masking import fingerprint, key_secret, mask_shapes, mask_value, set_reveal_keys
from .trackb_common import evidence, files_under, read_text, rel

CONF_EXT = {".js", ".mjs", ".cjs", ".json", ".ini", ".cfg", ".conf", ".cnf", ".properties", ".yaml", ".yml", ".xml", ".config", ".env", ".toml", ".inf", ".settings", ".props", ".security"}
CONF_NAMES = {".env", "nginx.conf", "web.config", "app.config", "my.cnf", "php.ini"}
MAX_ENTRIES = 20000
CS_VAL = re.compile(r"(?i)\b(?:server|data source|host|provider|initial catalog|database|driver|uid|user id)\s*=[^;]+;|^(?:jdbc:|mongodb(?:\+srv)?://|redis://|rediss://|amqp://|postgres(?:ql)?://|mysql://|oracle:|odbc:|sqlserver://)")
FQDN = re.compile(r"^(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}$|^\d{1,3}(?:\.\d{1,3}){3}$|^localhost$")
BOOL = re.compile(r"(?i)^(true|false|yes|no|on|off|enabled?|disabled?|0|1)$")


def classify(key, value):
    k, v, last = key.lower(), str(value).strip(), re.split(r"[./@\\\[\]]+", key.lower().strip("./@"))[-1] or key.lower()
    c = []
    if key_secret(key):
        c.append("credential")
    if CS_VAL.search(v) or re.search(r"connection[_-]?string|(^|[_.-])dsn$|jdbc[_.-]?url", last):
        c.append("connection_string")
    elif re.match(r"^[a-z][a-z0-9+.-]{1,12}://", v, re.I):
        c.append("url")
    if re.search(r"(^|[_.-])(host|hostname|server|addr|address|endpoint|ip|domain|server_name|listen_address)$", last) or FQDN.match(v) and v == v.lower():
        c.append("host")
    if re.search(r"port$", last) and re.fullmatch(r"\d{1,5}", v) and 0 < int(v) < 65536 or re.fullmatch(r"(?:listen)", last) and re.search(r"\b\d{2,5}\b", v):
        c.append("port")
    if re.match(r"^(?:/|~/|\./|\.\./|[A-Za-z]:\\|\\\\)", v) or re.search(r"(dir|path|file|folder|home|root|location|log)$", last) and v and not BOOL.match(v):
        c.append("path")
    if re.search(r"timeout|ttl|interval|retry|retries|delay|expir|keepalive|wait|period|backoff|max_age", k):
        c.append("timeout")
    if re.search(r"(^|[_.-])(enable|enabled|disable|disabled|feature|flag|toggle|switch|use|is|allow|debug)([_.-]|$)", last) and BOOL.match(v) or re.search(r"feature|toggle|flag", k) and BOOL.match(v):
        c.append("feature_flag")
    return c


def _odd_bs(v):
    return (len(v) - len(v.rstrip("\\"))) & 1


def _ini(text, sections=True, reasons=None):
    """INI / fallback key-value reader. Trailing-backslash continuation (next line's leading whitespace dropped, as java.util.Properties) and, in INI files, indented
    continuation lines (configparser). A value that ends in a backslash but is followed by a new key / section / blank line is a path-like value, not a continuation."""
    reasons = reasons if reasons is not None else []
    sec, out, lines = "", [], re.split(r"\r\n|\r|\n", text)
    i, n = 0, len(lines)
    keyish = re.compile(r"(?:export\s+)?[^\s=:#;\[][^=:]*[=:]|\[[^\]]+\]")
    while i < n:
        raw = lines[i]
        line = raw.strip()
        i += 1
        if not line or line[0] in "#;!":
            continue
        m = re.match(r"\[([^\]]+)\]", line) if sections else None
        if m:
            sec = m.group(1).strip()
            continue
        m = re.match(r"(?:export\s+)?([^=:\s][^=:]*?)\s*[=:]\s*(.*)$", line) or re.match(r"([^\s=:]+)\s+(.+)$", line)
        if not m:
            continue
        start, key, v = i, (sec + "." if sec else "") + m.group(1).strip(), m.group(2)
        while _odd_bs(v):
            nxt = lines[i] if i < n else None
            if nxt is None:
                if not re.match(r"(?:[A-Za-z]:)?[\\/]", v.strip()):
                    v = v[:-1]
                reasons.append(f"config.dangling_continuation: line {start} ends with a backslash at end of file")
                break
            if not nxt.strip() or (not nxt[:1].isspace() and keyish.match(nxt.strip())):
                reasons.append(f"config.trailing_backslash_kept: line {start} ends with a backslash followed by a blank line or a new entry: kept literally, not a continuation")
                break
            v = v[:-1] + nxt.lstrip()
            i += 1
        v = v.strip()
        if sections:        # configparser: lines indented deeper than the key (blank lines and comments between them allowed) extend its value
            ind, j, extra = len(raw) - len(raw.lstrip()), i, []
            while j < n and (not lines[j].strip() or lines[j].strip()[0] in "#;" or len(lines[j]) - len(lines[j].lstrip()) > ind):
                if lines[j].strip() and lines[j].strip()[0] not in "#;":
                    v += "\n" * (len(extra) + 1) + lines[j].strip()
                    extra, i = [], j + 1
                elif not lines[j].strip():
                    extra.append("")
                j += 1
        if len(v) > 1 and v[0] == v[-1] and v[0] in "'\"":
            v = v[1:-1]
        elif re.search(r"\s[#;]\s", v) and not sections:
            v = re.split(r"\s#\s", v)[0]
        out.append((start, key, v))
    return out


def _dotenv(text, reasons):
    """.env: KEY=value, `export`, 'single' (literal) and "double" (escapes) quotes that may span lines, ` #` inline comments, trailing-backslash joins."""
    out, lines, i, n = [], re.split(r"\r\n|\r|\n", text), 0, 0
    n = len(lines)
    while i < n:
        raw = lines[i].strip()
        i += 1
        m = re.match(r"(?:export\s+)?([A-Za-z_][\w.-]*)\s*=\s*(.*)$", raw)
        if not raw or raw[0] == "#" or not m:
            if raw and raw[0] != "#":
                reasons.append(f"dotenv.unparsed_line: line {i} is not KEY=value and was skipped")
            continue
        start, v = i, m.group(2)
        if v[:1] in ("'", '"'):
            q, body, k = v[0], v[1:], 0
            while True:
                j = next((x for x in range(len(body)) if body[x] == q and (q == "'" or len(body[:x]) - len(body[:x].rstrip("\\")) & 1 == 0)), -1)
                if j >= 0:
                    body = body[:j]
                    break
                if i >= n:
                    reasons.append(f"dotenv.unterminated_quote: line {start} opens {q} that is never closed; rest of file taken as the value")
                    break
                body += "\n" + lines[i]
                i += 1
            v = re.sub(r"\\(.)", lambda e: {"n": "\n", "t": "\t", "r": "\r"}.get(e.group(1), e.group(1)), body) if q == '"' else body
        else:
            v = re.split(r"\s+#", v, 1)[0].rstrip()
            while _odd_bs(v) and i < n:
                reasons.append(f"dotenv.backslash_continuation: line {i} joined with the next line (not part of every dotenv dialect)")
                v = v[:-1] + re.split(r"\s+#", lines[i].strip(), 1)[0]
                i += 1
        out.append((start, m.group(1), v))
    return out


def _yaml(text, reasons=None):
    """All documents of a stream (docN. prefix when more than one); anchors/aliases are expanded (merge keys `<<` merged in place), bounded by a node budget; safe compose only: no tags are constructed."""
    import yaml
    reasons = reasons if reasons is not None else []
    docs = list(yaml.compose_all(text, Loader=yaml.SafeLoader))     # held: id() of freed nodes must never be reused
    out, partial, budget, aliases = [], False, 200000, 0
    for di, doc in enumerate(docs, 1):
        stack = [(doc, f"doc{di}" if len(docs) > 1 else "", False)]
        while stack and len(out) < MAX_ENTRIES and budget > 0:
            n, path, merge = stack.pop()
            budget -= 1
            if n is None:
                continue
            if isinstance(n, yaml.MappingNode):
                ks = [k.value for k, _ in n.value if isinstance(k, yaml.ScalarNode) and k.tag != "tag:yaml.org,2002:merge"]
                if len(set(ks)) < len(ks):
                    reasons.append(f"yaml.duplicate_key: {path or '(root)'} defines {sorted({k for k in ks if ks.count(k) > 1})[:3]} more than once (a loader keeps the last; all are listed)")
                for k, v in reversed(n.value):
                    m = k.tag == "tag:yaml.org,2002:merge"
                    stack.append((v, path if m else f"{path}.{k.value}" if path else str(k.value), m))
            elif isinstance(n, yaml.SequenceNode):
                for i, v in reversed(list(enumerate(n.value))):
                    stack.append((v, path if merge else f"{path}[{i}]", merge))
            elif isinstance(n, yaml.ScalarNode):
                out.append((n.start_mark.line + 1, path or "(root)", n.value))
    if budget <= 0 or len(out) >= MAX_ENTRIES:
        partial = True
        reasons.append("yaml.expansion_capped: alias/anchor expansion stopped at the node budget (alias bomb or very large stream); the listing is incomplete")
    return out, partial


def _xml(text, reasons=None):
    """`text` is already decoded (textdecode honoured the prolog), so expat is told it is UTF-8: otherwise it applies the prolog encoding a second time (mojibake). A parse error keeps
    the entries read so far and adds `xml.parse_error` (truncated / malformed documents are never silently complete)."""
    from xml.parsers import expat
    reasons = reasons if reasons is not None else []
    out, stack, buf, ekeys, sibs, full, kids = [], [], [], [], [{}], [], []     # full/kids: text of the whole subtree in document order (mixed content: text, child text, tails)
    p = expat.ParserCreate("utf-8")

    def start(tag, attrs):
        path = "/".join([*stack, tag])
        stack.append(tag)
        buf.append("")
        if kids:
            kids[-1] = True
        kids.append(False)
        full.append("")
        a = {k.lower(): v for k, v in attrs.items()}
        kk = a.get("key") or a.get("name") or a.get("id")
        vk = next((x for x in ("value", "connectionstring", "url", "uri", "path") if x in a), None)
        sibs.append({})
        ekeys.append(kk if kk and not vk else None)           # <entry key="password">value</entry>: the text belongs to the named key
        ln = p.CurrentLineNumber
        if kk and vk:
            out.append((ln, "/".join(stack[:-1] + [kk]), a[vk]))
            for x, y in a.items():
                if x not in ("key", "name", "id", vk):
                    out.append((ln, "/".join(stack[:-1] + [kk]) + "@" + x, y))
        else:
            out.extend((ln, f"{path}@{k}", v) for k, v in attrs.items())

    def end(tag):
        t, ek = buf.pop().strip(), ekeys.pop()
        sibs.pop()
        sub, had = full.pop(), kids.pop()
        if full:
            full[-1] += sub
        if had and t:
            t = " ".join(sub.split())[:4096]            # mixed content: the element's text is text + child text + tails in order, not only its direct text nodes
        if t and tag in ("param-name", "property-name", "env-entry-name", "name", "key"):
            sibs[-1]["n"] = t
        elif t and not ek and sibs[-1].get("n") and (tag.endswith("-value") or tag in ("value", "string")):
            ek = sibs[-1]["n"]            # <context-param><param-name>jwtSecret</param-name><param-value>v</param-value>: the value belongs to the named key
        if t:
            out.append((p.CurrentLineNumber, "/".join(stack[:-1] + [ek]) if ek else "/".join(stack), t))
        stack.pop()

    def bad_entity(*a):
        raise ValueError("DTD entity declarations are refused")
    p.StartElementHandler, p.EndElementHandler = start, end
    def chars(d):
        if buf and len(buf[-1]) < 4096:
            buf[-1] += d
        if full and len(full[-1]) < 8192:
            full[-1] += d
    p.CharacterDataHandler = chars
    p.EntityDeclHandler = bad_entity
    p.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    try:
        p.Parse(text.encode("utf-8", "replace"), True)
    except expat.ExpatError as e:
        reasons.append(f"xml.parse_error: {e}; {len(out)} entries read before it (document malformed, or it ends mid-token / with unterminated elements: it may be truncated)")
    return out


def _toml(text):
    """Real TOML (tomllib): dotted table paths, arrays as key[i], array-of-tables as key[i].sub; line numbers are found from the table headers. Raises ValueError when the text is not valid TOML."""
    import tomllib
    try:
        d = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise ValueError(str(e))
    lines, hdr, out = text.split("\n"), {}, []
    for i, l in enumerate(lines, 1):
        m = re.match(r"\s*\[\[?\s*([^\]]+?)\s*\]\]?\s*(?:#.*)?$", l)
        if m:
            hdr.setdefault(re.sub(r"\s*\.\s*", ".", re.sub(r"[\"']", "", m.group(1))), []).append(i)

    def line(tab, key, idx):
        full = tab + [key]
        for n in range(len(tab), -1, -1):           # nearest enclosing [header]; inline tables / dotted keys are searched from there
            h = hdr.get(".".join(tab[:n])) if n else None
            if h or n == 0:
                ln = h[min(idx, len(h) - 1)] if h else 0
                for name in full[n:]:
                    pat = re.compile(r"\s*[\"']?" + re.escape(str(name)) + r"[\"']?\s*=")
                    ln = next((j + 1 for j in range(ln, len(lines)) if pat.match(lines[j])), ln)
                return ln or 1
        return 1

    def walk(v, path, tab, key, idx, ln=None):
        if isinstance(v, dict):
            for k, x in v.items():
                walk(x, f"{path}.{k}", tab + [key], k, idx)
        elif isinstance(v, list):
            for i, x in enumerate(v):
                walk(x, f"{path}[{i}]", tab, key, i if isinstance(x, dict) else idx, line(tab, key, idx))
        else:
            out.append((ln or line(tab, key, idx), path, ("true" if v else "false") if isinstance(v, bool) else v.isoformat() if hasattr(v, "isoformat") else str(v)))
    for k, x in d.items():
        walk(x, k, [], k, 0)
    return out


def _mojibake(ents):
    bad = [k for _, k, v in ents if re.search("[\u00c2-\u00f4][\u0080-\u00bf]", v) and _roundtrips(v)]
    return f"decode.possible_mojibake: {len(bad)} value(s) look double-decoded (UTF-8 bytes read as Latin-1/cp1252), first key {bad[0]!r}" if bad else None


def _roundtrips(v):
    for enc in ("latin-1", "cp1252"):
        try:
            v.encode(enc).decode("utf-8")
            return True
        except UnicodeError:
            pass
    return False


def _nginx(text):
    out, blocks, toks, tline = [], [], [], 0
    for m in re.finditer(r"(?P<c>#[^\n]*)|(?P<q>\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*')|(?P<p>[{};])|(?P<w>[^\s{};#\"']+)", text):
        if m.lastgroup == "c":
            continue
        ln = text.count("\n", 0, m.start()) + 1
        if m.lastgroup in ("q", "w"):
            if not toks:
                tline = ln
            toks.append(m.group().strip("\"'") if m.lastgroup == "q" else m.group())
        elif m.group() == "{":
            blocks.append(" ".join(toks)[:60] or "?")
            toks = []
        elif m.group() == "}":
            if blocks:
                blocks.pop()
            toks = []
        elif toks:
            out.append((tline, "/".join([*blocks, toks[0]]), " ".join(toks[1:])))
            toks = []
    return out


_JS_TOK = re.compile(r"""\s+|//[^\n]*|/\*.*?\*/|(?P<s>"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`[^`$]*`)|(?P<n>-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|0x[0-9a-fA-F]+)|(?P<i>[A-Za-z_$][\w$]*)|(?P<p>[{}\[\]():,;=+.\-*/!?<>|&])""", re.S)
_JS_ROOT = re.compile(r"(?:^|[;\s(,{}])(?:(?:var|let|const)\s+)?([A-Za-z_$][\w$.]*|module\.exports)\s*=\s*(?=\{|\[)|\bexport\s+default\s+(?=\{)|\.(?:constant|value)\(\s*['\"]([\w$]+)['\"]\s*,\s*(?=\{)|(\breturn)\s*(?=\{)")


class _JS:
    """Tolerant reader for JS object/array literals (JSON, `var CONFIG = {...}`, `window.x = {...}`, module.exports, angular .constant): strings, numbers, booleans, nested
    objects/arrays, `+` concatenation, identifiers bound to earlier literals and `arr.join(sep)` are resolved; any other expression is kept as its source text (`expr` flag)."""

    def __init__(self, text):
        self.t = [(m.lastgroup, m.group(), m.start()) for m in _JS_TOK.finditer(text) if m.lastgroup]
        self.text, self.i, self.env, self.flat = text, 0, {}, []

    def line(self, off):
        return self.text.count("\n", 0, off) + 1

    def peek(self, n=0):
        return self.t[self.i + n] if self.i + n < len(self.t) else (None, "", len(self.text))

    def value(self, path, depth=0):
        k, v, off = self.peek()
        if depth > 40:
            raise ValueError("nesting too deep")
        if v == "{":
            self.i += 1
            while self.peek()[1] not in ("}", ""):
                kk, kv, koff = self.peek()
                if kk == "s":
                    kv = kv[1:-1]
                self.i += 1
                if self.peek()[1] == ":":
                    self.i += 1
                    self.value(f"{path}.{kv}" if path else kv, depth + 1)
                else:                                    # shorthand property / method / spread: skip to the next comma at this level
                    self.skip_to_comma()
                if self.peek()[1] == ",":
                    self.i += 1
            self.i += 1
            return None
        if v == "[":
            self.i += 1
            j = 0
            vals = []
            while self.peek()[1] not in ("]", ""):
                r = self.value(f"{path}[{j}]", depth + 1)
                vals.append(r)
                j += 1
                if self.peek()[1] == ",":
                    self.i += 1
            self.i += 1
            return vals
        start = self.i
        val = self.expr()
        if self.i == start:
            self.skip_to_comma()
        self.flat.append((self.line(off), path, val if isinstance(val, str) else json_dump(val), isinstance(val, _Expr)))
        return val

    def skip_to_comma(self):
        d = 0
        while self.i < len(self.t):
            v = self.peek()[1]
            if v in "([{":
                d += 1
            elif v in ")]}":
                if d == 0:
                    return
                d -= 1
            elif v == "," and d == 0:
                return
            self.i += 1

    def atom(self):
        k, v, off = self.peek()
        if k == "s":
            self.i += 1
            return bytes(v[1:-1], "utf-8").decode("unicode_escape", "replace") if "\\" in v else v[1:-1]
        if k == "n":
            self.i += 1
            return v
        if k == "i":
            self.i += 1
            if v in ("true", "false", "null", "undefined"):
                return v
            r = self.env.get(v, _Expr(v))
            while self.peek()[1] == "." and self.peek(1)[0] == "i":            # a.b.join("_")
                name = self.peek(1)[1]
                self.i += 2
                if name == "join" and self.peek()[1] == "(" and isinstance(r, list):
                    self.i += 1
                    sep = self.atom() if self.peek()[1] != ")" else ","
                    self.i += 1 if self.peek()[1] == ")" else 0
                    r = str(sep).join(str(x) for x in r)
                else:
                    r = _Expr(f"{r}.{name}")
            return r
        raise ValueError("no atom")

    def expr(self):
        try:
            a = self.atom()
        except ValueError:
            return _Expr(self.src_until_comma())
        while self.peek()[1] == "+":
            self.i += 1
            try:
                b = self.atom()
            except ValueError:
                return _Expr(f"{a} + {self.src_until_comma()}")
            a = (str(a) + str(b)) if not isinstance(a, _Expr) and not isinstance(b, _Expr) else _Expr(f"{a} + {b}")
        if self.peek()[1] not in (",", "}", "]", ";", ")", ""):
            return _Expr(f"{a} {self.src_until_comma()}")
        return a

    def src_until_comma(self):
        s0 = self.peek()[2]
        self.skip_to_comma()
        return " ".join(self.text[s0:self.peek()[2]].split())[:300]


class _Expr(str):
    pass


def json_dump(v):
    import json
    return json.dumps(v)


def _js(text):
    """-> entries [(line, key, value)], partial. Roots: `NAME = {..}`, `window.x = {..}`, module.exports, export default, .constant('N', {..}); top-level `NAME = literal;` lines too."""
    out, partial = [], False
    clean_t = re.sub(r"/\*.*?\*/|^[ \t]*//[^\n]*$", lambda m: re.sub(r"[^\n]", " ", m.group()), text, flags=re.S | re.M)
    env = {}
    for m in re.finditer(r"(?:var|let|const)\s+([A-Za-z_$][\w$]*)\s*=\s*(\[[^\]\n]{0,400}\]|'[^'\n]*'|\"[^\"\n]*\"|-?\d+(?:\.\d+)?)\s*[;,\n]", clean_t):
        p = _JS(m.group(2))
        try:
            env[m.group(1)] = p.value("") if m.group(2).startswith("[") else p.atom()
        except ValueError:
            pass
    pos, spans = 0, []
    for m in _JS_ROOT.finditer(clean_t):
        if m.start() < pos:
            continue
        name = (m.group(1) or m.group(2) or "default").split(".")[-1] if (m.group(1) or m.group(2)) else "default"
        if m.group(3):      # IIFE / factory `window.APP = (function () { ... return {...}; })()`: name the object after the assignment that opened the function
            ia = list(re.finditer(r"((?:window|self|global|globalThis|this)\.[\w$.]+|[A-Za-z_$][\w$]*)\s*=\s*\(?\s*function\b", clean_t[:m.start()]))
            if not ia:
                continue
            name = ia[-1].group(1).split(".")[-1]
        if m.group(1) == "module.exports":
            name = "module.exports"
        p = _JS(clean_t[m.end():m.end() + 400000])
        p.env = env
        try:
            p.value(name)
        except (ValueError, RecursionError):
            partial = True
        out += [(l + clean_t.count("\n", 0, m.end()), k, v) for l, k, v, ex in p.flat]
        partial = partial or any(ex for *_, ex in p.flat)
        pos = m.end() + (p.t[p.i][2] if p.i < len(p.t) else 400000)
        spans.append((m.start(), pos))
    for m in re.finditer(r"(?m)^[ \t]*(?:(?:var|let|const)\s+)?((?:window|self|global|globalThis|this)\.[\w$.]+|[A-Z_$][\w$]*)\s*=\s*('(?:[^'\\\n]|\\.)*'|\"(?:[^\"\\\n]|\\.)*\"|-?\d+(?:\.\d+)?|true|false)\s*;?[ \t]*$", clean_t):
        if not any(a <= m.start() < b for a, b in spans):
            out.append((clean_t.count("\n", 0, m.start(1)) + 1, re.sub(r"^(?:window|self|global|globalThis|this)\.", "", m.group(1)), m.group(2).strip("'\"")))
    return sorted(set(out)), partial


def _sniff_js(f, text):
    ext = f.suffix.lower()
    if ext in (".js", ".mjs", ".cjs"):
        return True
    return ext not in (".ini", ".cfg", ".conf", ".properties", ".env", ".yaml", ".yml", ".xml", ".config", ".toml", ".security", ".props") and re.search(
        r"(?m)^[ \t]*(?:(?:var|let|const)\s+[\w$]+\s*=\s*[{\[]|window\.[\w$.]+\s*=|module\.exports\s*=|export\s+default\s*\{|\(function\s*\()", text) is not None


def _toml_ok(text):
    try:
        _toml(text)
    except ValueError:
        return False
    return re.search(r"(?m)^\s*\[\[|^\s*[\w.\"-]+\s*=\s*[\"'\[{]", text) is not None


def _csv_like(body):
    if len(body) < 2 or any("=" in l.split(",")[0] for l in body[:5]):
        return False
    n = body[0].count(",")
    return n >= 2 and all(abs(l.count(",") - n) <= 1 for l in body[:20])


def _csv(text, delim=","):
    """quoted cells (commas, doubled quotes, line breaks inside quotes) read with the csv module; header-aware: key `rowN.<header>` so a cell under a secret-named column is a secret value"""
    import csv, io
    rd = csv.reader(io.StringIO(text), delimiter=delim)
    out, head, n = [], None, 0
    try:
        for row in rd:
            if head is None:
                head = [h.strip() or f"col{i}" for i, h in enumerate(row)]
                continue
            n += 1
            ln = rd.line_num
            out += [(ln, f"row{n}." + (head[i] if i < len(head) else f"col{i}"), c) for i, c in enumerate(row) if c.strip()]
    except csv.Error as e:
        out.append((rd.line_num, "csv.parse_error", str(e)[:80]))
    return out


def parse_config(f, text, reasons=None, force=""):
    """-> (entries[(line,key,value)], format, partial); `reasons` (list) collects machine-readable partial_reasons."""
    reasons = reasons if reasons is not None else []
    ext, name = f.suffix.lower(), f.name.lower()
    s = text.lstrip()
    if ext == ".json" or s[:1] in "{[" and ext not in (".yaml", ".yml", ".conf") and re.match(r"\s*[{\[]\s*[\"'}\]]", text):
        e, part = _js(("x = " if not re.match(r"(?:var|let|const)", s) else "") + text)
        return [(ln, k[2:] if k.startswith("x.") else k, v) for ln, k, v in e], "json", part
    if _sniff_js(f, text):
        e, part = _js(text)
        return e, "javascript", part
    if force:             # caller named the format: no guessing
        f = Path(f.name + {"properties": ".properties", "ini": ".ini", "yaml": ".yaml", "xml": ".xml", "toml": ".toml", "nginx": ".conf", "dotenv": ".env", "csv": ".csv"}.get(force, "")) if force != "nginx" else Path("nginx.conf")
        ext, name = f.suffix.lower(), f.name.lower()
    guess = None          # why the type is a content guess (None: decided by file name/extension)
    if ext in (".properties", ".props", ".security"):
        fmt = "properties"
    elif ext in (".yaml", ".yml"):
        fmt = "yaml"
    elif ext in (".csv", ".tsv"):
        fmt = "csv"
    elif ext == ".env" or name.startswith(".env") or name.endswith(".env"):
        fmt = "dotenv"
    elif name == "nginx.conf":
        fmt = "nginx"
    elif ext == ".toml":
        fmt = "toml"
    elif ext in (".ini", ".cfg", ".cnf", ".inf"):
        fmt = "ini"
    elif ext in (".xml", ".config"):
        fmt = "xml"
    elif ext == ".conf" and name.startswith(("httpd", "apache", "apache2")) or (re.search(r"(?mi)^\s*<(VirtualHost|Directory|IfModule|Location)\b", text) and not s.startswith(("<?xml", "<!"))):
        fmt, guess = "apache", "Apache-style directives"
    else:
        body = [l.strip() for l in text.splitlines() if l.strip() and l.strip()[0] not in "#;!"]
        kvs = sum(1 for l in body if re.match(r"[\w.\-/\[\]*]+\s*[=:]", l) and not l.endswith(";"))
        semi = sum(1 for l in body if l.endswith((";", "{", "}")))
        if _csv_like(body):
            fmt, guess = "csv", "consistent delimiter-separated rows without key=value lines"
        elif s.startswith("<"):
            fmt, guess = "xml", "content starts with '<'"
        elif re.search(r"(?m)^[ \t]*\[\[?[^\]\n]+\]\]?\s*$", text) and _toml_ok(text):
            fmt, guess = "toml", "valid TOML with [tables] and quoted/array/inline values"
        elif re.search(r"(?m)^[ \t]*\[[^\]\n]+\]\s*$", text) and kvs >= 0.4 * len(body):
            fmt, guess = "ini", "[section] headers with key=value lines"
        elif body and kvs >= 0.6 * len(body) and kvs >= semi:
            fmt, guess = "properties", f"key=value density {kvs}/{len(body)} lines"
        elif semi and re.search(r"[{}]", text) and not re.search(r"(?m)^[ \t]*\[[\w .-]+\]\s*$", text):
            fmt, guess = "nginx", "';'-terminated directives and braces"
        elif re.search(r"(?m)^[ \t]*\[[^\]\n]+\]\s*$", text):
            fmt, guess = "ini", "[section] headers"
        elif re.search(r"(?m)^[A-Za-z_][\w.-]*\s*:\s+\S", text) and ext != ".conf":
            fmt, guess = "yaml", "'key: value' lines"
        else:
            fmt, guess = "properties", "fallback"
    if fmt == "apache":
        fmt = "properties"        # directives are 'Key value' lines: flat listing, blocks are not tracked
        reasons.append("format apache: directives listed flat as properties, <Block> nesting is not tracked")
    if guess:
        reasons.append(f"type guessed: {fmt} from {guess} (file name/extension '{f.name}' does not say; pass format= to force)")
    if fmt == "csv":
        return _csv(text, "\t" if ext == ".tsv" or text.split("\n", 1)[0].count("\t") > text.split("\n", 1)[0].count(",") else ","), fmt, bool(guess)
    if fmt == "toml":
        try:
            return _toml(text), fmt, bool(guess)
        except ValueError as e:
            reasons.append(f"toml.parse_error: not valid TOML ({str(e)[:100]}); read with the INI reader instead: keys, quoting, arrays and inline tables may be wrong")
            return _ini(text, True, reasons), "ini", True
    if fmt == "xml":
        n0 = len(reasons)
        return _xml(text, reasons), fmt, bool(guess) or len(reasons) > n0
    if fmt == "yaml":
        e, part = _yaml(text, reasons)
        return e, fmt, part
    if fmt == "nginx":
        return _nginx(text), fmt, bool(guess)
    if fmt == "dotenv":
        return _dotenv(text, reasons), fmt, bool(reasons)
    if fmt == "properties" and ext in (".properties", ".props", ".security"):
        ents, iss = parse_properties(text)          # full java.util.Properties format
        reasons += iss
        return ents, fmt, bool(iss)
    ents = _ini(text, sections=fmt == "ini", reasons=reasons)
    return ents, fmt, bool(reasons)


def config_read(path, kind="", reveal=False, format="", reveal_keys="", max_value_chars=2000):
    """Config files (INI/properties/YAML (multi-document)/XML incl. web.config/app.config/nginx/.env/TOML) -> flat key/value list with file:line and key classes: connection_string, url, host, port, credential (masked unless reveal=true), path, timeout, feature_flag. kind= comma list restricts to those classes. format=properties|ini|yaml|xml|toml|nginx|dotenv forces the parser when the file name does not say (otherwise unknown names are sniffed and reported as 'type guessed'). reveal_keys=a.b,c shows only the named keys (FULL key path, exact; the last segment only with reveal_leaf=true) in clear while everything else stays masked. Values longer than max_value_chars (default 2000) are cut: the item carries truncated_from=<full length> and partial_reasons names every cut key. Masked items carry a stable fingerprint (length class + sha256 prefix) so duplicates can be compared. Each file is read in isolation."""
    want = {k.strip() for k in kind.split(",") if k.strip()}
    fs, notes = files_under(path, CONF_EXT, CONF_NAMES)
    items, partial, unk, reasons, cut, lim = [], False, [], [], [], max(16, int(max_value_chars))
    set_reveal_keys(reveal_keys)
    try:
        return _config_read(path, kind, reveal, format, reveal_keys, lim, want, fs, notes, items, partial, unk, reasons, cut)
    finally:
        set_reveal_keys("")


def _config_read(path, kind, reveal, format, reveal_keys, lim, want, fs, notes, items, partial, unk, reasons, cut):
    for f in fs:
        if f.suffix.lower() in (".js", ".mjs", ".cjs", ".json") and not re.search(r"(?i)conf|setting|env|constant", f.name) and Path(path).is_dir():
            continue      # in a directory scan only config-like scripts/JSON are read (a bundle's app.min.js is not a config file); pass the file itself to force
        text, nn = read_text(f)
        notes += nn
        if text is None:
            unk.append(rel(f, path))
            continue
        try:
            fr = []
            ents, fmt, part = parse_config(f, text, fr, format.lower())
            fr += [x for x in (_mojibake(ents),) if x]
            if fmt in ("properties", "ini", "dotenv", "yaml") and text.strip() and not text.endswith(("\n", "\r")) and ents:
                fr.append(f"config.possible_truncation: the file does not end with a newline; the last entry (line {ents[-1][0]}) may be cut mid-value")
            elif fmt == "json" and _unbalanced(text):
                fr.append("config.unterminated: the JSON text ends inside an open string/object/array (file cut or malformed)")
            reasons += [f"{rel(f, path)}: {r}" for r in fr[:5]] + ([f"{rel(f, path)}: {len(fr) - 5} more parse reasons"] if len(fr) > 5 else [])
            part = part or bool(fr)
        except Exception as e:      # noqa - malformed input: report, keep going
            notes.append(f"{rel(f, path)}: parse error {type(e).__name__}: {str(e)[:80]}")
            partial = True
            continue
        partial = partial or part or bool(nn)
        names = {}
        for _, k, v in ents:                       # name:/value: and key:/value: pairs (k8s env, helm, JSON lists): the value belongs to the NAMED key
            m = re.match(r"(.*[./])(?:name|key)$", k)
            if m and isinstance(v, str) and v:
                names[m.group(1)] = v
        for ln, k, v in ents:
            cl = classify(k, v)
            if want and not want & set(cl):
                continue
            pk = k[:-5] if k.endswith("value") and k[:-5] in names else None
            val = mask_value(names[pk] if pk is not None and key_secret(names[pk]) else k, v, reveal)
            it = {"file": rel(f, path), "line": ln, "key": k if reveal else mask_shapes(k), "value": val[:lim], "format": fmt, "classes": cl}
            if val != v and not reveal:
                it["masked"] = fingerprint(v)
            if len(val) > lim:
                it["truncated_from"] = len(val)
                cut.append(f"{it['file']}:{k} ({len(val)} chars)")
            items.append(it)
            if len(items) >= MAX_ENTRIES:
                partial = True
                notes.append(f"capped at {MAX_ENTRIES} entries: output is incomplete")
                break
        if len(items) >= MAX_ENTRIES:
            break
    if cut:
        reasons.append(f"config_read.value_truncated: {len(cut)} value(s) longer than max_value_chars={lim} were cut: " + ", ".join(cut[:8]) + (f", +{len(cut) - 8} more (items[].truncated_from; all in data.cut_keys)" if len(cut) > 8 else "") + f"; cut_count={len(cut)}; raise max_value_chars")
    return evidence("config_read", path, {"kind": kind, "reveal": reveal, "reveal_keys": reveal_keys, "max_value_chars": lim}, f"{len(items)} keys from {len(fs)} files", items,
                    [*notes, "classes are heuristics on key names and value shapes", "YAML: all documents listed (docN. prefix), anchors/aliases expanded within a node budget; XML DTD entity declarations are refused; TOML read with tomllib",
                     "nginx include/map/if blocks are flattened by block-name path, not evaluated"], partial or bool(unk) or bool(cut), unk, partial_reasons=reasons,
                    data_extra={"cut_count": len(cut), "cut_keys": cut} if cut else None)


def _unbalanced(text):
    depth, q, esc = 0, "", False
    for c in text:
        if q:
            esc, q = (not esc and c == "\\"), ("" if c == q and not esc else q)
        elif c in "\"'":
            q = c
        elif c in "{[":
            depth += 1
        elif c in "}]":
            depth -= 1
    return bool(q) or depth > 0
