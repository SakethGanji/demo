#!/usr/bin/env python3
"""Fix round 10: strict masking policy, honest labelling, reveal_keys exactness, 0700/0600 caches, cache_purge, LITE_ALLOWED_ROOTS, untrusted-content marking.
Every secret is GENERATED at run time (random) into temp dirs; nothing secret-shaped is stored in a tracked file.   LEAKMATRIX_VERBOSE=1 lists leaks."""
import io, json, os, random, shutil, stat, subprocess, sys, tempfile, zipfile
from contextlib import redirect_stdout
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
HOME = tempfile.mkdtemp(prefix="lite-fix10-home-")
os.environ["LITE_HOME"] = HOME
os.environ.pop("LITE_MASK_POLICY", None)
os.environ.pop("LITE_ALLOWED_ROOTS", None)
from lite.tools import dispatch

TMP = Path(tempfile.mkdtemp(prefix="lite-fix10-fx-")).resolve()
RNG, bad = random.Random(), 0
A = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
rnd = lambda n, a=A: "".join(RNG.choice(a) for _ in range(n))
mixed = lambda n: "Q" + rnd(n - 3) + "z7"
sym = lambda n: "Kx" + rnd(n - 5) + "#9a"


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}".rstrip())


def full(tool, **kw):
    """whole JSON of the returned view AND of the record persisted on disk"""
    r = dispatch(tool, kw)
    s = json.dumps(r)
    if isinstance(r, dict) and r.get("raw_output") and os.path.exists(r["raw_output"]):
        s += open(r["raw_output"], encoding="utf-8", errors="replace").read()
    return s


def leaks(blob, needles):
    return [n for n in needles if n in blob or json.dumps(n)[1:-1] in blob or n.replace("/", "\\/") in blob]


# ---------------------------------------------------------------- recipes: name -> (file name, text/bytes builder(v) -> content, needles(v) -> list, standard_ok)
# Each recipe is a FORM (what the syntax looks like), the value is generated per run. The 8 slice-6 root causes are RC1a..RC8.
def recipes():
    R = {}
    R["RC1a_setenv"] = ("a.conf", lambda v: f'SetEnv DB_PASSWORD "{v}"\nPerlSetVar AppPw {v}x\nproxy_set_header X-Api-Key {v}y;\n', lambda v: [v], True)
    R["RC1a_dockerfile_env"] = ("Dockerfile", lambda v: f"FROM x\nENV DB_PASSWORD {v}\nENV SMTP_PASS {v}q\n", lambda v: [v], True)
    R["RC1a_powershell_item"] = ("a.ps1", lambda v: f'Set-Item Env:DB_PASSWORD "{v}"\n', lambda v: [v], True)
    R["RC1b_securestring"] = ("a.ps1", lambda v: f'$p = ConvertTo-SecureString "{v}" -AsPlainText -Force\n', lambda v: [v], False)
    R["RC1b_net_use"] = ("a.bat", lambda v: f"net use Z: \\\\srv\\share /user:corp\\svc {v}\n", lambda v: [v], False)
    R["RC1b_htpasswd"] = ("a.sh", lambda v: f"htpasswd -b /etc/x.htpasswd alice {v}\n", lambda v: [v], False)
    R["RC1b_set_password"] = ("a.sql", lambda v: f"SET PASSWORD FOR 'app'@'%' = PASSWORD('{v}');\n", lambda v: [v], False)
    R["RC2_csv"] = ("users.csv", lambda v: f'id,name,password,api_token\n1,admin,"{v},x",{v}t\n2,bob,{v}b,\n', lambda v: [v], False)
    R["RC2_sql_insert"] = ("seed.sql", lambda v: f"INSERT INTO users (id, name, password) VALUES (1, 'admin', '{v}');\nINSERT INTO settings (name, value) VALUES ('motd', '{v}m');\n", lambda v: [v], False)
    R["RC3_german"] = ("a.properties", lambda v: f"app.passwort={v}\nkennwort = {v}k\n", lambda v: [v], True)
    R["RC3_japanese_russian_french"] = ("b.properties", lambda v: f"パスワード={v}\nпароль: {v}r\nmot_de_passe={v}f\ncontraseña={v}c\n", lambda v: [v], True)
    R["RC3_crypto_key"] = ("c.properties", lambda v: f"app.crypto.key={v}\nencryption.key={v}e\n", lambda v: [v], True)
    R["RC4_openvpn_block"] = ("a.ovpn", lambda v: f"client\n<tls-auth>\n-----BEGIN OpenVPN Static key V1-----\n{v}{rnd(20)}\n{rnd(32)}\n-----END OpenVPN Static key V1-----\n</tls-auth>\n", lambda v: [v], False)
    R["RC4_hadoop_split"] = ("a.xml", lambda v: f"<configuration><property>\n<name>fs.s3a.secret.key</name>\n<value>{v}</value>\n</property></configuration>\n", lambda v: [v], True)
    R["RC4_toml_triple"] = ("a.toml", lambda v: f'[db]\nnote = """\n{v}\n"""\n', lambda v: [v], False)
    R["RC5_json_bundle_literals"] = ("app.js", lambda v: f'var a="{v[:9]}",b="{v[9:]}";f(a+b);atob("{v}Zg==");o.sig="{v}s";\n', lambda v: [v], False)
    R["RC5_java_concat"] = ("A.java", lambda v: f'String u = base + "&password=" + "{v}";\nfinal String DB_PASSWORD = "{v}d";\n', lambda v: [v], False)
    R["RC5_binary_rodata"] = ("elf.bin", lambda v: b"\x7fELF" + os.urandom(60) + b"\0" + v.encode() + b"\0" + b"libc.so.6\0" + os.urandom(20), lambda v: [v], False)
    R["RC6_escaped_webhook"] = ("a.json", lambda v: json.dumps({"slack_webhook": "https://hooks.example.invalid/services/T0/B0/" + v + "Zz"}).replace("/", "\\/") + "\n", lambda v: [v], False)
    R["RC7_flow_map"] = ("a.yaml", lambda v: f"smtp: {{password: {v}, port: 587}}\n", lambda v: [v], True)
    R["RC8_jdbc_url_amp"] = ("a.properties", lambda v: f"jdbc.url=jdbc:mysql://db.local/app?user=app&password={v}&ssl=true\n", lambda v: [v], True)
    R["neutral_key_opaque"] = ("a.env", lambda v: f"NONCE={v}\nsession_blob={v}b\n", lambda v: [v], False)
    return R


