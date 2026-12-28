#!/usr/bin/env python3
"""Fix round 6 regression tests (all fixtures synthetic, generated into tests/fix6_fixtures):
shared text decoding (BOM / strict UTF-8 / ISO-8859-1 / cp1252, encoding + confidence in evidence, U+FFFD never silent), config type detection with colliding names,
-p flag-word masking, native return-stub filter, synthetic_omitted category, CLR/R2R header consistency, AAR / distribution-zip labels."""
import json, os, shutil, struct, subprocess, sys, tempfile, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp(prefix="lite-fix6-"))
from lite.tools import dispatch
from lite.textdecode import decode_text
from lite.trackb_common import mask_text, mask_kv
from lite.native import return_stub_reason
from lite.identify import _clr_issues, identify_file
from lite import managed

FX = ROOT / "tests/fix6_fixtures"
shutil.rmtree(FX, ignore_errors=True)
FX.mkdir()
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}".rstrip())


def run(tool, **kw):
    r = dispatch(tool, kw)
    return r, (json.load(open(r["raw_output"])).get("items", []) if "raw_output" in r else [])


def w(name, data):
    p = FX / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data if isinstance(data, bytes) else data.encode())
    return str(p)


# ------------------------------------------------ 1. text decoding
lat = "name=Fran\u00e7ois\nsurname=M\u00fcller\nmsg=caf\u00e9 cr\u00e8me\nuni=\\u00e9t\u00e9\n".encode("latin-1")
t, i = decode_text(lat, "a.properties")
check("latin-1 .properties -> iso-8859-1, no U+FFFD", i["encoding"] == "iso-8859-1" and "\ufffd" not in t and "Fran\u00e7ois" in t and i["confidence"] == "medium", str(i))
t, i = decode_text("k=caf\u00e9\n".encode(), "a.properties")
check(".properties valid UTF-8 non-ASCII -> utf-8 chosen and stated", i["encoding"] == "utf-8" and "ISO-8859-1" in i.get("note", ""))
t, i = decode_text("k=v\n".encode(), "a.properties")
check("ascii", i["encoding"] == "ascii")
t, i = decode_text("k=\u2018x\u2019".encode("cp1252"), "a.ini")
check("non-properties fallback is cp1252", i["encoding"] == "cp1252" and "\u2018x\u2019" in t)
t, i = decode_text(b"k=\x81\x8d\n", "a.ini")
check("cp1252-undefined bytes -> latin-1 low confidence + C1 reason", i["encoding"] == "iso-8859-1" and i["confidence"] == "low" and any("control" in r for r in i["reasons"]))
for bom, enc in ((b"\xff\xfe", "utf-16-le"), (b"\xfe\xff", "utf-16-be"), (b"\xff\xfe\x00\x00", "utf-32-le"), (b"\xef\xbb\xbf", "utf-8")):
    raw = bom + "k=\u00e9\u4e2d\n".encode(enc)
    t, i = decode_text(raw, "a.ini")
    check(f"BOM {enc}", t.lstrip("\ufeff") == "k=\u00e9\u4e2d\n" and "BOM" in i["encoding"], i["encoding"])
t, i = decode_text(b"k=\xef\xbf\xbd\n", "a.ini")
check("literal U+FFFD in source -> reason", i["replacement_chars"] == 1 and i["reasons"])
t, i = decode_text(b"k=caf\xc3\xa9 and caf\xe9\n", "a.properties")
check("mixed UTF-8 + latin-1 bytes -> low confidence + reason", i["confidence"] == "low" and any("mixed" in r for r in i["reasons"]))
t, i = decode_text(("k=" + "\u00e9" * 10).encode()[:-1], "a.ini", truncated=True)
check("read-limit cut inside a UTF-8 sequence stays UTF-8", i["encoding"] == "utf-8")

