#!/usr/bin/env python3
"""Session 4 / Track B tests: sql_outline, sql_deps, sql_rules, script_outline, sched_jobs, config_read, bundle_map on synthetic fixtures
(tests/s4_fixtures) and hostile inputs. Prints PASS/FAIL lines; exit 1 on any FAIL.   Run: python tests/s4_trackb.py"""
import json, os, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp(prefix="lite-s4-"))
from lite.tools import dispatch, LOCAL

FX = ROOT / "tests" / "s4_fixtures"
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}".rstrip())


def full(r):
    return json.load(open(r["raw_output"]))


def items(r):
    return full(r).get("items", [])


def run(tool, **kw):
    return dispatch(tool, kw)


# ---- sql_outline
r = run("sql_outline", path=str(FX / "sql/tsql_bank.sql"))
o = {i["name"]: i for i in items(r)}
check("outline tsql: 8 objects", len(o) == 8, f"got {sorted(o)}")
acct = o["dbo.Account"]
check("outline tsql: table columns+types+pk", [c["name"] for c in acct["columns"]] == ["AcctId", "CustId", "Balance", "Status"] and acct["primary_key"] == ["AcctId"] or "PK_Account" in json.dumps(acct["constraints"]), str(acct.get("primary_key")))
check("outline tsql: fk + check constraint kept", any("references" in c for c in acct["columns"]) and any(k["kind"] == "check" for k in acct["constraints"]))
check("outline tsql: unique nonclustered index", o["IX_Account_Cust"]["unique"] and o["IX_Account_Cust"]["clustered"] == "NONCLUSTERED" and o["IX_Account_Cust"]["columns"] == ["CustId", "Status"])
check("outline tsql: view tables", o["dbo.vActive"]["view_tables"] == ["dbo.Account", "dbo.Customer"])
check("outline tsql: function params/returns", o["dbo.fnFee"]["returns"].startswith("DECIMAL") and o["dbo.fnFee"]["parameters"][1].get("default") == "1")
pp = {p["name"]: p for p in o["dbo.usp_PostInterest"]["parameters"]}
check("outline tsql: proc OUTPUT + default", pp["@Out"]["mode"] == "OUTPUT" and pp["@Rate"]["default"] == "0.015" and not any(i["name"].startswith("#") for i in o.values()))
check("outline tsql: trigger table/timing/events", (o["dbo.trg_Account_Audit"]["table"], o["dbo.trg_Account_Audit"]["timing"], o["dbo.trg_Account_Audit"]["events"]) == ("dbo.Account", "AFTER", ["INSERT", "UPDATE"]))
r = run("sql_outline", path=str(FX / "sql/plsql_bank.sql"))
o = {i["name"]: i for i in items(r)}
check("outline plsql: kinds", {k: v["kind"] for k, v in o.items()} == {"loan": "TABLE", "ix_loan_acct": "INDEX", "calc_penalty": "FUNCTION", "accrue_loans": "PROC", "trg_loan_bi": "TRIGGER"})
check("outline plsql: OUT param + trigger", [p["mode"] for p in o["accrue_loans"]["parameters"]] == ["IN", "OUT"] and o["trg_loan_bi"]["timing"] == "BEFORE" and o["trg_loan_bi"]["events"] == ["INSERT", "UPDATE"])
check("outline plsql: FK constraint", any("fk_loan_acct" in k["text"] for k in o["loan"]["constraints"]))
r = run("sql_outline", path=str(FX / "sql/broken.sql"))
check("outline invalid SQL -> partial=true, no crash", r.get("partial") is True and "error" not in r and len(items(r)) == 2)
check("outline kind filter", len(items(run("sql_outline", path=str(FX / "sql"), kind="trigger"))) == 2)

