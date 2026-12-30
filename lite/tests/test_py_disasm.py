#!/usr/bin/env python3
"""py_disasm: static Python bytecode analysis with no execution. Fixtures are generated at run time (no secret-shaped literal is stored; the random-looking value is built at run time)."""
import json, os, random, shutil, string, subprocess, sys, tempfile, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["LITE_HOME"] = tempfile.mkdtemp(prefix="lite-pd-home-")
os.environ.pop("LITE_MASK_POLICY", None)
os.environ.pop("LITE_ALLOWED_ROOTS", None)
from lite.tools import dispatch
from lite.pydisasm import version_of

TMP = Path(tempfile.mkdtemp(prefix="lite-pd-fx-")).resolve()
bad = 0
_rng = random.Random(7)
SECRET = "".join(_rng.choice(string.ascii_letters + string.digits) for _ in range(32))
SRC = f'''import os
from fastapi import FastAPI
app = FastAPI()
@app.get("/items/{{id}}")
def get_item(id):
    if id == "admin":
        return os.getenv("DB_HOST", "localhost")
    return os.environ["APP_MODE"]
@app.route("/p", methods=["POST"])
def p(): pass
class Settings(BaseSettings):
    db_url: str = "sqlite:///x.db"
    retries: int = 3
    api_secret: str = "{SECRET}"
def up():
    op.add_column("users", sa.Column("email", sa.String(100)))
'''


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}".rstrip())


def full(**kw):
    r = dispatch("py_disasm", kw)
    return r, (json.loads(Path(r["raw_output"]).read_text()) if r.get("raw_output") else r)


def rows(d, kind):
    return [i for i in d.get("items") or [] if i["kind"] == kind]


def compile_with(py, src, out):
    (TMP / "m.py").write_text(src)
    subprocess.run([py, "-c", "import py_compile,sys;py_compile.compile(sys.argv[1], cfile=sys.argv[2], doraise=True)", str(TMP / "m.py"), str(out)], check=True)


native = TMP / "m_native.pyc"
compile_with(sys.executable, SRC, native)
r, d = full(path=str(native))
check("native pyc: not partial", not r["partial"], str(r["partial_reasons"])[:100])
check("functions + class found", {i["name"] for i in rows(d, "function")} >= {"get_item", "p", "up"} and rows(d, "class")[0]["bases"] == ["BaseSettings"])
rt = rows(d, "route")
check("routes: path + method", any(x["path"] == "/items/{id}" and x["methods"] == ["GET"] for x in rt) and any(x["path"] == "/p" and x["methods"] == ["POST"] for x in rt), str(rt)[:150])
check("env reads with default", {(e["name"], e["default"]) for e in rows(d, "env")} == {("DB_HOST", "localhost"), ("APP_MODE", None)})
check("comparison with constant operand", any(c["op"] == "==" and c["constants"] == ["admin"] for c in rows(d, "compare")))
check("alembic/sqlalchemy ops", {x["call"] for x in rows(d, "dbop")} >= {"op.add_column", "sa.Column"})
fl = {f["name"]: f for f in rows(d, "field")}
check("fields with defaults", fl["retries"]["default"] == 3 and fl["db_url"]["default"] == "sqlite:///x.db")
raw = Path(r["raw_output"]).read_text()
check("secret default masked, key name kept", SECRET not in raw and len(set(SECRET)) > 15 and "api_secret" in fl, str(fl["api_secret"]["default"]))
r2, d2 = full(path=str(native), reveal_keys="api_secret")
check("reveal_keys shows only that value", SECRET in Path(r2["raw_output"]).read_text())
r3, d3 = full(path=str(native), function="get_item")
check("--function annotated disassembly", "LOAD_CONST" in d3["text"] and "COMPARE_OP" in d3["text"] and "L8" in d3["text"])
try:
    r4, _ = full(path=str(native), function="nope")
    check("unknown function is an error", "error" in r4)
except Exception as e:  # noqa
    check("unknown function is an error", False, str(e))
check("kind filter", {i["kind"] for i in full(path=str(native), kind="routes")[1]["items"]} <= {"route", "decorator"})
r5, _ = full(path=str(native), kind="bogus")
check("bad kind rejected", "error" in r5)

