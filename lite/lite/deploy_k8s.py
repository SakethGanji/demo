"""Normalised readers for Kubernetes/OpenShift manifests and docker-compose, shared by ci_read and deploy_graph."""
from __future__ import annotations
import re
from .deploy_common import g, ln, sv, as_port
from .masking import fingerprint

WORKLOADS = {"Deployment": ("spec", "template", "spec"), "StatefulSet": ("spec", "template", "spec"), "DaemonSet": ("spec", "template", "spec"), "ReplicaSet": ("spec", "template", "spec"), "Job": ("spec", "template", "spec"),
             "DeploymentConfig": ("spec", "template", "spec"), "Rollout": ("spec", "template", "spec"), "Pod": ("spec",), "CronJob": ("spec", "jobTemplate", "spec", "template", "spec")}
IMG_RX = re.compile(r"^(?:(?P<reg>[^/\s]+(?:\.[^/\s]+|:\d+)|localhost)/)?(?P<repo>[\w./-]+?)(?::(?P<tag>[\w.-]+))?(?:@(?P<digest>sha256:\w+))?$")


def split_image(img):
    """'reg/ns/name:tag@sha' -> (repo 'reg/ns/name', name 'name', tag|None, digest|None)"""
    if not isinstance(img, str) or "{{" in img or "$" in img:
        return img, None, None, None
    m = re.match(r"^(.*?)(?::([\w.-]+))?(?:@(sha256:\w+))?$", img)
    repo = m.group(1) if m else img
    if m and m.group(2) and "/" in m.group(2):          # the colon was a registry port
        repo, tag = img, None
    else:
        tag = m.group(2) if m else None
    return repo, repo.rsplit("/", 1)[-1], tag, m.group(3) if m else None


def _probe(p, lm, path):
    if not isinstance(p, dict):
        return None
    out = {"line": ln(lm, *path)}
    if isinstance(p.get("httpGet"), dict):
        out.update(kind="http", path=p["httpGet"].get("path"), port=p["httpGet"].get("port"), scheme=p["httpGet"].get("scheme"))
    elif isinstance(p.get("tcpSocket"), dict):
        out.update(kind="tcp", port=p["tcpSocket"].get("port"))
    elif "exec" in p:
        out.update(kind="exec", command=g(p, "exec", "command"))
    elif "grpc" in p:
        out.update(kind="grpc", port=g(p, "grpc", "port"))
    for k in ("initialDelaySeconds", "periodSeconds", "timeoutSeconds", "failureThreshold"):
        if k in p:
            out[k] = p[k]
    return out


def container(c, lm, path):
    img = c.get("image")
    repo, nm, tag, dig = split_image(img)
    env, envf = [], []
    for i, e in enumerate(c.get("env") or []):
        if not isinstance(e, dict) or "name" not in e:
            continue
        vf = e.get("valueFrom") if isinstance(e.get("valueFrom"), dict) else None
        frm = None
        if vf:
            for k, kind in (("secretKeyRef", "secret"), ("configMapKeyRef", "configmap")):
                if isinstance(vf.get(k), dict):
                    frm = {"kind": kind, "name": vf[k].get("name"), "key": vf[k].get("key"), "optional": vf[k].get("optional")}
            if "fieldRef" in vf:
                frm = {"kind": "field", "name": g(vf, "fieldRef", "fieldPath")}
            if "resourceFieldRef" in vf:
                frm = {"kind": "resource", "name": g(vf, "resourceFieldRef", "resource")}
        env.append({"name": e["name"], "value": sv(e["name"], e.get("value")) if "value" in e else None, "from": frm, "line": ln(lm, *path, "env", i)})
    for i, e in enumerate(c.get("envFrom") or []):
        if isinstance(e, dict):
            for k, kind in (("configMapRef", "configmap"), ("secretRef", "secret")):
                if isinstance(e.get(k), dict):
                    envf.append({"kind": kind, "name": e[k].get("name"), "prefix": e.get("prefix"), "optional": e[k].get("optional"), "line": ln(lm, *path, "envFrom", i)})
    ports = [{"port": as_port(p.get("containerPort")), "name": p.get("name"), "protocol": p.get("protocol", "TCP"), "line": ln(lm, *path, "ports", i)} for i, p in enumerate(c.get("ports") or []) if isinstance(p, dict)]
    probes = [dict(type=t, **pr) for t in ("livenessProbe", "readinessProbe", "startupProbe") if (pr := _probe(c.get(t), lm, (*path, t)))]
    mounts = [{"name": m.get("name"), "path": m.get("mountPath"), "sub_path": m.get("subPath"), "read_only": m.get("readOnly"), "line": ln(lm, *path, "volumeMounts", i)} for i, m in enumerate(c.get("volumeMounts") or []) if isinstance(m, dict)]
    return {"name": c.get("name"), "image": img, "image_repo": repo, "image_name": nm, "tag": tag, "digest": dig, "line": ln(lm, *path), "image_line": ln(lm, *path, "image"), "ports": ports, "env": env, "env_from": envf, "probes": probes,
            "mounts": mounts, "resources": c.get("resources") if isinstance(c.get("resources"), dict) else None, "resources_line": ln(lm, *path, "resources") if c.get("resources") else None,
            "command": c.get("command"), "args": c.get("args"), "security": c.get("securityContext") and {k: c["securityContext"].get(k) for k in ("runAsUser", "runAsNonRoot", "privileged", "readOnlyRootFilesystem") if k in c["securityContext"]}}


