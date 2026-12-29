#!/usr/bin/env python3
"""Fix round 9: two-layer masking (structure-aware + output scrub). A generator-based leak matrix: secret forms x container formats x every text tool that can read them.
Every secret is GENERATED at run time (random + concatenated fragments) into a temp dir; nothing secret-shaped is stored in a tracked file.   LEAKMATRIX_VERBOSE=1 lists leaks."""
import json, os, random, shutil, sys, tempfile, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp(prefix="lite-fix9-"))
from lite.tools import dispatch
from lite.masking import mask_text

TMP = Path(tempfile.mkdtemp(prefix="lite-fix9-fx-"))
RNG, bad = random.Random(), 0
A = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
rnd = lambda n, a=A: "".join(RNG.choice(a) for _ in range(n))
mixed = lambda n: "Q" + rnd(n - 2) + "7"          # always has upper, lower-ish and a digit
G = lambda: mixed(16)


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}".rstrip())


def full(tool, **kw):
    """whole JSON of the returned view AND of the record persisted on disk (what a client could read from raw_output)"""
    r = dispatch(tool, kw)
    s = json.dumps(r)
    if isinstance(r, dict) and r.get("raw_output") and os.path.exists(r["raw_output"]):
        s += open(r["raw_output"], encoding="utf-8", errors="replace").read()
    return s


# ---- secret forms: name -> (key, value, needles that must never appear). kind "p": plain key=value, "n": neutral key, value is secret by shape / context ----
def forms():
    g = {n: G() for n in range(40)}
    F = {}
    for i, k in enumerate(["password", "DB_PASS", "ADMIN_PWD", "keystorePass", "apiToken", "client_secret", "passwd", "API_KEY", "CERT_PW", "db.PASS"]):
        F[f"key_{k}"] = (k, g[i], [g[i]])
    a, b = mixed(10), mixed(8)
    F["special_semicolon"] = ("db.password", a + ";" + b, [a, b])
    c, d = mixed(10), mixed(8)
    F["special_comma_amp"] = ("api.secret", c + "," + d + "}", [c, d])
    e = mixed(12)
    F["non_ascii"] = ("sso.password", "Gr\u00fc\u00dfer" + e, [e, "Gr\u00fc\u00dfer" + e])
    F["hex64"] = ("hmacSecret", rnd(64, "0123456789abcdef"), None)
    F["jwt"] = ("session_blob", "eyJ" + rnd(14) + "." + rnd(14) + "." + rnd(12), None)
    F["aws"] = ("account_ref", "AK" + "IA" + rnd(16, "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"), None)
    F["github"] = ("repo_ref", "gh" + "p_" + rnd(36), None)
    F["stripe"] = ("billing_ref", "sk_" + "live_" + rnd(24), None)
    F["slack"] = ("chat_ref", "xox" + "b-" + rnd(12, "0123456789") + "-" + rnd(20), None)
    u = mixed(14)
    F["url_cred"] = ("dsn", f"postgres://app:{u}@db.local:5432/x", [u])
    j = mixed(11)
    F["jdbc_slash_at"] = ("jdbc_url", f"jdbc:oracle:thin:crm/{j}@//ora.local:1521/CRM", [j])
    t = mixed(30)
    F["bearer"] = ("outbound", f"Authorization: Bearer {t}", [t])
    w = mixed(24)
    F["webhook_path"] = ("webhook", f"https://hooks.example.invalid/T000/B000/{w}", [w])
    s = mixed(14)
    F["sig_query"] = ("callback", f"https://x.example.invalid/cb?sig={s}", [s])
    dflt = mixed(15)
    F["ref_default_secret"] = ("app_password", "${DB_PASS:-" + dflt + "}", [dflt])
    F["opaque_neutral"] = ("signature", mixed(40), None)
    for k, (key, val, nd) in list(F.items()):
        F[k] = (key, val, nd if nd is not None else [val])
    return F


