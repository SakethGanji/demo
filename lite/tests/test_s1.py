"""Session 1a regression tests, all on NEW synthetic fixtures built at run time by s1_fixtures/build.py (nothing binary is committed).
Covers: MDB class lookup in nested archives, WebSphere/WebLogic descriptors + annotation values + --reveal-secrets, web_* config/routes/libs/robustness,
ZIP recovery, UPX/NSIS, MinGW identification, pe_info fields/--section, CLI BrokenPipe. PASS/FAIL lines; exit 1 on failure; SKIP when a toolchain is absent."""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent / "s1_fixtures"))
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp(prefix="lite-s1-home-"))
import build
from lite.tools import dispatch

OUT = Path(tempfile.mkdtemp(prefix="lite-s1-fx-"))
build.build(OUT)
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}"[:300], flush=True)


def skip(name, why):
    print(f"SKIP {name}: {why}")


def call(tool, **kw):
    return dispatch(tool, kw)


def items(r, kind=None):
    return [i for i in r.get("items", []) if kind is None or i.get("kind") == kind]


def alltext(r):
    return json.dumps(r)


def full(r):
    """The complete result from disk (paged evidence only returns the first 8 KB)."""
    return json.loads(Path(r["raw_output"]).read_text()) if "raw_output" in r else r


def fitems(r, kind=None):
    return [i for i in full(r).get("items", []) if kind is None or i.get("kind") == kind]


# ---------------------------------------------------------------- 1. MDB class lookup (annotation array in class header broke the outline scanner)
for arc in ("shop.ear", "shop.war", "noeocd.ear"):
    m = call("java_members", path=str(OUT / arc))
    names = {i["type"] for i in m.get("items", [])}
    check(f"java_members finds the @MessageDriven class in {arc}", "com.acme.jms.OrderMDB" in names and "com.acme.jms.OrderMDB.Helper" in names, str(sorted(names)))
d = call("java_decompile", path=str(OUT / "shop.ear"), cls="com.acme.jms.OrderMDB")
check("java_decompile (EAR > EJB jar) returns the MDB source with its annotation", "@MessageDriven" in d.get("text", "") and "onMessage" in d.get("text", ""), d.get("error", {}).get("message", ""))
check("java_decompile by simple name", "OrderMDB" in call("java_decompile", path=str(OUT / "shop.ear"), cls="OrderMDB").get("text", ""))
check("java_decompile of the inner class", "class Helper" in call("java_decompile", path=str(OUT / "shop.war"), cls="com.acme.jms.OrderMDB$Helper").get("text", ""))
check("java_decompile of one member", "sweep" in call("java_decompile", path=str(OUT / "shop.ear"), cls="com.acme.jms.OrderMDB", member="nightly").get("text", ""))
s = call("java_strings", path=str(OUT / "shop.ear"), cls="com.acme.jms.OrderMDB", sql_only=True)
check("java_strings sql_only finds the SQL in the MDB and the member holding it", any("select id" in i["value"] and i["found_in"] for i in s.get("items", [])), str(s.get("error", s.get("summary"))))
check("java_strings plain", any("select id" in i["value"] for i in call("java_strings", path=str(OUT / "shop.ear"), cls="OrderMDB").get("items", [])))
from lite.outline import outline
src = 'package p;\n@A(x = {@B(n = "a"), @B(n = "b")})\n@C({"u", "v"})\npublic class K {\n  @D(name = "n")\n  int f;\n  @E(l = {1, 2})\n  public void m() { Runnable r = new Runnable() { public void run() {} }; }\n}\n'
check("outline: annotated class headers with arrays/commas/parens", sorted({m["type"] for m in outline(src)}) == ["p.K"] and {m["name"] for m in outline(src)} >= {"f", "m"}, str([(m["type"], m["name"]) for m in outline(src)]))