def k8s_object(doc, lm, file, line_of=lambda l: l):
    """one manifest document -> normalised dict (kind specific), or None when it is not a Kubernetes object"""
    o = doc
    if not isinstance(o, dict) or "kind" not in o or not isinstance(o.get("kind"), str):
        return None
    kind, md = o["kind"], o.get("metadata") if isinstance(o.get("metadata"), dict) else {}
    L = lambda *p: line_of(ln(lm, *p))
    r = {"file": file, "line": L(), "kind": kind, "api": o.get("apiVersion"), "name": md.get("name"), "namespace": md.get("namespace"), "labels": md.get("labels") or {}}
    if kind in WORKLOADS:
        sp = WORKLOADS[kind]
        pod = g(o, *sp) or {}
        r["replicas"], r["replicas_line"] = g(o, "spec", "replicas"), L("spec", "replicas") if g(o, "spec", "replicas") is not None else None
        r["pod_labels"] = g(o, *sp[:-1], "metadata", "labels") or {}
        r["selector"] = g(o, "spec", "selector", "matchLabels") or g(o, "spec", "selector") or {}
        cons = []
        for key in ("initContainers", "containers"):
            for i, c in enumerate(pod.get(key) or []):
                if isinstance(c, dict):
                    cc = container(c, lm, (*sp, key, i))
                    cc["init"] = key == "initContainers"
                    for sec in (cc["ports"], cc["env"], cc["env_from"], cc["probes"], cc["mounts"]):
                        for x in sec:
                            x["line"] = line_of(x["line"])
                    cc["line"], cc["image_line"] = line_of(cc["line"]), line_of(cc["image_line"])
                    cons.append(cc)
        r["containers"] = cons
        r["volumes"] = [{"name": v.get("name"), "type": next((k for k in v if k != "name"), None), "ref": (v.get("configMap") or v.get("secret") or v.get("persistentVolumeClaim") or v.get("projected") or {}).get("name") or (v.get("secret") or {}).get("secretName") or (v.get("persistentVolumeClaim") or {}).get("claimName"),
                         "items": [i.get("key") for i in (v.get("configMap") or v.get("secret") or {}).get("items", []) if isinstance(i, dict)] or None, "line": L(*sp, "volumes", i)} for i, v in enumerate(pod.get("volumes") or []) if isinstance(v, dict)]
        r["service_account"] = pod.get("serviceAccountName")
        r["strategy"] = g(o, "spec", "strategy", "type")
    elif kind == "Service":
        sp = o.get("spec") or {}
        r.update(type=sp.get("type", "ClusterIP"), selector=sp.get("selector") or {}, ports=[{"name": p.get("name"), "port": as_port(p.get("port")), "target": p.get("targetPort", p.get("port")), "node_port": p.get("nodePort"), "protocol": p.get("protocol", "TCP"), "line": L("spec", "ports", i)} for i, p in enumerate(sp.get("ports") or []) if isinstance(p, dict)])
    elif kind == "Route":
        sp = o.get("spec") or {}
        r.update(host=sp.get("host"), path=sp.get("path"), to={"kind": g(sp, "to", "kind"), "name": g(sp, "to", "name"), "line": L("spec", "to")}, target_port=g(sp, "port", "targetPort"), port_line=L("spec", "port"), tls=g(sp, "tls", "termination"))
    elif kind == "Ingress":
        rules = []
        for i, ru in enumerate(g(o, "spec", "rules", default=[])):
            for j, pa in enumerate(g(ru, "http", "paths", default=[])):
                b = pa.get("backend") or {}
                sv_ = b.get("service") or {"name": b.get("serviceName"), "port": {"number": b.get("servicePort")}}
                rules.append({"host": ru.get("host"), "path": pa.get("path"), "service": sv_.get("name"), "port": g(sv_, "port", "number") or g(sv_, "port", "name"), "line": L("spec", "rules", i, "http", "paths", j)})
        r["rules"] = rules
        r["tls"] = [t.get("secretName") for t in g(o, "spec", "tls", default=[]) if isinstance(t, dict)]
    elif kind in ("ConfigMap", "Secret"):
        keys = []
        for sec in ("data", "stringData", "binaryData"):
            for k, v in (o.get(sec) or {}).items():
                keys.append({"key": k, "line": L(sec, k), "section": sec, **({"fingerprint": fingerprint(v)} if kind == "Secret" else {"value": sv(k, v if isinstance(v, str) else str(v))[:160]})})
        r["keys"], r["type"] = keys, o.get("type")
    elif kind == "PersistentVolumeClaim":
        r["storage"] = g(o, "spec", "resources", "requests", "storage")
    elif kind == "HorizontalPodAutoscaler":
        r.update(target=g(o, "spec", "scaleTargetRef", "name"), min=g(o, "spec", "minReplicas"), max=g(o, "spec", "maxReplicas"))
    return r


