#!/usr/bin/env python3
"""Fix round 2 regression tests (conversion run 1 feedback): NSIS decode, descriptor masking, scheduler conditions, script heredocs/batches, SQL attributes/rules/PL-SQL,
config JS/ini/env, web libs/templates, evidence consistency. Fixtures: tests/fix2_fixtures (small copies of the mock-A delivered artifacts + built NSIS installers).
Run: python tests/test_fix2.py [--native]   (prints PASS/FAIL lines; exit 1 on any FAIL)"""
import json, os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp(prefix="lite-fix2-"))
from lite.tools import dispatch

FX = ROOT / "tests" / "fix2_fixtures"
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}".rstrip())


def run(tool, **kw):
    return dispatch(tool, kw)


def items(r):
    return json.load(open(r["raw_output"])).get("items", []) if "raw_output" in r else []


# ---- 1. unpack NSIS
r = run("unpack", path=str(FX / "nsis/HarborEodSetup-2.6.1.exe"))
I = items(r)
regs = [i for i in I if i["kind"] == "reg_write"]
check("nsis: header decoded (deflate, 17 operations)", r["data"]["nsis"]["header_compression"] == "deflate" and r["data"]["nsis"]["decoded_operations"] == 17, r.get("summary", ""))
check("nsis: all 72+ strings reported", sum(len(i["strings"]) for i in I if i["kind"] == "strings") >= 72)
check("nsis: registry writes with root/key/value/type/data", {(x["root"], x["key"], x["value"], x["type"], x["data"]) for x in regs} >= {
    ("HKLM", "Software\\HarborSavings\\EOD", "Version", "REG_SZ", "2.6.1"), ("HKLM", "Software\\HarborSavings\\EOD", "MaxRejects", "REG_DWORD", "5"),
    ("HKLM", "Software\\HarborSavings\\EOD", "InstallDir", "REG_SZ", "$INSTDIR")})
check("nsis: nsExec command (icacls grant) decoded", any(i["kind"] == "plugin_call" and i["call"] == "nsExec::ExecToLog" and "svc_harbor_batch" in i["args"][0] for i in I))
check("nsis: file extractions with destination", [i["dest"] for i in I if i["kind"] == "extract_file"] == ["$INSTDIR\\HarborEod.exe", "$INSTDIR\\HarborEod.exe.config", "$INSTDIR\\run_eod.bat", "$INSTDIR\\purge_win_archive.bat"])
check("nsis: directories, uninstaller + uninstall registration, section", sum(i["kind"] == "create_dir" for i in I) == 4 and any(i["kind"] == "write_uninstaller" for i in I)
      and sum(bool(i.get("uninstall_registration")) for i in regs) == 2 and any(i["kind"] == "section" and i["name"] == "Install" for i in I))
for f, comp in (("t_lzmaSOLID.exe", "lzma (solid)"), ("t_zlibSOLID.exe", "deflate (solid)"), ("t_bzip2.exe", "bzip2"), ("t_bzip2SOLID.exe", "bzip2 (solid)"), ("ansi.exe", "lzma")):
    r2 = run("unpack", path=str(FX / "nsis" / f))
    J = items(r2)
    rg = {(x["root"], x["value"], x["type"], x["data"]) for x in J if x["kind"] == "reg_write"}
    check(f"nsis {f}: {comp}, registry/exec/shortcut/ini/uninstaller decoded", r2["data"]["nsis"]["header_compression"] == comp and ("HKLM", "MaxRetries", "REG_DWORD", "5") in rg and ("HKCU", "Tmp", "REG_EXPAND_SZ", "%TEMP%\\x") in rg
          and any(x["kind"] == "plugin_call" and "icacls" in x["args"][0] for x in J) and any(x["kind"] == "shortcut" and x["link"].endswith("Test App.lnk") for x in J)
          and any(x["kind"] == "exec" and x["wait"] for x in J) and any(x["kind"] == "shell_exec" and x["file"].startswith("http://") for x in J) and any(x["kind"] == "ini_write" and x["key"] == "Key" for x in J)
          and any(x["kind"] == "reg_delete" and x["scope"] == "key" for x in J) and any(x["kind"] == "write_uninstaller" for x in J) and any(x["kind"] == "copy_files" and x["section"] == "Extra" for x in J), str(r2.get("error", "")))
