"""deploy_graph, part 1: read a directory of deployment files into one fact model (workloads, services, routes, objects, dockerfiles, ports, env, mounts)."""
from __future__ import annotations
import re
from pathlib import Path
from .deploy_common import load_docs, ln, g, sv, as_port, read_text, files_under, rel
from .deploy_docker import parse_dockerfile, stage_summary
from .deploy_helm import load_chart, render_chart
from .deploy_hcl import parse_hcl
from .deploy_k8s import k8s_object, compose_services, split_image

URL_PORT = re.compile(r"(?:https?://[^/\s:;,]*|:)(\d{2,5})(?![\d.])")
ENV_PORT_NAME = re.compile(r"(?i)(^|_)(port|http_port|server_port|listen_port)$")
VER_IN_FILE = re.compile(r"^(?P<stem>[A-Za-z][\w.-]*?)-(?P<ver>\d+(?:\.\d+)+[\w.]*?)(?:-py3-none-any)?\.(?:jar|war|whl|zip|tar\.gz|tgz)$")


class Model:
    def __init__(self):
        self.workloads, self.services, self.routes, self.ingresses, self.objects, self.dockerfiles = [], [], [], [], [], []
        self.tf_ports, self.ansible, self.images, self.toolchain, self.reasons, self.skipped, self.files = [], [], [], [], [], [], 0

    def add_image(self, img, file, line, src, logical=None, role="run"):
        repo, nm, tag, dig = split_image(img)
        if isinstance(img, str) and img and repo and nm:
            self.images.append({"image": img, "repo": repo, "name": nm, "tag": tag, "digest": dig, "file": file, "line": line, "source": src, "logical": logical, "role": role, "unresolved": bool(re.search(r"\$|\{\{", img))})


def logical_of_dockerfile(f):
    n = Path(f).name
    m = re.match(r"(?i)^(.*?)[.-]?(?:dockerfile|containerfile)(?:\.(.*))?$", n)
    stem = (m.group(1) or m.group(2) or "") if m else ""
    return stem or Path(f).parent.name


def runtime(img):
    """('java'|'dotnet'|'node'|'python'|'go', major) from an image reference or version, else None"""
    s = (img or "").lower()
    for fam, rx in (("dotnet", r"dotnet[\w/.-]*:(\d+)"), ("java", r"(?:temurin|openjdk|java|jdk|jre|corretto)[-:]?(\d+)"), ("java", r"maven:[\d.]+-\w+-(\d+)"), ("node", r"node:(\d+)"), ("python", r"python:(\d+\.\d+)"), ("go", r"golang:(\d+\.\d+)")):
        m = re.search(rx, s)
        if m:
            return fam, m.group(1)
    return None


