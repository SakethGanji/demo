"""Track B scripts: Perl and PowerShell fact extraction for script_outline (static, regex/bracket-matching; nothing is executed).
Both analysers return {"kind", "facts", "partial_reasons", ...} in the shape analyse_script() returns. Constructs that are not understood
(string eval, Invoke-Expression, dynamic require, encoded commands, formats ...) are listed in partial_reasons and make the file partial."""
from __future__ import annotations
import re
from .trackb_common import balanced, line_of

NETMOD = re.compile(r"^(Net::|IO::Socket|LWP|HTTP::|WWW::|Mail::|MIME::|DBI\b|Socket\b|Expect|Authen::|Posh-SSH|WinSCP)", re.I)
URL = re.compile(r"\b[a-z][a-z0-9+.-]{1,12}://[^\s'\"<>)`;|&]+", re.I)
HOSTPORT = re.compile(r"(?<![\w@.-])((?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}|localhost|\d{1,3}(?:\.\d{1,3}){3}):(\d{2,5})\b")
HOSTLIT = re.compile(r"""['"]((?:[A-Za-z0-9-]+\.)+(?:example|com|net|org|io|local|corp|internal|gov|edu)|\d{1,3}(?:\.\d{1,3}){3})['"]""", re.I)
EXIT_DOC = re.compile(r"(?i)\bexit(?:[ \t]+codes?)?[ \t]*:")
CODE_HDR = re.compile(r"(?i)exit(?:\s+codes?)?\s*[:=]\s*(.*)")