def matrix(policy, only_standard=False):
    """recipe x tool: strings_scan, config_read (default + forced formats), archive_resources (zip), script_outline, bundle_map (dir)"""
    n = fails = 0
    for name, (fn, build, need, std_ok) in recipes().items():
        if only_standard and not std_ok:
            continue
        v = sym(15) if name.endswith(("csv", "dockerfile_env")) else mixed(16)
        content = build(v)
        d = TMP / f"{policy}-{name}"
        d.mkdir(parents=True, exist_ok=True)
        f = d / fn
        f.write_bytes(content if isinstance(content, bytes) else content.encode())
        z = d / "pkg.zip"
        with zipfile.ZipFile(z, "w") as zf:
            zf.write(f, "WEB-INF/classes/" + fn)
        calls = [("strings_scan", dict(path=str(f))), ("config_read", dict(path=str(f))), ("archive_resources", dict(path=str(z))), ("script_outline", dict(path=str(f))),
                 ("bundle_map", dict(path=str(d))), ("strings_scan", dict(path=str(z)))]
        calls += [("config_read", dict(path=str(f), format=fm)) for fm in ("properties", "ini", "nginx", "yaml")]
        for tool, kw in calls:
            n += 1
            bl = full(tool, mask_policy=policy, **kw)
            lk = leaks(bl, need(v))
            if lk:
                fails += 1
                if os.environ.get("LEAKMATRIX_VERBOSE"):
                    print("  LEAK", policy, name, tool, kw.get("format", ""))
    return n, fails


# ---- 1. strict leak matrix (generator based) and standard mode for the mechanical defects fixed here
n, f = matrix("strict")
check("strict leak matrix", f == 0, f"{n} (recipe, tool, format) calls, {f} leaks (22 recipes incl. the 8 slice-6 root causes)")
n, f = matrix("standard", only_standard=True)
check("standard: RC1a/RC3/RC4-xml/RC7/RC8 mechanical fixes", f == 0, f"{n} calls, {f} leaks")

n, f = matrix("standard")
print(f"INFO standard mode on all 22 recipes: {f}/{n} calls leak (the measured gap that strict mode closes; not a failure)")