# ---- sql_deps
r = run("sql_deps", path=str(FX / "sql"))
d = {i["name"]: i for i in items(r) if i["kind"] != "graph"}
g = [i for i in items(r) if i["kind"] == "graph"][0]
p = d["dbo.usp_PostInterest"]
check("deps tsql: reads/writes", set(p["reads"]) >= {"dbo.Account", "dbo.vActive"} and set(p["writes"]) == {"dbo.Account", "dbo.AuditLog"}, str(p["writes"]))
check("deps tsql: calls (EXEC + function)", set(p["calls"]) == {"dbo.usp_Notify", "dbo.fnFee"} and p["temp_objects"] == ["#scratch"])
check("deps tsql: params used", set(p["params_used"]) == {"@AcctId", "@AsOf", "@Rate", "@Out"} and d["dbo.fnFee"]["params_unused"] == ["@tier"])
check("deps plsql: calls + pkg call + no self call", set(d["accrue_loans"]["calls"]) == {"calc_penalty", "audit_pkg.log_event"})
check("deps plsql: comma-join FROM + writes", set(d["accrue_loans"]["reads"]) == {"loan", "account"} and set(d["accrue_loans"]["writes"]) == {"loan", "loan_hist"})
check("deps: graph unresolved callee + table writers", "audit_pkg.log_event" in g["unresolved_callees"] and "dbo.usp_PostInterest" in g["table_writers"]["account"] and "dbo.trg_Account_Audit" in g["table_writers"]["auditlog"])
check("deps: trigger reads its table, view reads base tables", "dbo.Account" in d["dbo.trg_Account_Audit"]["reads"] and set(d["dbo.vActive"]["reads"]) == {"dbo.Account", "dbo.Customer"})

# ---- sql_rules
R = items(run("sql_rules", path=str(FX / "sql")))
def has(f, line, kind, sub):
    return any(x["file"] == f and x["line"] == line and x["kind"] == kind and sub in x["expr"] for x in R)
check("rules: threshold >= 100000 in CASE", has("tsql_bank.sql", 27, "comparison", "@bal >= 100000") and has("tsql_bank.sql", 27, "case_when", "THEN 2.50"))
check("rules: ROUND/FLOOR/TRUNC with style", has("tsql_bank.sql", 28, "rounding", "ROUND(@fee * 1.0825, 2)") and has("tsql_bank.sql", 43, "rounding", "FLOOR") and
      any(x["kind"] == "rounding" and x.get("func") == "TRUNC" and "truncate" in x["style"] for x in R))
check("rules: arithmetic constants (rate, 365 days)", has("tsql_bank.sql", 43, "arithmetic", "/ 365") and has("plsql_bank.sql", 14, "arithmetic", "* 0.04"))
check("rules: date logic", has("tsql_bank.sql", 41, "date", "DATEDIFF(day, DATEADD(month, -1, @AsOf), @AsOf)") and has("plsql_bank.sql", 29, "date", "ADD_MONTHS"))
check("rules: error codes", any(x["kind"] == "error" and x.get("code") == "-20042" for x in R) and has("tsql_bank.sql", 39, "error", "RETURN -2") and has("tsql_bank.sql", 38, "error", "RAISERROR"))
check("rules: call result comparison + exception handlers", has("plsql_bank.sql", 31, "comparison", "calc_penalty(30, r.principal) > 100") and has("plsql_bank.sql", 38, "error_handler", "OTHERS"))
check("rules: assignments are not comparisons", not any(x["kind"] == "comparison" and x["op"] == "=" and "SET" in x["expr"].upper() for x in R) and not has("plsql_bank.sql", 14, "comparison", ":="))
check("rules: kinds filter", {x["kind"] for x in items(run("sql_rules", path=str(FX / "sql"), kinds="rounding"))} == {"rounding"})

