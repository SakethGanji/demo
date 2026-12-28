"""Track B scheduler definitions: sched_jobs parses crontab, Control-M style XML (any XML with JOB/TASK elements and INCOND/OUTCOND conditions or
explicit dependency elements) and Autosys JIL into one job graph; flags cycles, dangling dependencies/conditions, invalid schedules, duplicates."""
from __future__ import annotations
import re
from pathlib import Path
from .common import ToolError
from .trackb_common import evidence, files_under, mask_text, read_text, rel

RANGES = [("minute", 0, 59), ("hour", 0, 23), ("day_of_month", 1, 31), ("month", 1, 12), ("day_of_week", 0, 7)]
NAMES = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
         "sun": 0, "mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6}
MACROS = {"@yearly": "0 0 1 1 *", "@annually": "0 0 1 1 *", "@monthly": "0 0 1 * *", "@weekly": "0 0 * * 0", "@daily": "0 0 * * *", "@midnight": "0 0 * * *", "@hourly": "0 * * * *"}
SCHED_ATTRS = ("timefrom", "timeto", "days", "weekdays", "months", "dayscal", "weekscal", "confcal", "cron", "schedule", "interval", "cyclic", "time", "at", "monthdays", "retro", "maxwait")
ALIASES = {"name": ("jobname", "job_name", "name", "id"), "command": ("cmdline", "command", "cmd", "execute", "script", "program", "exec"),
           "host": ("nodeid", "node_id", "host", "agent", "node", "machine", "server"), "user": ("run_as", "runas", "user", "owner")}
DEP_TAGS = {"depends", "dependency", "predecessor", "after", "requires", "depends_on", "prerequisite"}


def _cron_field(f, lo, hi):
    for part in f.split(","):
        m = re.fullmatch(r"(\*|[\w-]+?)(?:-([\w]+))?(?:/(\d+))?", part.strip().lower())
        if not m:
            return False
        for g in (m.group(1), m.group(2)):
            if g and g != "*":
                v = NAMES.get(g, int(g) if g.isdigit() else None)
                if v is None or not lo <= v <= hi:
                    return False
        if m.group(3) and int(m.group(3)) == 0:
            return False
    return bool(f)


def _describe(f):
    mi, h, dom, mon, dow = f
    if mi.isdigit() and h.isdigit():
        t = f"{int(h):02d}:{int(mi):02d}"
        if dom == "*" and mon == "*" and dow == "*":
            return f"daily at {t}"
        if dom == "*" and mon == "*":
            return f"weekly (dow {dow}) at {t}"
        if mon == "*" and dow == "*":
            return f"monthly (day {dom}) at {t}"
        return f"at {t}, dom {dom}, month {mon}, dow {dow}"
    return "every minute" if f == ["*"] * 5 else f"minute {mi}, hour {h}, dom {dom}, month {mon}, dow {dow}"


def parse_cron(text, fname, system=None):
    jobs, flags = [], []
    env = {}
    for ln, raw in enumerate(text.split("\n"), 1):
        line = raw.strip().rstrip("\r")
        if not line or line.startswith("#"):
            continue
        em = re.match(r"([A-Za-z_]\w*)\s*=\s*(.*)$", line)
        if em and not re.match(r"[\d*@]", line):
            env[em.group(1)] = em.group(2).strip("\"'")
            continue
        t = line.split(None, 1)[0]
        if t in MACROS or t == "@reboot":
            fields, rest = (MACROS.get(t, "@reboot").split() if t != "@reboot" else ["@reboot"]), line.split(None, 1)[1] if len(line.split(None, 1)) > 1 else ""
        else:
            p = line.split(None, 5)
            if len(p) < 6:
                flags.append({"kind": "flag", "type": "unparsed_line", "file": fname, "line": ln, "text": mask_text(line)[:120]})
                continue
            fields, rest = p[:5], p[5]
        user = None
        sysmode = system if system is not None else "cron.d" in fname or "/etc/crontab" in fname
        if sysmode and rest.split(None, 1)[0:1] and len(rest.split(None, 1)) > 1:
            user, rest = rest.split(None, 1)
        bad = [RANGES[i][0] for i, f in enumerate(fields) if fields != ["@reboot"] and not _cron_field(f, RANGES[i][1], RANGES[i][2])]
        cmd = rest.strip()
        script = next((w for w in re.split(r"\s+|&&|;", cmd) if re.search(r"\.(sh|ksh|bash|py|pl|bat|cmd|jar)$|^/", w)), cmd.split(" ")[0] if cmd else "")
        name = f"cron:{Path(script).name or 'cmd'}:{ln}"
        sched = {"cron": " ".join(fields), "description": "at reboot" if fields == ["@reboot"] else _describe(fields) if not bad else None}
        jobs.append({"kind": "job", "source": "cron", "file": fname, "line": ln, "name": name, "command": mask_text(cmd)[:300], "script": script,
                     "schedule": sched, "user": user, "env": dict(env) if env else None, "predecessors": [], "conditions_out": []})
        if bad:
            flags.append({"kind": "flag", "type": "invalid_schedule", "file": fname, "line": ln, "job": name, "fields": bad, "text": " ".join(fields)})
    return jobs, flags


