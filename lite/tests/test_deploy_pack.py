#!/usr/bin/env python3
"""Deploy pack: dockerfile_read, helm_read (own Go-template subset), hcl_read, ci_read, deploy_graph. Every fixture is generated at run time; secret-looking values are random per run (nothing secret-shaped is stored in the repo)."""
import io, json, os, random, string, sys, tarfile, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["LITE_HOME"] = tempfile.mkdtemp(prefix="lite-deploy-home-")
os.environ.pop("LITE_MASK_POLICY", None)
os.environ.pop("LITE_ALLOWED_ROOTS", None)
from lite.tools import dispatch
from lite.deploy_gotpl import Renderer, TplError

TMP = Path(tempfile.mkdtemp(prefix="lite-deploy-fx-")).resolve()
bad = 0
rnd = lambda n=22: "".join(random.choice(string.ascii_letters + string.digits) for _ in range(n))
FAKE = rnd()           # generated secret-looking values, never written to the repo
FAKE2 = rnd()


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}".rstrip())


def full(tool, **kw):
    r = dispatch(tool, kw)
    return r, (json.loads(Path(r["raw_output"]).read_text()) if r.get("raw_output") else r)


def w(rel, text):
    p = TMP / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


# ---------------- dockerfile_read ----------------
df = w("df/Dockerfile", f"""ARG BASE=node:22-alpine
FROM ${{BASE}} AS build
WORKDIR /src
COPY package.json \\
     lock.json /src/
RUN apt-get update && apt-get install -y curl git \\
    && rm -rf /var/lib/apt/lists/*
FROM python:3.12-slim
ENV APP_MODE=prod DB_PASSWORD={FAKE}
COPY --from=build --chown=app:app /src/dist /app/dist
ADD https://example.invalid/x.tgz /opt/
EXPOSE 8080 9090/udp
USER 1001
HEALTHCHECK --interval=30s CMD curl -f http://localhost:8080/healthz || exit 1
ENTRYPOINT ["python", "-m", "svc"]
CMD ["--port", "8080"]
RUN <<END
echo heredoc
END
""")
r, f = full("dockerfile_read", path=str(df))
ops = [i["op"] for i in f["items"]]
fs = f["data"]["files"][0]
check("dockerfile: two stages, ARG substituted in FROM", len(fs["stages"]) == 2 and fs["stages"][0]["image"] == "node:22-alpine" and fs["stages"][0]["name"] == "build")
cp = next(i for i in f["items"] if i["op"] == "COPY")
check("dockerfile: continuation lines joined, line numbers kept", cp["line"] == 4 and cp["end_line"] == 5)
check("dockerfile: COPY sources/dest/--from/--chown", any(i["op"] == "COPY" and i.get("from") == "build" and i["dest"] == "/app/dist" and i.get("chown") == "app:app" for i in f["items"]))
check("dockerfile: EXPOSE ports, USER, ENTRYPOINT/CMD exec form", fs["final_stage"]["expose"][0]["port"] == 8080 and fs["final_stage"]["user"]["value"] == "1001" and fs["final_stage"]["entrypoint"]["argv"][0] == "python" and fs["final_stage"]["cmd"]["argv"][0] == "--port")
check("dockerfile: HEALTHCHECK port+path", fs["final_stage"]["healthcheck"]["probe_path"] == "/healthz" and fs["final_stage"]["healthcheck"]["probe_port"] == 8080)
check("dockerfile: RUN summary (package install) + heredoc RUN", any("pkg_install" in i.get("kinds", []) and "curl" in (i.get("packages") or []) for i in f["items"] if i["op"] == "RUN") and ops.count("RUN") == 2)
check("dockerfile: ADD remote source flagged", any(i.get("remote_source") for i in f["items"] if i["op"] == "ADD"))
check("dockerfile: secret-named ENV value masked, plain value kept", FAKE not in json.dumps(f) and any(i.get("vars", {}).get("APP_MODE") == "prod" for i in f["items"]))
check("dockerfile: untrusted_content + masking label", r.get("untrusted_content") is True and r["masking"]["guarantee"] is False)

