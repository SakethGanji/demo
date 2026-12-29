#!/usr/bin/env python3
"""Fix round 3 regression tests: Perl/PowerShell script_outline, archive_resources, Quartz sched_jobs, PL/SQL+T-SQL flow and sql_seed, JS config + split secrets, msi_dump.
Fixtures: tests/fix3_fixtures (copies of the mock-B delivered files + a msibuild-made mini.msi) and synthetic files written to a temp dir. Run: python tests/test_fix3.py"""
import json, os, re, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp(prefix="lite-fix3-"))
from lite.tools import dispatch

FX, TMP = ROOT / "tests/fix3_fixtures", Path(tempfile.mkdtemp(prefix="fix3-"))
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}".rstrip())


def run(tool, **kw):
    r = dispatch(tool, kw)
    return r, (json.load(open(r["raw_output"])).get("items", []) if "raw_output" in r else [])


def w(name, text):
    p = TMP / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


# ---- 1. Perl / PowerShell
r, I = run("script_outline", path=str(FX / "scripts"), budget=400000)
files = {i["file"]: i for i in I if i["kind"] == "file"}
check("scripts: all 5 files analysed (pl, ps1, bat), none silently skipped", set(files) == {"mc_xfer.pl", "mc_recon.pl", "Get-McsFile.ps1", "Invoke-McsRecon.ps1", "run_recon.bat"}, str(sorted(files)))
F = lambda f, k: [i for i in I if i.get("file") == f and i["kind"] == k]
check("perl: Getopt::Long flags with types", {a["name"]: a["type"] for a in F("mc_xfer.pl", "arg")} == {"--mode": "string", "--host": "string", "--date": "string", "--dir": "string", "--files": "string", "--dry-run": "flag", "--seq": "string"})
check("perl: exit codes 10-14 with line numbers + documented table", {(x.get("code"), x["line"]) for x in F("mc_xfer.pl", "exit")} >= {(12, 25), (11, 36), (10, 46), (14, 102), (13, 124)} and "14 transfer failed" in F("mc_xfer.pl", "exit_doc")[0]["text"])
tb = F("mc_xfer.pl", "table")[0]["entries"]
check("perl: %HOSTS table parsed (hosts, ports, protocols)", tb["MCD"]["host"] == "sftp.mc-gateway.example" and tb["MCD"]["port"] == "2222" and tb["BANK"]["proto"] == "ftp")
check("perl: system(@cmd) resolved to its sftp/ftp command text; batch lines as transfers", "'sftp', '-b'" in F("mc_xfer.pl", "command")[0].get("resolved_from", "") and any("mget" in t["text"] for t in F("mc_xfer.pl", "transfer")))
check("perl: regexes (file-name rule) with line numbers", any(x["pattern"] == r"^MCS_SETL_(VIS|MCD|BANK)_(\d{8})_(\d{3})\.dat$" and x["line"] == 35 for x in F("mc_xfer.pl", "regex")))
check("perl: $rc assignments (22,21,23,25,1) in mc_recon", {x["value"] for x in F("mc_recon.pl", "exit_assign")} >= {22, 21, 23, 25, 1} and any(x["pattern"].startswith("^txn_id") for x in F("mc_recon.pl", "regex")))
check("ps1: param block (mandatory, defaults, types), exit codes, psftp call, regex", {(a["name"], a.get("default")) for a in F("Get-McsFile.ps1", "arg")} >= {("-Port", "22"), ("-Dest", "'D:\\MCS\\inbound'")} and any(a.get("mandatory") for a in F("Get-McsFile.ps1", "arg"))
      and {x.get("code") for x in F("Get-McsFile.ps1", "exit")} >= {3, 4, 5} and F("Get-McsFile.ps1", "command")[0]["name"] == "psftp.exe" and F("Get-McsFile.ps1", "regex")[0]["pattern"] == r"^\d{8}$")
