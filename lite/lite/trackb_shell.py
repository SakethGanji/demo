"""Track B scripts: script_outline for sh/bash/ksh and Windows batch. Tokenising uses stdlib shlex (no GPL parser in process); the analysis is a
line-oriented static scan: it never expands, sources or executes anything, so `$(...)`, eval and computed names are listed, not resolved."""
from __future__ import annotations
import re, shlex
from .masking import MASK, mask_creds, mask_pem
from .trackb_common import evidence, files_under, mask_kv, mask_text, read_text, rel, split_top

SCRIPT_EXT = {".sh", ".bash", ".ksh", ".zsh", ".bat", ".cmd", ".pl", ".pm", ".ps1", ".psm1", ".psd1", ".vbs", ".py", ".rb", ".awk", ".tcl", ".php", ".wsf", ".js"}
UNSUPPORTED = {".vbs", ".py", ".rb", ".awk", ".tcl", ".php", ".wsf", ".js", ".psd1"}   # recognised, listed, NOT analysed
MAX_LINES = 60000
KW = {"if", "then", "else", "elif", "fi", "do", "done", "while", "until", "for", "case", "esac", "in", "select", "function", "{", "}", "!", "time", "sudo", "nohup",
      "exec", "nice", "env", "command", "builtin", "[", "[[", "]]", "]", "test", "return", "exit", "break", "continue", ":"}
BUILTIN = {"echo", "cd", "export", "set", "unset", "read", "shift", "local", "typeset", "declare", "readonly", "trap", "printf", "true", "false", "eval", "wait", "umask", "alias", "getopts", "let", "source", "."}
SEP = {";", "&&", "||", "|", "&", "(", ")", "|&", ";;", ">&", "$"}
READ_C = {"cat", "head", "tail", "sort", "uniq", "wc", "more", "less", "cut", "diff", "cmp", "tr", "type", "find"}
GREP_C = {"grep", "egrep", "fgrep", "awk", "sed", "findstr"}
WRITE_C = {"tee", "touch", "mkdir", "rm", "ln", "chmod", "chown", "truncate", "rmdir", "del", "md", "rd", "erase"}
COPY_C = {"cp", "mv", "copy", "xcopy", "move", "rsync", "scp", "ren", "rename", "robocopy"}
INTERP = {"sh", "bash", "ksh", "zsh", "csh", "python", "python3", "perl", "ruby", "node", "php", "java", "source", ".", "call", "start", "cmd", "powershell", "pwsh"}
NETCMD = {"ssh", "scp", "sftp", "rsync", "ftp", "telnet", "nc", "ncat", "curl", "wget", "ping", "sqlplus", "psql", "mysql", "sqlcmd", "isql", "bcp", "nslookup", "mailx", "mail"}
URL = re.compile(r"\b[a-z][a-z0-9+.-]{1,12}://[^\s'\"<>)`;|&]+", re.I)
HOSTPORT = re.compile(r"(?<![\w@.-])((?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}|localhost|\d{1,3}(?:\.\d{1,3}){3}):(\d{2,5})\b")
IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
USERHOST = re.compile(r"\b[\w.-]+@((?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}|\d{1,3}(?:\.\d{1,3}){3}|[A-Za-z][\w-]{2,}(?=[:\s/]|$))")
ASSIGN = re.compile(r"^[ \t]*(?:(export|readonly|declare|typeset)\s+(?:-\w+\s+)?)?([A-Za-z_]\w*)=(.*)$")
DEFAULTS = re.compile(r"\$\{([A-Za-z_]\w*|[0-9])(?::?[-=])([^}]*)\}")
EXIT_RX = re.compile(r"\bexit\s+(?:/b\s+)?([-\w%!]+)|\breturn\s+(\d+)|\$\?|\$\{\?\}|\bset\s+-[a-zA-Z]*[eu][a-zA-Z]*\b|\bset\s+-o\s+(?:errexit|pipefail|nounset)|\btrap\b|\|\|\s*(?:exit|return|die)\b(?:\s+/b)?(?:\s+[-\w%!]+)?|\berrorlevel\b|\bgoto\s+:?eof\b", re.I)
HINT = re.compile(r"\b(flock|lockfile|mail|mailx|sendmail|logger|nohup|crontab|sleep)\b|\.lock\b|\.pid\b|/dev/null|\$\(date[^)]*\)|`date[^`]*`", re.I)