# ---------------------------------------------------------------- 2. descriptors
r = call("java_descriptors", path=str(OUT / "was.ear"))
fr = full(r)
kinds = {i["kind"] for i in fr["items"]}
check("classified: ibm-web-ext, ibm-web-bnd, ibm-app-bnd, weblogic-web, weblogic-app", {"ibm-web-ext", "ibm-web-bnd", "ibm-app-bnd", "weblogic-web", "weblogic-app"} <= kinds, str(sorted(kinds)))
by = lambda k, f: next(i for i in fr["items"] if i["kind"] == k and f in i["file"])
check("ibm-web-ext.xml context root + cookie", by("ibm-web-ext", ".xml")["context_root"] == "/shop" and by("ibm-web-ext", ".xml")["session_cookie"].get("name") == "SHOPSESSION"
      and by("ibm-web-ext", ".xml")["session_cookie"].get("secure") == "true" and by("ibm-web-ext", ".xml")["session_cookie"].get("maximum-age") == "1800")
check("ibm-web-bnd.xml role->principal and resource binding", by("ibm-web-bnd", ".xml")["security_role_bindings"]["admin"] == {"users": ["alice"], "groups": ["cn=admins,o=acme"]}
      and {"ref": "jdbc/OrdersDS", "binding": "jdbc/orders_prod"} in by("ibm-web-bnd", ".xml")["resource_bindings"])
check("ibm-application-bnd.xml roles", by("ibm-app-bnd", "bnd.xml")["security_role_bindings"]["admin"]["users"] == ["bob"] and by("ibm-app-bnd", "bnd.xml")["security_role_bindings"]["auditor"]["groups"] == ["auditors"])
check("xmi variants (ibm-web-ext/bnd, application-bnd)", by("ibm-web-ext", ".xmi")["context_root"] == "/shop-xmi" and by("ibm-web-bnd", ".xmi")["resource_bindings"][0]["binding"] == "jdbc/orders_xmi"
      and by("ibm-app-bnd", ".xmi")["security_role_bindings"]["SecurityRole_1"]["users"] == ["xmiuser"])
w = by("weblogic-web", "weblogic.xml")
check("weblogic.xml context root, cookie, principals, datasource jndi", w["context_root"] == "/wl-shop" and w["session_cookie"]["cookie-name"] == "WLSESSION" and w["session_cookie"]["cookie-secure"] == "true"
      and w["security_role_bindings"]["admin"]["principals"] == ["carol", "wl_admins"] and w["resource_bindings"][0]["binding"] == "jdbc/OrdersWL")
check("weblogic-application.xml params + realm", by("weblogic-app", "weblogic-application")["realm"] == "myrealm" and by("weblogic-app", "weblogic-application")["application_params"]["webapp.encoding.default"] == "UTF-8")
e = fitems(call("java_descriptors", path=str(OUT / "wl-ejb.jar")), "weblogic-ejb")[0]
check("weblogic-ejb-jar.xml pool + destination + roles", e["pool_settings"]["max-beans-in-free-pool"] == "16" and e["pool_settings"]["destination-jndi-name"] == "jms/OrdersQueue" and e["security_role_bindings"]["clerk"]["principals"] == ["dave"])
an = fitems(r, "annotations")
av = [a for i in an for a in i["annotated"]]
get = lambda n: next(a for a in av if a["annotation"].endswith(n))
check("annotation values: @MessageDriven activationConfig", get("MessageDriven")["values"]["activationConfig"]["destination"] == "queue/orders" and get("MessageDriven")["values"]["name"] == "OrderMDB")
check("annotation values: @Resource name/lookup", get("Resource")["values"] == {"name": "jdbc/OrdersDS", "lookup": "java:comp/env/jdbc/OrdersDS"} and get("Resource")["target"] == "field:ds")
check("annotation values: @TransactionAttribute and @Schedule", get("TransactionAttribute")["values"]["value"] == "NOT_SUPPORTED" and get("Schedule")["values"] == {"hour": "2", "minute": "30"} and get("Schedule")["target"] == "method:nightly")
check("default masks passwords (annotation + application-param)", get("MessageDriven")["values"]["activationConfig"]["password"] == "****" and by("weblogic-app", "weblogic-application")["application_params"]["db.password"] == "****"
      and "fixture-pw" not in json.dumps(fr))
