"""Track B bundle_map: inventory + cross-reference of a directory of delivered artifacts of mixed types (SQL, scripts, schedules, configs, source,
archives, binaries). The cross-reference is a plain string match of *defined symbols* (SQL object names, script names, scheduler job names,
config keys/hosts/ports/databases, class names) against identifier tokens of every other artifact, each hit cited with file:line."""
from __future__ import annotations
import re, zipfile
from pathlib import Path
from .common import cap_list, sha256_file
from .trackb_common import MAX_READ, blank, evidence, files_under, mask_text, read_text, rel
from .trackb_config import CONF_EXT, CONF_NAMES, classify, parse_config
from .trackb_sched import parse_cron, parse_jil, parse_xml
from .trackb_shell import SCRIPT_EXT, analyse_script
from .trackb_sql import parse_sql, simple

GENERIC = {"name", "value", "type", "path", "host", "port", "user", "password", "timeout", "debug", "level", "mode", "enabled", "data", "test", "main", "status", "date", "file",
           "default", "version", "server", "number", "message", "service", "config", "string", "object", "class", "table", "index", "count", "error", "result", "input", "output",
           "master", "model", "begin", "end", "select", "update", "insert", "delete", "create", "return", "script", "daily", "weekly", "false", "true", "null", "localhost"}
SRC_EXT = {".java", ".cs", ".vb", ".c", ".cpp", ".h", ".hpp", ".py", ".js", ".ts", ".go", ".rb", ".php", ".pl", ".cbl", ".cob", ".pas", ".groovy", ".scala", ".kt", ".jsp", ".aspx", ".asp"}
ZIP_EXT = {".jar", ".war", ".ear", ".zip", ".nupkg", ".apk"}
WORD, DOTTED = re.compile(r"[A-Za-z_][\w$]*"), re.compile(r"[\w$.-]{3,}")
PORT = re.compile(r"(?:port\W{0,4}|:)(\d{2,5})\b", re.I)
STR = re.compile(rb"[\x20-\x7e]{5,}")
CAP_TOKENS = 4_000_000


def _tokens(text, idents, dotted, ports):
    idents.update(w.lower() for w in WORD.findall(text))
    for d in DOTTED.findall(text):
        d = d.strip(".-").lower()
        dotted.add(d)
        if "." in d:
            idents.update(WORD.findall(d))
    ports.update(int(p) for p in PORT.findall(text) if int(p) < 65536)


def sniff(f, head):
    ext = f.suffix.lower()
    if head[:4] == b"\x7fELF" or head[:2] == b"MZ" or head[:4] in (b"\xca\xfe\xba\xbe", b"\xcf\xfa\xed\xfe"):
        return "binary"
    if head[:2] == b"PK" or ext in ZIP_EXT:
        return "archive"
    return "?"


def text_type(f, text):
    ext, n = f.suffix.lower(), f.name.lower()
    s = text.lstrip()[:600]
    if ext in (".sql", ".prc", ".fnc", ".trg", ".pks", ".pkb", ".ddl", ".vw", ".pls", ".plsql", ".tab") or re.search(r"(?im)^[ \t]*CREATE\s+(OR\s+REPLACE\s+)?(TABLE|VIEW|PROC|FUNCTION|TRIGGER|INDEX|PACKAGE)\b", text[:20000]):
        return "sql"
    if ext in (".bat", ".cmd"):
        return "batch"
    if ext in SCRIPT_EXT or s.startswith("#!"):
        return "shell"
    if re.search(r"(?im)^[ \t]*insert_job\s*:", text[:20000]):
        return "sched:autosys"
    if s.startswith("<") and re.search(r"(?i)<(job|task)\b[^>]*(jobname|cmdline|command)", text[:200000]):
        return "sched:xml"
    if n in ("crontab", "cron") or "cron" in f.parent.name.lower() and ext == "" or re.search(r"(?m)^[ \t]*(?:@\w+|[\d*/,-]+\s+[\d*/,-]+\s+[\d*/,?-]+\s+[\w*/,?-]+\s+[\w*/,?-]+)\s+/\S+", text[:20000]):
        return "sched:cron"
    if ext in CONF_EXT or n in CONF_NAMES or n.startswith(".env"):
        return "config"
    if ext in SRC_EXT:
        return "source"
    if ext == ".json":
        return "json"
    return "text"


