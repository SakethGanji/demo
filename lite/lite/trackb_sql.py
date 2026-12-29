"""Track B SQL: sql_outline / sql_deps / sql_rules for T-SQL and PL/SQL style sources. sqlglot (MIT) parses tables and view queries; the
procedural bodies (which sqlglot only keeps as opaque commands) are scanned with regexes over comment/string-blanked text, so a file that
fails to parse still yields a partial result (partial=true) instead of an error."""
from __future__ import annotations
import bisect, re
from .common import ToolError
from .trackb_common import (blank, balanced, evidence, files_under, mask_text, read_text, rel, split_top)

KINDS = "TABLE|INDEX|VIEW|PROCEDURE|PROC|FUNCTION|TRIGGER|PACKAGE\\s+BODY|PACKAGE|SEQUENCE"
HDR = re.compile(r"(?:(?<=^)|(?<=[\n;\s]))(CREATE(?:\s+OR\s+(?:REPLACE|ALTER))?|ALTER)\s+(?:(?:UNIQUE|CLUSTERED|NONCLUSTERED|BITMAP|MATERIALIZED|EDITIONABLE|NONEDITIONABLE|"
                 r"GLOBAL\s+TEMPORARY|FORCE|TEMPORARY|TEMP|DEFINER\s*=\s*\S+|ALGORITHM\s*=\s*\w+|SQL\s+SECURITY\s+\w+)\s+)*(" + KINDS + r")\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.\[\]\"#@$`]+)", re.I)
BATCH = re.compile(r"^[ \t]*(?:GO(?:[ \t]+\d+)?|/|DELIMITER\b[^\n]*)[ \t]*\r?$", re.I | re.M)   # DELIMITER (MySQL) ends the previous routine/trigger like GO
NAME = r"[\w.\[\]\"#@$`]+"
_MYSQL = re.compile(r"(?i)\bENGINE\s*=|\bAUTO_INCREMENT\b|^[ \t]*DELIMITER\s|/\*!\d{5}", re.M)
_ORA = re.compile(r"\b(VARCHAR2|NUMBER\s*\(|PLS_INTEGER|NVL\s*\(|SYSDATE|%TYPE|%ROWTYPE|DBMS_\w+|NOCOPY|RAISE_APPLICATION_ERROR|ADD_MONTHS|TABLESPACE|NOCACHE|PCTFREE|NOLOGGING|NEXTVAL|CURRVAL|EXCEPTION_INIT)\b|:=|\bIS\s*$", re.I | re.M)
_TSQL = re.compile(r"(?:^[ \t]*GO[ \t]*$)|@\w+|\b(NVARCHAR|GETDATE|SYSDATETIME|RAISERROR|DATEADD|IDENTITY|NOCOUNT|DATEDIFF|EOMONTH)\b|\[\w+\]", re.I | re.M)
_CACHE: dict = {}


def clean(n):
    return re.sub(r'[\[\]"`]', "", n or "")


def simple(n):
    return clean(n).split(".")[-1].lower()


def guess_dialect(text, dialect="auto"):
    if dialect in ("tsql", "oracle"):
        return dialect
    return "oracle" if len(_ORA.findall(text)) > len(_TSQL.findall(text)) else "tsql"


def _param(s):
    s = s.strip()
    m = re.match(r"(@?\w+)\s*(.*)$", s, re.S)
    if not m:
        return {"raw": s}
    name, rest = m.groups()
    mode = "IN"
    mm = re.match(r"(IN\s+OUT|INOUT|OUT|OUTPUT|IN)\b\s*(.*)$", rest, re.I | re.S)
    if mm:
        mode, rest = mm.group(1).upper().replace(" ", ""), mm.group(2)
    tm = re.search(r"\s+(OUTPUT|OUT|READONLY)\s*$", rest, re.I)
    if tm:
        mode, rest = tm.group(1).upper(), rest[:tm.start()]
    rest = re.sub(r"^NOCOPY\s+", "", rest, flags=re.I)
    d = re.split(r"\s*:=\s*|\s+DEFAULT\s+|\s*=\s*", rest, maxsplit=1, flags=re.I)
    return {"name": name, "mode": mode, "type": " ".join(d[0].split()), **({"default": d[1].strip()} if len(d) > 1 else {})}


def _routine_header(ns, m, end, kind=None):
    """parameters / return type / trigger info from the text right after the object name."""
    i, n = m.end(), min(end, m.end() + 6000)
    j = i
    while j < n and ns[j] in " \t\r\n":
        j += 1
    info = {}
    if ns[j:j + 1] == "(":
        e = balanced(ns, j)
        params, k = (ns[j + 1:e - 1] if e > 0 else ""), (e if e > 0 else j + 1)
    else:
        mm = re.compile(r"\b(AS|IS|RETURNS?|BEGIN|BEFORE|AFTER|INSTEAD|FOR|ON)\b", re.I).search(ns, j, n)
        k = mm.start() if mm else j
        params = ns[j:k] if "@" in ns[j:k] else ""
    info["parameters"] = [_param(p) for p in split_top(params)]
    r = re.compile(r"\bRETURNS?\s+(TABLE|[\w.@\[\]%]+(?:\s*\([^)]*\))?)", re.I).search(ns, k, min(n, k + 300)) if (kind or m.group(2).upper()) == "FUNCTION" else None
    if r:
        info["returns"] = r.group(1)
    return info, k


def _trigger(ns, k, end):
    ev = lambda t: sorted(set(e.upper() for e in re.findall(r"INSERT|UPDATE|DELETE", t, re.I)))
    t = re.compile(r"\bON\s+(" + NAME + r")\s+(BEFORE|AFTER|INSTEAD\s+OF|FOR(?=\s+(?:INSERT|UPDATE|DELETE)))\b(.{0,200}?)(?=\bAS\b|\bBEGIN\b|\bAS\s*$)", re.I | re.S).search(ns, k, min(end, k + 600))
    if t:
        return {"table": clean(t.group(1)), "timing": " ".join(t.group(2).upper().split()), "events": ev(t.group(3))}, t.end()
    t = re.compile(r"\b(BEFORE|AFTER|INSTEAD\s+OF|FOR)\b(.{0,200}?)\bON\s+(" + NAME + ")", re.I | re.S).search(ns, k, min(end, k + 600))
    return ({"table": clean(t.group(3)), "timing": " ".join(t.group(1).upper().split()), "events": ev(t.group(2))}, t.end()) if t else ({}, k)


