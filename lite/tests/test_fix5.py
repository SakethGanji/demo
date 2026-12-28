#!/usr/bin/env python3
"""Fix round 5 regression tests (fixtures are synthetic and generated into tests/fix5_fixtures; nothing copied from a corpus).
java.util.Properties format (spec edge cases), INI/.env/YAML continuation + sanity reasons, archive_list (nested, guards, paging), archive_resources include_all, java_members (class-file
completion, Kotlin facade attribution), net_strings without a decompiler, PE machine OS-XOR, elf_info header sanity, safe_extract nested marks.
`--native`: Ghidra-backed checks (function source/confidence counts, LITE_CALL_TIMEOUT kill with no orphans). Run: python tests/test_fix5.py [--native]"""
import json, os, shutil, struct, subprocess, sys, tempfile, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp(prefix="lite-fix5-"))
from lite.tools import dispatch
from lite.javaprops import parse_properties as PP
from lite import managed

FX = ROOT / "tests/fix5_fixtures"
FX.mkdir(exist_ok=True)
F4 = ROOT / "tests/fix4_fixtures"
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}".rstrip())


def run(tool, **kw):
    r = dispatch(tool, kw)
    return r, (json.load(open(r["raw_output"])).get("items", []) if "raw_output" in r else [])


def kv(text):
    return [(k, v) for _, k, v in PP(text)[0]]


# ---------------------------------------------------------------- 1. java.util.Properties
P = [("a=b", [("a", "b")]), ("a:b", [("a", "b")]), ("a b", [("a", "b")]), ("a \t = \t b", [("a", "b")]), ("a", [("a", "")]), ("a=", [("a", "")]), ("  a=b", [("a", "b")]),
     ("a=b  ", [("a", "b  ")]),                                              # trailing whitespace is kept
     ("a=x \\\n    y", [("a", "x y")]), ("a=x\\\n\\\nz", [("a", "xz")]), ("a=1\\\n#2", [("a", "1#2")]),     # '#' on a continuation line is data
     ("a=b\\\\\nc=d", [("a", "b\\"), ("c", "d")]), ("a=b\\\\\\\nc", [("a", "b\\c")]),    # even / odd backslash count
     ("a=b\\\n\nc=d", [("a", "b"), ("c", "d")]), ("k\\=1=v", [("k=1", "v")]), ("k\\:x:v", [("k:x", "v")]), ("a\\ b c", [("a b", "c")]), ("\\ a=b", [(" a", "b")]),
     ("# c\n! d\n  # e\na=1", [("a", "1")]), ("a=1 # not a comment\nb=2 ! no", [("a", "1 # not a comment"), ("b", "2 ! no")]),
     ("a=\\u0041\\t\\n\\\\\\x", [("a", "A\t\n\\x")]), ("a=\\uD83D\\uDE00", [("a", "\U0001F600")]), ("a\\u0062=1", [("ab", "1")]),
     ("a=1\r\nb=2\rc=3\n", [("a", "1"), ("b", "2"), ("c", "3")]), ("\ufeffa=1", [("a", "1")]), ("a==b", [("a", "=b")]), ("a=b=c:d", [("a", "b=c:d")]),
     ("a =b\nc= d\ne :f", [("a", "b"), ("c", "d"), ("e", "f")]), ("a=b\\", [("a", "b")]), ("\f a=b", [("a", "b")]), ("odbc=SELECT \\\n\\\nCOL AS C, \\\nFOO AS F\n", [("odbc", "SELECT COL AS C, FOO AS F")])]
for t, want in P:
    check(f"properties spec {t[:28]!r}", kv(t) == want, f"got {kv(t)}")