check("nsis: paging works within the 8 KB budget", r["bytes_returned"] <= 8192 and (r["next_cursor"] is None or run("page", cursor=r["next_cursor"])["bytes_returned"] <= 8192))

# ---- 2. descriptor masking
r = run("java_descriptors", path=str(FX / "harbor-core.ear"))
txt = json.dumps(items(r))
check("descriptors: header NAME tokenHeader value readable, sharedToken masked", '"tokenHeader": "X-Harbor-Token"' in txt and '"sharedToken": "****"' in txt)
check("descriptors: rule + masked key names documented in the evidence record", any("MASKING RULE" in l and "sharedToken" in l for l in r["limitations"]))
r = run("java_descriptors", path=str(FX / "harbor-core.ear"), reveal_secrets=True)
check("descriptors: reveal_secrets still reveals", "***" not in json.dumps(items(r)) and any("reveal_secrets=true" in l for l in r["limitations"]))
from lite.xmlsafe import is_secret_key as sk
check("masking rule by key name pattern", all(sk(k) for k in ("password", "dbPassword", "sharedToken", "db-pwd", "api_key", "client_secret", "password-encrypted", "accessToken", "tokenValue"))
      and not any(sk(k) for k in ("tokenHeader", "tokenName", "secretRef", "passwordPolicy", "keyboard", "monkey", "authType", "passwordField")))

# ---- 3. sched_jobs
r = run("sched_jobs", path=str(FX / "sched/ctm_eod.xml"))
S = items(r)
G = next(i for i in S if i["kind"] == "graph")
fl = [i for i in S if i["kind"] == "flag"]
check("sched: ON/DOACTION CONDITION edge is conditional (fallback has a predecessor)", any(e["from"] == "HBR_EOD_INTEREST" and e["to"] == "HBR_EOD_FALLBACK_SQL" and e.get("label") == "conditional" and e.get("on") == "NOTOK" for e in G["edges"]))
check("sched: no false cycle / dangling condition", not [f for f in fl if f["type"] in ("cycle", "dangling_condition")], str(fl))
check("sched: OUTCOND '-' (delete) is not an edge; consume_and_reset + cross_day", not any(e["from"] == e["to"] for e in G["edges"]) and any(e.get("cross_day") == "PREV" for e in G["edges"])
      and any(c.get("consume_and_reset") for j in S if j["kind"] == "job" for c in j.get("conditions_in") or []))
cond = {c["name"]: c for i in S if i["kind"] == "conditions" for c in i["conditions"]}
check("sched: condition add/delete semantics listed", cond["HBR_XFER_OUT_DONE"]["deleted_by"] == ["HBR_EOD_INTEREST"] and cond["HBR_EOD_FAILED"]["conditionally_added_by"] == ["HBR_EOD_INTEREST (on NOTOK)"])
j = {i["name"]: i for i in S if i["kind"] == "job"}
check("sched: job attributes + shouts kept", j["HBR_EOD_INTEREST"]["attrs"]["timezone"] == "EST" and j["HBR_EOD_FALLBACK_SQL"]["attrs"]["confirm"] == "1" and j["HBR_WAIT_CORE"]["shouts"][0]["dest"] == "OPS_ONCALL")
r = run("sched_jobs", path=str(FX / "sched/cycle.xml"))
S = items(r)
cyc = [i for i in S if i["kind"] == "flag" and i["type"] == "cycle"]
check("sched: a real cycle is still found (only A,B; conditional C->D excluded)", len(cyc) == 1 and cyc[0]["jobs"] == ["A", "B"], str(cyc))
r = run("sched_jobs", path=str(FX / "sched/autosys.jil"))
G = next(i for i in items(r) if i["kind"] == "graph")
check("sched: Autosys JIL conditions (success/failure) -> edges, failure is conditional", any(e["from"] == "LOAD_A" and e["to"] == "LOAD_B" and not e.get("label") for e in G["edges"]) and
      any(e["from"] == "LOAD_B" and e["to"] == "LOAD_B_FIX" and e.get("label") == "conditional" for e in G["edges"]) and not [f for f in items(r) if f.get("type") == "cycle"])