def render(cont, F):
    """-> text of one container holding every form it can express (unterminated-quote form is always last)"""
    L = []
    for name, (k, v, _) in F.items():
        K = k.upper().replace(".", "_")
        if cont == "props":
            L.append(f"{k}={v}")
        elif cont == "env":
            L.append(f"{K}={v}")
        elif cont == "ini":
            L.append(f"{k} = {v}")
        elif cont == "yaml":
            L.append(f"{k.replace('.', '_')}: {json.dumps(v)}" if not name.startswith("key_") else f"{k.replace('.', '_')}: {v}")
        elif cont == "toml":
            L.append(f'{k.replace(".", "_")} = {json.dumps(v)}')
        elif cont == "shell":
            L.append(f"export {K}='{v}'")
        elif cont == "sql":
            L.append(f"  v_{k.replace('.', '_')} VARCHAR2(80) := '{v}';")
        elif cont == "xml_add":
            L.append(f'<add key="{k}" value="{xesc(v)}"/>')
        elif cont == "xml_entry":
            L.append(f'<entry key="{k}">{xesc(v)}</entry>' if len(L) % 2 else f'<entry key="{k}"><![CDATA[{v}]]></entry>')
        elif cont == "xml_elem":
            L.append(f"<{k.replace('.', '_')}>{xesc(v)}</{k.replace('.', '_')}>")
        elif cont == "json":
            L.append((k.replace(".", "_"), v))
    if cont == "ini":
        return "[main]\n" + "\n".join(L) + "\n"
    if cont == "json":
        return json.dumps(dict(L), indent=1) + "\n"
    if cont == "xml_add":
        return '<?xml version="1.0"?>\n<configuration><appSettings>\n' + "\n".join(L) + "\n</appSettings></configuration>\n"
    if cont == "xml_entry":
        return '<?xml version="1.0"?>\n<properties>\n' + "\n".join(L) + "\n</properties>\n"
    if cont == "xml_elem":
        return '<?xml version="1.0"?>\n<settings>\n' + "\n".join(L) + "\n</settings>\n"
    if cont == "sql":
        return "CREATE OR REPLACE PACKAGE BODY pk AS\n" + "\n".join(L) + "\nEND pk;\n/\n"
    return "\n".join(L) + "\n"


xesc = lambda v: v.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")
CLI = lambda: {"cli_pass_flag": ("--password", mixed(14)), "cli_token": ("--token", mixed(30)), "cli_apikey": ("--api-key", mixed(30)),
               "curl_u": ("-u", mixed(14)), "openssl": ("-pass", mixed(14))}