# ---------------- go-template subset ----------------
R = lambda src, ctx, defs=None: Renderer(ctx, defs).render_file(src, ctx)[0]
ctx = {"Values": {"a": 2, "name": "svc", "m": {"k": 1, "z": [1, 2]}, "l": ["x", "y"], "empty": "", "t": "{{ .Values.name }}-t"}, "Chart": {"Name": "chart", "Version": "1.2.3"}, "Release": {"Name": "rel", "Namespace": "ns"}}
check("gotpl: if/else if/else + trim markers", R("a\n{{- if eq .Values.a 1 }}\none\n{{- else if eq .Values.a 2 }}\ntwo\n{{- else }}\nother\n{{- end }}\n", ctx) == "a\ntwo\n")
check("gotpl: range map sorted + range list index", R("{{ range $k, $v := .Values.m }}{{ $k }};{{ end }}|{{ range $i, $e := .Values.l }}{{ $i }}={{ $e }},{{ end }}", ctx) == "k;z;|0=x,1=y,")
check("gotpl: with + dot + $ root", R("{{ with .Values.m }}{{ .k }}-{{ $.Chart.Name }}{{ end }}", ctx) == "1-chart")
check("gotpl: define/include + pipeline functions", R('{{- define "n" -}}{{ .Release.Name }}-{{ .Chart.Name | upper }}{{- end -}}x={{ include "n" . | quote }}', ctx) == 'x="rel-CHART"')
check("gotpl: default/quote/toYaml/nindent", R('{{ default "d" .Values.empty }} {{ .Values.name | quote }}{{ .Values.m | toYaml | nindent 2 }}', ctx) == 'd "svc"\n  k: 1\n  z:\n  - 1\n  - 2')
check("gotpl: tpl evaluates a values string", R("{{ tpl .Values.t . }}", ctx) == "svc-t")
try:
    R("{{ required \"need x\" .Values.nope }}", ctx)
    check("gotpl: required fails on missing value", False)
except TplError as e:
    check("gotpl: required fails on missing value", "need x" in str(e))
rr = Renderer(ctx)
out = rr.render_file("v: {{ randAlphaNum 8 }}\n", ctx)[0]
check("gotpl: unsupported function is reported, not executed", "randAlphaNum" in rr.unsupported and "<unsupported" in out)
check("gotpl: line map points at the template line", Renderer(ctx).render_file("a: 1\n{{ range .Values.l }}\nx: {{ . }}\n{{ end }}", ctx)[1][2] == 3)