check("ps1: -Path not mangled by password masking", not any("P****" in json.dumps(i) for i in I))
p = w("syn/a.pl", '#!/usr/bin/perl\nuse Net::SFTP::Foreign;\nmy $x = `ls -l /tmp`;\nopen(my $o, ">>", "/var/log/a.log") or die;\nmy $h = $ENV{MCS_HOME};\nmy $r = eval "1+$h";\nprint <<"EOT";\nhost 10.1.2.3:2222\nEOT\nexit 3 if $x;\n')
q = w("syn/b.ps1", 'param([string]$Name = "x")\nStart-Process -FilePath "C:\\t\\a.exe" -ArgumentList "-p 5"\nInvoke-Expression $cmd\nInvoke-WebRequest -Uri https://api.example.com/v1/x\n$e = $env:APPDATA\nGet-Content "C:\\in.txt" | Out-File "C:\\out.txt"\n')
w("syn/c.py", "print(1)\n")
w("syn/d.vbs", "WScript.Echo 1\n")
r, I = run("script_outline", path=str(TMP / "syn"), budget=100000)
K = lambda f, k: [i for i in I if i.get("file") == f and i["kind"] == k]
check("perl synthetic: backticks, open >> write, %ENV, heredoc, module network, exit 3, string-eval partial", K("a.pl", "command")[0]["name"] == "backtick" and any(x["path"] == '"/var/log/a.log"' or "a.log" in x["path"] for x in K("a.pl", "write"))
      and K("a.pl", "env_var")[0]["name"] == "MCS_HOME" and "10.1.2.3:2222" in K("a.pl", "heredoc")[0]["text"] and K("a.pl", "module")[0]["network"] and any(x.get("code") == 3 for x in K("a.pl", "exit"))
      and next(i for i in I if i["kind"] == "file" and i["file"] == "a.pl").get("partial") is True)
check("ps1 synthetic: Start-Process, Invoke-Expression partial, URL, $env:, file read/write", {x["name"] for x in K("b.ps1", "command")} >= {"Start-Process", "Invoke-Expression"} and any("api.example.com" in x["value"] for x in K("b.ps1", "net"))
      and K("b.ps1", "env_var")[0]["name"] == "APPDATA" and K("b.ps1", "read") and K("b.ps1", "write") and next(i for i in I if i["kind"] == "file" and i["file"] == "b.ps1").get("partial"))
check("unsupported script types reported (never skipped), partial=true", {i["file"] for i in I if i["kind"] == "unsupported"} == {"c.py", "d.vbs"} and r["partial"] and any("c.py" in str(u) for u in r["unknown"]))

# ---- 2. archive_resources
r, I = run("archive_resources", path=str(FX / "mcgate.war"))
by = {i.get("file"): i for i in I}
bean = by["WEB-INF/beans.xml"]["beans"][0]
check("archive_resources: bean id/class/properties incl. list+map values, line numbers", bean["id"] == "fraudPolicy" and bean["properties"]["blockedCountries"] == ["KP", "IR", "SY"] and bean["properties"]["countryRisk"]["NG"] == "25" and bean["line"] == 4)
check("archive_resources: custom XML rule file as path->value", any({"path": "/authRules/limit[1]/@single", "value": "500000", "line": 3}.items() <= e.items() for e in by["WEB-INF/auth-rules.xml"]["entries"]))      # fix 11: entries also carry `key` (config_read key path)
check("archive_resources: properties keys + context.xml Resource attrs (maxIdle, validationQuery), password masked", any(e["key"] == "fraud.review.threshold" and e["value"] == "35" for e in by["WEB-INF/mcgate.properties"]["entries"])
      and by["META-INF/context.xml"]["entries"][0]["maxIdle"] == "4" and by["META-INF/context.xml"]["entries"][0]["password"] == "****")
z = TMP / "spring.war"
with zipfile.ZipFile(z, "w") as zf:
    zf.writestr("WEB-INF/applicationContext.xml", '<beans xmlns="http://www.springframework.org/schema/beans"><import resource="classpath:ds.xml"/><bean class="org.springframework.beans.factory.config.PropertyPlaceholderConfigurer"><property name="locations"><list><value>classpath:a.properties</value><value>classpath:b.properties</value></list></property></bean>'
                "<bean id=\"svc\" class=\"x.Svc\"><property name=\"limit\" value=\"${svc.limit}\"/><property name=\"url\" value=\"${db.url:jdbc:none}\"/><constructor-arg index=\"0\" value=\"${missing.key}\"/></bean></beans>")
    zf.writestr("WEB-INF/classes/a.properties", "svc.limit=10\nshared=1\n")
    zf.writestr("WEB-INF/classes/b.properties", "svc.limit=20\ndb.pass=secret1\n")
    zf.writestr("META-INF/context.xml", '<Context><Environment name="shared" value="2" type="java.lang.String"/></Context>')
