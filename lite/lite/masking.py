"""ONE masking module for every Lite tool that emits values or text (config_read, archive_resources, java_descriptors, net_config, sched_jobs, script_outline, sql_*, bundle_map, msi_dump, strings_scan ...).
Rules: (1) key names (fail closed: password|passwd|passphrase|secret|token|apikey|credential|private/access key ...) unless the value is clearly a reference (${VAR} $VAR %VAR% $(cmd) {{x}} ${{ secrets.X }}),
a path, a flag or a boolean; descriptive suffix words (file, path, header, policy, length, ...) are not secrets; (2) value shapes (JWT, AWS/GitHub/Slack/Stripe/Google keys, PEM blocks, long hex/base64 under a key/salt/sign-like name);
(3) URL / DSN credentials (scheme://user:pass@host, user/pass@db, Password=...); (4) header forms (Authorization/Bearer/Basic, X-Api-Key); (5) in-text name=value / "name": "value" pairs (also XML <entry key="password">v</entry> via the key).
A masked value is MASK; its stable fingerprint (length class + sha256 prefix) is returned by fingerprint() and listed per call in data.masked. reveal stays opt-in per call; reveal_keys= reveals only the named keys."""
from __future__ import annotations
import hashlib, re
from .xmlsafe import is_secret_key

MASK = "****"
_LOG: list = []
_RK = [frozenset()]
_REF1 = r"\$\{\{.*?\}\}|\$\{[^}]*\}|\$\([^)]*\)|\$[A-Za-z_]\w*|%[A-Za-z_]\w*%|%\(\w+\)s|\{\{.*?\}\}|#\{[^}]*\}|<%.*?%>|@[\w.]+@"
REF = re.compile(rf"\s*(?:{_REF1})+\s*", re.S)
_STRONG = re.compile(r"password|passwd|passphrase|passcode|secret(?!ar)|privatekey|accesskey|signingkey|secretkey")
_WEAK = re.compile(r"(?<![a-z])(?:tokens?|api_?keys?|apikeys?|credentials?|pwd|pass|pin|auth|bearer|cookie)(?![a-z])|(?:auth|access|refresh|bearer|session|api)tokens?(?![a-z])")
_BENIGN = {"file", "files", "path", "dir", "directory", "expiry", "expires", "expiration", "expire", "timeout", "ttl", "enabled", "enable", "policy", "url", "uri", "type", "name", "header", "headers", "age",
           "lifetime", "ref", "length", "size", "count", "min", "max", "class", "provider", "endpoint", "location", "algorithm", "alg", "format", "required", "mode", "interval", "limit", "attempts", "retries",
           "prefix", "suffix", "label", "description", "passthrough", "proxy", "param", "field", "regex", "pattern", "store", "life", "duration", "seconds", "minutes", "id"}
_GENERIC = {"value", "val", "text", "data", "entry", "content", "string", "item", "cdata"}
_SEG = re.compile(r"[^.\[\]/@:\\]+")
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_SHAPE = re.compile(r"\beyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]*|\b(?:AKIA|ASIA|AGPA|AIDA|AROA|ANPA)[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_\w{20,}|\bxox[abprs]-[\w-]{10,}|\b[sr]k_(?:live|test)_[0-9A-Za-z]{10,}|\bwhsec_\w{16,}"
                    r"|\bAIza[\w-]{35}\b|\bglpat-[\w-]{20,}|\bnpm_[A-Za-z0-9]{36}\b|\bSG\.[\w-]{16,}\.[\w-]{16,}")