def _table_sg(stmt, dialect):
    import sqlglot
    from sqlglot import exp
    e = sqlglot.parse_one(stmt, read=dialect)
    if not isinstance(e, exp.Create) or not isinstance(e.this, exp.Schema):
        raise ValueError("not a parsed table")
    cols, cons = [], []
    for c in e.this.expressions:
        if isinstance(c, exp.ColumnDef):
            d = {"name": c.name, "type": c.args["kind"].sql(dialect) if c.args.get("kind") else None, "nullable": True}
            for k in c.args.get("constraints") or []:
                s, kind = k.sql(dialect), type(k.args.get("kind")).__name__
                if "NotNull" in kind:
                    d["nullable"] = False
                elif "PrimaryKey" in kind:
                    d["primary_key"], d["nullable"] = True, False
                elif "Default" in kind:
                    d["default"] = re.sub(r"^DEFAULT\s+", "", s)
                elif "Reference" in kind:
                    d["references"] = re.sub(r"^REFERENCES\s+", "", s)
                elif "Unique" in kind:
                    d["unique"] = True
                elif "Identity" in kind or "Generated" in kind or "AutoIncrement" in kind:
                    d["identity"] = True
                elif "Check" in kind:
                    d["check"] = s
            cols.append(d)
        else:
            s = c.sql(dialect)
            kind = ("primary_key" if re.search(r"PRIMARY KEY", s, re.I) else "foreign_key" if re.search(r"FOREIGN KEY", s, re.I)
                    else "unique" if re.search(r"\bUNIQUE\b", s, re.I) else "check" if re.search(r"\bCHECK\b", s, re.I) else "constraint")
            cons.append({"kind": kind, "text": s})
    return cols, cons


_STOP = r"NOT\s+NULL|NULL|CONSTRAINT|PRIMARY|UNIQUE|CHECK|REFERENCES|ENABLE|DISABLE|COLLATE|IDENTITY|GENERATED|AUTO_INCREMENT|ROWGUIDCOL"


def _col_attrs(seg, oracle=False):
    """Nullability, default (with the constraint name split off), identity/sequence attributes, key/unique/reference/check flags from ONE raw column definition."""
    a = {}
    dm = re.search(r"(?:\bCONSTRAINT\s+([\w\[\]\"]+)\s+)?\bDEFAULT\s+(?:ON\s+NULL\s+)?(.+?)(?=\s+(?:" + _STOP + r")\b|\s*$)", seg, re.I | re.S)
    rest = seg
    if dm:
        a["default"] = " ".join(dm.group(2).split())
        if dm.group(1):
            a["default_constraint"] = clean(dm.group(1))
        rest = seg[:dm.start()] + " " + seg[dm.end():]
    pk = bool(re.search(r"\bPRIMARY\s+KEY\b", rest, re.I))
    im = re.search(r"\bIDENTITY\s*(?:\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\))?|\bGENERATED\s+(?:ALWAYS|BY\s+DEFAULT)(?:\s+ON\s+NULL)?\s+AS\s+IDENTITY\s*(?:\(([^)]*)\))?|\bAUTO_INCREMENT\b|\bSERIAL\b", rest, re.I)
    if im:
        a["identity"] = {"seed": int(im.group(1)) if im.group(1) else None, "increment": int(im.group(2)) if im.group(2) else None, **({"options": " ".join(im.group(3).split())} if im.group(3) else {})}
        a["identity"] = {k: v for k, v in a["identity"].items() if v is not None} or True
    a["nullable"] = not (re.search(r"\bNOT\s+NULL\b", rest, re.I) or pk or im and "SERIAL" not in im.group(0).upper() and "IDENTITY" in im.group(0).upper())
    if pk:
        a["primary_key"] = True
    if re.search(r"(?<!NOT\s)\bUNIQUE\b", rest, re.I):
        a["unique"] = True
    rf = re.search(r"\bREFERENCES\s+([\w.\[\]\"]+)\s*(\([^)]*\))?", rest, re.I)
    if rf:
        a["references"] = clean(rf.group(1)) + (rf.group(2) or "")
    ck = re.search(r"\bCHECK\s*(\(.*)", rest, re.I | re.S)
    if ck:
        e = balanced(rest, ck.start(1))
        a["check"] = " ".join(rest[ck.start(1):e if e > 0 else None].split())
    return a


def _enrich_columns(cols, stmt):
    b = stmt.find("(")
    e = balanced(stmt, b) if b >= 0 else -1
    segs = {}
    for part in split_top(stmt[b + 1:(e - 1 if e > 0 else len(stmt))]) if b >= 0 else []:
        w = part.split(None, 1)
        if len(w) > 1:
            segs[clean(w[0]).lower()] = w[1]
    for c in cols:
        seg = segs.get(c["name"].lower())
        if seg is not None:
            for k in ("default", "identity", "primary_key", "unique", "references", "check", "default_constraint"):
                c.pop(k, None)
            c.update(_col_attrs(seg))


def _table_rx(body):
    b = body.find("(")
    e = balanced(body, b) if b >= 0 else -1
    cols, cons = [], []
    for part in split_top(body[b + 1:(e - 1 if e > 0 else len(body))] if b >= 0 else ""):
        w = part.split(None, 1)
        if w and w[0].upper() in ("CONSTRAINT", "PRIMARY", "FOREIGN", "UNIQUE", "CHECK", "KEY"):
            cons.append({"kind": "constraint", "text": " ".join(part.split())})
        elif len(w) > 1:
            cols.append({"name": clean(w[0]), "type": " ".join(w[1].split())[:80]})
    return cols, cons


class _End:
    def __init__(self, e):
        self.e = e

    def end(self):
        return self.e