FUNC_KW = re.compile(r"^[ \t]*function\s+([^\s(){};&|<>=\"'$`]+)\s*(?:\(\s*\))?\s*(?:\{|\(|$|;|#)")           # function name { ... }   /   function name() {
FUNC_POSIX = re.compile(r"^[ \t]*([A-Za-z_][\w.:+@-]*)\s*\(\s*\)\s*(?:\{|\(|$|;|#|\S)")            # name() { ... }   /   name ()   (brace on the next line)


def _is_batch(f, text):
    return f.suffix.lower() in (".bat", ".cmd") or (f.suffix.lower() not in SCRIPT_EXT | {".sh"} and not text.startswith("#!") and re.search(r"(?im)^[ \t]*@?echo\s+off\b|^[ \t]*setlocal\b", text) is not None)


def _logical(text, batch):
    """-> ([(start_line, text)], [heredoc]) with backslash/^ continuations (and lines ending in | && ||) joined; heredoc bodies are returned, not dropped:
    {line, header (the logical line holding <<DELIM), delim, body:[(line, text)]}."""
    out, hds, buf, start, hd, ln = [], [], "", 0, None, 0
    cont = "^" if batch else "\\"
    for ln, raw in enumerate(text.split("\n"), 1):
        raw = raw.rstrip("\r")
        if hd:
            if raw.strip() == hd["delim"] or raw.strip("\t") == hd["delim"]:
                hd = None
            else:
                hd["body"].append((ln, raw))
            continue
        if not buf:
            start = ln
        buf += raw
        if raw.endswith(cont) and (batch or len(raw) - len(raw.rstrip("\\")) & 1):
            buf = buf[:-1] + " "
            continue
        if not batch and re.search(r"(\|\||&&|\|)\s*$", raw) and not raw.lstrip().startswith("#"):
            buf += " "
            continue
        m = None if batch else re.search(r"(?<!<)<<(?!<)-?\s*['\"]?(\w+)['\"]?", buf)
        if m:
            hd = {"line": start, "header": buf, "delim": m.group(1), "body": []}
            hds.append(hd)
        out.append((start, buf))
        buf = ""
    if buf:
        out.append((start, buf))
    return out, hds


def _unq(v):
    v = re.sub(r"\s+#.*$", "", v.strip().rstrip(";")) if v.count('"') % 2 == 0 and v.count("'") % 2 == 0 else v.strip()
    return v[1:-1] if len(v) > 1 and v[0] == v[-1] and v[0] in "'\"" else v


def _simple_commands(line):
    line = re.sub(r"\d?>&\d|&>|\d>(?=/dev/null)", lambda m: ">" if m.group().endswith("&>") else " ", line)
    try:
        lx = shlex.shlex(line, posix=True, punctuation_chars=True)
        lx.whitespace_split, lx.commenters = True, "#"
        toks = list(lx)
    except ValueError:
        toks = line.split()
    cmds, cur = [], []
    for t in toks:
        if t in SEP or t == "$":
            if cur:
                cmds.append(cur)
            cur = []
        else:
            cur.append(t)
    if cur:
        cmds.append(cur)
    return cmds