_PEM = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY(?: BLOCK)?-----.*?(?:-----END [A-Z ]*PRIVATE KEY(?: BLOCK)?-----|\Z)", re.S)
_URL = re.compile(r"(\b[a-z][a-z0-9+.-]*://[^\s/:@'\"]*:)([^\s'\"/]+)(@)", re.I)
_URL_USER = re.compile(r"(\b[a-z][a-z0-9+.-]*://)([^\s/:@'\"]{20,})(@)", re.I)
_SLASH_AT = re.compile(r"(?<![\w/.\\-])(\w+/)([^\s/@'\"]{3,})(@)(?![vV]\d|[0-9a-f]{40}\b)")
_HDR = re.compile(r"(?i)(\b(?:proxy-)?authorization[\"']?\s*[:=]\s*[\"']?(?:(?:bearer|basic|token|digest|negotiate|apikey)\s+)?|\b(?:x-[\w-]*(?:key|token|secret|auth|password)[\w-]*|[\w-]*api[-_]?key)[\"']?\s*:\s*[\"']?)([^\s\"',;]{4,})")
_BEARER = re.compile(r"(?i)(\bbearer\s+)([A-Za-z0-9._~+/=-]{8,})|(\bbasic\s+)((?=[A-Za-z0-9+/]*[\dA-Z=])[A-Za-z0-9+/]{8,}={0,2})(?![\w])")
_KV = re.compile(r"(?i)\b([\w.-]*(?:password|passwd|passphrase|pwd|secret|token|api[_-]?key|apikey|credential|private[_-]?key|access[_-]?key)[\w.-]*)([\"']?\s*[:=]\s*)(?:([\"'])((?:(?!\3).)*)\3|([^\s\"'&;,}\]]+))")
_USER = re.compile(r"((?:^|\s)(?:-u|--user|--proxy-user)[ =]\s*[^\s:'\"]+:)([^\s'\"]+)")
_SQLPW = re.compile(r"(?i)(\bidentified\s+by\s+|\bpassword\s+)(?!\$|:|\?)(\"[^\"]*\"|'[^']*'|[^\s;,)]+)")
_FLAG_PW = re.compile(r"((?:^|\s)(?:-p|--password|-P|/p)[ =]?)(\S{3,})")
_FLAG_WORD = re.compile(r"-p[a-z][a-z0-9]*(?:[:=\-][\w./:=\-]*)?")     # -processorpath, -proc:none, -prefix=/x, -print0 : option syntax, not a password argument
_FLAG_VOCAB = {"print", "print0", "pipe", "pedantic", "pthread", "prune", "parallel", "preserve", "prefix", "profile", "proc", "processor", "processorpath", "parameters", "path", "port",
               "package", "plugin", "pkg", "pretty", "progress", "project", "properties", "props", "proxy", "perm", "parents", "pid", "pass-through", "proc:none", "preview", "paths"}
_CTX = re.compile(r"key|salt|sign|hmac|seed|auth|cert|private|cipher|crypt|nonce", re.I)
_OPAQUE = re.compile(r"[A-Fa-f0-9]{32,}|(?=[A-Za-z0-9+/_-]*\d)(?=[A-Za-z0-9+/_-]*[A-Za-z])[A-Za-z0-9+/_-]{32,}={0,2}")


def fingerprint(v) -> str:
    n = len(str(v))
    return f"len{'<8' if n < 8 else '8-15' if n < 16 else '16-31' if n < 32 else '32+'}:{hashlib.sha256(('lite-mask:' + str(v)).encode('utf-8', 'replace')).hexdigest()[:8]}"


def set_reveal_keys(names):
    """reveal_keys= (list or comma string): the named keys (full key or last path segment, case-insensitive) are shown in clear; everything else stays masked."""
    names = names.split(",") if isinstance(names, str) else (names or [])
    _RK[0] = frozenset(n.strip().lower() for n in names if str(n).strip())


def with_masked(data):
    """evidence data dict + the (key, fingerprint) list of everything masked during this call."""
    mk = take_masked()
    return {**(data or {}), "masked": mk} if mk else data


def take_masked():
    v, _LOG[:] = list(_LOG[:200]), []
    return v


def _hit(key, value, out=MASK):
    _LOG.append({"key": key or "(value)", "fp": fingerprint(value)})
    return out


def is_ref(v) -> bool:
    return bool(REF.fullmatch(v or ""))


def clearly_not_secret(value: str) -> bool:
    """Boolean, option flag, filesystem path or reference: a key named like a secret can still hold these (`password.file=/etc/x`, `token.required=true`, `password=${DB_PASS}`). Plain numbers are NOT exempt (a PIN is a number)."""
    return _literal_ok(value) or is_ref(value.strip())


def _literal_ok(value: str) -> bool:
    v = value.strip()
    return bool(re.fullmatch(r"(?i)true|false|yes|no|on|off", v) or re.fullmatch(r"--?[A-Za-z][\w-]*", v)
                or re.fullmatch(r"(?:/|~/|\./|\.\./|[A-Za-z]:\\)[\w./\\${}-]*", v) and len(v) > 2)


def key_secret(key) -> bool:
    """True when the key NAME says secret (fail closed); descriptive suffix words (file/path/header/policy/length/...) do not."""
    segs = [s for s in _SEG.findall(key or "") if not s.isdigit()]
    if not segs:
        return False
    cand = [segs[-1]]
    words = lambda s: [w for w in _CAMEL.sub("_", s).lower().replace("-", "_").split("_") if w]
    if words(segs[-1])[-1:] and words(segs[-1])[-1] in _GENERIC and len(segs) > 1:
        cand.append(segs[-2])
    for s in cand:
        w = words(s)
        if not w or w[-1] in _BENIGN or w[-2:-1] and w[-2] in ("proxy", "fastcgi", "uwsgi", "scgi", "grpc", "memcached") and w[-1] == "pass":      # nginx proxy_pass etc.
            continue
        low = "_".join(w)
        if _STRONG.search(low.replace("_", "")) or _WEAK.search(low) or is_secret_key(s):
            return True
    return False