rv = full(call("java_descriptors", path=str(OUT / "was.ear"), reveal_secrets=True))
check("reveal_secrets=true shows them", "fixture-pw-1" in json.dumps(rv) and "fixture-pw-2" in json.dumps(rv))
check("reveal does not leak into the next default call", "fixture-pw" not in json.dumps(full(call("java_descriptors", path=str(OUT / "was.ear")))))
cli = subprocess.run([sys.executable, "-m", "lite", "java_descriptors", str(OUT / "was.ear"), "--reveal-secrets", "--kind", "annotations"], cwd=ROOT, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(ROOT)})
check("CLI --reveal-secrets flag", "fixture-pw-1" in cli.stdout, cli.stderr[-200:])

# ---------------------------------------------------------------- 3. web
WA = str(OUT / "webapp")
sec = call("web_secrets", path=WA)
sk = {(i["kind"], i.get("name")): i for i in sec["items"]}
check("web_secrets: Stripe test key assembled by concatenation", any(i["kind"] == "stripe_test_publishable" for i in sec["items"]))
check("web_secrets: analytics ids (UA and GA4) reported in full", {"UA-1234567-1", "G-ABCDE12345"} <= {i["value"] for i in sec["items"] if i["kind"].startswith("analytics_id")})
check("web_secrets: key-named object/assignment property", ("key_like_property", "mapKey") in sk)
check("web_secrets: values stay masked", "FIXTUREfixture0123456789" not in json.dumps(sec))
con = call("web_constants", path=WA)
sc = {i["name"]: i for i in con["items"] if i["kind"] == "string_constant"}
check("web_constants: stripeKey (folded concat), mapKey, ga, track", {"stripeKey", "mapKey", "ga", "track"} <= set(sc) and sc["ga"]["value"] == "UA-1234567-1" and sc["ga"]["class"] == "analytics_id" and sc["stripeKey"]["class"] == "key_like")
rt = call("web_routes", path=WA)
kr = {(i["kind"], i["route"]) for i in rt["items"]}
check("web_routes: AngularJS otherwise (default) with redirect", ("otherwise", "(default)") in kr and any(i.get("redirect_to") == "/home" for i in rt["items"]))
check("web_routes: Backbone routes incl. root and splat default", {("backbone", "(root)"), ("backbone", "items/:id"), ("backbone", "*notFound")} <= kr and any(i["route"] == "*notFound" and i.get("default") for i in rt["items"]))
check("web_routes: hash route and ngRoute kept", ("hash", "#/legacy/report") in kr and ("ngRoute", "/home") in kr)
lb = {i["name"]: i for i in call("web_libs", path=WA)["items"]}
check("web_libs: Backbone, Underscore, AngularJS, jQuery with banner versions", all(lb.get(n, {}).get("versions") == [v] and lb[n]["version_status"] == "found" for n, v in
      (("backbone", "1.2.3"), ("underscore", "1.8.3"), ("angular", "1.4.8"), ("jquery", "1.11.3"))), str({k: v["versions"] for k, v in lb.items()}))