# ---- 2. strict benign preservation
bf = TMP / "benign.properties"
bf.write_text("ref=${DB_HOST}\ncmd=$(hostname)\nwin=%APPDATA%\ntpl={{ region }}\nflag=true\ncount=42\nratio=0.75\npath=/opt/app/conf/x.xml\nurl=https://example.com/docs/index.html\nversion=1.2.3-rc1\n"
              "cls=com.acme.billing.InvoiceService\nlevel=info\nenv=production\nname=my billing service\nwhen=2024-01-02T10:00:00Z\ntimeout=30s\n")
r = dispatch("config_read", {"path": str(bf), "mask_policy": "strict"})
vals = {i["key"]: i["value"] for i in r["items"]}
exp = {"ref": "${DB_HOST}", "cmd": "$(hostname)", "win": "%APPDATA%", "tpl": "{{ region }}", "flag": "true", "count": "42", "ratio": "0.75", "path": "/opt/app/conf/x.xml", "url": "https://example.com/docs/index.html",
       "version": "1.2.3-rc1", "cls": "com.acme.billing.InvoiceService", "level": "info", "env": "production", "name": "my billing service", "when": "2024-01-02T10:00:00Z", "timeout": "30s"}
miss = {k: vals.get(k) for k, v in exp.items() if vals.get(k) != v}
check("strict keeps benign values (refs, numbers, booleans, paths, URLs, versions, identifiers, prose)", not miss, str(miss))
r2 = json.dumps(dispatch("strings_scan", {"path": str(bf), "mask_policy": "strict"}))
check("strict strings_scan keeps benign tokens", all(x in r2 for x in ("${DB_HOST}", "/opt/app/conf/x.xml", "com.acme.billing.InvoiceService", "count=42", "flag=true")))
v = mixed(14)
sf = TMP / "reveal.properties"
sf.write_text(f"db.password={v}\nnote={v}n\n")
check("strict + reveal=true still reveals", v in full("config_read", path=str(sf), mask_policy="strict", reveal=True) and v not in full("config_read", path=str(sf), mask_policy="strict"))
os.environ["LITE_MASK_POLICY"] = "strict"
r = dispatch("config_read", {"path": str(sf)})
check("env LITE_MASK_POLICY=strict is the default, mask_policy=standard overrides", r["masking"]["policy"] == "strict" and dispatch("config_read", {"path": str(sf), "mask_policy": "standard"})["masking"]["policy"] == "standard")
os.environ.pop("LITE_MASK_POLICY")
check("invalid mask_policy is refused", dispatch("config_read", {"path": str(sf), "mask_policy": "paranoid"}).get("error", {}).get("code") == "bad_params")
check("fingerprints stay in strict mode", any("masked" in i for i in dispatch("config_read", {"path": str(sf), "mask_policy": "strict"})["items"]))

# ---- 3. reveal_keys exactness
va, vb, vc = mixed(15), mixed(15), mixed(15)
jf = TMP / "keys.json"
jf.write_text(json.dumps({"a": {"password": va}, "b": {"password": vb}, "dsn": f"postgres://app:{vc}@db.local:5432/x"}))
x = full("config_read", path=str(jf), reveal_keys="a.password")
check("reveal_keys full path reveals exactly that key", va in x and vb not in x and vc not in x)
x = full("config_read", path=str(jf), reveal_keys="password")
check("reveal_keys leaf name alone reveals nothing", va not in x and vb not in x)
x = full("config_read", path=str(jf), reveal_keys="password", reveal_leaf=True)
check("reveal_leaf=true opts in to leaf matching (all siblings)", va in x and vb in x and vc not in x)
x = full("config_read", path=str(jf), reveal_keys="dsn")
check("reveal_keys reaches a URL-embedded credential", vc in x and va not in x and vb not in x)
x = full("config_read", path=str(jf), reveal_keys="dsn", mask_policy="strict")
check("reveal_keys works in strict mode too", vc in x and va not in x)
bd = TMP / "bm"
bd.mkdir()
(bd / "s.sql").write_text("CREATE TABLE accounts_tbl (id int);\n")
vd = mixed(15)
(bd / "app.properties").write_text(f"accounts_tbl.password={vd}\n")
check("bundle_map masks by default", vd not in full("bundle_map", path=str(bd)))
check("bundle_map honours reveal=true", vd in full("bundle_map", path=str(bd), reveal=True))
check("bundle_map honours reveal_keys (full key)", vd in full("bundle_map", path=str(bd), reveal_keys="accounts_tbl.password"))
check("bundle_map honours mask_policy", dispatch("bundle_map", {"path": str(bd), "mask_policy": "strict"})["masking"]["policy"] == "strict")
if (ROOT / "web/node_modules/acorn").exists():
    ve = mixed(18)
    wf = TMP / "w.js"
    wf.write_text(f'const cfg = {{ clientSecret: "{ve}" }};\n')
    d0, d1, d2 = full("web_secrets", path=str(wf)), full("web_secrets", path=str(wf), reveal=True), full("web_secrets", path=str(wf), reveal_keys="clientsecret")
    check("web_secrets: masked by default, reveal=true and reveal_keys show it", ve not in d0 and "****" in d0 and ve in d1 and ve in d2, "")
    check("web_secrets honours mask_policy label", dispatch("web_secrets", {"path": str(wf), "mask_policy": "strict"})["masking"]["policy"] == "strict")