def build(path, artifacts_dir=None):
    M = Model()
    root = Path(path)
    fl, notes = files_under(path, {".yml", ".yaml", ".tf", ".dockerfile"}, set())
    M.reasons += notes
    charts = [f.parent for f in fl if f.name == "Chart.yaml"]
    chart_roots = sorted({c for c in charts})
    allf, _ = files_under(path)          # Dockerfiles may have no extension
    for f in allf:
        if re.search(r"(?i)(^|[._-])(docker|container)file($|[._-])", f.name) and f.suffix not in (".yml", ".yaml"):
            t, _n = read_text(f)
            if t is None:
                continue
            M.files += 1
            d = parse_dockerfile(t)
            if d["stages"]:
                ss = stage_summary(d)
                dk = {"file": rel(f, root), "logical": logical_of_dockerfile(f), "summary": ss, "stages": d["stages"], "instructions": d["instructions"]}
                M.dockerfiles.append(dk)
                for st in d["stages"]:
                    M.add_image(st["image"], dk["file"], st["line"], "dockerfile", dk["logical"], "base")
                    rt = runtime(st["image"])
                    if rt and st is d["stages"][-1]:
                        M.toolchain.append({"family": rt[0], "major": rt[1], "file": dk["file"], "line": st["line"], "source": "dockerfile", "logical": dk["logical"], "text": st["image"]})
    for cr in chart_roots:
        files, nn = load_chart(cr)
        M.reasons += [f"{rel(cr, root)}: {n}" for n in nn]
        res = render_chart(files)
        M.reasons += [f"{rel(cr, root)}: {r}" for r in res["reasons"]]
        for rec in res["rendered"]:
            fname = rel(cr / rec["file"], root)
            M.files += 1
            for doc, lm, start in rec["docs"]:
                _add_obj(M, k8s_object(doc, lm, fname, lambda l, rec=rec: rec["linemap"][l - 1] if 0 < l <= len(rec["linemap"]) else l), "helm")
    for f in fl:
        if f.suffix == ".dockerfile" or any(c in f.parents or c == f.parent for c in chart_roots):
            continue
        t, nn = read_text(f)
        if t is None:
            M.skipped.append(rel(f, root))
            continue
        M.files += 1
        rf = rel(f, root)
        if f.suffix == ".tf":
            items, rs = parse_hcl(t, rf)
            M.reasons += [f"{rf}: {r}" for r in rs[:3]]
            for it in items:
                for nb in (it.get("nested") or []) if it.get("block") == "resource" else []:
                    a = nb["attributes"]
                    if nb["type"] in ("ingress", "egress") and "from_port" in a and nb["type"] == "ingress":
                        for k in ("from_port", "to_port"):
                            p = as_port(a.get(k, {}).get("value"))
                            if p:
                                M.tf_ports.append({"port": p, "file": rf, "line": a[k]["line"], "resource": it["address"]})
            continue
        docs, err = load_docs(t)
        if err:
            M.reasons.append(f"{rf}: {err}")
        for d, lm, start in docs:
            if isinstance(d, dict) and str(d.get("apiVersion", "")).startswith("tekton.dev"):
                _tekton(M, d, lm, rf)
            elif isinstance(d, dict) and "apiVersion" in d and "kind" in d:
                _add_obj(M, k8s_object(d, lm, rf), "k8s")
            elif isinstance(d, dict) and isinstance(d.get("services"), dict) and any(isinstance(v, dict) and ({"image", "build"} & set(v)) for v in d["services"].values()):
                for s in compose_services(d, lm, rf):
                    df = g(d, "services", s["name"], "build", "dockerfile")
                    s["logical"] = logical_of_dockerfile(df) if df else s["image_name"] or s["name"]
                    M.workloads.append({**s, "source": "compose", "containers": [{"name": s["name"], "image": s["image"], "env": s["env"], "env_from": [], "mounts": [], "probes": [], "ports": [], "init": False, "resources": s["resources"], "line": s["line"], "security": None}], "pod_labels": {}, "ns": None, "namespace": None})
                    if s["image"]:
                        M.add_image(s["image"], rf, s["image_line"], "compose", s["logical"])
            elif isinstance(d, dict) and isinstance(d.get("jobs"), dict):
                for jid, j in d["jobs"].items():
                    for i, st in enumerate((j or {}).get("steps") or []):
                        u, w = str(st.get("uses", "")) if isinstance(st, dict) else "", (st.get("with") or {}) if isinstance(st, dict) else {}
                        for act, fam, key in (("setup-node", "node", "node-version"), ("setup-python", "python", "python-version"), ("setup-go", "go", "go-version"), ("setup-java", "java", "java-version"), ("setup-dotnet", "dotnet", "dotnet-version")):
                            if act in u and key in w:
                                M.toolchain.append({"family": fam, "major": re.match(r"\d+(?:\.\d+)?" if fam in ("python", "go", "dotnet") else r"\d+", str(w[key])).group(0) if re.match(r"\d+", str(w[key])) else str(w[key]), "file": rf, "line": ln(lm, "jobs", jid, "steps", i), "source": "github_actions", "logical": None, "text": f"{act} {w[key]}"})
            elif isinstance(d, list) and d and all(isinstance(p, dict) and "hosts" in p for p in d):
                for i, p in enumerate(d):
                    for k, v in (p.get("vars") or {}).items():
                        if k.endswith("_port") and as_port(v):
                            M.ansible.append({"var": k, "port": as_port(v), "logical": k[:-5], "hosts": p.get("hosts"), "file": rf, "line": ln(lm, i, "vars", k)})
    return M


def _tekton(M, d, lm, rf):
    sp = d.get("spec") or {}
    for i, t in enumerate(sp.get("tasks") or []):
        for p in (t.get("params") or []):
            v = p.get("value")
            if isinstance(v, str) and re.search(r"(?i)image", p.get("name", "")) and re.match(r"^[\w.:/$()-]+$", v):
                tl = re.sub(r"^(build|push|deploy|test)-", "", t.get("name", ""))
                M.add_image(v, rf, ln(lm, "spec", "tasks", i, "params"), "tekton", tl, "build")
                rt = runtime(v)
                if rt:
                    M.toolchain.append({"family": rt[0], "major": rt[1], "file": rf, "line": ln(lm, "spec", "tasks", i, "params"), "source": "tekton", "logical": tl, "text": v})
    for i, s in enumerate(sp.get("steps") or []):
        if isinstance(s, dict) and s.get("image"):
            M.add_image(s["image"], rf, ln(lm, "spec", "steps", i), "tekton", None, "build")


def _add_obj(M, o, src):
    if not o:
        return
    o["source"] = src
    k = o["kind"]
    if k in ("Deployment", "StatefulSet", "DaemonSet", "DeploymentConfig", "Rollout", "CronJob", "Job", "Pod", "ReplicaSet"):
        main = next((c for c in o["containers"] if not c["init"]), None)
        o["logical"] = (main or {}).get("image_name") or o["name"]
        M.workloads.append(o)
        for c in o["containers"]:
            if not c["init"]:
                M.add_image(c["image"], o["file"], c["image_line"], src, o["logical"])
    elif k == "Service":
        M.services.append(o)
    elif k == "Route":
        M.routes.append(o)
    elif k == "Ingress":
        M.ingresses.append(o)
    M.objects.append(o)
