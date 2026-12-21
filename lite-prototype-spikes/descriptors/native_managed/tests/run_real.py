"""Run java_descriptors / net_* over real archives; print compact result + time + peak RSS; save raw JSON. usage: run_real.py tool file..."""
import json, os, resource, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from lite.tools import dispatch

tool, files = sys.argv[1], sys.argv[2:]
out = os.environ.get("OUTDIR", "/tmp")
for f in files:
    t0 = time.time()
    r = dispatch(tool, {"path": f})
    dt = time.time() - t0
    name = os.path.basename(f)
    json.dump(r, open(f"{out}/{tool}_{name}.json", "w"), indent=1)
    if "error" in r:
        print(f"{name}: ERROR {r['error']} {dt:.1f}s"); continue
    full = json.load(open(r["raw_output"]))
    print(f"{name}: {dt:.1f}s rss={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss>>10}MB bytes_returned={r['bytes_returned']} items_total={r['page']['total'] if 'page' in r else '-'} partial={r['partial']}")
    print("  ", r["summary"])
    for l in r["limitations"][4:] if tool == "java_descriptors" else []:
        print("   LIM:", l)