amb = Path(tempfile.mkdtemp(prefix="lite-s1-amb-"))
(amb / "a.js").write_text("/*! jQuery v1.11.3 | (c) jQuery Foundation */\nvar jQuery = {jquery: '1.11.3'}; jQuery.ajax = 1;\n")
(amb / "b.js").write_text("/*! jQuery v3.6.0 | (c) OpenJS Foundation */\nvar jQuery = {jquery: '3.6.0'}; jQuery.ajax = 2;\n")
(amb / "plugin.js").write_text("/*! jQuery v1.11.3 | (c) */\nvar jQuery = 1; jQuery.fn.plugin = function(){}; var VERSION = '9.9.9'; // jQuery plugin\n")
a1 = {i["name"]: i for i in call("web_libs", path=str(amb))["items"]}["jquery"]
check("web_libs: ambiguous only for two different banner versions", a1["version_status"] == "ambiguous" and set(a1["versions"]) == {"1.11.3", "3.6.0"}, str(a1["versions"]))
one = Path(tempfile.mkdtemp(prefix="lite-s1-one-"))
(one / "plugin.js").write_text("/*! jQuery v1.11.3 | (c) */\nvar jQuery = 1; jQuery.fn.plugin = function(){}; jQuery.VERSION = '9.9.9';\n")
a2 = {i["name"]: i for i in call("web_libs", path=str(one))["items"]}["jquery"]
check("web_libs: a weaker disagreeing constant does not make a banner version ambiguous", a2["version_status"] == "found" and a2["versions"] == ["1.11.3"] and a2.get("ignored_weaker_versions") == ["9.9.9"], str(a2))
ep = call("web_endpoints", path=WA)
check("web_endpoints: unparsable vendor bundle is skipped, partial=true, others still found", ep["partial"] is True and any(i.get("url") == "/api/report" for i in ep["items"])
      and any("vendor.bundle.js" in l for l in ep["limitations"]), str(ep.get("error") or ep["limitations"][:2]))
deep = Path(tempfile.mkdtemp(prefix="lite-s1-deep-"))
(deep / "vendor.js").write_text("var big = " + "+".join(f'"a{i}"' for i in range(3000)) + ";\nfetch(big);\n")
(deep / "app.js").write_text('fetch("/api/ok");\n')
for t in ("endpoints", "secrets", "constants", "routes"):
    r = call("web_" + t, path=str(deep))
    check(f"web_{t}: parses-but-too-deep vendor file does not abort the tool", "error" not in r and r.get("partial") is True and any("vendor.js" in l for l in r.get("limitations", [])), str(r.get("error", "")))
check("web_endpoints: other file still analysed after skip", any(i.get("url") == "/api/ok" for i in call("web_endpoints", path=str(deep))["items"]))

# ---------------------------------------------------------------- 4. packing / recovery
from lite.packers import upx_header, _nsis
cl = call("java_classes", path=str(OUT / "noeocd.ear"))
check("ZIP/EAR without EOCD: classes of nested modules listed, recovery stated", any("OrderMDB" in i["name"] for i in cl.get("items", [])) and any("RECOVERED" in l for l in cl.get("limitations", [])), str(cl.get("error", "")))
check("ZIP/JAR without EOCD: identify says recovered", call("identify", path=str(OUT / "noeocd.jar"))["data"].get("format") == "JAR" and call("identify", path=str(OUT / "noeocd.jar"))["data"].get("recovered_without_central_directory"))
dd = call("java_descriptors", path=str(OUT / "noeocd.ear"))
check("java_descriptors on EAR without EOCD", any(i["kind"] == "ear" for i in fitems(dd)) and any("RECOVERED" in l for l in dd["limitations"]))
cut = call("java_descriptors", path=str(OUT / "cut.ear"))
check("truncated EAR: no crash, recovery + truncation stated", "error" not in cut and any("RECOVERED" in l for l in cut["limitations"]), str(cut.get("error", "")))
if (OUT / "packed.exe").exists():
    orig = (OUT / "mingw.exe").read_bytes()
    h = upx_header((OUT / "packed.exe").read_bytes())
    check("UPX header read gives the original size and sections (no upx needed)", h and h["original_file_size"] == len(orig) and h["upx_sections"] and h["method"], str(h)[:200])
    u = call("unpack", path=str(OUT / "packed.exe"))
    up_path = u.get("data", {}).get("unpacked", {}).get("path")
    pu, po = (call("pe_info", path=up_path)["data"], call("pe_info", path=str(OUT / "mingw.exe"))["data"]) if up_path else ({}, {})
    check("unpack UPX: unpacked file has the original size, sections and no longer reads as packed", bool(up_path) and Path(up_path).stat().st_size == len(orig) and not pu.get("packed")
          and [x["name"] for x in pu.get("sections", [])] == [x["name"] for x in po.get("sections", [])] and pu["entry_rva"] == po["entry_rva"], str(u.get("error", u.get("limitations"))))
    pe1 = call("pe_info", path=str(OUT / "packed.exe"))
    check("pe_info flags UPX as packed", "UPX" in pe1["data"].get("packed", []))
    saved_path = os.environ["PATH"]
    os.environ["PATH"] = "/nonexistent"
    try:
        u2 = call("unpack", path=str(OUT / "packed.exe"))
    finally:
        os.environ["PATH"] = saved_path
    check("unpack without upx installed says NOT UNPACKED and still gives the original size", any("NOT UNPACKED" in l for l in u2.get("limitations", [])) and u2["data"]["upx"]["original_file_size"] == len(orig), str(u2)[:200])
