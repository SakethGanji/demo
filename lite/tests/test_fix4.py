#!/usr/bin/env python3
"""Fix round 4 regression tests: honest partial/partial_reasons for truncated or capped results, net_metadata, java member recall (no 5000 cap, Kotlin, decompiler timeout),
shell functions, MySQL '#' comments + DELIMITER triggers, Perl linear-time exit-doc scan, Inno detection, elf_info, strings_scan, pe version strings.
Fixtures are synthetic: generated into tests/fix4_fixtures (PE/ELF/jar/Inno marker) or built from tests/fix4_fixtures/Fix4Bank.cs. Run: python tests/test_fix4.py"""
import json, os, shutil, struct, subprocess, sys, tempfile, time, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp(prefix="lite-fix4-"))
from lite.tools import dispatch
from lite import managed
from lite.common import RunResult

FX = ROOT / "tests/fix4_fixtures"
FX.mkdir(exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="fix4-"))
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}".rstrip())


def run(tool, **kw):
    r = dispatch(tool, kw)
    return r, (json.load(open(r["raw_output"])).get("items", []) if "raw_output" in r else [])


def build_pe(path, ndll=3, nfn=40, trunc=None, extra=b""):
    """x86-64 PE with one .idata section holding an import table (ndll DLLs x nfn functions)."""
    va, thunk = 0x1000, 20 * (ndll + 1)
    sec, pos = bytearray(), thunk + ndll * 8 * (nfn + 1)
    hn = {}
    for d in range(ndll):
        for f in range(nfn):
            hn[d, f] = pos
            pos += 2 + len(f"fn_{d}_{f}") + 1 + ((len(f"fn_{d}_{f}") + 1) & 1)
    nm = {}
    for d in range(ndll):
        nm[d] = pos
        pos += len(f"lib{d}.dll") + 1
    sec = bytearray(pos + 16)
    for d in range(ndll):
        struct.pack_into("<IIIII", sec, 20 * d, va + thunk + d * 8 * (nfn + 1), 0, 0, va + nm[d], va + thunk + d * 8 * (nfn + 1))
        sec[nm[d]:nm[d] + 10] = f"lib{d}.dll".encode() + b"\0"
        for f in range(nfn):
            struct.pack_into("<Q", sec, thunk + d * 8 * (nfn + 1) + f * 8, va + hn[d, f])
            n = f"fn_{d}_{f}".encode() + b"\0"
            sec[hn[d, f] + 2:hn[d, f] + 2 + len(n)] = n
    raw = (len(sec) + 0x1ff) & ~0x1ff
    dos = bytearray(0x80)
    dos[:2] = b"MZ"
    struct.pack_into("<I", dos, 0x3C, 0x80)
    opt = bytearray(240)
    struct.pack_into("<HI", opt, 0, 0x20B, 0)
    struct.pack_into("<I", opt, 16, 0x1000)
    struct.pack_into("<Q", opt, 24, 0x140000000)
    struct.pack_into("<II", opt, 32, 0x1000, 0x200)
    struct.pack_into("<II", opt, 56, 0x2000, 0x400)
    struct.pack_into("<HH", opt, 68, 3, 0x8160)
    struct.pack_into("<I", opt, 108, 16)
    struct.pack_into("<II", opt, 120, va, thunk)       # data directory 1 = imports
    img = bytes(dos) + b"PE\0\0" + struct.pack("<HHIIIHH", 0x8664, 1, 0, 0, 0, 240, 0x22) + bytes(opt) + struct.pack("<8sIIIIIIHHI", b".idata", len(sec), va, raw, 0x400, 0, 0, 0, 0, 0xC0000040)
    img += b"\0" * (0x400 - len(img)) + bytes(sec) + b"\0" * (raw - len(sec)) + extra
    Path(path).write_bytes(img[:trunc] if trunc else img)
    return Path(path)


def gcc(out, src, *flags):
    subprocess.run(["gcc", *flags, "-o", str(out), "-x", "c", "-"], input=src.encode(), check=True, capture_output=True)
    return Path(out)


