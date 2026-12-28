"""Per-archive summary table: identify + java_descriptors + paging check (every page <= 8192 B and pages reassemble to total)."""
import json, os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp())
from lite.tools import dispatch
for f in sys.argv[1:]:
    t0 = time.time(); ident = dispatch("identify", {"path": f})["data"]; ti = time.time() - t0
    t0 = time.time(); r = dispatch("java_descriptors", {"path": f}); td = time.time() - t0
    pages, got, mx = 1, len(r["items"]), r["bytes_returned"]
    while r.get("next_cursor"):
        r = dispatch("page", {"cursor": r["next_cursor"]}); pages += 1; got += len(r["items"]); mx = max(mx, r["bytes_returned"])
    full = json.load(open(r["raw_output"]))
    kinds = {}
    for i in full["items"]:
        if "part" not in i: kinds[i["kind"]] = kinds.get(i["kind"], 0) + 1
    print(f"{os.path.basename(f):32s} {os.path.getsize(f)/1e6:6.1f}MB identify={ident['format']}/{ident.get('java_release')} mods={len(ident.get('modules', []))} nested_cls={ident.get('nested_classes')} ({ti:.2f}s) | desc {td:.2f}s items={len(full['items'])} pages={pages} maxpage={mx}B ok={got == len(full['items']) and mx <= 8192} partial={full['partial']} {dict(sorted(kinds.items()))}")