def _scan_unix(lines, add):
    for ln, line in lines:
        if line.lstrip().startswith("#"):
            continue
        if ln == 1 and line.startswith("#!"):
            continue
        fm = FUNC_KW.match(line) or FUNC_POSIX.match(line)
        if fm and fm.group(1) not in KW:
            add("function", ln, name=fm.group(1), style="function" if line.lstrip().startswith("function") else "posix")
        m = ASSIGN.match(line)
        top = None
        if m and not re.match(r"\s*\w+=[^\s\"'$`(){}]*\s+[^\s=]", line) and ";" not in line.split("#")[0]:
            add("variable", ln, name=m.group(2), value=_unq(m.group(3)), exported=bool(m.group(1) == "export"))
        if "((" in line or line.lstrip().startswith("let "):       # arithmetic assignments: n=$((n+1)), (( n++ )), let n=n+1
            for am in re.finditer(r"(?:^|[\s;&|(])(?:let\s+|\(\(\s*)?([A-Za-z_]\w*)\s*(?:\+\+|--|[-+*/]?=)(?=[^=]|$)", line):
                add("variable", ln, name=am.group(1), value="<arithmetic>", exported=False)
        for d in DEFAULTS.finditer(line):
            add("default", ln, name=d.group(1), default=d.group(2))
        for cmd in _simple_commands(line):
            if cmd[0] in ("for", "select") and len(cmd) > 1:
                add("variable", ln, name=cmd[1], value="<loop variable>", exported=False)
                continue
            if cmd[0] == "while" and len(cmd) > 2 and cmd[1] == "read":
                for v in [a for a in cmd[2:] if re.fullmatch(r"[A-Za-z_]\w*", a)]:
                    add("variable", ln, name=v, value="<read from input>", exported=False)
            i = 0
            while i < len(cmd) and (cmd[i] in KW and cmd[i] not in ("exit", "return", "test") or re.match(r"[A-Za-z_]\w*=", cmd[i])):
                am = re.match(r"([A-Za-z_]\w*)=(.*)$", cmd[i])
                if am and ";" in line:      # `A=1; B=$(x)`: assignments after a ';' (the first-in-line form is handled above)
                    add("variable", ln, name=am.group(1), value=am.group(2), exported=False)
                i += 1
            if i >= len(cmd) or any(k in ("[", "[[", "test") for k in cmd[:i]) or not re.fullmatch(r"[A-Za-z_./][\w./+@-]*", cmd[i]):
                continue
            c, args = cmd[i], cmd[i + 1:]
            for j, a in enumerate(cmd):
                if a in (">", ">>") and j + 1 < len(cmd):
                    add("write", ln, path=cmd[j + 1], via=a)
                elif a == "<" and j + 1 < len(cmd):
                    add("read", ln, path=cmd[j + 1], via="<")
            args = [a for j, a in enumerate(args) if a not in (">", ">>", "<") and (j == 0 or args[j - 1] not in (">", ">>", "<"))]
            base = c.rsplit("/", 1)[-1]
            if base in ("read",) and args:
                for v in [a for a in args if re.fullmatch(r"[A-Za-z_]\w*", a)]:
                    add("variable", ln, name=v, value="<read from input>", exported=False)
            if c == "for" and len(cmd) > 1:
                add("variable", ln, name=cmd[i + 1], value="<loop variable>", exported=False)
            if c == "getopts" and args:
                add("arg", ln, name="getopts", spec=args[0])
            if c in ("exit", "return", "test", "[", "[["):
                continue
            pargs = [a for a in args if not a.startswith("-")]
            if base in READ_C | GREP_C:
                for a in (pargs[1:] if base in GREP_C else pargs):
                    if re.search(r"[/.$]", a):
                        add("read", ln, path=a, via=base)
                for j, a in enumerate(args):
                    if a in ("-f", "-i") and j + 1 < len(args):
                        add("read", ln, path=args[j + 1], via=base)
            elif base in WRITE_C:
                for a in pargs:
                    add("write", ln, path=a, via=base)
            elif base in COPY_C and pargs:
                for a in pargs[:-1]:
                    add("read", ln, path=a, via=base)
                add("write", ln, path=pargs[-1], via=base)
            tgt = None
            if base in INTERP and (pargs or base == "source"):
                tgt = next((a for a in args if not a.startswith("-") and not re.match(r"^\w+=", a)), None) if base != "java" else next((args[j + 1] for j, a in enumerate(args[:-1]) if a == "-jar"), None)
            elif base.startswith("./") or "/" in base and re.search(r"\.(sh|ksh|bash|pl|py|bat|cmd)$", base) or re.search(r"\.(sh|ksh|bash)$", base):
                tgt = c
            if tgt:
                add("call", ln, script=tgt, via=base if base in INTERP else "direct")
            for a in args:
                if a.startswith("@") and len(a) > 1 and base in ("sqlplus", "sqlcl"):
                    add("call", ln, script=a[1:], via=base)
            for j, a in enumerate(args[:-1]):    # SQL passed on the command line: full text, handed to sql_* style reading
                if (base == "sqlcmd" and a in ("-Q", "-q")) or (base == "psql" and a in ("-c", "--command")) or (base == "mysql" and a in ("-e", "--execute")) or (base == "isql" and a == "-q"):
                    add("sql", ln, via=base, text=args[j + 1])
            if base in ("sftp", "ftp", "lftp", "ssh", "scp"):
                for hv in re.finditer(r"(?:[\w.$\{\}-]+@)(\$\{?\w+\}?|[\w.-]+)", " ".join(args)):
                    add("net", ln, type="host_var" if hv.group(1).startswith("$") else "host", value=hv.group(1), via=base)
                for j, a in enumerate(args[:-1]):
                    if a in ("-b", "-B"):
                        add("read", ln, path=args[j + 1], via=base + " batch file")
                    if a == "-P" and base in ("sftp", "scp"):
                        add("net", ln, type="port", value=args[j + 1], via=base)
            if base in ("psql", "sqlcmd", "isql", "mysql", "bcp"):
                for j, a in enumerate(args[:-1]):
                    if a in ("-f", "-i", "--file", "-I"):
                        add("call", ln, script=args[j + 1], via=base)
            if base not in KW:
                add("command", ln, name=base if not base.startswith(".") else c, args=" ".join(args), builtin=base in BUILTIN)
        for m in re.finditer(r"\$(?:\{(\d+|[#@*?])|(\d|[#@*]))", line):
            p = m.group(1) or m.group(2)
            if p.isdigit() and p != "0":
                add("arg", ln, name="$" + p, default=(DEFAULTS.search(line, m.start()) or [None, None, None])[2] if line[m.start():m.start() + 4].startswith("${") and DEFAULTS.match(line, m.start()) else None)
            elif p in "#@*":
                add("arg", ln, name="$" + p)
        if re.match(r"\s*shift\b", line):
            add("arg", ln, name="shift")