def _plsql(ns, text, lo, hi, spec=False):
    """PL/SQL facts of one package/routine region: cursors (params, query), %TYPE/%ROWTYPE anchored variables, constants, declared exceptions, TYPE declarations,
    exception-block handlers (WHEN x THEN + what the handler does) and RAISE_APPLICATION_ERROR codes. `unparsed` names constructs that are not interpreted."""
    seg, out, unp = ns[lo:hi], {}, []
    cur = [{"name": m.group(1), "parameters": [_param(p) for p in split_top(m.group(2) or "")], "query": " ".join(text[lo + m.end():lo + seg.find(";", m.end())].split())}
           for m in re.finditer(r"\bCURSOR\s+(\w+)\s*(?:\(((?:[^()]|\([^()]*\))*)\))?\s*IS\b", seg, re.I)]
    anch = [{"name": m.group(1), "anchored_to": m.group(2)} for m in re.finditer(r"^[ \t]*(\w+)\s+([\w.]+%(?:ROW)?TYPE)\b", seg, re.I | re.M)]
    consts = [{"name": m.group(1), "type": m.group(2).strip(), "value": " ".join(text[lo + m.end():lo + seg.find(";", m.end())].split())} for m in re.finditer(r"\b(\w+)\s+CONSTANT\s+([\w.%() ,]+?)\s*:=", seg, re.I)]
    exc = re.findall(r"^[ \t]*(\w+)\s+EXCEPTION\s*;", seg, re.I | re.M)
    types = [{"name": m.group(1), "def": " ".join(m.group(2).split())} for m in re.finditer(r"\bTYPE\s+(\w+)\s+IS\s+([^;]+);", seg, re.I)]
    eb = re.search(r"^[ \t]*EXCEPTION[ \t]*$", seg, re.I | re.M)
    handlers = []
    if eb:
        parts = re.split(r"\bWHEN\s+([A-Za-z_][\w. |]*?)\s+THEN\b", seg[eb.end():])
        for j in range(1, len(parts) - 1, 2):
            act = re.sub(r"\bEND\b.*$", "", parts[j + 1], flags=re.I | re.S)
            handlers.append({"when": " ".join(parts[j].split()), "action": " ".join(act.split())})
    for k, v in (("cursors", cur), ("anchored_variables", anch), ("constants", consts), ("exceptions_declared", exc), ("types", types), ("exception_handlers", handlers)):
        if v:
            out[k] = v
    codes = re.findall(r"RAISE_APPLICATION_ERROR\s*\(\s*(-?\d+)", seg, re.I)
    if codes:
        out["raise_application_error_codes"] = sorted(set(codes))
    if re.search(r"\$IF\b|\$\$\w+|\bWRAPPED\b|\bPIPE\s+ROW\b|\bBULK\s+COLLECT\b|\bFORALL\b", seg, re.I):
        unp = sorted({x.upper() for x in re.findall(r"\$IF\b|\$\$\w+|\bWRAPPED\b|\bPIPE\s+ROW\b|\bBULK\s+COLLECT\b|\bFORALL\b", seg, re.I)})
        out["unparsed"] = unp
    return out