p = w("dec/latin1.properties", lat)
r, items = run("config_read", path=p, reveal=True)
vals = {x["key"]: x["value"] for x in items}
check("config_read latin-1 values exact", vals.get("name") == "Fran\u00e7ois" and vals.get("uni") == "\u00e9t\u00e9" and not any("\ufffd" in v for v in vals.values()))
check("config_read records encoding in limitations + data", any("iso-8859-1" in l and "confidence" in l for l in r["limitations"]) and
      json.load(open(r["raw_output"]))["data"]["text_decoding"][0]["encoding"] == "iso-8859-1")
p = w("dec/bad.ini", b"[s]\nk=\xef\xbf\xbdx\n")
r, _ = run("config_read", path=p)
check("U+FFFD present -> partial with reason", r["partial"] and any("replacement_chars" in x for x in r["partial_reasons"]), str(r["partial_reasons"]))
p = w("dec/utf8.properties", "a=caf\u00e9\n")
r, items = run("config_read", path=p)
check("utf-8 properties not partial", not r["partial"] and items[0]["value"] == "caf\u00e9")
p = w("dec/s.sql", "-- caf\u00e9\nSELECT 1;\n".encode("latin-1"))
r, _ = run("sql_outline", path=p)
check("sql_outline reports decoding", any("text decoding" in l for l in r["limitations"]), str(r.get("error")))
p = w("dec/s.sh", "#!/bin/sh\necho caf\u00e9\n".encode("latin-1"))
r, _ = run("script_outline", path=p)
check("script_outline reports decoding", any("iso-8859-1" in l or "cp1252" in l for l in r["limitations"]))
zp = FX / "dec/res.war"
with zipfile.ZipFile(zp, "w") as z:
    z.writestr("WEB-INF/classes/app.properties", lat)
    z.writestr("WEB-INF/web.xml", "<web-app/>")
r, items = run("archive_resources", path=str(zp), reveal_secrets=True)
vs = [e for it in items if it.get("kind") == "properties" for e in it.get("entries", [])]
check("archive_resources latin-1 properties decoded", any(e["value"] == "Fran\u00e7ois" for e in vs) and not any("\ufffd" in e["value"] for e in vs), str(r.get("error")))
check("archive_resources records encoding", any("iso-8859-1" in l for l in r["limitations"]))
node = shutil.which("node")
if node and (ROOT / "web/node_modules/acorn").exists():
    js = w("dec/app.js", b"var a = 'caf\xe9';\nvar url = 'https://x.example/api';\n")
    r = dispatch("web_endpoints", {"path": js})
    check("web tools report non-UTF-8 source as partial", r.get("partial") and any("decode" in x for x in r.get("partial_reasons", [])) and any("text decoding" in l for l in r["limitations"]), str(r.get("error") or r.get("partial_reasons")))

# ------------------------------------------------ 2. type detection
SEC = "# comment; with semicolon\nsecurity.provider.1=SUN\nsecurity.provider.2=SunRsaSign\njdk.tls.disabledAlgorithms=SSLv3, \\\n   RC4\nkeystore.type=pkcs12\n"
cases = {
    "java.security": (SEC, "properties", False), "app.conf": ("a=1\nb = two\nc.d=3\n", "properties", True), "x.cfg": ("[s]\na=1\n", "ini", False), "y.ini": ("a=1\n", "ini", False),
    "z.env": ("A=1\nB=2\n", "dotenv", False), "nginx.conf": ("server {\n  listen 80;\n}\n", "nginx", False), "site.conf": ("server {\n  listen 80;\n  root /x;\n}\n", "nginx", True),
    "httpd.conf": ("Listen 80\n<VirtualHost *:80>\n  ServerName a.example\n</VirtualHost>\n", "properties", True),
    "noext": ("a=1\nb=2\nc=3\n", "properties", True), "colon.conf": ("a: 1\nb: 2\n", "properties", True),
}
for n, (txt, fmt, guessed) in cases.items():
    p = w(f"types/{n}", txt)
    r, items = run("config_read", path=p, reveal=True)
    got = {x["format"] for x in items}
    g = any("type guessed" in x for x in r.get("partial_reasons", []))
    check(f"type {n}: {fmt}, guessed={guessed}", got == {fmt} and g == guessed and len(items) >= 1, f"got {got} guessed={g} {r.get('partial_reasons')}")
