"""script_secrets: hard-coded credentials in script text (sh/bash/ksh, Perl, PowerShell, batch/cmd, Python, Ruby, SQL scripts, cron files, Dockerfiles, Makefiles, Groovy/Jenkinsfile, ...).
Static line scan: nothing is executed, expanded or sourced. Findings carry a masked value (standard policy), a fingerprint, file/line/column, the variable or flag name, a confidence and a call-site flag.
Values read from files / the environment / a prompt at run time are reported as `credential_source` (not as secrets)."""
from __future__ import annotations
import hashlib, re
from .common import ToolError
from .masking import MASK, _hit, _revealed, _show, b64_cred, clearly_not_secret, fingerprint, is_ref, key_secret, mask_text, set_reveal_keys, _numeric_param, _SHAPE, _PEM, _B64TOK
from .trackb_common import evidence, files_under, read_text, rel

EXT = {".sh", ".bash", ".ksh", ".zsh", ".csh", ".bat", ".cmd", ".pl", ".pm", ".ps1", ".psm1", ".psd1", ".vbs", ".py", ".rb", ".awk", ".tcl", ".php", ".wsf", ".js", ".sql", ".cron", ".crontab", ".groovy",
       ".gradle", ".jenkinsfile", ".mk", ".dockerfile", ".env", ".expect", ".exp", ".tf", ".yml", ".yaml"}