def _kv_cb(m):
    v = m.group(4) if m.group(3) else m.group(5)
    if not v or is_ref(v) or not key_secret(m.group(1)) or clearly_not_secret(v) or _revealed(m.group(1)):
        return m.group(0)
    _LOG.append({"key": m.group(1), "fp": fingerprint(v)})
    q = m.group(3) or ""
    return f"{m.group(1)}{m.group(2)}{q}{MASK}{q}"


def _flag_word(tok: str) -> bool:
    m = _FLAG_WORD.fullmatch(tok)
    if not m:
        return False
    w = tok[1:]
    return w.split("=")[0].split(":")[0] in _FLAG_VOCAB or w[1:].split(":")[0].split("=")[0] in _FLAG_VOCAB or bool(re.search(r"[:=]", tok)) or (len(w) > 4 and tok.count("-") > 1)


def mask_pem(text: str) -> str:
    """Multi-line private-key blocks (needed before text is split into lines)."""
    return _PEM.sub(lambda m: _hit("(pem)", m.group()) + "\n" * m.group().count("\n"), text)       # line numbers stay right


def mask_creds(s: str) -> str:
    """Everything but the `-pPASSWORD` flag heuristic: PEM, URL/DSN credentials, headers, shapes, in-text name=value pairs."""
    def sub(rx, fn):
        nonlocal s
        s = rx.sub(fn, s)
    ok = lambda v: not is_ref(v) and not clearly_not_secret(v)
    sub(_PEM, lambda m: _hit("(pem)", m.group(), MASK))
    sub(_URL, lambda m: m.group(0) if not ok(m.group(2)) else m.group(1) + _hit("(url)", m.group(2)) + m.group(3))
    sub(_URL_USER, lambda m: m.group(1) + _hit("(url)", m.group(2)) + m.group(3) if ok(m.group(2)) else m.group(0))
    sub(_HDR, lambda m: m.group(0) if not ok(m.group(2)) else m.group(1) + _hit("(header)", m.group(2)))
    sub(_BEARER, lambda m: m.group(0) if not ok(m.group(2) or m.group(4)) else (m.group(1) or m.group(3)) + _hit("(bearer)", m.group(2) or m.group(4)))
    sub(_USER, lambda m: m.group(0) if not ok(m.group(2)) else m.group(1) + _hit("(user:pass)", m.group(2)))
    sub(_KV, _kv_cb)
    sub(_SQLPW, lambda m: m.group(1) + _hit("(sql)", m.group(2)) if ok(m.group(2).strip("'\"")) else m.group(0))
    sub(_SHAPE, lambda m: _hit("(shape)", m.group()))
    if "@" in s and not re.search(r"(?i)\buses\s*:", s):
        sub(_SLASH_AT, lambda m: m.group(1) + _hit("(user/pass@db)", m.group(2)) + m.group(3))
    return s


def mask_text(s: str, reveal: bool = False, flags: bool = True) -> str:
    if reveal or not s:
        return s
    s = mask_creds(s)
    if not flags:
        return s
    net = re.search(r"\b(sftp|scp|ssh|nc|ncat|telnet|rsync)\b", s) is not None

    def flag(m):
        v = m.group(2).strip("\"'")
        if m.group(1).strip() == "-p" and not m.group(1).endswith((" ", "=")) and _flag_word("-p" + v):
            return m.group(0)       # glued -pXXX that is option syntax (javac -processorpath, -proc:none)
        if m.group(1).endswith(" ") and (v.startswith("-") or _literal_ok(v)) or MASK in v:
            return m.group(0)       # `-p -implicit`, `-p /path`: the next token is another flag or a path
        ref = re.fullmatch(r"\$\{?(\w+)\}?", v)
        if (net and m.group(1).strip().upper() == "-P" and (v.isdigit() or ref and re.search(r"(?i)port", ref.group(1)))) or (ref and not key_secret(ref.group(1)) and not re.search(r"(?i)(pw|pass|pwd)$", ref.group(1))):
            return m.group(0)       # a port, or a reference to a variable that is not named like a secret
        return m.group(1) + _hit("(flag)", v)
    return _FLAG_PW.sub(flag, s)


