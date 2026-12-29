#!/usr/bin/env python3
"""Fix round 13: masking is VALUES-only (names are metadata), versions/semver ranges/plain URLs/ports are never masked, mask_allow, masked-value fingerprints + summary line,
brief=true output, never-silent paging (next_cursor + partial=true). Secrets are generated at run time; nothing secret-shaped is stored here."""
import inspect, json, os, random, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["LITE_HOME"] = tempfile.mkdtemp(prefix="lite-fix13-home-")
for k in ("LITE_MASK_POLICY", "LITE_ALLOWED_ROOTS", "LITE_BRIEF", "LITE_MASK_ALLOW"):
    os.environ.pop(k, None)
from lite.tools import dispatch
from lite import common, managed

TMP = Path(tempfile.mkdtemp(prefix="lite-fix13-fx-")).resolve()
bad = 0
rng = random.Random()
AL = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
tok = lambda n=14: "Q" + "".join(rng.choice(AL) for _ in range(n)) + "7z"


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}".rstrip())


def run(tool, **kw):
    r = dispatch(tool, kw)
    return r, json.dumps(json.loads(Path(r["raw_output"]).read_text()) if r.get("raw_output") else r)


s1, s2 = tok(), tok()
(TMP / "k8s.yaml").write_text(f"""kind: Secret
metadata:
  name: app-secret
stringData:
  db-password: {s1}
  SMTP_PASSWORD: {s1}
  api-token: {s2}
---
kind: Deployment
spec:
  containers:
  - name: app
    image: acme/app:1.2.3
    env:
    - name: DB_PASSWORD
      valueFrom:
        secretKeyRef:
          name: app-secret
          key: db-password
    - name: KAFKA_TOKEN
      value: "{s2}"
    - name: FEE_RATE
      value: "0.0175"
""")
for pol in ("standard", "strict"):
    r, raw = run("config_read", path=str(TMP / "k8s.yaml"), mask_policy=pol)
    keys = [i["key"] for i in r["items"]]
    vals = {i["key"]: i["value"] for i in r["items"]}
    check(f"{pol}: secret key names visible", {"doc1.stringData.db-password", "doc1.stringData.SMTP_PASSWORD", "doc1.stringData.api-token"} <= set(keys), str(keys[:6]))
    kk = [k for k in keys if k.endswith("secretKeyRef.key")]
    check(f"{pol}: secretKeyRef key NAME shown (Secret/Deployment mismatch is visible)", kk and vals[kk[0]] == "db-password", str(vals.get(kk[0] if kk else "")))
    check(f"{pol}: env var names shown", {"DB_PASSWORD", "KAFKA_TOKEN", "FEE_RATE"} <= {v for k, v in vals.items() if k.endswith(".name")}, "")
    check(f"{pol}: no key is masked", not any("****" in k for k in keys))
    check(f"{pol}: values masked", s1 not in raw and s2 not in raw and vals["doc1.stringData.db-password"] == "****")
    ms = r.get("masked_summary", "")
    check(f"{pol}: summary line", "values masked" in ms and f"policy {pol}" in ms and "reveal_keys=" in ms and "doc1.stringData.db-password" in ms, ms[:140])
    check(f"{pol}: summary line leaks no value", s1 not in json.dumps(r) and s2 not in json.dumps(r))
    eq = r.get("masked_equal", [])
    check(f"{pol}: same secret in two places is visible (equal fingerprints)", any({"doc1.stringData.db-password", "doc1.stringData.SMTP_PASSWORD"} <= set(g) for g in eq), str(eq))
    fps = {m["key"]: m["fp"] for m in r["masked_values"]}
    check(f"{pol}: different secrets differ", fps["doc1.stringData.db-password"] != fps["doc1.stringData.api-token"])
    rk, rraw = run("config_read", path=str(TMP / "k8s.yaml"), mask_policy=pol, reveal_keys="doc1.stringData.api-token")
    check(f"{pol}: reveal_keys from the summary works", s2 in json.dumps(rk["items"]) and s1 not in rraw)

# versions / semver ranges / URLs / ports
(TMP / "app.properties").write_text("""auth.client.range=^1.2.3
auth.lib=~4.17.21
token.sdk.version=>=2.0.0 <3.0.0
secret.manager.url=https://vault.example.com:8200/v1/kv
password.policy.port=8443
db.url=https://svc:%s@db.example.com:5432/x
""" % tok())
for pol in ("standard", "strict"):
    r, raw = run("config_read", path=str(TMP / "app.properties"), mask_policy=pol)
    v = {i["key"]: i["value"] for i in r["items"]}
    check(f"{pol}: semver, version, plain URL, port not masked", v["auth.client.range"] == "^1.2.3" and v["auth.lib"].strip() == "~4.17.21" and v["token.sdk.version"] == ">=2.0.0 <3.0.0"
          and v["secret.manager.url"].startswith("https://vault.example.com:8200") and v["password.policy.port"] == "8443", str(v))
    check(f"{pol}: URL credentials still masked", "****@db.example.com:5432" in v["db.url"])