NAMES = {"crontab", "dockerfile", "makefile", "gnumakefile", "jenkinsfile", "vagrantfile", "rakefile", "gemfile", "profile", ".bashrc", ".profile", ".bash_profile", ".netrc", ".pgpass"}
MAX_FINDINGS, MAX_LINE = 5000, 20000
_V = r"""(?P<v>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|\$\((?:[^()]|\([^()]*\))*\)|`[^`]*`|[^\s;&|)'"`,}\]]+)"""
_ASSIGN = re.compile(r"""(?<![\w.$@%\-/\\])(?<!\$env:)(?P<sg>\$env:|\$|%|@)?(?P<q>["']?)(?P<name>[A-Za-z_][\w.\-]*)["']?%?\s*(?P<op>\+=|\?=|:=|=>|=(?!=)|:(?![:/]))[ \t]*""" + _V)
_HASH = re.compile(r"""(?P<base>[$@]?\w+)(?:->)?[\[{]\s*["']?(?P<name>[\w.\-]+)["']?\s*[\]}]\s*(?P<op>=>|=(?!=)|:=)\s*""" + _V)
_WS = re.compile(r"""(?i)^\s*(?:ENV|ARG|LABEL|setx|SetEnv|PerlSetVar|export)\s+(?P<name>[A-Za-z_][\w.\-]*)\s+""" + _V)
_CALL = re.compile(r"""(?i)\b(?P<name>[\w.]*(?:set_?pass(?:word)?|set_?secret|set_?token|add_?password|auth_?token|api_?key|basic_?auth|password|passwd|secret)\w*)\s*\(\s*""" + _V)
_NETRC = re.compile(r"(?i)\bmachine\s+\S+\s+login\s+\S+\s+(?P<k>password)\s+" + _V)
_SQLPW = re.compile(r"""(?i)\b(?P<name>identified\s+by|password)\s*\(?\s*(?P<v>'(?:[^']|'')*'|"[^"]*")""")
_FLAG = re.compile(r"""(?<![\w-])--?(?P<name>[A-Za-z][\w-]*)(?:=|[ \t]+)(?P<v>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|[^\s'";&|)`-][^\s'";&|)`]*)""")
_FLAG_FILE = re.compile(r"""(?<![\w-])--?(?P<name>(?:[\w]+-)*(?:pass(?:word|wd|phrase)?|pwd|secret|token|key)-?(?:file|stdin|env))(?:=|[ \t]+)?(?P<v>\S*)""", re.I)
_TABLE = [  # (name, regex with group v); command-specific forms that the generic flag/assignment rules cannot know
    ("sshpass -p", r"\bsshpass\s+(?:-\w+\s+)*-p\s*" + _V), ("mysql -p", r"\b(?:mysql\w*|mariadb\w*)\b[^|;&\n]*?\s-p" + _V), ("plink -pw", r"\b(?:plink|pscp|psftp|putty)\b[^|;&\n]*?\s-pw\s+" + _V),
    ("archive -p", r"\b(?:7za?|7zr|rar|unrar)\b[^|;&\n]*?\s-p" + _V), ("zip -P", r"\b(?:zip|unzip)\b[^|;&\n]*?\s-P\s*" + _V),
    ("curl -u", r"""\b(?:curl|wget|http|https)\b[^|;&\n]*?\s(?:-u|--user|--proxy-user|-U)[ =]\s*["']?[^\s:'"]+:(?P<v>[^\s'"]+)"""), ("ldap -w", r"\bldap\w+\b[^|;&\n]*?\s-w\s*" + _V),
    ("smbclient -U", r"""\b(?:smbclient|rpcclient|mount\.cifs|winexe)\b[^|;&\n]*?\s-U\s*["']?[^\s%'"]+%(?P<v>[^\s'"]+)"""), ("redis-cli -a", r"\bredis-cli\b[^|;&\n]*?\s-a\s+" + _V),
    ("sql client -P", r"\b(?:sqlcmd|bcp|osql|isql|tsql|sqsh|mssql-cli)\b[^|;&\n]*?\s-P\s*" + _V), ("docker login -p", r"\b(?:docker|podman|helm|oc)\s+(?:registry\s+)?login\b[^|;&\n]*?\s-p\s*" + _V),
    ("htpasswd -b", r"\bhtpasswd\s+(?:-\w+\s+)*-\w*b\w*\s+\S+\s+\S+\s+" + _V), ("openssl -pass pass:", r"\s-pass(?:in|out)?\s+(?:pass:)(?P<v>[^\s'\"]+)|\s-k\s+(?P<v2>[^\s'\"-][^\s'\"]*)\s"),
    ("net use", r"(?i)\bnet\s+use\b[^\n]*?\s/user:\S+\s+(?P<v>[^\s/*][^\s]*)|(?i:\bnet\s+use\s+\S+\s+\\\\\S+)\s+(?P<v3>[^\s/*]\S*)\s+/user:"), ("cmdkey /pass:", r"(?i)/(?:pass|password|pwd|p|rp):(?P<v>\"[^\"]*\"|[^\s\"]+)|\bschtasks\b[^\n]*?\s/RP\s+" + _V.replace("(?P<v>", "(?P<v2>")),
    ("sqlplus userpass", r"""(?i)\b(?:sqlplus|sqlldr|expdp|impdp|rman|sqlcl|exp|imp|tnsping)\b[^|;&\n]*?\s(?:userid=|target\s+)?["']?\w+/(?P<v>[^\s/@"']{3,})(?:@|\s|$|"|')"""),
    ("connect userpass", r"""(?im)^\s*conn(?:ect)?\s+\w+/(?P<v>[^\s/@]{3,})"""), ("ConvertTo-SecureString -AsPlainText", r"(?i)ConvertTo-SecureString\s+(?:-String\s+)?(?=[^\n]*-AsPlainText)" + _V),
    ("chpasswd", r"""(?i)echo\s+(?:-\w+\s+)*["']?\w+:(?P<v>[^\s"'|]+)["']?\s*\|\s*chpasswd"""), ("passwd --stdin", r"""(?i)echo\s+(?:-\w+\s+)*["']?(?P<v>[^\s"'|]+)["']?\s*\|\s*passwd\s+--stdin"""),
]
_TABLE = [(n, re.compile(r)) for n, r in _TABLE]
_URLCRED = re.compile(r"""\b[a-z][a-z0-9+.-]*://[^\s/:@'"]*:(?P<v>[^\s'"/@]+)@""", re.I)
_AUTH = re.compile(r"""(?i)(?<![\w$-])(?P<name>(?:proxy-)?authorization|x-[\w-]*(?:key|token|secret|auth|password)[\w-]*|[\w-]*api[-_]?key)["']?\s*[:=]\s*["']?(?:(?:bearer|basic|token|digest|negotiate|apikey)\s+)?(?P<v>[^\s"',;]{4,})""")
_SRC = [("file", re.compile(r"(?i)^\$\(\s*(?:cat|<|head|tail)\b|^`\s*cat\b|\bGet-Content\b|\bopen\s*\(|\bopen\s+\w+\s*,|\bFile\.(?:read|open)|\bfile_get_contents|\breadFile|\bfs\.read|\bcat\s+\S|\bhead\s+(?:-n\s*)?\d*\s+\S|\bslurp\b|\bIO\.read|\bPath\([^)]*\)\.read|(?:^|\s)<\s*[\w/.~$%]+")),
        ("prompt", re.compile(r"(?i)\bRead-Host\b|\bread\s+(?:-\w+\s+)*\w+|\braw_input\b|\binput\s*\(|\bgetpass\b|\bSTDIN\b|\bgets\b|\bConsole\.ReadLine|\bset\s+/p\b|\$host\.ui")),
        ("secret_manager", re.compile(r"(?i)\b(?:vault\s+kv|aws\s+secretsmanager|aws\s+ssm\s+get-parameter|gcloud\s+secrets|az\s+keyvault|secret-tool|security\s+find-generic|pass\s+show|Get-Secret|keyring)\b")),
        ("env", re.compile(r"\bos\.environ|\bos\.getenv|\bgetenv\s*\(|\$ENV\{|\bENV\[|System\.getenv|\$env:\w+|GetEnvironmentVariable|%ENV%|\bENV\.fetch")),
        ("decode", re.compile(r"(?i)base64\s+(?:-d|--decode)|FromBase64String|b64decode|atob\s*\(|openssl\s+enc\s+-d|certutil\s+-decode|\bxxd\s+-r"))]