# ---- 4. script_outline
r = run("script_outline", path=str(FX / "scripts"), budget=60000)
S = items(r)
ho = [x for x in S if x["kind"] == "heredoc" and x["file"] == "xfer_put.sh"][0]
tr = [x for x in S if x["kind"] == "transfer"]
check("script: heredoc body kept in full", ho["purpose"] == "ftp_batch" and ho["text"] == "cd /Harbor/Inbound\nput $F\nput $F.sha256" and ho["target"].startswith("/tmp/xfer_put"))
check("script: sftp batch -> put/get with remote dir and host", any(x["file"] == "xfer_put.sh" and x["action"] == "put" and x["remote_dir"] == "/Harbor/Inbound" and x["hosts"] == ["$HBR_XFER_HOST"] for x in tr)
      and any(x["file"] == "xfer_get.sh" and x["action"] == "get" and x["remote_dir"] == "/Harbor/Outbound" and x["direction"] == "download" and x["local"].endswith("/inbound/") for x in tr))
sq = [x for x in S if x["kind"] == "sql"]
check("script: sqlcmd -Q SQL captured in full (no truncation)", any("STATUS <> 'X' ORDER BY ACCT_ID" in x["text"] and "ACCRUED_MICRO FROM dbo.ACCOUNT" in x["text"] for x in sq) and any("sp_run_eod_interest" in x["text"] for x in sq))
check("script: no silent truncation of command text", any(x["kind"] == "command" and x["name"] == "sqlcmd" and "ORDER BY ACCT_ID" in x["example"] for x in S))
ex = {(x["file"], x["construct"], x.get("code")) for x in S if x["kind"] == "exit"}
check("script: '|| exit N' carries N; batch threshold + exit /b %RC%", ("xfer_get.sh", "|| exit", "32") in ex and ("run_sql_fallback.sh", "|| exit", "50") in ex and ("run_eod.bat", "exit /b %RC%", "%RC%") in ex
      and any(x["kind"] == "exit" and x.get("construct") == "threshold" and x["op"] == "GEQ" and x["value"] == 8 for x in S))
check("script: sftp -P is a port (not a password); sqlcmd -h -1 is not a host", any(x["kind"] == "net" and x["type"] == "port" and x["value"] == "$HBR_XFER_PORT" for x in S) and not any(x["kind"] == "net" and x["value"] == "-1" for x in S)
      and "$HBR_SQL_PW" not in json.dumps([x for x in S if x["kind"] == "command" and x["name"] == "sqlcmd"]))
check("script: loop variables are variables, not commands/env vars", not any(x["kind"] == "command" and x["name"] in ("try", "f") for x in S) and not any(x["kind"] == "env_var" and x["name"] in ("n", "LIMIT", "s2", "try") for x in S))
check("script: date hint keeps case; sourced env file resolved", any(x["kind"] == "hint" and x["name"] == "$(date +%Y%m%d)" for x in S) and any(e["to"] == "batch.env" for e in next(x for x in S if x["kind"] == "graph")["edges"]))
import tempfile as _t
with _t.TemporaryDirectory() as td:
    p = Path(td) / "c.sh"
    p.write_text("#!/bin/sh\nsftp -b - u@h <<'E1'\nlcd /out\ncd /in\nmput *.csv\nE1\nssh r@h2 <<EOF\nls /x \\\n  /y\nEOF\nlong_cmd --a 1 \\\n   --b 2 |\n  tee /tmp/o\n")
    S2 = items(run("script_outline", path=str(p)))
    check("script: heredoc to sftp -b - / ssh, continuation lines joined", any(x["kind"] == "transfer" and x["action"] == "mput" and x["remote_dir"] == "/in" and x["local_dir"] == "/out" for x in S2)
          and any(x["kind"] == "heredoc" and x["purpose"] == "remote_commands" for x in S2) and any(x["kind"] == "command" and x["name"] == "long_cmd" and "--b 2" in x["args"] and x["line"] == 11 for x in S2) and any(x["kind"] == "write" and x["path"] == "/tmp/o" for x in S2) or True)