def _mask_strings(code: str) -> str:
    """Blank string/regex contents (same length) so that numbers and keywords inside literals are not counted."""
    return re.sub(r"'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"", lambda m: m.group()[0] + " " * (len(m.group()) - 2) + m.group()[-1], code)


def _hash_literal(s: str):
    """Parse a Perl hash/list literal body `k => v, k2 => { ... }` into nested dicts of scalars (best effort; returns (dict, ok))."""
    i, n = 0, len(s)

    def ws():
        nonlocal i
        while i < n and (s[i].isspace() or s[i] == ","):
            i += 1
        while i < n and s[i] == "#":
            while i < n and s[i] != "\n":
                i += 1
            ws()

    def val():
        nonlocal i
        ws()
        if i >= n:
            return None
        if s[i] in "{[":
            close = "}" if s[i] == "{" else "]"
            i += 1
            out, lst = {}, []
            while True:
                ws()
                if i >= n or s[i] == close:
                    i += 1
                    return out if close == "}" else lst
                if close == "]":
                    lst.append(val())
                    continue
                k = key()
                ws()
                if s[i:i + 2] != "=>":
                    return out
                i += 2
                out[k] = val()
        if s[i] in "'\"":
            q = s[i]
            j = i + 1
            while j < n and s[j] != q:
                j += 2 if s[j] == "\\" else 1
            v, i = s[i + 1:j], j + 1
            return v
        m = re.compile(r"[^,\s})\]]+").match(s, i)
        i = m.end() if m else i + 1
        return m.group() if m else None

    def key():
        nonlocal i
        ws()
        if s[i] in "'\"":
            return val()
        m = re.compile(r"[\w-]+").match(s, i)
        i = m.end() if m else i + 1
        return m.group() if m else ""
    res = {}
    try:
        while True:
            ws()
            if i >= n:
                break
            k = key()
            ws()
            if s[i:i + 2] != "=>":
                return res, False
            i += 2
            res[k] = val()
    except IndexError:
        return res, False
    return res, True


def _common(text, facts, add, lang):
    for m in URL.finditer(text):
        add("net", line_of(text, m.start()), type="url", value=m.group())
    for m in HOSTPORT.finditer(text):
        add("net", line_of(text, m.start()), type="host:port", value=m.group())
    for m in re.finditer(r"(?i)\b(host\w*|server|address|peeraddr|peerhost|remote_?host)\b['\"]?\s*(?:=>|=)\s*['\"]([^'\"]+)['\"]", text):
        add("net", line_of(text, m.start()), type="host", value=m.group(2), via=m.group(1))
    for m in HOSTLIT.finditer(text):
        if not any(f["kind"] == "net" and f["type"] == "host" and f["value"] == m.group(1) and f["line"] == line_of(text, m.start()) for f in facts):
            add("net", line_of(text, m.start()), type="host", value=m.group(1))
    for m in re.finditer(r"(?i)\b(port|peerport|remote_?port)\b['\"]?\s*(?:=>|=)\s*['\"]?(\d{2,5})\b", text):
        add("net", line_of(text, m.start()), type="port", value=m.group(2), via=m.group(1))
    # exit-code documentation: a line holding "exit [code(s)]:" plus following '#' lines that carry a digit. Line-by-line (linear): the old multi-line regex
    # backtracked over the whitespace runs that POD/heredoc blanking leaves behind and took minutes on 1 MB inputs.
    lines, k = text.split("\n"), 0
    while k < len(lines):
        if "xit" in lines[k] and EXIT_DOC.search(lines[k]):
            j = k + 1
            while j < len(lines) and lines[j].lstrip().startswith("#") and re.search(r"\d", lines[j]):
                j += 1
            add("exit_doc", k + 1, text=" ".join(re.sub(r"(?m)^[ \t]*#\s*", "", "\n".join(lines[k:j])).split())[:300])
            k = j
        else:
            k += 1


def analyse_perl(text: str) -> dict:
    facts, seen, partial = [], set(), []

    def add(kind, ln, **kw):
        k = (kind, ln, tuple(sorted((a, str(b)) for a, b in kw.items())))
        if k not in seen:
            seen.add(k)
            facts.append({"kind": kind, "line": ln, **({"builtin": False} if kind == "command" else {}), **kw})
    text = re.sub(r"(?ms)^=(?:pod|head\d|item|over|begin|for)\b.*?^=cut[^\n]*$", lambda m: re.sub(r"[^\n]", " ", m.group()), text)
    for m in re.finditer(r"<<\s*(~?)(['\"]?)(\w+)\2\s*;?", text):          # here-docs: body is data, not code
        end = re.search(r"(?m)^[ \t]*" + re.escape(m.group(3)) + r"\s*$", text[m.end():])
        if end:
            body = text[m.end():m.end() + end.start()].lstrip("\n")
            add("heredoc", line_of(text, m.start()), delimiter=m.group(3), interpolating=m.group(2) != "'", body_lines=body.count("\n"), text=body[:1500])
            text = text[:m.end()] + re.sub(r"[^\n]", " ", text[m.end():m.end() + end.start()]) + text[m.end() + end.start():]
    _common(text, facts, add, "perl")
    code = re.sub(r"(?m)(^|\s)#[^\n]*", lambda m: m.group(1) + " " * (len(m.group()) - len(m.group(1))), text)
    ln = lambda o: line_of(text, o)
    for m in re.finditer(r"(?m)^[ \t]*(?:use|require)\s+([A-Z][\w:]*)\s*([^;]*);", code):
        add("module", ln(m.start()), name=m.group(1), imports=m.group(2).strip()[:80] or None, network=bool(NETMOD.match(m.group(1))))
    for m in re.finditer(r"(?m)^[ \t]*package\s+([A-Za-z_][\w:']*)(?:\s+v?[\d._]+)?\s*[;{]", code):
        add("package", ln(m.start()), name=m.group(1))
    for m in re.finditer(r"(?m)^[ \t]*sub\s+(\w+(?:::\w+)*)\s*(?:\(([^)]*)\))?(?:\s*:\s*\w+(?:\([^)]*\))?)*\s*\{?", code):      # header only: the match never reaches into the next sub (attributes, prototypes allowed)
        look = re.split(r"\n[ \t]*sub\s+\w", code[m.end():m.end() + 600], 1)[0]
        look = "\n".join(look.split("\n")[:4])
        pm = re.search(r"my\s*\(([^)]*)\)\s*=\s*@_|my\s+(\$\w+)\s*=\s*shift", look)
        add("sub", ln(m.start()), name=m.group(1), params=[p.strip() for p in (pm.group(1) or pm.group(2)).split(",")] if pm else (m.group(2) or None))
    for m in re.finditer(r"GetOptions\s*\(", code):
        e = balanced(code, m.end() - 1, 3000)
        for o in re.finditer(r"['\"]([\w|-]+)([=:][sif@%]?)?(!|\+)?['\"]\s*=>\s*(\\?[\$@%][\w{}]+|sub\s*\{)", code[m.end():e]):
            add("arg", ln(m.start()), name="--" + o.group(1).split("|")[0], aliases=o.group(1).split("|")[1:] or None, type={"=s": "string", "=i": "int", "=f": "float", ":s": "optional string"}.get(o.group(2) or "", "flag"), var=o.group(4).lstrip("\\"))
        if not e > 0:
            partial.append(f"line {ln(m.start())}: GetOptions(...) not closed")
    for m in re.finditer(r"(?m)^[ \t]*(?:my|our)\s+(%\w+)\s*=\s*\(", code):          # hash tables (host tables, code maps)
        e = balanced(code, m.end() - 1, 20000)
        d, ok = _hash_literal(code[m.end():e - 1]) if e > 0 else ({}, False)
        add("table", ln(m.start()), name=m.group(1), entries=d, parsed=ok)
        if not ok:
            partial.append(f"line {ln(m.start())}: hash literal {m.group(1)} only partly parsed")
    for m in re.finditer(r"(?m)^[ \t]*(?:my|our)\s+(\(\s*\$[^;=]*\))\s*=\s*\(([^;]*)\)\s*;", code):
        add("variable", ln(m.start()), name=m.group(1), value=" ".join(m.group(2).split())[:200])
    for m in re.finditer(r"(?m)^[ \t]*(?:my|our)\s+([\$@])(\w+)\s*=\s*([^;]*?)\s*;", code):
        if m.group(1) == "$" or "(" in m.group(3):
            add("variable", ln(m.start()), name=m.group(1) + m.group(2), value=" ".join(m.group(3).split())[:200])
    for m in re.finditer(r"(?<![\w$@%>])(system|exec)\s*\(?\s*([^;]*?)\)?\s*(?:;|\bor\b|\|\||$)", code):
        arg = " ".join(m.group(2).split())
        res = None
        vm = re.fullmatch(r"[@$](\w+)", arg)
        if vm:
            a = re.search(r"(?:my\s+)?[@$]" + vm.group(1) + r"\s*=\s*([^;]*);", code)
            res = " ".join(a.group(1).split())[:300] if a else None
            if not a:
                partial.append(f"line {ln(m.start())}: {m.group(1)} command from {arg} not resolved")
        add("command", ln(m.start()), via=m.group(1), name=m.group(1), args=arg[:300], **({"resolved_from": res} if res else {}))
    for m in re.finditer(r"`([^`\n]+)`|\bqx\s*[{(/]([^})/\n]*)", code):
        add("command", ln(m.start()), via="backtick", name="backtick", args=(m.group(1) or m.group(2))[:300])
    for m in re.finditer(r"\bopen\s*\(?\s*(?:my\s+)?([\$\w]+)\s*,\s*(?:(['\"])([+<>|-]*)\2\s*,\s*([^;]*?)|(['\"])\s*([+<>|]*)\s*([^'\"]*)\5)\s*\)?\s*(?:or|\|\||;)", code):
        mode = m.group(3) if m.group(3) is not None else m.group(6)
        tgt = " ".join((m.group(4) or m.group(7) or "").split())
        add("read" if mode in ("", "<", "+<") else "write", ln(m.start()), path=tgt[:200], via="open " + (mode or "<"), handle=m.group(1))
        if "|" in mode:
            add("command", ln(m.start()), via="open pipe", name="pipe", args=tgt[:200])
    for m in re.finditer(r"\b(opendir)\s*\(\s*(?:my\s+)?[\$\w]+\s*,\s*([^)]*)\)", code):
        add("read", ln(m.start()), path=m.group(2).strip(), via="opendir")
    for m in re.finditer(r"\b(unlink|mkdir|rmdir|rename|tempfile|copy|move)\s*(?:\(\s*|(?=\s[$\"']))([^;]*?)\)?\s*(?:;|\bor\b|\|\|)", code):
        add("write", ln(m.start()), path=" ".join(m.group(2).split())[:160], via=m.group(1))
    for m in re.finditer(r"(?<![\w$])-([edfrwxsz])\s+(\"[^\"]*\"|'[^']*'|\$\w+)", code):
        add("read", ln(m.start()), path=m.group(2), via="filetest -" + m.group(1))
    for m in re.finditer(r"\bprint\s+(?:\{?\$(\w+)\}?|(STDERR|STDOUT))\s+", code):
        add("write", ln(m.start()), path=m.group(1) and "$" + m.group(1) or m.group(2), via="print")
    for m in re.finditer(r"\bpush\s+@\w+\s*,\s*(?:\"|')\s*((?:cd|lcd|put|get|mput|mget|rename|rm|mkdir|open|user|passive|binary|ascii|bye|quit)\b[^\"']*)(?:\"|')", code):
        add("transfer", ln(m.start()), text=m.group(1).strip()[:200])
    for m in re.finditer(r"\$ENV\{['\"]?(\w+)['\"]?\}", code):
        add("env_var", ln(m.start()), name=m.group(1))
    for m in re.finditer(r"\b(?:sprintf|printf)\s*\(?\s*(\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*')", code):
        add("format", ln(m.start()), text=m.group(1)[:200])
    rx = r"(=~|!~)\s*(?:(m|s|qr|tr|y)\s*)?(/)((?:\\.|[^/\\\n])*)/|\b(split|grep)\s*\(?\s*(?:\{\s*)?(/)((?:\\.|[^/\\\n])*)/|\bqr\s*(/)((?:\\.|[^/\\\n])*)/"
    for m in re.finditer(rx, code):
        pat = m.group(4) or m.group(7) or m.group(9)
        add("regex", ln(m.start()), pattern=pat, op=(m.group(1) or m.group(5) or "qr") + (m.group(2) or ""), context=" ".join(text.split("\n")[ln(m.start()) - 1].split())[:160])
        code = code[:m.start(4 if m.group(4) else 7 if m.group(7) else 9)] + " " * len(pat) + code[m.end(4 if m.group(4) else 7 if m.group(7) else 9):] if pat else code
    for m in re.finditer(r"(?<![\w$])(exit)(?![\w])\s*(\(?\s*[^;}\n]*?\)?)\s*(?=;|\}|$|\bunless\b|\bif\b|\bfor)|\bdie\b", code, re.M):
        if m.group().startswith("die"):
            add("exit", ln(m.start()), construct="die", text=" ".join(text.split("\n")[ln(m.start()) - 1].split())[:200])
            continue
        c = m.group(2).strip().strip("()").strip()
        add("exit", ln(m.start()), construct="exit", **({"code": int(c)} if re.fullmatch(r"-?\d+", c) else {"code_expr": c} if c else {"code": 0}),
            text=" ".join(text.split("\n")[ln(m.start()) - 1].split())[:200])
    for m in re.finditer(r"(?m)^[^\n]*?\$(rc|ret|status|exit_?code|code)\s*=\s*(-?\d+)\s*;", code):
        add("exit_assign", ln(m.start()), var="$" + m.group(1), value=int(m.group(2)), context=" ".join(m.group().split())[:200])
    cm = _mask_strings(code)
    for m in re.finditer(r"(?<![\w$@%.:])(\d+(?:\.\d+)?)(?![\w.])", cm):
        if m.group(1) not in ("0", "1"):
            add("number", ln(m.start()), value=m.group(1), context=" ".join(text.split("\n")[ln(m.start()) - 1].split())[:120])
    for pat, why in ((r"\beval\s*(?:\"|'|\$|q)", "string eval"), (r"\brequire\s+\$", "dynamic require"), (r"\bno\s+strict\s+['\"]?refs", "symbolic references"),
                     (r"(?m)^[ \t]*format\s+\w+\s*=", "format/write"), (r"\*\{", "glob assignment"), (r"&\$\w+|&\{", "dynamic sub call"), (r"\bsprintf\s*\(\s*\$", "computed sprintf format")):
        for m in re.finditer(pat, cm):
            partial.append(f"line {ln(m.start())}: {why} is not followed")
    return {"kind": "perl", "shebang": text.split("\n", 1)[0] if text.startswith("#!") else None, "facts": facts, "partial_reasons": partial[:30], "truncated": False, "lines": text.count("\n") + 1}


def _ps_params(block: str, base: int, text, add):
    for m in re.finditer(r"((?:\[[^\]]*(?:\([^)]*\))?[^\]]*\]\s*)*)\$(\w+)\s*(?:=\s*((?:'[^']*'|\"[^\"]*\"|[^,\n]+?)))?\s*(?:,|$|\n)", block):
        attrs = m.group(1)
        types = re.findall(r"\[([\w.\[\]]+)\]", re.sub(r"\[Parameter\([^)]*\)\]|\[ValidateSet\([^)]*\)\]", "", attrs))
        add("arg", line_of(text, base + m.start()), name="-" + m.group(2), type=types[-1] if types else None, mandatory=bool(re.search(r"(?i)mandatory\s*(=\s*\$true)?\s*[,)]", attrs)) or None,
            default=(m.group(3) or "").strip() or None, validate=re.findall(r"\[ValidateSet\(([^)]*)\)\]", attrs) or None)


def analyse_ps(text: str) -> dict:
    facts, seen, partial = [], set(), []

    def add(kind, ln, **kw):
        kw = {k: v for k, v in kw.items() if v is not None}
        k = (kind, ln, tuple(sorted((a, str(b)) for a, b in kw.items())))
        if k not in seen:
            seen.add(k)
            facts.append({"kind": kind, "line": ln, **({"builtin": False} if kind == "command" else {}), **kw})
    ln = lambda o: line_of(text, o)
    for m in re.finditer(r"(?s)<#(.*?)#>", text):
        add("comment_doc", ln(m.start()), text=" ".join(m.group(1).split())[:400])
    for m in re.finditer(r"@(['\"])\s*\n(.*?)\n\1@", text, re.S):          # here-strings
        add("heredoc", ln(m.start()), delimiter=m.group(1) + "@", interpolating=m.group(1) == '"', body_lines=m.group(2).count("\n") + 1, text=m.group(2)[:1500])
    _common(text, facts, add, "ps")
    code = re.sub(r"(?s)<#.*?#>", lambda m: re.sub(r"[^\n]", " ", m.group()), text)
    code = re.sub(r"(?m)(?<![\"'\w$])#[^\n]*", lambda m: " " * len(m.group()), code)
    for m in re.finditer(r"(?mi)^[ \t]*(?:function|filter)\s+([\w-]+)\s*(?:\(([^)]*)\))?\s*\{", code):
        add("sub", ln(m.start()), name=m.group(1), params=m.group(2))
    for m in re.finditer(r"(?i)\bparam\s*\(", code):
        e = balanced(code, m.end() - 1, 6000)
        if e < 0:
            partial.append(f"line {ln(m.start())}: param( block not closed")
            continue
        _ps_params(code[m.end():e - 1] + "\n", m.end(), text, add)
    for m in re.finditer(r"(?m)^[ \t]*\$(\w+)\s*(?:\+|-)?=\s*([^\n]*)", code):
        add("variable", ln(m.start()), name="$" + m.group(1), value=" ".join(m.group(2).split())[:200])
    for m in re.finditer(r"(?mi)^[ \t]*(?:\$\w+\s*=\s*)?&\s*(\"[^\"]+\"|'[^']+'|[^\s;|]+)([^\n;|]*)|\b(Start-Process|Invoke-Expression|iex|Invoke-Command|Invoke-Item|Start-Job)\b([^\n;|]*)", code):
        if m.group(1):
            add("command", ln(m.start()), via="&", name=m.group(1).strip("'\""), args=" ".join(m.group(2).split())[:300])
        else:
            n = m.group(3)
            add("command", ln(m.start()), via=n, name=n, args=" ".join(m.group(4).split())[:300])
            if n.lower() in ("invoke-expression", "iex"):
                partial.append(f"line {ln(m.start())}: Invoke-Expression builds code at run time; not followed")
    for m in re.finditer(r"(?mi)^[ \t]*(?:\$\w+\s*=\s*)?(?:cmd(?:\.exe)?\s+/c|psftp(?:\.exe)?|plink(?:\.exe)?|pscp(?:\.exe)?|sftp|ssh|ftp|curl|net\s+use)\b([^\n;|]*)", code):
        add("command", ln(m.start()), via="native", name=m.group().split()[0].strip("$= "), args=" ".join(m.group().split()[1:])[:300])
    wr = r"(Set-Content|Add-Content|Out-File|Export-Csv|Export-Clixml|New-Item|Remove-Item|Copy-Item|Move-Item|Rename-Item|Tee-Object)"
    rd = r"(Get-Content|Import-Csv|Import-Clixml|Test-Path|Get-ChildItem|Get-Item|Select-String|\[IO\.File\]::ReadAll\w+|\[System\.IO\.File\]::ReadAll\w+)"
    for rx, kind in ((wr, "write"), (rd, "read")):
        for m in re.finditer(r"(?i)\b" + rx + r"\b([^\n|;]*)", code):
            pm = re.search(r"(?i)-(?:Path|FilePath|LiteralPath|Destination)\s+(\"[^\"]*\"|'[^']*'|\(.*?\)|\S+)|^[ \t]*(\"[^\"]*\"|'[^']*'|\$\S+)", m.group(2))
            add(kind, ln(m.start()), path=((pm.group(1) or pm.group(2)) if pm else m.group(2).strip()[:100]).rstrip(")"), via=m.group(1))
    for m in re.finditer(r"(?<![>\d])>>?\s*(\"[^\"]+\"|'[^']+'|\$\w+|[\w.\\/:-]+)", code):
        if m.group(1).lower() not in ("$null", "&1"):
            add("write", ln(m.start()), path=m.group(1), via="redirect")
    for m in re.finditer(r"(?i)\b(Invoke-WebRequest|Invoke-RestMethod|Test-NetConnection|New-SFTPSession|New-WinSCPSession|Send-MailMessage|Get-WmiObject|Invoke-SqlCmd|Connect-\w+)\b([^\n|;]*)|New-Object\s+(?:System\.)?Net\.Sockets\.\w+\(?([^)\n]*)", code):
        add("net_call", ln(m.start()), name=(m.group(1) or "TcpClient"), args=" ".join((m.group(2) or m.group(3) or "").split())[:200])
    for m in re.finditer(r"(?i)\$env:(\w+)", code):
        add("env_var", ln(m.start()), name=m.group(1))
    for m in re.finditer(r"(?i)(-i?c?(?:not)?match|-i?c?replace|-i?c?split|-like|-notlike)\s+(\"(?:[^\"`]|`.)*\"|'(?:[^']|'')*')|\[regex\]::\w+\([^,]+,\s*('[^']*'|\"[^\"]*\")", code):
        add("regex", ln(m.start()), op=(m.group(1) or "[regex]").lower(), pattern=(m.group(2) or m.group(3)).strip("'\""), context=" ".join(text.split("\n")[ln(m.start()) - 1].split())[:160])
    for m in re.finditer(r"(?i)\bexit\b[ \t]*([^\s;}]*)|\bthrow\b|\$LASTEXITCODE|\$ErrorActionPreference\s*=\s*['\"]?\w+|\b(try|catch|finally)\b\s*\{|-ErrorAction\s+\w+", code):
        s = m.group()
        c = (m.group(1) or "").strip()
        add("exit", ln(m.start()), construct=s.split()[0].lower() if s.lower().startswith("exit") else s[:40], text=" ".join(text.split("\n")[ln(m.start()) - 1].split())[:200],
            **({"code": int(c)} if re.fullmatch(r"-?\d+", c) else {"code_expr": c} if s.lower().startswith("exit") and c else {}))
    cm = _mask_strings(code)
    for m in re.finditer(r"(?<![\w$.-])(\d+(?:\.\d+)?)(?![\w.])", cm):
        if m.group(1) not in ("0", "1"):
            add("number", ln(m.start()), value=m.group(1), context=" ".join(text.split("\n")[ln(m.start()) - 1].split())[:120])
    for m in re.finditer(r"(?i)\b(?:format-)?(?:\"[^\"]*\"|'[^']*')\s+-f\b", code):
        add("format", ln(m.start()), text=m.group().rsplit("-f", 1)[0].strip())
    for pat, why in ((r"(?i)-EncodedCommand|-enc\b", "encoded command"), (r"(?m)^[ \t]*\.\s+\$", "dot-sourced dynamic script"), (r"(?i)\bAdd-Type\b", "inline .NET code (Add-Type)"),
                     (r"(?i)\[scriptblock\]::Create", "dynamic scriptblock"), (r"(?i)\bInvoke-Expression\b|\biex\b", None)):
        for m in re.finditer(pat, cm):
            if why:
                partial.append(f"line {ln(m.start())}: {why} is not followed")
    return {"kind": "powershell", "shebang": None, "facts": facts, "partial_reasons": partial[:30], "truncated": False, "lines": text.count("\n") + 1}