def _scan_batch(lines, add):
    for ln, line in lines:
        s = line.strip()
        if not s or re.match(r"(?i)(@?rem\b|::)", s) or s.startswith(":") and not s.startswith(":)"):
            if s.startswith(":") and not s.startswith("::"):
                add("label", ln, name=s[1:].split()[0] if s[1:].split() else "")
            continue
        s = s.lstrip("@")
        m = re.match(r"(?i)set\s+(?:/[ap]\s+)?\"?([\w.]+)=(.*?)\"?$", s)
        if m:
            add("variable", ln, name=m.group(1), value=m.group(2), exported=False)
        s = re.sub(r"(?i)^if\s+(?:/i\s+)?(?:not\s+)?(?:exist\s+\S+|defined\s+\S+|errorlevel\s+\d+|\S+\s*(?:==|equ|neq|lss|leq|gtr|geq)\s*\S+)\s*", "", s)
        s = re.sub(r"(?i)^for\s+.*?\bdo\s+", "", s).strip("() ")
        m = re.match(r"(?i)set\s+(?:/[ap]\s+)?\"?([\w.]+)=(.*?)\"?$", s)
        if m:
            add("variable", ln, name=m.group(1), value=m.group(2), exported=False)
        t = s.split()
        if not t:
            continue
        c = t[0].lower()
        args = t[1:]
        for a in re.finditer(r"(>>?|<)\s*(\"[^\"]+\"|[^\s>&|<]+)", s):
            if a.group(2).lower() not in ("nul", "&1"):
                add("read" if a.group(1) == "<" else "write", ln, path=a.group(2).strip('"'), via=a.group(1))
        if c in ("copy", "xcopy", "move", "ren", "robocopy") and len([a for a in args if not a.startswith("/")]) >= 2:
            nz = [a for a in args if not a.startswith("/")]
            add("read", ln, path=nz[0], via=c)
            add("write", ln, path=nz[1], via=c)
        elif c in ("del", "erase", "md", "mkdir", "rd", "rmdir"):
            for a in [a for a in args if not a.startswith("/")]:
                add("write", ln, path=a, via=c)
        elif c == "type" and args:
            add("read", ln, path=args[0], via=c)
        if c in ("call", "start", "cmd") or re.search(r"\.(bat|cmd|ps1|exe|vbs)$", c):
            tg = next((a for a in ([c] if c not in ("call", "start", "cmd") else args) if not a.startswith("/") and a.lower() not in ("/c", "/k", '""')), None)
            if tg and not tg.startswith(":"):
                add("call", ln, script=tg.strip('"'), via=c)
            elif tg:
                add("call", ln, script=tg, via="call (internal label)")
        if c == "goto":
            add("exit", ln, construct="goto", text=s) if args and args[0].lower().lstrip(":") == "eof" else None
        if c not in ("set", "setlocal", "endlocal", "echo", "goto", "rem", "if", "else", "pause", "cls", "title", "exit", "shift") or c == "set" and False:
            add("command", ln, name=c, args=" ".join(args), builtin=False)
        for p in re.finditer(r"%(\d|\*)", line):
            add("arg", ln, name="%" + p.group(1))
        if c == "shift":
            add("arg", ln, name="shift")
        if re.search(r"(?i)%errorlevel%|\berrorlevel\b", s):
            add("exit", ln, construct="errorlevel", text=s)


