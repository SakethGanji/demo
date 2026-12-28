"""Brace-aware outline of decompiled C#/Java source, plus semantic member-level diff.
The scanner is heuristic (no real parser); it is tuned for ilspycmd and Vineflower/CFR output."""
from __future__ import annotations
import difflib, re

TYPE_KW = re.compile(r"\b(class|struct|interface|enum|record|namespace)\b\s+([\w.]+)")
TYPE_KW_KT = re.compile(r"\b(class|struct|interface|enum|record|namespace|object)\b\s+([\w.]+)")   # Kotlin: `object` / `companion object`
LOCAL_RE = re.compile(r"\b(num\d*|text\d*|flag\d*|array\d*|obj\d*|var\d+|local\d+|enumerator\d*|item\d*)\b")


def _mask(t: str) -> str:
    """Blank out comments and string/char literal contents (same length, newlines kept)."""
    out, i, n = [], 0, len(t)
    while i < n:
        c = t[i]
        two = t[i:i + 2]
        if two == "//":
            j = t.find("\n", i); j = n if j < 0 else j
            out.append(" " * (j - i)); i = j
        elif two == "/*":
            j = t.find("*/", i + 2); j = n if j < 0 else j + 2
            out.append(re.sub(r"[^\n]", " ", t[i:j])); i = j
        elif c in "\"'":
            verbatim = c == '"' and i > 0 and t[i - 1] == "@"
            j = i + 1
            while j < n:
                if t[j] == "\\" and not verbatim:
                    j += 2; continue
                if t[j] == c:
                    if verbatim and t[j + 1:j + 2] == '"':
                        j += 2; continue
                    break
                if t[j] == "\n" and not verbatim:
                    break
                j += 1
            out.append(c + re.sub(r"[^\n]", " ", t[i + 1:j]) + (c if j < n and t[j] == c else ""))
            i = j + 1
        else:
            out.append(c); i += 1
    return "".join(out)


def _strip_attrs(h: str) -> str:
    h = h.strip()
    while True:     # leading [C# attrs] and @Java annotations, whose (...) may nest and may contain { } array values
        m = re.match(r"(\[[^\]]*\]|@[\w.]+)\s*", h)
        if not m:
            break
        j = m.end()
        if m.group(1).startswith("@") and h[j:j + 1] == "(":
            d = 0
            for k in range(j, len(h)):
                d += (h[k] == "(") - (h[k] == ")")
                if d == 0:
                    j = k + 1
                    break
            else:
                j = len(h)
        h = h[j:].lstrip()
    return re.sub(r"\s+", " ", h).strip()