def _qdesc(expr):
    """Quartz cron (sec min hour dom month dow [year]) -> (description|None, [bad fields])."""
    f = expr.split()
    if len(f) not in (6, 7):
        return None, ["field_count"]
    names = ("second", "minute", "hour", "day_of_month", "month", "day_of_week", "year")
    bad = [names[i] for i, x in enumerate(f[:6]) if not re.fullmatch(r"[\w*?/,#LW-]+", x)]
    if (f[3] == "?") == (f[5] == "?"):
        bad.append("day_of_month/day_of_week: exactly one must be '?'")
    five = [f[1], f[2], f[3].replace("?", "*"), f[4], re.sub(r"\b([1-7])\b", lambda m: str(int(m.group(1)) - 1), f[5].replace("?", "*"))]
    try:
        d = _describe(five)
    except Exception:  # noqa
        d = None
    return ((f"second {f[0]}; " if f[0] not in ("0", "00") else "") + (d or " ".join(five))), bad


def parse_quartz(text, fname):
    """Quartz job-scheduling-data XML (jobs + cron/simple/calendar-interval triggers, job-data-map) -> job records, one per job with its triggers."""
    from defusedxml import ElementTree as ET
    from defusedxml.common import DefusedXmlException
    try:
        root = ET.fromstring(text)
    except (ET.ParseError, DefusedXmlException) as e:
        return [], [{"kind": "flag", "type": "xml_unparsed", "file": fname, "error": str(e)[:150]}]
    loc = lambda e: e.tag.split("}")[-1] if isinstance(e.tag, str) else ""
    ch = lambda e, n: next(((c.text or "").strip() for c in e if loc(c) == n), None)
    line = lambda tag, name: next((text.count("\n", 0, m.start()) + 1 for m in re.finditer(r"<(?:\w+:)?name>\s*" + re.escape(name or "") + r"\s*</", text)), 0)
    jobs, fl, trig = [], [], []
    for e in root.iter():
        if loc(e) in ("job", "job-detail") and ch(e, "name"):
            dm = {}
            for en in e.iter():
                if loc(en) == "entry":
                    k = ch(en, "key")
                    if k is not None:
                        dm[k] = ch(en, "value")
            jobs.append({"kind": "job", "source": "quartz", "file": fname, "line": line(loc(e), ch(e, "name")), "name": ch(e, "name"), "group": ch(e, "group") or "DEFAULT", "command": ch(e, "job-class"),
                         "description": ch(e, "description"), "durable": ch(e, "durability"), "recover": ch(e, "recover"), "job_data_map": {k: mask_text(v or "") for k, v in dm.items()} or None,
                         "schedule": None, "triggers": [], "predecessors": [], "conditions_out": []})
        elif loc(e) in ("cron", "simple", "calendar-interval") and ch(e, "name"):
            trig.append((loc(e), e))
    by = {(j["group"], j["name"]): j for j in jobs}
    for typ, e in trig:
        t = {"name": ch(e, "name"), "group": ch(e, "group") or "DEFAULT", "type": typ, "line": line(typ, ch(e, "name")),
             **{k: ch(e, k) for k in ("start-time", "end-time", "misfire-instruction", "priority", "calendar-name", "repeat-count", "repeat-interval", "repeat-interval-unit") if ch(e, k) is not None}}
        jn, jg = ch(e, "job-name"), ch(e, "job-group") or "DEFAULT"
        if typ == "cron":
            expr = ch(e, "cron-expression") or ""
            t["cron"], (t["description"], bad) = expr, _qdesc(expr)
            if bad:
                fl.append({"kind": "flag", "type": "invalid_schedule", "file": fname, "line": t["line"], "job": jn, "fields": bad, "text": expr})
        elif typ == "simple" and t.get("repeat-interval", "").isdigit():
            t["description"] = f"every {int(t['repeat-interval']) / 1000:g} s, repeat {t.get('repeat-count', '?')} (-1 = forever)"
        j = by.get((jg, jn))
        if j is None:
            fl.append({"kind": "flag", "type": "dangling_dependency", "job": t["name"], "missing": f"{jg}.{jn}", "file": fname, "line": t["line"], "note": "trigger points to a job that is not defined in this file"})
            continue
        j["triggers"].append(t)
    for j in jobs:
        if j["triggers"]:
            j["schedule"] = {"cron": j["triggers"][0].get("cron"), "description": j["triggers"][0].get("description")} if len(j["triggers"]) == 1 else {"triggers": len(j["triggers"])}
        else:
            fl.append({"kind": "flag", "type": "job_without_trigger", "job": j["name"], "file": fname, "line": j["line"], "note": "defined but no trigger references it (runs only if triggered programmatically)"})
    return jobs, fl


