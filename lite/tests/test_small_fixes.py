#!/usr/bin/env python3
"""Small fixes (validation/88): py_disasm function=NAME control-flow view + module constant collections (CPython 3.13 full, 3.11/3.12 best effort), and secret/key NAMES never masked in
deploy_graph / dockerfile_read / helm_read / hcl_read / ci_read free text. Fixtures are generated at run time; secret-shaped values are built at run time."""
import json, os, random, shutil, string, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["LITE_HOME"] = tempfile.mkdtemp(prefix="lite-sf-home-")
for k in ("LITE_MASK_POLICY", "LITE_ALLOWED_ROOTS", "LITE_BRIEF", "LITE_MASK_ALLOW"):
    os.environ.pop(k, None)
from lite.tools import dispatch

TMP = Path(tempfile.mkdtemp(prefix="lite-sf-fx-")).resolve()
bad = 0
rng = random.Random()
tok = lambda n=20: "".join(rng.choice(string.ascii_letters + string.digits) for _ in range(n))


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}".rstrip())


def run(tool, **kw):
    r = dispatch(tool, kw)
    return r, json.loads(Path(r["raw_output"]).read_text()) if r.get("raw_output") else r


SRC = '''PREFIX = "/api"
EU = ["DE", "FR", "ES"]
RATES = {"std": 0.2, "red": 0.05}
BAN = frozenset({"KP", "IR"})
@app.get(PREFIX + "/items/{id}")
def calc(country, amount, tier=None):
    if country in EU:
        rate = RATES["std"]
    elif country in BAN:
        raise PermissionError("banned")
    else:
        rate = 0
    if amount > 1000 and tier is not None:
        return "big"
    for x in range(3):
        try:
            y = int(x)
        except ValueError:
            continue
    while amount:
        amount -= 1
    return 42
'''
(TMP / "m.py").write_text(SRC)
for v in ("3.13", "3.12", "3.11"):
    py = shutil.which(f"python{v}")
    if not py:
        print(f"SKIP python{v} not installed")
        continue
    pyc = TMP / f"m{v}.pyc"
    subprocess.run([py, "-c", "import py_compile,sys;py_compile.compile(sys.argv[1], cfile=sys.argv[2], doraise=True)", str(TMP / "m.py"), str(pyc)], check=True)
    r, d = run("py_disasm", path=str(pyc), function="calc")
    txt = d.get("text") or ""
    blocks = [b for f in (d.get("data") or {}).get("flow", []) for b in f["blocks"]]
    check(f"{v}: compare() with constants resolved from module collections", "compare(country, in, EU=['DE', 'FR', 'ES'])" in txt and "BAN=frozenset{'KP', 'IR'}" in txt and "compare(amount, >, 1000)" in txt, "")
    check(f"{v}: is-None branch", "compare(tier, is, None)" in txt)
    check(f"{v}: returns/raises with constants", "return 'big'" in txt and "return 42" in txt and "raise PermissionError('banned')" in txt)
    check(f"{v}: route path resolved through module constant", "route GET /api/items/{id}" in txt)
    check(f"{v}: blocks with jump targets, loop header and exception handler", len(blocks) >= 15 and any(b["loop_header"] for b in blocks) and any(b["catches"] == ["ValueError"] for b in blocks) and any(b["covered_by"] for b in blocks) and all("successors" in b for b in blocks))
    check(f"{v}: for-loop target and iterable", "for x in range(3)" in txt)
    rc, dc = run("py_disasm", path=str(pyc), kind="collections")
    cols = {i["name"]: i["value"] for i in dc["items"] if i["kind"] == "collection"}
    check(f"{v}: module-level collections resolved", cols.get("EU") == "['DE', 'FR', 'ES']" and cols.get("RATES") == "{'std': 0.2, 'red': 0.05}" and "KP" in cols.get("BAN", ""), str(cols)[:150])
    if v == "3.13":
        check("3.13: complete (not partial)", not r["partial"], str(r["partial_reasons"])[:150])
    else:
        check(f"{v}: best effort is declared as a partial reason", any("flow_best_effort" in x for x in r["partial_reasons"]), str(r["partial_reasons"])[:150])

# a secret-shaped literal in a collection/compare is masked, the collection name is not
S = tok(32)
(TMP / "s.py").write_text(f'API_KEYS = {{"api_secret": "{S}", "region": "eu"}}\ndef chk(t):\n    if t == "{S}":\n        return True\n    return API_KEYS["region"]\n')
subprocess.run([sys.executable, "-c", "import py_compile,sys;py_compile.compile(sys.argv[1], cfile=sys.argv[2], doraise=True)", str(TMP / "s.py"), str(TMP / "s.pyc")], check=True)
r, d = run("py_disasm", path=str(TMP / "s.pyc"), function="chk")
raw = Path(r["raw_output"]).read_text()
check("secret literal masked in flow view, names kept", S not in raw and "API_KEYS" in raw and "api_secret" in raw)
r, d = run("py_disasm", path=str(TMP / "m3.99-none.pyc" if False else TMP / "m3.13.pyc"), function="nope")
check("unknown function is a structured error", r.get("error", {}).get("code") == "function_not_found" if isinstance(r.get("error"), dict) else "function_not_found" in json.dumps(r))

