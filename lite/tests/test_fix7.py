#!/usr/bin/env python3
"""Fix round 7 regression + property-style tests (all fixtures synthetic, generated into tests/fix7_fixtures):
XML prolog/encoding round trips in every XML reader, the shared masking module (leak matrix: many secret forms x many containers x every text tool), TOML, multi-document YAML,
configparser parity for INI continuation lines, .env quotes, max_value_chars disclosure, Perl package, truncation/prolog-mismatch flags."""
import configparser, json, os, random, shutil, sys, tempfile, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp(prefix="lite-fix7-"))
from lite.tools import dispatch
from lite.xmlsafe import parse_xml
from lite.masking import fingerprint, key_secret, mask_text, mask_value

FX = ROOT / "tests/fix7_fixtures"
shutil.rmtree(FX, ignore_errors=True)
FX.mkdir()
bad = 0
RNG = random.Random(7)


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}".rstrip())


def w(name, data):
    p = FX / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data if isinstance(data, bytes) else data.encode())
    return str(p)


def run(tool, **kw):
    r = dispatch(tool, kw)
    full = json.load(open(r["raw_output"])) if "raw_output" in r else {}
    return r, full.get("items", []), full


def cfg(name, data, **kw):
    r, items, full = run("config_read", path=w(name, data), **kw)
    return {i["key"]: i["value"] for i in items}, full