# ---------------- helm_read ----------------
chart = TMP / "chart"
w("chart/Chart.yaml", "apiVersion: v2\nname: webapp\nversion: 0.3.0\nappVersion: '9.9'\ndependencies:\n  - name: redis\n    version: 1.0.0\n    repository: https://example.invalid/charts\n")
w("chart/values.yaml", f"image:\n  repo: reg.example.invalid/web\n  tag: 1.0.0\nreplicas: 3\nport: 3100\nenv:\n  MODE: prod\n  DB_PASSWORD: {FAKE2}\nextra: {{}}\n")
w("chart/values-prod.yaml", "replicas: 5\n")
w("chart/templates/_helpers.tpl", '{{- define "web.name" -}}{{ .Release.Name }}-{{ .Chart.Name }}{{- end -}}\n{{- define "web.labels" -}}\napp: {{ include "web.name" . }}\n{{- end -}}\n')
w("chart/templates/deployment.yaml", """apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ include "web.name" . }}
  labels:
    {{- include "web.labels" . | nindent 4 }}
spec:
  replicas: {{ .Values.replicas | default 1 }}
  template:
    spec:
      containers:
        - name: web
          image: "{{ .Values.image.repo }}:{{ .Values.image.tag | default .Chart.AppVersion }}"
          ports:
            - containerPort: {{ .Values.port }}
          env:
          {{- range $k, $v := .Values.env }}
            - name: {{ $k }}
              value: {{ $v | quote }}
          {{- end }}
          {{- if .Values.extra }}
          x: 1
          {{- end }}
          token: {{ randAlphaNum 12 | quote }}
""")
r, f = full("helm_read", path=str(chart))
objs = [o for i in f["items"] if i["kind"] == "template" for o in i["objects"]]
check("helm: Chart.yaml name/version/dependencies", f["items"][0]["name"] == "webapp" and f["items"][0]["dependencies"][0]["name"] == "redis")
check("helm: values files read (values.yaml + values-prod.yaml) with lines", {i["file"] for i in f["items"] if i["kind"] == "value"} == {"values.yaml", "values-prod.yaml"} and next(i for i in f["items"] if i.get("key") == "port")["line"] == 5)
check("helm: template rendered to a Deployment with template source line", bool(objs) and objs[0]["kind"] == "Deployment" and objs[0]["name"] == "release-name-webapp" and objs[0]["line"] == 1)
r2, f2 = full("helm_read", path=str(chart), values_file="values-prod.yaml", set="port=4000", include_rendered=True)
txt = next(i for i in f2["items"] if i["kind"] == "template")["rendered"]
check("helm: values overlay + set applied", "replicas: 5" in txt and "containerPort: 4000" in txt and 'image: "reg.example.invalid/web:1.0.0"' in txt)
check("helm: range/if rendered, secret-named value masked", "name: MODE" in txt and "x: 1" not in txt and FAKE2 not in json.dumps(f2))
check("helm: unsupported function => partial with the function name", r["partial"] and any("randAlphaNum" in x for x in r["partial_reasons"]))
check("helm: dependencies not rendered => partial reason", any("dependencies" in x for x in r["partial_reasons"]))
tgz = TMP / "webapp-0.3.0.tgz"
with tarfile.open(tgz, "w:gz") as tf:
    for p in chart.rglob("*"):
        if p.is_file():
            tf.add(p, arcname="webapp/" + str(p.relative_to(chart)))
    ev = tarfile.TarInfo("webapp/../../evil.txt")
    ev.size = 3
    tf.addfile(ev, io.BytesIO(b"abc"))
r3, f3 = full("helm_read", path=str(tgz))
check("helm: .tgz read in memory, same objects, unsafe member skipped", any(o["name"] == "release-name-webapp" for i in f3["items"] if i["kind"] == "template" for o in i["objects"]) and any("evil" in x for x in r3["partial_reasons"]))

# ---------------- hcl_read ----------------
w("tf/main.tf", f"""# comment
variable "db_pass" {{
  type    = string
  default = "{FAKE}"
}}
variable "region" {{ default = "eu-west-1" }}
locals {{
  name = "app-${{var.region}}"
  tags = {{ env = "prod" }}
}}
data "aws_ami" "base" {{
  most_recent = true
}}
resource "aws_instance" "web" {{
  ami           = data.aws_ami.base.id
  instance_type = "t3.small"
  count         = 2
  user_data     = <<-EOT
    #!/bin/sh
    echo ${{var.region}}
  EOT
  ingress {{
    from_port = 7777
    to_port   = 7777
  }}
  tags = merge(local.tags, {{ Name = aws_security_group.sg.name }})
}}
module "net" {{
  source = "./net"
  cidr   = var.region
}}
output "ip" {{
  value = aws_instance.web.public_ip
}}
""")
w("tf/prod.tfvars", f'region = "us-east-1"\nreplicas = 3\ndb_pass = "{FAKE}"\n')
r, f = full("hcl_read", path=str(TMP / "tf"))
by = {i["address"]: i for i in f["items"] if i.get("address")}
check("hcl: resource/variable/output/module/locals/data blocks", {"aws_instance.web", "output.ip", "module.net", "data.aws_ami.base"} <= set(by) and sum(i["block"] == "variable" for i in f["items"]) == 2 and any(i["block"] == "locals" for i in f["items"]))
inst = by["aws_instance.web"]
check("hcl: attribute kinds, line numbers, end_line", inst["attributes"]["instance_type"]["value"] == "t3.small" and inst["attributes"]["count"]["value"] == 2 and inst["line"] == 14 and inst["end_line"] > 24)
check("hcl: references (data/var/local/resource) extracted", "data.aws_ami.base.id" in inst["attributes"]["ami"]["references"] and {"aws_security_group.sg.name", "local.tags"} <= set(inst["attributes"]["tags"]["references"]))
check("hcl: heredoc kept as one expression with ${var} reference", "var.region" in inst["attributes"]["user_data"]["references"] and "echo" in inst["attributes"]["user_data"]["value"])
check("hcl: nested block attrs with lines", inst["nested"][0]["type"] == "ingress" and inst["nested"][0]["attributes"]["from_port"]["value"] == 7777)
check("hcl: tfvars items read; variable default and tfvar secret values masked", FAKE not in json.dumps(f) and any(i["block"] == "tfvar" and i["name"] == "region" for i in f["items"]))
w("tf2/bad.tf", 'resource "aws_x" "y" {\n  a = "unterminated\n')
r, f = full("hcl_read", path=str(TMP / "tf2"))
check("hcl: unterminated input => partial, no crash", r["partial"] and any("hcl." in x for x in r["partial_reasons"]))