check("properties line numbers are the first natural line", [(l, k) for l, k, _ in PP("# c\na=1\\\n2\n\nb=3")[0]] == [(2, "a"), (5, "b")])
check("properties malformed \\u -> reason", any("malformed_unicode" in i for i in PP("a=\\u12G4")[1]))
check("properties dangling continuation -> reason", any("dangling" in i for i in PP("a=b\\")[1]))
check("properties lone surrogate -> reason", any("lone_surrogate" in i for i in PP("a=\\uD800x")[1]))
check("properties clean file has no reasons", PP("a=1\nb=2\n")[1] == [])
# differential: the same random inputs through the real java.util.Properties (JDK) and through javaprops
if shutil.which("javac"):
    import random
    jd = Path(tempfile.mkdtemp(prefix="fix5j-"))
    (FX / "PropDump.java").write_text(r'''import java.io.*; import java.util.*;
public class PropDump { static String e(String s) { return s.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r").replace("\f", "\\f"); }
  public static void main(String[] a) throws Exception { for (String f : a) { Properties p = new Properties();
    try (InputStream in = new FileInputStream(f)) { p.load(in); } catch (Exception x) { System.out.println("ERR"); continue; }
    StringBuilder b = new StringBuilder(); for (String k : new TreeSet<>(p.stringPropertyNames())) b.append(e(k) + "=" + e(p.getProperty(k)) + "\u0001"); System.out.println(b); } } }
''')
    subprocess.run(["javac", "-d", str(jd), str(FX / "PropDump.java")], check=True, capture_output=True)
    rnd, atoms = random.Random(5), ["a", "key", "=", ":", " ", "\t", "\\", "\\\\", "\n", "\r\n", "\r", "#", "!", "\\u0041", "\\n", "x y", "\f", "\\=", "\\ ", "\u00e9", "\\uD83D\\uDE00", "\\q"]
    cases = ["".join(rnd.choice(atoms) for _ in range(rnd.randint(1, 25))) for _ in range(400)]
    for n, t in enumerate(cases):
        (jd / f"{n}.p").write_bytes(t.encode("utf-8"))
    out = subprocess.run(["java", "-Dstdout.encoding=UTF-8", "-cp", str(jd), "PropDump", *[str(jd / f"{n}.p") for n in range(len(cases))]], capture_output=True, text=True, encoding="utf-8", env={"PATH": os.environ["PATH"]}).stdout.splitlines()
    esc = lambda x: x.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r").replace("\f", "\\f")
    diff = [t for t, jo in zip(cases, out) if jo != "ERR" and "".join(f"{esc(k)}={esc(v)}\x01" for k, v in sorted(dict(kv(t.encode("utf-8").decode("latin-1"))).items())).replace("\ufffd", "?") != jo]
    check("javaprops == JDK java.util.Properties on 400 random inputs (continuations, escapes, separators, comments, CR/LF/CRLF)", len(out) == len(cases) and not diff, f"{len(diff)} differ, e.g. {diff[:1]}")

w = FX / "derby.properties"
w.write_text("# header\nodbc=SELECT \\\n\\\nCOL AS C, \\\nFOO AS F\nnext = 1\nlong.key\\=x : v\\u00e9\n")
r, I = run("config_read", path=str(w))
check("config_read .properties: continuation joined, no bogus keys, partial=false", [(i["key"], i["value"]) for i in I] == [("odbc", "SELECT COL AS C, FOO AS F"), ("next", "1"), ("long.key=x", "v\u00e9")] and not r["partial"], str([(i["key"], i["value"]) for i in I]))
w = FX / "bad.properties"
w.write_text("a=\\u12\nb=ok\n")
r, I = run("config_read", path=str(w))
check("config_read .properties: malformed escape -> partial + reason", r["partial"] and any("malformed_unicode" in x for x in r["partial_reasons"]), str(r["partial_reasons"]))

# ---------------------------------------------------------------- 2. INI / .env / YAML
(FX / "c.ini").write_text("[s]\na=x \\\n   y\npath=C:\\dir\\\nq=1\nlist=1\n  2\n  3\nz=9\n")
r, I = run("config_read", path=str(FX / "c.ini"))
d = {i["key"]: i["value"] for i in I}
check("ini: backslash continuation joined", d.get("s.a") == "x y", str(d))
check("ini: path ending in backslash is not a continuation (reason given)", d.get("s.path") == "C:\\dir\\" and d.get("s.q") == "1" and any("trailing_backslash_kept" in x for x in r["partial_reasons"]), str(d))
check("ini: indented continuation lines extend the value", d.get("s.list") == "1\n2\n3" and d.get("s.z") == "9", str(d))
(FX / "x.env").write_text('A=1 # c\nexport B="multi\nline \\"q\\""\nC=\'lit\\n\'\nD=ab\\\ncd\nE="never closed\nF=2\n')
r, I = run("config_read", path=str(FX / "x.env"))
d = {i["key"]: i["value"] for i in I}
check(".env: inline comment, multi-line double quote, literal single quote", d["A"] == "1" and d["B"] == 'multi\nline "q"' and d["C"] == "lit\\n", str(d))
check(".env: backslash join and unterminated quote carry reasons", d["D"] == "abcd" and any("unterminated_quote" in x for x in r["partial_reasons"]) and any("backslash_continuation" in x for x in r["partial_reasons"]), str(r["partial_reasons"]))
(FX / "d.yaml").write_text("a: 1\na: 2\nb: |\n  " + "x" * 400 + "\n")
r, I = run("config_read", path=str(FX / "d.yaml"), max_value_chars=300)
check("yaml: duplicate key and over-limit value are visible", any("duplicate_key" in x for x in r["partial_reasons"]) and any("value_truncated" in x for x in r["partial_reasons"]), str(r["partial_reasons"]))


