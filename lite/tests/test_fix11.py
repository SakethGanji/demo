#!/usr/bin/env python3
"""Fix round 11: script_secrets (many dialects, one-line multi-assignments, command lines, sources, call sites), strict leaks (CSV comma, Basic credential constants, nested jars, non-ASCII neighbours),
archive_resources reveal_keys path parity with config_read, non_printable_ranges. Every secret is GENERATED at run time (random fragments) into temp dirs: no secret-shaped literal is stored in a tracked file."""
import json, os, random, struct, sys, tempfile, zipfile, base64
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["LITE_HOME"] = tempfile.mkdtemp(prefix="lite-fix11-home-")
os.environ.pop("LITE_MASK_POLICY", None)
os.environ.pop("LITE_ALLOWED_ROOTS", None)
from lite.tools import dispatch

TMP = Path(tempfile.mkdtemp(prefix="lite-fix11-fx-")).resolve()
RNG, bad = random.Random(), 0
AL = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
rnd = lambda n, a=AL: "".join(RNG.choice(a) for _ in range(n))
gen = lambda: RNG.choice([lambda: "Q" + rnd(9) + "z7", lambda: rnd(4, "ABCDEFGH") + rnd(5, "0123456789") + rnd(4, "abcdefgh") + "#!", lambda: "w" + rnd(7) + "_" + rnd(4) + "9K", lambda: "Zq" + rnd(10, "0123456789abcdef") + "Y"])()
_n = [0]


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}".rstrip())


def full(tool, **kw):
    r = dispatch(tool, kw)
    s = json.dumps(r, ensure_ascii=False)
    if isinstance(r, dict) and r.get("raw_output") and os.path.exists(r["raw_output"]):
        s += Path(r["raw_output"]).read_text(encoding="utf-8", errors="replace")
    return r, s


def leaked(s, needles):
    return [n for n in needles if n in s or json.dumps(n)[1:-1] in s]


def mk(name, text, sub=None):
    _n[0] += 1
    d = TMP / f"c{_n[0]}" / (sub or "")
    d.mkdir(parents=True, exist_ok=True)
    f = d / name
    f.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    return f


def secrets(r):
    return [i for i in r.get("items", []) if i.get("kind") == "secret"]


# ---------------------------------------------------------------- 1. script_secrets: dialect matrix (file name, template, finding name fragment)
D = [("a.sh", "PASS={v}", "PASS"), ("a.sh", "export DB_PASSWORD='{v}'", "DB_PASSWORD"), ("a.ksh", 'API_KEY="{v}"', "API_KEY"), ("a.bat", "set pwd={v}", "pwd"), ("a.cmd", 'set "PASSWORD={v}"', "PASSWORD"),
     ("a.ps1", '$password = "{v}"', "password"), ("a.ps1", "$pw = '{v}'", "pw"), ("a.pl", "my $pw='{v}';", "pw"), ("a.pl", "$cfg{{password}} = '{v}';", "password"), ("a.pl", "password => '{v}',", "password"),
     ("a.py", "db_password = '{v}'", "db_password"), ("a.py", "conn = connect(host='h', password='{v}')", "password"), ("a.rb", "password = '{v}'", "password"), ("a.rb", ":secret => '{v}'", "secret"),
     ("a.sql", "ALTER USER app IDENTIFIED BY '{v}';", "identified by"), ("a.sql", "CREATE USER u WITH PASSWORD '{v}';", "password"), ("a.sql", "CONNECT scott/{v}@orcl", "connect userpass"),
     ("crontab", "0 3 * * * root mysql -u r -p{v} db", "mysql -p"), ("Dockerfile", "ENV DB_PASSWORD {v}", "DB_PASSWORD"), ("Dockerfile", "ENV SMTP_PASS={v}", "SMTP_PASS"), ("Makefile", "DB_PASS := {v}", "DB_PASS"),
     ("Jenkinsfile", "def password = '{v}'", "password"), ("a.groovy", "String token = \"{v}\"", "token"), ("a.sh", "sshpass -p {v} ssh u@h uptime", "sshpass -p"), ("a.sh", "curl -u admin:{v} https://h/x", "curl -u"),
     ("a.sh", "psql postgresql://app:{v}@db.local/x", "url_userinfo"), ("a.bat", "net use Z: \\\\srv\\share /user:corp\\svc {v}", "net use"), ("a.sh", "sqlplus scott/{v}@orcl", "sqlplus"),
     ("a.ps1", '$s = ConvertTo-SecureString "{v}" -AsPlainText -Force', "ConvertTo-SecureString"), ("a.ps1", 'Connect-Db -Server s -Password "{v}"', "Password"), ("a.sh", 'curl -H "Authorization: Bearer {v}" https://h', "Authorization"),
     ("a.sh", "cmd --password={v} --x 1", "password"), ("a.sh", "cat <<EOF\npassword={v}\nEOF", "password"), ("a.py", 'h = {{"Authorization": "Basic {v}"}}', "Authorization"), ("a.sh", "echo 'app:{v}' | chpasswd", "chpasswd")]
