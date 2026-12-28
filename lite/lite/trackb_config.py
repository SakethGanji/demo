"""Track B config files: config_read flattens INI/properties/YAML/XML(.config)/nginx/.env/TOML into key -> value with file:line and classifies keys.
Self-contained per file: no cross-file linking (bundle_map does that)."""
from __future__ import annotations
import re
from pathlib import Path
from .javaprops import parse_properties
from .trackb_common import MASK, SECRET_KEY, clearly_not_secret, evidence, files_under, mask_text, read_text, rel

CONF_EXT = {".js", ".mjs", ".cjs", ".json", ".ini", ".cfg", ".conf", ".cnf", ".properties", ".yaml", ".yml", ".xml", ".config", ".env", ".toml", ".inf", ".settings", ".props", ".security"}
CONF_NAMES = {".env", "nginx.conf", "web.config", "app.config", "my.cnf", "php.ini"}
MAX_ENTRIES = 20000
CS_VAL = re.compile(r"(?i)\b(?:server|data source|host|provider|initial catalog|database|driver|uid|user id)\s*=[^;]+;|^(?:jdbc:|mongodb(?:\+srv)?://|redis://|rediss://|amqp://|postgres(?:ql)?://|mysql://|oracle:|odbc:|sqlserver://)")
FQDN = re.compile(r"^(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}$|^\d{1,3}(?:\.\d{1,3}){3}$|^localhost$")
BOOL = re.compile(r"(?i)^(true|false|yes|no|on|off|enabled?|disabled?|0|1)$")


def classify(key, value):
    k, v, last = key.lower(), str(value).strip(), re.split(r"[./@\\\[\]]+", key.lower().strip("./@"))[-1] or key.lower()
    c = []
    if SECRET_KEY.search(last) and not re.search(r"(?i)(file|path|dir|expir\w*|timeout|ttl|enabled?|policy|url|uri|type|name|header|age|lifetime|proxy_pass|passthrough)$", last):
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
        if sections and not raw[:1].isspace():           # configparser: indented lines after a non-indented key extend its value
            while i < n and lines[i][:1] in (" ", "\t") and lines[i].strip() and lines[i].strip()[0] not in "#;":
                if re.match(r"\s+[^=:\s][^=:]*[=:]", lines[i]):
                    reasons.append(f"config.ambiguous_indented_line: line {i + 1} is an indented key=value under a non-indented key (configparser would append it to line {start}'s value); read as a separate key")
                    break
                v += "\n" + lines[i].strip()
                i += 1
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
    import yaml
    reasons = reasons if reasons is not None else []
    out, seen, partial = [], set(), False
    for doc in yaml.compose_all(text, Loader=yaml.SafeLoader):
        stack = [(doc, "")]
        while stack and len(out) < MAX_ENTRIES:
            n, path = stack.pop()
            if n is None:
                continue
            if id(n) in seen and not isinstance(n, yaml.ScalarNode):
                partial = True            # anchor/alias reuse: expanded once only (alias bombs cannot blow up)
                reasons.append(f"yaml.alias_not_expanded: {path} reuses an anchor already listed; values appear once")
                continue
            seen.add(id(n))
            if isinstance(n, yaml.MappingNode):
                ks = [k.value for k, _ in n.value if isinstance(k, yaml.ScalarNode)]
                if len(set(ks)) < len(ks):
                    reasons.append(f"yaml.duplicate_key: {path or '(root)'} defines {sorted({k for k in ks if ks.count(k) > 1})[:3]} more than once (a loader keeps the last; all are listed)")
                for k, v in reversed(n.value):
                    stack.append((v, f"{path}.{k.value}" if path else str(k.value)))
            elif isinstance(n, yaml.SequenceNode):
                for i, v in reversed(list(enumerate(n.value))):
                    stack.append((v, f"{path}[{i}]"))
            elif isinstance(n, yaml.ScalarNode):
                out.append((n.start_mark.line + 1, path or "(root)", n.value))
    return out, partial


