"""deploy_graph: images, ports (listen vs container vs service vs route), env (defined vs read), config/secret keys, mounts, probes, replicas/resources of a deployment directory (Dockerfiles, Helm charts rendered, k8s/OpenShift, compose, Tekton/GitHub, Terraform, Ansible) and CONFLICTS between files, each citing file:line for both sides."""
from __future__ import annotations
import re
from pathlib import Path
from .deploy_common import sv, sev, rel, read_files, as_port, g
from .masking import note_name
from .deploy_model import build, runtime, URL_PORT, ENV_PORT_NAME, VER_IN_FILE
from .masking import fingerprint

SEV = {"high": 3, "medium": 2, "low": 1}
ENV_RD = [r"getenv\(\s*[\"'](\w+)", r"environ(?:\.get)?\s*[\[(]\s*[\"'](\w+)", r"process\.env\.(\w+)", r"process\.env\[[\"'](\w+)", r"System\.getenv\(\s*\"(\w+)", r"GetEnvironmentVariable\(\s*\"(\w+)", r"os\.Getenv\(\s*\"(\w+)", r"env::var\(\s*\"(\w+)", r"\$\{([A-Z][A-Z0-9]*_[A-Z0-9_]+)(?::[^}]*)?\}", r"@Value\(\"\$\{(\w[\w.]*)"]
LISTEN = [r"server\.port\s*[=:]\s*(\d+)", r"\.listen\(\s*(?:process\.env\.PORT\s*\|\|\s*)?(\d{2,5})", r"\"listen\"\s*:\s*\"[^\"]*?:(\d+)\"", r"^\s*listen\s+(?:[\d.*]+:)?(\d{2,5})\b", r"--port[= ](\d{2,5})", r"ListenAndServe\(\s*\"[^\"]*:(\d+)\"", r"(?:URLS|urls)[\"']?\s*[=:]\s*[\"']?https?://[^:\s\"']*:(\d+)", r"\bPORT\s*[=:]\s*[\"']?(\d{2,5})"]
ROUTES = [r"@(?:Get|Post|Put|Delete|Request)Mapping\(\s*(?:value\s*=\s*)?\"([^\"]+)\"", r"\b(?:app|router|r|api)\.(?:get|post|put|delete|use|route)\(\s*['\"](/[^'\"]*)", r"\[(?:Route|HttpGet|HttpPost)\(\s*\"([^\"]+)\"", r"@\w+\.(?:route|get|post)\(\s*[\"'](/[^\"']*)", r"HandleFunc\(\s*\"(/[^\"]*)\"", r"\"(/(?:actuator|health|healthz|ready|readyz|livez|api)[\w/.-]*)\""]
CFGPATH = re.compile(r"[\"'=\s](/(?:etc|opt|app|config|conf|data|var|srv|usr/local)/[\w./-]+\.\w+)")
CODE_EXT = {".py", ".js", ".ts", ".java", ".kt", ".cs", ".go", ".rs", ".rb", ".php", ".sh", ".json", ".properties", ".conf", ".yml", ".yaml", ".toml", ".ini", ".env", ".cfg", ".xml", ".config", ".txt"}


def scan_artifacts(path, logicals):
    fl, notes, bad = read_files(path, CODE_EXT, {"dockerfile"})
    out = []
    for f, t in fl:
        rf = rel(f, path)
        low = rf.lower()
        cand = sorted((l for l in logicals if l and l.lower() in low), key=len, reverse=True)
        a = {"file": rf, "logical": cand[0] if cand else None, "env_reads": [], "listen": [], "routes": [], "config_paths": []}
        for key, rxs, fn in (("env_reads", ENV_RD, lambda m: {"name": next(x for x in m.groups() if x)}), ("listen", LISTEN, lambda m: {"port": int(m.group(1))}), ("routes", ROUTES, lambda m: {"path": m.group(1)})):
            for rx in rxs:
                for m in re.finditer(rx, t, re.M):
                    a[key].append({**fn(m), "line": t.count("\n", 0, m.start()) + 1})
        for m in CFGPATH.finditer(t):
            a["config_paths"].append({"path": m.group(1), "line": t.count("\n", 0, m.start()) + 1})
        if any(a[k] for k in ("env_reads", "listen", "routes", "config_paths")):
            out.append(a)
    return out, notes, bad