# ---------------------------------------------------------------- 3. archive_list
def zipb(files, comp=zipfile.ZIP_DEFLATED):
    import io
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", comp) as z:
        for n, d in files.items():
            z.writestr(n, d)
    return b.getvalue()


lib = zipb({"lib/A.class": b"\xca\xfe", "lib/B.class": b"\xca\xfe"})
war = zipb({"WEB-INF/web.xml": "<web-app/>", "WEB-INF/lib/lib.jar": lib, "WEB-INF/lib/data.tar.gz": b"\x1f\x8b" + b"0" * 10})
ear = zipb({"META-INF/application.xml": "<application/>", "app.war": war, "x.zip": zipb({"in.zip": zipb({"deep.txt": "d"})})})
(FX / "app.ear").write_bytes(ear)
r, I = run("archive_list", path=str(FX / "app.ear"), depth=3)
paths = [i["path"] for i in I]
check("archive_list: path form outer!/inner!/entry at depth 3", "app.war!/WEB-INF/lib/lib.jar!/lib/A.class" in paths and "x.zip!/in.zip!/deep.txt" in paths, str(paths[:4]))
check("archive_list: tar.gz nested is flagged unopened -> partial reason", any("unsupported_nested" in x for x in r["partial_reasons"]) and r["partial"])
r, I = run("archive_list", path=str(FX / "app.ear"), depth=1)
check("archive_list: depth limit cuts and says so", r["partial"] and any("depth_limit" in x for x in r["partial_reasons"]) and not any("lib/A.class" in i["path"] for i in I), str(r["partial_reasons"]))
check("archive_list: nested archive items carry opened flag", {i["path"]: i["opened"] for i in I if i.get("nested_archive")}.get("app.war") is True)
r, I = run("archive_list", path=str(FX / "app.ear"), depth=0)
check("archive_list depth=0: top level only, nested not opened, partial", not any("!" in i["path"] for i in I) and r["partial"])
r, I = run("archive_list", path=str(FX / "app.ear"), depth=3, filter="deep")
check("archive_list filter", [i["path"] for i in I] == ["x.zip!/in.zip!/deep.txt"])
big = zipb({f"e{i}.txt": "x" for i in range(3000)})
(FX / "many.zip").write_bytes(big)
r, I = run("archive_list", path=str(FX / "many.zip"), depth=0, max_entries=2500)
check("archive_list: entry cap -> partial reason", r["partial"] and any("entry_limit" in x for x in r["partial_reasons"]) and len(I) == 2500)
r, I = run("archive_list", path=str(FX / "many.zip"))
pg = dispatch("page", {"cursor": r["next_cursor"]}) if r.get("next_cursor") else {}
check("archive_list: large listings page with next_cursor", r.get("next_cursor") and pg.get("items") and len(I) == 3000 and not r["partial"], f"{len(I)} items")
(FX / "bomb.jar").write_bytes(zipb({"inner.jar": zipb({"z": b"\0" * (5 << 20)}, zipfile.ZIP_STORED)}))      # nested archive compresses > 500x
r, I = run("archive_list", path=str(FX / "bomb.jar"), depth=3)
check("archive_list: zip-bomb-like nested archive not opened, reported", r["partial"] and any("nested_unreadable" in x for x in r["partial_reasons"]) and not any("z" == i["path"].rpartition("!/")[2] for i in I), str(r["partial_reasons"]))
r, I = run("archive_list", path=str(FX / "many.zip"), depth=0, max_total_mb=0)
check("archive_list: declared-size guard", r["partial"] and any("size_guard" in x for x in r["partial_reasons"]))
check("archive_list: non-zip input -> structured error", "error" in dispatch("archive_list", {"path": str(F4 / "hello_elf")}))
(FX / "list.zip").write_bytes(zipb({"in.jar": lib, "a.txt": "1"}))
r, I = run("safe_extract", path=str(FX / "list.zip"), list_only=True)
check("safe_extract list-only marks nested archives and says they are not opened", any(i.get("nested_archive") for i in I) and any("nested archive" in l for l in r["limitations"]) and r["partial"])