# ---- 1. honesty: truncated / damaged inputs set partial + partial_reasons
ok_pe = build_pe(FX / "pe_ok.exe")
r, _ = run("pe_info", path=str(ok_pe))
check("pe_info intact: 3 DLLs, partial=false, no reasons", "3 imported DLLs" in r["summary"] and not r["partial"] and r["partial_reasons"] == [], r["summary"])
cut = build_pe(FX / "pe_cut_mid_import.exe", trunc=0x400 + 300)
r, _ = run("pe_info", path=str(cut))
check("pe_info truncated in the import table: partial=true with declared-vs-readable reason, summary says INCOMPLETE", r["partial"] and any(x.startswith("pe.imports.truncated") for x in r["partial_reasons"]) and any(x.startswith("pe.section.truncated") and "declares 2560" in x and "readable 300" in x for x in r["partial_reasons"]) and "INCOMPLETE" in r["summary"], str(r["partial_reasons"]))
cut2 = build_pe(FX / "pe_cut_header_only.exe", trunc=0x400)
r, _ = run("pe_info", path=str(cut2))
check("pe_info with the import directory beyond EOF: imports UNREADABLE (never '0 imported DLLs'), reason has declared+readable bytes",
      r["partial"] and "imports UNREADABLE" in r["summary"] and "0 imported" not in r["summary"] and any(x.startswith("pe.imports.unreadable") and "declared 80 bytes" in x and "readable 0" in x for x in r["partial_reasons"]), str(r["partial_reasons"]))
r, _ = run("identify", path=str(cut2))
check("identify on the truncated PE is partial too", r["partial"] and r["partial_reasons"])
from lite.pe import _ver_strings
def vs_blk(key, value=b"", vlen=0, typ=1, kids=()):    # one VS_VERSIONINFO block: wLength, wValueLength, wType, szKey, pad, value, pad, children (each 4-aligned)
    b = struct.pack("<HHH", 0, vlen, typ) + (key + "\0").encode("utf-16-le")
    b += b"\0" * (-len(b) % 4) + value
    b += b"\0" * (-len(b) % 4) + b"".join(k + b"\0" * (-len(k) % 4) for k in kids)
    return struct.pack("<H", len(b)) + b[2:]
vs_str = lambda k, v: vs_blk(k, (v + "\0").encode("utf-16-le") if v else b"", len(v) + 1 if v else 0)
fixed_info = struct.pack("<13I", 0xFEEF04BD, 0x10000, 0x10002, 0x30004, 0x10002, 0x30004, 0, 0, 0, 0, 0, 0, 0)
blob = vs_blk("VS_VERSION_INFO", fixed_info, 52, 0, [vs_blk("StringFileInfo", kids=[vs_blk("040904B0", kids=[vs_str("CompanyName", ""), vs_str("FileDescription", "Real description"), vs_str("LegalCopyright", "")])])])
fx, strs = _ver_strings(blob)
check("version info: empty-string values are '' and never the next field's header bytes", strs.get("CompanyName") == "" and strs.get("FileDescription") == "Real description" and strs.get("LegalCopyright") == "" and fx["file_version"] == "1.2.3.4", str(strs))