def norm(n):
    return re.sub(r"[^a-z0-9]", "", n.lower())


def similar(a, b):
    """env names that look like the same setting spelled differently (case/underscores, or one word swapped: KYC_DATABASE_URL / KYC_DB_URL)"""
    if a == b:
        return False
    if norm(a) == norm(b):
        return True
    ta, tb = {t for t in re.split(r"[_.-]+", a.upper()) if t}, {t for t in re.split(r"[_.-]+", b.upper()) if t}
    return len(ta & tb) >= 2 and len(ta ^ tb) <= 2 and a.upper().split("_")[-1] in (b.upper().split("_")[-1], "") or (len(ta & tb) >= 1 and len(ta ^ tb) == 2 and (a.upper().startswith(b.upper()) or b.upper().startswith(a.upper())))


class C:
    def __init__(self):
        self.items = []

    def add(self, typ, sev_, msg, sides, logical=None):
        if not any(it["type"] == typ and it["message"] == msg for it in self.items):
            self.items.append({"kind": "conflict", "id": f"C{len(self.items) + 1:03d}", "type": typ, "severity": sev_, "logical": logical, "message": msg, "sides": sides})


def S(file, line, what, value=None, key=None, val=False):
    """one side of a conflict. Names (keys, objects, env names, paths) are shown as is; only val=True entries (real values) pass through the shared masker."""
    d = {"file": file, "line": line, "what": what}
    if value is not None and not val:
        note_name(value, str(what).split(" ")[-1])      # a name (list) quoted in this conflict's free text: never masked
    if value is not None:
        d["value"] = sv(key or what, value) if val and isinstance(value, str) else value
    return d


def selected(svc, wls):
    sel = svc.get("selector") or {}
    if not sel:
        return []
    return [w for w in wls if all(w.get("pod_labels", {}).get(k) == v for k, v in sel.items()) and (not svc.get("namespace") or not w.get("namespace") or svc["namespace"] == w["namespace"])]


def container_ports(w):
    return {p["port"]: p for c in w["containers"] for p in c.get("ports", []) if p.get("port")}


