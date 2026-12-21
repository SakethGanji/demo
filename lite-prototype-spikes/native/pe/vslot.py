import sys, os, json
root = sys.argv[1]; sys.argv = ['x', root]
sys.path.insert(0, '/tmp/claude-0/w')
from drv import run
f = "/home/user/eval/heldout/native/bin/accts_O2_stripped"
for a in ("0x101570", "0x101580", "0x1015f0", "0x101600", "0x101610"):
    r = run("native_decompile", path=f, target=a)
    if "error" in r: print(a, "ERROR", r["error"]["code"], r["error"]["message"][:100]); continue
    t = (r.get("_full") or {}).get("text") or r.get("text") or ""
    print(a, "OK", r["summary"], "| limitation:", [l[:90] for l in r["limitations"] if "INFERRED" in l][:1], "|", " ".join(t.split())[:140])
for a in ("0x102004", "0x300000"):
    r = run("native_decompile", path=f, target=a); print(a, r.get("error", {}).get("code"), r.get("error", {}).get("message"))