def outline(text: str, kotlin: bool = False) -> list[dict]:
    """Return members: {type, kind, name, key, header, start, end (1-based lines), text}."""
    m = _mask(text)
    line_of = lambda pos: text.count("\n", 0, pos) + 1
    members, stack, last, prefix, init = [], [], 0, "", 0
    if kotlin:      # Kotlin has no ';' after `package x.y`
        pm = re.search(r"(?m)^[ \t]*package[ \t]+([\w.]+)", m)
        prefix = pm.group(1) if pm else ""
    skips = {}
    if kotlin:      # `package x` / `import y` have no ';': without this the first declaration's header swallows them (and that member is mis-named after its first annotation)
        for sm in re.finditer(r"(?m)^[ \t]*(?:package|import)[ \t]+[\w.`*]+(?:[ \t]+as[ \t]+\w+)?[ \t]*$", m):
            skips[sm.start()] = sm.end()
    # stack entries: [kind('type'|'other'), name, header_start_pos, open_pos, header]
    i, n = 0, len(m)
    while i < n:
        c = m[i]
        if kotlin and not stack and not init:
            j = m.rfind("\n", 0, i) + 1
            if j in skips and i == j + len(m[j:skips[j]]) - len(m[j:skips[j]].lstrip()) and (not m[last:j].strip() or m[last:j].lstrip().startswith("@file")):
                i = last = skips[j]
                continue
        if c in "{};":
            hdr_raw = text[last:i]
            hdr = _strip_attrs("\n".join(l for l in hdr_raw.splitlines() if not l.strip().startswith("#")))
            hdr_mask = _strip_attrs(m[last:i])
            parent_is_type = not stack or stack[-1][0] == "type"
            if c == "{":
                is_init = bool(re.search(r"(?<![=!<>])=(?![=>])", hdr_mask)) or (init > 0) or m[last:i].count("(") > m[last:i].count(")")
                if init or is_init:
                    init += 1
                    stack.append(["other", "", last, i, hdr]); i += 1
                    continue
                tm = (TYPE_KW_KT if kotlin else TYPE_KW).search(hdr_mask) if parent_is_type else None
                if kotlin and parent_is_type and not tm and (cm := re.search(r"\bcompanion\s+object\b(?:\s+([A-Za-z_]\w*))?", hdr_mask)):
                    tm = _Fake(cm.group(0), "object", cm.group(1) or "Companion")
                kind = "type" if tm and not re.search(r"\(", hdr_mask.split(tm.group(0))[0]) else "other"
                stack.append([kind, tm.group(2) if tm else "", last, i, hdr, tm.group(1) if tm else ""])
                last = i + 1
            elif c == "}":
                if not stack:
                    i += 1; last = i; continue
                ent = stack.pop()
                if init:
                    init -= 1
                    i += 1
                    continue
                parent_is_type_now = not stack or stack[-1][0] == "type"
                if ent[0] == "type":
                    if ent[5] == "enum":
                        members.append(_mk(text, ent, i + 1, "enum", _tname(stack, prefix, ent[1]), line_of, ent[1], hdr_override=ent[4]))
                elif parent_is_type_now and ent[4]:
                    members.append(_mk(text, ent, i + 1, "block", _tname(stack, prefix, ""), line_of))
                last = i + 1
            else:  # ';'
                if init == 0 and hdr_mask:
                    if re.match(r"(namespace|package)\s+[\w.]+$", hdr_mask) and not stack:
                        prefix = hdr_mask.split()[1]
                    elif (not stack or stack[-1][0] == "type") and stack and not hdr_mask.startswith(("using ", "import ")):
                        ent = ["decl", "", last + len(hdr_raw) - len(hdr_raw.lstrip()), last, hdr]
                        members.append(_mk(text, ent, i + 1, "decl", _tname(stack, prefix, ""), line_of))
                last = i + 1
        i += 1
    return [mm for mm in members if mm["name"]]


class _Fake:
    """stand-in for a regex match: (whole text, keyword, name)"""
    def __init__(self, *g):
        self.g = g

    def group(self, n=0):
        return self.g[n]


def _tname(stack, prefix, extra):
    parts = [e[1] for e in stack if e[0] == "type" and e[5] != "namespace"]
    ns = [e[1] for e in stack if e[0] == "type" and e[5] == "namespace"]
    full = ".".join(([prefix] if prefix else []) + ns + parts + ([extra] if extra else []))
    return full


def _mk(text, ent, end_pos, kind, tname, line_of, name=None, hdr_override=None):
    start = ent[2]
    while start < len(text) and text[start] in " \t\r\n":
        start += 1
    body = text[start:end_pos]
    hdr = _strip_attrs(hdr_override or ent[4])
    pre = hdr.split("=")[0].split("(")[0]
    if kind == "enum":
        nm, k = name, "enum"
        key = f"{tname}::enum"
    else:
        mm = re.search(r"([\w$]+)\s*(?:<[^>()]*>)?\s*\(", hdr) if "(" in hdr.split("=")[0] else None
        if mm:
            nm, k = mm.group(1), "method"
            pm = re.search(r"\((.*?)\)", hdr, re.S)
            params = re.sub(r"\s+", " ", pm.group(1)).strip() if pm else ""
            key = f"{tname}::{nm}({params})"
        else:
            words = re.findall(r"[\w$]+", pre)
            nm = words[-1] if words else ""
            k = "field" if kind == "decl" else "property"
            key = f"{tname}::{nm}"
    return {"type": tname, "kind": k, "name": nm, "key": key, "header": hdr[:200], "start": line_of(start),
            "end": line_of(end_pos - 1), "text": body}