def parse_sql(path, dialect="auto"):
    """-> {"text","ns","objects","dialect","notes"} cached per file content."""
    import os
    st = os.stat(path)
    key = (str(path), st.st_mtime_ns, st.st_size, dialect)
    if key in _CACHE:
        if _CACHE[key].get("text"):
            from .masking import prime      # a cached parse still feeds the secret set of THIS call (output scrub)
            prime(_CACHE[key]["text"])
        return _CACHE[key]
    text, notes = read_text(path)
    if text is None:
        r = {"text": None, "objects": [], "notes": notes, "dialect": None}
        _CACHE[key] = r
        return r
    dia = guess_dialect(text, dialect)
    hc = "all" if _MYSQL.search(text) else "spaced"     # MySQL: '#' starts a comment (an apostrophe inside it must not open a string literal)
    # MySQL executable comments /*!50003 CREATE ... */ hold real code: keep the content, blank only the markers (same length)
    code = re.sub(r"/\*!(\d*)(.*?)\*/", lambda m: " " * (3 + len(m.group(1))) + m.group(2) + "  ", text, flags=re.S) if "/*!" in text else text
    nc = blank(code, hash_comments=hc)
    ns = blank(nc, strings=True, hash_comments=hc)        # comments and string contents blanked, offsets identical to text
    unterminated = (re.sub(r"''", "", nc).count("'") % 2) == 1
    starts = [0] + [m.end() for m in re.finditer("\n", text)]
    L = lambda off: bisect.bisect_right(starts, off)
    cuts = [m.start() for m in BATCH.finditer(ns)]
    hdrs = [m for m in HDR.finditer(ns) if not clean(m.group(3)).startswith("#") and not (m.group(1).upper() == "ALTER" and m.group(2).upper() in ("TABLE", "INDEX"))]
    hstarts = [m.start() for m in hdrs]
    objs = []
    for i, m in enumerate(hdrs):
        kind = " ".join(m.group(2).upper().split()).replace("PROCEDURE", "PROC")
        end = hstarts[i + 1] if i + 1 < len(hdrs) else len(ns)
        ci = bisect.bisect_right(cuts, m.start())
        if ci < len(cuts):
            end = min(end, cuts[ci])
        if kind in ("TABLE", "INDEX", "SEQUENCE"):
            d = 0
            for j in range(m.end(), end):
                c = ns[j]
                d += c == "("
                d -= c == ")"
                if c == ";" and d <= 0:
                    end = j
                    break
        name = clean(m.group(3))
        o = {"kind": kind, "name": name, "schema": name.rsplit(".", 1)[0] if "." in name else None, "start": m.start(), "end": end,
             "line": L(m.start()), "alter": m.group(1).upper() == "ALTER", "partial": False, "body_start": m.end()}
        o["end_line"] = L(end)
        stmt = text[m.start():end]
        try:
            if kind == "TABLE":
                if len(stmt) > 300_000:
                    raise ValueError("statement too large for sqlglot")
                try:
                    o["columns"], o["constraints"] = _table_sg(stmt, dia)
                except Exception:      # noqa - RecursionError, ParseError, unsupported dialect syntax: fall back to the regex splitter
                    o["columns"], o["constraints"] = _table_rx(ns[m.end():end])
                    o["partial"] = True
                _enrich_columns(o["columns"], stmt)
                o["primary_key"] = [c["name"] for c in o["columns"] if c.get("primary_key")] or [
                    x for k in o["constraints"] if k["kind"] == "primary_key" for x in re.findall(r"PRIMARY KEY[^(]*\(([^)]*)\)", k["text"], re.I)[:1]]
            elif kind == "SEQUENCE":
                for k, rx in (("start_with", r"START\s+WITH\s+(-?\d+)"), ("increment_by", r"INCREMENT\s+BY\s+(-?\d+)"), ("min_value", r"MINVALUE\s+(-?\d+)"), ("max_value", r"MAXVALUE\s+(-?\d+)"), ("cache", r"\bCACHE\s+(\d+)"), ("as_type", r"\bAS\s+(\w+)")):
                    mm = re.search(rx, stmt, re.I)
                    if mm:
                        o[k] = int(mm.group(1)) if k != "as_type" else mm.group(1).upper()
                o["cycle"] = bool(re.search(r"(?<!NO)\bCYCLE\b", stmt, re.I))
            elif kind == "INDEX":
                ix = re.compile(r"\bON\s+(" + NAME + r")\s*\(", re.I).search(ns, m.end(), end)
                o["table"] = clean(ix.group(1)) if ix else None
                e = balanced(ns, ix.end() - 1) if ix else -1
                o["columns"] = split_top(text[ix.end():e - 1]) if e > 0 else []
                tail = text[e:end] if e > 0 else ""
                inc = re.search(r"\bINCLUDE\s*\(([^)]*)\)", tail, re.I)
                if inc:
                    o["included_columns"] = split_top(inc.group(1))
                fw = re.search(r"\bWHERE\s+(.+?)(?=\s+WITH\s*\(|\s+ON\s+\[?\w+\]?\s*$|\s*$)", tail, re.I | re.S)
                if fw:
                    o["filter"] = " ".join(fw.group(1).split())
                wo = re.search(r"\bWITH\s*\(([^)]*)\)", tail, re.I)
                if wo:
                    o["options"] = " ".join(wo.group(1).split())
                o["descending"] = [clean(c.rsplit(None, 1)[0]) for c in o["columns"] if re.search(r"\sDESC$", c, re.I)] or None
                o["columns"] = [re.sub(r"\s+(?:ASC|DESC)$", "", c, flags=re.I) for c in o["columns"]]
                o["bitmap"] = bool(re.search(r"\bBITMAP\b", m.group(0), re.I)) or None
                o["unique"] = bool(re.match(r"CREATE\s+UNIQUE", m.group(0), re.I))
                o["clustered"] = "NONCLUSTERED" if re.search(r"NONCLUSTERED", m.group(0), re.I) else "CLUSTERED" if re.search(r"CLUSTERED", m.group(0), re.I) else None
                o["partial"] = ix is None
            elif kind in ("PROC", "FUNCTION", "TRIGGER", "PACKAGE", "PACKAGE BODY"):
                info, k = _routine_header(ns, m, end, kind)
                if kind == "TRIGGER":
                    t, k = _trigger(ns, m.end(), end)
                    info.update(t)
                    info.pop("parameters", None)
                o.update(info)
                o["body_start"] = k
            elif kind == "VIEW":
                q = re.compile(r"\bAS\b", re.I).search(ns, m.end(), end)
                o["body_start"] = q.end() if q else m.end()
                try:
                    import sqlglot
                    from sqlglot import exp
                    t = sqlglot.parse_one(stmt, read=dia)
                    o["view_tables"] = sorted({".".join(x for x in (x.db, x.name) if x) for x in t.find_all(exp.Table)} - {name})
                except Exception:
                    o["partial"] = True
        except Exception as ex:        # noqa - hostile input must not crash the tool
            o["partial"], o["error"] = True, f"{type(ex).__name__}: {str(ex)[:100]}"
        if dia == "oracle" and kind in ("PACKAGE", "PACKAGE BODY", "PROC", "FUNCTION"):
            o.update(_plsql(ns, text, o["body_start"], end))
            if "unparsed" in o:
                o["partial"] = True
        if kind == "PACKAGE":      # spec: declared procedures/functions with their signatures
            o["members"] = []
            for mm in re.finditer(r"^[ \t]*(PROCEDURE|FUNCTION)\s+(\w+)", ns[o["body_start"]:end], re.I | re.M):
                info, _ = _routine_header(ns, _End(o["body_start"] + mm.end()), end, mm.group(1).upper())
                o["members"].append({"kind": mm.group(1).upper().replace("PROCEDURE", "PROC"), "name": mm.group(2), **info})
        if kind == "PACKAGE BODY":
            mem = list(re.finditer(r"^[ \t]*(PROCEDURE|FUNCTION)\s+(\w+)", ns[o["body_start"]:end], re.I | re.M))
            for j, mm in enumerate(mem):
                s = o["body_start"] + mm.start()
                e = o["body_start"] + (mem[j + 1].start() if j + 1 < len(mem) else end - o["body_start"])
                info, k2 = _routine_header(ns, _End(o["body_start"] + mm.end()), e, mm.group(1).upper())
                mo = {"kind": mm.group(1).upper().replace("PROCEDURE", "PROC"), "name": f"{name}.{mm.group(2)}", "schema": None, "start": s, "end": e,
                      "line": L(s), "end_line": L(e), "alter": False, "partial": False, "body_start": k2, "package": name, **info}
                mo.update(_plsql(ns, text, k2, e))
                objs.append(mo)
        objs.append(o)
    if not objs and re.search(r"\S", ns):
        notes.append(f"{path.name if hasattr(path, 'name') else path}: no CREATE TABLE/INDEX/VIEW/PROC/FUNCTION/TRIGGER found")
    problems = []
    if not objs and re.search(r"\S", ns):
        problems.append("no objects found in a non-empty file")
    if unterminated:
        problems.append("unterminated string literal: everything after it may have been treated as string text")
    r = {"text": text, "ns": ns, "objects": objs, "notes": notes, "dialect": dia, "starts": starts, "problems": problems, "nc": nc}
    if len(_CACHE) > 64:
        _CACHE.clear()
    _CACHE[key] = r
    return r


def _sql_files(path):
    fs, notes = files_under(path, {".sql", ".prc", ".fnc", ".trg", ".vw", ".pks", ".pkb", ".tab", ".ddl", ".pls", ".plsql", ".tsql"})
    return fs, notes