# ---- script_outline
r = run("script_outline", path=str(FX / "scripts"))
S = items(r)
net = {(x["file"], x["value"]) for x in S if x["kind"] == "net"}
check("script: urls/hosts/ports", ("eod_batch.sh", "https://reports.bank.example.com:8443/api/v1/upload") in net and ("eod_batch.sh", "dbprod01.bank.example.com") in net and ("load_gl.sh", "sqlhost02:1433") in net and ("nightly_backup.bat", "dbwin01.bank.example.com") in net)
gr = [x for x in S if x["kind"] == "graph"][0]
check("script: call graph edge + entry scripts", any(e["from"] == "eod_batch.sh" and e["to"] == "load_gl.sh" for e in gr["edges"]) and "load_gl.sh" not in gr["entry_scripts"] and "eod_batch.sh" in gr["entry_scripts"])
ex = {x["construct"] for x in S if x["kind"] == "exit" and x["file"] == "eod_batch.sh"}
check("script: exit-code handling", {"set -e", "trap", "$?", "exit 3", "|| exit"} <= ex, str(sorted(ex)))
check("script: variables/defaults/args", any(x["kind"] == "default" and x["name"] == "BASE_DIR" and x["default"] == "/opt/bank/eod" for x in S) and any(x["kind"] == "arg" and x["name"] == "$1" for x in S) and any(x["kind"] == "arg" and x.get("spec") == "d:v" for x in S))
check("script: files read/written", any(x["kind"] == "write" and x["path"] == "$LOG" for x in S) and any(x["kind"] == "read" and x["via"] == "cp" for x in S))   # heredoc facts are now reported (fix round 2); their body must not leak as commands: next check
check("script: heredoc body not parsed as commands", not any(x["kind"] == "command" and x["name"] in ("ssh", "somehost") for x in S))
check("script: batch labels/calls/errorlevel", any(x["kind"] == "label" and x["name"] == "fail" for x in S) and any(x["kind"] == "call" and x["script"].endswith("notify.bat") for x in S) and any(x["kind"] == "exit" and x["construct"] == "errorlevel" for x in S))
check("script: secret masked by default", "demo-not-a-real-secret" not in json.dumps(S) and "demopass" not in json.dumps(S))
S2 = items(run("script_outline", path=str(FX / "scripts"), reveal=True))
check("script: reveal shows it", "demo-not-a-real-secret" in json.dumps(S2))
check("script: section filter", {x["kind"] for x in items(run("script_outline", path=str(FX / "scripts"), section="net"))} == {"file", "net", "graph"})

# ---- sched_jobs
r = run("sched_jobs", path=str(FX / "sched"))
J = items(r)
jobs = {j["name"]: j for j in J if j["kind"] == "job"}
flags = [x for x in J if x["kind"] == "flag"]
check("sched: crontab 5 jobs + macros + invalid", len([j for j in jobs.values() if j["source"] == "cron"]) == 5 and any(f["type"] == "invalid_schedule" and f["line"] == 8 for f in flags) and jobs["cron:purge_logs.sh:7"]["schedule"]["cron"] == "0 0 * * *")
check("sched: cron env DB_PASSWORD masked", "demo-cron-not-secret" not in json.dumps(J))
check("sched: control-m predecessors via conditions", [p["job"] for p in jobs["EOD_LOAD_GL"]["predecessors"]] == ["EOD_EXTRACT"] and jobs["EOD_EXTRACT"]["host"] == "batchhost01" and jobs["EOD_LOAD_GL"]["command"] == "/opt/bank/eod/load_gl.sh")
check("sched: dangling condition/dependency", any(f["type"] == "dangling_condition" and f["condition"] == "CALENDAR_OK" for f in flags) and any(f["type"] == "dangling_dependency" and f["missing"] == "EOD_ARCHIVE_MISSING" for f in flags))
check("sched: cycle A->B->C->A", any(f["type"] == "cycle" and f["jobs"] == ["A", "B", "C"] for f in flags))
check("sched: autosys condition + dangling", [p["job"] for p in jobs["RECON_CUST"]["predecessors"]] == ["LOAD_CUST", "LOAD_ACCT"] and any(f.get("missing") == "LOAD_ACCT" for f in flags))
check("sched: resources + folder", jobs["EOD_EXTRACT"]["resources"][0]["name"] == "DB_CONN" and jobs["EOD_EXTRACT"]["folder"] == "EOD")

# ---- config_read
r = run("config_read", path=str(FX / "conf"))
C = items(r)
K = {(c["file"], c["key"]): c for c in C}
check("config: 6 formats parsed", {c["format"] for c in C} == {"ini", "properties", "yaml", "xml", "nginx", "dotenv"})
check("config: secrets masked", all(s not in json.dumps(C) for s in ("demo-ini-pass", "demo-prop-pass", "demo-yaml-key", "demo-xml-pass", "demo-env-pass", "demo-env-token", "demo-cs-pass", "demo-mq-pass")))
check("config: classes", "credential" in K[("app.ini", "database.password")]["classes"] and "connection_string" in K[("web.config", "configuration/connectionStrings/Core")]["classes"] and
      "port" in K[("app.ini", "database.port")]["classes"] and "timeout" in K[("app.properties", "retry.count")]["classes"] and "feature_flag" in K[("app.ini", "features.enable_wire_transfers")]["classes"] and
      "path" in K[("app.yaml", "server.tls.cert_path")]["classes"] and "host" in K[("app.yaml", "server.host")]["classes"])