def rnd(n, alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"):
    return "".join(RNG.choice(alphabet) for _ in range(n))


# ---- 1. XML encodings: round trip in config_read AND the defusedxml readers (property: any string the codec can encode comes back exact) ----
SAMPLES = {"iso-8859-1": "caf\u00e9 \u00fcber \u00f1", "cp1252": "\u201cquoted\u201d \u20ac5", "utf-8": "\u4e2d\u6587 caf\u00e9 \U0001f600", "utf-16": "na\u00efve \u4e2d", "euc-kr": "\ud55c\uad6d\uc5b4 abc",
           "shift_jis": "\u65e5\u672c\u8a9e kana", "gbk": "\u4e2d\u6587 \u6c49\u5b57", "big5": "\u7e41\u9ad4 \u4e2d\u6587", "euc-jp": "\u65e5\u672c\u8a9e"}
for enc, txt in SAMPLES.items():
    mk = lambda decl, codec: f'<?xml version="1.0" encoding="{decl}"?>\n<root><item lang="n" label="{txt}">{txt}</item></root>\n'.encode(codec)
    variants = {"plain": mk(enc.upper(), enc)} if enc != "utf-16" else {"bom": mk("UTF-16", "utf-16"), "bomless-le": mk("UTF-16", "utf-16-le"), "bomless-be": mk("UTF-16", "utf-16-be")}
    if enc == "utf-8":
        variants["bom"] = mk("UTF-8", "utf-8-sig")
    for variant, raw in variants.items():
        vals, full = cfg(f"enc_{enc}_{variant}.xml", raw)
        check(f"xml {enc}/{variant}: config_read values exact, partial=false", vals.get("root/item") == txt and vals.get("root/item@label") == txt and not full["partial"], str(vals)[:90] + str(full["partial_reasons"])[:120])
        root, _ = parse_xml(raw, "x")
        check(f"xml {enc}/{variant}: defusedxml readers (descriptors/archive_resources) exact", root.find("item").text == txt and root.find("item").get("label") == txt)
dec = [e["encoding"] for e in cfg("enc_rec.xml", '<?xml version="1.0" encoding="ISO-8859-1"?><a>caf\u00e9</a>'.encode("latin-1"))[1]["data"]["text_decoding"]]
check("xml: recorded encoding states the declared one", dec and "8859" in dec[0], str(dec))
v, full = cfg("mis1.xml", '<?xml version="1.0" encoding="ISO-8859-1"?><a>caf\u00e9</a>'.encode())
check("xml: prolog says latin-1 but bytes are UTF-8 -> prolog_mismatch + mojibake flagged", full["partial"] and any("prolog_mismatch" in r for r in full["partial_reasons"]) and any("mojibake" in r for r in full["partial_reasons"]), str(full["partial_reasons"]))
v, full = cfg("mis2.xml", '<?xml version="1.0" encoding="UTF-8"?><a>caf\u00e9</a>'.encode("latin-1"))
check("xml: prolog says UTF-8 but bytes are latin-1 -> prolog_mismatch partial", full["partial"] and any("prolog_mismatch" in r for r in full["partial_reasons"]))
v, full = cfg("mis3.xml", b'<?xml version="1.0" encoding="NO-SUCH-ENC"?><a>x</a>')
check("xml: unknown declared encoding is a reason, content still read", v.get("a") == "x" and any("unknown_declared_encoding" in r for r in full["partial_reasons"]))
v, full = cfg("trunc.xml", b'<?xml version="1.0"?><cfg><a>1</a><b>2</b><c>3</c')
check("xml: truncated document keeps entries read and says so", v.get("cfg/a") == "1" and full["partial"] and any("xml.parse_error" in r for r in full["partial_reasons"]))
raw = '<?xml version="1.0" encoding="EUC-KR"?><web-app><context-param><param-name>greet</param-name><param-value>\ud55c\uad6d</param-value></context-param></web-app>'.encode("euc-kr")
war = FX / "kr.war"
with zipfile.ZipFile(war, "w") as z:
    z.writestr("WEB-INF/web.xml", raw)
r, I, _ = run("archive_resources", path=str(war))
check("archive_resources: EUC-KR web.xml parsed", "\ud55c\uad6d" in json.dumps(I, ensure_ascii=False))

# ---- 2. masking: leak matrix ----
SECRETS = {}


def sec(kind):
    v = {"plain": "Zq" + rnd(10), "jwt": "eyJ" + rnd(14) + "." + "eyJ" + rnd(16) + "." + rnd(12), "aws": "AKIA" + rnd(16).upper().replace("0", "A"), "ghp": "ghp_" + rnd(36), "slack": "xoxb-" + rnd(12) + "-" + rnd(12),
         "stripe": "sk_live_" + rnd(24), "hex": "".join(RNG.choice("0123456789abcdef") for _ in range(40)), "b64": rnd(44), "pass": "Zp" + rnd(9) + "!"}[kind]
    SECRETS[v] = kind
    return v


NAMES = ["password", "db_password", "db.password", "adminPassword", "apiKey", "api-key", "client_secret", "access_token", "X-Auth-Token", "credential", "private_key", "passphrase", "secretKey", "AUTH_TOKEN"]
KINDS = ["plain", "plain", "jwt", "aws", "ghp", "slack", "stripe", "hex", "b64", "pass"]
FORMS = {   # container -> (file name, template for ONE secret entry, joiner)
    "properties": ("a.properties", "{k}={v}"), "yaml": ("a.yaml", "{k}: {v}"), "yaml-quoted": ("b.yaml", "{k}: \"{v}\""), "json": ("a.json", None), "ini": ("a.ini", "{k} = {v}"), "env": ("a.env", "{k}={v}"),
    "xml-element": ("a.xml", "<{t}>{v}</{t}>"), "xml-attr": ("b.xml", "<e {t}=\"{v}\"/>"), "xml-entry": ("c.xml", "<entry key=\"{k}\">{v}</entry>"), "xml-add": ("d.xml", "<add key=\"{k}\" value=\"{v}\"/>"), "toml": ("a.toml", "{k} = \"{v}\"")}
leaks, n_checked = [], 0
for form, (fname, tpl) in FORMS.items():
    sset = {}
    body = []
    for i in range(30):
        k = RNG.choice(NAMES) + (str(i) if form.startswith(("yaml", "toml", "json")) else "")
        k = k.replace(" ", "") if not form.startswith("xml") else k.replace(".", "_").replace("-", "_") + str(i)
        v = sec(RNG.choice(KINDS))
        sset[v] = k
        body.append(tpl.format(k=k, v=v, t=k) if tpl else None)
    if form == "json":
        text = json.dumps({f"{k}{i}": v for i, (v, k) in enumerate(sset.items())})
    elif form == "ini":
        text = "[s]\n" + "\n".join(body) + "\n"
    elif form.startswith("xml"):
        text = "<?xml version=\"1.0\"?><root>" + "".join(body) + "</root>\n"
    else:
        text = "\n".join(body) + "\n"
    r, I, full = run("config_read", path=w(f"leak/{fname}", text))
    out = json.dumps(full)
    miss = [v for v in sset if v in out]
    n_checked += len(sset)
    leaks += [(form, SECRETS[v]) for v in miss]
    _, _, rev = run("config_read", path=str(FX / f"leak/{fname}"), reveal=True)
    check(f"leak matrix config_read/{form}: 30 secrets masked in default mode, visible with reveal (sanity)", not miss and all(v in json.dumps(rev) for v in sset), f"leaked {len(miss)}")
# text containers: every secret form inside URLs, headers, scripts, DSNs
PW = sec("plain")
ctx = [f"curl -H 'Authorization: Bearer {sec('jwt')}' https://h/x", f"curl -H \"Authorization: {sec('pass')}\" h", f"wget --header='X-Api-Key: {sec('plain')}' u", f"export DB_PASSWORD={sec('plain')}", f"mysql -u r -p{sec('plain')} db",
       f"sqlplus scott/{sec('plain')}@ORCL @x.sql", f"psql postgres://app:{sec('plain')}@db.internal:5432/x", f"redis-cli -u redis://:{sec('plain')}@cache:6379", f"X=\"Server=s;Database=d;User Id=u;Password={sec('plain')};\"",
       f"AWS_KEY={sec('aws')}", f"TOKEN={sec('ghp')}", f"curl -u admin:{sec('plain')} https://x", f"export SLACK={sec('slack')}", f"echo {sec('stripe')} >/dev/null", f"echo 'api_key: \"{sec('b64')}\"'"]
sh = w("leak/t.sh", "#!/bin/sh\n" + "\n".join(ctx) + f"\ncat <<EOF\n-----BEGIN RSA PRIVATE KEY-----\n{sec('b64')}\n{sec('b64')}\n-----END RSA PRIVATE KEY-----\nEOF\nexit 0\n")
r, I, full = run("script_outline", path=sh, budget=60000)
lk = [v for v in SECRETS if v in json.dumps(full) and v in open(sh).read()]
check("leak matrix script_outline: bearer/header/-p/sqlplus/URL/DSN/shape/PEM forms never appear", not lk, str([SECRETS[v] for v in lk]))
check("script_outline: net host of `user/PASS@db` does not carry the password", not any(x.get("kind") == "net" and "@" in str(x.get("value")) and any(v in str(x.get("value")) for v in SECRETS) for x in I))
_, _, full = run("strings_scan", path=sh)
lk = [v for v in SECRETS if v in json.dumps(full) and v in open(sh).read() and SECRETS[v] != "b64"]
check("leak matrix strings_scan: secret-shaped text masked by default", not lk, str([SECRETS[v] for v in lk]))
jar = FX / "leak.jar"
pv, xv, ev = sec("plain"), sec("plain"), sec("jwt")
with zipfile.ZipFile(jar, "w") as z:
    z.writestr("app.properties", f"db.password={pv}\nneutral={ev}\nurl=jdbc:oracle:thin:scott/{sec('plain')}@host\nok.ref=${{DB_PASS}}\nauth.header=Authorization: Bearer {sec('jwt')}\n")
    z.writestr("conf/x.xml", f"<?xml version=\"1.0\"?><props><entry key=\"db.password\">{xv}</entry><entry key=\"api_token\">{sec('plain')}</entry><url>redis://:{sec('plain')}@h/0</url></props>")
    z.writestr("WEB-INF/web.xml", f"<web-app><context-param><param-name>jwtSecret</param-name><param-value>{sec('plain')}</param-value></context-param></web-app>")
r, I, full = run("archive_resources", path=str(jar), budget=60000)
lk = [v for v in SECRETS if v in json.dumps(full) and v in jar.read_bytes().decode("latin-1") or v in json.dumps(full) and v in (pv, xv)]
check("leak matrix archive_resources: properties/XML <entry key>/URL/Bearer secrets masked; ${REF} kept", not lk and "${DB_PASS}" in json.dumps(full), str([SECRETS[v] for v in lk]))
r, I, full = run("java_descriptors", path=str(jar))
check("leak matrix java_descriptors: no secret value", not any(v in json.dumps(full) for v in (pv, xv)))
cron = w("leak/jobs.cron", f"0 1 * * * /opt/b.sh --password {sec('plain')} --url https://u:{sec('plain')}@h/x\nDB_PASSWORD={sec('plain')}\n0 2 * * * tool -H 'Authorization: Bearer {sec('jwt')}'\n")
r, I, full = run("sched_jobs", path=cron)
lk = [v for v in SECRETS if v in json.dumps(full) and v in open(cron).read()]
check("leak matrix sched_jobs: command/env secrets masked", not lk, str([SECRETS[v] for v in lk]))
sq = w("leak/s.sql", f"INSERT INTO users (name, password) VALUES ('a', '{sec('pass')}');\nINSERT INTO cfg (k, api_token) VALUES ('x', '{sec('plain')}');\n")
r, I, full = run("sql_seed", path=sq)
lk = [v for v in SECRETS if v in json.dumps(full) and v in open(sq).read()]
check("leak matrix sql_seed: password/token columns masked", not lk, str([SECRETS[v] for v in lk]))
check(f"leak matrix: {n_checked} secrets across {len(FORMS)} container formats, {len(leaks)} leaks", not leaks, str(leaks[:5]))
# decisions
check("refs/paths/flags/booleans under secret names are shown", all(mask_value("db.password", x) == x for x in ("${DB_PASS}", "$DB_PASS", "%DB_PASS%", "$(vault read x)", "{{ db_pass }}", "${{ secrets.X }}", "/etc/pw", "true", "--password")))
check("descriptive suffixes are not secrets (tokenHeader, passwordPolicy, secret.file, token.expiry)", not any(key_secret(k) for k in ("tokenHeader", "passwordPolicy", "secret.file", "token.expiry", "password.min.length", "author", "tokenizer")))
check("actions/checkout@sha and uses: lines keep the action name", mask_text("uses: actions/checkout@" + "a" * 40) == "uses: actions/checkout@" + "a" * 40 and mask_text("go get github.com/x/y@v1.2.3").endswith("@v1.2.3"))
check("masked fingerprint: stable for equal values, different otherwise, never contains the value", fingerprint("hunter22") == fingerprint("hunter22") != fingerprint("hunter23") and "hunter" not in fingerprint("hunter22"))
vals, full = cfg("fp.properties", "a.password=same-secret-1\nb.password=same-secret-1\nc.password=other-secret-2\nd.token=${TOK}\n")
it = {i["key"]: i for i in run("config_read", path=str(FX / "fp.properties"))[1]}
check("config_read items carry the fingerprint (duplicates comparable); refs untouched", it["a.password"]["masked"] == it["b.password"]["masked"] != it["c.password"]["masked"] and it["d.token"]["value"] == "${TOK}" and "masked" not in it["d.token"])
vals, _ = cfg("rk.properties", "db.password=aaa11111\napi.token=bbb22222\n", reveal_keys="db.password")
check("reveal_keys reveals only the named key", vals == {"db.password": "aaa11111", "api.token": "****"}, str(vals))

# ---- 3. TOML ----
vals, full = cfg("Cargo.toml", '[package]\nname = "demo"\nversion = "0.1.0"\nauthors = ["a <a@x>", "b=c"]\n[dependencies]\nserde = { version = "1", features = ["derive"] }\n[target.\'cfg(unix)\'.dependencies]\nlibc = "0.2"\n[[bin]]\nname = "one"\n[[bin]]\nname = "two"\n')
check("toml: real parser (tables, arrays, inline tables, quoted table names, array of tables), no bogus keys, partial=false",
      vals == {"package.name": "demo", "package.version": "0.1.0", "package.authors[0]": "a <a@x>", "package.authors[1]": "b=c", "dependencies.serde.version": "1", "dependencies.serde.features[0]": "derive", "target.cfg(unix).dependencies.libc": "0.2", "bin[0].name": "one", "bin[1].name": "two"} and not full["partial"], str(vals))
_, _, full = run("config_read", path=str(FX / "Cargo.toml"))
check("toml: format reported and line numbers follow tables", {i["key"]: i["line"] for i in full["items"]}["bin[1].name"] == 12 and full["items"][0]["format"] == "toml")
vals, full = cfg("bad.toml", "[a]\nk = 'unterminated\nx = [1,\n")
check("toml: invalid TOML says so (partial reason), still read", full["partial"] and any("toml.parse_error" in r for r in full["partial_reasons"]))
vals, full = cfg("noext.conf", '[tool]\nname = "x"\nlist = ["a", "b"]\n')
check("toml: detected by content when the name does not say, with type guessed reason", full["items"][0]["format"] == "toml" and any("type guessed: toml" in r for r in full["partial_reasons"]))

# ---- 4. multi-document YAML (property: every scalar of every document comes back, no false alias reason) ----
for trial in range(5):
    nd, per = RNG.randint(2, 40), RNG.randint(1, 12)
    docs = ["\n".join(f"k{j}: v{d}_{j}" for j in range(per)) + (f"\nnest:\n  - a{d}\n  - b{d}\n" if d % 2 else "\n") for d in range(nd)]
    vals, full = cfg(f"multi{trial}.yaml", "---\n" + "\n---\n".join(docs) + "\n")
    exp = nd * per + sum(2 for d in range(nd) if d % 2)
    check(f"yaml multi-doc trial {trial}: {nd} docs, {exp} leaves all present, no alias reason", len(vals) == exp and not any("alias" in r for r in full["partial_reasons"]) and vals["doc1.k0"] == "v0_0" and not full["partial"], f"{len(vals)}/{exp}")
vals, full = cfg("anch.yaml", "base: &b\n  user: u\n  port: 5\nprod:\n  <<: *b\n  port: 6\nlist: &l [1, 2]\ncopy: *l\n")
check("yaml anchors/aliases/merge keys expanded, safe loader (no code execution)", vals.get("prod.user") == "u" and vals.get("copy[1]") == "2" and vals.get("base.user") == "u" and not any("alias_not_expanded" in r for r in full["partial_reasons"]), str(vals))
vals, full = cfg("evil.yaml", "a: !!python/object/apply:os.system ['echo pwned']\nb: 1\n")
check("yaml python tags are never constructed", vals.get("b") == "1")
bomb = "a: &a [x,x,x,x,x,x,x,x,x]\n" + "".join(f"{chr(98 + i)}: &{chr(98 + i)} [" + ",".join(f"*{chr(97 + i)}" for _ in range(9)) + "]\n" for i in range(9))
vals, full = cfg("bomb.yaml", bomb)
check("yaml alias bomb is bounded and says so", len(vals) <= 20000 and full["partial"])

# ---- 5. INI continuation lines: parity with configparser (property) ----
for trial in range(8):
    secs = []
    for s in range(RNG.randint(1, 4)):
        lines = [f"[sec{s}]"]
        for k in range(RNG.randint(1, 6)):
            ind = " " * RNG.choice([0, 0, 2])
            parts = [rnd(RNG.randint(1, 12), "abcdefg hij_/.:-") .strip() or "x" for _ in range(RNG.randint(1, 4))]
            lines.append(f"{ind}key{k} = {parts[0]}")
            for q in parts[1:]:
                if RNG.random() < .2:
                    lines.append("")
                if RNG.random() < .15:
                    lines.append(f"{ind}  # comment")
                lines.append(f"{ind}    {q}")
        secs += lines + [""]
    text = "\n".join(secs)
    cp = configparser.ConfigParser(interpolation=None)
    try:
        cp.read_string(text)
    except configparser.Error:
        continue
    exp = {f"{s}.{k}": v for s in cp.sections() for k, v in cp[s].items()}
    vals, full = cfg(f"cp{trial}.ini", text)
    got = {k.lower(): v for k, v in vals.items()}
    check(f"ini trial {trial}: {len(exp)} keys, values identical to configparser (continuation lines are not keys)", got == exp, str({k: (got.get(k), v) for k, v in exp.items() if got.get(k) != v})[:200])
vals, _ = cfg("a.env", "A=1\nexport B='lit $x # no'\nC=\"multi\nline\\tq\" # c\nD=plain # note\nE=\"a#b\"\n")
check(".env: single quotes literal, double quotes span lines + escapes, inline comments, export", vals == {"A": "1", "B": "lit $x # no", "C": "multi\nline\tq", "D": "plain", "E": "a#b"}, str(vals))

# ---- 6. long values, truncation flags, Perl package ----
big = "x" * 1500 + "END"
vals, full = cfg("long.properties", f"short=1\nlong={big}\nhuge=" + "y" * 5000 + "\n")
it = {i["key"]: i for i in full["items"]}
check("max_value_chars default 2000: a 1500-char value is complete, a 5000-char one is cut and disclosed with its full length",
      it["long"]["value"] == big and it["huge"]["truncated_from"] == 5000 and len(it["huge"]["value"]) == 2000 and any("huge" in r and "5000 chars" in r for r in full["partial_reasons"]), str(full["partial_reasons"])[:200])
vals, full = cfg("long.properties", f"long={big}\n", max_value_chars=300)
check("max_value_chars is a parameter", len(full["items"][0]["value"]) == 300 and full["items"][0]["truncated_from"] == 1503)
vals, full = cfg("cut.properties", "a=1\nb=the value is cut mid-sen")
check("file without final newline flagged as possibly truncated", full["partial"] and any("possible_truncation" in r for r in full["partial_reasons"]))
vals, full = cfg("cut.json", '{"a": {"b": "text", "c": ["x", "y')
check("unterminated JSON flagged", any("unterminated" in r for r in full["partial_reasons"]))
vals, full = cfg("ok.properties", "a=1\nb=2\n")
check("complete file is not flagged", not full["partial"])
pl = w("pk/Foo.pm", "package Foo::Bar;\nuse strict;\nsub new { 1 }\npackage Baz 1.2 {\n}\n# package Commented;\n1;\n")
r, I, _ = run("script_outline", path=pl)
check("perl: package declarations extracted (with version / block form, not comments)", {x["name"] for x in I if x.get("kind") == "package"} == {"Foo::Bar", "Baz"}, str([x for x in I if x.get("kind") == "package"]))
print(f"\nfix7: {bad} failure(s)")
sys.exit(1 if bad else 0)