def parse_quartz_props(text, fname, fnames):
    items = []
    from .xmlsafe import is_secret_key
    for ln, raw in enumerate(text.split("\n"), 1):
        m = re.match(r"\s*(org\.quartz\.[\w.]+)\s*[=:]\s*(.*?)\s*$", raw)
        if m:
            v = "****" if is_secret_key(m.group(1)) and m.group(2) else mask_text(m.group(2))
            items.append({"key": m.group(1), "value": v, "line": ln})
    fl = []
    for it in items:
        if it["key"].endswith(".fileNames"):
            for n in it["value"].split(","):
                if n.strip() and Path(n.strip()).name.lower() not in fnames:
                    fl.append({"kind": "flag", "type": "plugin_file_not_scanned", "file": fname, "line": it["line"], "missing": n.strip(), "note": "referenced by the Quartz XML plugin but not among the scanned files"})
    return [{"kind": "scheduler_config", "source": "quartz.properties", "file": fname, "entries": items}], fl


def _attrs(e):
    return {k.lower(): v for k, v in e.attrib.items()}


def _first(a, keys):
    return next((a[k] for k in keys if a.get(k)), None)


def _sign(x):
    return "delete" if (x or "").strip().upper() in ("-", "DEL", "DELETE", "REMOVE") else "add"


JOB_ATTRS = ("timezone", "confirm", "maxrerun", "priority", "application", "group", "sub_application", "cyclic", "interval", "critical", "rerunmem", "description", "maxwait", "tasktype")
FOLDER_ATTRS = ("datacenter", "active_from", "active_till", "folder_order_method", "tasktype", "application")


def _on_actions(k, conds, shouts, others, forced):
    """One <ON CODE=..> element: its DOACTION/DOCOND/DOSHOUT/DOFORCEJOB children -> conditional condition changes, shouts, other actions, forced jobs."""
    code = _attrs(k).get("code") or _attrs(k).get("stmt")
    for da in k:
        t, a = da.tag.split("}")[-1].lower(), _attrs(da)
        act = (a.get("action") or t[2:] if t.startswith("do") else "").upper()
        if t == "docond" or act == "CONDITION":
            conds.append({"name": a.get("name"), "sign": _sign(a.get("sign")), "odate": a.get("odate"), "on": code})
        elif t == "doshout" or act == "SHOUT":
            shouts.append({"on": code, "dest": a.get("dest"), "urgency": a.get("urgency"), "message": a.get("message")})
        elif t == "doforcejob" or act == "FORCEJOB":
            forced.append({"job": a.get("name") or a.get("jobname"), "on": code})
        else:
            others.append({"on": code, "action": act or t, **{x: y for x, y in a.items() if x in ("name", "dest", "message", "maxrerun")}})