# secret / key NAMES are never masked (deploy_graph conflicts naming a Secret key with PASSWORD / TOKEN inside)
W = tok(18)
dg = TMP / "dg"
dg.mkdir()
(dg / "app.yaml").write_text(f"""apiVersion: v1
kind: Secret
metadata: {{name: app-secret}}
stringData:
  db-password: {W}
  smtp-token: {tok(24)}
---
apiVersion: apps/v1
kind: Deployment
metadata: {{name: web}}
spec:
  selector: {{matchLabels: {{app: web}}}}
  template:
    metadata: {{labels: {{app: web}}}}
    spec:
      containers:
      - name: web
        image: acme/web:1
        env:
        - name: DB_PASSWORD
          valueFrom: {{secretKeyRef: {{name: app-secret, key: DB_PASSWORD}}}}
        - name: API_TOKEN
          valueFrom: {{secretKeyRef: {{name: app-secret, key: API_TOKEN}}}}
""")
for pol in ("standard", "strict"):
    r, d = run("deploy_graph", path=str(dg), show="conflicts", mask_policy=pol)
    raw = json.dumps(d)
    msgs = [i["message"] for i in d["items"] if i["type"] == "secret_key_mismatch"]
    check(f"deploy_graph [{pol}]: conflict message keeps Secret key names (PASSWORD / TOKEN)", len(msgs) == 2 and any("key DB_PASSWORD" in m for m in msgs) and any("key API_TOKEN" in m for m in msgs) and all("db-password" in m and "smtp-token" in m for m in msgs), str(msgs)[:200])
    check(f"deploy_graph [{pol}]: names in the sides' value lists kept, secret VALUE absent", all("db-password,smtp-token" in json.dumps(i["sides"]) for i in d["items"]) and W not in raw)
# a weak secret value equal to a word inside a key name must not eat the name
(dg / "app.yaml").write_text((dg / "app.yaml").read_text().replace(W, "password"))
r, d = run("deploy_graph", path=str(dg), show="conflicts")
check("deploy_graph: value 'password' does not mask the key name db-password", all("db-password" in i["message"] for i in d["items"] if i["type"] == "secret_key_mismatch"), str([i["message"] for i in d["items"]])[:200])
# the other four readers: names of env / keys stay, values masked
(TMP / "Dockerfile").write_text(f"FROM alpine:3.19\nENV DB_PASSWORD={tok(20)} API_TOKEN={tok(20)}\nARG REGISTRY_TOKEN\nRUN echo hi\n")
for tool, kw in (("dockerfile_read", dict(path=str(TMP / "Dockerfile"))),):
    for pol in ("standard", "strict"):
        r, d = run(tool, mask_policy=pol, **kw)
        raw = json.dumps(d)
        check(f"{tool} [{pol}]: names DB_PASSWORD / API_TOKEN / REGISTRY_TOKEN kept", all(n in raw for n in ("DB_PASSWORD", "API_TOKEN", "REGISTRY_TOKEN")))
(TMP / "main.tf").write_text(f'variable "db_password" {{\n  default = "{tok(20)}"\n}}\nresource "aws_db_instance" "d" {{\n  password = var.db_password\n  api_token = "{tok(20)}"\n}}\n')
(TMP / "ci.yml").write_text(f"name: ci\non: push\njobs:\n  b:\n    runs-on: ubuntu-latest\n    env:\n      DEPLOY_TOKEN: {tok(20)}\n    steps:\n      - run: echo ${{{{ secrets.NPM_PASSWORD }}}}\n")
for tool, kw, names in (("hcl_read", dict(path=str(TMP / "main.tf")), ("db_password", "api_token")), ("ci_read", dict(path=str(TMP / "ci.yml")), ("DEPLOY_TOKEN", "NPM_PASSWORD"))):
    for pol in ("standard", "strict"):
        r, d = run(tool, mask_policy=pol, **kw)
        raw = json.dumps(d)
        check(f"{tool} [{pol}]: names {', '.join(names)} kept", all(n in raw for n in names), raw[:120] if not all(n in raw for n in names) else "")
hc = TMP / "chart"
(hc / "templates").mkdir(parents=True)
(hc / "Chart.yaml").write_text("apiVersion: v2\nname: web\nversion: 0.1.0\n")
(hc / "values.yaml").write_text(f"dbPassword: {tok(20)}\nauthToken: {tok(20)}\nreplicas: 2\n")
(hc / "templates" / "d.yaml").write_text("apiVersion: apps/v1\nkind: Deployment\nmetadata: {name: web}\nspec:\n  replicas: {{ .Values.replicas }}\n  template:\n    spec:\n      containers:\n      - name: web\n        image: acme/web:1\n        env:\n        - name: DB_PASSWORD\n          value: {{ .Values.dbPassword | quote }}\n")
for pol in ("standard", "strict"):
    r, d = run("helm_read", path=str(hc), mask_policy=pol)
    raw = json.dumps(d)
    check(f"helm_read [{pol}]: names dbPassword / authToken kept, values masked", all(n in raw for n in ("dbPassword", "authToken")) and "****" in raw, raw[:150] if "dbPassword" not in raw else "")
print(f"\n{'PASS' if not bad else 'FAIL'}: {bad} failure(s)")
sys.exit(1 if bad else 0)