r, I = run("archive_resources", path=str(z))
E = {v["key"]: v for i in I if i["kind"] == "effective_values" for v in i["values"]}
sv = next(b for i in I if i["kind"] == "beans" for b in i["beans"] if b["id"] == "svc")
check("archive_resources: placeholder configurer locations -> later wins (rule stated), placeholder resolved", E["svc.limit"]["effective"] == "20" and "precedence" in E["svc.limit"] and sv["properties"]["limit"]["resolved"] == "20" and sv["properties"]["url"]["resolved"] == "jdbc:none")
check("archive_resources: conflict flagged when precedence is not shown; unresolved placeholder + import chain listed; secret masked", E["shared"].get("conflict") is True and E["shared"]["effective"] is None and len(E["shared"]["sources"]) == 2
      and any(u["placeholder"] == "missing.key" for i in I if i["kind"] == "effective_values" for u in i["unresolved_placeholders"]) and I[0]["imports"][0]["resource"] == "classpath:ds.xml" and E["db.pass"]["effective"] == "****")

# ---- 3. Quartz
r, I = run("sched_jobs", path=str(FX / "sched"))
Q = {j["name"]: j for j in I if j["kind"] == "job" and j["source"] == "quartz"}
check("quartz: 4 named jobs with class, group, cron + description, job-data-map, lines (no unnamed/empty)", set(Q) == {"FraudModelRefresh", "AuthAuditPurge", "SettleRecheck", "RateTableSync"} and Q["AuthAuditPurge"]["command"].endswith("AuditPurgeJob")
      and Q["AuthAuditPurge"]["schedule"]["cron"] == "0 30 3 * * ?" and "03:30" in Q["AuthAuditPurge"]["schedule"]["description"] and Q["SettleRecheck"]["job_data_map"] == {"batchPrefix": "B", "maxAgeHours": "30"} and Q["FraudModelRefresh"]["line"] == 6)
cfg = next(i for i in I if i["kind"] == "scheduler_config")
check("quartz.properties as scheduler config, password masked, jobs from autosys still parsed", any(e["key"].endswith("threadCount") and e["value"] == "5" for e in cfg["entries"]) and next(e for e in cfg["entries"] if e["key"].endswith(".password"))["value"] == "****"
      and any(j["source"] == "autosys" for j in I if j["kind"] == "job") and not [j for j in I if j["kind"] == "job" and j["name"].startswith("(unnamed")])
w("q/q.xml", '<job-scheduling-data xmlns="http://www.quartz-scheduler.org/xml/JobSchedulingData"><schedule><job><name>J1</name><job-class>a.B</job-class></job><job><name>J2</name><job-class>a.C</job-class></job>'
  "<trigger><simple><name>T1</name><job-name>J1</job-name><job-group>DEFAULT</job-group><repeat-count>-1</repeat-count><repeat-interval>60000</repeat-interval></simple></trigger>"
  "<trigger><cron><name>T2</name><job-name>NOPE</job-name><cron-expression>0 0 12 * * *</cron-expression></cron></trigger></schedule></job-scheduling-data>")
r, I = run("sched_jobs", path=str(TMP / "q"))
fl = {(f["type"], f.get("job") or f.get("missing")) for f in I if f["kind"] == "flag"}
check("quartz: simple trigger described, trigger->missing job, job without trigger, bad cron (dom+dow both *)", any("every 60 s" in (j["triggers"] or [{}])[0].get("description", "") for j in I if j["name"] == "J1" and j["kind"] == "job")
      and ("dangling_dependency", "T2") in fl and ("job_without_trigger", "J2") in fl and any(f["type"] == "invalid_schedule" for f in I if f["kind"] == "flag"), str(fl))

