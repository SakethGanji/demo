"""ONE masking module for every Lite tool that emits values or text (config_read, archive_resources, java_descriptors, net_config, sched_jobs, script_outline, sql_*, bundle_map, msi_dump, strings_scan ...).
Rules: (1) key names (fail closed: password|passwd|passphrase|secret|token|apikey|credential|private/access key ...) unless the value is clearly a reference (${VAR} $VAR %VAR% $(cmd) {{x}} ${{ secrets.X }}),
a path, a flag or a boolean; descriptive suffix words (file, path, header, policy, length, ...) are not secrets; (2) value shapes (JWT, AWS/GitHub/Slack/Stripe/Google keys, PEM blocks, long hex/base64 under a key/salt/sign-like name);
(3) URL / DSN credentials (scheme://user:pass@host, user/pass@db, Password=...); (4) header forms (Authorization/Bearer/Basic, X-Api-Key); (5) in-text name=value / "name": "value" pairs (also XML <entry key="password">v</entry> via the key).
A masked value is MASK; its stable fingerprint (length class + sha256 prefix) is returned by fingerprint() and listed per call in data.masked. reveal stays opt-in per call; reveal_keys= reveals only the named keys.
Fix 13: NAMES (config keys, env-var names, secret key names, headers, identifiers) are metadata and are never masked, in either policy; only VALUES are. Versions, semver ranges, credential-less URLs and ports are never masked.
mask_allow= / LITE_MASK_ALLOW (key-name patterns, fnmatch, full path or last segment) shows the values of business constants (rates, limits, thresholds). Every response carries masked_summary + masked_values (key, fingerprint) + masked_equal (keys whose masked values are identical)."""
from __future__ import annotations
import fnmatch, functools, hashlib, json, math, os, re
from xml.sax.saxutils import escape as xml_escape
from .xmlsafe import is_secret_key

MASK = "****"
_LOG: list = []
_RK = [frozenset()]
POLICIES = ("standard", "strict")
_POL = [None]                                     # per-call override (mask_policy=); None -> LITE_MASK_POLICY -> standard
_LEAF = [False]                                   # reveal_leaf=true: reveal_keys may also match the last path segment (default: full path only)
_UNSET: set = set()                               # values shown on purpose (reveal_keys): never re-masked by Layer 2 or the strict pass
_BR = r"\$\{(?:[^{}]|\$\{[^{}]*\})*\}"          # ${VAR}, ${VAR:-default}, one level of nesting: never cut at the first closing brace
_REF1 = r"\$\{\{.*?\}\}|" + _BR + r"|\$\([^)]*\)|\$[A-Za-z_]\w*|\$\d+|\$[@*#?!$]|%[A-Za-z_]\w*%|%\(\w+\)s|\{\{.*?\}\}|#\{[^}]*\}|<%.*?%>|@[\w.]+@"
REF = re.compile(rf"\s*(?:{_REF1})+\s*", re.S)
_STRONG = re.compile(r"password|passwd|passphrase|passcode|secret(?!ar)|privatekey|accesskey|signingkey|secretkey|licen[cs]ekey|serialkey|activationkey")
_WEAK = re.compile(r"(?<![a-z])(?:webhooks?|tokens?|api_?keys?|apikeys?|credentials?|pwd|pw|pass|pin|auth|bearer|cookie)(?![a-z])|(?:auth|access|refresh|bearer|session|api)tokens?(?![a-z])")
_BENIGN = {"file", "files", "path", "dir", "directory", "expiry", "expires", "expiration", "expire", "timeout", "ttl", "enabled", "enable", "policy", "url", "uri", "type", "name", "header", "headers", "age",
           "lifetime", "ref", "length", "size", "count", "min", "max", "class", "provider", "endpoint", "location", "algorithm", "alg", "format", "required", "mode", "interval", "limit", "attempts", "retries",
           "prefix", "suffix", "iterations", "iteration", "rounds", "cost", "salt_length", "history", "complexity", "strength", "rotation", "retention", "validity", "sources", "source", "command", "cmd", "prompt", "message", "hint", "question", "uuid", "guid", "version", "scheme", "realm", "claim", "claims", "scope", "scopes", "audience", "issuer", "flag", "flags", "option", "options", "arg", "args", "env", "var", "variable", "label", "description", "passthrough", "proxy", "param", "field", "regex", "pattern", "store", "life", "duration", "seconds", "minutes", "id", "port", "ports", "range", "ranges"}
_I18N = re.compile(r"passwort|kennwort|contrase[nñ]a|clave_?secreta|mot_?de_?passe|motdepasse|senha|palavra_?passe|wachtwoord|l[oö]senord|salasana|has[lł]o|heslo|parola|jelsz[oó]|geheim|secreto|segredo|segreto|secret[eo]|"
                   r"パスワード|暗証|秘密|密码|密碼|口令|密钥|密鑰|비밀번호|암호|пароль|секрет|كلمة|رمز|סיסמ")
_SUFFIX = re.compile(r"(?<=[a-z]{2})(?:passwd|passphrase|pwd|apikey|secret|token|pass)$")
_KEYQ2 = {"crypto", "encryption", "encrypt", "signing", "sign", "master", "hmac", "cipher", "aes", "jwt", "session", "app", "enc", "data", "wrapping"}
_NOT_SUFFIX = {"bypass", "compass", "overpass", "underpass", "trespass", "surpass", "encompass", "impasse", "mypass", "passthrough", "cwd", "secrets", "tokens"}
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
_VAL_UQ = r"(?:\$\{\{.*?\}\}|" + _BR + r"|\$\([^)]*\)|[^\s\"'&;,}\]])+"
_KV = re.compile(r"""(?<![\w.-])(\.?[^\W\d][\w.-]*)(["']?\s*(?::=|=>|[:=])(?!=)\s*)(?:(["'])((?:(?!\3).)*)\3|(["'])([^"'\n]+)$|((?![{\[])""" + _VAL_UQ + r"))", re.M)
_KV_LINE = re.compile(r"""^([ \t]*(?:export[ \t]+|set[ \t]+|ENV[ \t]+)?)([^\W\d][\w.-]*)([ \t]*(?::=|=|:(?!:))[ \t]*)(?![\"'])(\S[^\n]*?)[ \t]*$""", re.M)
_KV_WS = re.compile(r"""^([ \t]*(?:[\w./-]+[ \t]+)?)([^\W\d][\w.:-]*)([ \t]+)("[^"\n]*"|'[^'\n]*'|\S[^\n]*?)[ \t]*$""", re.M)
_KV_WS0 = re.compile(_KV_WS.pattern.replace("(?:[\\w./-]+[ \\t]+)?", ""), re.M)
_XML_ATTRS = re.compile(r"<[\w:.-]+\s([^<>]*?)/?>")
_PLSQL_DECL = re.compile(r"(?i)\b([A-Za-z_]\w*)(\s+(?:constant\s+)?[\w.%]+(?:\s*\([\d,\s]*\))?\s*:=\s*)('(?:[^']|'')*')")
_XML_NV = re.compile(r"(<([\w:.-]*(?:name|key))>[^<>]+</\2>\s*<([\w:.-]*value)>(?:<!\[CDATA\[)?)([^<>]+?)(\]\]>)?(</\3>)")
_XML_ATTR = re.compile(r"""([\w:.-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_XML_TEXT = re.compile(r"(<([\w:.-]+)(?:\s[^<>]*?)?>)(\s*(?:<!\[CDATA\[)?)([^<>]+?)((?:\]\]>)?\s*</\2\s*>)")
_NAMEVAL = re.compile(r"""["']?(?:name|key)["']?\s*[:=]\s*["']?([\w.\-]+)["']?\s*[,;]?\s*["']?value["']?\s*[:=]\s*(?:"((?:[^"\\]|\\.)*)"|'([^']*)'|([^\s,}\]]+))""")
_FLAG_LONG = re.compile(r"""((?:^|\s)--?([A-Za-z][\w-]*)(?:[ =]))(?!-)(["']?)([^\s"']+)\3""")
_OPENSSL = re.compile(r"(\s-pass(?:in|out)?[ =]pass:)([^\s'\"]+)")
_URLTOK = re.compile(r"(\bhttps?://[^\s/'\"?#]+/(?:[^\s'\"?#]*/)?)([A-Za-z0-9_-]{20,})(?=[/?#\s'\"<\]]|$)")
_URLQ = re.compile(r"(?i)([?&;](?:sig|signature|sas|hmac|jwt|token|access_token|id_token|auth|key|api_?key|secret|password|pwd|x-amz-signature|x-amz-credential|x-amz-security-token|x-goog-signature)=)([^&\s'\"#;]+)")
_CALLARGS = re.compile(r"(?i)\b([\w.]*(?:set_?authentication|authenticate|login|connect|get_?connection|create_?credential|set_?password|basic_?auth)\w*)\s*\(([^()]*)\)")
_UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_BARE = {"password", "passwd", "pwd", "pw", "pass", "pin", "passcode", "passphrase", "secret", "token", "credential", "credentials", "apikey", "key"}
_SECRETS: set = set()                        # values found secret during this call (Layer 1 + shape rules): scrubbed everywhere in the output (Layer 2)
_USER = re.compile(r"((?:^|\s)(?:-u|--user|--proxy-user)[ =]\s*[\"']?[^\s:'\"]+:)([^\s'\"]+)")
_SQLPW = re.compile(r"(?i)(\bidentified\s+by\s+|\bpassword\s+)(?!\$|:|\?)(\"[^\"]*\"|'[^']*'|[^\s;,)]+)")
_FLAG_PW = re.compile(r"((?:^|\s)(?:-p|--password|-P|/p)[ =]?)(\S{3,})")
_FLAG_WORD = re.compile(r"-p[a-z][a-z0-9]*(?:[:=\-][\w./:=\-]*)?")     # -processorpath, -proc:none, -prefix=/x, -print0 : option syntax, not a password argument
_FLAG_VOCAB = {"print", "print0", "pipe", "pedantic", "pthread", "prune", "parallel", "preserve", "prefix", "profile", "proc", "processor", "processorpath", "parameters", "path", "port",
               "package", "plugin", "pkg", "pretty", "progress", "project", "properties", "props", "proxy", "perm", "parents", "pid", "pass-through", "proc:none", "preview", "paths"}