def conflicts(M, arts):
    C_ = C()
    wls = [w for w in M.workloads if w["source"] != "compose"]
    names = lambda objs, kind: {(o["name"], o.get("namespace")) for o in objs if o["kind"] == kind}
    cms, secs = {(o["name"]): o for o in M.objects if o["kind"] == "ConfigMap"}, {(o["name"]): o for o in M.objects if o["kind"] == "Secret"}
    svcs = {s["name"]: s for s in M.services}
    # ---- service / route / ingress ----
    for s in M.services:
        ws = selected(s, wls)
        if s.get("selector") and not ws:
            C_.add("service_selector_no_match", "high", f"Service {s['name']} selects {s['selector']} but no workload pod template carries these labels", [S(s["file"], s["line"], "Service selector", str(s["selector"]))] + [S(w["file"], w["line"], f"{w['kind']} {w['name']} pod labels", str(w["pod_labels"])) for w in wls[:3]], s["name"])
        for w in ws:
            cp = container_ports(w)
            named = {p["name"]: p["port"] for p in cp.values() if p.get("name")}
            for sp in s["ports"]:
                t = sp["target"]
                tp = named.get(t) if isinstance(t, str) and not t.isdigit() else as_port(t)
                if cp and tp not in cp:
                    p0 = next(iter(cp.values()))
                    C_.add("service_target_port_mismatch", "high", f"Service {s['name']} targetPort {t} is not a container port of {w['kind']} {w['name']} (declares {sorted(cp)})", [S(s["file"], sp["line"], "Service targetPort", str(t)), S(w["file"], p0["line"], f"{w['name']} containerPort", ",".join(map(str, sorted(cp))))], w["logical"])
    for r in M.routes:
        sv_ = svcs.get(r["to"]["name"])
        if not sv_:
            C_.add("route_target_missing", "high", f"Route {r['name']} points to Service {r['to']['name']} which is not defined in the provided files (services: {sorted(svcs) or 'none'})", [S(r["file"], r["to"]["line"], "Route to", r["to"]["name"])], r["name"])
            continue
        tp = r["target_port"]
        ok = {sp["name"] for sp in sv_["ports"] if sp["name"]} | {str(sp["target"]) for sp in sv_["ports"]} | {str(sp["port"]) for sp in sv_["ports"]} if False else {str(sp["target"]) for sp in sv_["ports"]} | {sp["name"] for sp in sv_["ports"] if sp["name"]}
        if tp is not None and str(tp) not in ok:
            C_.add("route_port_mismatch", "high", f"Route {r['name']} targetPort {tp} matches no targetPort/name of Service {sv_['name']} ({sorted(ok)})", [S(r["file"], r["port_line"], "Route targetPort", str(tp)), S(sv_["file"], sv_["ports"][0]["line"] if sv_["ports"] else sv_["line"], "Service targetPort", ",".join(sorted(ok)))], r["name"])
    for ing in M.ingresses:
        for ru in ing["rules"]:
            sv_ = svcs.get(ru["service"])
            if not sv_:
                C_.add("ingress_backend_missing", "high", f"Ingress {ing['name']} backend Service {ru['service']} is not defined", [S(ing["file"], ru["line"], "Ingress backend", ru["service"])], ing["name"])
            elif ru["port"] is not None and str(ru["port"]) not in {str(p["port"]) for p in sv_["ports"]} | {p["name"] for p in sv_["ports"] if p["name"]}:
                C_.add("ingress_port_mismatch", "high", f"Ingress {ing['name']} backend port {ru['port']} is not a port of Service {sv_['name']}", [S(ing["file"], ru["line"], "Ingress port", str(ru["port"])), S(sv_["file"], sv_["line"], "Service ports", ",".join(str(p["port"]) for p in sv_["ports"]))], ing["name"])
    # ---- references to ConfigMaps / Secrets ----
    for w in wls:
        ns = w.get("namespace")
        refs = []
        for c in w["containers"]:
            for e in c["env"]:
                f_ = e.get("from")
                if f_ and f_["kind"] in ("secret", "configmap"):
                    refs.append((f_["kind"], f_["name"], f_.get("key"), e["line"], f"env {e['name']}", e["name"], f_.get("optional")))
            refs += [(e["kind"], e["name"], None, e["line"], "envFrom", None, e.get("optional")) for e in c["env_from"]]
        refs += [({"configMap": "configmap", "secret": "secret"}[v["type"]], v["ref"], None, v["line"], f"volume {v['name']}", None, None) for v in w["volumes"] if v["type"] in ("configMap", "secret") and v["ref"]]
        for kind, name, key, line, what, envname, opt in refs:
            tbl = secs if kind == "secret" else cms
            obj = tbl.get(name)
            if not obj:
                if not opt:
                    C_.add("missing_object", "medium", f"{w['kind']} {w['name']} references {kind} {name} ({what}) which is not defined in the provided files (may be created elsewhere)", [S(w["file"], line, what, name)], w["logical"])
            else:
                if key and key not in {k["key"] for k in obj["keys"]}:
                    C_.add("secret_key_mismatch" if kind == "secret" else "configmap_key_mismatch", "high", f"{w['kind']} {w['name']} reads key {key} of {kind} {name} but it defines {[k['key'] for k in obj['keys']]}", [S(w["file"], line, what, key), S(obj["file"], obj["keys"][0]["line"] if obj["keys"] else obj["line"], f"{obj['kind']} {name} keys", ",".join(k["key"] for k in obj["keys"]))], w["logical"])
                if ns and obj.get("namespace") and ns != obj["namespace"]:
                    C_.add("namespace_mismatch", "high", f"{w['kind']} {w['name']} (ns {ns}) references {kind} {name} defined in ns {obj['namespace']}", [S(w["file"], line, what, name), S(obj["file"], obj["line"], f"{obj['kind']} namespace", obj["namespace"])], w["logical"])
    # ---- per logical groups ----
    L = sorted({w.get("logical") for w in M.workloads if w.get("logical")} | {d["logical"] for d in M.dockerfiles})
    for lg in L:
        ws, dfs = [w for w in M.workloads if w.get("logical") == lg], [d for d in M.dockerfiles if d["logical"] == lg]
        # ports
        facts = []
        for d in dfs:
            if d["summary"]["expose"]:
                facts.append(("Dockerfile EXPOSE", {p["port"] for p in d["summary"]["expose"]}, d["file"], d["summary"]["expose"][0]["line"]))
            for k, e in d["summary"]["env"].items():
                if ENV_PORT_NAME.search(k) and as_port(e["value"]):
                    facts.append((f"Dockerfile ENV {k}", {as_port(e["value"])}, d["file"], e["line"]))
        for w in ws:
            if w["source"] == "compose":
                tp = {p["target"] for p in w["ports"] if p["target"]}
                if tp:
                    facts.append(("compose ports target", tp, w["file"], w["ports"][0]["line"]))
                for e in w["env"]:
                    v = e["value"] if isinstance(e["value"], str) else ""
                    pt = {int(x) for x in URL_PORT.findall(v)} if re.search(r"(?i)url|listen|addr", e["name"]) else ({as_port(v)} if ENV_PORT_NAME.search(e["name"]) and as_port(v) else set())
                    if pt:
                        facts.append((f"compose env {e['name']}", pt, w["file"], e["line"]))
            else:
                cp = container_ports(w)
                if cp:
                    facts.append((f"{'Helm-rendered ' if w['source'] == 'helm' else ''}{w['kind']} {w['name']} containerPort", set(cp), w["file"], next(iter(cp.values()))["line"]))
        for a in M.ansible:
            if a["logical"] == lg:
                facts.append((f"Ansible var {a['var']}", {a["port"]}, a["file"], a["line"]))
        for a in arts:
            if a["logical"] == lg and a["listen"]:
                facts.append(("service artifact listen", {x["port"] for x in a["listen"]}, a["file"], a["listen"][0]["line"]))
        bad = [(x, y) for i, x in enumerate(facts) for y in facts[i + 1:] if not (x[1] <= y[1] or y[1] <= x[1])]
        if bad:
            C_.add("port_mismatch", "high", f"{lg}: listen/container ports disagree across files: " + "; ".join(f"{f[0]}={sorted(f[1])}" for f in facts), [S(f[2], f[3], f[0], ",".join(map(str, sorted(f[1])))) for f in facts][:8], lg)
        # replicas
        reps = [(w["file"], w["replicas_line"], f"{w['kind']} {w['name']} ({w['source']}) replicas", w["replicas"]) for w in ws if w.get("replicas") is not None and w["replicas_line"]]
        if len({r[3] for r in reps}) > 1:
            C_.add("replica_mismatch", "low", f"{lg}: replicas differ across files: " + ", ".join(f"{r[2].split(' (')[1].split(')')[0]}={r[3]}" for r in reps), [S(r[0], r[1], r[2], str(r[3])) for r in reps], lg)
        # env values / names
        envs = {}
        for d in dfs:
            for k, e in d["summary"]["env"].items():
                envs.setdefault(k, []).append((d["file"], e["line"], "Dockerfile ENV", e["value"]))
        for w in ws:
            for c in w["containers"]:
                for e in c["env"]:
                    envs.setdefault(e["name"], []).append((w["file"], e["line"], f"{w['source']} {w['kind']} {w['name']} env", e["value"] if e.get("value") is not None else f"<from {e['from']['kind']} {e['from'].get('name')}.{e['from'].get('key')}>" if e.get("from") else None))
        for k, occ in envs.items():
            vals = {o[3] for o in occ if isinstance(o[3], str) and not o[3].startswith("<from") and "${" not in o[3] and "****" not in o[3]}
            if len(vals) > 1:
                C_.add("env_value_mismatch", "medium", f"{lg}: env {k} has different values across files", [S(o[0], o[1], f"{o[2]} {k}", o[3], k, True) for o in occ if isinstance(o[3], str)][:6], lg)
        defined = {}
        for k, occ in envs.items():
            defined.setdefault(k, occ[0])
        for w in ws:
            for c in w["containers"]:
                for ef in c["env_from"]:
                    o = (cms if ef["kind"] == "configmap" else secs).get(ef["name"])
                    for kk in (o["keys"] if o else []):
                        defined.setdefault(kk["key"], (o["file"], kk["line"], f"{ef['kind']} {ef['name']} key", None))
        dk = list(defined)
        for i, a in enumerate(dk):
            for b in dk[i + 1:]:
                if similar(a, b) and {defined[a][2], defined[b][2]} and defined[a][0:2] != defined[b][0:2]:
                    C_.add("env_name_mismatch", "medium", f"{lg}: similar but different env names {a} vs {b} (one may be read by the application, the other defined)", [S(defined[a][0], defined[a][1], defined[a][2], a), S(defined[b][0], defined[b][1], defined[b][2], b)], lg)
        reads = [(a, r) for a in arts if a["logical"] == lg for r in a["env_reads"]]
        for a, r in reads:
            if r["name"] not in defined and not any(r["name"].upper() == d.upper() for d in defined) and "." not in r["name"]:
                near = [d for d in dk if similar(r["name"], d)]
                C_.add("env_read_not_defined", "high" if near else "medium", f"{lg}: the service reads env {r['name']} but no deployment file defines it" + (f" (similar defined: {near[:3]})" if near else ""), [S(a["file"], r["line"], "service reads env", r["name"])] + ([S(defined[near[0]][0], defined[near[0]][1], defined[near[0]][2], near[0])] if near else []), lg)
        if reads:
            rd = {r["name"] for _, r in reads}
            for k, o in defined.items():
                if k not in rd and o[2] and not o[2].endswith("key") and not k.startswith(("JAVA", "PATH", "ASPNETCORE", "SPRING")):
                    C_.add("env_defined_not_read", "low", f"{lg}: env {k} is defined for the deployment but the service artifacts never read it", [S(o[0], o[1], o[2], k)], lg)
        # config paths vs mounts
        for w in ws:
            for c in w["containers"]:
                mpaths = [(m["path"], m["line"], m["name"]) for m in c["mounts"] if m.get("path")]
                baked = [(cp["dest"], d["file"], cp["line"]) for d in dfs for cp in d["summary"]["copies"]]
                for e in c["env"]:
                    v = e.get("value")
                    if isinstance(v, str) and v.startswith("/") and re.search(r"(?i)(config|conf|file|path|properties|settings)", e["name"]):
                        under = [m for m in mpaths if v == m[0] or v.startswith(m[0].rstrip("/") + "/")]
                        bk = [b for b in baked if v == b[0] or v.startswith(b[0].rstrip("/") + "/")]
                        if not under and not bk or (mpaths and not under and not bk):
                            sides = [S(w["file"], e["line"], f"{w['name']} env {e['name']}", v, e["name"])]
                            sides += [S(w["file"], m[1], f"{w['name']} volumeMount {m[2]}", m[0]) for m in mpaths[:2]]
                            sides += [S(b[1], b[2], "Dockerfile COPY dest", b[0]) for b in baked if str(Path(b[0]).name) == Path(v).name][:2]
                            C_.add("config_path_mount_mismatch", "high" if mpaths or baked else "medium", f"{lg}: {e['name']}={v} is not under any volumeMount of container {c['name']}" + (f" (mounts {[m[0] for m in mpaths]})" if mpaths else " (no volumeMounts, and the path is not baked into the image by a Dockerfile COPY)"), sides, lg)
                        elif under:
                            m = under[0]
                            vol = next((x for x in w["volumes"] if x["name"] == m[2]), None)
                            cm = cms.get(vol["ref"]) if vol and vol["type"] == "configMap" else None
                            if cm and Path(v).name not in {k["key"] for k in cm["keys"]} and v != m[0]:
                                C_.add("mounted_file_not_in_configmap", "high", f"{lg}: {e['name']} expects file {Path(v).name} under {m[0]} but ConfigMap {cm['name']} only has keys {[k['key'] for k in cm['keys']]}", [S(w["file"], e["line"], f"env {e['name']}", v, e["name"]), S(cm["file"], cm["keys"][0]["line"] if cm["keys"] else cm["line"], f"ConfigMap {cm['name']} keys", ",".join(k["key"] for k in cm["keys"]))], lg)
                for a in arts:
                    if a["logical"] == lg:
                        for cpth in a["config_paths"]:
                            if mpaths and not any(cpth["path"].startswith(m[0].rstrip("/") + "/") for m in mpaths) and not any(cpth["path"].startswith(b[0].rstrip("/")) or cpth["path"] == b[0] for b in baked):
                                C_.add("config_path_mount_mismatch", "medium", f"{lg}: the service reads {cpth['path']} which is outside the volumeMounts {[m[0] for m in mpaths]}", [S(a["file"], cpth["line"], "service config path", cpth["path"]), S(w["file"], mpaths[0][1], "volumeMount", mpaths[0][0])], lg)
                # probes
                cp = container_ports(w)
                for pr in c["probes"]:
                    pp = pr.get("port")
                    pn = {p["name"]: p["port"] for p in cp.values() if p.get("name")}
                    pv = pn.get(pp) if isinstance(pp, str) and not str(pp).isdigit() else as_port(pp)
                    if cp and pv and pv not in cp:
                        C_.add("probe_port_mismatch", "high", f"{lg}: {pr['type']} probes port {pp} but the container declares {sorted(cp)}", [S(w["file"], pr["line"], pr["type"], str(pp)), S(w["file"], next(iter(cp.values()))["line"], "containerPort", ",".join(map(str, sorted(cp))))], lg)
                    known = {r["path"] for a in arts if a["logical"] == lg for r in a["routes"]}
                    if pr.get("path") and known and not any(pr["path"] == k or pr["path"].startswith(k.rstrip("/") + "/") or k.endswith("*") for k in known):
                        a0 = next(a for a in arts if a["logical"] == lg and a["routes"])
                        C_.add("probe_path_unknown", "high", f"{lg}: {pr['type']} path {pr['path']} is not a route the service defines (routes: {sorted(known)[:6]})", [S(w["file"], pr["line"], pr["type"], pr["path"]), S(a0["file"], a0["routes"][0]["line"], "service route", a0["routes"][0]["path"])], lg)
                    for d in dfs:
                        hc = d["summary"]["healthcheck"]
                        if hc and hc.get("probe_path") and pr.get("path") and hc["probe_path"] != pr["path"]:
                            C_.add("healthcheck_probe_mismatch", "medium", f"{lg}: Dockerfile HEALTHCHECK uses {hc['probe_path']} but the {pr['type']} uses {pr['path']}", [S(d["file"], hc["line"], "HEALTHCHECK", hc["probe_path"]), S(w["file"], pr["line"], pr["type"], pr["path"])], lg)
                # user
                for d in dfs:
                    u, sc = d["summary"]["user"], c.get("security") or {}
                    if u and sc.get("runAsUser") is not None and u["value"].isdigit() and int(u["value"]) != int(sc["runAsUser"]):
                        C_.add("user_mismatch", "medium", f"{lg}: Dockerfile USER {u['value']} but runAsUser {sc['runAsUser']}", [S(d["file"], u["line"], "USER", u["value"]), S(w["file"], c["line"], "securityContext.runAsUser", str(sc["runAsUser"]))], lg)
        # compose depends_on
        for w in ws:
            for dep in (w.get("depends_on") or []):
                if dep not in {x["name"] for x in M.workloads if x["source"] == "compose" and x["file"] == w["file"]}:
                    C_.add("compose_depends_missing", "medium", f"compose service {w['name']} depends_on {dep} which is not defined", [S(w["file"], w["line"], "depends_on", dep)], lg)
    # ---- images ----
    byname = {}
    for im in M.images:
        if not im["unresolved"] and im["role"] != "base":
            byname.setdefault(im["name"], []).append(im)
    for d in M.dockerfiles:
        for cp in d["summary"]["copies"]:
            for src in cp["sources"]:
                m = VER_IN_FILE.match(Path(src).name)
                if m and norm(m.group("stem")) in (norm(d["logical"]), norm(d["logical"]) + "svc", norm(d["logical"]) + "api"):
                    byname.setdefault(d["logical"], []).append({"tag": m.group("ver"), "file": d["file"], "line": cp["line"], "source": f"Dockerfile COPY {Path(src).name}", "image": src, "repo": None})
    for nm, ims in byname.items():
        tags = {i["tag"] for i in ims if i["tag"]}
        if len(tags) > 1:
            C_.add("image_tag_mismatch", "high", f"image {nm}: different versions across files: " + ", ".join(f"{t}" for t in sorted(tags)), [S(i["file"], i["line"], f"{i['source']} image", i["image"]) for i in ims if i["tag"]][:8], nm)
        regs = {i["repo"] for i in ims if i.get("repo")}
        if len(regs) > 1:
            C_.add("image_registry_mismatch", "medium", f"image {nm}: different repositories/registries across files: {sorted(regs)}", [S(i["file"], i["line"], f"{i['source']} image", i["image"]) for i in ims if i.get("repo")][:6], nm)
    # ---- toolchain ----
    for t in M.toolchain:
        if t["source"] == "dockerfile":
            continue
        peers = [d for d in M.toolchain if d["source"] == "dockerfile" and d["family"] == t["family"] and (t["logical"] is None or d["logical"] == t["logical"])]
        majors = {p["major"] for p in peers}
        if peers and t["major"] not in majors and len(majors) == 1:
            p = peers[0]
            C_.add("toolchain_version_mismatch", "medium", f"{t['family']} {t['major']} used by {t['source']} ({t['text']}) but the Dockerfile runtime image is {p['text']}", [S(t["file"], t["line"], t["source"], t["text"]), S(p["file"], p["line"], "Dockerfile FROM", p["text"])], t["logical"])
    # ---- terraform ingress ----
    allp = {p for w in M.workloads for p in (container_ports(w) if w["source"] != "compose" else {x["target"] for x in w["ports"] if x["target"]})} | {p["port"] for s in M.services for p in s["ports"] if p["port"]} | {x["port"] for d in M.dockerfiles for x in d["summary"]["expose"]} | {a["port"] for a in M.ansible}
    for tp in M.tf_ports:
        if allp and tp["port"] not in allp:
            C_.add("infra_port_unmatched", "medium", f"{tp['resource']} opens port {tp['port']} but no container, service or Dockerfile port matches", [S(tp["file"], tp["line"], tp["resource"], str(tp["port"]))])
    return C_.items