# ---------------- ci_read ----------------
ci = TMP / "ci"
w("ci/.github/workflows/ci.yml", "name: CI\non:\n  push:\n    branches: [main]\njobs:\n  build:\n    runs-on: ubuntu-latest\n    container: node:18\n    env:\n      TOKEN: ${{ secrets.DEPLOY_TOKEN }}\n    steps:\n      - uses: actions/checkout@v4\n      - uses: actions/setup-node@v4\n        with: { node-version: 18 }\n      - run: npm ci\n  deploy:\n    needs: [build]\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hi\n")
w("ci/tekton.yaml", "apiVersion: tekton.dev/v1\nkind: Pipeline\nmetadata: {name: p}\nspec:\n  params: [{name: rev, default: main}]\n  tasks:\n    - name: build-api\n      runAfter: [fetch]\n      taskRef: {name: maven}\n      params: [{name: MAVEN_IMAGE, value: 'maven:3.9-eclipse-temurin-17'}]\n---\napiVersion: tekton.dev/v1\nkind: Task\nmetadata: {name: t}\nspec:\n  steps:\n    - name: s\n      image: alpine:3.19\n      script: echo hi\n")
w("ci/.gitlab-ci.yml", "stages: [build, test]\nvariables:\n  A: b\nbuild-job:\n  stage: build\n  image: golang:1.21\n  script:\n    - go build ./...\n  needs: []\ntest-job:\n  stage: test\n  extends: build-job\n  script: [go test ./...]\n  rules:\n    - if: $CI_COMMIT_BRANCH == 'main'\n")
w("ci/Jenkinsfile", "pipeline {\n  agent { docker { image 'maven:3.9' } }\n  environment {\n    REG = 'registry.example.invalid'\n    CRED = credentials('reg-cred-id')\n  }\n  stages {\n    stage('Build') {\n      steps { sh 'mvn -B package' }\n    }\n    stage('Deploy') {\n      steps { sh \"kubectl apply -f k8s/\" }\n    }\n  }\n}\n")
w("ci/ansible/site.yml", "- hosts: web\n  vars:\n    app_port: 8080\n  roles: [app]\n  tasks:\n    - name: open port\n      firewalld: {port: '{{ app_port }}/tcp', state: enabled}\n    - name: use undefined\n      debug: {msg: '{{ missing_var }}'}\n      notify: restart\n")
w("ci/ansible/roles/app/tasks/main.yml", "- name: install\n  package: {name: nginx, state: present}\n- name: conf\n  template: {src: app.conf.j2, dest: /etc/app.conf}\n  when: x is defined\n")
w("ci/ansible/roles/app/defaults/main.yml", "app_user: svc\n")
w("ci/ansible/roles/app/templates/app.conf.j2", "listen {{ app_port }};\nuser {{ app_user }};\n")
w("ci/ansible/inventory.ini", "[web]\nweb01 ansible_host=10.0.0.1\n[web:vars]\nenv=prod\n")
w("ci/compose/docker-compose.yml", "services:\n  api:\n    image: reg/api:1.0\n    ports: ['8080:4000', 9000]\n    environment:\n      A: b\n      C: d\n    volumes: ['data:/data']\n    depends_on: [db]\n    healthcheck: {test: ['CMD', 'curl', 'x'], interval: 5s}\n    deploy: {replicas: 2}\n  db:\n    build: {context: ., dockerfile: db.Dockerfile}\n")
w("ci/k8s/all.yaml", f"""apiVersion: apps/v1
kind: Deployment
metadata: {{name: a, namespace: n}}
spec:
  replicas: 2
  template:
    metadata: {{labels: {{app: a}}}}
    spec:
      containers:
        - name: c
          image: r.example.invalid:5000/x/a:1.2
          ports: [{{name: http, containerPort: 80}}]
          env:
            - {{name: P, value: v}}
            - name: S
              valueFrom: {{secretKeyRef: {{name: sec, key: K}}}}
          envFrom: [{{configMapRef: {{name: cm}}}}]
          livenessProbe: {{httpGet: {{path: /h, port: http}}, periodSeconds: 5}}
          volumeMounts: [{{name: v, mountPath: /etc/a}}]
      volumes: [{{name: v, configMap: {{name: cm}}}}]
---
apiVersion: v1
kind: Service
metadata: {{name: a}}
spec: {{selector: {{app: a}}, ports: [{{port: 80, targetPort: http}}]}}
---
apiVersion: v1
kind: Secret
metadata: {{name: sec}}
stringData:
  K: {FAKE}
---
apiVersion: route.openshift.io/v1
kind: Route
metadata: {{name: r}}
spec: {{to: {{kind: Service, name: a}}, port: {{targetPort: http}}}}
""")
r, f = full("ci_read", path=str(ci))
fm = {}
for i in f["items"]:
    fm.setdefault(i.get("format"), []).append(i)