p = w("types/java.security", SEC)
r, items = run("config_read", path=p)
check("java.security keeps all keys incl. continuation", {x["key"] for x in items} == {"security.provider.1", "security.provider.2", "jdk.tls.disabledAlgorithms", "keystore.type"}, str({x["key"] for x in items}))
r, items = run("config_read", path=w("types/blob.dat", "a=1\nb=2\n"), format="ini")
check("format= forces parser, no guess", not any("guessed" in x for x in r.get("partial_reasons", [])) and items and items[0]["format"] == "ini")

# ------------------------------------------------ 3. masking
MSG = ["-processorpath is not valid with --processor-module-path", "use -proc:none to disable", "-proc:none -implicit:none", "pass -prefix=/usr and -print0", "run javac -p -implicit"]
for m in MSG:
    check(f"flag words stay readable: {m[:36]}", mask_text(m) == m, mask_text(m))
for m, secret in (("mysql -u root -pHunter2xyz db", "Hunter2xyz"), ("run --password s3cr3t!", "s3cr3t!"), ("sqlplus u/pw1234@db", "pw1234"), ("-p secretvalue", "secretvalue"), ("curl https://u:abc123@h/x", "abc123"), ("login -pS3cretPass", "S3cretPass")):
    check(f"real secret still masked: {m[:30]}", secret not in mask_text(m), mask_text(m))
check("secret key + plain value masked", mask_kv("db.password", "hunter2") == "****" and mask_kv("api_token", "abc") == "****" and mask_kv("secret.pin", "123456") == "****")
check("secret key + boolean/flag/path not masked", mask_kv("token.required", "true") == "true" and mask_kv("password.file", "/etc/app/pw") == "/etc/app/pw" and mask_kv("key.opt", "--verbose") == "--verbose")
r, items = run("config_read", path=w("mask/m.properties", "compiler.note=-proc:none is used\ndb.password=hunter2\nauth.enabled=false\n"))
vals = {x["key"]: x["value"] for x in items}
check("config_read: messages exact, password masked", vals == {"compiler.note": "-proc:none is used", "db.password": "****", "auth.enabled": "false"}, str(vals))

# ------------------------------------------------ 4. native return-stub filter (synthetic table)
T = [("deferreturn point", "runtime.deferreturn", [("ADD", "RSP,0x18"), ("POP", "RBP"), ("RET", "")], True),
     ("call to _deferreturn alias", "main._deferreturn", [("MOV", "RAX,RBX"), ("XOR", "EAX,EAX"), ("CALL", "x"), ("RET", "")], True),
     ("epilogue stub no call", None, [("ADD", "RSP,0x20"), ("POP", "RBP"), ("RET", "")], True), ("leave ret", None, [("LEAVE", ""), ("RET", "")], True),
     ("arm epilogue", None, [("LDP", "X29,X30,[SP]"), ("ADD", "SP,SP,#0x10"), ("RET", "")], False),
     ("real function", None, [("PUSH", "RBP"), ("MOV", "RBP,RSP"), ("SUB", "RSP,0x20"), ("CALL", "foo"), ("RET", "")], False),
     ("ret with real work", None, [("MOV", "EAX,dword ptr [RDI]"), ("ADD", "EAX,0x1"), ("RET", "")], False), ("long run", None, [("NOP", "")] + [("ADD", "RSP,8")] * 9 + [("RET", "")], False)]
for n, call, ops, rej in T:
    check(f"stub filter: {n}", bool(return_stub_reason(call, ops)) == rej, str(return_stub_reason(call, ops)))