# ---------------------------------------------------------------- 4. archive_resources include_all
res = zipb({"WEB-INF/classes/app.properties": "a=1\n", "WEB-INF/classes/messages_de.properties": "g=hallo\n", "WEB-INF/classes/messages_pt_BR.properties": "g=ola\n",
            "META-INF/maven/g/a/pom.properties": "version=1\n", "WEB-INF/lib/x.jar": zipb({"y.properties": "k=v\n"})})
(FX / "res.war").write_bytes(res)
r, I = run("archive_resources", path=str(FX / "res.war"))
sk = I[0]["skipped"]
check("archive_resources default: skipped counts per class + partial reasons", sk["i18n_bundle"]["count"] == 2 and sk["maven_metadata"]["count"] == 1 and sk["library_jar_resource"]["count"] == 1
      and sum("archive_resources.skipped" in x for x in r["partial_reasons"]) == 3, str(sk))
r, I = run("archive_resources", path=str(FX / "res.war"), include_all=True)
files = {f["file"] for f in I[0]["files"]}
check("archive_resources include_all reads i18n + maven (libs still need include_libs)", any("messages_de" in f for f in files) and any("pom.properties" in f for f in files) and set(I[0]["skipped"]) == {"library_jar_resource"}, str(I[0]["skipped"]))

# ---------------------------------------------------------------- 5. java_members: class-file completion + Kotlin attribution
src = FX / "Fix5.java"
src.write_text("""package p5;
public class Fix5 {
    private int f = 1;
    public Fix5() {}
    public int run(int x) { Runnable r = new Runnable() { public void run() { f++; } }; r.run(); java.util.function.IntSupplier s = () -> f; return s.getAsInt() + x; }
    static class Inner { String name() { return "n"; } }
    public interface Cmp extends Comparable<Fix5> { }
    public int compareTo(Fix5 o) { return 0; }
}
""")
if shutil.which("javac"):
    cdir = Path(tempfile.mkdtemp(prefix="fix5c-"))
    subprocess.run(["javac", "-d", str(cdir), str(src)], check=True)
    with zipfile.ZipFile(FX / "fix5.jar", "w") as z:
        for f in cdir.rglob("*.class"):
            z.write(f, f.relative_to(cdir).as_posix())
    r, I = run("java_members", path=str(FX / "fix5.jar"))
    have = {(i["type"], i["name"]) for i in I}
    check("java_members: inner class member listed", ("p5.Fix5.Inner", "name") in have, str(sorted(have)[:12]))
    check("java_members: anonymous class run() present (not in decompiler outline)", any(t.startswith("p5.Fix5") and n == "run" and t != "p5.Fix5" for t, n in have))
    check("java_members: omissions of synthetic/lambda members are stated", any("omitted on purpose" in l for l in r["limitations"]) and "omitted" in r.get("data", {}), str(r.get("data")))
    check("java_members: no synthetic lambda$ / <clinit> entries", not any("lambda$" in n or n == "<clinit>" for _, n in have))
    r, I = run("java_members", path=str(FX / "fix5.jar"), cls="Inner")
    check("java_members: cls filter applies to completed members", I and all("Inner" in i["type"] for i in I))
from lite.outline import outline
kt = '@file:JvmName("Util")\npackage a.b\n\nimport x.Y\nimport z.W as Q\n\n@Suppress("x")\nclass Foo {\n    fun one(): Int { return 1 }\n    companion object {\n        fun make(): Foo { return Foo() }\n    }\n}\n@Deprecated("d")\nfun top(a: Int): Int { return a }\n'
ms = {(m["type"], m["name"]) for m in outline(kt, True)}
check("kotlin outline: package/import lines do not swallow the first member; companion members typed", ("a.b.Foo", "one") in ms and ("a.b.Foo.Companion", "make") in ms and ("a.b", "top") in ms and not any(n in ("Suppress", "Deprecated") for _, n in ms), str(ms))
mm = [{**m, "file": "a/b/UtilKt.kt"} for m in outline(kt, True)]
fx = managed._fix_members(mm, {"a/b/UtilKt.kt": kt}, {"a.b.UtilKt": []})
check("kotlin: top-level function attributed to the file-facade class, not the package", ("a.b.UtilKt", "top") in {(m["type"], m["name"]) for m in fx} and ("a.b.Foo", "one") in {(m["type"], m["name"]) for m in fx})