FTP_VERB = re.compile(r"^(cd|lcd|put|get|mput|mget|rm|rmdir|rename|mkdir|ls|dir|pwd|lpwd|bye|quit|exit|open|user|binary|ascii|prompt|chmod|ln|reget|reput|progress|passive|lls)\b", re.I)
SQL_CONSUMERS = {"sqlplus", "sqlcmd", "psql", "mysql", "isql", "sqlcl", "sqlite3", "bteq"}


def _heredocs(hds, facts, add):
    """Heredoc bodies as facts: the whole body (full text), its consumer command and target file; sftp/ftp batch verbs become `transfer` facts with
    the remote directory in effect (from cd) and the hosts of the sftp/ftp/ssh command lines of the same script; SQL bodies become `sql` facts."""
    hosts = list(dict.fromkeys(x["value"] for x in facts if x["kind"] == "net" and x.get("via") in ("sftp", "ftp", "lftp", "ssh", "scp") and x["type"] in ("host", "host_var")))
    for h in hds:
        hdr = h["header"]
        toks = re.findall(r"[\w./$-]+", hdr.split("<<")[0])
        cons = next((t.rsplit("/", 1)[-1] for t in toks if t.rsplit("/", 1)[-1] in SQL_CONSUMERS | {"sftp", "ftp", "lftp", "ssh", "cat", "tee", "sh", "bash", "python", "python3", "mail", "mailx", "sendmail"}), None)
        tm = re.search(r">>?\s*(\S+)", hdr.split("<<")[0] + " " + hdr.split("<<", 1)[1].split(None, 1)[-1] if "<<" in hdr else hdr)
        body = [t for _, t in h["body"]]
        lines = [t.strip() for t in body if t.strip() and not t.strip().startswith("#")]
        verbs = [t for t in lines if FTP_VERB.match(t)]
        kind = "ftp_batch" if lines and len(verbs) >= max(1, int(0.6 * len(lines))) and any(re.match(r"(?i)(put|get|mput|mget|cd|open|ls)\b", t) for t in verbs) else \
            "sql" if cons in SQL_CONSUMERS else "remote_commands" if cons == "ssh" else "text"
        add("heredoc", h["line"], delimiter=h["delim"], consumer=cons, target=tm.group(1) if tm else None, purpose=kind, body_lines=len(body), text="\n".join(body))
        if kind == "sql":
            add("sql", h["line"], via=cons, text="\n".join(body))
        if kind == "ftp_batch":
            rdir, ldir = None, None
            via = [m for m in re.findall(r"@([\w.$\{\}-]+)", hdr)] or hosts
            for (ln, t) in h["body"]:
                m = FTP_VERB.match(t.strip())
                if not m:
                    continue
                v, rest = m.group(1).lower(), t.strip()[m.end():].strip()
                a = rest.split()
                if v == "cd":
                    rdir = rest
                elif v == "lcd":
                    ldir = rest
                elif v in ("put", "mput", "reput", "get", "mget", "reget", "rm", "rename", "mkdir", "rmdir", "ls", "dir", "chmod", "open", "user"):
                    d = {"action": v, "line": ln, "remote_dir": rdir, "local_dir": ldir, "hosts": via or None, "batch_of": h["line"], "args": rest if v != "user" else a[0] if a else ""}
                    if v in ("put", "mput", "reput") and a:
                        d.update(direction="upload", local=a[0], remote=a[1] if len(a) > 1 else a[0].rsplit("/", 1)[-1])
                    elif v in ("get", "mget", "reget") and a:
                        d.update(direction="download", remote=a[0], local=a[1] if len(a) > 1 else ldir or ".")
                    add("transfer", ln, **{k: x for k, x in d.items() if k != "line" and x is not None})