# ---- 2. ELF: elf_info, NOBITS, DT_NEEDED, truncation
if shutil.which("gcc"):
    elf = gcc(FX / "hello_elf", 'int g[100]; int zero_data = 7; int main(void){ return g[1] + zero_data; }\n', "-O0")
    r, I = run("elf_info", path=str(elf))
    names = {i["name"]: i for i in I if i["kind"] == "section"}
    check("elf_info: .bss (NOBITS) listed with type, flags, addr, offset, size", names[".bss"]["type"] == "NOBITS" and "W" in names[".bss"]["flags"] and "addr" in names[".bss"], str(names.get(".bss")))
    check("elf_info: NEEDED from the dynamic section (libc.so.6), segments, no partial", r["data"]["needed"] == ["libc.so.6"] and any(i["kind"] == "segment" and i["type"] == "LOAD" for i in I) and not r["partial"])
    check("elf_info: imports/exports come from .dynsym (imports include __libc_start_main)", any(i["kind"] == "import" and i["name"] == "__libc_start_main" for i in I) and r["data"]["counts"]["dynamic_symbols"] >= 2)
    r, _ = run("identify", path=str(elf))
    check("identify: needed_libs from DT_NEEDED, sections include NOBITS", r["data"].get("needed_libs") == ["libc.so.6"] and any(s["name"] == ".bss" for s in r["data"]["sections"]))
    static = gcc(FX / "static_elf", 'void _start(void){ for(;;); }\n', "-static", "-nostdlib", "-O0")
    r, _ = run("identify", path=str(static))
    r2, I2 = run("elf_info", path=str(static))
    check("static ELF: no NEEDED libraries invented (the old string scan reported libc/libpthread)", "needed_libs" not in r["data"] and r2["data"]["needed"] == [] and not r2["data"]["dynamic_present"])
    d = elf.read_bytes()
    (FX / "elf_trunc50").write_bytes(d[:len(d) // 2])
    r, _ = run("elf_info", path=str(FX / "elf_trunc50"))
    check("elf_info on a truncated ELF: partial with sections declared-vs-readable", r["partial"] and any(x.startswith("elf.sections.truncated") and "declared" in x and "readable" in x for x in r["partial_reasons"]), str(r["partial_reasons"]))
    r, _ = run("identify", path=str(FX / "elf_trunc50"))
    check("identify on a truncated ELF: partial=true (was partial=false with only free text)", r["partial"] and r["partial_reasons"])
else:
    print("[skip] ELF tests: gcc not installed")

# ---- 3. strings_scan
blob = b"\0" * 64 + b"hello-ascii-string\0\0" + "wide string é?".encode("utf-16-le")[:20] + b"\0\0" + b"x" * 5 + b"\0\0\0\0" + "WideOnlyHere".encode("utf-16-le") + b"\0" * 8
(FX / "strings.bin").write_bytes(blob)
r, I = run("strings_scan", path=str(FX / "strings.bin"), min_len=6)
check("strings_scan: ASCII and UTF-16LE with offsets", any(i["text"] == "hello-ascii-string" and i["offset"] == 64 and i["encoding"] == "ascii" for i in I) and any(i["text"] == "WideOnlyHere" and i["encoding"] == "utf16" for i in I), str(I[:3]))
big = FX / "many_strings.bin"
big.write_bytes(b"".join(b"str%05d\0" % i for i in range(3000)))
r, I = run("strings_scan", path=str(big), max_items=1000)
check("strings_scan: result over max_items is partial with found-vs-stored counts", r["partial"] and any("3000 strings found, 1000 stored" in x for x in r["partial_reasons"]), str(r["partial_reasons"]))
r, I = run("strings_scan", path=str(big))
pg = dispatch("page", {"cursor": r["next_cursor"]}) if r["next_cursor"] else {}
check("strings_scan: paged with next_cursor, nothing dropped (3000 items stored, 2nd page continues)", len(I) == 3000 and pg.get("items") and pg["items"][0]["offset"] > r["items"][-1]["offset"] and not r["partial"])
r, I = run("strings_scan", path=str(ok_pe), min_len=6)
check("strings_scan: PE strings are mapped to their section", any(i.get("section") == ".idata" and i["text"].startswith("lib") for i in I))

# ---- 4. .NET metadata
dll = FX / "Fix4Bank.dll"
r, I = run("net_metadata", path=str(dll), kind="all")
T = {i["name"]: i for i in I if i["kind"] == "type"}
M = {(i["type"], i["name"]): i for i in I if i["kind"] == "method"}
check("net_metadata: declared counts (6 types, 8 methods, 7 fields) equal the rows listed, partial=false", r["data"]["declared"]["types"] == 6 and r["data"]["declared"]["methods"] == 8 and r["data"]["declared"]["fields"] == 7 and r["data"]["listed"] == {"type": 6, "method": 8, "field": 7, "assembly_ref": 1} and not r["partial"], str(r["data"]))
check("net_metadata: kinds (class/interface/enum/struct), nested type as Outer+Inner, decoded signatures", T["Fix4.Bank.IAudit"]["type_kind"] == "interface" and T["Fix4.Bank.Kind"]["type_kind"] == "enum" and T["Fix4.Bank.Pt"]["type_kind"] == "struct"
      and "Fix4.Bank.Account+Inner" in T and M[("Fix4.Bank.Account", "Count")]["signature"] == "int Count(string[], int)" and M[("Fix4.Bank.Account+Inner", "Ping")]["token"].startswith("0x06"))
check("net_metadata: compiler-generated names flagged, not dropped", any(i["kind"] == "field" and i["name"] == "<Balance>k__BackingField" and i["generated"] for i in I) and T["<Module>"]["generated"])
r2, I2 = run("net_metadata", path=str(dll), kind="methods", type="Account", name="dep")
check("net_metadata: filters (type/name substring)", [i["name"] for i in I2] == ["Deposit"])
d = dll.read_bytes()
(FX / "Fix4Bank_trunc.dll").write_bytes(d[:int(len(d) * 0.3)])
r3 = dispatch("net_metadata", {"path": str(FX / "Fix4Bank_trunc.dll"), "kind": "types"})
check("net_metadata on a truncated assembly: error or partial with reasons, never a clean empty list", "error" in r3 or (r3["partial"] and r3["partial_reasons"]), str(r3.get("error") or r3.get("partial_reasons")))

# ---- 5. member lists have no silent 5000 cap; Kotlin; decompiler timeout is bounded + partial
many = "package big;\npublic class Big {\n" + "".join(f"  public int m{i}(int a) {{ return a + {i}; }}\n" for i in range(6500)) + "}\n"
r = managed._list_members("java_members", str(dll), {"big/Big.java": many}, "cmd", {"name": "t", "version": "1"}, None, None, None)
j = json.load(open(r["raw_output"]))
check("member listing keeps all 6500 members (old cap: 5000) and pages them", len(j["items"]) == 6500 and r["page"]["total"] == 6500 and r["next_cursor"], f"stored={len(j['items'])}")
javac = "/home/user/tools/jdk/bin/javac"
if os.path.exists(javac):
    src = TMP / "jsrc"
    (src / "p").mkdir(parents=True)
    (src / "p/A.java").write_text("package p; public class A { public int f; public void run(int x) {} }\n")
    (src / "p/B.java").write_text("package p; public class B { public String name() { return \"b\"; } }\n")
    subprocess.run([javac, "-nowarn", "-d", str(src / "out"), str(src / "p/A.java"), str(src / "p/B.java")], check=True, capture_output=True)
    jar = FX / "ab.jar"
    with zipfile.ZipFile(jar, "w") as z:
        for f in sorted((src / "out").rglob("*.class")):
            z.write(f, str(f.relative_to(src / "out")))
    real = managed.run_supervised

    def fake(cmd, **kw):    # a decompiler that wrote one Kotlin file and then hit the wall-clock bound
        out = Path(kw["watch"] if not isinstance(kw["watch"], tuple) else kw["watch"][0])
        (out / "p").mkdir(parents=True, exist_ok=True)
        (out / "p/A.kt").write_text("package p\nclass A {\n  var f: Int = 0\n  fun run(x: Int) {\n  }\n}\nobject Util {\n  fun helper() {\n  }\n}\n")
        return RunResult(None, "", "", 301.0, "timeout", tuple(map(str, cmd)))
    managed.run_supervised = fake
    try:
        os.environ["LITE_JAVA_TIMEOUT"] = "301"
        r, I = run("java_members", path=str(jar))
        if "error" in r:
            print(r)
    finally:
        managed.run_supervised = real
        os.environ.pop("LITE_JAVA_TIMEOUT", None)
    types = {i["type"] for i in I}
    check("java_members: decompiler timeout is not an error: partial=true with a vineflower.timeout reason, source written so far is used", r["partial"] and any(x.startswith("vineflower.timeout") for x in r["partial_reasons"]) and "p.A" in types, str(r["partial_reasons"]))
    check("java_members: .kt output is scanned (class + object members) and classes without any source are listed from the class file (source=classfile)",
          any(i["type"] == "p.Util" and i["name"] == "helper" for i in I) and any(i["type"] == "p.B" and i["name"] == "name" and i.get("source") == "classfile" for i in I) and any("java_members.no_source" in x for x in r["partial_reasons"]), str(sorted(types)))
    cutjar = FX / "ab_cut.jar"
    cutjar.write_bytes(jar.read_bytes()[:int(jar.stat().st_size * 0.7)])
    r, _ = run("java_classes", path=str(cutjar))
    check("java_classes on a truncated jar: partial=true (RECOVERED / truncated entries are reasons, not just text)", r["partial"] and r["partial_reasons"], str(r["partial_reasons"]))
    r, _ = run("safe_extract", path=str(cutjar), list_only=True)
    check("safe_extract list_only on a truncated jar: partial=true when the listing failed", r["partial"] and r["partial_reasons"], str(r["partial_reasons"]))
else:
    print("[skip] java tests: javac not found")

# ---- 6. text tools
(TMP / "sh").mkdir()
(TMP / "sh/f.sh").write_text('#!/bin/sh\nnvm_has() {\n  type "$1" > /dev/null 2>&1\n}\nfunction bar {\n  echo bar\n}\nfunction baz() {\n  echo baz\n}\nqux ()\n{\n  echo q\n}\nx=1\nif [ "$x" = 1 ]; then echo yes; fi\nwhile true; do :; done\n')
r, I = run("script_outline", path=str(TMP / "sh/f.sh"))
fn = {i["name"] for i in I if i["kind"] == "function"}
check("script_outline shell: name(){}, function name {}, function name(){}, name () newline { are all found (and keywords are not)", fn == {"nvm_has", "bar", "baz", "qux"}, str(fn))
(TMP / "sql").mkdir()
(TMP / "sql/m.sql").write_text("""# it's a MySQL dump, don't treat this apostrophe as a string
CREATE TABLE a (id int PRIMARY KEY, name varchar(10)) ENGINE=InnoDB;
# another comment with ' quote
CREATE TABLE b (id int, a_id int);
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER ins_a AFTER INSERT ON a FOR EACH ROW BEGIN
  INSERT INTO b VALUES (NEW.id, NEW.id);
END */;;
DELIMITER ;
""")
r, I = run("sql_outline", path=str(TMP / "sql/m.sql"))
kinds = sorted((i["kind"], i["name"]) for i in I)
check("sql_outline MySQL: '#' comments with apostrophes no longer swallow the file; DELIMITER trigger (in /*!50003 */ comments) found", ("TABLE", "a") in kinds and ("TABLE", "b") in kinds and ("TRIGGER", "ins_a") in kinds, str(kinds))
(TMP / "sql/empty.sql").write_text("this is not sql at all, just some prose that has no objects\n")
r, I = run("sql_outline", path=str(TMP / "sql/empty.sql"))
check("sql_outline: zero objects in a non-empty file => partial=true with reason", r["partial"] and any("no objects found" in x for x in r["partial_reasons"]), str(r["partial_reasons"]))
# Perl: whitespace left by POD/heredoc blanking made the exit-doc regex quadratic+ (3 s at 100 lines, minutes at 50k chars)
pod = "=pod\n" + "   some pod words here\n" * 5000 + "=cut\n"
perl = "#!/usr/bin/perl\n# Exit codes: 0 ok, 1 usage, 2 failure\nuse strict;\n" + (pod + "print <<'EOT';\n" + ("      \n" * 4000) + "EOT\nmy $x = 1;\n") * 7
perl += ("\n" * 40000 + "# trailing\n") * 3
p = TMP / "big.pl"
p.write_text(perl)
check("perl pathological input is >= 1 MB", p.stat().st_size >= 1 << 20, str(p.stat().st_size))
t0 = time.time()
r, I = run("script_outline", path=str(p))
dt = time.time() - t0
check("script_outline perl 1 MB POD/heredoc/blank-line input finishes fast (linear scan; was > 300 s)", dt < 30, f"{dt:.1f}s")
check("perl exit-code documentation is still extracted", any(i["kind"] == "exit_doc" and "1 usage" in i["text"] for i in I))

# ---- 7. Inno Setup is detected, never listed as an archive of PE section names
inno = build_pe(FX / "inno_marker.exe", extra=b"\0" * 64 + b"Inno Setup Setup Data (6.2.0) (u)" + b"\0" * 200)
r, I = run("safe_extract", path=str(inno), list_only=True)
check("Inno installer: format=inno, partial=true, reason 'inno script not decoded', no PE-section 'entries'", r["data"]["format"] == "inno" and r["partial"] and "inno script not decoded" in r["partial_reasons"] and not I and r["data"]["version"] == "6.2.0", str(r.get("data")))
r, _ = run("identify", path=str(inno))
check("identify reports installer=inno", r["data"].get("installer") == "inno")

# ---- 8. generic: any limitation admitting damage/caps forces partial=true; cap_list records its cut
from lite.common import make_evidence, cap_list
e = make_evidence("t", engine={"name": "x"}, summary="s", items=[], limitations=["listing is incomplete: archive truncated"])
check("make_evidence: damage admitted in a limitation => partial=true + partial_reasons", e["partial"] and e["partial_reasons"])
rs = []
check("cap_list: cutting records a reason with kept/total", len(cap_list(range(10), 4, "things", rs)) == 4 and rs == ["things: kept 4 of 10"])
e = make_evidence("t", engine={"name": "x"}, summary="s", items=[], limitations=["fine"])
check("make_evidence: clean result stays partial=false with partial_reasons=[]", not e["partial"] and e["partial_reasons"] == [])
print(f"\nfix4: {bad} failure(s)")
sys.exit(1 if bad else 0)
