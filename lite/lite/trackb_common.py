"""Track B shared helpers: bounded text reading, comment/string blanking, secret masking, evidence wrapper. Static text analysis only; nothing is executed."""
from __future__ import annotations
import re
from .xmlsafe import is_secret_key
from pathlib import Path
from .common import ToolError, make_evidence
from . import textdecode
from .textdecode import decode_text

MAX_READ = 4 << 20          # bytes parsed per file; larger files are truncated and the result is marked partial
MAX_FILES = 3000
ENGINE = {"name": "lite-trackb", "version": "1"}
MASK = "****"
SECRET_KEY = re.compile(r"(pass(word|wd|phrase)?|pwd|secret|token|api[_-]?key|apikey|private[_-]?key|credential|auth(orization)?(?![a-z])|access[_-]?key|sas[_-]?(token|key|url))", re.I)
_CS_SECRET = re.compile(r"((?:password|pwd|passwd|secret|token|api[_-]?key|access[_-]?key)\s*=\s*)([^;'\"\s&]+)", re.I)
_URL_USER = re.compile(r"(\b[a-z][a-z0-9+.-]*://[^\s/:@'\"]+:)([^\s/@'\"]+)(@)", re.I)
_SLASH_AT = re.compile(r"(\b\w+/)([^\s/@'\"]{3,})(@[\w.:/${}-]+)")      # sqlplus user/pass@db
_FLAG_PW = re.compile(r"((?:^|\s)(?:-p|--password|-P|/p)[ =]?)(\S{3,})")


_FLAG_WORD = re.compile(r"-p[a-z][a-z0-9]*(?:[:=\-][\w./:=\-]*)?")     # -processorpath, -proc:none, -prefix=/x, -print0 : option syntax, not a password argument
_FLAG_VOCAB = {"print", "print0", "pipe", "pedantic", "pthread", "prune", "parallel", "preserve", "prefix", "profile", "proc", "processor", "processorpath", "parameters", "path", "port",
               "package", "plugin", "pkg", "pretty", "progress", "project", "properties", "props", "proxy", "perm", "parents", "pid", "pass-through", "proc:none", "preview", "paths"}


def _flag_word(tok: str) -> bool:
    """True when a glued `-pXXX` token is option syntax: a known option word, or lowercase option words with a :/=/- suboption or value (a password is not written that way)."""
    m = _FLAG_WORD.fullmatch(tok)
    if not m:
        return False
    w = tok[1:]
    return w.split("=")[0].split(":")[0] in _FLAG_VOCAB or w[1:].split(":")[0].split("=")[0] in _FLAG_VOCAB or bool(re.search(r"[:=]", tok)) or (len(w) > 4 and tok.count("-") > 1)


def clearly_not_secret(value: str) -> bool:
    """Boolean, option flag, or filesystem path: a key named like a secret can still hold these (`password.file=/etc/x`, `token.required=true`). Numbers are NOT exempt (a PIN is a number)."""
    v = value.strip()
    return bool(re.fullmatch(r"(?i)true|false|yes|no|on|off", v) or re.fullmatch(r"--?[A-Za-z][\w-]*", v) or re.fullmatch(r"(?:/|~/|\./|\.\./|[A-Za-z]:\\)[\w./\\${}-]*", v) and len(v) > 2)


def mask_text(s: str, reveal: bool = False) -> str:
    if reveal or not s:
        return s
    s = _CS_SECRET.sub(lambda m: m.group(1) + MASK, s)
    s = _URL_USER.sub(lambda m: m.group(1) + MASK + m.group(3), s)
    s = _SLASH_AT.sub(lambda m: m.group(1) + MASK + m.group(3), s)
    net = re.search(r"\b(sftp|scp|ssh|nc|ncat|telnet|rsync)\b", s) is not None
    def flag(m):
        v = m.group(2).strip("\"'")
        if m.group(1).strip() == "-p" and not m.group(1).endswith((" ", "=")) and _flag_word("-p" + v):
            return m.group(0)       # glued -pXXX that is option syntax (javac -processorpath, -proc:none)
        if m.group(1).endswith(" ") and (v.startswith("-") or clearly_not_secret(v)):
            return m.group(0)       # `-p -implicit`, `-p /path`: the next token is another flag or a path
        ref = re.fullmatch(r"\$\{?(\w+)\}?", v)
        if (net and m.group(1).strip().upper() == "-P" and (v.isdigit() or ref and re.search(r"(?i)port", ref.group(1)))) or (ref and not is_secret_key(ref.group(1)) and not re.search(r"(?i)(pw|pass|pwd)$", ref.group(1))):
            return m.group(0)       # a port, or a reference to a variable that is not named like a secret
        return m.group(1) + MASK
    return _FLAG_PW.sub(flag, s)


def mask_kv(key: str, value, reveal: bool = False):
    if reveal or not isinstance(value, str):
        return value
    return MASK if SECRET_KEY.search(key or "") and value and not clearly_not_secret(value) else mask_text(value)


