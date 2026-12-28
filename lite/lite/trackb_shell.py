"""Track B scripts: script_outline for sh/bash/ksh and Windows batch. Tokenising uses stdlib shlex (no GPL parser in process); the analysis is a
line-oriented static scan: it never expands, sources or executes anything, so `$(...)`, eval and computed names are listed, not resolved."""
from __future__ import annotations
import re, shlex
from .trackb_common import evidence, files_under, mask_kv, mask_text, read_text, rel, split_top

SCRIPT_EXT = {".sh", ".bash", ".ksh", ".zsh", ".bat", ".cmd"}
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
ASSIGN = re.compile(r"^\s*(?:(export|readonly|declare|typeset)\s+(?:-\w+\s+)?)?([A-Za-z_]\w*)=(.*)$")
DEFAULTS = re.compile(r"\$\{([A-Za-z_]\w*|[0-9])(?::?[-=])([^}]*)\}")
EXIT_RX = re.compile(r"\bexit\s+(?:/b\s+)?(-?\w+)|\breturn\s+(\d+)|\$\?|\$\{\?\}|\bset\s+-[a-zA-Z]*[eu][a-zA-Z]*\b|\bset\s+-o\s+(?:errexit|pipefail|nounset)|\btrap\b|\|\|\s*(?:exit|return|die)\b|\berrorlevel\b|\bgoto\s+:?eof\b", re.I)
HINT = re.compile(r"\b(flock|lockfile|mail|mailx|sendmail|logger|nohup|crontab|sleep)\b|\.lock\b|\.pid\b|/dev/null|\$\(date[^)]*\)|`date[^`]*`", re.I)


def _is_batch(f, text):
    return f.suffix.lower() in (".bat", ".cmd") or (f.suffix.lower() not in SCRIPT_EXT | {".sh"} and not text.startswith("#!") and re.search(r"(?im)^\s*@?echo\s+off\b|^\s*setlocal\b", text) is not None)


def _logical(text, batch):
    """-> [(start_line, text)] with backslash/^ continuations joined and heredoc bodies dropped."""
    out, buf, start, hd, ln = [], "", 0, None, 0
    cont = "^" if batch else "\\"
    for ln, raw in enumerate(text.split("\n"), 1):
        raw = raw.rstrip("\r")
        if hd:
            if raw.strip() == hd or raw.strip("\t") == hd:
                hd = None
            continue
        if not buf:
            start = ln
        buf += raw
        if raw.endswith(cont):
            buf = buf[:-1] + " "
            continue
        m = None if batch else re.search(r"<<-?\s*['\"]?(\w+)['\"]?", buf)
        hd = m.group(1) if m else None
        out.append((start, buf))
        buf = ""
    if buf:
        out.append((start, buf))
    return out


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
        m = ASSIGN.match(line)
        if m and not re.match(r"\s*\w+=[^\s\"'$`(){}]*\s+[^\s=]", line):
            add("variable", ln, name=m.group(2), value=_unq(m.group(3)), exported=bool(m.group(1) == "export"))
        for d in DEFAULTS.finditer(line):
            add("default", ln, name=d.group(1), default=d.group(2))
        for cmd in _simple_commands(line):
            i = 0
            while i < len(cmd) and (cmd[i] in KW and cmd[i] not in ("exit", "return", "test") or re.match(r"[A-Za-z_]\w*=", cmd[i])):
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
            if base in ("psql", "sqlcmd", "isql", "mysql", "bcp"):
                for j, a in enumerate(args[:-1]):
                    if a in ("-f", "-i", "--file", "-I"):
                        add("call", ln, script=args[j + 1], via=base)
            if base not in KW:
                add("command", ln, name=base if not base.startswith(".") else c, args=" ".join(args)[:120], builtin=base in BUILTIN)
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
            add("exit", ln, construct="goto", text=s[:80]) if args and args[0].lower().lstrip(":") == "eof" else None
        if c not in ("set", "setlocal", "endlocal", "echo", "goto", "rem", "if", "else", "pause", "cls", "title", "exit", "shift") or c == "set" and False:
            add("command", ln, name=c, args=" ".join(args)[:120], builtin=False)
        for p in re.finditer(r"%(\d|\*)", line):
            add("arg", ln, name="%" + p.group(1))
        if c == "shift":
            add("arg", ln, name="shift")
        if re.search(r"(?i)%errorlevel%|\berrorlevel\b", s):
            add("exit", ln, construct="errorlevel", text=s[:80])