check("ci: GitHub Actions jobs/needs/steps/uses/container", fm["github_actions"][0]["jobs"][1]["needs"] == ["build"] and fm["github_actions"][0]["jobs"][0]["steps"][1]["uses"] == "actions/setup-node@v4" and fm["github_actions"][0]["jobs"][0]["container"] == "node:18")
check("ci: Tekton Pipeline tasks/runAfter + Task steps/images (multi-doc)", any(i.get("kind") == "Pipeline" and i["tasks"][0]["run_after"] == ["fetch"] for i in fm["tekton"]) and any(i.get("kind") == "Task" and i["images"] == ["alpine:3.19"] for i in fm["tekton"]))
check("ci: GitLab stages/jobs/extends/needs", {j["job"] for j in fm["gitlab_ci"][0]["jobs"]} == {"build-job", "test-job"} and fm["gitlab_ci"][0]["jobs"][1]["extends"] == "build-job")
jk = fm["jenkinsfile"][0]
check("ci: Jenkinsfile stages/steps/credentials ids + best-effort partial", [s["name"] for s in jk["stages"]] == ["Build", "Deploy"] and jk["credentials"][0]["id"] == "reg-cred-id" and any("Jenkinsfile" in x for x in r["partial_reasons"]))
pb = fm["ansible_playbook"][0]["plays"][0]
check("ci: Ansible playbook vars/roles/tasks + undefined var", pb["vars"]["app_port"] == 8080 and pb["roles"] == ["app"] and pb["tasks"]["tasks"][0]["module"] == "firewalld" and "missing_var" in pb["vars_undefined_in_play"])
check("ci: Ansible role tasks/defaults/template vars/inventory", any(i["role"] == "app" for i in fm["ansible_tasks"]) and fm["ansible_vars"][0]["vars"]["app_user"]["value"] == "svc" and "app_port" in fm["j2_template"][0]["variables"] and fm["ansible_inventory"][0]["groups"]["web"]["hosts"][0]["host"] == "web01")
cs = next(i for i in fm["docker_compose"] if i["name"] == "api")
check("ci: compose ports/env/volumes/depends_on/healthcheck/replicas", cs["ports"][0]["published"] == 8080 and cs["ports"][0]["target"] == 4000 and cs["ports"][1]["target"] == 9000 and cs["depends_on"] == ["db"] and cs["replicas"] == 2 and cs["healthcheck"]["interval"] == "5s")
dep = next(i for i in fm["kubernetes"] if i["kind"] == "Deployment")
c0 = dep["containers"][0]
check("ci: k8s Deployment containers/ports/env refs/probes/mounts/volumes with lines", c0["ports"][0]["port"] == 80 and c0["env"][1]["from"]["key"] == "K" and c0["probes"][0]["path"] == "/h" and c0["mounts"][0]["path"] == "/etc/a" and dep["volumes"][0]["ref"] == "cm" and dep["line"] == 1 and c0["env"][0]["line"] == 14 and c0["image_repo"] == "r.example.invalid:5000/x/a")
check("ci: Secret values never printed (fingerprint only)", FAKE not in json.dumps(f) and any("fingerprint" in k for i in fm["kubernetes"] if i["kind"] == "Secret" for k in i["keys"]))
check("ci: multi-doc YAML: all four kinds read", {i["kind"] for i in fm["kubernetes"]} == {"Deployment", "Service", "Secret", "Route"})
w("ci2/bad.yaml", "a: [1, 2\nb: {\n")
r, f = full("ci_read", path=str(TMP / "ci2"))
check("ci: malformed YAML => partial reason, no crash", r["partial"] and any("yaml" in x for x in r["partial_reasons"]))