def sql_outline(path, dialect="auto", kind=""):
    """SQL (T-SQL/PL-SQL) outline per file: tables (columns/types/keys/constraints), indexes, views, procedures/functions (parameters, return type), triggers (table/timing/events), packages. kind= filters (table,index,view,proc,function,trigger). dialect=auto|tsql|oracle."""
    fs, notes = _sql_files(path)
    items, partial, unk, reasons = [], False, [], []
    for f in fs:
        p = parse_sql(f, dialect)
        notes += p["notes"]
        reasons += [f"sql_outline.{rel(f, path)}: {x}" for x in p.get("problems", [])]
        if p["text"] is None:
            unk.append(rel(f, path))
            continue
        for o in p["objects"]:
            if kind and o["kind"].lower() != kind.lower().replace("procedure", "proc"):
                continue
            it = {"file": rel(f, path), "line": o["line"], "end_line": o["end_line"], "dialect": p["dialect"],
                  **{k: v for k, v in o.items() if k not in ("start", "end", "body_start", "line", "end_line", "schema") and v not in (None, [])}}
            if o["partial"]:
                partial = True
                reasons.append(f"sql_outline.{rel(f, path)}:{o['line']} {o['kind']} {o['name']}: parsed partially" + (f" ({o['error']})" if o.get("error") else ""))
            if o["kind"] in ("PROC", "FUNCTION", "TRIGGER") and p["dialect"]:
                from .trackb_plsql import extract_flow
                fl = extract_flow(p["text"], p["nc"], o["body_start"], o["end"], o["name"], "", set(), p["starts"])
                cnt = {}
                for x in fl:
                    cnt[x["kind"]] = cnt.get(x["kind"], 0) + 1
                if cnt:
                    it["control_flow"] = cnt
                    it["exception_codes"] = sorted({str(x["code"]) for x in fl if x["kind"] == "raise" and x.get("code")}) or None
                    it["exception_init"] = {x["exception"]: x["code"] for x in fl if x["kind"] == "pragma" and x.get("exception")} or None
                    it["pragmas"] = sorted({x["pragma"] for x in fl if x["kind"] == "pragma"}) or None
                    it["control_flow_detail"] = "sql_rules kinds=flow_if,flow_elsif,flow_for,flow_cursor_for,handler,raise,assign,insert_returning,pragma"
            items.append(it)
    return evidence("sql_outline", path, {"dialect": dialect, "kind": kind}, f"{len(items)} objects in {len(fs)} files" + (" (some partially parsed)" if partial else ""), items,
                    [*notes, "sqlglot normalises type names (INT shows as INTEGER); procedural bodies are not parsed into ASTs", "dialect constructs sqlglot rejects fall back to regex column splitting (partial=true)"],
                    partial or bool(unk), unk, partial_reasons=reasons)


# ---------------------------------------------------------------- deps
_W = re.compile(r"(?<!\bFOR\s)\b(?:INSERT\s+(?:INTO\s+)?|UPDATE\s+|DELETE\s+(?:FROM\s+)?|MERGE\s+(?:INTO\s+)?|TRUNCATE\s+TABLE\s+|SELECT\b[^;]{0,400}?\bINTO\s+(?=[#]))(" + NAME + ")", re.I)
_R = re.compile(r"\b(?:FROM|JOIN)\s+((?:[^;()]|\((?=\s*SELECT)){1,300}?)(?=\bWHERE\b|\bGROUP\b|\bORDER\b|\bHAVING\b|\bUNION\b|\bON\b|\bSET\b|\bJOIN\b|\bCONNECT\b|\bLEFT\b|\bRIGHT\b|\bINNER\b|\bOUTER\b|\bCROSS\b|\bFULL\b|\bFETCH\b|\bFOR\b|\bLIMIT\b|\bINTO\b|\bWHEN\b|\bVALUES\b|[;)]|$)", re.I | re.S)
_CALL = re.compile(r"\b(?:EXEC(?:UTE)?|CALL)\s+(?!IMMEDIATE\b)(?:@\w+\s*=\s*)?(" + NAME + ")", re.I)
_CTE = re.compile(r"(?:\bWITH|,)\s*(\w+)\s*(?:\([^)]*\))?\s+AS\s*\(\s*SELECT", re.I)
_DYN = re.compile(r"\bEXECUTE\s+IMMEDIATE\b|\bsp_executesql\b|\bEXEC(?:UTE)?\s*\(|\bOPEN\s+\w+\s+FOR\s+['\w]", re.I)
_SKIP = {"select", "set", "values", "from", "into", "top", "only", "table", "dual", "inserted", "deleted", "lateral", "unnest", "xmltable", "the"}


def analyse_body(ns, lo, hi, starts, known=frozenset()):
    seg = ns[lo:hi]
    ctes = {x.lower() for x in _CTE.findall(seg)}
    reads, writes, calls, temps = {}, {}, {}, set()
    ln = lambda off: bisect.bisect_right(starts, lo + off)
    cursors = {c.lower() for c in re.findall(r"\bDECLARE\s+(\w+)\s+(?:\w+\s+)*CURSOR\b|\bCURSOR\s+(\w+)", seg, re.I) for c in (c if isinstance(c, tuple) else (c,)) if c}
    alias = {}      # UPDATE a SET .. FROM dbo.ACCOUNT a JOIN ..: the write target `a` is the table behind the alias
    for am in re.finditer(r"\b(?:FROM|JOIN)\s+(" + NAME + r")\s+(?:AS\s+)?(?!(?:WHERE|ON|SET|INNER|LEFT|RIGHT|FULL|CROSS|JOIN|GROUP|ORDER|HAVING|UNION|WITH|OUTER|FOR|INTO|VALUES|SELECT|USING)\b)(\w+)\b", seg, re.I):
        alias[am.group(2).lower()] = clean(am.group(1))
    wspans = []
    for m in _W.finditer(seg):
        n = clean(m.group(1))
        wspans.append((m.start(1), m.end(1)))
        n = alias.get(n.lower(), n)
        if n.startswith("@") or n.lower() in _SKIP:
            continue
        if n.startswith("#"):
            temps.add(n)
        else:
            writes.setdefault(n, ln(m.start(1)))
    for m in _R.finditer(seg):
        for part in split_top(m.group(1)):
            tok = re.match(r"\(?\s*([\w.\[\]\"#@$]+)", part)
            if not tok or part.lstrip().startswith("(") or any(a <= m.start(1) < b for a, b in wspans) and not tok:
                continue
            n = clean(tok.group(1))
            off = m.start(1) + m.group(1).find(tok.group(1))
            if any(a <= off < b for a, b in wspans) or n.lower() in _SKIP or n.lower() in ctes or n.lower() in cursors or re.fullmatch(r"\d+", n):
                continue
            if n.startswith("#") or n.startswith("@"):
                temps.add(n)
            elif n.lower() not in _SKIP and not re.match(r"(?i)(on|where|select)$", n):
                reads.setdefault(n, ln(off))
    for m in _CALL.finditer(seg):
        calls.setdefault(clean(m.group(1)), ln(m.start(1)))
    for m in re.finditer(r"(?<![\w.@#])([A-Za-z_][\w$]*(?:\.[A-Za-z_][\w$]*)*)\s*(?=\(|;)", seg):
        n = clean(m.group(1))
        if re.search(r"(?i)\bEND\s+$", seg[max(0, m.start() - 12):m.start()]):
            continue
        qual_stmt = "." in n and re.search(r"(?:^|;|\bTHEN|\bBEGIN|\bELSE|\bLOOP)\s*$", seg[max(0, m.start() - 12):m.start()], re.I)
        if (n.lower() in known or simple(n) in known or qual_stmt) and n.lower() not in _SKIP and n.lower() not in {c.lower() for c in calls}:
            calls.setdefault(n, ln(m.start(1)))
    return reads, writes, calls, temps, bool(_DYN.search(seg))