def nodes(M, arts):
    out = []
    for lg in sorted({w.get("logical") for w in M.workloads if w.get("logical")} | {d["logical"] for d in M.dockerfiles}):
        ws, dfs = [w for w in M.workloads if w.get("logical") == lg], [d for d in M.dockerfiles if d["logical"] == lg]
        n = {"kind": "node", "logical": lg, "images": [{"image": i["image"], "source": i["source"], "file": i["file"], "line": i["line"]} for i in M.images if i["logical"] == lg and i["role"] != "base"][:8],
             "ports": {"container": sorted({p for w in ws if w["source"] != "compose" for p in container_ports(w)}), "dockerfile_expose": sorted({x["port"] for d in dfs for x in d["summary"]["expose"]}), "compose_published_to_target": [f"{p['published']}:{p['target']}" for w in ws if w["source"] == "compose" for p in w["ports"]],
                       "service": [f"{s['name']}:{p['port']}->{p['target']}" for s in M.services for w in selected(s, ws) for p in s["ports"]][:6], "route": [f"{r['name']}->{r['to']['name']}:{r['target_port']}" for r in M.routes if any(r["to"]["name"] == s["name"] and selected(s, ws) for s in M.services)], "artifact_listen": sorted({x["port"] for a in arts if a["logical"] == lg for x in a["listen"]})},
             "env_defined": sorted({e["name"] for w in ws for c in w["containers"] for e in c["env"]} | {k for d in dfs for k in d["summary"]["env"]}), "env_read": sorted({r["name"] for a in arts if a["logical"] == lg for r in a["env_reads"]}),
             "config_keys_referenced": sorted({f"{e['from']['name']}.{e['from']['key']}" for w in ws for c in w["containers"] for e in c["env"] if e.get("from") and e["from"].get("key")} | {f"{e['kind']}:{e['name']}" for w in ws for c in w["containers"] for e in c["env_from"]}),
             "mounts": [{"path": m["path"], "volume": m["name"], "file": w["file"], "line": m["line"]} for w in ws for c in w["containers"] for m in c["mounts"]],
             "probes": [{"type": p["type"], "path": p.get("path"), "port": p.get("port"), "file": w["file"], "line": p["line"]} for w in ws for c in w["containers"] for p in c["probes"]],
             "replicas": {f"{w['source']}:{w['name']}": w.get("replicas") for w in ws if w.get("replicas") is not None}, "resources": {w["name"]: c["resources"] for w in ws for c in w["containers"] if c.get("resources")} or None,
             "dockerfile": [d["file"] for d in dfs] or None, "workloads": [f"{w['source']}:{w['kind']} {w['name']} ({w['file']}:{w['line']})" for w in ws]}
        out.append({k: v for k, v in n.items() if v not in (None, [], {})})
    return out