check("config: file:line", K[("app.yaml", "server.port")]["line"] == 3 and K[("nginx.conf", "http/server/listen")]["line"] == 5 and K[("web.config", "configuration/appSettings/MaxRetries")]["line"] == 5 and K[("app.properties", "multi")]["value"] == "line one line two")
check("config: token_ttl is timeout not credential", K[("app.yaml", "auth.token_ttl")]["classes"] == ["timeout"] and K[("nginx.conf", "http/server/location /api//proxy_pass")]["value"].startswith("http://"))
check("config: reveal", "demo-ini-pass" in json.dumps(items(run("config_read", path=str(FX / "conf/app.ini"), reveal=True))))
check("config: kind filter", {c["key"] for c in items(run("config_read", path=str(FX / "conf"), kind="port"))} >= {"database.port", "server.port"})

# ---- bundle_map
r = run("bundle_map", path=str(FX))
B = items(r)
comp = {(c["symbol"].lower(), c["symbol_kind"]): c for c in B if c["kind"] == "component"}
inv = {i["file"]: i for i in B if i["kind"] == "file"}
check("bundle: inventory types/hash/size", inv["bin/bank-core.jar"]["type"] == "archive" and inv["bin/bank-core.jar"]["detail"]["format"] == "JAR" and len(inv["sql/tsql_bank.sql"]["sha256"]) == 64 and inv["scripts/nightly_backup.bat"]["type"] == "batch" and inv["sched/crontab"]["type"] == "sched:cron")
refs = lambda k: {x["file"] for x in comp[k]["referenced_in"]}
check("bundle: script referenced by scheduler and script", refs(("load_gl.sh", "script")) == {"sched/controlm.xml", "scripts/eod_batch.sh", "src/PaymentClient.java"} and refs(("eod_batch.sh", "script")) == {"sched/crontab"})
check("bundle: table referenced from jar and source", {"bin/bank-core.jar", "sql/plsql_bank.sql"} <= refs(("account", "table")) and "src/PaymentClient.java" in refs(("customer", "table")))
check("bundle: host/port/config key cross-refs", "bin/bank-core.jar" in refs(("dbprod01.bank.example.com", "host")) and "src/PaymentClient.java" in refs((":8443", "port")) and "src/PaymentClient.java" in refs(("paymentsserviceurl", "config_key")))
check("bundle: evidence lines", all(x["line"] for x in comp[("load_gl.sh", "script")]["referenced_in"]) and "text" in comp[("load_gl.sh", "script")]["referenced_in"][0])
check("bundle: file graph edge", any(e["from"] == "sched/crontab" and e["to"] == "scripts/eod_batch.sh" for e in [x for x in B if x["kind"] == "file_graph"][0]["edges"]))
check("bundle: secrets masked in snippets", "demo-env-pass" not in json.dumps(B))

# ---- budget + paging on every tool
for tool, kw in [("sql_outline", {"path": str(FX / "sql")}), ("sql_deps", {"path": str(FX / "sql")}), ("sql_rules", {"path": str(FX / "sql")}), ("script_outline", {"path": str(FX / "scripts")}),
                 ("sched_jobs", {"path": str(FX / "sched")}), ("config_read", {"path": str(FX / "conf")}), ("bundle_map", {"path": str(FX)})]:
    r = run(tool, **kw)
    n = 0
    while r.get("next_cursor") and n < 60:
        assert r["bytes_returned"] <= 8192, r["bytes_returned"]
        r = run("page", cursor=r["next_cursor"])
        n += 1
    check(f"budget+paging {tool}", r.get("bytes_returned", 0) <= 8192 and not r.get("error") and r.get("next_cursor") is None, f"pages={n + 1}")
check("tools registered", all(t in LOCAL for t in ("sql_outline", "sql_deps", "sql_rules", "script_outline", "sched_jobs", "config_read", "bundle_map")))
check("missing path -> structured error", run("sql_outline", path=str(FX / "nope"))["error"]["code"] == "not_found")

