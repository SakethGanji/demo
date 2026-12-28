"""Track B SQL: procedural control flow (PL/SQL and T-SQL) for sql_rules/sql_outline, and sql_seed (INSERT row data from seed scripts). Static regex scans over
comment-blanked text (strings kept); nothing is executed."""
from __future__ import annotations
import bisect, re
from .trackb_common import balanced, blank, evidence, mask_kv, mask_text, read_text, rel, split_top

FLOW_KINDS = ("flow_if", "flow_elsif", "flow_else", "flow_for", "flow_cursor_for", "flow_while", "flow_loop", "flow_exit_when", "handler", "raise", "assign", "insert_returning", "pragma", "lock", "try_catch")
_LIT = r"(?:-?\d+(?:\.\d+)?|'(?:[^']|'')*'|NULL|TRUE|FALSE|SYSDATE|SYSTIMESTAMP|GETDATE\(\)|CURRENT_DATE|N'(?:[^']|'')*')"
_X = lambda s: " ".join(s.split())


def extract_flow(text, nc, lo, hi, obj, f, kinds, starts):
    ln = lambda off: bisect.bisect_right(starts, off)
    out = []
    seg = nc[lo:hi]
    low = seg.lower()
    has = lambda *ks: any(k in low for k in ks)

    def add(kind, off, end, **kw):
        if kinds and kind not in kinds:
            return
        out.append({"file": f, "line": ln(off), "object": obj, "kind": kind, "expr": _X(text[off:min(end, off + 300)]), **kw, "statement": _X(text[off:min(end, off + 600)])})

    def semi(off):
        i = nc.find(";", off, hi)
        return hi if i < 0 else i + 1
    for m in (re.finditer(r"(?<!END\s)\b(IF|ELSIF|ELSEIF)\b(?!\s*;)", seg, re.I) if has("if") else ()):
        s = lo + m.start()
        if re.match(r"IF\s+(NOT\s+)?EXISTS\b", nc[s:s + 20], re.I) and not re.match(r"IF\s+(NOT\s+)?EXISTS\s*\(", nc[s:s + 40], re.I):
            continue
        t = re.compile(r"\bTHEN\b", re.I).search(nc, s, min(hi, s + 800))
        stop = nc.find(";", s, hi)
        eol = nc.find("\n", s, hi)
        if t and (stop < 0 or t.start() < stop):
            cond, e = text[lo + m.end():t.start()], t.end()
        else:
            cond, e = text[lo + m.end():eol if eol > 0 else hi], eol if eol > 0 else hi
        add("flow_if" if m.group(1).upper() == "IF" else "flow_elsif", s, e, condition=_X(cond)[:300], style="then" if t and (stop < 0 or t.start() < stop) else "tsql")
    for m in (re.finditer(r"^[ \t]*ELSE\b(?!\s+IF\b)", seg, re.I | re.M) if has("else") else ()):
        add("flow_else", lo + m.start(), lo + m.end() + 60)
    for m in (re.finditer(r"\bFOR\s+(\w+)\s+IN\s+(REVERSE\s+)?(.{1,1500}?)\s+LOOP\b", seg, re.I | re.S) if has("loop") else ()):
        if len(m.group(3)) > 1500:
            continue
        rng = m.group(3)
        s = lo + m.start()
        if ".." in rng:
            add("flow_for", s, lo + m.end(), var=m.group(1), range=_X(rng), reverse=bool(m.group(2)))
        else:
            add("flow_cursor_for", s, lo + m.end(), var=m.group(1), cursor=_X(rng)[:500], inline_query=rng.lstrip().startswith("("))
    for m in (re.finditer(r"\bWHILE\s+([^\n]{1,400}?)(?:\s+LOOP\b|\r?\n|\bBEGIN\b)", seg, re.I | re.S) if has("while") else ()):
        add("flow_while", lo + m.start(), lo + m.end(), condition=_X(m.group(1))[:300])
    for m in (re.finditer(r"^[ \t]*LOOP\b", seg, re.I | re.M) if has("loop") else ()):
        add("flow_loop", lo + m.start(), lo + m.end() + 40)
    for m in (re.finditer(r"\bEXIT\s+WHEN\s+([^;]+);", seg, re.I) if has("exit") else ()):
        add("flow_exit_when", lo + m.start(), lo + m.end(), condition=_X(m.group(1)))
    for m in (re.finditer(r"\bSELECT\b[^;]{0,3000}?\bFOR\s+UPDATE\b([^;]{0,100})", seg, re.I | re.S) if has("for update") else ()):
        add("lock", lo + m.start(), lo + m.end(), clause="FOR UPDATE" + _X(m.group(1))[:60])
    for m in (re.finditer(r"\bBEGIN\s+(TRY|CATCH)\b", seg, re.I) if has("try", "catch") else ()):
        add("try_catch", lo + m.start(), lo + m.end(), block=m.group(1).upper())
    for m in (re.finditer(r"\bPRAGMA\s+(AUTONOMOUS_TRANSACTION|EXCEPTION_INIT|SERIALLY_REUSABLE|RESTRICT_REFERENCES)\s*(?:\(([^)]*)\))?", seg, re.I) if has("pragma") else ()):
        a = [x.strip() for x in (m.group(2) or "").split(",")]
        add("pragma", lo + m.start(), lo + m.end(), pragma=m.group(1).upper(), **({"exception": a[0], "code": int(a[1])} if m.group(1).upper() == "EXCEPTION_INIT" and len(a) > 1 and re.fullmatch(r"-?\d+", a[1]) else {}))
    # exception handlers: WHEN <names> THEN after an EXCEPTION keyword, until the block's END
    for em in (re.finditer(r"\bEXCEPTION\s+(?=WHEN\b)", seg, re.I) if has("exception") else ()):
        s = lo + em.end()
        endm = re.compile(r"\bEND\s*(?!IF\b|LOOP\b|CASE\b)\w*\s*;", re.I).search(nc, s, hi)
        e = endm.start() if endm else hi
        hs = list(re.finditer(r"\bWHEN\s+([A-Za-z_][\w.]*(?:\s+OR\s+[A-Za-z_][\w.]*)*)\s+THEN\b", nc[s:e], re.I))
        for i, h in enumerate(hs):
            body_end = s + (hs[i + 1].start() if i + 1 < len(hs) else e - s)
            body = text[s + h.end():body_end]
            raised = re.findall(r"RAISE_APPLICATION_ERROR\s*\(\s*(-?\d+)", body, re.I)
            add("handler", s + h.start(), body_end, when=_X(h.group(1)), action=_X(body)[:400], reraises=bool(re.search(r"\bRAISE\s*;", body, re.I)) or None,
                raises_codes=raised or None, returns=bool(re.search(r"\bRETURN\b", body, re.I)) or None)
    for m in (re.finditer(r"\bRAISE_APPLICATION_ERROR\s*\(", seg, re.I) if has("raise_application_error") else ()):
        k = lo + m.end() - 1
        e = balanced(nc, k)
        a = split_top(text[k + 1:e - 1]) if e > 0 else []
        add("raise", lo + m.start(), e if e > 0 else k + 200, func="RAISE_APPLICATION_ERROR", code=a[0] if a else None, message=_X(a[1])[:300] if len(a) > 1 else None)
    for m in (re.finditer(r"\bRAISE\s+(\w+)\s*;|(?<![\w_])RAISE\s*;|\bTHROW\b\s*(\d+)?\s*,?\s*([^;]{0,200})|\bRAISERROR\s*\(", seg, re.I) if has("raise", "throw") else ()):
        if m.group(0).upper().startswith("RAISERROR"):
            k = lo + m.end() - 1
            e = balanced(nc, k)
            a = split_top(text[k + 1:e - 1]) if e > 0 else []
            add("raise", lo + m.start(), e if e > 0 else k + 200, func="RAISERROR", message=_X(a[0])[:300] if a else None, severity=a[1] if len(a) > 1 else None, state=a[2] if len(a) > 2 else None)
        elif m.group(0).upper().startswith("THROW"):
            add("raise", lo + m.start(), lo + m.end(), func="THROW", code=m.group(2), message=_X(m.group(3) or "")[:200] or None)
        else:
            add("raise", lo + m.start(), lo + m.end(), func="RAISE", exception=m.group(1) or "(re-raise current)")
    for m in (re.finditer(r"(?<![\w.@:])([A-Za-z_][\w.]*)\s*:=\s*(" + _LIT + r")\s*;|\b(SET)\s+(@\w+)\s*=\s*(" + _LIT + r")\s*(?:;|$)", seg, re.I | re.M) if has(":=", "set @") else ()):
        var, val = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(5))
        decl = None
        if re.fullmatch(r"(?i)NUMBER|VARCHAR2?|CHAR|INTEGER|PLS_INTEGER|BINARY_INTEGER|DATE|BOOLEAN|NUMERIC|DECIMAL|TIMESTAMP|LONG|FLOAT|INT|NVARCHAR2?", var):
            pre = re.search(r"([A-Za-z_]\w*)\s+(?:CONSTANT\s+)?$", nc[max(lo, lo + m.start() - 80):lo + m.start()])
            if pre:
                var, decl = pre.group(1), True
        add("assign", lo + m.start(), lo + m.end(), var=var, value=mask_kv(var, val), declaration=decl)
    for m in (re.finditer(r"\b(INSERT\s+INTO|UPDATE|DELETE\s+FROM|MERGE\s+INTO)\s+([\w.\[\]\"#@$]+)", seg, re.I) if has("returning", "output") else ()):
        s = lo + m.start()
        e = semi(s)
        seg = nc[s:e]
        r = re.search(r"\bRETURNING\s+(.+?)\s+INTO\s+([^;]+)", seg, re.I | re.S)
        o = re.search(r"\bOUTPUT\s+(.+?)(?:\s+INTO\s+([^\s;]+))?(?=\s+VALUES\b|\s+SELECT\b|\s+WHERE\b|;|$)", seg, re.I | re.S) if not r else None
        if r or o:
            add("insert_returning", s, e, operation=m.group(1).split()[0].upper(), table=m.group(2), returning=_X((r or o).group(1)), into=_X(r.group(2)) if r else (o.group(2) or None))
    return out