def read_text(path, limit=MAX_READ):
    """-> (text|None, notes). None for binary files. Handles UTF-8/UTF-16 BOM, CRLF is kept (line numbers stay right)."""
    p = Path(path)
    try:
        with open(p, "rb") as f:
            raw = f.read(limit + 1)
    except OSError as e:
        raise ToolError("unreadable", f"{p}: {e}")
    notes = []
    if len(raw) > limit:
        raw = raw[:limit]
        notes.append(f"{p.name}: truncated to first {limit >> 20} MB")
    if not raw.startswith((b"\xff\xfe", b"\xfe\xff", b"\x00\x00\xfe\xff")) and (b"\x00" in raw[:4096] or (raw and sum(b < 9 or 13 < b < 32 for b in raw[:4096]) > len(raw[:4096]) * 0.1)):
        return None, [f"{p.name}: binary, not parsed as text"]
    txt, info = decode_text(raw, p.name, truncated=len(notes) > 0)
    textdecode.log(p.name, info)
    return txt, notes


def files_under(path, exts=None, names=None):
    """Single file -> [file]; directory -> sorted files (symlinks not followed), capped."""
    p = Path(path)
    if not p.exists():
        raise ToolError("not_found", f"no such path: {path}")
    if p.is_file():
        return [p], []
    out, notes = [], []
    for f in sorted(p.rglob("*")):
        if f.is_symlink() or not f.is_file():
            continue
        if exts is not None and f.suffix.lower() not in exts and not (names and f.name.lower() in names):
            continue
        out.append(f)
        if len(out) >= MAX_FILES:
            notes.append(f"directory listing capped at {MAX_FILES} files")
            break
    return out, notes


def rel(f, root):
    r = Path(root)
    try:
        return str(Path(f).relative_to(r if r.is_dir() else r.parent))
    except ValueError:
        return str(f)


_BLANK = {}


def blank(text: str, comments=True, strings=False, line_comment="--", hash_comments=None):
    """Same length and line structure; comments (and optionally string-literal contents) replaced by spaces. Linear regex pass.
    hash_comments: None | "spaced" (a '#' at line start or followed by a blank is a comment) | "all" (MySQL: every '#' outside a string runs to end of line)."""
    key = (comments, strings, line_comment, hash_comments)
    if key not in _BLANK:
        alts = []
        if comments:
            alts += [r"(?P<c>/\*.*?(?:\*/|\Z))", r"(?P<l>" + re.escape(line_comment) + r"[^\n]*)"]
            if hash_comments:    # before the string alternative: a quote inside a '#' comment must not open a literal
                alts.append(r"(?P<l2>#[^\n]*)" if hash_comments == "all" else r"(?P<l2>(?:(?<=\n)|(?<=^)|(?<=[ \t]))#(?=[ \t\n]|\Z|[^\w@#])[^\n]*)")
        alts.append(r"(?P<s>'(?:[^']|'')*(?:'|\Z))")
        _BLANK[key] = re.compile("|".join(alts), re.S)
    sp = lambda t: re.sub(r"[^\n]", " ", t)

    def rep(m):
        if m.lastgroup == "s":
            return sp(m.group()) if strings else m.group()
        return sp(m.group())
    return _BLANK[key].sub(rep, text)


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def balanced(text: str, start: int, limit=4000):
    """text[start]=='(' -> index after the matching ')' (iterative, bounded), or -1."""
    depth = 0
    for i in range(start, min(len(text), start + limit)):
        c = text[i]
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i + 1
    return -1


def split_top(s: str, sep=","):
    """Split on sep at paren depth 0, ignoring quotes."""
    parts, depth, q, cur = [], 0, False, []
    for c in s:
        if c == "'":
            q = not q
        elif not q:
            depth += c == "("
            depth -= c == ")"
            if c == sep and depth <= 0:
                parts.append("".join(cur))
                cur = []
                continue
        cur.append(c)
    parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()]


def evidence(tool, path, params, summary, items, limitations=(), partial=False, unknown=(), budget=8192, partial_reasons=()):
    p = Path(path)
    dec, dlim, dreasons = textdecode.summarize(textdecode.take_log())
    partial_reasons = [*partial_reasons, *dreasons]
    limitations = [*limitations, *dlim]
    lim = ["static text analysis only; nothing executed", "regex/heuristic extraction beyond what the parser library handles: see partial/unknown",
           *limitations]
    if not params.get("reveal"):
        lim.append("secret-like values masked (pass reveal=true to show)")
    partial = partial or any("truncated to first" in str(l) for l in limitations)
    return make_evidence(tool, engine=ENGINE, input_path=p if p.is_file() else None, command=["parse text"],
                         params={**params, "path": str(path)}, summary=summary, items=items, limitations=lim, partial=partial,
                         unknown=unknown, budget=int(budget), partial_reasons=partial_reasons, data=dec)