# ------------------------------------------------ 5. synthetic_omitted
cidx = {"pkg.A": [("method", "run", "()V", 1)], "pkg.A$1": [("method", "access$000", "()V", 0x1008), ("method", "lambda$run$0", "()V", 2), ("method", "foo", "()V", 0x1041)],
        "pkg.A$WhenMappings": [("field", "$EnumSwitchMapping$0", "[I", 0x1018)]}
_, om, _ = managed._classfile_extra(cidx, [])
check("synthetic categories counted", om["synthetic"] == 3 and om["lambda"] == 1, str(om))
check("synthetic_omitted surfaced in java_members source", "synthetic_omitted:" in Path(managed.__file__).read_text() and '"synthetic_omitted"' in Path(managed.__file__).read_text())

# ------------------------------------------------ 6. CLR / R2R header consistency
secs = [(0x1000, 0x2000, 0x200, 0x2000)]
d = bytearray(0x3000)
co = 0x200
struct.pack_into("<IHHIII", d, co, 72, 2, 5, 0x1100, 0x100, 1)
check("clean CLR header: no issue", _clr_issues(bytes(d), secs, co, 72, 0x1100, 0x100, 1) == [])
struct.pack_into("<II", d, co + 64, 0x1400, 0x80)
r2r = bytes(d)
check("ManagedNativeHeader without RTR signature -> reason", any("r2r_header" in x for x in _clr_issues(r2r, secs, co, 72, 0x1100, 0x100, 1)))
d[0x600:0x604] = b"RTR\0"
struct.pack_into("<HHII", d, 0x604, 5, 3, 1, 1)
struct.pack_into("<III", d, 0x610, 100, 0x1800, 0x10)
check("valid R2R header: no issue", _clr_issues(bytes(d), secs, co, 72, 0x1100, 0x100, 1) == [])
struct.pack_into("<III", d, 0x610, 100, 0x9000, 0x10)
check("R2R section rva unmapped -> reason", any("not mapped" in x for x in _clr_issues(bytes(d), secs, co, 72, 0x1100, 0x100, 1)))
struct.pack_into("<HH", d, 0x604, 900, 0)
check("R2R major version flipped -> reason", any("major version" in x for x in _clr_issues(bytes(d), secs, co, 72, 0x1100, 0x100, 1)))
check("cb / flag / metadata size damage -> reasons", len(_clr_issues(bytes(d), secs, co, 70, 0x1100, 0x100, 0x80000001)) >= 3 and any("outside the file" in x for x in _clr_issues(bytes(d), secs, co, 72, 0x1100, 0x90000, 1)))

# ------------------------------------------------ 7. file_type labels
def mkzip(name, files):
    p = FX / "labels" / name
    p.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(p, "w") as z:
        for n, b in files.items():
            z.writestr(n, b)
    return str(p)


CLS = b"\xca\xfe\xba\xbe\x00\x00\x00\x34" + b"\0" * 16
fmt = lambda p: identify_file(p)[0].get("format")
check("aar labelled AAR, not APK/DEX", fmt(mkzip("x.aar", {"AndroidManifest.xml": "<manifest/>", "classes.jar": b"PK", "res/a.xml": "<a/>"})) == "AAR")
check("apk with dex stays APK/DEX", fmt(mkzip("x.apk", {"AndroidManifest.xml": "<manifest/>", "classes.dex": b"dex\n035\0"})) == "APK/DEX")
check("distribution zip with webapp classes is ZIP", fmt(mkzip("dist.zip", {"app-1/webapps/ex/WEB-INF/classes/A.class": CLS, "app-1/lib/x.jar": b"PK"})) == "ZIP")
check("plain jar with manifest stays JAR", fmt(mkzip("a.jar", {"META-INF/MANIFEST.MF": "Manifest-Version: 1.0\n", "p/A.class": CLS})) == "JAR")
check("jar without manifest, rooted packages stays JAR", fmt(mkzip("b.jar", {"p/A.class": CLS})) == "JAR")
print(f"\n{'FAIL' if bad else 'OK'}: {bad} failure(s)")
sys.exit(1 if bad else 0)