_DECODE = re.compile(r"(?i)base64\s+(?:-d|--decode|-D)|FromBase64String|b64decode|atob\s*\(|openssl\s+enc\b|certutil\s+-decode|\bxxd\s+-r|\brot13\b|tr\s+['\"]?A-Za-z['\"]?\s+['\"]?N-ZA-M")
_PLACEHOLDER = re.compile(r"""(?i)\*+|x{3,}|\.{3,}|-+|<[^>]*>|\[[^\]]*\]|\{\{.*\}\}|\{[^}]*\}|%[sd]|\?|:\w+|\$\d|\$\{\d\}|null|none|nil|undefined|empty|str|string|int|bool|bytes|optional|any|securestring|pscredential|credential|\$null|\$true|\$false""")
_NAME_X = re.compile(r"(?i)(?:^|[_.\-])(?:creds?|mypass|authkey|auth_?key|pw|pwd|passwd|secret)(?:$|[_.\-])|(?:cred|creds)$")
_NAME_NOT = re.compile(r"(?i)(?:file|path|dir|prompt|policy|length|len|count|expire[sd]?|expiry|ttl|timeout|enabled|required|min|max|label|hint|url|uri|type|name|user(?:name)?|id)$")
_PRE = re.compile(r"(?i)pass|pwd|\bpw|secret|cred|token|key|auth|-p|://|identified|securestring|base64|begin |eyj|akia|gh[pousr]_|xox|sqlplus|/user:|net use|conn|chpasswd|b64|atob|crypt")
_CMT = re.compile(r"^\s*(?:#|//|rem\b|::|--|;|')", re.I)


def _secret_name(n):
    n = n.lstrip("$%@")
    return bool(n) and not _NAME_NOT.search(n) and (key_secret(n) or bool(_NAME_X.search(n)))


def _unq(v):
    return v[1:-1] if len(v) > 1 and v[0] in "'\"" and v[-1] == v[0] else v


def _source(rest):
    for k, rx in _SRC:
        if rx.search(rest):
            return k
    return None


def _in_string(line, pos):
    return line.count('"', 0, pos) % 2 == 1 or line.count("'", 0, pos) % 2 == 1