# ------------------------------------------------------------------ seed data
def _insert_stmts(nc, text):
    """(offset, end) of every INSERT statement; quotes and parentheses respected (a ';' inside a string does not end it)."""
    for m in re.finditer(r"\bINSERT\s+(?:ALL\s+|OVERWRITE\s+|IGNORE\s+)?(?:INTO\b|\()", nc, re.I):
        i, q, d, n = m.start(), False, 0, len(nc)
        while i < n:
            c = nc[i]
            if c == "'":
                q = not q
            elif not q:
                if c == "(":
                    d += 1
                elif c == ")":
                    d -= 1
                elif c == ";" and d <= 0:
                    break
            i += 1
        yield m.start(), min(i + 1, n)


def _lit(v):
    v = v.strip()
    if re.fullmatch(r"'(?:[^']|'')*'", v):
        return v[1:-1].replace("''", "'")
    if re.fullmatch(r"-?\d+(?:\.\d+)?", v):
        return float(v) if "." in v else int(v)
    if v.upper() == "NULL":
        return None
    m = re.fullmatch(r"(?i)(?:TO_DATE|TO_TIMESTAMP|DATE)\s*\(?\s*'([^']+)'\s*(?:,\s*'[^']*')?\s*\)?", v)
    return {"expr": v, "date": m.group(1)} if m else {"expr": v}