def build():
    """-> {container name: (path, {form: needles})}; archive containers hold the same files"""
    out, F = {}, forms()
    for cont, ext in [("props", "properties"), ("env", "env"), ("ini", "ini"), ("yaml", "yaml"), ("toml", "toml"), ("json", "json"), ("shell", "sh"),
                      ("sql", "sql"), ("xml_add", "config"), ("xml_entry", "xml"), ("xml_elem", "xml")]:
        d = TMP / cont
        d.mkdir()
        text = render(cont, F)
        if cont in ("props", "env"):                                   # last: a quoted value cut mid-file (no closing quote, no final newline)
            q = rnd(64, "0123456789abcdef")
            text += f'CUT_PASSWORD="{q}'
            F["unterminated_quote"] = ("CUT_PASSWORD", q, [q])
        p = d / (("." if ext == "env" else "app.") + ext)
        p.write_text(text, encoding="utf-8")
        out[cont] = (p, {n: f[2] for n, f in F.items() if n != "unterminated_quote" or cont in ("props", "env")})
        F.pop("unterminated_quote", None)
    cl = CLI()
    sh = TMP / "cli" / "run.sh"
    sh.parent.mkdir()
    lines = [f'curl -sS -u "deploy:{cl["curl_u"][1]}" https://a.example.invalid/x', f"/usr/bin/report --token {cl['cli_token'][1]} --verbose", f"/usr/bin/report --api-key {cl['cli_apikey'][1]} --x",
             f"/usr/bin/report --password={cl['cli_pass_flag'][1]}", f"openssl enc -aes-256-cbc -pass pass:{cl['openssl'][1]} -in a -out b"]
    sh.write_text("\n".join(lines) + "\n")
    out["cli"] = (sh, {n: [v] for n, (_, v) in cl.items()})
    k1, k2, k3, k4, k5 = G(), G(), G(), mixed(32), G()
    y = TMP / "k8s" / "a.yaml"
    y.parent.mkdir()
    y.write_text(f"env:\n  - name: SMTP_PASSWORD\n    value: {k1}\n  - name: API_TOKEN\n    value: \"{k2}\"\nstringData:\n  PRIVATE_NOTE: |\n    note line\n    {k4}\n  CERT_PW: >\n    {k5}\n")
    out["k8s"] = (y, {"nv_plain": [k1], "nv_quoted": [k2], "block_neutral": [k4], "block_pw": [k5]})
    c1, c2, c3 = G(), mixed(14), mixed(14)
    cp = TMP / "cont" / "c.properties"
    cp.parent.mkdir()
    cp.write_text(f"app.password=\\\n    {c1}\nlicense.key={c2}\\\n    {c3}\n")
    out["continuation"] = (cp, {"cont_key": [c1], "cont_license": [c2, c3]})
    g1 = mixed(40)
    gi = TMP / "gitsec" / "g.ini"
    gi.parent.mkdir()
    gi.write_text(f'[url "https://ci-bot:{g1}@git.example.invalid/"]\n    insteadOf = https://git.example.invalid/\n')
    out["git_section"] = (gi, {"section_url": [g1]})
    l1, l2, l3, l4, l5, l6 = G(), G(), mixed(10), G(), G(), G()
    sp = TMP / "plsql" / "p.sql"
    sp.parent.mkdir()
    sp.write_text(f"""CREATE OR REPLACE PACKAGE BODY pk AS
  g_password CONSTANT VARCHAR2(30) := '{l1}';
  PROCEDURE conn IS
    v_password VARCHAR2(30) := '{l2}';
  BEGIN
    IF amount > 100 THEN v_password := '{l4}'; END IF;
    UTL_HTTP.SET_AUTHENTICATION(r, 'user', '{l5}');
    DBMS_SCHEDULER.CREATE_CREDENTIAL(credential_name=>'c', username=>'u', password=>'{l6}');
    EXECUTE IMMEDIATE 'ALTER USER app IDENTIFIED BY "{l3}"';
  END;
END pk;
/
""")
    out["plsql"] = (sp, {"pl_const": [l1], "pl_assign": [l2], "pl_if_assign": [l4], "pl_call_arg": [l5], "pl_named_arg": [l6], "pl_identified": [l3]})
    for nm in ("props", "xml_add", "env", "yaml"):                      # archive containers: the same file inside a WAR (and a plain jar)
        p, nd = out[nm]
        for ext in ("war", "jar"):
            z = TMP / f"arc_{nm}.{ext}"
            with zipfile.ZipFile(z, "w") as zf:
                zf.writestr("WEB-INF/web.xml" if ext == "war" else "META-INF/MANIFEST.MF", '<?xml version="1.0"?><web-app/>' if ext == "war" else "Manifest-Version: 1.0\n")
                zf.writestr(("WEB-INF/classes/" if ext == "war" else "") + p.name, p.read_bytes())
            out[f"arc_{nm}_{ext}"] = (z, nd)
    nl = TMP / "latin1" / "l.properties"
    nl.parent.mkdir()
    e2 = mixed(12)
    nl.write_bytes(("db.password=Gr\u00fc\u00dfer" + e2 + "\nx=1\n").encode("latin-1"))
    out["latin1"] = (nl, {"latin1_split": [e2]})
    return out