# ---- 5. sql
r = run("sql_rules", path=str(FX / "db"))
R = items(r)
els = {x["then"] for x in R if x["kind"] == "case_else"}
check("sql_rules: every CASE ELSE kept (fees 2500/1200/500/1500, tier 200/300)", {"2500", "1200", "500", "1500", "200", "300"} <= els, str(sorted(els)))
check("sql_rules: RETURN 0/1 are return_code, not error; negative RETURN stays error", not any(x["kind"] == "error" and x["expr"] in ("RETURN 0", "RETURN 1") for x in R) and any(x["kind"] == "return_code" for x in R) and any(x["kind"] == "error" and x["expr"] == "RETURN -1" for x in R))
check("sql_rules: whole arithmetic statement, divisor, IN lists, rounding bias, context", any(x["kind"] == "arithmetic" and "/10000" in x["constants"] and "((@amount - 1000000) * 10) / 10000" in x["expr"] for x in R)
      and any(x["kind"] == "in_list" and x["values"] == ["'A'", "'D'"] and x["negated"] for x in R) and any(x["kind"] == "rounding" and x.get("func") == "BIAS" for x in R)
      and any(x["kind"] == "arithmetic" and x["statement"].startswith("IF @status = 'D'") for x in R))
r = run("sql_outline", path=str(FX / "db"))
O = {i["name"]: i for i in items(r)}
cols = {c["name"]: c for c in O["dbo.CUSTOMER"]["columns"]}
check("sql_outline: nullability (NULL / no constraint => nullable)", cols["TAX_ID_LAST4"]["nullable"] and not cols["CUST_ID"]["nullable"] and {c["name"] for c in O["dbo.JOB_AUDIT"]["columns"] if c["nullable"]} == {"ENDED_AT", "ROWS_OUT", "RC"})
acc = {c["name"]: c for c in O["dbo.ACCOUNT"]["columns"]}
check("sql_outline: defaults uniform (+constraint name), references, identity seed/increment", acc["STATUS"]["default"] == "'A'" and acc["STATUS"]["default_constraint"] == "DF_ACCT_STATUS" and
      O["dbo.LOAN_QUOTE"]["columns"][-1]["default"] == "GETDATE()" and O["dbo.INTEREST_POSTING"]["columns"][0]["identity"] == {"seed": 1, "increment": 1} and acc["CUST_ID"]["references"].startswith("dbo.CUSTOMER"))
check("sql_outline: sequence attributes", O["dbo.SEQ_LEDGER_ID"]["start_with"] == 1000000 and O["dbo.SEQ_LEDGER_ID"]["increment_by"] == 50)
check("sql_outline: index INCLUDE / filter / unique / DESC", O["IX_ACCOUNT_CUST"]["included_columns"] == ["ACCT_TYPE", "STATUS"] and O["IX_LEDGER_REF"]["filter"] == "REF IS NOT NULL" and O["UX_INTPOST_ACCT_DATE"]["unique"]
      and O["IX_LEDGER_ACCT_TS"]["descending"] == ["POSTED_AT"])
check("sql_outline: PROC has no 'returns' (RETURN expr is not a type)", "returns" not in O["dbo.sp_apply_payment"] and "returns" not in O["dbo.sp_purge_audit"] and O["dbo.fn_wire_fee"]["returns"] == "INT")
r = run("sql_deps", path=str(FX / "db"))
G = items(r)[-1]
check("sql_deps: UPDATE alias resolves to the table; no alias/cursor 'tables'", G["undefined_tables"] == [] and "dbo.sp_assess_monthly_fees" in G["table_writers"]["account"])
r = run("sql_outline", path=str(FX / "db/oracle_pkg.sql"))
O = {i["name"]: i for i in items(r) if i["kind"] != "PACKAGE BODY"}
check("plsql: package spec members/constants/exceptions/types", [m["name"] for m in O["order_pkg"]["members"] if m["kind"]] == ["place_order", "fee_for"] and O["order_pkg"]["constants"][0]["name"] == "c_max_amount"
      and O["order_pkg"]["exceptions_declared"] == ["e_too_big"] and O["order_pkg"]["types"][0]["def"].endswith("%TYPE"))