ONE = [("a.pl", "my $host='x'; my $pw='{v}'; connect($host,$pw);"), ("a.sh", "H=h PASS={v} CMD=1 run"), ("a.pl", "$a='1'; $password = \"{v}\"; $b=2;"), ("a.py", "a=1; password='{v}'; b=2"), ("a.bat", "set a=1 & set pwd={v} & echo x"),
       ("a.ps1", "$h='x'; $cred_pw = '{v}'; $z = 1"), ("a.rb", "user = 'u'; secret = '{v}'; port = 5"), ("a.sh", "A=1; B=2; DB_PASS={v}; C=3")]
for fn, t, nm in D + [(f, t, "") for f, t in ONE]:
    v = gen()
    f = mk(fn, "#!/bin/sh\n# header\nx=1\n" + t.format(v=v) + "\ny=2\n")
    text = f.read_text().split("\n")
    for pol in ("standard", "strict"):
        r, s = full("script_secrets", path=str(f), mask_policy=pol)
        hit = [i for i in secrets(r) if text[i["line"] - 1][i["column"] - 1:i["column"] - 1 + len(v)] == v and i["line"] >= 4]
        ok = bool(hit) and (not nm or any(nm.lower() in i["name"].lower() for i in hit)) and not leaked(s, [v]) and all(i["value"] != v and i["fp"] and i["confidence"] in ("high", "medium") for i in hit)
        check(f"script_secrets {pol} {fn}: {t.splitlines()[0][:38]}", ok, f"found={len(hit)} {r.get('error', '')}")
    rv, sv = full("script_secrets", path=str(f), reveal=True)
    check(f"  reveal=true shows {fn}", v in sv)
for k in range(3):       # several assignments, same value used twice -> same fingerprint; the unused one has call_site.used false
    v = gen()
    f = mk("m.sh", f"A={v}\nB='{v}'\nPASSWORD='{gen()}'\nPW2={gen()}\nmysql -u r -p\"$A\"\n")
    r, s = full("script_secrets", path=str(f))
    ss = {i["name"]: i for i in secrets(r)}
    check("fingerprint stable for equal values / call_site", ss["PASSWORD"]["call_site"]["used"] is False and r["items"][0]["secrets_found"] == len(secrets(r)) and not leaked(s, [v]) and len({i["fp"] for i in secrets(r)}) == len(secrets(r)))
v = gen()
f = mk("cs.pl", f"my $host='h';\nmy $pw='{v}';\nmy $dbh = DBI->connect($dsn, $user, $pw);\n")
cs = [i for i in secrets(dispatch("script_secrets", {"path": str(f)})) if i["name"] == "pw"][0]["call_site"]
check("call_site: variable used later in a command", cs["used"] and cs["line"] == 3 and cs["command"].endswith("connect"), str(cs))
srcs = ["PW=$(cat /etc/app.pw)", "$pw = Get-Content C:\\x\\pw.txt", "password = os.environ['APP_PASSWORD']", "my $pw = $ENV{{APP_PW}};", "$pw = Read-Host 'pw'", 'pw="$(vault kv get -field=p secret/x)"', "sshpass -f /root/.pw ssh h", "mysql --password-file=/x/p db"]
for t in srcs:
    f = mk("src.sh", t + "\n")
    r = dispatch("script_secrets", {"path": str(f)})
    check(f"credential source, not a secret: {t[:30]}", not secrets(r) and any(i["kind"] == "credential_source" for i in r["items"]), str(r["summary"]))