def analyse_script(f, text, reveal=False):
    """-> list of fact dicts {kind,line,...}"""
    sfx = f.suffix.lower()
    if not reveal:
        text = mask_pem(text)
    if sfx in (".pl", ".pm", ".ps1", ".psm1") or re.match(r"#!.*\bperl\b", text):
        from .trackb_perlps import analyse_perl, analyse_ps
        a = (analyse_ps if sfx in (".ps1", ".psm1") else analyse_perl)(text)
        ps = sfx in (".ps1", ".psm1")
        for x in a["facts"]:
            for k in ("value", "path", "args", "text", "resolved_from", "context", "default", "example", "body"):
                if isinstance(x.get(k), str) and not reveal:
                    v = mask_creds(x[k])
                    v = re.sub(r"(?i)(-(?:Password|Pwd|Secret|Token|ApiKey)\s+)(?!\$)(\S+)", r"\1" + MASK, v) if ps else v
                    x[k] = mask_kv(x.get("name", ""), x[k], flags=not ps) if k == "value" and x["kind"] == "variable" else (v if ps else mask_text(v))
        return a
    batch = _is_batch(f, text)
    lines, hds = _logical(text, batch)
    if not reveal:      # credentials never reach the fact extractors (net hosts such as PASS@db, command examples, ...)
        lines = [(n_, mask_creds(l_)) for n_, l_ in lines]
    facts, seen = [], set()

    def add(kind, ln, **kw):
        k = (kind, ln, tuple(sorted((a, str(b)) for a, b in kw.items())))
        if k not in seen:
            seen.add(k)
            facts.append({"kind": kind, "line": ln, **kw})
    cut = len(lines) > MAX_LINES
    lines = lines[:MAX_LINES]
    (_scan_batch if batch else _scan_unix)(lines, add)
    _heredocs(hds, facts, add)
    assigned = {x["name"] for x in facts if x["kind"] == "variable"}
    used = {}
    for ln, line in lines:
        if line.lstrip().startswith(("#", "rem ", "REM ", "::")):
            continue
        for v in re.finditer(r"%([A-Za-z_]\w*)%|!([A-Za-z_]\w*)!" if batch else r"\$\{?([A-Za-z_]\w*)", line):
            n = v.group(1) or (v.group(2) if batch else None)
            if n:
                used.setdefault(n, ln)
        for u in URL.finditer(line):
            add("net", ln, type="url", value=u.group())
        for h in HOSTPORT.finditer(line):
            add("net", ln, type="host:port", value=h.group())
        words = set(re.findall(r"[\w.-]+", line))
        if words & NETCMD:
            for h in USERHOST.finditer(line):
                add("net", ln, type="host", value=h.group())
            for h in IPV4.finditer(line):
                add("net", ln, type="ip", value=h.group())
            for p in re.finditer(r"(?:(?<=\s)-[pP]|--port)[ =](\d{2,5})\b", line):
                add("net", ln, type="port", value=p.group(1))
            for p in re.finditer(r"(?:\s-S\s?|--server[ =])([\w.\\-]+)(?:[,:](\d{2,5}))?", line):
                add("net", ln, type="host:port" if p.group(2) else "host", value=p.group(1) + (":" + p.group(2) if p.group(2) else ""))
            for p in re.finditer(r"(?:\s-h|--host)[ =]([A-Za-z][\w.-]+)", line):
                if "sqlcmd" not in words or p.group(0).strip().startswith("--"):
                    add("net", ln, type="host", value=p.group(1))
        for e in EXIT_RX.finditer(line):
            if not batch or e.group().lower() != "$?":
                cm = re.search(r"(?:exit|return|die)\s+(?:/b\s+)?(-?\w+|%\w+%)\s*$", e.group())
                code = cm.group(1) if cm else None
                add("exit", ln, construct=(re.sub(r"(\|\|\s*(?:exit|return|die)(?:\s+/b)?)\s+[-\w%!]+$", r"\1", " ".join(e.group().split())) if e.group().startswith("||") else " ".join(e.group().split()))[:40], text=" ".join(line.split()), **({"code": code} if code else {}))
        if batch:
            for t in re.finditer(r"(?i)\bif\s+(?:/i\s+)?(%\w*(?:rc|err\w*|level)\w*%|errorlevel)\s*(geq|gtr|equ|neq|lss|leq|==)\s*(\d+)", line):
                add("exit", ln, construct="threshold", text=" ".join(line.split()), var=t.group(1), op=t.group(2).upper(), value=int(t.group(3)))
            for t in re.finditer(r"(?i)\bif\s+errorlevel\s+(\d+)", line):
                add("exit", ln, construct="threshold", text=" ".join(line.split()), var="errorlevel", op="GEQ", value=int(t.group(1)))
        for h in HINT.finditer(line):
            add("hint", ln, name=h.group() if "date" in h.group().lower() else h.group().lower())
    for x in [x for x in facts if x["kind"] == "variable"]:
        v = str(x["value"]).strip()
        if re.fullmatch(r"(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}|\d{1,3}(?:\.\d{1,3}){3}", v) or re.search(r"(?i)host|server|addr", x["name"]) and re.fullmatch(r"[\w.-]+", v):
            add("net", x["line"], type="host", value=v, via=x["name"])
        elif re.search(r"(?i)port$", x["name"]) and re.fullmatch(r"\d{2,5}", v):
            add("net", x["line"], type="port", value=v, via=x["name"])
    for n, ln in used.items():
        if n not in assigned and not n.isdigit() and not re.match(r"(?i)(errorlevel|date|time|cd|random|cmdcmdline|~)", n if batch else ""):
            add("env_var", ln, name=n)
    for x in facts:
        for k in [k for k, v in x.items() if isinstance(v, str) and k not in ("kind", "name", "action", "type", "via", "construct", "op", "style", "direction")]:
            x[k] = mask_kv(x.get("name", ""), x[k], reveal) if k == "value" and x["kind"] == "variable" else mask_text(x[k], reveal)
    first = text.split("\n", 1)[0]
    return {"kind": "batch" if batch else "shell", "shebang": first if first.startswith("#!") else None, "facts": facts, "truncated": cut, "lines": text.count("\n") + 1}