# ---- 4. PL/SQL + T-SQL flow, sql_seed
r, I = run("sql_rules", path=str(FX / "db/04_mcs_settle_pkg.pkb"), kinds="flow_if,flow_cursor_for,flow_while,handler,raise,pragma,lock,assign,insert_returning")
K = {(x["kind"], x["line"]) for x in I}
check("plsql: IF/WHILE/cursor FOR/FOR UPDATE/handlers/RAISE_APPLICATION_ERROR/PRAGMA with lines", {("flow_if", 28), ("flow_while", 110), ("flow_cursor_for", 158), ("pragma", 4), ("handler", 74)} <= K and any(x["kind"] == "lock" for x in I))
check("plsql: error codes -20001/-20002 with message text; WHEN OTHERS re-raise; literal assignments incl. declaration defaults", {x["code"] for x in I if x["kind"] == "raise" and x.get("code")} == {"-20001", "-20002"} and any(x["kind"] == "handler" and x["when"] == "OTHERS" and x["reraises"] for x in I)
      and any(x["kind"] == "assign" and x["var"] == "v_gross" and x["declaration"] for x in I) and any(x["kind"] == "insert_returning" for x in I))
r, I = run("sql_outline", path=str(FX / "db/04_mcs_settle_pkg.pkb"))
check("sql_outline: routines carry control_flow counts and exception codes", any(i.get("control_flow", {}).get("raise") and "-20001" in (i.get("exception_codes") or []) for i in I))
w("t/p.sql", "CREATE PROCEDURE dbo.p @n INT AS\nBEGIN\n  DECLARE @x INT\n  SET @x = 5\n  IF @n > 10\n    SET @x = 7\n  ELSE\n    SET @x = 9\n  WHILE @x < 20\n    SET @x = @x + 1\n  BEGIN TRY\n    INSERT INTO t (a) OUTPUT inserted.id INTO @ids VALUES (1)\n  END TRY\n  BEGIN CATCH\n    RAISERROR('bad', 16, 1)\n    THROW 50001, 'boom', 1\n  END CATCH\nEND\n")
r, I = run("sql_rules", path=str(TMP / "t/p.sql"), kinds="flow_if,flow_else,flow_while,try_catch,raise,assign,insert_returning")
check("tsql: IF/ELSE/WHILE/TRY-CATCH/RAISERROR/THROW/SET literal/OUTPUT INTO", {x["kind"] for x in I} >= {"flow_if", "flow_else", "flow_while", "try_catch", "raise", "assign", "insert_returning"} and {x.get("func") for x in I if x["kind"] == "raise"} == {"RAISERROR", "THROW"})
r, I = run("sql_seed", path=str(FX / "db/05_seed.sql"))
T = {i["table"]: i for i in I if i["kind"] == "seed_table"}
rows = [x for i in I if i["kind"] == "seed_rows" and i["table"] == "mcs_scheme_param" for x in i["rows"]]
check("sql_seed: 5 tables / 64 rows, columns, typed values, dates, NEXTVAL expr", len(T) == 5 and sum(t["rows"] for t in T.values()) == 64 and T["mcs_scheme_param"]["columns"] == ["scheme", "cb_window_days", "assess_bps"]
      and rows[0] == {"line": 38, "scheme": "VIS", "cb_window_days": 120, "assess_bps": 13} and any(isinstance(v, dict) and v.get("date") == "2024-01-01" for i in I if i["table"] == "mcs_holiday" and i["kind"] == "seed_rows" for x in i["rows"] for v in x.values()))
w("s/s.sql", "CREATE TABLE u (id INT, name VARCHAR(20), pwd VARCHAR(20));\nINSERT INTO u VALUES (1, 'a;b', 'p1'), (2, 'it''s', NULL);\nINSERT ALL INTO u (id,name) VALUES (3,'x') INTO u (id,name) VALUES (4,'y') SELECT 1 FROM dual;\nINSERT INTO u (id) SELECT id FROM v;\n")
r, I = run("sql_seed", path=str(TMP / "s"), table="u")
R = [x for i in I if i["kind"] == "seed_rows" for x in i["rows"]]
check("sql_seed: column list from CREATE TABLE, ';' in strings, '' escape, multi-row, INSERT ALL, INSERT..SELECT partial, pwd column masked", [x["id"] for x in R] == [1, 2, 3, 4] and R[0]["name"] == "a;b" and R[1]["name"] == "it's" and R[0]["pwd"] == "****" and r["partial"])
w("g/g.sql", "CREATE OR REPLACE FUNCTION f(p NUMBER) RETURN NUMBER IS BEGIN RETURN GREATEST(p * 2, 25); END;\n/\n")
r, I = run("sql_rules", path=str(TMP / "g"), kinds="greatest_least")
check("sql_rules: GREATEST reported with its arguments", I and I[0]["func"] == "GREATEST" and I[0]["args"][1] == "25")