# allowlist: business constants with secret-looking names
(TMP / "limits.properties").write_text("token.bucket.rate=250\napi.key.rotation.limit=90\ndb.password=%s\n" % tok())
r0, _ = run("config_read", path=str(TMP / "limits.properties"))
r1, raw1 = run("config_read", path=str(TMP / "limits.properties"), mask_allow="*.rate,*.limit")
v1 = {i["key"]: i["value"] for i in r1["items"]}
check("mask_allow shows allowed keys", v1["token.bucket.rate"] == "250" and v1["api.key.rotation.limit"] == "90", str(v1))
check("mask_allow leaves other secrets masked", v1["db.password"] == "****")
os.environ["LITE_MASK_ALLOW"] = "db.password"
r2, _ = run("config_read", path=str(TMP / "limits.properties"))
check("LITE_MASK_ALLOW env works", {i["key"]: i["value"] for i in r2["items"]}["db.password"] != "****")
os.environ.pop("LITE_MASK_ALLOW")
r3, _ = run("config_read", path=str(TMP / "limits.properties"))
check("allowlist does not persist between calls", {i["key"]: i["value"] for i in r3["items"]}["db.password"] == "****")

# decompiled-source business constant
from lite.masking import mask_source, clear_secrets, set_reveal_keys
clear_secrets({})
src = 'static final String TOKEN_BUCKET_REFILL = "50";\nString password = "%s";\n' % tok()
out = mask_source(src)
check("source: numeric business constant under a token-named field is shown, real secret masked", '"50"' in out and "****" in out)

# brief
rb, _ = run("config_read", path=str(TMP / "limits.properties"), brief=True)
check("brief: no byte-count / boilerplate / echoed params", not ({"bytes_returned", "untrusted_note", "command", "params"} & set(rb)), str(sorted(rb)))
check("brief: keeps partial, partial_reasons, masked summary, data", {"partial", "partial_reasons", "masked_summary", "items", "summary"} <= set(rb))
rb2, _ = run("config_read", path=str(TMP / "limits.properties"), brief=True)
check("brief: repeated limitations are not resent", not rb2.get("limitations") and "limitations" not in rb2 or len(rb2.get("limitations", [])) < len(rb.get("limitations", [])) or not rb.get("limitations"))
os.environ["LITE_BRIEF"] = "1"
re_, _ = run("config_read", path=str(TMP / "limits.properties"))
os.environ.pop("LITE_BRIEF")
check("LITE_BRIEF=1 env", "bytes_returned" not in re_)
rn, _ = run("config_read", path=str(TMP / "limits.properties"))
check("default output unchanged (bytes_returned present)", "bytes_returned" in rn and "untrusted_note" in rn)

# paging: never silent truncation
big = "\n".join(f"line {i} " + "x" * 60 for i in range(600))
ev = common.make_evidence("t13", engine={"name": "t"}, summary="big", text=big)
check("big text: next_cursor", bool(ev.get("next_cursor")), str(ev.get("page")))
check("big text: paged, complete (partial=false), limitation names the cursor", ev.get("partial") is False and any("next_cursor" in x for x in ev["limitations"]))
sh = common.make_evidence("t13b", engine={"name": "t"}, summary="s", items=[{"blob": "y" * 20000}])
check("oversized item shortened: partial=true with reason", sh["partial"] is True and any("item_shrunk" in x for x in sh["partial_reasons"]))
got, cur, n = ev["text"], ev["next_cursor"], 0
while cur and n < 100:
    pg = common.page(cur)
    got += pg["text"]
    cur, n = pg["next_cursor"], n + 1
check("paging reassembles the whole text", got == big, f"{len(got)} vs {len(big)} in {n + 1} pages")
check("last page is not partial", pg.get("partial") is False)
for fn in (managed.java_decompile, managed.net_decompile):
    check(f"{fn.__name__}: function= option", "function" in inspect.signature(fn).parameters)
r, _ = run("java_decompile", path=str(TMP / "none.jar"), **{"class": "a.B", "function": "f"})
check("java_decompile accepts class=/function= (no bad_params)", r.get("error", {}).get("code") != "bad_params", str(r.get("error")))
print(f"\nfix13: {'ok' if not bad else f'FAILED ({bad})'}")
sys.exit(1 if bad else 0)