def compose_services(doc, lm, file):
    out = []
    for name, s in (doc.get("services") or {}).items() if isinstance(doc.get("services"), dict) else []:
        if not isinstance(s, dict):
            continue
        L = lambda *p: ln(lm, "services", name, *p)
        ports = []
        for i, p in enumerate(s.get("ports") or []):
            if isinstance(p, dict):
                ports.append({"published": as_port(p.get("published")), "target": as_port(p.get("target")), "protocol": p.get("protocol", "tcp"), "line": L("ports", i)})
            else:
                parts = str(p).split("/")[0].split(":")
                ports.append({"published": as_port(parts[-2]) if len(parts) >= 2 else None, "target": as_port(parts[-1]), "protocol": (str(p).split("/") + ["tcp"])[1], "line": L("ports", i)})
        envs, e = [], s.get("environment")
        for i, x in enumerate(e if isinstance(e, list) else []):
            k, _, v = str(x).partition("=")
            envs.append({"name": k, "value": sv(k, v) if "=" in str(x) else None, "line": L("environment", i)})
        for k, v in (e.items() if isinstance(e, dict) else []):
            envs.append({"name": k, "value": sv(k, v if v is None or isinstance(v, str) else str(v)), "line": L("environment", k)})
        b = s.get("build")
        b = {"context": b, "dockerfile": None} if isinstance(b, str) else b if isinstance(b, dict) else None
        hc = s.get("healthcheck") if isinstance(s.get("healthcheck"), dict) else None
        dep = s.get("depends_on")
        repo, nm, tag, _ = split_image(s.get("image"))
        out.append({"file": file, "line": L(), "kind": "ComposeService", "name": name, "image": s.get("image"), "image_repo": repo, "image_name": nm, "tag": tag, "image_line": L("image"), "build": b and {**b, "line": L("build")}, "ports": ports,
                    "expose": [as_port(x) for x in s.get("expose") or []], "env": envs, "env_file": s.get("env_file"), "volumes": [{"spec": v if isinstance(v, str) else v.get("target") and f"{v.get('source')}:{v.get('target')}", "line": L("volumes", i)} for i, v in enumerate(s.get("volumes") or [])],
                    "depends_on": sorted(dep) if isinstance(dep, (list, dict)) else None, "healthcheck": hc and {"test": hc.get("test"), "interval": hc.get("interval"), "line": L("healthcheck")}, "replicas": g(s, "deploy", "replicas"), "replicas_line": L("deploy", "replicas") if g(s, "deploy", "replicas") is not None else None,
                    "resources": g(s, "deploy", "resources"), "secrets": s.get("secrets"), "command": s.get("command"), "user": s.get("user")})
    return out
