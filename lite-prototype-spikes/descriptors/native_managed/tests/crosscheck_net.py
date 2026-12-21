"""Cross-check net_assembly against an independent parser (dnfile, test-only dependency) on real NuGet assemblies."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp())
import dnfile
from lite.tools import dispatch
bad = 0
for f in sys.argv[1:]:
    r = dispatch("net_assembly", {"path": f})
    if "error" in r:
        print("ERR", f, r["error"]); bad += 1; continue
    full = json.load(open(r["raw_output"]))
    ident = full["items"][0]; refs = [i for i in full["items"] if i["section"] == "reference"]
    pe = dnfile.dnPE(f); t = pe.net.mdtables
    a = t.Assembly.rows[0]
    ver = f"{a.MajorVersion}.{a.MinorVersion}.{a.BuildNumber}.{a.RevisionNumber}"
    exp_refs = [(str(x.Name), f"{x.MajorVersion}.{x.MinorVersion}.{x.BuildNumber}.{x.RevisionNumber}") for x in t.AssemblyRef.rows] if t.AssemblyRef else []
    got_refs = [(x["name"], x["version"]) for x in refs]
    ok = ident["name"] == str(a.Name) and ident["version"] == ver and exp_refs == got_refs
    pk = a.PublicKey.value if a.PublicKey is not None and a.PublicKey.value else b""
    import hashlib
    tok = hashlib.sha1(pk).digest()[-8:][::-1].hex() if pk else None
    ok = ok and ident["public_key_token"] == tok
    print(f"{'OK ' if ok else 'BAD'} {os.path.basename(f):38s} {ident['name']} {ident['version']} pkt={ident['public_key_token']} fw={ident.get('target_framework')} refs={len(got_refs)}/{len(exp_refs)} {r['bytes_returned']}B")
    bad += not ok
sys.exit(bad)