f = mk("n.sh", "PASSWORD_FILE=/x/p\nPASS=${DB_PASS}\nPASS=$1\nTOKEN=\nPW='<password>'\npassword_policy=strict\ntimeout=5\n")
check("no finding for references, empty, placeholders, benign names", not secrets(dispatch("script_secrets", {"path": str(f)})))
v1, v2 = gen(), gen()
f = mk("k.sh", f"DB_PASSWORD={v1}\nAPI_KEY={v2}\n")
_, s = full("script_secrets", path=str(f), reveal_keys="db_password")
check("reveal_keys by variable name", v1 in s and v2 not in s)
b = base64.b64encode(f"svc:{gen()}".encode()).decode()
f = mk("o.sh", f'echo "{b}" | base64 -d\n')
r, s = full("script_secrets", path=str(f))
check("base64 obfuscation hint (masked, medium)", any(i.get("obfuscated") and i["confidence"] == "medium" for i in secrets(r)) and b not in s)
d = TMP / "dirscan"
d.mkdir()
v = gen()
for fn, t in (("Dockerfile", f"ENV X_PASSWORD {v}\n"), ("crontab", f"* * * * * u mysql -p{v}\n"), ("Makefile", f"DB_PASS={v}\n"), ("Jenkinsfile", f"password = '{v}'\n"), ("run.ps1", f"$pw='{v}'\n")):
    (d / fn).write_text(t)
r, s = full("script_secrets", path=str(d))
check("directory scan finds extension-less Dockerfile/crontab/Makefile/Jenkinsfile", len(secrets(r)) >= 5 and not leaked(s, [v]), f"{len(secrets(r))}")
o = dispatch("script_outline", {"path": str(d)})
sec = [i for i in o["items"] if i["kind"] == "secrets"]
check("script_outline: secrets_found summary line + pointer", "secrets_found:" in o["summary"] and sec and sec[0]["secrets_found"] >= 1 and "script_secrets" in o["summary"], o["summary"])
bm = dispatch("bundle_map", {"path": str(d)})
rec = [i for i in bm["items"] if i["kind"] == "recommendations"]
check("bundle_map: per-type recommendations include script_secrets", rec and "script_secrets" in rec[0]["by_type"].get("shell", []) and any("recommended_tools" in i for i in bm["items"]))
check("README lists script_secrets", "script_secrets" in (ROOT / "README.md").read_text())

# ---------------------------------------------------------------- 2. strict leaks
for k in range(3):
    a, b = rnd(9, AL), rnd(7, AL)
    for sep in (",", ", "):
        f = mk("u.csv", f'id,name,password,note\n1,admin,"{a}{sep}{b}",tok\n')
        for kw in ({}, {"format": "properties"}, {"format": "ini"}):
            for pol in (("strict", "standard") if not kw else ("strict",)):       # forced non-csv parsers: strict is the contract (standard cannot know a CSV cell)
                _, s = full("config_read", path=str(f), mask_policy=pol, **kw)
                if leaked(s, [a, b]):
                    check(f"csv quoted comma {pol} {kw}", False, f"{[x for x in (a, b) if x in s]}")
check("config_read csv: quoted cell with a comma stays one masked cell (strict + standard, 3 formats)", True)
r = dispatch("config_read", {"path": str(mk("c.csv", 'id,password\n1,"x,y"\n')), "mask_policy": "strict"})
check("config_read csv keys are row/column paths", any(i["key"] == "row1.password" and i["format"] == "csv" for i in r["items"]), str(r["items"][:2]))


def classfile(strs):
    """minimal valid class file whose constant pool holds the given string constants"""
    pool, n = [b"\x01\x00\x01T", b"\x07\x00\x01", b"\x01\x00\x10java/lang/Object", b"\x07\x00\x03"], 5
    for s in strs:
        e = s.encode()
        pool += [b"\x01" + struct.pack(">H", len(e)) + e, b"\x08" + struct.pack(">H", n)]
        n += 2
    return b"\xca\xfe\xba\xbe" + struct.pack(">HHH", 0, 52, n) + b"".join(pool) + struct.pack(">HHHHHHHH", 0x21, 2, 4, 0, 0, 0, 0, 0)