def parse_xml(text, fname):
    from defusedxml import ElementTree as ET
    from defusedxml.common import DefusedXmlException
    try:
        root = ET.fromstring(text)
    except (ET.ParseError, DefusedXmlException) as e:
        return [], [{"kind": "flag", "type": "xml_unparsed", "file": fname, "error": str(e)[:150]}]
    lines = {}
    for m in re.finditer(r"<(?:JOB|job|TASK|task)\b[^>]*?\b(?:JOBNAME|jobname|name|NAME|id|ID)\s*=\s*\"([^\"]+)\"", text):
        lines.setdefault(m.group(1), text.count("\n", 0, m.start()) + 1)
    jobs, stack, fl = [], [(root, None)], []
    while stack:                                  # iterative walk: deeply nested XML cannot hit the recursion limit
        e, folder = stack.pop()
        tag = e.tag.split("}")[-1].lower() if isinstance(e.tag, str) else ""
        a = _attrs(e)
        if "folder" in tag:
            folder = a.get("folder_name") or a.get("name") or folder
            fl.append({"kind": "folder", "name": folder, "file": fname, "attrs": {x: a[x] for x in FOLDER_ATTRS if x in a}})
        if tag in ("job", "task", "jobdef", "cron_job"):
            kids = list(e)
            ktag = lambda k: k.tag.split("}")[-1].lower()
            name = _first(a, ALIASES["name"])
            cmd = _first(a, ALIASES["command"]) or next(((k.text or "").strip() for k in kids if ktag(k) in ALIASES["command"]), None)
            if not cmd and a.get("file_name"):
                cmd = (a.get("mem_path") or a.get("memlib") or "") + "/" + a["file_name"]
            if not cmd and a.get("memname"):
                cmd = (a.get("mem_path") or a.get("memlib") or "") + "/" + a["memname"]
            preds, cin, cout, res = [], [], [], []
            ccond, shouts, others, forced = [], [], [], []
            for k in kids:
                ka, kt = _attrs(k), ktag(k)
                if kt == "incond":
                    cin.append({"name": ka.get("name"), "odate": ka.get("odate"), "and_or": ka.get("and_or")})
                elif kt == "outcond":
                    cout.append({"name": ka.get("name"), "sign": _sign(ka.get("sign")), "odate": ka.get("odate")})
                elif kt == "on":
                    _on_actions(k, ccond, shouts, others, forced)
                elif kt in ("quantitative", "control", "resource"):
                    res.append({"type": kt, **{x: y for x, y in ka.items() if x in ("name", "quant", "onfail", "type")}})
                elif kt in DEP_TAGS:
                    ref = ka.get("job") or ka.get("name") or ka.get("on") or ka.get("ref") or (k.text or "").strip()
                    if ref:
                        preds.append({"job": ref, "via": kt})
            for key in ("depends", "depends_on", "predecessor", "predecessors", "after", "requires"):
                for ref in re.split(r"[,;\s]+", a.get(key, "")):
                    if ref:
                        preds.append({"job": ref, "via": key})
            jobs.append({"kind": "job", "source": "controlm" if cin or cout or "jobname" in a else "xml", "file": fname, "line": lines.get(name, 0), "name": name or f"(unnamed:{len(jobs)})",
                         "command": mask_text(cmd or "")[:300] or None, "folder": folder, "host": _first(a, ALIASES["host"]), "user": _first(a, ALIASES["user"]),
                         "schedule": {k: a[k] for k in SCHED_ATTRS if k in a} or None, "predecessors": preds, "conditions_in": cin, "conditions_out": cout,
                         "resources": res or None, "task_type": a.get("tasktype"), "attrs": {x: a[x] for x in JOB_ATTRS if x in a and x != "tasktype"} or None,
                         "conditional_conditions": ccond or None, "shouts": shouts or None, "other_actions": others or None, "forces_jobs": forced or None})
        for k in reversed(list(e)):
            stack.append((k, folder))
    return jobs, fl