TEXT_TOOLS = ["config_read", "strings_scan", "script_outline", "sql_rules", "sql_outline", "sql_seed", "sql_deps", "sched_jobs", "bundle_map"]
ARC_TOOLS = ["archive_resources", "java_descriptors", "strings_scan", "archive_list", "bundle_map"]
leaks_total, calls, forms_checked = 0, 0, 0
C = build()
for cname, (path, needles) in C.items():
    tools = ARC_TOOLS if cname.startswith("arc_") else TEXT_TOOLS
    for tool in tools:
        calls += 1
        out = full(tool, path=str(path))
        esc = lambda x: json.dumps(x)[1:-1]
        lk = sorted({n for n, nd in needles.items() for x in nd if x in out or esc(x) in out})
        forms_checked += len(needles)
        leaks_total += len(lk)
        check(f"matrix {cname} x {tool}: {len(needles)} secret forms, none in output", not lk, "LEAK " + ",".join(lk) if lk else "")
print(f"matrix: {calls} tool calls, {forms_checked} (form, call) checks, {leaks_total} leaks")

# ---- reveal returns the real values ----
for cname in ("props", "env", "xml_add", "xml_entry", "k8s"):
    path, needles = C[cname]
    for tool in ("config_read", "strings_scan"):
        out = full(tool, path=str(path), reveal=True)
        miss = sorted(n for n, nd in needles.items() if not any(x in out for x in nd) and n not in ("non_ascii",))
        check(f"reveal=true: {tool} on {cname} returns the real values", not miss, "MISSING " + ",".join(miss) if miss else "")
out = full("config_read", path=str(C["props"][0]), reveal_keys="DB_PASS")
check("reveal_keys=DB_PASS reveals only that key", C["props"][1]["key_DB_PASS"][0] in out and C["props"][1]["key_password"][0] not in out)
check("archive_resources reveal_secrets=true returns values", C["arc_props_war"][1]["key_password"][0] in full("archive_resources", path=str(C["arc_props_war"][0]), reveal_secrets=True))

# ---- over-masking: references, numbers, booleans, paths, flags stay readable ----
OK = {"PasswordHashIterations": "10000", "passwordMinLength": "12", "tokenExpirySeconds": "3600", "password_required": "true", "password.file": "/etc/app/pw", "db_pass": "${DB_PASS}",
      "api_token": "${API_TOKEN:-}", "gh_secret": "${{ secrets.DEPLOY }}", "cmd_flag": "--password-file", "oauth_client_id": "3f2b8c1e-5a77-4c1d-9b0e-7d6a1c2e4f90", "token_cmd": "$(vault read x)",
      "secret_ref": "${VAULT_ADDR}/x"}
op = TMP / "ok.properties"
op.write_text("".join(f"{k}={v}\n" for k, v in OK.items()))
r = json.load(open(dispatch("config_read", {"path": str(op)})["raw_output"]))
got = {i["key"]: i["value"] for i in r["items"]}
check("over-masking: config_read keeps refs / numbers / booleans / paths / flags", all(got.get(k) == v for k, v in OK.items()), str({k: got.get(k) for k, v in OK.items() if got.get(k) != v}))
s = full("strings_scan", path=str(op))
check("over-masking: strings_scan keeps the same lines whole (no cut at '}')", all(f"{k}={v}" in s for k, v in OK.items()), str([k for k, v in OK.items() if f"{k}={v}" not in s]))
check("mask_text keeps ${VAR:-default} references and masks only a secret default", mask_text("password=${A:-b}") == "password=${A:-b}" and "x" * 3 not in mask_text("password=${A:-" + mixed(12) + "}"))