def _revealed(key) -> bool:
    if not _RK[0] or not key:
        return False
    segs = _SEG.findall(key.lower())
    return key.lower() in _RK[0] or bool(segs) and segs[-1] in _RK[0]


def mask_value(key, value, reveal: bool = False, flags: bool = True):
    """The one decision function: value of `key` -> value or MASK (or the value with secrets masked in place)."""
    if reveal or not isinstance(value, str) or not value.strip() or _revealed(key):
        return value
    v = value.strip()
    if key_secret(key) and not clearly_not_secret(v):
        return _hit(key, value)
    if is_ref(v):
        return value
    if _CTX.search(key or "") and not re.search(r"(?i)pub|fingerprint|thumbprint|checksum|sha", key or "") and _OPAQUE.fullmatch(v):
        return _hit(key, value)
    n = len(_LOG)
    out = mask_text(value, flags=flags)
    if out != value:
        for e in _LOG[n:]:
            e["key"] = key or e["key"]
    return out


mask_kv = mask_value


# ---- string literals and decompiled source (java_strings, net_strings, native_strings, dossier, *_decompile, diffs, web items) ----
_LIT = r'"(?:[^"\\\n]|\\.){0,2000}"'
_LIT_RX = re.compile(_LIT)
_ASSIGN = re.compile(rf"(?<![\w$])([\w$.]*?[\w$]+)(\s*(?:=|:|=>)\s*)({_LIT})")
_CALL = re.compile(rf"(?<![\w$])([A-Za-z_$][\w$]*)(\s*\()((?:\s*(?:{_LIT})\s*,?)+)")
_CRED_CALL = re.compile(r"(?i)^(?:getconnection|connect|login|authenticate|basicauth|usernamepasswordcredentials|networkcredential|passwordauthentication|setbasicauth|createconnection)$")
_OPQ_LIT = re.compile(r"(?=[A-Za-z0-9+/_.-]*\d)(?=[A-Za-z0-9+/_.-]*[A-Za-z])[A-Za-z0-9+/_.-]{20,}={0,2}|[A-Fa-f0-9]{32,}")


def mask_literal(v, reveal: bool = False) -> str:
    """One raw string value (a string constant, a memory string): credential shapes, URL/header/name=value forms, long opaque tokens."""
    if reveal or not isinstance(v, str) or not v.strip():
        return v
    out = mask_text(v, flags=False)
    if out == v and _OPQ_LIT.fullmatch(v.strip()) and not v.strip().startswith(("/", "http", "java", "System.", "com.", "org.", "net.")) and not re.fullmatch(r"[A-Za-z]+(?:\.[A-Za-z]+)+", v.strip()):
        return _hit("(literal)", v, MASK)
    return out


def _lit_in(lit, keyed=None):
    inner = lit[1:-1]
    if is_ref(inner) or clearly_not_secret(inner) or not inner:
        return lit
    if keyed:
        return '"' + _hit(keyed, inner) + '"'
    out = mask_literal(inner)
    return lit if out == inner else '"' + out + '"'


def mask_source(text, reveal: bool = False):
    """Decompiled / source text: string literals are masked by the shared rules; a literal assigned to a secret-named variable/field, passed to a secret-named call (setPassword("x")) or
    as the user/password arguments of a credentialed connect/login call is masked; code that is not a literal (this.password = password;) stays readable."""
    if reveal or not isinstance(text, str) or '"' not in text:
        return text

    def assign(m):
        k = m.group(1)
        return m.group(0) if _revealed(k) else m.group(1) + m.group(2) + _lit_in(m.group(3), k if key_secret(k) else None)

    def call(m):
        lits = _LIT_RX.findall(m.group(3))
        cred = _CRED_CALL.match(m.group(1)) is not None
        keyed = key_secret(m.group(1)) or cred
        i = iter(range(len(lits)))
        return m.group(1) + m.group(2) + _LIT_RX.sub(lambda x: _lit_in(x.group(), m.group(1) if keyed and (not cred or next(i) > 0) and not _revealed(m.group(1)) else None), m.group(3))

    text = _CALL.sub(call, _ASSIGN.sub(assign, text))
    return _LIT_RX.sub(lambda m: _lit_in(m.group()), text)


def mask_deep(obj, reveal: bool = False, key=None, skip=()):
    """Every string value in a nested result (web_* items, evidence data) through mask_value(key, v); structural keys in `skip` are left alone."""
    if reveal:
        return obj
    if isinstance(obj, dict):
        return {k: (v if k in skip else mask_deep(v, reveal, k, skip)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [mask_deep(v, reveal, key, skip) for v in obj]
    if isinstance(obj, str):
        return mask_value(key, obj)
    return obj