_COND = re.compile(r"\b(s|success|f|failure|d|done|t|terminated|n|notrunning|e|exitcode|v)\(\s*([\w.\-$]+)", re.I)


def parse_jil(text, fname):
    jobs, cur = [], None
    for ln, raw in enumerate(text.split("\n"), 1):
        line = raw.strip()
        if not line or line.startswith("/*") or line.startswith("#"):
            continue
        for k, v in re.findall(r"(\w+)\s*:\s*(.*?)(?=\s+\w+\s*:\s|$)", line) if line.lower().startswith(("insert_job", "update_job")) else [tuple(re.split(r"\s*:\s*", line, 1))] if ":" in line else []:
            k = k.lower()
            if k in ("insert_job", "update_job"):
                cur = {"kind": "job", "source": "autosys", "file": fname, "line": ln, "name": v.strip(), "predecessors": [], "conditions_out": [], "schedule": {}, "command": None}
                jobs.append(cur)
            elif cur is not None:
                if k == "command":
                    cur["command"] = mask_text(v.strip())[:300]
                elif k == "machine":
                    cur["host"] = v.strip()
                elif k == "owner":
                    cur["user"] = v.strip()
                elif k == "box_name":
                    cur["box"] = v.strip()
                elif k == "job_type":
                    cur["task_type"] = v.strip()
                elif k == "condition":
                    cur["predecessors"] = [{"job": n, "state": {"s": "success", "f": "failure", "d": "done", "t": "terminated", "n": "notrunning"}.get(s.lower()[:1], s.lower()), "via": "condition"} for s, n in _COND.findall(v)]
                elif k in ("date_conditions", "days_of_week", "start_times", "start_mins", "run_calendar", "run_window", "timezone", "exclude_calendar"):
                    cur["schedule"][k] = v.strip()
    return jobs, []


def _cycles(nodes, edges):
    """Iterative Tarjan SCC; returns SCCs with >1 node or a self-loop."""
    idx, low, on, st, out, c = {}, {}, set(), [], [], [0]
    adj = {n: [] for n in nodes}
    for a, b in edges:
        adj.setdefault(a, []).append(b)
    for r in list(adj):
        if r in idx:
            continue
        work = [(r, iter(adj[r]))]
        idx[r] = low[r] = c[0]; c[0] += 1; st.append(r); on.add(r)
        while work:
            v, it = work[-1]
            for w in it:
                if w not in adj:
                    continue
                if w not in idx:
                    idx[w] = low[w] = c[0]; c[0] += 1; st.append(w); on.add(w)
                    work.append((w, iter(adj[w])))
                    break
                if w in on:
                    low[v] = min(low[v], idx[w])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == idx[v]:
                    comp = []
                    while True:
                        w = st.pop(); on.discard(w); comp.append(w)
                        if w == v:
                            break
                    if len(comp) > 1 or v in adj[v]:
                        out.append(sorted(comp))
    return out