def sql_deps(path, dialect="auto", reveal=False):
    """For each procedure/function/view/trigger: tables read/written (with line), objects called, parameters used/unused, dynamic-SQL flag; last item is the whole-directory call/data graph (calls, table readers/writers, unresolved callees)."""
    fs, notes = _sql_files(path)
    parsed = [(f, parse_sql(f, dialect)) for f in fs]
    routines = {simple(o["name"]) for _, p in parsed for o in p["objects"] if o["kind"] in ("PROC", "FUNCTION")}
    defined = {simple(o["name"]): o["kind"] for _, p in parsed for o in p["objects"] if o["kind"] in ("TABLE", "VIEW", "PROC", "FUNCTION", "TRIGGER", "PACKAGE")}
    items, partial = [], False
    calls_g, rd, wr, unresolved = {}, {}, {}, {}
    for f, p in parsed:
        notes += p["notes"]
        for o in p["objects"]:
            if o["kind"] not in ("PROC", "FUNCTION", "VIEW", "TRIGGER"):
                continue
            reads, writes, calls, temps, dyn = analyse_body(p["ns"], o["body_start"], o["end"], p["starts"], routines)
            if o["kind"] == "TRIGGER" and o.get("table"):
                reads.setdefault(o["table"], o["line"])
            for t in o.get("view_tables", []):
                reads.setdefault(t, o["line"])
            self_n = simple(o["name"])
            calls = {k: v for k, v in calls.items() if simple(k) != self_n or o["kind"] == "PROC"}
            body = p["ns"][o["body_start"]:o["end"]]
            pu = [q["name"] for q in o.get("parameters", []) if q.get("name") and re.search(r"(?<![\w@])" + re.escape(q["name"]) + r"\b", body, re.I)]
            it = {"file": rel(f, path), "line": o["line"], "kind": o["kind"], "name": o["name"], "reads": reads, "writes": writes, "calls": calls,
                  "params_used": pu, "params_unused": [q["name"] for q in o.get("parameters", []) if q.get("name") and q["name"] not in pu]}
            if temps:
                it["temp_objects"] = sorted(temps)
            if dyn:
                it["dynamic_sql"] = True
                partial = True
            items.append(it)
            calls_g[o["name"]] = sorted(calls)
            for t in reads:
                rd.setdefault(simple(t), []).append(o["name"])
            for t in writes:
                wr.setdefault(simple(t), []).append(o["name"])
            for c in calls:
                if simple(c) not in defined:
                    unresolved.setdefault(c, []).append(o["name"])
    items.append({"kind": "graph", "calls": calls_g, "table_readers": rd, "table_writers": wr, "unresolved_callees": unresolved,
                  "undefined_tables": sorted({t for t in {**rd, **wr} if t not in defined})})
    return evidence("sql_deps", path, {"dialect": dialect, "reveal": reveal}, f"{len(items) - 1} routines/views/triggers, graph appended as the last item", items,
                    [*notes, "table/call detection is regex based on comment+string-blanked text; dynamic SQL (EXECUTE IMMEDIATE, sp_executesql) is not resolved",
                     "calls to objects outside the directory are listed as unresolved_callees"], partial)


# ---------------------------------------------------------------- rules
_OP = r"(?P<op>>=|<=|<>|!=|>|<|=)"
_ID = r"[@:\w.\[\]#$]{1,100}"
R_CMP = re.compile(r"(?P<l>(?<![\w.@:#$\[\]])" + _ID + r"|\))\s*" + _OP + r"\s*(?P<r>-?\d+(?:\.\d+)?(?![\w.])|'[^'\n]{0,60}')")
R_CMP2 = re.compile(r"(?<![\w.@])(?P<r>\d+(?:\.\d+)?)\s*" + _OP + r"\s*(?P<l>[@:\w.\[\]#$]{1,100})")
R_BETWEEN = re.compile(r"(?<![\w.@:#$\[\]])(?P<l>" + _ID + r")\s+(?:NOT\s+)?BETWEEN\s+(?P<a>[-\w.@']{1,40})\s+AND\s+(?P<b>[-\w.@']{1,40})", re.I)
R_CASE = re.compile(r"\bWHEN\s+(?P<c>.{1,200}?)\s+THEN\s+(?P<v>.{1,120}?)(?=\s*(?:\bWHEN\b|\bELSE\b|\bEND\b|;|\Z))", re.I | re.S)
R_ROUND = re.compile(r"\b(ROUND|TRUNC|FLOOR|CEILING|CEIL)\s*\(|\bCAST\s*\((?=[^;]{1,120}?\bAS\s+(?:DECIMAL|NUMERIC|NUMBER)\s*\(\s*\d+\s*,\s*\d+\s*\))", re.I)
R_ARITH = re.compile(r"(?<![\w.])(?P<a>[\w.@:\]\)]{1,100})\s*(?P<op>[*/])\s*(?P<n>\d+(?:\.\d+)?)(?![\w.])|(?<![\w.])(?P<n2>\d+(?:\.\d+)?)\s*(?P<op2>[*/])\s*(?P<b>[@:\w.\[]{1,100})|\b1\s*[+-]\s*(?P<m>\d*\.\d+)")
R_DATE = re.compile(r"\b(DATEADD|DATEDIFF|DATEPART|DATENAME|EOMONTH|ADD_MONTHS|MONTHS_BETWEEN|LAST_DAY|NEXT_DAY|TO_DATE|TO_CHAR|EXTRACT|DATE_ADD|DATE_TRUNC|SYSDATE|GETDATE|SYSDATETIME|CURRENT_DATE|CURRENT_TIMESTAMP|SYSTIMESTAMP)\b|\bINTERVAL\s+'[^']*'\s*\w*", re.I)
R_ERR = re.compile(r"\b(RAISERROR|RAISE_APPLICATION_ERROR|THROW|SIGNAL\s+SQLSTATE)\b|\bRETURN\s+-\d+\b|\bRAISE\s+(?:EXCEPTION|\w+)|\bSQLCODE\b|\bERROR_NUMBER\(\)", re.I)
_CTX = re.compile(r"\b(IF|WHEN|WHERE|AND|OR|ELSIF|ELSEIF|HAVING|ON|WHILE|UNTIL|CASE|SET)\b", re.I)
R_RET = re.compile(r"\bRETURN\s+(?P<v>\d+(?:\.\d+)?)\b")
R_IN = re.compile(r"(?<![\w.@:#$\[\]])(?P<l>" + _ID + r")\s+(?P<n>NOT\s+)?IN\s*\((?P<v>(?:\s*(?:'[^']*'|-?\d+(?:\.\d+)?)\s*,?)+)\)", re.I)
R_FN = re.compile(r"\b(?P<f>DECODE|NVL2?|COALESCE|ISNULL|NULLIF|GREATEST|LEAST)\s*\(", re.I)
R_BIAS = re.compile(r"\+\s*(\d+)\s*\)\s*/\s*(\d+)")
_TOK = re.compile(r"\b(CASE|BEGIN|END(?:\s+(?:IF|LOOP|CASE|WHILE))?|ELSE)\b", re.I)
RULE_KINDS = ("greatest_least", "comparison", "between", "case_when", "case_else", "in_list", "decode", "nvl", "rounding", "arithmetic", "date", "error", "return_code")