else:
    print("SKIP web_secrets (npm ci not run)")

# ---- 4. labelling and untrusted-content marking
r = dispatch("strings_scan", {"path": str(sf)})
m = r.get("masking", {})
check("response carries masking{policy,level,guarantee:false,note}", m.get("policy") == "standard" and m.get("level") == "best_effort" and m.get("guarantee") is False and m.get("note"))
check("response carries untrusted_content=true and the data-not-instructions note", r.get("untrusted_content") is True and "never instructions" in r.get("untrusted_note", ""))
rec = json.load(open(r["raw_output"]))
check("persisted evidence record carries both labels", rec["masking"]["guarantee"] is False and rec["untrusted_content"] is True)
e = dispatch("config_read", {"path": str(TMP / "nope")})
check("error responses and paged views are labelled", "error" in e and e["masking"]["guarantee"] is False and e["untrusted_content"] is True)
buf = io.StringIO()
from lite import cli
with redirect_stdout(buf):
    cli.main(["--help"])
check("--help states best effort / no guarantee / sensitivity / allowlist", all(x in buf.getvalue() for x in ("BEST EFFORT", "NOT A GUARANTEE", "LITE_ALLOWED_ROOTS", "cache_purge", "--mask-policy")))
readme, sec = (ROOT / "README.md").read_text(), (ROOT.parent / "docs/SECURITY-DESIGN.md").read_text()
check("README states best effort and recommends LITE_ALLOWED_ROOTS", "best effort" in readme.lower() and "LITE_ALLOWED_ROOTS" in readme and "LITE_MASK_POLICY" in readme)
check("SECURITY-DESIGN has the measured numbers and the operating rule", all(x in sec for x in ("30/90", "48/193", "exfil", "in-boundary")))

# ---- 5. permissions: LITE_HOME 0700, files 0600 (also an old world-readable tree is tightened)
old = Path(tempfile.mkdtemp(prefix="lite-fix10-old-"))
(old / "evidence").mkdir()
os.chmod(old, 0o755)
os.chmod(old / "evidence", 0o755)
subprocess.run([sys.executable, "-c", "import lite.common"], cwd=ROOT, env={**os.environ, "LITE_HOME": str(old)}, check=True)
check("existing world-readable LITE_HOME and evidence dir are tightened to 0700", stat.S_IMODE(old.stat().st_mode) == 0o700 and stat.S_IMODE((old / "evidence").stat().st_mode) == 0o700)
dispatch("strings_scan", {"path": str(sf)})
(Path(HOME) / "java" / ("a" * 64 + "-cfr") / "src").mkdir(parents=True, exist_ok=True)
(Path(HOME) / "java" / ("a" * 64 + "-cfr") / "src" / "X.java").write_text("class X {}")      # a cache file written by this process (decompilers inherit the same umask)
odd = [str(p) for p in Path(HOME).rglob("*") if stat.S_IMODE(p.stat().st_mode) != (0o700 if p.is_dir() else 0o600)] + ([] if stat.S_IMODE(Path(HOME).stat().st_mode) == 0o700 else ["HOME"])
check("every directory under LITE_HOME is 0700 and every file 0600", not odd, str(odd[:3]))

# ---- 6. cache_purge
art1, art2 = TMP / "art1.bin", TMP / "art2.bin"
art1.write_bytes(b"first artifact " + os.urandom(32))
art2.write_bytes(b"second artifact " + os.urandom(32))
from lite.common import sha256_file
s1, s2 = sha256_file(art1), sha256_file(art2)
for s in (s1, s2):
    for k, sub in (("java", s + "-cfr"), ("bulk", s), ("javaextract", s)):
        (Path(HOME) / k / sub).mkdir(parents=True, exist_ok=True)
        (Path(HOME) / k / sub / "x.src").write_text("raw decompiled content")
    (Path(HOME) / "web").mkdir(exist_ok=True)