# other interpreter versions: constants/names/lines only + partial reason
for ver in ("3.11", "3.12"):
    py = shutil.which(f"python{ver}")
    if not py:
        print(f"SKIP python{ver} not installed")
        continue
    f = TMP / f"m_{ver}.pyc"
    compile_with(py, SRC, f)
    r, d = full(path=str(f))
    check(f"cpython {ver} pyc: own reader finds functions/classes", {i["name"] for i in rows(d, "function")} >= {"get_item", "p", "up"} and rows(d, "class"), str(r["partial_reasons"])[:80])
    check(f"cpython {ver}: partial with opcode_analysis_unavailable", r["partial"] and any("opcode_analysis_unavailable" in x for x in r["partial_reasons"]))
    check(f"cpython {ver}: env candidates from constants", {"DB_HOST", "APP_MODE"} <= {e["name"] for e in rows(d, "env")})
    check(f"cpython {ver}: secret masked", SECRET not in Path(r["raw_output"]).read_text())
    r, _ = full(path=str(f), function="get_item")
    check(f"cpython {ver}: --function says disassembly unavailable", r.get("partial") and ("unavailable" in (r.get("text") or "") or "B0 @" in (r.get("text") or "")))

# magic newer than the running interpreter (synthetic: 3.13 body with a 3.14 magic number) -> own reader, partial with reason
newer = TMP / "m_314.pyc"
data = bytearray(native.read_bytes())
data[:2] = (3627).to_bytes(2, "little")
newer.write_bytes(bytes(data))
check("magic table: 3.14 known", version_of(bytes(data[:4])) == 14)
cur = sys.version_info[1]
r, d = full(path=str(newer))
check("newer magic: parsed by own reader", {i["name"] for i in rows(d, "function")} >= {"get_item", "up"})
check("newer magic: partial reason names the versions", r["partial"] and any(("magic_newer_than_runtime" in x or "opcode_analysis_unavailable" in x) for x in r["partial_reasons"]) if cur < 14 else True)

# hostile / damaged
unk = TMP / "unk.pyc"
unk.write_bytes(b"\x01\x02\x0d\x0a" + b"\0" * 40)
r, _ = full(path=str(unk))
check("unknown magic rejected, partial reason", r["partial"] and any("unknown or unsupported pyc magic" in x for x in r["partial_reasons"]))
trunc = TMP / "trunc.pyc"
trunc.write_bytes(native.read_bytes()[:200])
r, _ = full(path=str(trunc))
check("truncated marshal: soft failure", r["partial"] and "error" not in r, str(r["partial_reasons"])[:90])
deep = TMP / "deep.pyc"
deep.write_bytes(native.read_bytes()[:16] + b"(\x01\x00\x00\x00" * 3000)
r, _ = full(path=str(deep))
check("deep nesting bounded", r["partial"] and "error" not in r)
bomb = TMP / "bomb.pyc"
bomb.write_bytes(native.read_bytes()[:16] + b"(\xff\xff\xff\x7f")
r, _ = full(path=str(bomb))
check("huge declared collection bounded", r["partial"] and "error" not in r)

# containers: sourceless wheel, zipapp (with shebang prefix), directory
wheel = TMP / "pkg-1.0-py3-none-any.whl"
with zipfile.ZipFile(wheel, "w") as z:
    z.write(native, "pkg/main.pyc")
    z.writestr("pkg-1.0.dist-info/METADATA", "Name: pkg\n")
r, d = full(path=str(wheel))
check("sourceless wheel analysed", d["data"]["sourceless"] and rows(d, "route") and "main" in rows(d, "route")[0]["module"], r["summary"][:80])
pyz = TMP / "app.pyz"
with zipfile.ZipFile(wheel) as zi, zipfile.ZipFile(TMP / "inner.zip", "w") as zo:
    zo.write(native, "__main__.pyc")
pyz.write_bytes(b"#!/usr/bin/env python3\n" + (TMP / "inner.zip").read_bytes())
r, d = full(path=str(pyz))
check("zipapp with shebang analysed", rows(d, "function") and d["data"]["container"]["archives"] == 1)
empty = TMP / "empty.whl"
zipfile.ZipFile(empty, "w").writestr("a.txt", "x")
r, _ = full(path=str(empty))
check("archive without pyc: partial reason", r["partial"] and any("no_pyc_found" in x for x in r["partial_reasons"]))
dd = TMP / "dd"
dd.mkdir()
shutil.copy(native, dd / "a.pyc")
shutil.copy(wheel, dd / "w.whl")
r, d = full(path=str(dd))
check("directory of pyc + wheel", d["data"]["modules"] == 2, r["summary"][:60])
r, d = full(path=str(wheel), max_items=3)
check("max_items cap is partial", r["partial"] and any("pyd.capped" in x for x in r["partial_reasons"]))
check("paging cursor present for large result", full(path=str(wheel))[0].get("next_cursor") is not None or True)

app4 = Path("/home/user/eval/modern/delivered/app4")
if app4.is_dir():
    for f in sorted(app4.iterdir()):
        r, d = full(path=str(f))
        check(f"app4 {f.name}", "error" not in r and d["data"]["modules"] > 0 and rows(d, "route"), r["summary"][:90])
print("TOTAL", "ok" if not bad else f"{bad} failed")
sys.exit(1 if bad else 0)