# ---------------- deploy_graph: seeded conflicts ----------------
D = TMP / "estate"
w("estate/docker/api.Dockerfile", """FROM node:22-alpine
WORKDIR /srv/api
COPY api-1.0.2.tgz /srv/api/api-1.0.2.tgz
COPY app.json /etc/appcfg/app.json
ENV PORT=3000 API_DATABASE_URL=sqlite:///data/db MODE=prod
EXPOSE 3000
USER 1000
HEALTHCHECK CMD curl -f http://localhost:3000/healthz
ENTRYPOINT ["node", "server.js"]
""")
w("estate/chart/Chart.yaml", "apiVersion: v2\nname: api\nversion: 1.0.0\n")
w("estate/chart/values.yaml", "api:\n  image: reg.example.invalid/shop/api\n  tag: 1.0.0\n  port: 3100\n  replicas: 3\n")
w("estate/chart/templates/dep.yaml", """apiVersion: apps/v1
kind: Deployment
metadata: {name: api}
spec:
  replicas: {{ .Values.api.replicas }}
  template:
    metadata: {labels: {app: api}}
    spec:
      containers:
        - name: api
          image: {{ .Values.api.image }}:{{ .Values.api.tag }}
          ports: [{containerPort: {{ .Values.api.port }}}]
""")
w("estate/k8s/api.yaml", f"""apiVersion: apps/v1
kind: Deployment
metadata: {{name: api-dep, namespace: shop}}
spec:
  replicas: 2
  template:
    metadata: {{labels: {{app: api-dep}}}}
    spec:
      containers:
        - name: api
          image: reg.example.invalid/shop/api:1.0.1
          ports: [{{containerPort: 3000}}]
          securityContext: {{runAsUser: 2000}}
          env:
            - {{name: APP_CONFIG, value: /etc/appcfg/other/app.json}}
            - {{name: DB_URL, valueFrom: {{configMapKeyRef: {{name: api-cm, key: DB_URI}}}}}}
            - {{name: SVC_KEY, valueFrom: {{secretKeyRef: {{name: api-sec, key: SVC_KEY}}}}}}
            - {{name: NEEDS, valueFrom: {{secretKeyRef: {{name: absent-sec, key: X}}}}}}
            - {{name: MODE, value: staging}}
            - {{name: API_DB_URL, value: sqlite:///other}}
            - {{name: ADMIN_PASSWORD, value: {FAKE}}}
          readinessProbe: {{httpGet: {{path: /ready, port: 3001}}}}
          livenessProbe: {{httpGet: {{path: /gone, port: 3000}}}}
          volumeMounts: [{{name: cfg, mountPath: /etc/api}}]
      volumes: [{{name: cfg, configMap: {{name: api-cm}}}}]
---
apiVersion: v1
kind: Service
metadata: {{name: api-svc, namespace: shop}}
spec: {{selector: {{app: api-dep}}, ports: [{{port: 80, targetPort: 8080}}]}}
---
apiVersion: v1
kind: Service
metadata: {{name: orphan, namespace: shop}}
spec: {{selector: {{app: ghost}}, ports: [{{port: 80, targetPort: 80}}]}}
---
apiVersion: v1
kind: ConfigMap
metadata: {{name: api-cm, namespace: shop}}
data: {{DB_URL: x}}
---
apiVersion: v1
kind: Secret
metadata: {{name: api-sec, namespace: shop}}
stringData: {{SVC_KEY_V2: {FAKE2}}}
---
apiVersion: route.openshift.io/v1
kind: Route
metadata: {{name: r1}}
spec: {{to: {{kind: Service, name: api-svc}}, port: {{targetPort: 9999}}}}
---
apiVersion: route.openshift.io/v1
kind: Route
metadata: {{name: r2}}
spec: {{to: {{kind: Service, name: no-such-svc}}}}
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata: {{name: ing}}
spec: {{rules: [{{host: a.example.invalid, http: {{paths: [{{path: /, backend: {{service: {{name: nosvc, port: {{number: 80}}}}}}}}]}}}}]}}
""")
w("estate/docker-compose.yml", "services:\n  api:\n    build: {context: ., dockerfile: docker/api.Dockerfile}\n    ports: ['8080:4000']\n    environment:\n      MODE: dev\n    depends_on: [cache]\n")
w("estate/infra/main.tf", 'resource "aws_security_group" "sg" {\n  ingress {\n    from_port = 7777\n    to_port = 7777\n  }\n}\n')
w("estate/.github/workflows/ci.yml", "on: push\njobs:\n  b:\n    runs-on: x\n    steps:\n      - uses: actions/setup-node@v4\n        with: {node-version: 18}\n")
w("art/api/server.js", "const express = require('express');\nconst app = express();\napp.get('/health', (q, r) => r.send('ok'));\nconst t = process.env.API_TOKEN;\nconst u = process.env.API_DB_URL;\napp.listen(3000);\n")
r, f = full("deploy_graph", path=str(D), artifacts=str(TMP / "art"))
cf = [i for i in f["items"] if i["kind"] == "conflict"]
types = {c["type"] for c in cf}
SEEDED = ["port_mismatch", "service_target_port_mismatch", "route_port_mismatch", "route_target_missing", "ingress_backend_missing", "service_selector_no_match", "configmap_key_mismatch", "secret_key_mismatch", "missing_object",
          "image_tag_mismatch", "env_value_mismatch", "env_name_mismatch", "config_path_mount_mismatch", "probe_port_mismatch", "probe_path_unknown", "user_mismatch", "toolchain_version_mismatch", "compose_depends_missing",
          "infra_port_unmatched", "replica_mismatch", "healthcheck_probe_mismatch", "env_read_not_defined"]