e1, e2 = dispatch("strings_scan", {"path": str(art1)}), dispatch("strings_scan", {"path": str(art2)})
check("cache_purge refuses to run without a target", dispatch("cache_purge", {}).get("error", {}).get("code") == "bad_params")
p = dispatch("cache_purge", {"path": str(art1)})
check("cache_purge <artifact> removes its caches and evidence only",
      not any(list((Path(HOME) / k).glob(s1 + "*")) for k in ("java", "bulk", "javaextract")) and not os.path.exists(e1["raw_output"]) and os.path.exists(e2["raw_output"])
      and all(list((Path(HOME) / k).glob(s2 + "*")) for k in ("java", "bulk", "javaextract")) and p["data"]["removed"].get("evidence") == 1, str(p.get("data")))
p = dispatch("cache_purge", {"all": True})
check("cache_purge all=true empties caches and evidence", not os.path.exists(e2["raw_output"]) and not list((Path(HOME) / "java").glob("*")) and not list((Path(HOME) / "evidence").glob("*.json")), str(p.get("data")))

# ---- 7. LITE_ALLOWED_ROOTS
allowed, outside = TMP / "allowed", TMP / "outside"
allowed.mkdir()
outside.mkdir()
vo = mixed(14)
(outside / "secret.properties").write_text(f"db.password={vo}\n")
(allowed / "ok.properties").write_text("a=1\n")
os.symlink(outside / "secret.properties", allowed / "link.properties")
os.symlink(outside, allowed / "linkdir")
(allowed / "pkg.zip").write_bytes(b"")
with zipfile.ZipFile(allowed / "pkg.zip", "w") as zf:
    zf.writestr("../../outside/pwned.txt", "x")
    zf.writestr("WEB-INF/classes/app.properties", "a=1\n")
code = lambda r: r.get("error", {}).get("code")
check("unset LITE_ALLOWED_ROOTS keeps today's behaviour", "items" in dispatch("config_read", {"path": str(outside / "secret.properties")}))
os.environ["LITE_ALLOWED_ROOTS"] = f"{allowed}:{TMP / 'other'}"
check("inside the allowed root works", "items" in dispatch("config_read", {"path": str(allowed / "ok.properties")}))
check("outside path refused", code(dispatch("config_read", {"path": str(outside / "secret.properties")})) == "path_not_allowed")
check("`..` traversal refused", code(dispatch("config_read", {"path": str(allowed / ".." / "outside" / "secret.properties")})) == "path_not_allowed")
check("symlink to a file outside refused", code(dispatch("config_read", {"path": str(allowed / "link.properties")})) == "path_not_allowed")
check("symlinked directory outside refused", code(dispatch("config_read", {"path": str(allowed / "linkdir")})) == "path_not_allowed")
res = [code(dispatch(t, kw)) for t, kw in (("strings_scan", {"path": str(outside / "secret.properties")}), ("native_info", {"path": str(outside / "secret.properties")}), ("bundle_map", {"path": str(outside)}),
                                           ("java_diff", {"a": str(outside / "secret.properties"), "b": str(allowed / "ok.properties")}), ("identify", {"path": "/etc/hostname"}), ("unpack", {"path": str(allowed / "ok.properties"), "out": str(outside / "o")}))]
check("every tool family refuses outside paths (text, native, directory, a/b, identify, out)", all(c == "path_not_allowed" for c in res), str(res))
(allowed / "tree").mkdir()
os.symlink(outside / "secret.properties", allowed / "tree" / "inner.properties")
(allowed / "tree" / "real.properties").write_text("b=2\n")
check("a symlink inside a walked directory is not followed out of the root", vo not in full("bundle_map", path=str(allowed / "tree")) and vo not in full("config_read", path=str(allowed / "tree")))
before = set(os.listdir(outside))
ra = full("archive_resources", path=str(allowed / "pkg.zip"))
full("archive_list", path=str(allowed / "pkg.zip"))
full("strings_scan", path=str(allowed / "pkg.zip"))
tr = full("archive_resources", path=str(allowed / "pkg.zip"), member="../../outside/secret.properties")
check("archive-internal `..` entries and member traversal never reach outside files", set(os.listdir(outside)) == before and vo not in ra and vo not in tr and not (outside / "pwned.txt").exists())
os.environ.pop("LITE_ALLOWED_ROOTS")

print(f"\nfix10: {'FAIL' if bad else 'OK'} ({bad} failures)")
shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if bad else 0)