RECOMMEND = {"shell": ["script_outline", "script_secrets", "sched_jobs"], "batch": ["script_outline", "script_secrets"], "sql": ["sql_outline", "sql_deps", "sql_rules", "sql_seed", "script_secrets"],
             "config": ["config_read", "script_secrets"], "json": ["config_read"], "source": ["strings_scan", "script_secrets"], "text": ["strings_scan", "script_secrets"],
             "archive": ["archive_list", "archive_resources", "java_strings", "strings_scan"], "binary": ["identify", "strings_scan", "elf_info", "pe_info", "native_info"],
             "sched": ["sched_jobs", "script_secrets"], "binary-unknown": ["strings_scan"]}


def _rec(t):
    return RECOMMEND.get(t) or (RECOMMEND["sched"] if str(t).startswith("sched") else ["strings_scan"])


def bundle_map(path, max_refs=8, reveal=False, reveal_keys=""):
    """Entry point for a delivered system: inventory of every file (relative path, type via identify for binaries / content sniffing for text, size, sha256) and a component map: for each defined symbol (SQL tables/views/procs/functions/triggers, scripts, scheduler jobs, config keys, hosts, ports, databases, class names incl. jar entries) the artifacts that reference it, with file:line evidence; plus a file->file reference graph. Simple string cross-reference, not data-flow."""
    from .masking import set_reveal_keys
    set_reveal_keys(reveal_keys)
    fs, notes = files_under(path, None)
    inv, sym, toks, texts, unk = [], {}, {}, {}, []
    partial, caps = False, []     # caps: machine-readable record of every limit that cut data

    def define(kind, name, f, line):
        if not name or len(name) < 4 or name.lower() in GENERIC or kind == "host" and not re.search(r"[\d.]", name):
            return
        sym.setdefault((kind, name.lower()), {"symbol": name, "symbol_kind": kind, "defined_in": []})["defined_in"].append({"file": f, "line": line})

    for f in fs:
        rf = rel(f, path)
        try:
            with open(f, "rb") as fh:
                head = fh.read(4096)
            size = f.stat().st_size
            row = {"kind": "file", "file": rf, "size": size, "sha256": sha256_file(f)}
        except Exception as e:          # noqa
            unk.append(rf)
            inv.append({"kind": "file", "file": rf, "type": "unreadable", "error": str(e)[:80]})
            continue
        t, idents, dotted, ports = sniff(f, head), set(), set(), set()
        if t in ("binary", "archive"):
            row["type"] = t
            try:
                from .identify import identify_file
                info = identify_file(f)[0]
                row["detail"] = {k: info[k] for k in ("format", "runtime", "machine") if info.get(k)}
            except Exception:           # noqa - too large/unsupported: keep inventory row
                row["detail"] = {"note": "identify unavailable (size or format)"}
            budget = 32 << 20
            if t == "archive" and zipfile.is_zipfile(f):
                try:
                    with zipfile.ZipFile(f) as z:
                        for i, e in enumerate(cap_list(z.infolist(), 3000, f"{rf} archive entries scanned", caps)):
                            nm = e.filename
                            _tokens(nm.replace("/", " ").replace(".class", ""), idents, dotted, ports)
                            if nm.endswith(".class") and not nm.endswith("package-info.class"):
                                define("class", nm.rsplit("/", 1)[-1][:-6].split("$")[0], rf, 0)
                            if e.is_dir() or budget <= 0 or e.file_size > (8 << 20) or nm.lower().endswith((".png", ".jpg", ".gif", ".jar", ".ico")):
                                continue
                            data = z.open(e).read(2 << 20)
                            budget -= len(data)
                            _tokens(" ".join(m.decode("latin1") for m in STR.findall(data)), idents, dotted, ports)
                except Exception as ex:   # noqa - corrupt archive
                    notes.append(f"{rf}: archive not fully read ({type(ex).__name__})")
                    partial = True
            else:
                with open(f, "rb") as fh:
                    _tokens(" ".join(m.decode("latin1") for m in STR.findall(fh.read(8 << 20))), idents, dotted, ports)
        else:
            text, nn = read_text(f)
            notes += nn
            if text is None:
                row["type"] = "binary-unknown"
                inv.append(row)
                unk.append(rf)
                continue
            t = text_type(f, text)
            row["type"] = t
            texts[rf] = text if len(text) < 1_500_000 else None
            _tokens(text[:CAP_TOKENS], idents, dotted, ports)
            try:
                if t == "sql":
                    p = parse_sql(f)
                    for o in p["objects"]:
                        if o["kind"] != "INDEX":
                            define(o["kind"].lower().replace("package body", "package"), simple(o["name"]), rf, o["line"])
                    row["detail"] = {"objects": len(p["objects"]), "dialect": p["dialect"]}
                elif t in ("shell", "batch"):
                    define("script", f.name, rf, 1)
                    a = analyse_script(f, text)
                    for x in a["facts"]:
                        if x["kind"] == "net":
                            v = x["value"]
                            hm = re.search(r"://(?:[^@/]*@)?([\w.-]+)", v) or re.match(r"(?:[\w.-]+@)?([\w.-]+)", v)
                            if hm and x["type"] != "port":
                                define("host", hm.group(1), rf, x["line"])
                            for pm in re.findall(r":(\d{2,5})\b", v) + ([v] if x["type"] == "port" else []):
                                define("port", ":" + pm, rf, x["line"])
                    row["detail"] = {"script_type": a["kind"], "lines": a["lines"]}
                elif t.startswith("sched"):
                    jobs, _ = (parse_jil if t.endswith("autosys") else parse_xml if t.endswith("xml") else parse_cron)(text, rf)
                    for j in jobs:
                        if j["source"] != "cron":
                            define("job", j["name"], rf, j["line"])
                        if j.get("host"):
                            define("host", j["host"], rf, j["line"])
                    row["detail"] = {"jobs": len(jobs)}
                elif t == "config":
                    ents, fmt, _p = parse_config(f, text)
                    for ln, k, v in cap_list(ents, 5000, f"{rf} config entries scanned", caps):
                        cl = classify(k, v)
                        last = re.split(r"[./@\[\]]+", k)[-1]
                        if "host" in cl and "url" not in cl:
                            define("host", v.strip().split(":")[0].split()[0], rf, ln)
                        if "port" in cl:
                            define("port", ":" + re.search(r"\d+", v).group(), rf, ln) if re.search(r"\d+", v) else None
                        if "connection_string" in cl or "url" in cl:
                            for hm in re.findall(r"(?i)(?:server|data source|host)\s*=\s*([\w.\\-]+)|://(?:[^@/]*@)?([\w.-]+)|@//?([\w.-]+)", v):
                                define("host", next(h for h in hm if h).split("\\")[0], rf, ln)
                            for d in re.findall(r"(?i)(?:database|initial catalog)\s*=\s*([\w.-]+)", v):
                                define("database", d, rf, ln)
                        if len(last) >= 6 and not re.fullmatch(r"\d+|\w{1,5}", last) and k.count("[") == 0:
                            define("config_key", last, rf, ln)
                    row["detail"] = {"format": fmt, "keys": len(ents)}
                elif t == "source":
                    for m in re.finditer(r"\b(?:class|interface|enum|struct)\s+([A-Z]\w+)", text[:CAP_TOKENS]):
                        define("class", m.group(1), rf, text.count("\n", 0, m.start()) + 1)
            except Exception as ex:      # noqa - one bad artifact never blocks the map
                row["detail"] = {**row.get("detail", {}), "parse_error": f"{type(ex).__name__}: {str(ex)[:60]}"}
                partial = True
        toks[rf] = (idents, dotted, ports)
        inv.append(row)

    def hit(rf, s):
        idents, dotted, ports = toks[rf]
        n = s["symbol"].lower()
        if s["symbol_kind"] == "port":
            return int(n[1:]) in ports
        if s["symbol_kind"] == "host" or "." in n:
            return n in dotted or n in idents
        return n in idents

    comps, edges, cache = [], {}, {}
    for (kind, name), s in sym.items():
        defs = {d["file"] for d in s["defined_in"]}
        refs = []
        for rf in toks:
            if rf in defs or not hit(rf, s):
                continue
            line, snip = None, None
            txt = texts.get(rf)
            if txt is not None and len(refs) < max_refs:
                pat = (r"(?<![\w$])" + re.escape(s["symbol"]) + r"(?![\w$])") if kind != "port" else re.escape(s["symbol"]) + r"\b|port\W{0,4}" + s["symbol"][1:] + r"\b"
                m = re.search(pat, txt, re.I)
                if m:
                    line = txt.count("\n", 0, m.start()) + 1
                    snip = mask_text(txt[txt.rfind("\n", 0, m.start()) + 1:(txt.find("\n", m.end()) if txt.find("\n", m.end()) >= 0 else len(txt))].strip(), reveal)[:160]
            refs.append({"file": rf, "line": line, **({"text": snip} if snip else {})})
            for d in defs:
                edges.setdefault((rf, d), set()).add(s["symbol"])
        s["referenced_in"] = refs
        s["ref_count"] = len(refs)
        comps.append(s)
    for s in comps:
        s["referenced_in"] = s["referenced_in"][:max_refs]
        s["defined_in"] = s["defined_in"][:5]
    used = sorted([s for s in comps if s["ref_count"]], key=lambda s: (-s["ref_count"], s["symbol"].lower()))
    unref = {}
    for s in comps:
        if not s["ref_count"]:
            unref.setdefault(s["symbol_kind"], []).append(s["symbol"])
    types = {}
    for r in inv:
        types[r["type"]] = types.get(r["type"], 0) + 1
    items = [{"kind": "summary", "files": len(inv), "types": types, "symbols_defined": len(comps), "symbols_cross_referenced": len(used)},
             {"kind": "recommendations", "by_type": {t: _rec(t) for t in sorted(types)}, "note": "next tools per artifact type; script_secrets lists hard-coded credentials in any script-like or text file"},
             {"kind": "file_graph", "edges": [{"from": a, "to": b, "via": sorted(v)[:12]} for (a, b), v in sorted(edges.items())]},
             *({"kind": "component", **s} for s in used),
             {"kind": "unreferenced_symbols", "by_kind": {k: sorted(set(v))[:100] for k, v in unref.items()}},
             *({**r, "recommended_tools": _rec(r["type"])} for r in inv)]
    return evidence("bundle_map", path, {"max_refs": max_refs, "reveal": reveal, "reveal_keys": reveal_keys}, f"{len(inv)} artifacts ({', '.join(f'{v} {k}' for k, v in sorted(types.items()))}); {len(used)}/{len(comps)} symbols referenced across files", items,
                    [*notes, "matching is by identifier token (case-insensitive), so common words used as table/column/script names can produce false references",
                     "binaries/archives are matched by printable strings (archives: entry names + first 2 MB of each entry, 32 MB budget), not decompiled", f"symbols shorter than 4 chars or generic words are ignored"],
                    partial or bool(unk), unk, partial_reasons=caps)