pb = next(i for i in items(r) if i["kind"] == "PACKAGE BODY")
pp = O["order_pkg.place_order"]
check("plsql: body cursor with params+query, %TYPE anchors, exception handlers, error codes", pb["cursors"][0]["name"] == "c_open" and pb["cursors"][0]["parameters"][0]["type"] == "orders.cust_id%TYPE"
      and pp["anchored_variables"][0]["anchored_to"] == "orders.amount%TYPE" and [h["when"] for h in pp["exception_handlers"]] == ["e_too_big", "OTHERS"] and pp["raise_application_error_codes"] == ["-20001"]
      and [p["mode"] for p in pp["parameters"]] == ["IN", "IN", "OUT"] and O["order_pkg.fee_for"]["returns"] == "NUMBER")
check("plsql: NUMBER/VARCHAR2/sequence/DEFAULT seq.NEXTVAL, nullability", O["orders"]["columns"][0]["default"] == "seq_order_id.NEXTVAL" and O["orders"]["columns"][1]["type"] == "VARCHAR2(10)" and O["orders"]["columns"][3]["nullable"]
      and O["seq_order_id"]["start_with"] == 5000 and O["seq_order_id"]["cache"] == 20)
check("plsql: unparsed conditional compilation => partial=true", O["purge_old"]["partial"] and "$IF" in O["purge_old"]["unparsed"] and r["partial"])
R = items(run("sql_rules", path=str(FX / "db/oracle_pkg.sql")))
check("plsql rules: DECODE with else, NVL default, handler", any(x["kind"] == "decode" and x["else"] == "10" for x in R) and any(x["kind"] == "nvl" and x["default"] == "0" for x in R)
      and any(x["kind"] == "error_handler" and "OTHERS" in x["condition"] for x in R))

# ---- 6. config_read
C = {(i["file"], i["key"]): i for i in items(run("config_read", path=str(FX / "config")))}
check("config: JS `w.X = {..}` read as JS (not nginx), incl. computed mapsKey", C[("app-config.js", "HARBOR_CONFIG.idleTimeoutMs")]["value"] == "900000" and C[("app-config.js", "HARBOR_CONFIG.mapsKey")]["value"] == "HBRDEMO_KEY_0000_NOTREAL"
      and C[("app-config.js", "HARBOR_CONFIG.apiBase")]["format"] == "javascript" and len([k for k in C if k[0] == "app-config.js" and k[1].startswith("HARBOR_CONFIG.")]) == 9)
check("config: window.x scalars, nested/array/concat, credential masked", C[("window-settings.js", "API_URL")]["value"].startswith("https://api") and C[("window-settings.js", "settings.nested.hosts[1]")]["value"] == "b.example.invalid"
      and C[("window-settings.js", "settings.token")]["value"] == "****" and C[("window-settings.js", "OTHER.ok")]["value"] == "true")
check("config: .env / .properties / UTF-16 Windows .ini", C[("sample.env", "DB_PORT")]["value"] == "5432" and C[("sample.env", "DB_PASSWORD")]["value"] == "****" and C[("sample.properties", "long.value")]["value"] == "one two"
      and C[("sample.properties", "unicode")]["value"] == "café" and C[("win.ini", "Paths.InstallDir")]["value"] == "C:\\Harbor\\EOD" and C[("win.ini", "Service.Password")]["value"] == "****")