missing = [t for t in SEEDED if t not in types]
check(f"graph: {len(SEEDED)} seeded conflict types all found", not missing, f"missing={missing} found={sorted(types)}")
check("graph: every conflict cites file:line (int) on its sides", all(c["sides"] and all(isinstance(s["file"], str) and isinstance(s["line"], int) and s["line"] >= 1 for s in c["sides"]) for c in cf))
check("graph: two-sided conflicts cite both sides", all(len(c["sides"]) >= 2 for c in cf if c["type"] in ("port_mismatch", "image_tag_mismatch", "service_target_port_mismatch", "route_port_mismatch", "secret_key_mismatch", "configmap_key_mismatch", "config_path_mount_mismatch", "env_value_mismatch", "toolchain_version_mismatch")))
tm = next(c for c in cf if c["type"] == "image_tag_mismatch")
check("graph: image tag sides cover k8s, helm-rendered template, Dockerfile COPY version", {s["file"] for s in tm["sides"]} >= {"k8s/api.yaml", "chart/templates/dep.yaml", "docker/api.Dockerfile"} and next(s for s in tm["sides"] if s["file"] == "k8s/api.yaml")["line"] == 11)
pm = next(c for c in cf if c["type"] == "port_mismatch")
check("graph: port conflict names Dockerfile/k8s/compose/helm sides with lines", {s["file"] for s in pm["sides"]} >= {"docker/api.Dockerfile", "k8s/api.yaml", "docker-compose.yml", "chart/templates/dep.yaml"} and next(s for s in pm["sides"] if s["file"] == "docker/api.Dockerfile")["line"] == 6)
sk = next(c for c in cf if c["type"] == "secret_key_mismatch")
check("graph: secret key conflict cites the Deployment env line and the Secret key line", len(sk["sides"]) == 2 and {s["file"] for s in sk["sides"]} == {"k8s/api.yaml"} and sk["sides"][0]["line"] != sk["sides"][1]["line"])
txt = json.dumps(f)
check("graph: secret-looking values never in output (env value, Secret value)", FAKE not in txt and FAKE2 not in txt)
nodes = [i for i in f["items"] if i["kind"] == "node"]
api = next(n for n in nodes if n["logical"] == "api")
check("graph: node lists images, ports by role, env defined vs read, mounts, probes, replicas", bool(api["images"]) and 3000 in api["ports"]["container"] and 3100 in api["ports"]["container"] and "API_TOKEN" in api["env_read"] and "MODE" in api["env_defined"] and bool(api["mounts"]) and bool(api["probes"]) and bool(api["replicas"]))
r_all, f_all = full("deploy_graph", path=str(D), min_severity="high", show="conflicts")
check("graph: min_severity/show filters", bool(f_all["items"]) and all(i["severity"] == "high" for i in f_all["items"]))
check("graph: evidence record fields (untrusted_content, masking label, raw_output)", r["untrusted_content"] is True and r["masking"]["level"] == "best_effort" and Path(r["raw_output"]).exists())
r0, f0 = full("deploy_graph", path=str(TMP / "df"))
check("graph: a lone Dockerfile gives no conflicts and no crash", not [i for i in f0["items"] if i["kind"] == "conflict"])
w("empty/x.txt", "nothing")
re_, fe = full("deploy_graph", path=str(TMP / "empty"))
check("graph: directory without deployment files => zero nodes, no crash", "error" not in re_ and not fe["items"])
for i in range(60):
    w(f"big/s{i}.yaml", f"apiVersion: v1\nkind: Service\nmetadata: {{name: svc{i}}}\nspec: {{selector: {{app: nope{i}}}, ports: [{{port: 80, targetPort: 8{i:03d}}}]}}\n")
rb = dispatch("deploy_graph", {"path": str(TMP / "big")})
check("graph: large result is paged (next_cursor)", bool(rb.get("next_cursor")))
if rb.get("next_cursor"):
    p2 = dispatch("page", {"cursor": rb["next_cursor"]})
    check("graph: page tool returns the next slice", bool(p2.get("items")))
os.environ["LITE_ALLOWED_ROOTS"] = str(D)
e1 = dispatch("deploy_graph", {"path": str(D), "artifacts": str(TMP / "art")})
e2 = dispatch("ci_read", {"path": str(D)})
os.environ.pop("LITE_ALLOWED_ROOTS")
check("allowed roots: artifacts= outside the roots refused, path inside works", (e1.get("error") or {}).get("code") == "path_not_allowed" and "error" not in e2)
print(f"\n{'ALL PASS' if not bad else str(bad) + ' FAIL'}")
sys.exit(1 if bad else 0)