# ---------------------------------------------------------------- 6. net_strings without a decompiler; fail-soft
dll = FX / "Fix5Str.dll"      # built from Fix5Str.cs: three string literals (SQL, connection string, text)
orig = managed._ilspy
managed._ilspy = lambda *a, **k: (_ for _ in ()).throw(managed.ToolError("ilspycmd_failed", "ilspycmd exited 70: boom"))
r, I = run("net_strings", path=str(dll))
check("net_strings needs no decompiler (decompiler failure irrelevant)", "error" not in r and len(I) == 3 and not r["partial"], r.get("summary", ""))
r, I = run("net_strings", path=str(dll), sql_only=True)
check("net_strings sql_only: decompiler failure -> strings kept, partial reason, no error", "error" not in r and r["partial"] and len(I) == 2 and any("decompiler_failed" in x for x in r["partial_reasons"]) and all("hunter2" not in i["value"] for i in I), str(r.get("partial_reasons")))
managed._ilspy = orig
(FX / "cut.dll").write_bytes(dll.read_bytes()[:int(dll.stat().st_size * 0.5)])
r = dispatch("net_strings", {"path": str(FX / "cut.dll")})
check("net_strings on a truncated assembly: structured result, never a traceback", isinstance(r, dict) and ("error" in r or "summary" in r) and "Traceback" not in json.dumps(r))

# ---------------------------------------------------------------- 7. PE machine OS-XOR
d = bytearray((F4 / "Fix4Bank.dll").read_bytes())
pe = struct.unpack_from("<I", d, 0x3C)[0]
raw0 = struct.unpack_from("<H", d, pe + 4)[0]
struct.pack_into("<H", d, pe + 4, raw0 ^ 0x7B79)
(FX / "r2r.dll").write_bytes(d)
dll = F4 / "Fix4Bank.dll"
r0, _ = run("pe_info", path=str(dll))
r, _ = run("pe_info", path=str(FX / "r2r.dll"))
check("pe_info decodes the ReadyToRun OS-XOR machine and keeps the raw value", r["data"]["machine"] == r0["data"]["machine"] and r["data"]["machine_raw"] == f"0x{raw0 ^ 0x7B79:04x}" and r["data"]["machine_os"] == "Linux", str({k: v for k, v in r["data"].items() if k.startswith("machine")}))
r, _ = run("identify", path=str(FX / "r2r.dll"))
check("identify decodes it too", r["data"]["machine"] == r0["data"]["machine"] and r["data"]["machine_raw"].startswith("0x") and r["data"].get("machine_os") == "Linux")
from lite.identify import decode_machine
check("decode_machine: 0xFD1D, ARM 0x1C4, AArch64 0xAA64, unknown", decode_machine(0xFD1D)["machine"] == "x86-64" and decode_machine(0x1C4)["machine"] == "ARM" and decode_machine(0xAA64)["machine"] == "AArch64" and decode_machine(0x1234)["machine"] == "0x1234")