# ---- 5. JS config + split secrets
r, I = run("config_read", path=str(FX / "web/config.js"))
kv = {i["key"]: i for i in I if "key" in i}
check("config_read: IIFE-returned object flattened with lines (pageSize, riskWarnScore, currencies, feeModels), apiKey folded + masked", kv["MCS_CONFIG.pageSize"]["value"] == "25" and kv["MCS_CONFIG.currencies[6]"]["value"] == "CHF" and kv["MCS_CONFIG.feeEndpoint"]["line"] == 9
      and kv["MCS_CONFIG.apiKey"]["value"] == "****" and kv["MCS_CONFIG.feeEndpoint"]["classes"] == ["url"])
w("js/m.js", "module.exports = { retries: 3, host: 'h.example', nested: { a: 'b' + 'c' } };\nvar CONFIG = { limit: 100 };\nwindow.APP = { name: 'x' };\n")
r, I = run("config_read", path=str(TMP / "js/m.js"))
kv = {i["key"]: i["value"] for i in I if "key" in i}
check("config_read: module.exports / var CONFIG / window.APP literals", kv.get("module.exports.retries") == "3" and kv.get("module.exports.nested.a") == "bc" and kv.get("CONFIG.limit") == "100" and kv.get("APP.name") == "x", str(kv))
r, I = run("web_secrets", path=str(FX / "web/config.js"))
check("web_secrets: apiKey assembled by array join found, masked", any(i.get("name") == "apiKey" and "NOT-A-KEY" not in json.dumps(i) and i["value"].startswith("****") for i in I))
w("js2/s.js", "var t = 'k9Zq' + 'Xr7Lm2' + 'Pw4Vb8' + 'Nc3Ty6';\n")
r, I = run("web_secrets", path=str(TMP / "js2"))
check("web_secrets: 'a'+'b' split constant reported masked (split_secret_literal)", any(i["kind"] == "split_secret_literal" and "Pw4Vb8" not in json.dumps(i) for i in I))

# ---- 6. MSI
for name, path in (("mini", FX / "mini.msi"), ("delivered", Path("/home/user/eval/mock/b/delivered/installer/MeridianCardServices.msi"))):
    if not path.exists():
        print(f"SKIP msi {name}: {path} not present")
        continue
    r, I = run("msi_dump", path=str(path))
    T = {i["table"]: i for i in I if i["kind"] == "table"}
    if name == "mini":
        check("msi mini: Property rows, secret masked, File install_path, CustomAction type, LaunchCondition, ServiceInstall, external cabinet", {x["Property"]: x["Value"] for x in T["Property"]["rows"]}["ProductVersion"] == "1.2.3" and "hunter2secret" not in json.dumps(I)
              and T["File"]["rows"][0]["install_path"] == "SourceDir\\Acme Suite\\main.exe" and T["CustomAction"]["rows"][0]["action_type"].startswith("exe") and T["LaunchCondition"]["rows"][0]["Condition"] == "VersionNT >= 601"
              and T["ServiceInstall"]["rows"][0]["Name"] == "AcmeSvc" and any(i["kind"] == "cabinets" and not i["cabinets"][0]["embedded"] for i in I) and any(i["kind"] == "summary_information" for i in I))
    else:
        ref = {}
        if shutil.which("msiinfo"):   # cross-check against msitools (test-time only; the tool itself never calls it)
            for t in T:
                out = subprocess.run(["msiinfo", "export", str(path), t], capture_output=True, text=True).stdout.splitlines()
                ref[t] = len(out) - 3
        idx = next(i for i in I if i["kind"] == "index")
        check("msi delivered: every non-empty table row count equals msiinfo export", all(T[t]["total_rows"] == n for t, n in ref.items()) and len(ref) >= 10, str({t: (T[t]["total_rows"], n) for t, n in ref.items() if T[t]["total_rows"] != n}))
        cab = next(i for i in I if i["kind"] == "cabinets")["cabinets"][0]
        check("msi delivered: embedded cabinet file list matches File table; empty tables listed by name", cab["embedded"] and len(cab["contents"]["files"]) == T["File"]["total_rows"] and "Registry" in idx["empty_tables"] and "Property" not in idx["empty_tables"])
print("TOTAL", "ok" if not bad else f"{bad} failed")
sys.exit(1 if bad else 0)