_CTX = re.compile(r"key|salt|sign|hmac|seed|auth|cert|private|cipher|crypt|nonce", re.I)
_OPAQUE = re.compile(r"[A-Fa-f0-9]{32,}|(?=[A-Za-z0-9+/_-]*\d)(?=[A-Za-z0-9+/_-]*[A-Za-z])[A-Za-z0-9+/_-]{32,}={0,2}")


def _load_salt():
    """one salt per LITE_HOME (0600 file), so two calls (and the daemon worker) fingerprint equal values equally; without a writable home: per process. Offline confirmation of a guessed value needs that file."""
    try:
        f = os.path.join(os.environ.get("LITE_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "rea-lite"), "mask_salt")
        if os.path.exists(f):
            return open(f).read().strip() or os.urandom(6).hex()
        os.makedirs(os.path.dirname(f), mode=0o700, exist_ok=True)
        v = os.urandom(6).hex()
        fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write(v)
        return v
    except OSError:
        return os.urandom(6).hex()


_SALT = _load_salt()
_VALS: set = set()                                # the masked values of this call (a logged key that CONTAINS one is value-derived, e.g. `-pSECRET`, and is never listed)
_SEEN: dict = {}                                  # this call: (key, fp) -> None  (what was masked; feeds masked_summary / masked_values / masked_equal)
_ALLOW = [()]                                     # mask_allow patterns of this call (+ LITE_MASK_ALLOW)
_NAMEISH = re.compile(r"[A-Za-z_][\w.\-/:@\[\]$]{0,199}")      # a name-shaped string (no spaces, quotes or commas: a CSV row read as a key is DATA, not a name)
_NAMEF = frozenset({"key", "name", "names", "keys", "env", "env_name", "header", "headers", "var", "variable", "field", "identifier", "symbol"})   # result fields that hold NAMES: never value-masked by Layer 2 / strict
_NAMES: set = set()                               # names (secret keys, env names...) registered this call by tools that quote them in free text; the output scrub never masks them
CROSS_PARAMS = ("mask_policy", "reveal_leaf", "mask_allow", "brief")   # cross-cutting options: handled by the framework, never passed to a tool function


def fingerprint(v) -> str:
    n = len(str(v))
    return f"len{'<8' if n < 8 else '8-15' if n < 16 else '16-31' if n < 32 else '32+'}:{hashlib.sha256((_SALT + str(v)).encode('utf-8', 'replace')).hexdigest()[:8]}"


def policy() -> str:
    p = (_POL[0] or os.environ.get("LITE_MASK_POLICY", "standard")).strip().lower()
    return p if p in POLICIES else "standard"


def strict() -> bool:
    return policy() == "strict"


def label() -> dict:
    """standing honesty label carried by every evidence record and tool response"""
    return {"policy": policy(), "level": "best_effort", "guarantee": False,
            "note": "heuristic masking can miss values (measured: 30/90 slice 5, 48/193 slice 6 in standard mode); treat this output and LITE_HOME as sensitive as the artifact"}


def set_reveal_keys(names):
    """reveal_keys= (list or comma string): the named keys (FULL key path, case-insensitive; last path segment only with reveal_leaf=true) are shown in clear; everything else stays masked."""
    names = names.split(",") if isinstance(names, str) else (names or [])
    _RK[0] = frozenset(_norm_key(str(n)) for n in names if str(n).strip())


def with_masked(data):
    """evidence data dict + the (key, fingerprint) list of everything masked during this call."""
    mk = take_masked()
    return {**(data or {}), "masked": mk} if mk else data


def take_masked():
    v, _LOG[:] = list(_LOG[:200]), []
    return v


def masked_summary():
    """per-call overview of everything masked (None when nothing was): one line, (key, fingerprint) pairs and the groups of keys whose masked values are EQUAL (same secret in two places)"""
    if not _SEEN:
        return None
    by = {}
    for k, fp in _SEEN:
        if k and not k.startswith("(") and not k.endswith((":", "=")) and k != "None" and not any(v in k for v in _VALS):
            by.setdefault(fp, [])
            by[fp].append(k) if k not in by[fp] else None
        else:
            by.setdefault(fp, [])
    for fp, ks_ in by.items():                          # a short alias of a longer path of the same value (`a.b.pw` and `pw`) is not a separate key
        by[fp] = [k for k in ks_ if not any(o != k and o.lower().endswith((".", "/")[0] + k.lower()) or o.lower().endswith("/" + k.lower()) for o in ks_)]
    pairs = [(k, fp) for fp, ks_ in by.items() for k in (ks_ or ["(value)"])]
    named = [k for k, _ in pairs if k != "(value)"]
    eq = [sorted(set(v))[:6] for v in by.values() if len(set(v)) > 1]
    ks = ",".join(named[:8]) + (",..." if len(named) > 8 else "")
    line = f"{len(by)} values masked (policy {policy()})" + (f"; reveal with reveal_keys={ks} (full key path)" if named else "; reveal with reveal=true (values found by shape, no key)")
    out = {"masked_summary": line, "masked_values": [{"key": k, "fp": fp} for k, fp in pairs[:100]]}
    if eq:
        out["masked_equal"] = eq[:20]
    return out


def note_name(*names):
    """Names are metadata, only values are masked: a tool that puts a name (a Secret key, an env variable, a header) into free text (a message, a joined list) registers it here and the
    output scrub leaves exactly that name untouched. Accepts strings, comma-separated name lists, or iterables of them."""
    for n in names:
        if isinstance(n, (list, tuple, set, frozenset)):
            note_name(*n)
        elif isinstance(n, str) and len(_NAMES) < 3000:
            for p in n.split(","):
                p = p.strip()
                if 3 <= len(p) <= 200 and _NAMEISH.fullmatch(p):
                    _NAMES.add(p)


def note_secret(v):
    """Layer 2 input: remember a value that was found secret, so every occurrence in the call's output is scrubbed (also in fields no rule looked at)."""
    if isinstance(v, str) and len(_SECRETS) < 6000:
        v = v.strip()
        if len(v) >= 4 and MASK not in v and v not in _UNSET:
            _SECRETS.add(v)


_REVEAL = [False]


def clear_secrets(params=None):
    """start of a call: forget the previous call's secret set; remember whether this call asked for reveal (strings_scan and others do not echo it in their params), the mask policy and reveal_leaf"""
    _SECRETS.clear()
    _NAMES.clear()
    _UNSET.clear()
    _SEEN.clear()
    _VALS.clear()
    _RK[0] = frozenset()
    pats = (params or {}).get("mask_allow")
    pats = pats.split(",") if isinstance(pats, str) else list(pats or [])
    pats += os.environ.get("LITE_MASK_ALLOW", "").split(",")
    _ALLOW[0] = tuple(sorted({_norm_key(x) for x in map(str, pats) if x.strip()}))
    mp = str((params or {}).get("mask_policy") or "").strip().lower()
    _POL[0] = mp if mp in POLICIES else None
    _LEAF[0] = str((params or {}).get("reveal_leaf", "")).lower() in ("1", "true", "yes")
    _REVEAL[0] = any(str((params or {}).get(k, "")).lower() in ("1", "true", "yes") for k in ("reveal", "reveal_secrets"))


_KEYLOG_OK = re.compile(r"[\w.\-/:@\[\]$]{1,80}")


def _log(key, value):
    fp = fingerprint(value)
    _LOG.append({"key": key, "fp": fp})
    if len(_SEEN) < 5000:
        _SEEN[(key, fp)] = None
        if isinstance(value, str) and len(value.strip()) >= 3:
            _VALS.add(value.strip())


def _hit(key, value, out=MASK):
    key = key if isinstance(key, str) and _KEYLOG_OK.fullmatch(key) and value not in key else None       # a "key" holding spaces/quotes/commas (CSV rows read as properties) is data, never logged
    _log(key or "(value)", value)
    note_secret(value)
    return out


def is_ref(v) -> bool:
    return bool(REF.fullmatch(v or ""))


_DEFAULT = re.compile(r"\$\{[\w.]+:?[-=]([^{}]*)\}")


def _secret_defaults(v):
    """defaults of ${VAR:-default} references that are literal text (not another reference, number, boolean, flag or path)"""
    return [d for d in _DEFAULT.findall(v or "") if len(d.strip()) >= 4 and not is_ref(d) and not _literal_ok(d) and not d.strip().isdigit() and MASK not in d]


def _mask_defaults(value, key=None):
    """`${VAR:-literal}` under a secret-named key: the reference stays, the literal default is masked"""
    if _revealed(key) or (key is not None and not key_secret(key)) or not _secret_defaults(value):
        return value

    def rep(m):
        d = m.group(1)
        return m.group(0) if d not in _secret_defaults(m.group(0)) else m.group(0)[:m.start(1) - m.start(0)] + _hit(key, d) + "}"
    return _DEFAULT.sub(rep, value)


def clearly_not_secret(value: str) -> bool:
    """Boolean, option flag, filesystem path or reference: a key named like a secret can still hold these (`password.file=/etc/x`, `token.required=true`, `password=${DB_PASS}`). A reference whose
    `:-default` is literal text is not exempt. Plain numbers are NOT exempt for a bare secret name (a PIN is a number; see _numeric_param)."""
    v = value.strip()
    return _literal_ok(v) or (is_ref(v) and not _secret_defaults(v))


_VER1 = r"(?:[\^~<>=!]=?|v)?\s*\d+\.(?:\d+|[xX*])(?:\.(?:\d+|[xX*]))*(?:[-.][0-9A-Za-z][0-9A-Za-z.-]*)?(?:\+[0-9A-Za-z.-]+)?"
_VER = re.compile(rf"{_VER1}(?:(?:\s*\|\|\s*|\s+-\s+|\s*,\s*|\s+){_VER1})*")


def is_version(v: str) -> bool:
    """version strings and semver ranges (1.2.3, ^1.2.3, ~4.17.21, >=1.0 <2.0, 1.x, 2.3.4-rc1+build5): never secrets"""
    return bool(_VER.fullmatch(v.strip())) and len(v) <= 80


def _plain_url(v: str) -> bool:
    """URL with no credentials and no opaque path/query token (host:port and ordinary paths are fine)"""
    return bool(re.match(r"(?i)[a-z][a-z0-9+.-]*://[^\s@]+\Z", v)) and not _URLQ.search(v) and not _url_bad(v)


def _literal_ok(value: str) -> bool:
    v = value.strip()
    return bool(re.fullmatch(r"(?i)true|false|yes|no|on|off", v) or re.fullmatch(r"--?[A-Za-z][\w-]*", v) or is_version(v) or _plain_url(v)
                or re.fullmatch(r"(?:/|~/|\./|\.\./|[A-Za-z]:\\|\$\{?\w+\}?/)[\w./\\${}-]*", v) and len(v) > 2)


def _numeric_param(key, v) -> bool:
    """`PasswordHashIterations=10000`, `tokenTtl=3600`: a number under a compound name is a parameter; under a bare secret name (`pin=1234`, `password=123456`) it stays secret"""
    if not re.fullmatch(r"-?\d+(?:\.\d+)?", v.strip()):
        return False
    segs = [s for s in _SEG.findall(key or "") if not s.isdigit()]
    w = [x for x in _CAMEL.sub("_", segs[-1]).lower().replace("-", "_").split("_") if x] if segs else []
    return len(w) > 1 and w[-1] not in _BARE and not (w[-1] in _GENERIC and w[-2:-1] and w[-2] in _BARE)


_NAME_SLOT = re.compile(r"keyref|keyselector|remoteref|secretref|configmapref|valuefrom|secretkeyref")


@functools.lru_cache(maxsize=50000)
def key_secret(key) -> bool:
    """True when the key NAME says secret (fail closed); descriptive suffix words (file/path/header/policy/length/...) do not."""
    segs = [s for s in _SEG.findall(key or "") if not s.isdigit()]
    if not segs:
        return False
    if _NAME_SLOT.search("/".join(segs[:-1]).lower()) and segs[-1].lower() in ("key", "name", "secretkey", "property", "keyname", "secretname"):
        return False                                       # secretKeyRef.key / remoteRef.key: the NAME of a secret entry, not a secret
    cand = [segs[-1]]
    if len(segs) > 1 and segs[-1].lower() == "key":
        cand.append(segs[-2] + "_key")                      # license.key, serial.key, private.key
    words = lambda s: [w for w in _CAMEL.sub("_", s).lower().replace("-", "_").split("_") if w]
    if words(segs[-1])[-1:] and words(segs[-1])[-1] in _GENERIC and len(segs) > 1:
        cand.append(segs[-2])
    for s in cand:
        w = words(s)
        if not w or w[-1] in _BENIGN or w[-2:-1] and w[-2] in ("proxy", "fastcgi", "uwsgi", "scgi", "grpc", "memcached") and w[-1] == "pass":      # nginx proxy_pass etc.
            continue
        low = "_".join(w)
        if _I18N.search(s.lower()) or (w[-1] == "key" and len(w) > 1 and w[-2] in _KEYQ2):
            return True
        if len(w) == 1 and _SUFFIX.search(w[0]) and w[0] not in _NOT_SUFFIX:       # KEYSTOREPASS, dbpass, authtoken: one word, secret word at the end
            return True
        if _STRONG.search(low.replace("_", "")) or _WEAK.search(low) or is_secret_key(s):
            return True
    return False


def _kv_cb(m):
    q = m.group(3) or m.group(5) or ""
    v = m.group(4) if m.group(3) else m.group(6) if m.group(5) else m.group(7)
    k = m.group(1)
    if not v or v == MASK:
        return m.group(0)
    if _revealed(k):
        _show(v)
        return m.group(0)
    secret = key_secret(k) or (bool(_CTX.search(k)) and _opaque_ctx(k, v))
    if not secret:
        return m.group(0)
    if is_ref(v):
        nv = _mask_defaults(v, k)
        return m.group(0) if nv == v else f"{k}{m.group(2)}{q}{nv}{q if m.group(3) else ''}"
    if clearly_not_secret(v) or _numeric_param(k, v) or not v.strip(".*"):
        return m.group(0)
    _hit(k, v)
    return f"{k}{m.group(2)}{q}{MASK}{q if m.group(3) else ''}"


def _kvline_cb(m):
    """key at the start of a line: the unquoted value is the REST of the line (`db.password=ab;cd,ef` keeps its tail inside the value)"""
    k, v = m.group(2), m.group(4)
    if _revealed(k):
        _show(v)
        return m.group(0)
    if v == MASK or not key_secret(k) or (v.endswith((";", "{")) and not re.search(r"[;,]\S", v)):
        return m.group(0)                                 # code-like line (`token = f(x);`): the general pass decides
    if is_ref(v):
        return m.group(1) + k + m.group(3) + _mask_defaults(v, k)
    if clearly_not_secret(v) or _numeric_param(k, v) or not v.strip(".*"):
        return m.group(0)
    _hit(k, v)
    return m.group(1) + k + m.group(3) + MASK


def _opaque_ctx(k, v) -> bool:
    return bool(_OPAQUE.fullmatch(v)) and not _UUID.fullmatch(v) and not re.search(r"(?i)pub|fingerprint|thumbprint|checksum|sha|(?:^|[^a-z])ids?$|uuid|guid", k or "")


def _xml_pairs(s):
    """<add key="Password" value="x"/>, <entry key="smtp.password">x</entry>, <password>x</password>, <name>K</name><value>x</value> in one text"""
    def attrs(m):
        a = {x.group(1).lower(): x.group(2) if x.group(2) is not None else x.group(3) for x in _XML_ATTR.finditer(m.group(1))}
        kk = a.get("key") or a.get("name")
        vv = a.get("value")
        if kk and vv and _secretish(kk, vv) and not _revealed(kk) and vv != MASK and not clearly_not_secret(vv) and not _numeric_param(kk, vv):
            _hit(kk, vv)
            return m.group(0).replace(vv, MASK, 1) if vv in m.group(0) else m.group(0)
        return m.group(0)

    def text(m):
        tag, body = m.group(2), m.group(4)
        a = {x.group(1).lower(): x.group(2) if x.group(2) is not None else x.group(3) for x in _XML_ATTR.finditer(m.group(1))}
        kk = a.get("key") or a.get("name") or tag
        if not (_secretish(kk, body.strip()) or key_secret(tag) and tag.lower() not in ("value", "entry", "string")) or _revealed(kk) or body.strip() == MASK or clearly_not_secret(body.strip()) or _numeric_param(kk, body.strip()):
            return m.group(0)
        _hit(kk, body.strip())
        return m.group(1) + m.group(3) + MASK + m.group(5)
    def nv(m):
        kk = re.search(r">([^<>]+)</", m.group(0)).group(1).strip()
        if not key_secret(kk) or _revealed(kk) or m.group(4).strip() == MASK or clearly_not_secret(m.group(4).strip()) or _numeric_param(kk, m.group(4).strip()):
            return m.group(0)
        _hit(kk, m.group(4).strip())
        return m.group(1) + MASK + (m.group(5) or "") + m.group(6)
    s = _XML_NV.sub(nv, s) if "</" in s else s
    s = _XML_ATTRS.sub(attrs, s) if "=" in s and "<" in s else s
    return _XML_TEXT.sub(text, s) if "</" in s else s


def _flag_word(tok: str) -> bool:
    m = _FLAG_WORD.fullmatch(tok)
    if not m:
        return False
    w = tok[1:]
    return w.split("=")[0].split(":")[0] in _FLAG_VOCAB or w[1:].split(":")[0].split("=")[0] in _FLAG_VOCAB or bool(re.search(r"[:=]", tok)) or (len(w) > 4 and tok.count("-") > 1)


def mask_pem(text: str) -> str:
    """Multi-line private-key blocks (needed before text is split into lines)."""
    def rep(m):
        for ln in m.group().splitlines()[1:-1]:
            note_secret(ln.strip()) if len(ln.strip()) >= 16 else None       # the body lines, so line-by-line outputs are scrubbed too
        return _hit("(pem)", m.group()) + "\n" * m.group().count("\n")       # line numbers stay right
    return _PEM.sub(rep, text)


def mask_creds(s: str) -> str:
    """Everything but the `-pPASSWORD` flag heuristic: PEM, URL/DSN credentials, headers, shapes, in-text name=value pairs (any key `key_secret()` knows, `:=` and `=>` too), XML name/value pairs,
    name/value pairs, long CLI flags (--token V, -u "user:pw", -pass pass:V), credential-call arguments, URL path/query tokens."""
    def sub(rx, fn, need=True):
        nonlocal s
        if need:
            s = rx.sub(fn, s)
    ok = lambda v: not is_ref(v) and not clearly_not_secret(v)
    low = s.lower()
    colon, eq, lt, dash, paren, url = ":" in s, "=" in s, "<" in s, "-" in s, "(" in s, "://" in s
    sub(_PEM, lambda m: mask_pem(m.group()), "-----" in s)
    sub(_URL, lambda m: m.group(0) if not ok(m.group(2)) or m.group(2) == MASK else m.group(1) + _hit("(url)", m.group(2)) + m.group(3), url)
    sub(_URL_USER, lambda m: m.group(1) + _hit("(url)", m.group(2)) + m.group(3) if ok(m.group(2)) and m.group(2) != MASK else m.group(0), url)
    sub(_HDR, lambda m: m.group(0) if not ok(m.group(2)) or m.group(2) == MASK else m.group(1) + _hit("(header)", m.group(2)), (colon or eq) and ("auth" in low or "key" in low or "token" in low or "secret" in low or "password" in low))
    sub(_BEARER, lambda m: m.group(0) if not ok(m.group(2) or m.group(4)) or MASK in (m.group(2) or m.group(4)) else (m.group(1) or m.group(3)) + _hit("(bearer)", m.group(2) or m.group(4)), "bearer" in low or "basic" in low)
    sub(_USER, lambda m: m.group(0) if not ok(m.group(2)) or m.group(2) == MASK else m.group(1) + _hit("(user:pass)", m.group(2)), dash and ("-u" in s or "--user" in s or "--proxy-user" in s))
    sub(_OPENSSL, lambda m: m.group(0) if not ok(m.group(2)) or m.group(2) == MASK else m.group(1) + _hit("(pass)", m.group(2)), "-pass" in s)
    if lt:
        s = _xml_pairs(s)
    sub(_NAMEVAL, _nameval_cb, "value" in low and (colon or eq))
    sub(_PLSQL_DECL, _plsql_cb, ":=" in s)
    if " " in s or "\t" in s:
        sub(_KV_WS0, _kvws_cb)
        sub(_KV_WS, _kvws_cb)
    sub(_KV_LINE, _kvline_cb, colon or eq)
    sub(_KV, _kv_cb, colon or eq)
    sub(_FLAG_LONG, _flag_long_cb, dash)
    sub(_CALLARGS, _callargs_cb, paren)
    sub(_SQLPW, lambda m: m.group(1) + _hit("(sql)", m.group(2)) if ok(m.group(2).strip("'\"")) and MASK not in m.group(2) else m.group(0), "identified" in low or "password" in low)
    sub(_URLQ, lambda m: m.group(0) if not ok(m.group(2)) or m.group(2) == MASK or m.group(2).isdigit() else m.group(1) + _hit("(url-param)", m.group(2)), eq and ("?" in s or "&" in s or ";" in s))
    sub(_URLTOK, _urltok_cb, url)
    sub(_SHAPE, lambda m: _hit("(shape)", m.group()), True)
    if "@" in s and not re.search(r"(?i)\buses\s*:", s):
        sub(_SLASH_AT, lambda m: m.group(1) + _hit("(user/pass@db)", m.group(2)) + m.group(3))
    return s


def _kvws_cb(m):
    """whitespace-separated directive `[Directive] SECRET_NAME value` (SetEnv DB_PASSWORD "x", PerlSetVar pw x, AuthLDAPBindPassword x, ENV KEY x, proxy_set_header X-Api-Key x)"""
    k, v = m.group(2), m.group(4)
    if not key_secret(k) or not (re.search(r"[_.:-]|[a-z][A-Z]", k) or k.isupper()) or _revealed(k) or v == MASK or MASK in v:
        return m.group(0)
    q = v[0] if v[0] in "\"'" and v[-1] == v[0] and len(v) > 1 else ""
    iv = v[1:-1] if q else v
    if not iv or is_ref(iv) or clearly_not_secret(iv) or _numeric_param(k, iv) or iv.endswith((";", "{")) and not q and len(iv) < 3:
        return m.group(0)
    if not q and iv.endswith(";"):
        iv, tail = iv[:-1], ";"
    else:
        tail = ""
    _hit(k, iv)
    return m.group(1) + k + m.group(3) + q + MASK + q + tail


def _plsql_cb(m):
    k, lit = m.group(1), m.group(3)
    v = lit[1:-1]
    if not _secretish(k, v) or _revealed(k) or v == MASK or not v:
        return m.group(0)
    if is_ref(v):
        nv = _mask_defaults(v, k)
        return m.group(0) if nv == v else f"{k}{m.group(2)}'{nv}'"
    if clearly_not_secret(v) or _numeric_param(k, v):
        return m.group(0)
    _hit(k, v)
    return f"{k}{m.group(2)}'{MASK}'"


def _secretish(k, v) -> bool:
    return key_secret(k) or (bool(_CTX.search(k)) and _opaque_ctx(k, v))


def _nameval_cb(m):
    k = m.group(1)
    v = m.group(2) if m.group(2) is not None else m.group(3) if m.group(3) is not None else m.group(4)
    if not key_secret(k) or _revealed(k) or v == MASK or clearly_not_secret(v) or _numeric_param(k, v):
        return m.group(0)
    return m.group(0).replace(v, MASK, 1) if _hit(k, v) else m.group(0)


def _flag_long_cb(m):
    name, v = m.group(2), m.group(4)
    if not key_secret(name) or _revealed(name) or v == MASK or clearly_not_secret(v) or _numeric_param(name, v) or v.startswith("-"):
        return m.group(0)
    return m.group(1) + m.group(3) + _hit("--" + name, v) + m.group(3)


def _callargs_cb(m):
    lits = re.findall(r"""(?:"[^"]*"|'[^']*')""", m.group(2))
    if len(lits) < (3 if re.search(r"(?i)connect$", m.group(1)) else 2):
        return m.group(0)
    last = lits[-1]
    v = last[1:-1]
    if not v or v == MASK or clearly_not_secret(v) or v.isdigit() or re.fullmatch(r"[\w.-]+", v) and len(v) < 4:
        return m.group(0)
    i = m.group(0).rfind(last)
    _hit(m.group(1), v)
    return m.group(0)[:i] + last[0] + MASK + last[0] + m.group(0)[i + len(last):]


def _urltok_cb(m):
    t = m.group(2)
    if _UUID.fullmatch(t) or re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", t) or not re.search(r"\d", t) or not re.search(r"[A-Za-z]", t) or t == MASK:
        return m.group(0)
    return m.group(1) + _hit("(url-token)", t)


def mask_text(s: str, reveal: bool = False, flags: bool = True) -> str:
    if reveal or not s:
        return s
    s = mask_creds(s)
    if not flags:
        return s
    net = re.search(r"\b(sftp|scp|ssh|nc|ncat|telnet|rsync)\b", s) is not None

    def flag(m):
        v = m.group(2).strip("\"'")
        if m.group(1).strip() == "--password" and not m.group(1).endswith((" ", "=")):
            return m.group(0)       # --password-file, --password-stdin: one long option name
        if m.group(1).strip() == "-p" and not m.group(1).endswith((" ", "=")) and _flag_word("-p" + v):
            return m.group(0)       # glued -pXXX that is option syntax (javac -processorpath, -proc:none)
        if m.group(1).endswith(" ") and (v.startswith("-") or _literal_ok(v)) or MASK in v:
            return m.group(0)       # `-p -implicit`, `-p /path`: the next token is another flag or a path
        ref = re.fullmatch(r"\$\{?(\w+)\}?", v)
        if (net and m.group(1).strip().upper() == "-P" and (v.isdigit() or ref and re.search(r"(?i)port", ref.group(1)))) or (ref and not key_secret(ref.group(1)) and not re.search(r"(?i)(pw|pass|pwd)$", ref.group(1))):
            return m.group(0)       # a port, or a reference to a variable that is not named like a secret
        _log("(flag)", v)          # low-confidence heuristic (`mkdir -p dir`): masked here, but NOT added to the call-wide secret set
        return m.group(1) + MASK
    return _FLAG_PW.sub(flag, s)


def _norm_key(key):
    return re.sub(r"[:/\\]+", ".", key.strip().lower())


def _revealed(key) -> bool:
    """exact FULL key path (case-insensitive; `:`/`/` read as `.`); the last segment matches only with reveal_leaf=true"""
    if not key or not (_RK[0] or _ALLOW[0]):
        return False
    k = _norm_key(key)
    if k in _RK[0]:
        return True
    segs = _SEG.findall(k)
    if _LEAF[0] and segs and segs[-1] in _RK[0]:
        return True
    return bool(_ALLOW[0]) and any(fnmatch.fnmatchcase(k, a) or bool(segs) and fnmatch.fnmatchcase(segs[-1], a) for a in _ALLOW[0])


def _show(v):
    """a value shown on purpose: Layer 2 and the strict pass must not hide it again (reveal_keys, also inside URLs)"""
    if isinstance(v, str) and v.strip():
        _UNSET.add(v.strip())
        for x in [x for x in _SECRETS if x in v]:
            _SECRETS.discard(x)


def mask_value(key, value, reveal: bool = False, flags: bool = True):
    """The one decision function: value of `key` -> value or MASK (or the value with secrets masked in place)."""
    if reveal or not isinstance(value, str) or not value.strip():
        return value
    if _revealed(key):
        _show(value)
        return value
    v = value.strip()
    if is_ref(v):
        return _mask_defaults(value, key) if key_secret(key) else value
    if key_secret(key) and not _literal_ok(v) and not _numeric_param(key, v):
        return _hit(key, value)
    if _CTX.search(key or "") and _opaque_ctx(key, v):
        return _hit(key, value)
    n = len(_LOG)
    out = mask_text(value, flags=flags)
    if out != value:
        for e in _LOG[n:]:
            e["key"] = key or e["key"]
    elif strict():
        return strict_text(value, key)
    return out


mask_kv = mask_value


# ---- string literals and decompiled source (java_strings, net_strings, native_strings, dossier, *_decompile, diffs, web items) ----
_LIT = r'"(?:[^"\\\n]|\\.){0,2000}"'
_LIT_RX = re.compile(_LIT)
_ASSIGN = re.compile(rf"(?<![\w$])([\w$.]*?[\w$]+)(\s*(?:=|:|=>)\s*)({_LIT})")
_CALL = re.compile(rf"(?<![\w$])([A-Za-z_$][\w$]*)(\s*\()((?:\s*(?:{_LIT})\s*,?)+)")
_CRED_CALL = re.compile(r"(?i)^(?:getconnection|connect|login|authenticate|basicauth|usernamepasswordcredentials|networkcredential|passwordauthentication|setbasicauth|createconnection)$")
_OPQ_LIT = re.compile(r"(?=[A-Za-z0-9+/_.-]*\d)(?=[A-Za-z0-9+/_.-]*[A-Za-z])[A-Za-z0-9+/_.-]{20,}={0,2}|[A-Fa-f0-9]{32,}")


def random_token(t: str) -> bool:
    """Principled 'looks random' test for a long token (no key context): hyphen/underscore/dot-joined ordinary words, versions, UUIDs and file/class names are not random; a token is random when
    enough of its characters sit in segments that are not word-like/number-like (character-class mix + Shannon entropy + length + word ratio)."""
    if _UUID.fullmatch(t):
        return False
    if re.fullmatch(r"[0-9A-Fa-f]{32,}", t):
        return False                                      # md5/sha digests identify content; not secrets by themselves (hex under a secret-named key is masked by the key rules)
    segs = [x for x in re.split(r"[-_.]", t) if x]
    if len(segs) > 1:
        okf = lambda x: _seg_ok(x, True) or re.fullmatch(r"[A-Za-z]{2,12}\d{1,10}", x) is not None
        bad = sum(len(x) for x in segs if not okf(x))
        return bad >= 0.4 * sum(map(len, segs)) or any(len(x) >= 16 and not okf(x) for x in segs)
    ent = -sum(c / len(t) * math.log2(c / len(t)) for c in map(t.count, set(t)))
    classes = sum(bool(re.search(p, t)) for p in ("[a-z]", "[A-Z]", "[0-9]", r"[+/=]"))
    return ent >= 3.2 and classes >= 2 and not _seg_ok(t, False)


def mask_literal(v, reveal: bool = False) -> str:
    """One raw string value (a string constant, a memory string): credential shapes, URL/header/name=value forms, long opaque tokens."""
    if reveal or not isinstance(v, str) or not v.strip():
        return v
    out = mask_text(v, flags=False)
    if out == v and _B64TOK.fullmatch(v.strip()) and b64_cred(v.strip()):
        return _hit("(basic)", v, MASK)
    if out == v and strict():
        return strict_text(v)
    if out == v and _OPQ_LIT.fullmatch(v.strip()) and not v.strip().startswith(("/", "http", "java", "System.", "com.", "org.", "net.")) and not re.fullmatch(r"[A-Za-z]+(?:\.[A-Za-z]+)+", v.strip()) and random_token(v.strip()):
        return _hit("(literal)", v, MASK)
    return out


def _lit_in(lit, keyed=None):
    inner = lit[1:-1]
    if is_ref(inner) or clearly_not_secret(inner) or not inner:
        return lit
    if keyed and not _numeric_param(keyed, inner):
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


# ---------------------------------------------------------------------------------------------------------------------------------------------------------------
# Layer 1b: document pass (structure that spans lines) and Layer 2: the output scrub at the emit boundary (common.make_evidence)
# ---------------------------------------------------------------------------------------------------------------------------------------------------------------
_NAME_L = re.compile(r"""^\s*(?:-\s*)?["']?(?:name|key)["']?\s*[:=]\s*["']?([\w.\-]+)["']?\s*,?\s*$""")
_VALUE_L = re.compile(r"""^\s*(?:-\s*)?["']?value["']?\s*[:=]\s*(?:"((?:[^"\\]|\\.)*)"|'([^']*)'|(\S.*?))\s*,?\s*$""")
_KEY_L = re.compile(r"""^(\s*)(?:-\s+)?(?:export\s+)?([\w.-]+)\s*(?:=|:(?!:))\s*(.*?)\s*$""")
_BLOCK = re.compile(r"[|>][+-]?\d?(?:\s+#.*)?")
_OPQ_LINE = re.compile(r"(?=\S*\d)(?=\S*[A-Za-z])[A-Za-z0-9+/_=.~-]{20,}")
_TRIG = re.compile(r"[:=@(<]|(?i:bearer|basic|identified|pass|pwd|secret|token|key|cred|\bpw\b)|eyJ|AKIA|xox|gh[pousr]_|github_pat_|sk_|-p|--|\s-u\b|" + _I18N.pattern)
PRIME_MAX = 6 << 20


def prime(text):
    """Document pass, run when a tool decodes a text file: finds the secrets that line-by-line masking cannot see (PEM bodies, name:/value: pairs on separate lines, continuation lines, block
    scalars, values on the next line) and runs the in-text rules over every line, recording the values in the per-call SET that scrub_output removes from the whole result."""
    if not isinstance(text, str) or len(text) < 4:
        return
    n0 = len(_LOG)
    try:
        text = text[:PRIME_MAX]
        if "-----BEGIN" in text:
            mask_pem(text)
        if "</" in text:                                   # multi-line XML pairs: <name>k</name> newline <value>v</value>
            _xml_pairs(text)
        lines = text.split("\n")
        st = strict()
        for i, line in enumerate(lines):
            if 3 <= len(line) <= 20000:
                if _TRIG.search(line):
                    mask_text(line)
                if st:
                    strict_text(line, wholevalue=False)       # strict: every non-benign value of the file joins the call's scrub set
        if st:
            tc = set()
            _tabular(text, tc)
            for x in tc:
                _hit(None, x)
        for i, line in enumerate(lines):
            if len(line) > 4000:
                continue
            m = _NAME_L.match(line)
            if m and i and _NAME_SLOT.search(" ".join(lines[max(0, i - 3):i]).lower()):
                m = None                                       # `secretKeyRef:` / `key: db-password`: a reference to a secret entry by NAME
            if m and key_secret(m.group(1)) and not _revealed(m.group(1)):          # `- name: SMTP_PASSWORD` / `value: x` on another line
                for j in [*range(i + 1, min(len(lines), i + 3)), *range(max(0, i - 2), i)]:
                    v = _VALUE_L.match(lines[j])
                    if v:
                        val = next(x for x in v.groups() if x is not None)
                        if val and not clearly_not_secret(val) and not _numeric_param(m.group(1), val):
                            _hit(m.group(1), val)
                        break
            m = _KEY_L.match(line)
            if not m:
                continue
            ind, k, rest = len(m.group(1)), m.group(2), m.group(3)
            sk = key_secret(k) and not _revealed(k)
            if _revealed(k):
                continue
            if rest.endswith("\\") and (len(rest) - len(rest.rstrip("\\"))) & 1 and (sk or key_secret(k)):       # k=part\  +  indented next line(s)
                parts, j = [rest[:-1].strip()], i + 1
                while j < len(lines):
                    nl = lines[j].strip()
                    parts.append(nl[:-1].strip() if nl.endswith("\\") else nl)
                    if not nl.endswith("\\") or not nl:
                        break
                    j += 1
                if sk:
                    _hit(k, "".join(parts))
                    for part in parts:
                        note_secret(part)
                continue
            block = bool(_BLOCK.fullmatch(rest)) or (rest == "" and i + 1 < len(lines) and lines[i + 1].strip() and len(lines[i + 1]) - len(lines[i + 1].lstrip()) > ind)
            if block:
                for j in range(i + 1, min(len(lines), i + 40)):
                    c = lines[j]
                    if c.strip() and len(c) - len(c.lstrip()) <= ind:
                        break
                    c = c.strip()
                    if c and (sk and not clearly_not_secret(c) or _OPQ_LINE.fullmatch(c) and not _UUID.fullmatch(c)):
                        _hit(k, c)
    finally:
        del _LOG[n0:]


# ---------------------------------------------------------------------------------------------------------------------------------------------------------------
# strict policy: every VALUE is hidden unless a classifier says it is benign (not a guarantee either: low-entropy words such as `letmein` are classified benign)
# ---------------------------------------------------------------------------------------------------------------------------------------------------------------
_NUM = re.compile(r"[-+]?(?:0[xX][0-9a-fA-F]+[uUlL]*|\d[\d.:/_,+-]*(?:[eE][-+]?\d+)?(?:ms|us|ns|s|sec|min|m|h|d|w|b|kb|mb|gb|tb|k|g|l|u|ul|f|x|px|%)?)", re.I)
_DATE = re.compile(r"\d{4}-\d\d-\d\d(?:[T ][\d:.]+(?:Z|[+-]\d\d:?\d\d)?)?")
_PATHY = re.compile(r"(?:file:/*|~?/|\.{1,2}/|[A-Za-z]:[\\/]|\\\\)[\w.@~%${}\\/-]*|[\w.-]+(?:/[\w.-]+)+/?")
_ADDR = re.compile(r"(?:thunk_)?(?:FUN|LAB|DAT|PTR|SUB|UNK|EXT)_[0-9a-fA-F]{4,16}")
_HUMP = re.compile(r"[A-Z]{2,}(?![a-z])|[A-Z][a-z]*|[a-z]+")
_WORDS = {"true", "false", "yes", "no", "on", "off", "null", "none", "nil", "undefined", "empty", "default", "enabled", "disabled"}
_SAFE_KEYS = {"type", "kind", "class", "format", "encoding", "section", "engine", "tool", "status", "level", "mode", "port", "line", "offset", "size", "count", "version", "key_class", "classes", "confidence", "direction", "language"}
_S_TOK = re.compile(r"(?P<mk>\*{4}(?:\([^)]*\))?)|(?P<ref>" + _REF1 + r")|(?P<url>\b[A-Za-z][A-Za-z0-9+.-]*:(?:\\?/){2}[^\s\"'<>`]+)|(?P<q>\"(?:[^\"\\\n]|\\.)*\"|'[^'\n]*')|(?P<t>[^\s\"'`,;()\[\]{}<>|]+)")
_S_KV = re.compile(r"([\w.$-]+)(=>|:=|==|=|:)(?!//)(.+)", re.S)


def _mixed(v):
    return bool(re.search(r"[a-z]", v) and re.search(r"[A-Z]", v) and re.search(r"\d", v))


def _seg_ok(sg, multi):
    if not sg or re.fullmatch(r"\d{1,13}", sg):
        return True
    if re.fullmatch(r"[^\W\d_]+", sg):
        if sg.islower() or sg.isupper() or sg.istitle():
            return len(sg) <= 30
        h = _HUMP.findall(sg)
        return bool(h) and len(sg) <= 40 and len(sg) / len(h) >= 2.8
    if re.fullmatch(r"[a-z]{2,}\d{1,2}|[a-z]+(?:[A-Z][a-z]+)+\d{1,3}", sg):
        return True
    if multi and (re.fullmatch(r"[A-Za-z]+\d{1,3}|\d{1,3}[A-Za-z]{1,2}", sg) and not (re.search(r"[a-z]", sg) and re.search(r"[A-Z]", sg)) or re.fullmatch(r"[0-9a-f]{1,4}", sg)):
        return True
    return False


def benign_value(v, key=None) -> bool:
    """strict classifier: True when `v` is a reference, boolean, number/version/date/IP, path, URL without credentials, identifier/class name/enumeration word or prose"""
    v = v.strip().strip("`,;")
    if len(v) <= 3 or MASK in v or v in _UNSET:
        return True
    if _B64TOK.fullmatch(v) and b64_cred(v):
        return False
    if v[-1] in "=:" and v.rstrip("=:") != v and benign_value(v.rstrip("=:"), key):
        return True
    if key:
        last = (_SEG.findall(key.lower()) or [""])[-1]
        if last in _SAFE_KEYS and not key_secret(key):
            return True
    if is_ref(v) and not _secret_defaults(v):
        return True
    if is_version(v) or re.fullmatch(r"[\w.-]+(?:/[\w.-]+)*:[\w.-]+", v) and is_version(v.rsplit(":", 1)[1]) and all(_seg_ok(x, True) for x in re.split(r"[-_./]", v.rsplit(":", 1)[0])):
        return True                                       # versions, semver ranges, image:1.2.3
    if v.lower() in _WORDS or _DATE.fullmatch(v) or _UUID.fullmatch(v) or _ADDR.fullmatch(v) or re.fullmatch(r"[^\w]+", v):
        return True
    if _NUM.fullmatch(v):
        return not re.fullmatch(r"\d{14,}", v)
    if _PATHY.fullmatch(v) and not (len(v) >= 12 and _mixed(v) and "." not in v):
        return True
    if " " in v:
        return all(benign_value(x, key) for x in v.split())
    segs = re.split(r"[-_.$:]", v)
    return len(v) <= 80 and all(_seg_ok(x, len(segs) > 1) for x in segs)


def _url_bad(u):
    """pieces of a URL that are not benign: userinfo password, opaque path/query tokens"""
    u = u.replace("\\/", "/")
    rest = u.split("://", 1)[1] if "://" in u else u
    host = rest.split("/", 1)[0].split("?", 1)[0]
    bad = []
    if "@" in host:
        bad += [x for x in host.rsplit("@", 1)[0].split(":", 1)[-1:] if x]
        rest = rest.split("@", 1)[1]
    return bad + [x for x in re.split(r"[/?&=#;]", rest) if x and not benign_value(x)]


def _cands(s, key, out):
    """collect the non-benign value candidates of a text (assignment values, quoted literals, positional tokens, CSV cells, URL parts, long tokens)"""
    for m in _S_TOK.finditer(s):
        g = m.lastgroup
        c = m.group(g)
        if g in ("mk", "ref"):
            continue
        if g == "url":
            out.update(_url_bad(c))
        elif g == "q":
            inner = c[1:-1]
            if inner and inner.strip():
                if re.search(r"\s", inner):
                    _cands(inner, key, out)
                elif not benign_value(inner, key) or (key and key_secret(key) and not clearly_not_secret(inner)):
                    out.add(inner)
        else:
            for part in (c.split("&") if "&" in c and "=" in c else [c]):
                kv = _S_KV.fullmatch(part)
                if kv and "\\" not in kv.group(1):
                    if key_secret(kv.group(1)) and not clearly_not_secret(kv.group(3)) and not _numeric_param(kv.group(1), kv.group(3)):
                        out.add(kv.group(3).strip("\"'"))
                    else:
                        _cands(kv.group(3), kv.group(1), out)
                elif not benign_value(part, key) or (key and key_secret(key) and not clearly_not_secret(part)):
                    out.add(part)


def _tabular(s, out):
    """header-aware CSV/TSV and `INSERT INTO t (cols) VALUES (...)`: a cell under a secret-named column is a value whatever it looks like"""
    lines = s.split("\n")
    if len(lines) > 1 and re.search(r"[,\t;]", lines[0]) and len(lines[0]) < 500:
        import csv
        d = "\t" if "\t" in lines[0] else ";" if lines[0].count(";") > lines[0].count(",") else ","
        try:
            rows = list(csv.reader(lines, delimiter=d))
            sec = [i for i, h in enumerate(rows[0]) if key_secret(h.strip())]
            for r in rows[1:]:
                out.update(r[i].strip() for i in sec if i < len(r) and r[i].strip() and not clearly_not_secret(r[i]))
        except csv.Error:
            pass
    for m in re.finditer(r"(?is)insert\s+into\s+[\w.\"`\[\]]+\s*\(([^)]*)\)\s*values\s*\((.*?)\)\s*(?:;|,|$)", s):
        cols = [c.strip(" \"`[]") for c in m.group(1).split(",")]
        vals = [v.strip().strip("'") for v in re.findall(r"'(?:[^']|'')*'|[^,\s][^,]*", m.group(2))]
        out.update(v for c, v in zip(cols, vals) if key_secret(c) and v and not clearly_not_secret(v))


def strict_text(s, key=None, wholevalue=None):
    """strict policy over one string: every non-benign value in it is replaced by MASK (fingerprint logged, value added to the per-call scrub set)"""
    if not isinstance(s, str) or len(s) < 4 or s == MASK or _REVEAL[0]:
        return s
    c = set()
    if key and key_secret(key) and not _revealed(key) and not clearly_not_secret(s) and not _numeric_param(key, s) and not re.search(r"\s", s.strip()):
        c.add(s.strip())
    elif (wholevalue if wholevalue is not None else (len(s) <= 2000 and not re.search(r"\s", s.strip()))) and not (_RE_URL.match(s.strip()) or is_ref(s.strip())):
        if not benign_value(s, key):
            if _S_KV.fullmatch(s.strip()) and "\\" not in s.split("=")[0].split(":")[0]:
                _cands(s, key, c)
            else:
                c.add(s.strip())
    else:
        _cands(s, key, c)
        if "\n" in s or "values" in s.lower():
            _tabular(s, c)
    c = {x for x in c if len(x) >= 4 and MASK not in x and x not in _UNSET and not _revealed_val(x)}
    if not c:
        return s
    for x in c:
        _hit(key, x)
    rx = _scrubber(sorted(c, key=len, reverse=True))
    return rx.sub(MASK, s) if rx else s


_RE_URL = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:(?:\\?/){2}")


def _revealed_val(x):
    return any(x in u or u in x for u in _UNSET) if _UNSET else False


def strict_extra(s, reveal=False):
    """strings_scan & co: standard-masked text -> also strict (so a pattern filter sees only masked text)"""
    return s if reveal or not strict() else strict_text(s, wholevalue=False)


_SKIP = {"id", "input", "params", "raw_output", "command", "engine", "tool", "file", "path", "member", "files", "sha256", "masked", "fp", "finding_id", "next_cursor"}
_SHAPE_ONLY = {"items", "data", "data_inline", "text"}


_B64TOK = re.compile(r"(?<![A-Za-z0-9+/=_-])[A-Za-z0-9+/]{10,}={0,2}(?![A-Za-z0-9+/=_-])")


def b64_cred(tok: str) -> bool:
    """a base64 token that decodes to printable `user:password` text (an HTTP Basic credential, also as a lone constant split from its "Basic " prefix)"""
    import base64, binascii
    t = tok.strip()
    if len(t) < 10 or len(t) % 4 == 1:
        return False
    try:
        raw = base64.b64decode(t + "=" * (-len(t) % 4), validate=True).decode("ascii")
    except (binascii.Error, ValueError, UnicodeDecodeError):
        return False
    return bool(re.fullmatch(r"[\w.@+\\-]{1,64}:[\x21-\x7e]{3,}", raw)) and not raw.endswith(":") and not re.search(r"://|^\w{1,5}:\d+$", raw)


def _b64_sub(s):
    return _B64TOK.sub(lambda m: _hit("(basic)", m.group()) if b64_cred(m.group()) else m.group(), s)


def mask_shapes(s):
    """Last-resort value-shape rules for any string: PEM, URL/DSN credentials, Authorization/Bearer/Basic, JWT/AWS/GitHub/Slack/Stripe shapes, URL path/query tokens, and a long opaque token
    next to a secret-named key. No key vocabulary and no flag heuristics: these never alter code, prose or paths."""
    if not isinstance(s, str) or len(s) < 8:
        return s
    ok = lambda v: not is_ref(v) and not clearly_not_secret(v) and v != MASK and MASK not in v
    s = _PEM.sub(lambda m: mask_pem(m.group()), s) if "-----BEGIN" in s else s
    s = _URL.sub(lambda m: m.group(1) + _hit("(url)", m.group(2)) + m.group(3) if ok(m.group(2)) else m.group(0), s) if "://" in s else s
    s = _URL_USER.sub(lambda m: m.group(1) + _hit("(url)", m.group(2)) + m.group(3) if ok(m.group(2)) else m.group(0), s) if "://" in s else s
    s = _HDR.sub(lambda m: m.group(1) + _hit("(header)", m.group(2)) if ok(m.group(2)) else m.group(0), s)
    s = _BEARER.sub(lambda m: (m.group(1) or m.group(3)) + _hit("(bearer)", m.group(2) or m.group(4)) if ok(m.group(2) or m.group(4)) else m.group(0), s)
    s = _URLQ.sub(lambda m: m.group(1) + _hit("(url-param)", m.group(2)) if ok(m.group(2)) and not m.group(2).isdigit() else m.group(0), s) if "=" in s else s
    s = _URLTOK.sub(_urltok_cb, s) if "://" in s else s
    s = _SHAPE.sub(lambda m: _hit("(shape)", m.group()), s)
    s = _b64_sub(s)
    return _OPQ_KV.sub(lambda m: m.group(1) + m.group(2) + _hit(m.group(1), m.group(3)) if key_secret(m.group(1)) and ok(m.group(3)) and not _revealed(m.group(1)) else m.group(0), s) if "=" in s or ":" in s else s


_OPQ_KV = re.compile(r"""(?<![\w.-])(\.?[A-Za-z_][\w.-]*)(["']?\s*[:=]\s*["']?)((?=[A-Za-z0-9+/_=.~-]*\d)(?=[A-Za-z0-9+/_=.~-]*[A-Za-z])[A-Za-z0-9+/_=.~-]{24,})(?=["'\s,;&}\]]|$)""")


def _scrubber(vals):
    esc = set()
    for v in vals:
        for x in (v, json.dumps(v, ensure_ascii=False)[1:-1], json.dumps(v)[1:-1], xml_escape(v), xml_escape(v, {'"': "&quot;"})):
            esc.add(x)
    long_ = sorted((x for x in esc if len(x) >= 8), key=len, reverse=True)
    short = sorted((x for x in esc if len(x) < 8), key=len, reverse=True)
    parts = []
    if long_:
        parts.append("|".join(re.escape(x) for x in long_))
    if short:
        parts.append(r"(?<![A-Za-z0-9])(?:" + "|".join(re.escape(x) for x in short) + r")(?![A-Za-z0-9])")
    return re.compile("|".join(parts)) if parts else None


def secret_scrubber():
    """f(str) -> str removing every value collected so far in this call (identity when there is none or the call asked for reveal)"""
    rx = None if _REVEAL[0] or not _SECRETS else _scrubber(sorted(_SECRETS, key=len, reverse=True)[:3000])
    return (lambda t: rx.sub(MASK, t)) if rx else (lambda t: t)


_SKIP2 = _SKIP - {"file", "path", "member", "files"}        # nested file/path/member values (a redirect target, a member name) are scrubbed of values found secret in this call


def _walk(o, fn, key=None, skip=_SKIP):
    if isinstance(o, dict):
        return {k: (v if k in skip else _walk(v, fn, k, skip)) for k, v in o.items()}
    if isinstance(o, list):
        return [_walk(v, fn, key, skip) for v in o]
    if isinstance(o, tuple):
        return tuple(_walk(v, fn, key, skip) for v in o)
    return fn(o) if isinstance(o, str) else o


def _walk_k(o, fn, key=None):
    if isinstance(o, dict):
        return {k: (v if k in _SKIP or (k in _NAMEF and isinstance(v, str) and _NAMEISH.fullmatch(v)) else _walk_k(v, fn, k)) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return type(o)(_walk_k(v, fn, key) for v in o)
    return fn(o, key) if isinstance(o, str) else o


_PH = "\ue0fe"


def _protect_names(env):
    """-> (env with every registered name replaced by a 2-character placeholder, restore function). A string made only of names (a joined key list) is held back whole; a name inside a longer text is held back alone."""
    names = sorted((n for n in _NAMES if n not in _SECRETS and n not in _VALS), key=len, reverse=True)
    if not names:
        return env, lambda e: e
    rx, table = re.compile(r"(?<![\w.\-/])(?:" + "|".join(map(re.escape, names)) + r")(?![\w.\-/])"), []
    hold = lambda t: _PH + chr(0xE100 + len(table) - 1) if table.append(t) is None and len(table) < 6000 else t

    def prot(x):
        if not isinstance(x, str) or len(x) < 3:
            return x
        if rx.search(x) and not re.search(r"[A-Za-z0-9]", rx.sub("", x)):
            return hold(x)
        return rx.sub(lambda m: hold(m.group(0)), x)
    back = re.compile(_PH + "[\ue100-\uf8ff]")
    return ({k: (v if k in _SKIP else _walk(v, prot, None, _SKIP2)) for k, v in env.items()},
            lambda e: {k: (v if k in _SKIP else _walk(v, lambda t: back.sub(lambda m: table[ord(m.group(0)[1]) - 0xE100], t) if isinstance(t, str) else t, None, _SKIP2)) for k, v in e.items()})


def scrub_output(env, params=None):
    """Layer 2, called by make_evidence for every tool result: (a) value-shape rules over items/data/text (last resort), then (b) every occurrence of every value found secret during this call
    (Layer 1 rules, the document pass, the shape rules) is replaced in EVERY field (summary, limitations, partial reasons, excerpts, statements...). Not applied when the call asked for reveal=true.
    Names registered with note_name() are held out of every pass and restored afterwards (names are never masked)."""
    p = params or {}
    try:
        if _REVEAL[0] or p.get("reveal") or p.get("reveal_secrets") or not isinstance(env, dict):
            return env
        env, restore = _protect_names(env) if _NAMES else (env, lambda e: e)
        return restore(_scrub(env))
    finally:
        _SECRETS.clear()
        _NAMES.clear()


def _scrub(env):
    if not _RK[0]:                       # reveal_keys: those values are meant to be seen, the shape pass could re-mask them
        n0 = len(_LOG)
        env = {k: (_walk(v, mask_shapes) if k in _SHAPE_ONLY else v) for k, v in env.items()}
        del _LOG[n0:]
    if strict():                          # strict policy: every value in every text field is hidden unless the classifier calls it benign
        n0 = len(_LOG)
        env = {k: (_walk_k(v, strict_text) if k not in _SKIP else v) for k, v in env.items()}
        del _LOG[n0:]
    rx = _scrubber(sorted(_SECRETS, key=len, reverse=True)[:3000]) if _SECRETS else None
    if rx is None:
        return env
    sub = lambda s: rx.sub(MASK, s)
    return {k: (v if k in _SKIP else _walk(v, sub, None, _SKIP2)) for k, v in env.items()}
