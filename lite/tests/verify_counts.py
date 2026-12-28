"""Independent check: count elements in raw descriptor text (regex, comments stripped; no shared code with lite's parser) and compare with
java_descriptors output. usage: verify_counts.py archive..."""
import io, json, os, re, sys, tempfile, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp())
from lite.tools import dispatch

def members(z, prefix=""):
    seen = set()
    for i in z.infolist():
        if i.is_dir() or prefix + i.filename in seen: continue
        seen.add(prefix + i.filename)
        yield prefix + i.filename, z, i
        if i.filename.lower().endswith((".jar", ".war", ".ear", ".zip")) and i.file_size < (200 << 20):
            try: yield from members(zipfile.ZipFile(io.BytesIO(z.read(i))), prefix + i.filename + "!/")
            except zipfile.BadZipFile: pass

def n(txt, tag): return len(re.findall(rf"<{tag}[\s>/]", txt))
tot = bad = 0
for arch in sys.argv[1:]:
    r = dispatch("java_descriptors", {"path": arch}); full = json.load(open(r["raw_output"]))
    got = {i["file"]: i for i in full["items"] if "part" not in i}
    for p in (i for i in full["items"] if "part" in i):   # reassemble lists the tool split into continuation items
        got[p["file"]][p["part"]] = (got[p["file"]][p["part"]] if isinstance(got[p["file"]][p["part"]], list) else []) + p["values"]
    z = zipfile.ZipFile(arch)
    for vp, zz, info in members(z):
        base = vp.rsplit("/", 1)[-1]
        if base not in ("web.xml", "ejb-jar.xml", "application.xml") or re.search(r"(^|/)(WEB-INF/lib|lib)/[^!]*!/", vp): continue
        if info.file_size > 4 << 20: continue
        txt = re.sub(r"<!--.*?-->", "", zz.read(info).decode("utf-8", "replace"), flags=re.S)
        if base == "application.xml" and "<application" not in txt: continue
        key = vp.rsplit("!/", 1)[-1]
        it = got.get(key) or got.get(vp)
        if not it: print("MISSING", arch, vp); bad += 1; continue
        if base == "web.xml":
            exp = {"servlets": n(txt, "servlet"), "servlet_url_patterns": sum(len(re.findall(r"<url-pattern>", m)) for m in re.findall(r"<servlet-mapping>.*?</servlet-mapping>", txt, re.S)),
                   "filters": n(txt, "filter"), "listeners": n(txt, "listener"), "security_constraints": n(txt, "security-constraint"), "resource_refs": n(txt, "resource-ref"),
                   "context_params": n(txt, "context-param")}
            have = {"servlets": len(it["servlets"]), "servlet_url_patterns": sum(len(s["urls"]) for s in it["servlets"]), "filters": len(it["filters"]), "listeners": len(it["listeners"]),
                    "security_constraints": len(it["security_constraints"]), "resource_refs": len(it["resource_refs"]), "context_params": len(it["context_params"])}
            # URL patterns of mappings whose servlet is not declared in this file (e.g. container default) cannot be attached: allow that gap
        elif base == "ejb-jar.xml":
            exp = {"session": n(txt, "session"), "mdb": n(txt, "message-driven"), "entity": n(txt, "entity"), "container_tx": n(txt, "container-transaction")}
            have = {"session": sum(b["kind"] == "session" for b in it["beans"]), "mdb": sum(b["kind"] == "message-driven" for b in it["beans"]), "entity": sum(b["kind"] == "entity" for b in it["beans"]), "container_tx": len(it["container_transactions"])}
        else:
            exp = {"modules": n(txt, "module")}; have = {"modules": len(it["modules"])}
        ok = exp == have; tot += 1; bad += not ok
        print(("OK  " if ok else "DIFF"), os.path.basename(arch), vp.rsplit("!/", 1)[-1], json.dumps(have) if ok else f"expected {exp} got {have}")
print(f"\n{tot} descriptors compared, {bad} differences")
