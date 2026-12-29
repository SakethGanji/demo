#!/usr/bin/env python3
"""Fix round 12: ordinary strings (identifiers, paths, SQL, log lines, hostnames, versions, UUIDs, digests, class names, ids) are NOT masked in standard mode by the shared masker, strings_scan and
java_strings; paging counts every string once. Nothing secret-shaped is stored here; the random-looking token is generated at run time."""
import json, os, random, struct, sys, tempfile, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["LITE_HOME"] = tempfile.mkdtemp(prefix="lite-fix12-home-")
os.environ.pop("LITE_MASK_POLICY", None)
os.environ.pop("LITE_ALLOWED_ROOTS", None)
from lite.tools import dispatch
from lite.masking import mask_literal, random_token

TMP = Path(tempfile.mkdtemp(prefix="lite-fix12-fx-")).resolve()
bad = 0
ORDINARY = ["fixture-string-number-07-abcdef", "ordinary_snake_case_name_2024_v2", "src/main/java/com/acme/service/FooBarService.java", "/usr/lib/x86_64-linux-gnu/libfoo-2.31.so.1",
            "SELECT id, name FROM users WHERE created_at > now() - interval '7 days'", "Connection to db-prod-01.example.internal established after 3 retries", "3.14.159-rc1-build20240101",
            "550e8400-e29b-41d4-a716-446655440000", "d41d8cd98f00b204e9800998ecf8427e", "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08", "com.acme.service.UserAccountManagerImpl",
            "UserAccountManagerFactoryBean", "1234567890123", "request-timeout-milliseconds-default", "api.v2.internal.example.com", "Failed to open file: no such file or directory", "release-2024-11-05-hotfix-12"]


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}".rstrip())


def full(tool, **kw):
    r = dispatch(tool, kw)
    return r, (json.loads(Path(r["raw_output"]).read_text()) if r.get("raw_output") else r)


check("shared masker keeps ordinary strings", [s for s in ORDINARY if mask_literal(s) != s] == [], str([s for s in ORDINARY if mask_literal(s) != s]))
rng = random.Random()
tok = "".join(rng.choice("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789") for _ in range(32))
check("random-looking token is still masked", mask_literal(tok) != tok and random_token(tok))
check("random token inside a hyphenated name is masked", random_token("session-" + tok), "")

data = ("\n".join(ORDINARY) + "\n").encode()
elf = TMP / "ord.bin"
elf.write_bytes(b"\x7fELF" + b"\0" * 60 + data)
r, f = full("strings_scan", path=str(elf))
txt = [i["text"] for i in f["items"]]
check("strings_scan keeps ordinary strings", all(s in txt for s in ORDINARY), str([s for s in ORDINARY if s not in txt]))
check("strings_scan: no masked item", not any("****" in t for t in txt))


def mini_class(strings):
    pool, n = b"\x01" + struct.pack(">H", 4) + b"Leak" + b"\x07" + struct.pack(">H", 1), 3
    for s in strings:
        u = s.encode(); pool += b"\x01" + struct.pack(">H", len(u)) + u + b"\x08" + struct.pack(">H", n); n += 2
    return b"\xca\xfe\xba\xbe" + struct.pack(">HHH", 0, 52, n) + pool + struct.pack(">HHHHHHH", 0x21, 2, 0, 0, 0, 0, 0)


jar = TMP / "ord.jar"
with zipfile.ZipFile(jar, "w") as z:
    z.writestr("Leak.class", mini_class(ORDINARY))
r, f = full("java_strings", path=str(jar))
vals = [i["value"] for i in f["items"]]
check("java_strings keeps ordinary strings", all(s in vals for s in ORDINARY), str([s for s in ORDINARY if s not in vals]))
r1, f1 = full("strings_scan", path=str(elf), min_len=4)
check("strings_scan summary counts every string once", len(f1["items"]) == len(set(i["offset"] for i in f1["items"])) and len(f1["items"]) >= len(ORDINARY))
print("TOTAL", "ok" if not bad else f"{bad} failed")
sys.exit(1 if bad else 0)
