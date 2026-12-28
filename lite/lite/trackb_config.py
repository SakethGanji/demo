"""Track B config files: config_read flattens INI/properties/YAML/XML(.config)/nginx/.env/TOML into key -> value with file:line and classifies keys.
Self-contained per file: no cross-file linking (bundle_map does that)."""
from __future__ import annotations
import re
from pathlib import Path
from .trackb_common import MASK, SECRET_KEY, evidence, files_under, mask_text, read_text, rel

CONF_EXT = {".ini", ".cfg", ".conf", ".cnf", ".properties", ".yaml", ".yml", ".xml", ".config", ".env", ".toml", ".inf", ".settings", ".props"}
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


def _ini(text, sections=True):
    sec, out, pending = "", [], None
    for ln, raw in enumerate(text.split("\n"), 1):
        line = raw.strip().rstrip("\r")
        if pending and raw[:1] in " \t" and line:
            pending[2] += " " + line
            continue
        if pending:
            out.append(tuple(pending))
            pending = None
        if not line or line[0] in "#;!":
            continue
        m = re.match(r"\[([^\]]+)\]", line) if sections else None
        if m:
            sec = m.group(1).strip()
            continue
        m = re.match(r"(?:export\s+)?([^=:\s][^=:]*?)\s*[=:]\s*(.*)$", line) or re.match(r"([^\s=:]+)\s+(.+)$", line)
        if m:
            v = m.group(2).strip()
            if v.endswith("\\"):
                pending = [ln, (sec + "." if sec else "") + m.group(1).strip(), v[:-1].rstrip()]
                continue
            if len(v) > 1 and v[0] == v[-1] and v[0] in "'\"":
                v = v[1:-1]
            elif re.search(r"\s[#;]\s", v) and not sections:
                v = re.split(r"\s#\s", v)[0]
            out.append((ln, (sec + "." if sec else "") + m.group(1).strip(), v))
    if pending:
        out.append(tuple(pending))
    return out


def _yaml(text):
    import yaml
    out, seen, partial = [], set(), False
    for doc in yaml.compose_all(text, Loader=yaml.SafeLoader):
        stack = [(doc, "")]
        while stack and len(out) < MAX_ENTRIES:
            n, path = stack.pop()
            if n is None:
                continue
            if id(n) in seen and not isinstance(n, yaml.ScalarNode):
                partial = True            # anchor/alias reuse: expanded once only (alias bombs cannot blow up)
                continue
            seen.add(id(n))
            if isinstance(n, yaml.MappingNode):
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


def parse_config(f, text):
    """-> (entries[(line,key,value)], format, partial)"""
    ext, name = f.suffix.lower(), f.name.lower()
    s = text.lstrip()
    if s.startswith("<"):
        fmt = "xml"
    elif ext in (".yaml", ".yml"):
        fmt = "yaml"
    elif ext == ".env" or name.startswith(".env"):
        fmt = "dotenv"
    elif ext == ".properties" or ext == ".props":
        fmt = "properties"
    elif name == "nginx.conf" or (re.search(r";\s*$", text, re.M) and re.search(r"[{}]", text) and not re.search(r"(?m)^\s*\[[\w .-]+\]\s*$", text)):
        fmt = "nginx"
    elif re.search(r"(?m)^\s*\[[^\]\n]+\]\s*$", text) or ext in (".ini", ".cfg", ".cnf", ".inf", ".toml"):
        fmt = "ini"
    elif re.search(r"(?m)^[A-Za-z_][\w.-]*\s*:\s+\S", text) and ext not in (".conf",):
        fmt = "yaml"
    else:
        fmt = "properties"
    if fmt == "xml":
        return _xml(text), fmt, False
    if fmt == "yaml":
        e, part = _yaml(text)
        return e, fmt, part
    if fmt == "nginx":
        return _nginx(text), fmt, False
    return _ini(text, sections=fmt == "ini"), fmt, False


def config_read(path, kind="", reveal=False):
    """Config files (INI/properties/YAML/XML incl. web.config/app.config/nginx/.env/TOML-ish) -> flat key/value list with file:line and key classes: connection_string, url, host, port, credential (masked unless reveal=true), path, timeout, feature_flag. kind= comma list restricts to those classes. Each file is read in isolation."""
    want = {k.strip() for k in kind.split(",") if k.strip()}
    fs, notes = files_under(path, CONF_EXT, CONF_NAMES)
    items, partial, unk = [], False, []
    for f in fs:
        text, nn = read_text(f)
        notes += nn
        if text is None:
            unk.append(rel(f, path))
            continue
        try:
            ents, fmt, part = parse_config(f, text)
        except Exception as e:      # noqa - malformed input: report, keep going
            notes.append(f"{rel(f, path)}: parse error {type(e).__name__}: {str(e)[:80]}")
            partial = True
            continue
        partial = partial or part or bool(nn)
        for ln, k, v in ents:
            cl = classify(k, v)
            if want and not want & set(cl):
                continue
            val = MASK if not reveal and "credential" in cl and v else mask_text(v, reveal)
            items.append({"file": rel(f, path), "line": ln, "key": k, "value": val[:300], "format": fmt, "classes": cl})
            if len(items) >= MAX_ENTRIES:
                partial = True
                notes.append(f"capped at {MAX_ENTRIES} entries")
                break
        if len(items) >= MAX_ENTRIES:
            break
    return evidence("config_read", path, {"kind": kind, "reveal": reveal}, f"{len(items)} keys from {len(fs)} files", items,
                    [*notes, "classes are heuristics on key names and value shapes", "YAML anchors/aliases are expanded once; XML DTD entity declarations are refused",
                     "nginx include/map/if blocks are flattened by block-name path, not evaluated"], partial or bool(unk), unk)