else:
    skip("UPX tests", "x86_64-w64-mingw32-gcc or upx missing")
if (OUT / "inst.exe").exists():
    n = call("unpack", path=str(OUT / "inst.exe"))
    ns = n.get("data", {}).get("nsis", {})
    check("unpack NSIS: header compression, file list, strings; script honestly not recovered", ns.get("script_recovered") is False and "readme.txt" in ns.get("files", []) and ns.get("header_compression") in ("deflate", "lzma", "bzip2", "lzma (solid)")
          and any("Fixture" in s for v in ns.get("recovered_strings", {}).values() if isinstance(v, list) for s in v) and any("cannot be reproduced" in l for l in n["limitations"]), str(n.get("error", ns)))
    check("unpack on a non-packed file is a clear error", call("unpack", path=str(OUT / "mingw.exe")).get("error", {}).get("code") == "nothing_to_unpack" if (OUT / "mingw.exe").exists() else True)
else:
    skip("NSIS tests", "makensis missing")

# ---------------------------------------------------------------- 5. smaller items
if (OUT / "mingw.exe").exists():
    M = str(OUT / "mingw.exe")
    idr = call("identify", path=M)["data"]
    check("identify: MinGW PE is not labelled MSVC CRT; real compiler named", not any("MSVC CRT" in h for h in idr["hints"]) and "MinGW" in idr.get("compiler_from_strings", "") and any("GCC" in h for h in idr["hints"]), str(idr["hints"]))
    pi = call("pe_info", path=M)["data"]
    check("pe_info: timestamp, UTC time, subsystem, entry RVA, compiler", isinstance(pi["timestamp"], int) and pi["timestamp"] > 0 and pi["timestamp_utc"].endswith("Z") and pi["subsystem"] == "windows-console"
          and pi["entry_rva"].startswith("0x") and "MinGW" in pi["compiler_from_strings"] and not any("MSVC" in h for h in pi["hints"]))
    one = call("pe_info", path=M, section=".text")
    check("pe_info --section .text returns only that section", one["data"]["section"]["name"] == ".text" and "imports" not in one["data"] and "sections" not in one["data"] and ".text" in one["summary"])
    check("pe_info unknown section is a clear error listing names", ".text" in call("pe_info", path=M, section="nosuch").get("error", {}).get("hint", ""))
    check("pe_info kind selection unchanged", "imports" in call("pe_info", path=M, section="imports")["data"] and "sections" not in call("pe_info", path=M, section="imports")["data"])
    if shutil.which("diec"):
        dr = call("diec", path=M)
        check("diec: MinGW PE is named GCC/MinGW, not Unknown", any("GCC" in str(i.get("name")) and "MinGW" in str(i.get("name")) for i in dr.get("items", [])), dr.get("summary", ""))
    else:
        skip("diec MinGW", "diec not installed")
else:
    skip("MinGW identification", "x86_64-w64-mingw32-gcc missing")
p = subprocess.Popen([sys.executable, "-m", "lite", "--list"], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={**os.environ, "PYTHONPATH": str(ROOT)})
p.stdout.close()
err = p.stderr.read().decode()
rc = p.wait()
check("CLI: closed pipe exits quietly (no traceback)", "Traceback" not in err and "BrokenPipe" not in err and rc == 0, f"rc={rc} {err[-200:]}")
print("TOTAL", "ok" if not bad else f"{bad} failed")
sys.exit(1 if bad else 0)