def analyse_script(f, text, reveal=False):
    """-> list of fact dicts {kind,line,...}"""
    batch = _is_batch(f, text)
    lines = _logical(text, batch)
    facts, seen = [], set()

    def add(kind, ln, **kw):
        k = (kind, ln, tuple(sorted((a, str(b)) for a, b in kw.items())))
        if k not in seen:
            seen.add(k)
            facts.append({"kind": kind, "line": ln, **kw})
    cut = len(lines) > MAX_LINES
    lines = lines[:MAX_LINES]
    (_scan_batch if batch else _scan_unix)(lines, add)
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
            for p in re.finditer(r"(?:\s-h|--host)[ =]([\w.-]+)", line):
                add("net", ln, type="host", value=p.group(1))
        for e in EXIT_RX.finditer(line):
            if not batch or e.group().lower() != "$?":
                add("exit", ln, construct=" ".join(e.group().split())[:40], text=" ".join(line.split())[:100])
        for h in HINT.finditer(line):
            add("hint", ln, name=h.group().lower()[:30])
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
        for k in ("value", "path", "script", "args", "default", "text"):
            if k in x and isinstance(x[k], str):
                x[k] = mask_kv(x.get("name", ""), x[k], reveal) if k == "value" and x["kind"] == "variable" else mask_text(x[k], reveal)
    first = text.split("\n", 1)[0]
    return {"kind": "batch" if batch else "shell", "shebang": first if first.startswith("#!") else None, "facts": facts, "truncated": cut, "lines": text.count("\n") + 1}


def script_outline(path, section="", reveal=False):
    """Shell (sh/bash/ksh) and Windows batch scripts: one item per fact with file:line: commands invoked (aggregated), variables with defaults, env vars read but not set, files read/written (redirects and common commands), URLs/hosts/ports, called scripts (call graph across a directory), exit-code handling (exit/return/$?/set -e/trap/errorlevel), positional args/getopts and cron-relevant hints (locks, mail, sleep, /dev/null). section= comma list of command,variable,default,env_var,read,write,net,call,exit,arg,hint,label,graph."""
    want = {s.strip() for s in section.split(",") if s.strip()}
    fs, notes = files_under(path, SCRIPT_EXT)
    if not fs:
        notes.append("no .sh/.bash/.ksh/.bat/.cmd files found")
    items, partial, unk, files, allcalls = [], False, [], {}, []
    for f in fs:
        text, nn = read_text(f)
        notes += nn
        if text is None:
            unk.append(rel(f, path))
            continue
        partial = partial or bool(nn)
        a = analyse_script(f, text, reveal)
        rf = rel(f, path)
        files[f.name.lower()] = rf
        if a["truncated"]:
            partial = True
            notes.append(f"{rf}: analysed first {MAX_LINES} logical lines only")
        cmds = {}
        for x in a["facts"]:
            if x["kind"] == "command":
                c = cmds.setdefault(x["name"], {"kind": "command", "file": rf, "name": x["name"], "count": 0, "lines": [], "builtin": x["builtin"], "example": x["args"]})
                c["count"] += 1
                c["lines"] = (c["lines"] + [x["line"]])[:8]
        head = {"kind": "file", "file": rf, "script_type": a["kind"], "shebang": a["shebang"], "lines": a["lines"],
                "counts": {k: sum(1 for x in a["facts"] if x["kind"] == k) for k in sorted({x["kind"] for x in a["facts"]})}}
        items.append(head)
        allcalls += [{**x, "file": rf} for x in a["facts"] if x["kind"] == "call"]
        items += [x for x in (*cmds.values(), *({**x, "file": rf} for x in a["facts"] if x["kind"] != "command")) if not want or x["kind"] in want]
    edges, unresolved = [], []
    for x in allcalls:
        if True:
            tgt = re.split(r"[\\/]", x["script"])[-1].lower()
            (edges if tgt in files else unresolved).append({"from": x["file"], "to": files.get(tgt, x["script"]), "line": x["line"], "via": x["via"]})
    called = {e["to"] for e in edges}
    items.append({"kind": "graph", "edges": edges, "unresolved_calls": unresolved, "entry_scripts": sorted(set(files.values()) - called)})
    return evidence("script_outline", path, {"section": section, "reveal": reveal}, f"{len(fs)} scripts, {len(items) - len(fs) - 1} facts, {len(edges)} resolved call edges", items,
                    [*notes, "$(...) command substitutions, eval and computed names are not resolved; 'read'/'write' come from redirects and a fixed list of common commands",
                     "commands called through variables (e.g. $CMD args) appear as unresolved text only"], partial or bool(unk), unk)