def script_outline(path, section="", reveal=False, budget=8192):
    """Shell (sh/bash/ksh), Windows batch, Perl (.pl/.pm: subs, Getopt::Long args, hash tables, system/exec/backticks, open modes, regexes, numbers, exit codes, here-docs, %ENV) and PowerShell (.ps1: functions, param blocks, & / Start-Process, file cmdlets, regex operators, exit codes, $env:) scripts; other script types (.py .vbs .rb ...) are listed as kind=unsupported with partial=true: one item per fact with file:line: commands invoked (aggregated), variables with defaults, env vars read but not set, files read/written (redirects and common commands), URLs/hosts/ports, called scripts (call graph across a directory), exit-code handling (exit/return/$?/set -e/trap/errorlevel), positional args/getopts and cron-relevant hints (locks, mail, sleep, /dev/null). budget=N raises the response size (bytes, default 8192) for directory-level calls; nothing is truncated either way (page for the rest). section= comma list of command,function,variable,default,env_var,read,write,net,call,exit,arg,hint,label,graph."""
    want = {s.strip() for s in section.split(",") if s.strip()}
    fs, notes = files_under(path, SCRIPT_EXT)
    if not fs:
        notes.append("no script files found (.sh/.bash/.ksh/.bat/.cmd/.pl/.pm/.ps1/.psm1)")
    items, partial, unk, files, allcalls, unsup, reasons, sec = [], False, [], {}, [], [], [], []
    for f in fs:
        text, nn = read_text(f)
        notes += nn
        if text is None:
            unk.append(rel(f, path))
            continue
        partial = partial or bool(nn)
        rf = rel(f, path)
        reasons += [f"script_outline.{rf}: {x}" for x in nn]
        try:
            from .trackb_secrets import scan
            for x in scan(text, f.name):
                if x["kind"] == "secret":
                    sec.append({"file": rf, "line": x["line"], "name": x["name"], "confidence": x["confidence"]})
        except Exception as ex:      # noqa - the secret count must never block the outline
            reasons.append(f"script_outline.{rf}: secrets scan failed ({type(ex).__name__})")
        if f.suffix.lower() in UNSUPPORTED:
            unsup.append(rf)
            reasons.append(f"script_outline.{rf}: unsupported script type {f.suffix.lower()} (not analysed)")
            items.append({"kind": "unsupported", "file": rf, "script_type": f.suffix.lower()[1:], "partial": True, "reason": f"{f.suffix.lower()} scripts are not analysed by script_outline (no parser)"})
            continue
        a = analyse_script(f, text, reveal)
        files[f.name.lower()] = rf
        if a["truncated"]:
            partial = True
            notes.append(f"{rf}: analysed first {MAX_LINES} logical lines only")
            reasons.append(f"script_outline.{rf}: only the first {MAX_LINES} logical lines analysed (truncated)")
        cmds = {}
        for x in a["facts"]:
            if x["kind"] == "command":
                c = cmds.setdefault(x["name"], {"kind": "command", "file": rf, "name": x["name"], "count": 0, "lines": [], "builtin": x["builtin"], "example": x["args"], **({"via": x["via"]} if x.get("via") in ("system", "exec", "backtick", "open pipe", "&", "Start-Process", "native") else {}),
                                                                                                  **({"resolved_from": x["resolved_from"]} if "resolved_from" in x else {})})
                c["count"] += 1
                c["lines"] = (c["lines"] + [x["line"]])[:8]
                if c["count"] > 1 and x["args"] != c["example"] and len(c.setdefault("other_invocations", [])) < 20:
                    c["other_invocations"].append({"line": x["line"], "args": x["args"]})
        pr = a.get("partial_reasons") or []
        partial = partial or bool(pr)
        reasons += [f"script_outline.{rf}: {x}" for x in pr[:10]] + ([f"script_outline.{rf}: {len(pr) - 10} more reasons"] if len(pr) > 10 else [])
        head = {"kind": "file", "file": rf, "script_type": a["kind"], "shebang": a["shebang"], "lines": a["lines"], **({"partial": True, "partial_reasons": pr} if pr else {}),
                "counts": {k: sum(1 for x in a["facts"] if x["kind"] == k) for k in sorted({x["kind"] for x in a["facts"]})}}
        items.append(head)
        allcalls += [{**x, "file": rf} for x in a["facts"] if x["kind"] == "call"]
        items += [x for x in (*cmds.values(), *({**x, "file": rf} for x in a["facts"] if x["kind"] != "command")) if not want or x["kind"] in want]
    script_rels = set(files.values())
    try:
        from pathlib import Path as _P
        for q in (list(_P(path).rglob("*"))[:4000] if _P(path).is_dir() else []):
            if q.is_file():
                files.setdefault(q.name.lower(), rel(q, path))      # include config/env files that scripts source (batch.env), not only scripts
    except OSError:
        pass
    edges, unresolved = [], []
    for x in allcalls:
        if True:
            tgt = re.split(r"[\\/]", x["script"])[-1].lower()
            (edges if tgt in files else unresolved).append({"from": x["file"], "to": files.get(tgt, x["script"]), "line": x["line"], "via": x["via"]})
    called = {e["to"] for e in edges}
    # section= filter: the secrets item is only listed for section=secrets (the summary line always carries secrets_found)
    items += [] if want and "secrets" not in want else [{"kind": "secrets", "secrets_found": len(sec), "locations": sec[:50], **({"locations_truncated": len(sec) - 50} if len(sec) > 50 else {}),
                  "next": "run script_secrets on the same path for masked values, fingerprints, columns and call sites" if sec else "script_secrets found nothing hard-coded (it also scans .py/.rb/.sql/cron/Dockerfile text)"}]
    items.append({"kind": "graph", "edges": edges, "unresolved_calls": unresolved, "entry_scripts": sorted(script_rels - called)})
    return evidence("script_outline", path, {"section": section, "reveal": reveal}, f"{len(fs)} scripts ({len(unsup)} unsupported), {len([i for i in items if i['kind'] not in ('file', 'graph', 'secrets')])} facts, {len(edges)} resolved call edges; secrets_found: {len(sec)} (see script_secrets)", items,
                    [*notes, "$(...) command substitutions, eval and computed names are not resolved; 'read'/'write' come from redirects and a fixed list of common commands",
                     "commands called through variables (e.g. $CMD args) appear as unresolved text only"], partial or bool(unk) or bool(unsup), [*unk, *(u + " (unsupported type)" for u in unsup)], budget=budget, partial_reasons=reasons + [f"script_outline.{u}: unreadable" for u in unk])