def _xml(text):
    from xml.parsers import expat
    out, stack, buf = [], [], []
    p = expat.ParserCreate()

    def start(tag, attrs):
        path = "/".join([*stack, tag])
        stack.append(tag)
        buf.append("")
        a = {k.lower(): v for k, v in attrs.items()}
        kk = a.get("key") or a.get("name") or a.get("id")
        vk = next((x for x in ("value", "connectionstring", "url", "uri", "path") if x in a), None)
        ln = p.CurrentLineNumber
        if kk and vk:
            out.append((ln, "/".join(stack[:-1] + [kk]), a[vk]))
            for x, y in a.items():
                if x not in ("key", "name", "id", vk):
                    out.append((ln, "/".join(stack[:-1] + [kk]) + "@" + x, y))
        else:
            out.extend((ln, f"{path}@{k}", v) for k, v in attrs.items())

    def end(tag):
        t = buf.pop().strip()
        if t:
            out.append((p.CurrentLineNumber, "/".join(stack), t))
        stack.pop()

    def bad_entity(*a):
        raise ValueError("DTD entity declarations are refused")
    p.StartElementHandler, p.EndElementHandler = start, end
    p.CharacterDataHandler = lambda d: buf.__setitem__(-1, buf[-1] + d) if buf and len(buf[-1]) < 4096 else None
    p.EntityDeclHandler = bad_entity
    p.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    p.Parse(text.encode("utf-8", "replace"), True)
    return out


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
        f = Path(f.name + {"properties": ".properties", "ini": ".ini", "yaml": ".yaml", "xml": ".xml", "nginx": ".conf", "dotenv": ".env"}.get(force, "")) if force != "nginx" else Path("nginx.conf")
        ext, name = f.suffix.lower(), f.name.lower()
    guess = None          # why the type is a content guess (None: decided by file name/extension)
    if ext in (".properties", ".props", ".security"):
        fmt = "properties"
    elif ext in (".yaml", ".yml"):
        fmt = "yaml"
    elif ext == ".env" or name.startswith(".env") or name.endswith(".env"):
        fmt = "dotenv"
    elif name == "nginx.conf":
        fmt = "nginx"
    elif ext in (".ini", ".cfg", ".cnf", ".inf", ".toml"):
        fmt = "ini"
    elif ext in (".xml", ".config"):
        fmt = "xml"
    elif ext == ".conf" and name.startswith(("httpd", "apache", "apache2")) or (re.search(r"(?mi)^\s*<(VirtualHost|Directory|IfModule|Location)\b", text) and not s.startswith(("<?xml", "<!"))):
        fmt, guess = "apache", "Apache-style directives"
    else:
        body = [l.strip() for l in text.splitlines() if l.strip() and l.strip()[0] not in "#;!"]
        kvs = sum(1 for l in body if re.match(r"[\w.\-/\[\]*]+\s*[=:]", l) and not l.endswith(";"))
        semi = sum(1 for l in body if l.endswith((";", "{", "}")))
        if s.startswith("<"):
            fmt, guess = "xml", "content starts with '<'"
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
    if fmt == "xml":
        return _xml(text), fmt, bool(guess)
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


def config_read(path, kind="", reveal=False, format=""):
    """Config files (INI/properties/YAML/XML incl. web.config/app.config/nginx/.env/TOML-ish) -> flat key/value list with file:line and key classes: connection_string, url, host, port, credential (masked unless reveal=true), path, timeout, feature_flag. kind= comma list restricts to those classes. format=properties|ini|yaml|xml|nginx|dotenv forces the parser when the file name does not say (otherwise unknown names are sniffed and reported as 'type guessed'). Each file is read in isolation."""
    want = {k.strip() for k in kind.split(",") if k.strip()}
    fs, notes = files_under(path, CONF_EXT, CONF_NAMES)
    items, partial, unk, reasons, trunc = [], False, [], [], 0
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
            reasons += [f"{rel(f, path)}: {r}" for r in fr[:5]] + ([f"{rel(f, path)}: {len(fr) - 5} more parse reasons"] if len(fr) > 5 else [])
        except Exception as e:      # noqa - malformed input: report, keep going
            notes.append(f"{rel(f, path)}: parse error {type(e).__name__}: {str(e)[:80]}")
            partial = True
            continue
        partial = partial or part or bool(nn)
        for ln, k, v in ents:
            cl = classify(k, v)
            if want and not want & set(cl):
                continue
            val = MASK if not reveal and "credential" in cl and v and not clearly_not_secret(v) else mask_text(v, reveal)
            trunc += len(val) > 300
            items.append({"file": rel(f, path), "line": ln, "key": k, "value": val[:300], "format": fmt, "classes": cl})
            if len(items) >= MAX_ENTRIES:
                partial = True
                notes.append(f"capped at {MAX_ENTRIES} entries: output is incomplete")
                break
        if len(items) >= MAX_ENTRIES:
            break
    if trunc:
        reasons.append(f"config_read.value_truncated: {trunc} value(s) longer than 300 chars were cut in the listing")
    return evidence("config_read", path, {"kind": kind, "reveal": reveal}, f"{len(items)} keys from {len(fs)} files", items,
                    [*notes, "classes are heuristics on key names and value shapes", "YAML anchors/aliases are expanded once; XML DTD entity declarations are refused",
                     "nginx include/map/if blocks are flattened by block-name path, not evaluated"], partial or bool(unk), unk, partial_reasons=reasons)