def _call_site(name, lines, ln, endcol):
    base = re.sub(r"^[$%@]|^env:", "", name.lstrip("$%@"))
    if not re.fullmatch(r"[A-Za-z_][\w]*", base.split(".")[-1]):
        return {"used": False}
    b = re.escape(base.split(".")[-1])
    rx = re.compile(rf"(?:\$\{{?{b}\}}?|%{b}%|\$env:{b}\b|\$\{{env:{b}\}}|\b{b}\b)(?!\s*(?:=(?!=)|:=|\+=|\?=)|[\"']?\s*[:=](?!=)\s*[\"'])")
    for i in range(ln - 1, min(len(lines), ln + 2000)):
        t = lines[i][endcol:] if i == ln - 1 else lines[i]
        if i != ln - 1 and _CMT.match(t):
            continue
        for m in rx.finditer(t):
            pre = t[:m.start()]
            if re.search(r"(?:^|[;&|(]|\bexport|\bunset|\bdeclare|\bmy|\bour|\bset)\s*$", pre) and not pre.strip(" \t;&|(").strip():
                continue
            calls = re.findall(r"([\w.:>-]+)\s*\([^()]*$", pre)
            cmd = re.match(r"\s*(?:(?:\w+=\S*|sudo|exec|env|time|nohup|call|&|start|\.|my|our|local)\s+)*([\w./\\:-]+)", re.split(r"[;&|]\s*", pre + " x")[-1] if pre.strip() else t)
            return {"used": True, "line": i + 1, "command": (calls[-1] if calls else cmd.group(1) if cmd else "")[:40]}
    return {"used": False}


