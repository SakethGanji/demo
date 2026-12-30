"""unit_planner tests on run-time generated mini projects (all languages): graph edges, cycle SCC, ordering, size cap, risk tags, ledger ingest."""
import json, os, sys, tempfile
from pathlib import Path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp(prefix="lite-plan-"))
from lite.planner import unit_planner

bad = 0
def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}")

def mk(d, files):
    for rel, t in files.items():
        p = Path(d) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t)

def plan(d, **kw):
    out = Path(d) / "_plan.json"
    r = unit_planner(path=str(d), out=str(out), **kw)
    return json.loads(out.read_text()), r

def edges(pl):
    uf = {f: u["id"] for u in pl["units"] for f in u["files"]}
    return {(a, b) for u in pl["units"] for a in [u["id"]] for b in u["deps"]}, uf

def before(pl, a_file, b_file):
    """unit of a_file is ordered before (or is) the unit of b_file"""
    uf = {f: i for i, u in enumerate(pl["units"]) for f in u["files"]}
    return uf[a_file] <= uf[b_file]

with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    mk(d / "java", {
        "src/a/Util.java": "package a;\npublic class Util { static java.math.BigDecimal r(java.math.BigDecimal x){ return x.setScale(2, java.math.RoundingMode.HALF_UP);} }\n",
        "src/a/Svc.java": "package a;\nimport a.Util;\npublic class Svc { void f(){ Util.r(null);} }\n",
        "src/b/Ctl.java": "package b;\nimport a.Svc;\n@RestController\npublic class Ctl { Svc s; public static void main(String[] x){} }\n",
        "src/b/Wild.java": "package b;\nimport a.*;\nclass Wild { Util u; }\n"})
    pl, r = plan(d / "java")
    fl = {f for u in pl["units"] for f in u["files"]}
    check("java: 4 files, order util<svc<ctl", before(pl, "src/a/Util.java", "src/a/Svc.java") and before(pl, "src/a/Svc.java", "src/b/Ctl.java") and len(fl) == 4)
    check("java: wildcard import edge", "src/a/Util.java" in {x for u in pl["units"] if any("Wild" in f for f in u["files"]) for dep in u["deps"] for x in next(v["files"] for v in pl["units"] if v["id"] == dep)} or any("Wild" in f and "Util" in f2 for u in pl["units"] for f in u["files"] for f2 in u["files"]))
    check("java: money risk tag", any("money" in u["risk"] for u in pl["units"] if "src/a/Util.java" in u["files"]))
    check("java: entry points main+route", any(set(e["kinds"]) >= {"main", "route"} for e in pl["inventory"]["entry_points"]))
    check("java: playbook", pl["units"][0]["playbook"][0] == "java-spring.md")

    mk(d / "cyc", {"p/A.java": "package p;\nclass A { B b; }\n", "p/B.java": "package p;\nclass B { C c; }\n", "p/C.java": "package p;\nclass C { A a; }\n", "p/D.java": "package p;\nclass D { A a; }\n" + "class Pad {}\n" * 30})
    pl, r = plan(d / "cyc", max_unit_lines=20)
    cyc = [u for u in pl["units"] if "cycle" in u["flags"]]
    check("cycle: A,B,C kept in one unit, flagged", len(cyc) == 1 and sorted(cyc[0]["files"]) == ["p/A.java", "p/B.java", "p/C.java"] and pl["graph"]["cycles"] == 1)
    check("cycle: D after cycle unit", before(pl, "p/A.java", "p/D.java"))

    mk(d / "py", {"pkg/__init__.py": "", "pkg/util.py": "from decimal import Decimal, ROUND_HALF_EVEN\ndef q(x): return Decimal(x).quantize(Decimal('0.01'), ROUND_HALF_EVEN)\n",
                  "pkg/core.py": "from . import util\nimport datetime\ndef f(): return util.q('1')\n", "app.py": "import pkg.core\nfrom pkg.util import q\nif __name__ == '__main__':\n    pass\n",
                  "bad.py": "def (:\n", "tests/test_core.py": "import pkg.core\n"})
    pl, r = plan(d / "py")
    check("python: ordering util<core<app", before(pl, "pkg/util.py", "pkg/core.py") and before(pl, "pkg/core.py", "app.py"))
    check("python: relative import edge", any("pkg/util.py" in u["files"] for u in pl["units"] if "pkg/core.py" in u["files"]) or before(pl, "pkg/util.py", "pkg/core.py"))
    check("python: tests excluded from units but inventoried", "tests/test_core.py" not in {f for u in pl["units"] for f in u["files"]} and pl["inventory"]["source_files"] == 6)
    check("python: tags money+datetime, entry main", any({"money", "datetime"} <= set(u["risk"]) for u in pl["units"]) and any("main" in e["kinds"] for e in pl["inventory"]["entry_points"]))

    mk(d / "js", {"src/a.ts": "export const a = 1;\n", "src/b.js": "const a = require('./a');\nmodule.exports = a;\n", "src/c.ts": "import { x } from './b.js';\nimport 'left-pad';\n",
                  "src/lib/index.ts": "export * from '../c';\n", "src/m.ts": "import l from './lib';\n"})
    pl, r = plan(d / "js")
    check("js/ts: a<b<c<lib<m", all(before(pl, x, y) for x, y in [("src/a.ts", "src/b.js"), ("src/b.js", "src/c.ts"), ("src/c.ts", "src/lib/index.ts"), ("src/lib/index.ts", "src/m.ts")]))
    check("js/ts: bare specifier ignored", pl["graph"]["edges"] == 4, f"edges={pl['graph']['edges']}")

    mk(d / "cs", {"Core/Money.cs": "namespace Bank.Core { public class Money { public decimal v; } }\n", "Svc/Pay.cs": "using Bank.Core;\nnamespace Bank.Svc { public class Pay { Money m; static void Main(){} } }\n"})
    pl, r = plan(d / "cs")
    check("csharp: using edge + order", before(pl, "Core/Money.cs", "Svc/Pay.cs") and pl["graph"]["edges"] == 1)

    mk(d / "php", {"src/Model.php": "<?php\nnamespace App;\nclass Model {}\n", "src/Repo.php": "<?php\nnamespace App;\nuse App\\Model;\nclass Repo { function q(){ return mysqli_query($c,'SELECT * FROM t'); } }\n",
                   "index.php": "<?php\nrequire_once 'src/Repo.php';\necho $_GET['x'];\n"})
    pl, r = plan(d / "php")
    check("php: use + require edges", before(pl, "src/Model.php", "src/Repo.php") and before(pl, "src/Repo.php", "index.php") and pl["graph"]["edges"] == 2, f"edges={pl['graph']['edges']}")
    check("php: db tag", any("db" in u["risk"] for u in pl["units"] if "src/Repo.php" in u["files"]))

    mk(d / "go", {"go.mod": "module ex.com/m\n", "util/u.go": "package util\nfunc Q() {}\n", "main.go": "package main\nimport (\n\t\"fmt\"\n\t\"ex.com/m/util\"\n)\nfunc main() { util.Q() }\n"})
    pl, r = plan(d / "go")
    check("go: package import edge, main entry", before(pl, "util/u.go", "main.go") and pl["graph"]["edges"] == 1 and any("main" in e["kinds"] for e in pl["inventory"]["entry_points"]))

    mk(d / "c", {"inc/lib.h": "int f(void);\n", "lib.c": "#include \"inc/lib.h\"\nint f(void){return 1;}\n", "main.c": "#include <stdio.h>\n#include \"inc/lib.h\"\nint main(void){return f();}\n"})
    pl, r = plan(d / "c")
    check("c: include edges", before(pl, "inc/lib.h", "main.c") and before(pl, "inc/lib.h", "lib.c") and pl["graph"]["edges"] == 2)

    big = {f"m/F{i}.java": "package m;\n" + "\n".join(f"class F{i}x{j} {{}}" for j in range(30)) + (f"\nclass Z{i} {{ F{i-1}x0 d; }}\n" if i else "\n") for i in range(10)}
    mk(d / "big", big)
    pl, r = plan(d / "big", max_unit_lines=80)
    over = [u for u in pl["units"] if u["loc"] > 80]
    check("size cap: no unit above cap (no cycles here)", not over and len(pl["units"]) > 3, f"units={len(pl['units'])}")
    allf = [f for u in pl["units"] for f in u["files"]]
    check("size cap: every file in exactly one unit", sorted(allf) == sorted(big) and len(allf) == len(set(allf)))
    idx = {u["id"]: i for i, u in enumerate(pl["units"])}
    check("order: every dep precedes its dependant", all(idx[x] < idx[u["id"]] for u in pl["units"] for x in u["deps"]))
    mk(d / "huge", {"m/H.java": "package m;\n" + "\n".join(f"class H{j} {{}}" for j in range(100))})
    pl, r = plan(d / "huge", max_unit_lines=50)
    check("oversize single file flagged + partial", "oversize_file" in pl["units"][0]["flags"] and r["partial"])

    mk(d / "rx", {"r.py": "import re\na=re.compile('a')\nb=re.compile('b')\nc=re.sub('x','y','z')\nopen('f')\nimport threading\n"})
    pl, r = plan(d / "rx")
    check("risk: regex-heavy, file-io, concurrency", {"regex-heavy", "file-io", "concurrency"} <= set(pl["units"][0]["risk"]))

    db = str(d / "l.db")
    r = unit_planner(path=str(d / "cyc"), ledger=db, max_unit_lines=20)
    from lite.ledger import Ledger
    n = Ledger(db).db.execute("SELECT COUNT(*) FROM units").fetchone()[0]
    check("ledger ingest adds units", n == 2 and "2 units added" in r["data"]["ledger"], str(r["data"]["ledger"]))
    r = unit_planner(path=str(d / "cyc"), ledger=db, max_unit_lines=20)
    check("ledger ingest idempotent", "0 units added, 2 already" in r["data"]["ledger"])
    r = unit_planner(path=str(d / "big"), max_unit_lines=80, limit=2)
    check("paged output + partial note", len(r["items"]) <= 2 and any("offset" in l for l in r["limitations"]))
sys.exit(1 if bad else 0)