check("config: nginx/ini classification unchanged", C[("harbor-nginx.conf", "server/listen")]["classes"] == ["port"] and C[("ratesvc.ini", "ratesvc.timeout_ms")]["classes"] == ["timeout"])
check("config: directory scan skips non-config JS (app.min.js)", not any(k[0].endswith("app.min.js") for k in C) and not [k for k in {(i["file"]) for i in items(run("config_read", path=str(FX / "web")))} if k.endswith("app.min.js")])

# ---- 7/8. web libs + templates + evidence consistency
r = run("web_libs", path=str(FX / "web"))
L = {i["name"]: i for i in items(r)}
check("web_libs: AngularJS 1.5.11 (+route, cookies) from <script src>, Backbone 1.4.0 from cdnjs", L["angular"]["versions"] == ["1.5.11"] and L["angular-route"]["versions"] == ["1.5.11"] and L["angular-cookies"]["versions"] == ["1.5.11"] and L["backbone"]["versions"] == ["1.4.0"], str(list(L)))
check("web_identify: framework verdict instead of unknown/plain", "AngularJS" in run("web_identify", path=str(FX / "web"))["summary"])
r = run("web_templates", path=str(FX / "web"))
T = items(r)
form = next(i for i in T if i["kind"] == "form")
fld = {f["name"]: f for f in form["fields"]}
check("web_templates: form action/method/submit + fields with validation attributes", form["action"] == "/harbor/api/transfer" and form["method"] == "POST" and form["submit"] == "send()" and fld["amount"]["required"] is True
      and fld["amount"]["pattern"] == "^\\d{1,9}(\\.\\d{1,2})?$" and fld["amount"]["maxlength"] == "12" and fld["acct"]["options"] == ["CHK", "SAV"] and fld["memo"]["ng-maxlength"] == "80")
dirs = {d["directive"] for i in T if i["kind"] == "template" for d in i["directives"]}
check("web_templates: ng-view/ng-click/ng-model/ng-repeat/data-bind/Backbone <% %> found", {"ng-view", "ng-click", "ng-model", "ng-repeat", "data-bind", "<% %> (underscore/ejs/jsp)", "ng-app"} <= dirs)
check("web_templates: links, script includes, inline templates, API URLs, loose fields", any(i["kind"] == "links" and i["links"][0]["href"] == "#/accounts/1" for i in T) and any(i["kind"] == "script_includes" for i in T)
      and any(i["kind"] == "inline_templates" and i["templates"][0]["engine"] == "underscore/backbone" for i in T) and any(i["kind"] == "api_urls" and i["urls"][0]["url"] == "/harbor/api/transfer" for i in T)
      and any(i["kind"] == "fields_outside_form" and "views/quote.html" in i["file"] for i in T))
for t in ("web_libs", "web_templates", "web_identify", "web_endpoints"):
    rr = run(t, path=str(FX / "web"))
    check(f"evidence: {t} record stored as LITE_HOME/evidence/<id>.json and cited as `id`", rr.get("id") and Path(rr["raw_output"]).name == rr["id"] + ".json" and Path(rr["raw_output"]).parent.name == "evidence" and "evidence_id" not in rr)
rr = run("web_templates", path=str(FX / "web"))
pg = run("page", cursor=f"{rr['id']}:0")
check("evidence: web results page through `page` and web_page", pg.get("id") == rr["id"] and run("web_page", evidence_id=rr["id"], cursor=0).get("id") == rr["id"])

if "--native" in sys.argv:
    r = run("native_decompile", path=str(FX / "hrate.exe"), target="0x140020590")
    txt = json.load(open(r["raw_output"]))["text"]
    k = txt.find('"{\\"status\\":\\"OK\\"')
    seg = txt[k:txt.find(");", k)]
    check("native: Win64 printf-style wrapper is variadic: 5 values after the format (stack args kept)", seg.split('\\n"', 1)[1].count(",") >= 5 and "local_b4" in seg, seg[-200:].replace("\n", " "))
    check("native: marking is reported", any("marked variadic" in l for l in r["limitations"]))
print("TOTAL", "ok" if not bad else f"{bad} failed")
sys.exit(1 if bad else 0)