def jar(path, entries, deflate=True):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED if deflate else zipfile.ZIP_STORED) as z:
        for k, v in entries.items():
            z.writestr(k, v)
    return path


for k in range(3):
    cred = base64.b64encode(f"svc{rnd(3)}:{gen()}".encode()).decode()
    j = jar(TMP / f"b{k}.jar", {"T.class": classfile(["Basic " + cred, cred, "Authorization: Basic " + cred, "hello world"])})
    for pol in ("strict", "standard"):
        r, s = full("java_strings", path=str(j), mask_policy=pol)
        check(f"java_strings {pol}: Basic credential constant (joined and alone) masked", not leaked(s, [cred]) and any("hello world" in str(i) for i in r["items"]), str(r.get("error", "")))
    inner = jar(TMP / f"in{k}.jar", {"T.class": classfile(["Basic " + cred, "plain text constant"])}, deflate=True)
    mid = jar(TMP / f"mid{k}.jar", {"lib/inner.jar": inner.read_bytes(), "x.txt": "x"})
    top = jar(TMP / f"top{k}.war", {"WEB-INF/lib/mid.jar": mid.read_bytes(), "modules/inner.jar": inner.read_bytes(), "WEB-INF/classes/A.class": classfile(["a constant"])})
    for pol in ("strict", "standard"):
        r, s = full("java_strings", path=str(top), mask_policy=pol)
        check(f"java_strings {pol}: nested deflated jar read (modules/inner.jar!/), lib jars partial", not leaked(s, [cred]) and any("inner.jar!" in str(i) and "plain text constant" in str(i) for i in r["items"])
              and any("library_jars_skipped" in x for x in r["partial_reasons"]) and r["partial"], str(r.get("partial_reasons")))
    r, s = full("java_strings", path=str(top), include_libs=True)
    check("java_strings include_libs reads lib jars, still masked", sum("plain text constant" in str(i) for i in r["items"]) >= 2 and not leaked(s, [cred]))
for v in (gen(), gen()):      # password adjacent to non-ASCII characters
    for pre, post in (("\u00e9", "\u00e9"), ("\u65e5\u672c", ""), ("", "\u00fc\u00fc"), ("\u043f", "\u0434")):
        z = jar(TMP / "n.zip", {"WEB-INF/classes/app.properties": f"x=\u00e9\npassword={pre}{v}{post}\nk.secret = {v}{post}\n", "w.xml": f"<c><p><password>{pre}{v}{post}</password></p></c>"})
        sh = mk("n.ps1", f"$a=1\n<p><password>{pre}{v}{post}</password></p>\nwrite-host \u00e9 password={v}{post}\n")
        for tool, p in (("archive_resources", z), ("script_outline", sh), ("script_secrets", sh)):
            _, s = full(tool, path=str(p), mask_policy="strict")
            if leaked(s, [v]):
                check(f"non-ASCII neighbour {tool} {pre!r}{post!r}", False)
check("non-ASCII neighbours: archive_resources, script_outline, script_secrets (strict) do not leak", True)

# ---------------------------------------------------------------- 3. archive_resources reveal_keys: SAME key paths as config_read, every format
V = {k: gen() for k in range(40)}
FILES = {"app.properties": lambda: f"p.db.password={V[0]}\np.smtp.secret={V[1]}\nnote=hi\n",
         "WEB-INF/web.xml": lambda: f"<web-app><context-param><param-name>jwtSecret</param-name><param-value>{V[2]}</param-value></context-param></web-app>",
         "META-INF/context.xml": lambda: f'<Context><Resource name="jdbc/x" auth="Container" username="u" password="{V[3]}"/><Environment name="api.token" value="{V[4]}" type="java.lang.String"/></Context>',
         "beans.xml": lambda: f'<beans><bean id="ds" class="x.DS"><property name="password" value="{V[5]}"/><property name="user" value="u"/></bean></beans>',
         "conf/plain.xml": lambda: f'<config><db><password>{V[6]}</password></db><entry key="k.secret" value="{V[7]}"/><svc apiKey="{V[8]}"/></config>',
         "conf/a.yml": lambda: f"ydb:\n  password: {V[9]}\n  host: h\nysmtp:\n  token: {V[10]}\n", "conf/a.json": lambda: json.dumps({"a": {"password": V[11]}, "b": {"api_secret": V[12]}}),
         "conf/a.ini": lambda: f"[idb]\npassword = {V[13]}\nhost = h\n", "conf/a.env": lambda: f"DB_PASSWORD={V[14]}\nAPI_TOKEN={V[15]}\n", "conf/u.csv": lambda: f"id,name,password\n1,bob,{V[16]}\n2,al,{V[17]}\n",
         "conf/a.conf": lambda: f"cpassword {V[18]}\ncsecret_key={V[19]}\n", "conf/a.toml": lambda: f'[tdb]\npassword = "{V[20]}"\n'}