def sql_seed(path, table="", columns=True, reveal=False, budget=8192):
    """INSERT row data from seed/data scripts (.sql): per table the column list and every row as {column: value} with its line number: INSERT ... VALUES (single and multi-row), INSERT ALL INTO ... INTO ..., INSERT without a column list (columns taken from a CREATE TABLE in the scanned files when present, else positional col1..N and flagged). Values are typed: strings/numbers/NULL are literal, TO_DATE('2019-03-01',...) / DATE '..' carry the ISO date, other expressions (sequence.NEXTVAL, SYSDATE) are kept as {expr}. INSERT ... SELECT is listed as partial (no rows). table= filters (substring). Output is paged: one summary item per table, then chunks of 25 rows. Credential-like columns are masked unless reveal=true."""
    from .trackb_sql import _sql_files, parse_sql
    fs, notes = _sql_files(path)
    tabs, partial, unk, ddl = {}, False, [], {}
    for f in fs:
        p = parse_sql(f)
        if p["text"] is None:
            unk.append(rel(f, path))
            continue
        for o in p["objects"]:
            if o["kind"] == "TABLE" and o.get("columns"):
                ddl[o["name"].split(".")[-1].lower()] = [c["name"] for c in o["columns"]]
    for f in fs:
        text, nn = read_text(f)
        if text is None:
            continue
        nc = blank(text)
        starts = [0] + [m.end() for m in re.finditer("\n", text)]
        for s, e in _insert_stmts(nc, text):
            st = nc[s:e]
            ln = bisect.bisect_right(starts, s)
            for im in re.finditer(r"INTO\s+([\w.\[\]\"#@$]+)\s*(\()?", st, re.I):
                tname = im.group(1).replace('"', "")
                if table and table.lower() not in tname.lower():
                    continue
                pos, cols = im.end(), None
                if im.group(2):
                    c_end = balanced(st, im.end() - 1, 20000)
                    if c_end < 0:
                        continue
                    cols, pos = [c.strip().strip('"[]') for c in split_top(st[im.end():c_end - 1])], c_end
                vm = re.compile(r"\s*VALUES\s*", re.I).match(st, pos)
                t = tabs.setdefault(tname, {"rows": [], "columns": cols, "src": "insert column list" if cols else None, "files": set(), "selects": 0})
                t["files"].add(rel(f, path))
                if not vm:
                    if re.match(r"\s*(SELECT|WITH)\b", st[pos:], re.I):
                        t["selects"] += 1
                        partial = True
                    continue
                k, n = vm.end(), len(st)
                while k < n and st[k] == "(":
                    ce = balanced(st, k, 40000)
                    if ce < 0:
                        partial = True
                        break
                    vals = [_lit(x) if re.match(r"\s*'|\s*-?\d", x) or x.strip().upper() == "NULL" else _lit(x) for x in split_top(st[k + 1:ce - 1])]
                    names = cols or t["columns"] or ddl.get(tname.split(".")[-1].lower())
                    if not cols and not t["columns"]:
                        t["columns"], t["src"] = (names, "CREATE TABLE in scanned files") if names else ([f"col{i + 1}" for i in range(len(vals))], "positional (no column list and no CREATE TABLE found)")
                    names = cols or t["columns"]
                    if len(names) != len(vals):
                        t.setdefault("arity_mismatch", []).append(ln)
                        names = [names[i] if i < len(names) else f"col{i + 1}" for i in range(len(vals))]
                    t["rows"].append({"line": ln + st.count("\n", 0, k), "v": {n_: (mask_kv(n_, v, reveal) if isinstance(v, str) else v) for n_, v in zip(names, vals)}})
                    k = ce
                    while k < n and st[k] in " \t\r\n,":
                        k += 1
    items = []
    for name, t in sorted(tabs.items()):
        cols = t["columns"] or []
        items.append({"kind": "seed_table", "table": name, "rows": len(t["rows"]), "columns": cols, "columns_from": t["src"], "files": sorted(t["files"]),
                      **({"insert_select_statements": t["selects"], "partial": True} if t["selects"] else {}), **({"arity_mismatch_lines": t["arity_mismatch"][:10]} if t.get("arity_mismatch") else {})})
        for i in range(0, len(t["rows"]), 25):
            ch = t["rows"][i:i + 25]
            items.append({"kind": "seed_rows", "table": name, "columns": cols, "first_line": ch[0]["line"], "rows": [{"line": r["line"], **r["v"]} for r in ch]})
    return evidence("sql_seed", path, {"table": table, "reveal": reveal}, f"{sum(len(t['rows']) for t in tabs.values())} rows in {len(tabs)} tables", items,
                    [*notes, "only literal VALUES rows are extracted; INSERT ... SELECT, dynamic SQL and SQL*Loader/CSV data are not (partial=true when seen)",
                     "date functions are reported as {expr, date}: the literal inside TO_DATE/DATE, not evaluated"], partial or bool(unk), unk, budget=int(budget))
