"""java.util.Properties.load() text format, implemented from the specification (Javadoc of Properties.load(Reader)).
Natural lines end with \\n, \\r or \\r\\n. Blank lines and lines whose first non-whitespace char is # or ! are comments (a comment line never continues).
A natural line ending in an ODD number of backslashes continues on the next line, whose leading whitespace is dropped (a '#'/'!' there is NOT a comment).
Key = chars up to the first unescaped '=', ':' or whitespace (space, tab, form feed); then optional whitespace, at most one '=' or ':', optional whitespace;
the rest is the value (trailing whitespace is kept). Escapes in key and value: \\t \\n \\r \\f \\uXXXX, and \\<other> = <other> (so '\\=', '\\:', '\\ ', '\\#', '\\\\').
parse_properties(text) -> (entries[(line, key, value)], issues[str]); issues are machine-readable reasons for partial results."""
from __future__ import annotations
import re

_WS = " \t\f"
_ESC = {"t": "\t", "n": "\n", "r": "\r", "f": "\f"}


def unescape(s, issues, ln, what="value"):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c != "\\":
            out.append(c)
            i += 1
            continue
        i += 1
        if i >= len(s):            # a lone trailing backslash at the very end of the logical line is dropped
            break
        e = s[i]
        i += 1
        if e == "u":
            h = s[i:i + 4]
            if re.fullmatch(r"[0-9a-fA-F]{4}", h):
                out.append(chr(int(h, 16)))
                i += 4
            else:                  # java.util.Properties throws IllegalArgumentException here: keep the text, say so
                issues.append(f"properties.malformed_unicode_escape: line {ln}, {what} contains \\u without 4 hex digits (java.util.Properties would reject the file)")
                out.append("\\u")
        else:
            out.append(_ESC.get(e, e))
    r = "".join(out)
    if re.search("[\ud800-\udfff]", r):         # \uD83D\uDE00 -> one code point
        try:
            r = r.encode("utf-16", "surrogatepass").decode("utf-16")
        except UnicodeError:
            issues.append(f"properties.lone_surrogate: line {ln} has an unpaired \\uD800-\\uDFFF escape")
            r = r.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    return r


def parse_properties(text):
    if text[:1] == "\ufeff":
        text = text[1:]
    ends_nl = text.endswith("\r\n")        # for the lone-backslash EOF quirk only
    lines = re.split(r"\r\n|\r|\n", text)
    if lines and lines[-1] == "":
        lines.pop()
    out, issues, i, n, keyless = [], [], 0, len(lines), 0
    while i < n:
        s = lines[i].lstrip(_WS)
        if not s or s[0] in "#!":
            i += 1
            continue
        start, buf = i + 1, s
        while len(buf) - len(buf.rstrip("\\")) & 1:        # odd number of trailing backslashes: continuation
            buf = buf[:-1]
            i += 1
            if i >= n:
                issues.append(f"properties.dangling_continuation: line {start} ends with a backslash at end of file")
                break
            if not buf:             # JDK quirk (verified against Properties.load): a lone backslash-newline accumulates nothing, so the next line starts afresh (a leading #/! is a comment)
                buf = None
                break
            buf += lines[i].lstrip(_WS)
        if not buf:
            if buf == "" and i >= n and not ends_nl and lines[-1].strip(_WS) == "\\":
                out.append((start, "", ""))          # JDK quirk: a lone backslash as the very last char of the file (no newline) loads an empty key
            continue
        i += 1
        k = 0
        while k < len(buf) and buf[k] not in "=: \t\f":
            k += 2 if buf[k] == "\\" else 1
        k = min(k, len(buf))
        rest = buf[k:].lstrip(_WS)
        if rest[:1] in ("=", ":") and rest:
            rest = rest[1:].lstrip(_WS)
        elif not rest:
            keyless += 1
        out.append((start, unescape(buf[:k], issues, start, "key"), unescape(rest, issues, start)))
    if out and keyless > 3 and keyless * 2 > len(out):
        issues.append(f"properties.mostly_keyless: {keyless} of {len(out)} entries have no '='/':'/space separator: the file may not be a properties file")
    return out, issues[:20]