def deploy_graph(path, artifacts="", show="all", min_severity="low", reveal=False):
    """Deployment graph + CONFLICTS for a directory of deployment files (Dockerfiles, Helm charts [rendered], Kubernetes/OpenShift manifests, docker-compose, Tekton/GitHub Actions, Terraform, Ansible) and optionally a directory of service artifacts (artifacts=<dir>: source/config files read for listen ports, env vars read, routes, config paths). Per logical service (grouped by image name / Dockerfile name): images, ports by role (container vs Dockerfile EXPOSE vs compose published:target vs Service vs Route vs service listen), env names defined vs read, ConfigMap/Secret keys referenced vs defined, mounts, probes, replicas, resources. CONFLICTS (each with file:line for every side, values via the shared masker, names never masked): port_mismatch, service_target_port_mismatch, route_port_mismatch, route_target_missing, ingress_*, service_selector_no_match, secret_key_mismatch / configmap_key_mismatch, missing_object, namespace_mismatch, image_tag_mismatch, image_registry_mismatch, env_value_mismatch, env_name_mismatch, env_read_not_defined, env_defined_not_read, config_path_mount_mismatch, mounted_file_not_in_configmap, probe_port_mismatch, probe_path_unknown, healthcheck_probe_mismatch, user_mismatch, replica_mismatch, toolchain_version_mismatch, compose_depends_missing, infra_port_unmatched. show=conflicts|graph|all; min_severity=low|medium|high. Heuristic: a conflict is a lead to check, not proof (missing_object may be created outside the provided files)."""
    M = build(path)
    arts, notes, bad = [], [], []
    if artifacts:
        arts, notes, bad = scan_artifacts(artifacts, sorted({w.get("logical") for w in M.workloads if w.get("logical")} | {d["logical"] for d in M.dockerfiles}))
    cf = [c for c in conflicts(M, arts) if SEV[c["severity"]] >= SEV.get(min_severity, 1)]
    cf.sort(key=lambda c: (-SEV[c["severity"]], c["id"]))
    nd = nodes(M, arts)
    items = (cf if show in ("all", "conflicts") else []) + (nd if show in ("all", "graph") else [])
    by = {}
    for c in cf:
        by[c["type"]] = by.get(c["type"], 0) + 1
    reasons = list(M.reasons) + list(notes) + [f"not readable as text: {x}" for x in M.skipped + bad][:5]
    data = {"counts": {"files_read": M.files, "workloads": len(M.workloads), "services": len(M.services), "routes": len(M.routes), "dockerfiles": len(M.dockerfiles), "logical_services": len(nd), "conflicts": len(cf), "conflict_types": by, "artifact_files": len(arts)},
            "note": "conflicts are leads with file:line on both sides; missing_object may be created outside the provided files"}
    return sev("deploy_graph", path, {"artifacts": artifacts, "show": show, "min_severity": min_severity, "reveal": reveal}, f"{len(nd)} logical service(s), {len(cf)} conflict(s) ({', '.join(f'{v} {k}' for k, v in sorted(by.items()))})", items, reasons, data, unknown=[])