def _expr(s):
    return " ".join(s.split()).rstrip(";").strip()      # full text: nothing is cut (the evidence budget pages long items)


def extract_rules(text, nc, lo, hi, obj, f, kinds, starts):
    """Rule candidates in text[lo:hi] using nc (comments blanked, strings kept; same offsets). Returns list of dicts."""
    ln = lambda off: bisect.bisect_right(starts, off)
    out = []

    def stmt(off, end):      # the enclosing statement: from the previous ';' / line start to the next ';' / line end (control-flow context of a rule)
        a = max(nc.rfind(";", lo, off), nc.rfind("\n", lo, off)) + 1
        b = min([x for x in (nc.find(";", end, hi), nc.find("\n", end, hi)) if x >= 0] or [hi])
        return _expr(text[max(a, lo):b])

    def add(kind, off, end, **kw):
        if kinds and kind not in kinds:
            return
        out.append({"file": f, "line": ln(off), "object": obj, "kind": kind, "expr": _expr(text[off:end]), **kw, "statement": stmt(off, end)})

    def call(m):         # whole function-call text
        e = balanced(nc, m.end() - 1)
        return e if e > 0 else nc.find("\n", m.end(), hi) if nc.find("\n", m.end(), hi) > 0 else hi

    for rx in (R_CMP, R_CMP2):
        for m in rx.finditer(nc, lo, hi):
            op, l = m.group("op"), m.group("l")
            if op == "=":
                ls = starts[ln(m.start()) - 1]
                last = _CTX.findall(nc[ls:m.start()])
                if not last or last[-1].upper() == "SET" or l.endswith(":"):
                    continue
            elif l.endswith(":"):
                continue
            st = m.start()
            if l == ")":       # include the call that produced the compared value, e.g. calc(x) > 100
                d, j = 0, m.start()
                while j >= max(lo, m.start() - 300):
                    d += nc[j] == ")"
                    d -= nc[j] == "("
                    if d == 0:
                        break
                    j -= 1
                mm = re.search(r"[\w.@]+\s*$", nc[max(lo, j - 60):j])
                st = j - (len(mm.group().rstrip()) if mm else 0) if d == 0 else st
                l = _expr(text[st:m.start() + 1])
            add("comparison", st, m.end(), op=op, left=l, literal=m.group("r"))
    for m in R_BETWEEN.finditer(nc, lo, hi):
        add("between", m.start(), m.end(), left=m.group("l"), low=m.group("a"), high=m.group("b"))
    for m in R_CASE.finditer(nc, lo, hi):
        c = _expr(m.group("c"))
        add("error_handler" if re.fullmatch(r"[A-Z_ ]+(OR [A-Z_]+)*", c) and "OTHERS" in c.upper() or c.upper() in ("NO_DATA_FOUND", "TOO_MANY_ROWS", "MATCHED", "NOT MATCHED") else "case_when",
            m.start(), m.end(), condition=c, then=_expr(m.group("v")))
    stack = []
    for m in _TOK.finditer(nc, lo, hi):          # ELSE belongs to a CASE expression only when the innermost open block is a CASE (not IF/ELSE statements)
        t = m.group(1).upper().split()
        if t[0] == "CASE" or t[0] == "BEGIN":
            stack.append(t[0])
        elif t[0] == "END":
            if len(t) == 1 and stack or len(t) > 1 and t[1] == "CASE" and stack:
                stack.pop()
        elif stack and stack[-1] == "CASE":
            e = re.compile(r"(?=\s*(?:\bEND\b|;|\Z))", re.I).search(nc, m.end(), hi)
            nest = re.compile(r"\bCASE\b", re.I).search(nc, m.end(), e.start() if e else hi)
            e2 = re.compile(r"\bEND\b", re.I).search(nc, nest.end() if nest else m.end(), hi)
            end = (e2.start() if nest and e2 else e.start() if e else hi)
            add("case_else", m.start(), end, then=_expr(text[m.end():end]))
    for m in R_IN.finditer(nc, lo, hi):
        add("in_list", m.start(), m.end(), left=m.group("l"), negated=bool(m.group("n")), values=[v.strip() for v in split_top(m.group("v"))])
    for m in R_FN.finditer(nc, lo, hi):
        k = nc.find("(", m.start())
        e = balanced(nc, k)
        if e > 0:
            args = split_top(text[k + 1:e - 1])
            add("decode" if m.group("f").upper() == "DECODE" else "greatest_least" if m.group("f").upper() in ("GREATEST", "LEAST") else "nvl", m.start(), e, func=m.group("f").upper(), args=[_expr(a) for a in args],
                **({"default": _expr(args[-1])} if m.group("f").upper() != "DECODE" and len(args) > 1 else {"else": _expr(args[-1])} if len(args) % 2 == 0 else {}))
    for m in R_RET.finditer(nc, lo, hi):
        add("return_code", m.start(), m.end(), value=m.group("v"))
    for m in R_BIAS.finditer(nc, lo, hi):
        if int(m.group(2)) == 2 * int(m.group(1)):
            add("rounding", m.start(), m.end(), func="BIAS", style=f"round half up by adding {m.group(1)} (half of the divisor {m.group(2)}) before integer division")
    for m in R_ROUND.finditer(nc, lo, hi):
        fn = (m.group(1) or "CAST").upper()
        e = call(m) if m.group(1) else m.end() + 120
        args = split_top(nc[m.end():e - 1]) if m.group(1) else []
        style = {"ROUND": "round half away from zero (T-SQL/Oracle default)", "FLOOR": "toward negative infinity", "CEIL": "toward positive infinity", "CEILING": "toward positive infinity",
                 "TRUNC": "truncate toward zero", "CAST": "implicit round on cast to scale"}[fn]
        if fn == "ROUND" and len(args) > 2 and args[2].strip() not in ("0",):
            style = "truncate (ROUND with non-zero third argument)"
        if fn == "TRUNC" and len(args) > 1 and re.match(r"'(?i:[ymdhwq]+|year|month|day|ddd|iw)'", args[1].strip()):
            add("date", m.start(), e, func="TRUNC", note="date truncation")
            continue
        add("rounding", m.start(), e if m.group(1) else min(e, hi), func=fn, digits=args[1] if len(args) > 1 else None, style=style)
    ar = {}
    for m in R_ARITH.finditer(nc, lo, hi):
        n = m.group("n") or m.group("n2") or m.group("m")
        if n in ("0", "1", "0.0", "1.0"):
            continue
        a = max(nc.rfind(";", lo, m.start()), nc.rfind("\n", lo, m.start())) + 1
        ar.setdefault(a, [m.start(), m.end(), []])[2].append(f"{m.group('op') or m.group('op2') or '1+r'}{n}")
        ar[a][1] = m.end()
    for a, (st, en, consts) in ar.items():         # one item per statement: the whole expression, every constant/operator in it
        en = min([x for x in (nc.find(";", en, hi), nc.find("\n", en, hi)) if x >= 0] or [hi])
        st = a + len(nc[a:st]) - len(nc[a:st].lstrip())
        consts = [f"{o}{n}" for o, n in re.findall(r"([*/])\s*(\d+(?:\.\d+)?)(?![\w.])", nc[a:en]) if n not in ("0", "1", "0.0", "1.0")] or consts
        add("arithmetic", st if st < en else a, en, constants=consts, constant=consts[0][1:], op=consts[0][0])
    for m in R_DATE.finditer(nc, lo, hi):
        e = m.end()
        if nc[e:e + 1] == "(" and balanced(nc, e) > 0:
            e = balanced(nc, e)
        add("date", m.start(), e, func=(m.group(1) or "INTERVAL").upper())
    for m in R_ERR.finditer(nc, lo, hi):
        e = nc.find("\n", m.end(), hi)
        e = hi if e < 0 else e
        if m.group(1) and nc[m.end():m.end() + 1] == "(" or m.group(1) and nc[m.end():].lstrip()[:1] == "(":
            k = nc.find("(", m.end())
            e = balanced(nc, k) if balanced(nc, k) > 0 else e
        add("error", m.start(), e, func=(m.group(1) or m.group(0)).split()[0].upper(), code=(re.findall(r"-?\d{3,}|-\d+", text[m.start():e]) or [None])[0])
    from .trackb_plsql import FLOW_KINDS, extract_flow
    if not kinds or set(kinds) & set(FLOW_KINDS):
        out += extract_flow(text, nc, lo, hi, obj, f, kinds, starts)
    return out


