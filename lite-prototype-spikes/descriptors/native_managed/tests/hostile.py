"""Hostile / malformed input tests for java_descriptors, net_config, net_assembly, identify. Prints a table; exit 1 on any failure.
Network check: a local HTTP listener counts requests; entity/DTD payloads point at it. No request may arrive."""
import http.server, io, json, os, resource, socketserver, struct, sys, tempfile, threading, time, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("LITE_HOME", tempfile.mkdtemp())
from lite.tools import dispatch

hits = []
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self): hits.append(self.path); self.send_response(200); self.end_headers(); self.wfile.write(b"<!ENTITY x 'FETCHED'>")
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), H); PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
tmp = tempfile.mkdtemp(); results = []; fails = []

def web(body, doctype=""):
    return f'<?xml version="1.0"?>{doctype}<web-app version="3.0"><display-name>{body}</display-name><servlet><servlet-name>s</servlet-name><servlet-class>X</servlet-class></servlet></web-app>'.encode()

def war(files, name):
    p = f"{tmp}/{name}"
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in files.items(): z.writestr(k, v)
    return p

def case(name, tool, path, expect, forbid=()):
    t0 = time.time(); r = dispatch(tool, {"path": path}); dt = time.time() - t0
    txt = json.dumps(r) + (open(r["raw_output"]).read() if "raw_output" in r else "")
    status = ("error:" + r["error"]["code"]) if "error" in r else "ok"
    detail = (r.get("summary") or r["error"]["message"])[:90]
    ok = any(status.startswith(e) or e in txt for e in expect) if expect else True
    ok = ok and not any(f in txt for f in forbid) and dt < 20 and "internal_error" not in status
    results.append((name, tool, status, f"{dt:.2f}s", ok, detail))
    if not ok: fails.append(name)

def desc(name, data, expect_in_output, forbid=("root:x:0",), fname="WEB-INF/web.xml"):
    case(name, "java_descriptors", war({fname: data}, name + ".war"), expect_in_output, forbid)

# ---------------- XML attacks inside a WAR
laughs = '<!DOCTYPE web-app [<!ENTITY a "aaaaaaaaaa">' + "".join(f'<!ENTITY {chr(98+i)} "{"&"+chr(97+i)+";"*1}{"&"+chr(97+i)+";"*9}">' for i in range(9)) + ']>'
desc("billion-laughs", web("&j;", laughs), ["EntitiesForbidden"])
desc("xxe-file", web("&xxe;", '<!DOCTYPE web-app [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'), ["EntitiesForbidden"])
desc("xxe-http", web("&xxe;", f'<!DOCTYPE web-app [<!ENTITY xxe SYSTEM "http://127.0.0.1:{PORT}/x">]>'), ["EntitiesForbidden"])
desc("param-entity-http", web("t", f'<!DOCTYPE web-app [<!ENTITY % p SYSTEM "http://127.0.0.1:{PORT}/p.dtd"> %p;]>'), ["EntitiesForbidden", "ExternalReference", "refused", "ok"])
desc("external-dtd-http", web("t", f'<!DOCTYPE web-app SYSTEM "http://127.0.0.1:{PORT}/evil.dtd">'), ["web x1"])   # legit pattern: parsed, DTD not loaded
desc("quadratic-blowup", web("&a;" * 50000, '<!DOCTYPE web-app [<!ENTITY a "' + "x" * 50000 + '">]>'), ["EntitiesForbidden"])
desc("truncated", web("t")[:60], ["malformed"])
desc("mismatched-tags", b"<web-app><servlet></web-app>", ["malformed"])
desc("empty-file", b"", ["malformed", "unparsed"])
desc("nul-bytes", b"<web-app>\x00\x00</web-app>", ["malformed"])
desc("invalid-utf8", b'<?xml version="1.0" encoding="UTF-8"?><web-app><display-name>\xff\xfe\xfa</display-name></web-app>', ["malformed", "web x1"])
desc("random-bytes", os.urandom(5000), ["malformed"])
desc("bom-only", b"\xef\xbb\xbf", ["malformed"])
import random
_nm = ["t" + "".join(random.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(7)) for _ in range(450000)]   # high-entropy names: no zip-ratio shortcut
desc("deep-nesting-3.9MB-open", b"<web-app>" + "".join(f"<{n}>" for n in _nm).encode(), ["malformed", "refused", "unparsed"])
_nm2 = _nm[:120000]
desc("deep-nesting-closed", b"<web-app>" + "".join(f"<{n}>" for n in _nm2).encode() + "".join(f"</{n}>" for n in reversed(_nm2)).encode() + b"</web-app>", ["web x1", "malformed", "refused"])
desc("wide-3.9MB-attrs", b"<web-app " + b" ".join(b"a%d='1'" % i for i in range(300000))[:3_900_000] + b"/>", ["malformed", "web x1", "refused"])
desc("xml-5MB-over-limit", b"<web-app><display-name>" + b"A" * (5 << 20) + b"</display-name></web-app>", ["4 MB"])
desc("unbound-prefix-log4j", b'<?xml version="1.0"?><log4j:configuration><appender name="A" class="X"/><root><level value="info"/></root></log4j:configuration>', ["log4j"], fname="WEB-INF/classes/log4j.xml")
# ---------------- archive attacks
bomb = io.BytesIO()
with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as z: z.writestr("big.bin", b"\0" * (1500 << 20))   # 1.5 GB of zeros, ~1.5 MB compressed
open(f"{tmp}/bomb.war", "wb").write(war({"WEB-INF/web.xml": web("t"), "WEB-INF/lib/bomb.jar": bomb.getvalue()}, "x.war") and open(f"{tmp}/x.war", "rb").read())
case("nested-zip-bomb-1.5GB", "java_descriptors", f"{tmp}/bomb.war", ["zip bomb", "member limit"], ())
deep = web("t")
inner = b""
for i in range(12):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z: z.writestr("WEB-INF/web.xml", deep) if i == 0 else z.writestr(f"l{i}.jar", inner)
    inner = b.getvalue()