# ------------------------------------------------------------------ semantic diff
TOK = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|\d[\w.]*|[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*|&&|\|\||[<>!=]=|=>|->|\S')
CMP = {"<", ">", "<=", ">=", "==", "!=", "&&", "||", "!"}


def _toks(text):
    mp, out = {}, []
    for ln, line in enumerate(text.splitlines(), 1):
        for t in TOK.findall(line):
            if LOCAL_RE.fullmatch(t):  # decompiler-invented local names: canonicalise by first appearance
                t_n = mp.setdefault(t, f"v{len(mp)}")
            else:
                t_n = t
            out.append((t_n, t, ln, line.strip()))
    return out


def what_changed(old: str, new: str, cap: int = 40) -> list[dict]:
    a, b = _toks(old), _toks(new)
    sm = difflib.SequenceMatcher(None, [x[0] for x in a], [x[0] for x in b], autojunk=False)
    res = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        o, nw = [x[1] for x in a[i1:i2]], [x[1] for x in b[j1:j2]]
        ctx = (b[j1][3] if j1 < len(b) else a[i1][3] if i1 < len(a) else "")[:200]
        isnum = lambda t: re.fullmatch(r"\d[\w.]*", t) is not None
        isstr = lambda t: t[:1] in "\"'"
        if len(o) == 1 and len(nw) == 1 and isnum(o[0]) and isnum(nw[0]):
            kind = "constant"
        elif o and nw and all(isstr(x) for x in o + nw):
            kind = "constant" if all(isnum(x[1:-1]) for x in o + nw) else "string"   # BigDecimal("0.0275") is a number
        elif any(t in CMP for t in o + nw):
            kind = "condition"
        elif op == "replace" and len(o) == len(nw) == 1 and re.fullmatch(r"[\w$.]+", o[0]) and re.fullmatch(r"[\w$.]+", nw[0]):
            kind = "identifier"
        elif op == "insert":
            kind = "added_code"
        elif op == "delete":
            kind = "removed_code"
        else:
            kind = "code"
        if kind == "constant" and o[0][:1] in "\"'":
            o, nw = [x[1:-1] for x in o], [x[1:-1] for x in nw]
        res.append({"kind": kind, "old": " ".join(o)[:160] or None, "new": " ".join(nw)[:160] or None, "context": ctx})
    return res[:cap]


def _ndiff(old: str, new: str, name: str) -> str:
    return "".join(difflib.unified_diff(old.splitlines(1), new.splitlines(1), f"a/{name}", f"b/{name}", n=2)).rstrip()


def _canon(t: str) -> str:
    return " ".join(x[0] for x in _toks(t))


def diff_outlines(old: dict[str, list], new: dict[str, list]) -> dict:
    """old/new: {file_label: outline list}. Members are matched by (type, name, params)."""
    om = {m["key"]: m for ms in old.values() for m in ms}
    nm = {m["key"]: m for ms in new.values() for m in ms}
    changes, same = [], 0
    for k in sorted(om.keys() & nm.keys()):
        if _canon(om[k]["text"]) == _canon(nm[k]["text"]):
            same += 1
        else:
            changes.append({"member": k, "status": "changed", "what": what_changed(om[k]["text"], nm[k]["text"]),
                            "diff": _ndiff(om[k]["text"], nm[k]["text"], k)})
    gone, new_only = [k for k in om if k not in nm], [k for k in nm if k not in om]
    for k in list(gone):  # same type+name, different parameter list => signature change
        cand = [x for x in new_only if x.split("(")[0] == k.split("(")[0]]
        if len(cand) == 1 and sum(1 for g in gone if g.split("(")[0] == k.split("(")[0]) == 1:
            changes.append({"member": k, "status": "signature_changed", "new_member": cand[0],
                            "what": what_changed(om[k]["text"], nm[cand[0]]["text"]),
                            "diff": _ndiff(om[k]["text"], nm[cand[0]]["text"], k)})
            gone.remove(k); new_only.remove(cand[0])
    changes += [{"member": k, "status": "removed", "diff": _ndiff(om[k]["text"], "", k)} for k in gone]
    changes += [{"member": k, "status": "added", "diff": _ndiff("", nm[k]["text"], k)} for k in new_only]
    return {"changes": changes, "unchanged_members": same, "members_old": len(om), "members_new": len(nm)}