def sql_rules(path, dialect="auto", kinds="", object=""):
    """Business-rule candidates from procedural SQL bodies with file:line and the exact expression text: comparisons with literals (>=, >, thresholds, BETWEEN), CASE/WHEN branches, rounding (ROUND/TRUNC/FLOOR/CEILING + style, casts to decimal), arithmetic constants (rates, day counts), date logic, error codes (RAISERROR/THROW/RAISE_APPLICATION_ERROR/RETURN -n). kinds=comma list of comparison,between,case_when,rounding,arithmetic,date,error,greatest_least plus the procedural-flow kinds flow_if,flow_elsif,flow_else,flow_for,flow_cursor_for,flow_while,flow_loop,flow_exit_when,handler (exception handlers: WHEN x THEN + action, codes raised),raise (RAISE_APPLICATION_ERROR code+message, RAISE, RAISERROR, THROW),assign (assignments/DECLARE defaults of literals),insert_returning (INSERT/UPDATE/DELETE ... RETURNING/OUTPUT ... INTO),pragma (AUTONOMOUS_TRANSACTION, EXCEPTION_INIT name->code),lock (FOR UPDATE),try_catch. object= substring filter."""
    ks = {k.strip() for k in kinds.split(",") if k.strip()}
    fs, notes = _sql_files(path)
    items, partial = [], False
    for f in fs:
        p = parse_sql(f, dialect)
        notes += p["notes"]
        if p["text"] is None:
            continue
        nc = p["nc"]
        units = [(o["name"], o["body_start"], o["end"]) for o in p["objects"] if o["kind"] in ("PROC", "FUNCTION", "VIEW", "TRIGGER")] or [("(script)", 0, len(nc))]
        for o in p["objects"]:      # package-level declarations (constants, exceptions, PRAGMA EXCEPTION_INIT): body_start up to the first member
            if o["kind"] in ("PACKAGE", "PACKAGE BODY"):
                firsts = [m["start"] for m in p["objects"] if m.get("package") == o["name"]] or [o["end"]]
                units.append((o["name"] + " (declarations)", o["body_start"], min(firsts + [o["end"]]) if o["kind"] == "PACKAGE BODY" else o["end"]))
        seen = set()
        for name, lo, hi in units:
            if object and object.lower() not in name.lower():
                continue
            for r in extract_rules(p["text"], nc, lo, hi, name, rel(f, path), ks, p["starts"]):
                k = (r["line"], r["kind"], r["expr"])
                if k not in seen:
                    seen.add(k)
                    items.append({**r, "expr": mask_text(r["expr"]), **({"statement": mask_text(r["statement"])} if r.get("statement") else {})})      # every text field of the item, not a chosen one
        if len(items) > 20000:
            partial = True
            notes.append("rule list capped at 20000")
            items = items[:20000]
            break
    items.sort(key=lambda r: (r["file"], r["line"]))
    return evidence("sql_rules", path, {"dialect": dialect, "kinds": kinds, "object": object}, f"{len(items)} rule candidates in {len(fs)} files", items,
                    [*notes, "candidates, not verified rules: every match is a pattern hit on source text (an '=' comparison needs an IF/WHEN/WHERE-style context)",
                     "expression text has whitespace collapsed"], partial)