# ---- Layer 1 specifics ----
sq = TMP / "sql" / "s.sql"
sq.write_text("CREATE USER bob IDENTIFIED BY " + (p9 := G()) + ";\nSELECT 1 FROM dual WHERE pw = '" + (p10 := G()) + "';\n")
check("sql_rules: no raw statement next to a masked expression", p9 not in full("sql_rules", path=str(sq)) and p10 not in full("sql_rules", path=str(sq)))
el = TMP / "elf.bin"
sec = "Zk" + rnd(18)
el.write_bytes(b"\x7fELF" + bytes(60) + f"app.password={sec}\0other text\0".encode() + bytes(8))
n_all = len(json.loads(json.dumps(dispatch("strings_scan", {"path": str(el)})))["items"])
cnt = lambda pat: dispatch("strings_scan", {"path": str(el), "pattern": pat})["summary"]
check("strings_scan: pattern on a masked value matches nothing (no prefix oracle)", cnt(sec[:6]).startswith("0 strings") and cnt(sec).startswith("0 strings") and not cnt("other").startswith("0 strings"))
check("strings_scan: pattern still finds the key text", not cnt("app.password").startswith("0 strings"))

# ---- Layer 2 specifics: the scrub is applied at the emit boundary to every field, including partial reasons and limitations ----
from lite import masking
masking.take_masked()
masking.note_secret(sec)
env = masking.scrub_output({"summary": "x " + sec, "limitations": ["see " + sec], "partial_reasons": [sec], "params": {"path": "/p"}, "items": [{"statement": f"set q = '{sec}'", "k": 1}]}, {})
check("scrub_output removes every occurrence of a collected secret from every field", sec not in json.dumps(env) and env["params"]["path"] == "/p" and env["items"][0]["k"] == 1)
env = masking.scrub_output({"items": [{"text": "Authorization: Bearer " + mixed(30), "u": "mysql://a:" + (pw := mixed(12)) + "@h/db"}]}, {})
check("scrub_output value-shape rules: bearer and URL credentials masked as a last resort", pw not in json.dumps(env) and "Bearer ****" in json.dumps(env))
check("scrub_output with reveal=true is the identity", masking.scrub_output({"items": ["mysql://a:" + pw + "@h/db"]}, {"reveal": True})["items"][0].endswith(pw + "@h/db"))

# ---- the other adjudicated defects ----
pl = TMP / "p.pm"
pl.write_text("package P;\nsub a { 1 }\nsub b { 2 }\nsub c {\n  return 3;\n}\nmy $f = sub { 4 };\nsub d($$) { 5 }\nsub e :lvalue { 6 }\n1;\n")
names = [i.get("name") for i in json.load(open(dispatch("script_outline", {"path": str(pl)})["raw_output"]))["items"] if i.get("kind") in ("sub", "function")]
check("Perl: adjacent one-line subs, prototype and attribute subs all found; anonymous sub excluded", names == ["a", "b", "c", "d", "e"], str(names))
xm = TMP / "m.xml"
xm.write_text("<?xml version=\"1.0\"?>\n<doc><p>Hello <b>bold</b> world <i>it</i> end</p></doc>\n")
xv = [i["value"] for i in json.load(open(dispatch("config_read", {"path": str(xm)})["raw_output"]))["items"]]
check("XML mixed content: text and tails kept in order", any("Hello" in v and "world" in v and "end" in v for v in xv), str(xv))
many = TMP / "long.properties"
many.write_text("".join(f"k{i}={'v' * 300}\n" for i in range(12)))
r = json.load(open(dispatch("config_read", {"path": str(many), "max_value_chars": 200})["raw_output"]))
cc = r.get("data", {}).get("cut_count") if isinstance(r.get("data"), dict) else None
check("cut values: cut_count and the full list in a structured field", cc == 12 and len(r["data"]["cut_keys"]) == 12, str(r.get("data", {}).get("cut_count")))
ctl = TMP / "ctl.properties"
ctl.write_bytes(b"a=1\nname=abc\x07\x01def\nb=2\n")
r = dispatch("config_read", {"path": str(ctl)})
check("control bytes inside a text value add a partial reason", r["partial"] and any("control" in x for x in r["partial_reasons"]), str(r["partial_reasons"]))

shutil.rmtree(TMP, ignore_errors=True)
print(f"\nfix9: {bad} failure(s)")
sys.exit(1 if bad else 0)