d = TMP / "rk"
for fn, mkc in FILES.items():
    (d / fn).parent.mkdir(parents=True, exist_ok=True)
    (d / fn).write_text(mkc())
war = TMP / "rk.war"
with zipfile.ZipFile(war, "w") as z:
    for fn in FILES:
        z.write(d / fn, "WEB-INF/classes/" + fn if not fn.startswith(("WEB-INF", "META-INF")) else fn)
allv = [V[i] for i in range(21)]
tested = ok_n = 0
for fn in FILES:
    cr = dispatch("config_read", {"path": str(d / fn)})
    for it in cr["items"]:
        if "masked" not in it:
            continue
        tested += 1
        _, s = full("archive_resources", path=str(war), reveal_keys=it["key"], include_all=True)
        val = next((i["value"] for i in dispatch("config_read", {"path": str(d / fn), "reveal_keys": it["key"]})["items"] if i["key"] == it["key"]), None)
        others = [v for v in allv if v != val]
        good = val is not None and val in s and not leaked(s, others)
        ok_n += good
        if not good:
            check(f"reveal_keys parity {fn} key={it['key']}", False, f"revealed={val is not None and val in s} leaked={len(leaked(s, others))}")
check("archive_resources reveal_keys reveals exactly the config_read key path in every format", tested >= 20 and ok_n == tested, f"{ok_n}/{tested} keys across {len(FILES)} files")
_, s = full("archive_resources", path=str(war), reveal_keys="password", include_all=True)
check("reveal_keys leaf alone reveals nothing in archive_resources", not leaked(s, allv))
check("archive_resources help documents the key path format", "key path is the SAME as config_read" in dispatch("archive_resources", {"path": "/nonexistent"}).get("error", {}).get("message", "") + open(ROOT / "lite/archive_resources.py").read())

# ---------------------------------------------------------------- 4. non-printable stretches
for junk in (b"\x00" * 300, bytes(RNG.choice([0, 1, 2, 3, 5, 7, 8, 11, 14, 31]) for _ in range(200))):
    pre, post = b"app.name=demo\nlevel=info\n" + b"".join(b"# note line %d of the notes file\n" % i for i in range(60)), b"\ndb.password=" + gen().encode() + b"\nlast=1\n" + b"x=1\n" * 50
    f = mk("B05.properties", pre + junk + post)
    r, s = full("config_read", path=str(f))
    npr = (r.get("data") or {}).get("non_printable_ranges", {}).get("B05.properties", {})
    keys = {i["key"] for i in r["items"]}
    check("config_read: text around junk is read, junk reported with offsets + partial reason", {"app.name", "level"} <= keys and r["partial"] and any("non_printable_ranges" in x for x in r["partial_reasons"])
          and npr.get("count", 0) >= 1 and any(len(pre) <= x["offset"] < len(pre) + len(junk) for x in npr["ranges"]), str(npr)[:120])
    r, s = full("strings_scan", path=str(f))
    n2 = r["data"]["non_printable_ranges"]
    check("strings_scan: non_printable_ranges + partial reason", r["partial"] and n2["count"] >= 1 and any(x["offset"] == len(pre) for x in n2["ranges"]) and "non_printable_ranges" in "".join(r["partial_reasons"]), str(n2)[:100])
fb = mk("x.bin", bytes(RNG.randrange(256) for _ in range(4000)))
check("random binary is still 'binary, not parsed as text'", dispatch("config_read", {"path": str(fb)})["unknown"] != [] or "binary" in json.dumps(dispatch("config_read", {"path": str(fb)})))
print(f"\n{'FAILED' if bad else 'ALL PASSED'}: {bad} failing checks")
sys.exit(1 if bad else 0)
