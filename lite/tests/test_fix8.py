#!/usr/bin/env python3
"""Fix round 8: every tool that emits string literals / raw text masks credential-shaped values by default (reveal= / reveal_keys= opt in).
All secret-shaped content is GENERATED here at run time (string concatenation + random) into a temp dir; nothing secret-shaped is stored in a tracked file."""
import json, os, random, shutil, struct, sys, tempfile, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp(prefix="lite-fix8-"))
from lite.tools import dispatch
from lite.masking import mask_literal, mask_source, mask_deep

TMP = Path(tempfile.mkdtemp(prefix="lite-fix8-fx-"))
bad = 0
RNG = random.Random()
rnd = lambda n, a="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789": "".join(RNG.choice(a) for _ in range(n))


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}".rstrip())


def full(tool, **kw):
    r = dispatch(tool, kw)
    return json.dumps(json.load(open(r["raw_output"])) if "raw_output" in r else r)


S = {"kv": rnd(30), "aws": "AK" + "IA" + rnd(16, "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"), "tok": "gh" + "p_" + rnd(36), "url": rnd(14), "opq": rnd(10) + "7" + rnd(25)}
pair = lambda tool, path, secret, label, **kw: check(f"{tool}: {label} masked by default, shown with reveal=true",
                                                    secret not in (d := full(tool, path=path, **kw)) and secret in full(tool, path=path, reveal=True, **kw), "" if secret not in d else "LEAK")

# ---- compiled artifacts generated at run time ----
elf = TMP / "t.elf"                                    # ELF-like: magic + strings (strings_scan reads bytes, no loader)
elf.write_bytes(b"\x7fELF" + bytes(60) + f"api_secret={S['kv']}\0{S['aws']}\0postgres://svc:{S['url']}@db.local/x\0".encode() + bytes(8))
for k in ("kv", "aws", "url"):
    pair("strings_scan", str(elf), S[k], f"ELF string ({k})")
check("strings_scan reveal_keys=api_secret reveals only that key", S["kv"] in full("strings_scan", path=str(elf), reveal_keys="api_secret") and S["aws"] not in full("strings_scan", path=str(elf), reveal_keys="api_secret"))


def mini_class(strings):                               # hand-assembled class file: constant pool of Utf8 + String entries
    pool, n = b"", 1
    pool += b"\x01" + struct.pack(">H", 4) + b"Leak"; pool += b"\x07" + struct.pack(">H", 1); n += 2
    for s in strings:
        u = s.encode(); pool += b"\x01" + struct.pack(">H", len(u)) + u + b"\x08" + struct.pack(">H", n); n += 2
    return b"\xca\xfe\xba\xbe" + struct.pack(">HHH", 0, 52, n) + pool + struct.pack(">HHHHHHH", 0x21, 2, 0, 0, 0, 0, 0)


jar = TMP / "leak.jar"
with zipfile.ZipFile(jar, "w") as z:
    z.writestr("Leak.class", mini_class([f"api_secret={S['kv']}", S["aws"], f"jdbc:oracle:thin:svc/{S['url']}@db:1521/X", S["opq"], "hello world"]))
for k in ("kv", "aws", "opq"):
    pair("java_strings", str(jar), S[k], f"jar constant ({k})")
check("java_strings keeps benign strings", "hello world" in full("java_strings", path=str(jar)))

tpl = ROOT / "tests/fix5_fixtures/Fix5Str.dll"          # tracked .NET fixture, patched in a temp copy: a user string replaced by a generated credential of the same UTF-16 length
b = tpl.read_bytes()
old = "SELECT id, name FROM accounts WHERE owner = 'x'".encode("utf-16-le")
new = ("api_secret=" + S["kv"] + "ab")[:47].ljust(47, "z").encode("utf-16-le")
check("net fixture patch applies", old in b)
dll = TMP / "leak.dll"
dll.write_bytes(b.replace(old, new))
pair("net_strings", str(dll), S["kv"], ".NET #US string")

# ---- decompiled source and literal-level rules (the same function every *_decompile / dossier / diff tool applies) ----
src = (f'class A {{ String password = "{S["kv"]}"; String ok = "plain text";\n void f() {{ conn.setPassword("{S["url"]}"); DriverManager.getConnection("jdbc:x://h/db", "svc", "{S["opq"]}");\n'
       f'  call("{S["aws"]}"); this.password = password; String u = "https://u:{S["tok"]}@host/x"; auth("Bearer {S["tok"]}"); }} }}')
m = mask_source(src)
check("mask_source: assigned/call-argument/URL/shape/bearer literals masked", not any(v in m for v in S.values()), m[:200])
check("mask_source: code, benign literals and the connection URL stay readable", "this.password = password;" in m and '"plain text"' in m and '"jdbc:x://h/db"' in m)
check("mask_source reveal=True is the identity", mask_source(src, True) == src and mask_literal(S["opq"], True) == S["opq"])
check("mask_literal: benign class/path/word strings not masked", all(mask_literal(x) == x for x in ("com.acme.bank.Service", "/etc/hosts", "hello world", "SELECT id FROM t")))
deep = mask_deep([{"endpoint": f"https://x:{S['url']}@h/p", "apiKey": S["opq"], "sha256": S["opq"], "ok": "fine"}], skip=("sha256",))
check("mask_deep: credential URL and apiKey masked, skipped key kept", S["url"] not in json.dumps(deep) and S["opq"] not in deep[0]["apiKey"] and deep[0]["sha256"] == S["opq"])

# ---- web tools: Node masks secret values itself; everything else goes through the Python masker ----
web = TMP / "web"
web.mkdir()
(web / "app.js").write_text(f'const cfg = {{ apiKey: "{S["opq"]}", endpoint: "https://svc:{S["url"]}@api.local/v1" }};\nconst k = "{S["aws"]}";\nfetch(cfg.endpoint + "/pay");\n')
if (ROOT / "web/node_modules/acorn").exists():
    for tool in ("web_secrets", "web_constants", "web_endpoints"):
        d = full(tool, path=str(web))
        check(f"{tool}: aws key / url credential / apiKey masked by default", S["aws"] not in d and S["url"] not in d and S["opq"] not in d)
    check("web_endpoints reveal=true shows the url credential (opt-in)", S["url"] in full("web_endpoints", path=str(web), reveal=True))
else:
    print("SKIP web tests: web/node_modules missing")

shutil.rmtree(TMP, ignore_errors=True)
print(f"\nfix8: {bad} failure(s)")
sys.exit(1 if bad else 0)
