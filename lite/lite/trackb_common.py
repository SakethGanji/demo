"""Track B shared helpers: bounded text reading, comment/string blanking, secret masking, evidence wrapper. Static text analysis only; nothing is executed."""
from __future__ import annotations
import re
from pathlib import Path
from .common import ToolError, make_evidence
from . import textdecode
from .textdecode import decode_text

MAX_READ = 4 << 20          # bytes parsed per file; larger files are truncated and the result is marked partial
MAX_FILES = 3000
ENGINE = {"name": "lite-trackb", "version": "1"}
from .masking import MASK, clearly_not_secret, key_secret, mask_text, mask_kv, with_masked   # noqa: F401  (one shared masking module)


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
    if not raw.startswith((b"\xff\xfe", b"\xfe\xff", b"\x00\x00\xfe\xff")) and not textdecode.xml_prolog(raw[:900])[1]:
        runs = textdecode.non_printable_runs(raw)
        if raw and (sum(n for _, n in runs) > len(raw) * 0.3 or sum(n for _, n in runs) > len(raw) * 0.1 and len(runs) > 50 or len(raw) < 64 and runs and runs[0][1] > 4 or runs and sum(b > 127 for b in raw[:4096]) > len(raw[:4096]) * 0.3):
            return None, [f"{p.name}: binary, not parsed as text"]
        if runs:        # text with stretches of junk bytes: read the text, report where the junk was (offsets), never ignore it silently
            textdecode.np_log(p.name, runs)
            b = bytearray(raw)
            for o, n in [r for r in runs if r[1] >= 4]:
                b[o:o + n] = (b"\n" if n >= 8 else b" ") * n
            raw = bytes(b)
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


def evidence(tool, path, params, summary, items, limitations=(), partial=False, unknown=(), budget=8192, partial_reasons=(), data_extra=None):
    p = Path(path)
    dec, dlim, dreasons = textdecode.summarize(textdecode.take_log())
    npd, npr = {}, []
    for nm, runs in textdecode.take_np():
        d_, r_ = textdecode.np_summary(runs)
        npd[nm] = d_
        npr.append(f"{nm}: {r_}")
    partial_reasons = [*partial_reasons, *dreasons, *npr]
    limitations = [*limitations, *dlim]
    lim = ["static text analysis only; nothing executed", "regex/heuristic extraction beyond what the parser library handles: see partial/unknown",
           *limitations]
    if not params.get("reveal"):
        lim.append("secret-like values masked (pass reveal=true to show)")
    partial = partial or any("truncated to first" in str(l) for l in limitations)
    return make_evidence(tool, engine=ENGINE, input_path=p if p.is_file() else None, command=["parse text"],
                         params={**params, "path": str(path)}, summary=summary, items=items, limitations=lim, partial=partial,
                         unknown=unknown, budget=int(budget), partial_reasons=partial_reasons, data=with_masked({**(dec or {}), **(data_extra or {}), **({"non_printable_ranges": npd} if npd else {})} or None))