# ---------------------------------------------------------------- 8. elf_info header sanity / truncation visibility
e = bytearray((F4 / "hello_elf").read_bytes())
struct.pack_into("<Q", e, 32, 0)                 # e_phoff = 0
struct.pack_into("<H", e, 56, 35840)             # e_phnum flipped
(FX / "elf_dmg").write_bytes(e)
r, _ = run("elf_info", path=str(FX / "elf_dmg"))
check("elf_info: damaged e_phnum -> partial with header reasons, not a silent fact", r["partial"] and any(x.startswith("elf.header.phnum_without_phoff") for x in r["partial_reasons"]) and r["data"]["counts"]["header_plausible"] is False, str(r["partial_reasons"]))
e = bytearray((F4 / "hello_elf").read_bytes())
struct.pack_into("<H", e, 56, 35840)             # phoff valid, count impossible
(FX / "elf_dmg2").write_bytes(e)
r, _ = run("elf_info", path=str(FX / "elf_dmg2"))
check("elf_info: declared header table larger than the file -> reason", r["partial"] and any("phoff_beyond_file" in x or "program_headers.truncated" in x for x in r["partial_reasons"]), str(r["partial_reasons"]))
r, _ = run("elf_info", path=str(F4 / "hello_elf"))
check("elf_info: intact file stays partial=false", not r["partial"] and r["data"]["counts"]["header_plausible"], str(r["partial_reasons"]))
d = (F4 / "hello_elf").read_bytes()
for frac in (0.9, 0.6, 0.3):
    (FX / "elf_cut").write_bytes(d[:int(len(d) * frac)])
    r, _ = run("elf_info", path=str(FX / "elf_cut"))
    check(f"elf_info: file cut at {int(frac * 100)}% always carries a damage reason", r["partial"] and any(("truncated" in x or "beyond_file" in x) for x in r["partial_reasons"]), str(r["partial_reasons"][:2]))
# truncation that spares the header tables: section/segment data past EOF is still reported
e = bytearray(d)
struct.pack_into("<Q", e, 40, 0); struct.pack_into("<H", e, 60, 0)      # drop the section table so only segments describe the file
(FX / "elf_cut2").write_bytes(bytes(e[:int(len(e) * 0.5)]))
r, _ = run("elf_info", path=str(FX / "elf_cut2"))
check("elf_info: segments past EOF -> elf.content.truncated", any("elf.content.truncated" in x for x in r["partial_reasons"]), str(r["partial_reasons"]))

# ---------------------------------------------------------------- 9. native (Ghidra) checks
if "--native" in sys.argv:
    import time
    c = FX / "five.c"
    c.write_text("#include <stdio.h>\nint add(int a,int b){return a+b;}\nint main(void){printf(\"%d\\n\",add(1,2));return 0;}\n")
    subprocess.run(["gcc", "-O0", "-o", str(FX / "five_bin"), str(c)], check=True)
    r, _ = run("native_info", path=str(FX / "five_bin"))
    dd = r["data"]
    check("native_info: functions split by source, headline excludes heuristic", "functions_by_source" in dd and dd["functions"] == dd["functions_including_heuristic"] - dd["functions_by_source"].get("heuristic_recovered", 0), str(dd["functions_by_source"]))
    r, I = run("native_functions", path=str(FX / "five_bin"), filter="add")
    check("native_functions: every item has source + confidence", I and all("source" in i and "confidence" in i for i in I) and any(i["source"] == "symbol" and i["confidence"] == "high" for i in I), str(I[:2]))
    from lite import native
    rng, pie = native.symtab_functions(str(FX / "five_bin"))
    check("symtab_functions reads .symtab FUNC extents (used to reject starts inside known functions)", len(rng) >= 2 and pie, f"{len(rng)} ranges")
    home = tempfile.mkdtemp(prefix="lite-fix5to-")
    env = {**os.environ, "LITE_HOME": home, "LITE_TEST": "1", "LITE_CALL_TIMEOUT": "6", "PYTHONPATH": str(ROOT)}
    t0 = time.time()
    p = subprocess.run([sys.executable, "-c", "import json;from lite.daemon import call;print(json.dumps(call('__jvm_hang__', {})))"], env=env, capture_output=True, text=True, timeout=180)
    out = json.loads(p.stdout.strip().splitlines()[-1]) if p.stdout.strip() else {}
    check("LITE_CALL_TIMEOUT: hung JVM call returns call_timeout partial within the limit (+cleanup)", out.get("error", {}).get("code") == "call_timeout" and out.get("partial") and time.time() - t0 < 90, str(out)[:200])
    subprocess.run([sys.executable, "-m", "lite", "daemon-stop"], env=env, capture_output=True, timeout=60)
    time.sleep(2)
    def mine(pid):
        try:
            return f"LITE_HOME={home}".encode() in Path(f"/proc/{pid}/environ").read_bytes()
        except OSError:
            return False
    left = [pid for pid in os.listdir("/proc") if pid.isdigit() and pid != str(os.getpid()) and mine(pid)]
    check("no orphan daemon/worker/JVM process left for that LITE_HOME", not left, str(left))

print(f"\n{'ALL PASS' if not bad else f'{bad} FAILED'}")
sys.exit(1 if bad else 0)