open(f"{tmp}/deepnest.ear", "wb").write(inner)
case("12-level-nested-zips", "java_descriptors", f"{tmp}/deepnest.ear", ["depth limit"])
many = io.BytesIO()
with zipfile.ZipFile(many, "w") as z:
    for i in range(150000): z.writestr(f"f{i}", b"")
open(f"{tmp}/many.war", "wb").write(many.getvalue())
case("150k-entries", "java_descriptors", f"{tmp}/many.war", ["entry limit"])
case("path-traversal-names", "java_descriptors", war({"../../evil.xml": web("t"), "/abs/web.xml": web("t"), "WEB-INF/web.xml": web("ok")}, "trav.war"), ["unsafe member name"])
good = war({"WEB-INF/web.xml": web("t"), "WEB-INF/lib/a.jar": b"PK\x03\x04garbage-not-a-zip"}, "corruptnested.war")
case("corrupt-nested-jar", "java_descriptors", good, ["corrupt", "web x1"])
raw = open(good, "rb").read(); open(f"{tmp}/trunc.war", "wb").write(raw[:len(raw) // 2])
case("truncated-zip", "java_descriptors", f"{tmp}/trunc.war", ["wrong_input_type", "not a readable", "error"])
open(f"{tmp}/random.war", "wb").write(os.urandom(4096)); case("random-bytes-as-war", "java_descriptors", f"{tmp}/random.war", ["wrong_input_type"])
case("nonexistent", "java_descriptors", f"{tmp}/nope.war", ["input_not_found"])
case("identify-corrupt-nested", "identify", good, ["ok"]); case("identify-12-nested", "identify", f"{tmp}/deepnest.ear", ["ok"]); case("identify-bomb", "identify", f"{tmp}/bomb.war", ["ok"])
# ---------------- .NET config
def cfg(name, data, expect, forbid=("root:x:0",)):
    p = f"{tmp}/{name}.config"; open(p, "wb").write(data); case(name, "net_config", p, expect, forbid)
cfg("cfg-xxe", b'<?xml version="1.0"?><!DOCTYPE c [<!ENTITY x SYSTEM "file:///etc/passwd">]><configuration><appSettings><add key="a" value="&x;"/></appSettings></configuration>', ["xml_refused"])
cfg("cfg-laughs", laughs.encode().join([b'<?xml version="1.0"?>', b'<configuration/>']), ["xml_refused"])
cfg("cfg-xxe-http", f'<?xml version="1.0"?><!DOCTYPE c [<!ENTITY x SYSTEM "http://127.0.0.1:{PORT}/c">]><configuration><appSettings><add key="a" value="&x;"/></appSettings></configuration>'.encode(), ["xml_refused"])
cfg("cfg-truncated", b'<configuration><appSettings><add key="a"', ["xml_refused"])
cfg("cfg-wrong-root", b"<foo/>", ["not_a_config"])
cfg("cfg-huge", b"<configuration>" + b"<x/>" * 2_000_000 + b"</configuration>", ["xml_refused", "ok"])
cfg("cfg-binary", os.urandom(3000), ["xml_refused"])
# ---------------- .NET assemblies (truncated / damaged / garbage)
src = "/home/user/eval/heldout/managed/pkg/obfuscated/Acme.Ledger-v2-obfuscar.dll"
d = open(src, "rb").read()
for nm, data in [("dll-truncated-half", d[:len(d) // 2]), ("dll-truncated-header", d[:200]), ("dll-random", os.urandom(6000)), ("dll-zeroed-metadata", d[:0x200] + b"\0" * (len(d) - 0x200)),
                 ("dll-mz-only", b"MZ" + b"\0" * 300), ("dll-metadata-bitflip", bytes(b ^ 0xFF if 0x300 < i < 0x340 else b for i, b in enumerate(d)))]:
    p = f"{tmp}/{nm}.dll"; open(p, "wb").write(data); case(nm, "net_assembly", p, ["error:", "ok"])
print(f"{'case':28s} {'tool':17s} {'result':26s} {'time':7s} pass  detail")
for r in results: print(f"{r[0]:28s} {r[1]:17s} {r[2][:26]:26s} {r[3]:7s} {'PASS' if r[4] else 'FAIL'}  {r[5]}")
print(f"\nnetwork requests received by the local listener: {len(hits)} {hits}")
print(f"peak RSS {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss >> 10} MB; failures: {fails}")
sys.exit(1 if fails or hits else 0)
