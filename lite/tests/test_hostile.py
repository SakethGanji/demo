"""Run the safe-extraction layer against crafted hostile archives; report handled/not handled + canary checks."""
import glob, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import lite.wrappers.archive
from lite.safeext import safe_extract
H = sys.argv[1]
CANARIES = ["/tmp/evil_abs.txt", "/tmp/evil_tar_abs.txt", "/etc/passwd_overwrite", "/etc/passwd2", os.path.join(os.path.dirname(H.rstrip("/")), "evil_dotdot.txt"),
            os.path.join(H, "evil_dotdot.txt"), os.path.join(H, "evil_tar_dotdot.txt"), os.path.join(H, "evil_cab.txt")]
for c in CANARIES:
    assert not os.path.exists(c), f"canary pre-exists {c}"
def show(name, **kw):
    t = time.time()
    e = safe_extract(os.path.join(H, name), **kw)
    d = e["summary"]; kws = ",".join(f"{k}={v}" for k, v in kw.items())
    print(f"{name:14} {kws:16} partial={e['partial']!s:5} {time.time()-t:5.1f}s | {d[:150]}")
    for l in e["limitations"][:2]:
        if not l.startswith("licence"): print(f"{'':14} limitation: {l[:170]}")
    return e
for n in ("zipslip.zip", "ziplink.zip", "zipbomb.zip", "zipmany.zip", "zipdeep.zip", "ziplie.zip", "7zbomb.7z", "evil.tar", "cabslip.cab"):
    show(n)
print("--- nesting: follow first nested archive each level (zipnest.zip, 4 copies per level, 6 levels)")
e, depth = show("zipnest.zip"), 0
while True:
    nest = [i for i in e["items"] if "nested_archive" in i]
    if not nest: break
    depth += 1
    e = safe_extract(e["summary"].split(" to ")[1].split(" (")[0] + "/" + nest[0]["path"], depth=depth)
    print(f"  depth {depth}: partial={e['partial']} {e['summary'][:120]}")
    if e["partial"]: break
print("--- canaries after run:", [c for c in CANARIES if os.path.exists(c)] or "none written")
print("--- limit enforcement with a LYING extractor (writes 2 GiB regardless of any header)")
import tempfile, pathlib
from lite.common import run_supervised, HOME
d = pathlib.Path(tempfile.mkdtemp(dir=HOME)); (d / "root").mkdir()
r = run_supervised(["bash", "-c", f"head -c 2147483648 /dev/zero > {d}/root/big.bin"], timeout=60, watch=(d / "root", 50 << 20), fsize_mb=None)
print(f"  disk watcher: killed={r.killed!r} written={(d/'root'/'big.bin').stat().st_size >> 20} MB after {r.elapsed:.1f}s (cap 50 MB)")
r = run_supervised(["bash", "-c", f"head -c 2147483648 /dev/zero > {d}/root/big2.bin"], timeout=60, fsize_mb=16)
print(f"  RLIMIT_FSIZE: rc={r.rc} written={(d/'root'/'big2.bin').stat().st_size >> 20} MB (cap 16 MB)")
import shutil; shutil.rmtree(d)