def scan(text, name=""):
    """-> [finding dict with raw `_v`]; kind secret | credential_source. No masking here (callers decide)."""
    lines = text.split("\n")
    out, hd, taken = [], None, set()

    def add(ln, col, kind, nm, v, conf, via, line, **kw):
        span = (ln, col)
        if any(abs(col - c) < max(len(v or ""), 3) and l == ln for l, c in taken) or len(out) >= MAX_FINDINGS:
            return
        taken.add(span)
        out.append({"line": ln, "column": col, "kind": kind, "name": nm.lstrip("$%@"), "_v": v, "confidence": conf, "via": via, "in_heredoc": bool(hd), "commented": bool(_CMT.match(line)), **kw})

    def lit(ln, line, m, nm, via, conf="high", key=None, g="v"):
        raw = m.group(g)
        v = _unq(raw)
        col = m.start(g) + 1 + (1 if raw != v else 0)
        if not v.strip() or _PLACEHOLDER.fullmatch(v.strip()) or MASK in v:
            return
        rest = line[m.start(g):]
        if raw == v and re.fullmatch(r"[A-Z][A-Za-z]+-[A-Z]\w+", v):       # `$cred = ConvertTo-SecureString ...`: a cmdlet, not a literal
            add(ln, col, "credential_source", nm, None, "high", via, line, source_kind="command", source=v)
            return
        s = _source(rest) if raw[:1] in "$`<(" or raw == v and re.match(r"(?i)(?:Get-|Read-|\$env:|os\.|<)", raw) or (raw[:1] == '"' and re.search(r"\$\(|`", v)) else None
        if s:
            add(ln, col, "credential_source", nm, None, "high", via, line, source_kind=s, source=mask_text(rest.strip()[:80]))
            return
        if raw[:1] in "$%" and is_ref(v) or (clearly_not_secret(v) and not raw.startswith(("'", '"'))) or _numeric_param(nm, v) or re.fullmatch(r"\$\{?\w+\}?|%\w+%", v):
            return
        if is_ref(v) or re.fullmatch(r"(?:[\w./-]*[$%]\{?\w+\}?%?[\w./-]*)+", v) and re.search(r"[/.]", v):
            return
        dec = _DECODE.search(line)
        add(ln, col, "secret", nm, v, conf, via, line, **({"obfuscated": True} if dec and _B64TOK.fullmatch(v) else {}))

    nxt = None
    for i, raw in enumerate(lines, 1):
        line = raw.rstrip("\r")[:MAX_LINE]
        if nxt:
            hd, nxt = nxt, None
        elif hd:
            if line.strip() == hd or line.strip("\t") == hd:
                hd = None
                continue
        if not hd:
            h = re.search(r"<<-?\s*[\"']?(\w+)[\"']?", line) if "<<<" not in line else None
            h2 = re.search(r"@(['\"])\s*$", line)
            nxt = h.group(1) if h else (h2.group(1) + "@" if h2 else None)
        if not line.strip() or not _PRE.search(line):
            continue
        if re.match(r"(?i)\s*set\s+/p\b", line):
            add(i, 1, "credential_source", "prompt", None, "high", "prompt", line, source_kind="prompt", source="set /p")
            continue
        for m in _ASSIGN.finditer(line):
            nm = m.group("name")
            if _secret_name(nm) and not (m.group("op") == ":" and not m.group("q") and _in_string(line, m.start("name"))):
                lit(i, line, m, ("$" if m.group("sg") == "$" else "") + nm, "assignment")
        for m in _HASH.finditer(line):
            if _secret_name(m.group("name")):
                lit(i, line, m, m.group("name"), "hash_or_index")
        for rx in (_WS, _CALL, _NETRC, _SQLPW):
            for m in rx.finditer(line):
                nm = (m.groupdict().get("name") or m.groupdict().get("k") or "").strip()
                if rx is _WS and not _secret_name(nm):
                    continue
                lit(i, line, m, re.sub(r"\s+", " ", nm).lower() if rx is _SQLPW else nm, {_WS: "env_directive", _CALL: "call_argument", _NETRC: "netrc", _SQLPW: "sql"}[rx])
        for nm, rx in _TABLE:
            for m in rx.finditer(line):
                g = next((k for k in ("v", "v2", "v3") if m.groupdict().get(k)), None)
                if g and m.group(g) not in ("*",):
                    lit(i, line, m, nm, "command_line", g=g)
        for m in re.finditer(r"\bsshpass\s+(?:-\w+\s+)*-(?P<k>[fde])\s*(?P<p>\S*)", line):
            add(i, m.start() + 1, "credential_source", "sshpass -" + m.group("k"), None, "high", "command_line", line, source_kind={"f": "file", "d": "fd", "e": "env"}[m.group("k")], source=m.group("p")[:80])
        for m in _FLAG_FILE.finditer(line):
            add(i, m.start() + 1, "credential_source", "--" + m.group("name").strip("-"), None, "high", "command_line", line, source_kind="file" if "stdin" not in m.group("name").lower() else "prompt", source=mask_text(m.group("v"))[:80])
        for m in re.finditer(r"""(?i)\s-pass(?:in|out)?\s+(?P<k>file|env|fd|stdin):(?P<p>\S*)""", line):
            add(i, m.start() + 1, "credential_source", "-pass", None, "high", "command_line", line, source_kind="file" if m.group("k") == "file" else m.group("k"), source=m.group("p")[:80])
        for m in _FLAG.finditer(line):
            if any(l == i and m.start() < c <= m.end() for l, c in taken):
                continue
            if _secret_name(m.group("name")) and not _NAME_NOT.search(m.group("name")) and m.group("name").lower() not in ("p", "u"):
                lit(i, line, m, m.group("name"), "command_line")
        for m in _URLCRED.finditer(line):
            lit(i, line, m, "url_userinfo", "connection_string")
        for m in _AUTH.finditer(line):
            lit(i, line, m, m.group("name"), "header")
        for m in _SHAPE.finditer(line):
            add(i, m.start() + 1, "secret", "credential_shape", m.group(), "medium", "shape", line)
        for m in _B64TOK.finditer(line):
            if b64_cred(m.group()):
                add(i, m.start() + 1, "secret", "basic_credential", m.group(), "medium", "shape", line, **({"obfuscated": True} if _DECODE.search(line) else {}))
        if _PEM.search(line) or re.search(r"-----BEGIN [A-Z ]*PRIVATE KEY", line):
            add(i, line.find("-----") + 1, "secret", "private_key_block", "PEM", "medium", "shape", line)
        for m in re.finditer(r"""(?i)(?:base64\s+(?:-d|--decode)[^\n]*?<<<\s*|echo\s+(?:-n\s+)?|FromBase64String\(|b64decode\(|atob\()["']?(?P<v>[A-Za-z0-9+/]{12,}={0,2})""", line):
            if _DECODE.search(line) and not any(abs(m.start("v") + 1 - c) < 3 and l == i for l, c in taken):
                add(i, m.start("v") + 1, "secret", "obfuscated_literal", m.group("v"), "medium", "obfuscation_hint", line, obfuscated=True)
    for f in out:
        if f["kind"] == "secret" and f["via"] in ("assignment", "hash_or_index", "env_directive") and f["name"]:
            f["call_site"] = _call_site(f["name"], lines, f["line"], f["column"] + len(f["_v"] or ""))
    return out