def sched_jobs(path, system=False, reveal=False):
    """Scheduler definitions -> job graph. Parses Quartz job-scheduling-data XML (jobs, job-data-map, cron/simple triggers with human-readable cron, trigger->job link, triggers pointing at missing jobs) and quartz.properties (scheduler/threadpool/jobstore/plugin keys; plugin XML files cross-checked), crontab (incl. @macros, env lines, system-crontab user column), Control-M style XML (JOB/TASK elements: command, node, owner, schedule attributes, INCOND/OUTCOND conditions, quantitative/control resources, explicit dependency elements) and Autosys JIL. Items: job records with file:line, then flags (cycle, dangling_condition, dangling_dependency, invalid_schedule, duplicate_job, unparsed_line) and a final graph item (edges, roots, leaves). system=true forces the system-crontab user column."""
    fs, notes = files_under(path, None)
    jobs, flags, unk = [], [], []
    for f in fs:
        text, nn = read_text(f)
        notes += nn
        if text is None:
            unk.append(rel(f, path))
            continue
        fn = rel(f, path)
        head = text.lstrip()[:400]
        if head.startswith("<") and re.search(r"<(?:\w+:)?job-scheduling-data\b|quartz-scheduler\.org", text[:3000]):
            j, fl = parse_quartz(text, fn)
        elif re.search(r"(?m)^[ \t]*org\.quartz\.\w", text) and not head.startswith("<"):
            j, fl = parse_quartz_props(text, fn, {x.name.lower() for x in fs})
        elif head.startswith("<"):
            j, fl = parse_xml(text, fn)
            empty = [x for x in j if x["name"].startswith("(unnamed:") and not x.get("command") and not x.get("schedule")]
            if empty:
                j = [x for x in j if x not in empty]
                fl.append({"kind": "flag", "type": "empty_job_records_suppressed", "file": fn, "count": len(empty), "note": "job-like XML elements without a name, command or schedule were not reported as jobs; the XML dialect may be unsupported (use archive_resources/config_read to read it)"})
        elif re.search(r"(?im)^[ \t]*insert_job\s*:", text):
            j, fl = parse_jil(text, fn)
        elif re.search(r"(?m)^[ \t]*(?:@\w+|[\d*][\w*/,-]*\s+[\d*][\w*/,-]*\s+[\d*?][\w*/,-]*\s+[\w*?][\w*/,-]*\s+[\w*?][\w*/,-]*)\s+\S", text) or f.name.lower() in ("crontab", "cron") or "cron" in f.parent.name.lower():
            j, fl = parse_cron(text, fn, system or None)
        else:
            if len(fs) == 1:
                notes.append(f"{fn}: not recognised as crontab, XML or JIL")
            continue
        jobs += j
        flags += fl
    cfgs = [x for x in jobs if x.get("kind") == "scheduler_config"]
    jobs = [x for x in jobs if x.get("kind") != "scheduler_config"]
    by_name, edges, flags_g = {}, [], []
    for j in jobs:
        if j["name"] in by_name and j["source"] != "cron":
            flags_g.append({"kind": "flag", "type": "duplicate_job", "job": j["name"], "file": j["file"], "line": j["line"], "also": by_name[j["name"]]["file"]})
        by_name.setdefault(j["name"], j)
    providers, deleters = {}, {}          # condition name -> [(job, conditional, on_code)] / [job]
    for j in jobs:
        for c in j.get("conditions_out") or []:
            if c.get("name"):
                (providers if c["sign"] == "add" else deleters).setdefault(c["name"], []).append((j["name"], False, None) if c["sign"] == "add" else j["name"])
        for c in j.get("conditional_conditions") or []:     # <ON CODE=..><DOACTION ACTION=CONDITION ..>: a fallback/branch condition, only set when that code happens
            if c.get("name"):
                (providers if c["sign"] == "add" else deleters).setdefault(c["name"], []).append((j["name"], True, c["on"]) if c["sign"] == "add" else j["name"])
    for j in jobs:
        mine = {c["name"] for c in j.get("conditions_out") or [] if c["sign"] == "delete"}
        for c in j.get("conditions_in") or []:
            provs = [p for p in providers.get(c["name"], []) if p[0] != j["name"]]
            cross = (c.get("odate") or "").upper() in ("PREV", "NEXT")
            if c["name"] in mine:
                c["consume_and_reset"] = True        # INCOND + OUTCOND(-) on the same name: consumes the condition, it is not a dependency on itself
            if provs:
                for p, cond, on in provs:
                    e = {"from": p, "to": j["name"], "via": f"condition {c['name']}"}
                    if cond:
                        e.update(label="conditional", on=on)
                    if cross:
                        e["cross_day"] = c.get("odate").upper()
                    edges.append(e)
                    j["predecessors"].append({k: v for k, v in e.items() if k not in ("from", "to")} | {"job": p})
            elif not providers.get(c["name"]):
                flags_g.append({"kind": "flag", "type": "dangling_condition", "job": j["name"], "condition": c["name"], "file": j["file"], "line": j["line"],
                                "note": "no job in the scanned files adds this condition (not even conditionally via ON/DO); may be external/manual"})
        for fj in j.get("forces_jobs") or []:
            if fj["job"]:
                edges.append({"from": j["name"], "to": fj["job"], "via": "force job", "label": "conditional", "on": fj["on"]})
        for p in j["predecessors"]:
            if (p.get("via") or "").startswith("condition"):      # conditions were already resolved to edges above (Autosys keeps via='condition' with a state)
                if "state" not in p:
                    continue
            if p["job"] in by_name:
                e = {"from": p["job"], "to": j["name"], "via": p.get("via")}
                if p.get("state") and p["state"] not in ("success", "done"):
                    e.update(label="conditional", on=p["state"])
                edges.append(e)
            else:
                flags_g.append({"kind": "flag", "type": "dangling_dependency", "job": j["name"], "missing": p["job"], "file": j["file"], "line": j["line"]})
        if j.get("box") and j["box"] not in by_name:
            flags_g.append({"kind": "flag", "type": "dangling_dependency", "job": j["name"], "missing": j["box"], "file": j["file"], "line": j["line"], "note": "box_name"})
    have = {(e["from"], e["to"]) for e in edges if e["via"] != "force job"}
    edges = [e for e in edges if e["via"] != "force job" or (e["from"], e["to"]) not in have]     # a forced job that is also reached via its condition is one edge
    for comp in _cycles(by_name, [(e["from"], e["to"]) for e in edges if not e.get("label") and not e.get("cross_day")]):
        flags_g.append({"kind": "flag", "type": "cycle", "jobs": comp, "note": "unconditional same-day edges only; conditional (ON/DO) and ODATE PREV/NEXT edges are not part of a cycle"})
    names = sorted(set(providers) | set(deleters) | {c["name"] for j in jobs for c in j.get("conditions_in") or []})
    conds = {"kind": "conditions", "note": "add/delete semantics per condition name", "conditions": [
        {"name": n, "added_by": sorted({p[0] for p in providers.get(n, []) if not p[1]}) or None, "conditionally_added_by": sorted({f"{p[0]} (on {p[2]})" for p in providers.get(n, []) if p[1]}) or None,
         "deleted_by": sorted(set(deleters.get(n, []))) or None, "consumed_by": sorted({j["name"] for j in jobs for c in j.get("conditions_in") or [] if c["name"] == n}) or None} for n in names]} if names else None
    tos, froms = {e["to"] for e in edges}, {e["from"] for e in edges}
    graph = {"kind": "graph", "jobs": len(jobs), "edges": edges, "roots": sorted(set(by_name) - tos), "leaves": sorted(set(by_name) - froms)}
    items = [*cfgs, *jobs, *flags, *flags_g, *([conds] if conds else []), graph]
    if not reveal:
        for j in jobs:
            j["env"] = {k: mask_text(v) if not re.search(r"(?i)pass|secret|token|key", k) else "****" for k, v in (j.get("env") or {}).items()} or None
    kinds = {}
    for x in flags + flags_g:
        if x["kind"] == "flag":
            kinds[x["type"]] = kinds.get(x["type"], 0) + 1
    return evidence("sched_jobs", path, {"system": system, "reveal": reveal}, f"{len(jobs)} jobs, {len(edges)} dependency edges, flags: {kinds or 'none'}", items,
                    [*notes, "dependencies come from explicit conditions/dependency elements only; cron jobs have no declared dependencies",
                     "conditions: INCOND/OUTCOND sign + (add) / - (delete); ON/DOACTION CONDITION edges carry label=conditional (+ the ON code) and never count toward cycles; ODATE PREV/NEXT edges carry cross_day; calendars, Autosys lookbacks and box semantics are listed, not evaluated"], bool(unk) or any(f.get("type") in ("xml_unparsed", "unparsed_line") for f in flags), unk)