# ---- hostile
H = Path(tempfile.mkdtemp(prefix="s4-hostile-"))
big = "\n".join(f"CREATE PROCEDURE p{i} @a INT AS\nBEGIN\n IF @a > {i} UPDATE t{i % 50} SET x = ROUND(x * 1.0{i % 10}, 2) WHERE id = @a;\nEND\nGO" for i in range(60000))
(H / "huge.sql").write_text(big)
(H / "garbage.sql").write_bytes(os.urandom(200000))
(H / "garbage.sh").write_bytes(b"\x00\x01\x02" * 50000)
(H / "garbage.xml").write_bytes(b"<JOB JOBNAME=\x00\xff" * 100)
(H / "deep.sql").write_text("CREATE VIEW v AS SELECT " + "(" * 60000 + "1" + ")" * 60000 + " FROM t;\nCREATE TABLE d (a INT " + "(" * 30000 + ");")
(H / "script5mb.sh").write_text("#!/bin/sh\n" + "".join(f'X{i}=$(echo "$HOME/a{i}") && cp "$X{i}" /tmp/b{i} >> /var/log/l.log 2>&1 || exit {i % 9}\n' for i in range(70000)))
(H / "deep.xml").write_text("<JOBS>" + "<FOLDER>" * 20000 + "<JOB JOBNAME=\"X\" CMDLINE=\"x.sh\"/>" + "</FOLDER>" * 20000 + "</JOBS>")
(H / "bomb.xml").write_text('<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;"><!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;">]><JOBS><JOB JOBNAME="&c;" CMDLINE="x"/></JOBS>')
(H / "bomb.config").write_text('<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;">]><c><v>&b;</v></c>')
(H / "bomb.yaml").write_text("a: &a [x,x,x,x,x,x,x,x,x]\nb: &b [*a,*a,*a,*a,*a,*a,*a,*a,*a]\nc: &c [*b,*b,*b,*b,*b,*b,*b,*b,*b]\nd: &d [*c,*c,*c,*c,*c,*c,*c,*c,*c]\ne: [*d,*d,*d,*d,*d,*d,*d,*d,*d]\n")
(H / "deep.yaml").write_text("".join("  " * i + f"k{i}:\n" for i in range(3000)) + "  " * 3000 + "v: 1\n")
(H / "empty.sql").write_text("")
(H / "crontab").write_text("* * * * *\n" + "\x00garbage\n" + "99 99 99 99 99 cmd\n" + "@weird x\n")
(H / "oneline.conf").write_text("k=" + "v" * 3_000_000)
for fn, tool in [("huge.sql", "sql_outline"), ("huge.sql", "sql_deps"), ("huge.sql", "sql_rules"), ("garbage.sql", "sql_outline"), ("garbage.sql", "sql_rules"), ("deep.sql", "sql_outline"), ("deep.sql", "sql_deps"), ("deep.sql", "sql_rules"),
                 ("empty.sql", "sql_outline"), ("garbage.sh", "script_outline"), ("script5mb.sh", "script_outline"), ("garbage.xml", "sched_jobs"), ("deep.xml", "sched_jobs"),
                 ("bomb.xml", "sched_jobs"), ("crontab", "sched_jobs"), ("bomb.config", "config_read"), ("bomb.yaml", "config_read"), ("deep.yaml", "config_read"), ("oneline.conf", "config_read"), ("garbage.xml", "config_read")]:
    t = time.time()
    r = run(tool, path=str(H / fn))
    dt = time.time() - t
    ok = "error" not in r or r["error"]["code"] != "internal_error"
    check(f"hostile {fn} / {tool}", ok and r.get("bytes_returned", 0) <= 8192 and dt < 90, f"{dt:.1f}s partial={r.get('partial')} {r.get('error', {}).get('message', '')[:60]}")
r = run("sql_outline", path=str(H / "huge.sql"))
check("hostile huge.sql: object count + truncation noted", json.load(open(r["raw_output"]))["summary"].startswith("4194") or r["partial"] is True or r["page"]["total"] > 1000, r["summary"])
r = run("script_outline", path=str(H / "script5mb.sh"))
check("hostile 5MB script: truncation reported partial", r["partial"] is True and any("truncated" in l or "analysed first" in l for l in r["limitations"]), r["summary"])
r = run("sched_jobs", path=str(H / "bomb.xml"))
check("hostile entity bomb refused (no expansion)", "aaaaaaaaaaaaaaaaaaaa" not in json.dumps(full(r)) and r["partial"] is True)
r = run("bundle_map", path=str(H))
check("hostile bundle_map over hostile dir", "error" not in r and r["bytes_returned"] <= 8192, r["summary"][:100])
print(f"\n{'FAILED' if bad else 'ALL PASSED'}: {bad} failing")
sys.exit(1 if bad else 0)