def _txt_files(path):
    fs, notes = files_under(path, EXT, NAMES)
    return [f for f in fs if f.suffix.lower() in EXT or f.name.lower() in NAMES or f.name.lower().startswith(("dockerfile", "jenkinsfile", "makefile")) or not fs[1:]], notes


def script_secrets(path, reveal=False, reveal_keys="", budget=8192):
    """Hard-coded credentials in scripts and script-like text (sh/bash/ksh, Perl, PowerShell, batch/cmd, Python, Ruby, SQL scripts, cron files, Dockerfiles, Makefiles, Groovy/Jenkinsfile, .env): assignments to secret-named variables (also several on one line, hash/array keys, `ENV X v`), credentials on command lines (sshpass -p, mysql -p, curl -u, sqlplus u/p@db, net use /user:, ConvertTo-SecureString -AsPlainText, --password=, -Password), URLs with user:pass@, Authorization / API-key headers, here-doc bodies, base64 / openssl-enc obfuscation hints and secret-shaped tokens. Each finding: finding_id, file, line, column, name (variable or flag), kind, via, masked value + fp (fingerprint; same value = same fp), confidence (high: secret name + literal; medium: shape only), commented, in_heredoc and call_site {used, line, command} (is the variable used later in a command). Values read from files / environment / prompts at run time are kind=credential_source (no value). reveal=true shows all; reveal_keys=NAME[,NAME] shows only findings whose variable/flag name matches (case-insensitive, `$`/`%` ignored). Cite as <evidence id>#<finding_id>."""
    set_reveal_keys(reveal_keys)
    try:
        return _run(path, reveal, reveal_keys, budget)
    finally:
        set_reveal_keys("")


def _run(path, reveal, reveal_keys, budget):
    fs, notes = files_under(path, EXT, NAMES)
    if not fs:
        notes.append("no script-like files found")
    items, unk, partial_reasons, fps, kinds = [], [], [], {}, {}
    nsec = nsrc = 0
    for f in fs:
        text, nn = read_text(f)
        notes += nn
        if text is None:
            unk.append(rel(f, path))
            continue
        rf = rel(f, path)
        for x in scan(text, f.name):
            fid = "sf-" + hashlib.sha1(f"{rf}:{x['line']}:{x['column']}:{x['name']}".encode()).hexdigest()[:10]
            v = x.pop("_v")
            it = {"finding_id": fid, "file": rf, **x}
            if x["kind"] == "secret":
                nsec += 1
                kinds[x["via"]] = kinds.get(x["via"], 0) + 1
                shown = v if (reveal or _revealed(x["name"])) else _hit(x["name"], v)
                if shown == v and not reveal:
                    _show(v)
                it.update(value=shown, fp=fingerprint(v), length=len(v))
                fps.setdefault(it["fp"], 0)
                fps[it["fp"]] += 1
            else:
                nsrc += 1
            items.append(it)
    items.sort(key=lambda i: (i["file"], i["line"], i["column"]))
    for i in items:
        if i["kind"] == "secret":
            i["same_value_findings"] = fps[i["fp"]]
    summ = {"kind": "summary", "secrets_found": nsec, "credential_sources": nsrc, "files_scanned": len(fs) - len(unk), "distinct_values": len(fps), "by_via": kinds,
            "high": sum(1 for i in items if i.get("confidence") == "high" and i["kind"] == "secret"), "medium": sum(1 for i in items if i.get("confidence") == "medium" and i["kind"] == "secret")}
    return evidence("script_secrets", path, {"reveal": reveal, "reveal_keys": reveal_keys}, f"secrets_found: {nsec} hard-coded credentials ({summ['high']} high, {summ['medium']} medium), {nsrc} credential sources (read at run time), in {summ['files_scanned']} files",
                    [summ, *items], [*notes, "line-oriented static scan: values built at run time (concatenation, computed names, eval, here-doc templating) and encrypted/obfuscated values are only hinted, not resolved",
                                     "confidence high = secret-named variable/flag with a literal; medium = shape only (token shape, PEM marker, base64 user:pass, obfuscation hint); a medium or high finding can still be a placeholder or test value",
                                     "reveal_keys matches the finding name (variable or flag, case-insensitive)"], bool(unk), unk, budget=budget)
