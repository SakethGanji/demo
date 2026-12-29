"""Session 1a native test (needs Ghidra, slow): native_strings pages instead of silently truncating. Fixture built at run time (MinGW tiny.exe, 40 known strings)."""
import os, re, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent / "s1_fixtures"))
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp(prefix="lite-s1n-home-"))
import build
from lite.tools import dispatch
OUT = Path(tempfile.mkdtemp(prefix="lite-s1n-fx-"))
build.build(OUT)
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}"[:300], flush=True)


if not (OUT / "tiny.exe").exists():
    print("SKIP native_strings paging: MinGW compiler missing")
    sys.exit(0)
T = str(OUT / "tiny.exe")
allr = dispatch("native_strings", {"path": T, "pattern": "fixture-string-number", "limit": 1000})
_full = __import__("json").loads(Path(allr["raw_output"]).read_text()) if "raw_output" in allr else allr   # inline view is budget-paged (8 KB); the evidence file holds every item
total = len(_full.get("items", []))
check("native_strings: ordinary strings are not masked in standard mode", bool(_full.get("items")) and not any("****" in i["value"] for i in _full["items"]))
check("native_strings: baseline finds the 40 fixture strings", total >= 40, f"{total} (raw {allr.get('error', '')})")
seen, off, pages = [], 0, 0
while True:
    r = dispatch("native_strings", {"path": T, "pattern": "fixture-string-number", "limit": 15, "offset": off})
    full = __import__("json").loads(Path(r["raw_output"]).read_text()) if "raw_output" in r else r
    page = full["items"]
    seen += [i["value"] for i in page]
    pages += 1
    if len(page) == 15 and off + 15 < total:
        check(f"page {pages}: states total and next offset, marked partial", r["partial"] is True and f"next offset={off + 15}" in r["summary"] and any("PAGED" in l for l in r["limitations"]), r["summary"])
        off += 15
    else:
        check("last page is not marked PAGED", not any("PAGED" in l for l in r["limitations"]))
        break
check("paging returns every string exactly once", len(seen) == total and len(set(seen)) == len(seen), f"{len(seen)} of {total}")
print("TOTAL", "ok" if not bad else f"{bad} failed")
sys.exit(1 if bad else 0)
