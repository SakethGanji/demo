"""ci_read: structured reader for CI/CD and deployment files: GitHub Actions, Tekton, GitLab CI, Jenkinsfile (declarative, best effort), Ansible (playbooks, roles, inventory, templates), docker-compose, Kubernetes/OpenShift manifests (multi-document)."""
from __future__ import annotations
import re
from pathlib import Path
from .deploy_common import load_docs, ln, g, sv, sev, read_files, rel, mask_text
from .deploy_k8s import k8s_object, compose_services, split_image

TASK_KW = {"name", "when", "register", "loop", "with_items", "with_dict", "notify", "tags", "become", "become_user", "vars", "environment", "delegate_to", "ignore_errors", "changed_when", "failed_when", "block", "rescue", "always", "until", "retries", "delay", "no_log", "args", "listen", "run_once", "loop_control", "check_mode", "any_errors_fatal", "async", "poll", "connection", "remote_user", "diff", "throttle", "timeout", "module_defaults", "collections"}
GL_RESERVED = {"stages", "variables", "include", "default", "workflow", "image", "services", "cache", "before_script", "after_script", "pages", "spec"}
CI_EXT = {".yml", ".yaml", ".j2", ".ini", ".cfg", ".groovy"}
CI_NAMES = {"jenkinsfile", "inventory", "hosts"}
SECRETISH = re.compile(r"(?i)pass|secret|token|key|cred|auth")


def _env_names(d):
    return sorted(d) if isinstance(d, dict) else []


def _imgs(*vals):
    return [v for v in vals if isinstance(v, str) and v]


def github(doc, lm, f):
    on = doc.get("on", doc.get("True"))
    trig = sorted(on) if isinstance(on, dict) else on if isinstance(on, list) else [on] if on else []
    jobs = []
    for jid, j in (doc.get("jobs") or {}).items():
        if not isinstance(j, dict):
            continue
        steps = []
        for i, s in enumerate(j.get("steps") or []):
            if isinstance(s, dict):
                steps.append({"line": ln(lm, "jobs", jid, "steps", i), "name": s.get("name"), "uses": s.get("uses"), "run": mask_text(s["run"])[:300] if isinstance(s.get("run"), str) else None, "with": {k: sv(k, v) if isinstance(v, str) else v for k, v in (s.get("with") or {}).items()} or None, "env": _env_names(s.get("env")) or None, "if": s.get("if")})
        jobs.append({"id": jid, "line": ln(lm, "jobs", jid), "runs_on": j.get("runs-on"), "needs": j.get("needs"), "container": g(j, "container", "image") or (j.get("container") if isinstance(j.get("container"), str) else None), "services": {k: v.get("image") for k, v in (j.get("services") or {}).items() if isinstance(v, dict)} or None,
                     "env": {k: sv(k, v) if isinstance(v, str) else v for k, v in (j.get("env") or {}).items()} or None, "permissions": j.get("permissions"), "environment": j.get("environment"), "uses": j.get("uses"), "steps": steps})
    return {"format": "github_actions", "name": doc.get("name"), "triggers": trig, "env": _env_names(doc.get("env")), "jobs": jobs}


def tekton(doc, lm, f):
    sp, kind = doc.get("spec") or {}, doc.get("kind")
    r = {"format": "tekton", "kind": kind, "name": g(doc, "metadata", "name"), "params": [{"name": p.get("name"), "type": p.get("type"), "default": sv(p.get("name"), p.get("default")) if isinstance(p.get("default"), str) else p.get("default"), "value": sv(p.get("name"), p.get("value")) if isinstance(p.get("value"), str) else p.get("value"), "line": ln(lm, "spec", "params", i)} for i, p in enumerate(sp.get("params") or []) if isinstance(p, dict)],
         "workspaces": [w.get("name") for w in sp.get("workspaces") or [] if isinstance(w, dict)]}
    if kind in ("Task", "ClusterTask"):
        r["steps"] = [{"name": s.get("name"), "image": s.get("image"), "script": mask_text(s["script"])[:300] if s.get("script") else None, "command": s.get("command"), "args": s.get("args"), "env": [e.get("name") for e in s.get("env") or [] if isinstance(e, dict)] or None, "line": ln(lm, "spec", "steps", i)} for i, s in enumerate(sp.get("steps") or []) if isinstance(s, dict)]
        r["results"] = [x.get("name") for x in sp.get("results") or [] if isinstance(x, dict)]
    if kind == "Pipeline":
        r["tasks"] = [{"name": t.get("name"), "task_ref": g(t, "taskRef", "name"), "run_after": t.get("runAfter"), "params": {p.get("name"): sv(p.get("name"), p.get("value")) if isinstance(p.get("value"), str) else p.get("value") for p in t.get("params") or [] if isinstance(p, dict)}, "workspaces": [w.get("workspace") for w in t.get("workspaces") or [] if isinstance(w, dict)], "when": t.get("when"), "line": ln(lm, "spec", "tasks", i)} for i, t in enumerate(sp.get("tasks") or []) if isinstance(t, dict)]
        r["finally"] = [t.get("name") for t in sp.get("finally") or [] if isinstance(t, dict)]
    if kind in ("PipelineRun", "TaskRun"):
        r["ref"] = g(sp, "pipelineRef", "name") or g(sp, "taskRef", "name")
        r["service_account"] = sp.get("serviceAccountName") or g(sp, "taskRunTemplate", "serviceAccountName")
    imgs = [s["image"] for s in r.get("steps", []) if s.get("image")]
    for t in r.get("tasks", []):
        imgs += [v for k, v in t["params"].items() if isinstance(v, str) and re.search(r"(?i)image", k) and re.match(r"^[\w.:/-]+$", v)]
    r["images"] = imgs
    return r


def gitlab(doc, lm, f):
    jobs = []
    for k, j in doc.items():
        if k in GL_RESERVED or k.startswith(".") and not isinstance(j, dict) or not isinstance(j, dict) or not ({"script", "trigger", "extends", "stage"} & set(j)):
            continue
        sc = j.get("script")
        jobs.append({"job": k, "line": ln(lm, k), "stage": j.get("stage"), "image": g(j, "image", "name") or j.get("image"), "services": j.get("services"), "needs": j.get("needs"), "extends": j.get("extends"), "script": [mask_text(str(x))[:200] for x in (sc if isinstance(sc, list) else [sc] if sc else [])][:12],
                     "variables": _env_names(j.get("variables")) or None, "environment": g(j, "environment", "name") or j.get("environment"), "rules": [r.get("if") or r.get("changes") for r in j.get("rules") or [] if isinstance(r, dict)] or None, "only": j.get("only"), "when": j.get("when"), "trigger": j.get("trigger"), "template": k.startswith(".")})
    return {"format": "gitlab_ci", "stages": doc.get("stages"), "image": g(doc, "image", "name") or doc.get("image"), "variables": {k: sv(k, v) if isinstance(v, str) else v for k, v in (doc.get("variables") or {}).items() if not isinstance(v, dict)}, "include": doc.get("include"), "jobs": jobs}


def jenkins(text, f):
    """declarative pipelines by regex over blanked comments; Groovy is not evaluated"""
    t = re.sub(r"/\*.*?\*/|//[^\n]*", lambda m: re.sub(r"[^\n]", " ", m.group()), text, flags=re.S)
    L = lambda o: t.count("\n", 0, o) + 1
    r = {"format": "jenkinsfile", "declarative": bool(re.search(r"\bpipeline\s*\{", t)), "agent": None, "environment": [], "stages": [], "credentials": [], "parameters": [], "tools": []}
    m = re.search(r"\bagent\s*(any|none|\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\})", t)
    r["agent"] = re.sub(r"\s+", " ", m.group(1))[:120] if m else None
    em = re.search(r"\benvironment\s*\{([^{}]*)\}", t)
    if em:
        for mm in re.finditer(r"^\s*(\w+)\s*=\s*(.+)$", em.group(1), re.M):
            v = mm.group(2).strip()
            r["environment"].append({"name": mm.group(1), "value": sv(mm.group(1), v.strip("'\"")) if not v.startswith("credentials(") else v, "line": L(em.start(1) + mm.start())})
    r["credentials"] = [{"id": m.group(1) or m.group(2), "line": L(m.start())} for m in re.finditer(r"credentials\(\s*['\"]([^'\"]+)['\"]\s*\)|credentialsId\s*:\s*['\"]([^'\"]+)['\"]", t)]
    r["parameters"] = [{"type": m.group(1), "name": m.group(2), "line": L(m.start())} for m in re.finditer(r"\b(string|booleanParam|choice|text|password)\s*\(\s*name\s*:\s*['\"]([^'\"]+)['\"]", t)]
    r["tools"] = [{"tool": m.group(1), "value": m.group(2), "line": L(m.start())} for tm in re.finditer(r"\btools\s*\{([^{}]*)\}", t) for m in re.finditer(r"(\w+)\s+['\"]([^'\"]+)['\"]", tm.group(1))]
    stages = list(re.finditer(r"\bstage\s*\(\s*['\"]([^'\"]+)['\"]\s*\)", t))
    for i, sm in enumerate(stages):
        body = t[sm.end(): stages[i + 1].start() if i + 1 < len(stages) else len(t)]
        steps = [{"step": s.group(1), "arg": mask_text(s.group(2).strip())[:200], "line": L(sm.end() + s.start())} for s in re.finditer(r"\b(sh|bat|echo|powershell|pwsh|input|build|git|checkout|archiveArtifacts|junit|docker\.build|docker\.image|withCredentials|deploy)\b\s*\(?\s*(?:script\s*:\s*)?(?:'''|\"\"\"|'|\")(.{0,300}?)(?:'''|\"\"\"|'|\")", body, re.S)]
        r["stages"].append({"name": sm.group(1), "line": L(sm.start()), "steps": steps, "when": bool(re.search(r"\bwhen\s*\{", body)), "parallel": bool(re.search(r"\bparallel\s*\{", body)), "agent_in_stage": bool(re.search(r"\bagent\b", body[:200]))})
    r["scripted"] = bool(re.search(r"^\s*node\s*(\(|\{)", t, re.M)) and not r["declarative"]
    return r


def _ansible_tasks(lst, lm, base, vars_used):
    out = []
    for i, t in enumerate(lst if isinstance(lst, list) else []):
        if not isinstance(t, dict):
            continue
        mod = next((k for k in t if k not in TASK_KW), None)
        raw = t.get(mod) if mod else None
        txt = repr(t)
        vars_used.update(re.findall(r"\{\{\s*([A-Za-z_]\w*)", txt))
        if "block" in t:
            out.append({"line": ln(lm, *base, i), "name": t.get("name"), "module": "block", "tasks": _ansible_tasks(t["block"], lm, (*base, i, "block"), vars_used)})
            continue
        args = {k: sv(k, v) if isinstance(v, str) else v for k, v in raw.items()} if isinstance(raw, dict) else mask_text(str(raw))[:200] if raw is not None else None
        out.append({"line": ln(lm, *base, i), "name": t.get("name"), "module": mod, "args": args, "when": t.get("when"), "loop": t.get("loop") or t.get("with_items"), "notify": t.get("notify"), "register": t.get("register"), "tags": t.get("tags"), "become": t.get("become")})
    return out


def ansible_yaml(doc, lm, f, role):
    used = set()
    if isinstance(doc, list) and doc and all(isinstance(p, dict) and ("hosts" in p or "import_playbook" in p) for p in doc):
        plays = []
        for i, p in enumerate(doc):
            v = p.get("vars") or {}
            sec = {k: [x for x in p.get(k) or []] for k in ("pre_tasks", "tasks", "post_tasks", "handlers")}
            pu = set()
            tasks = {k: _ansible_tasks(v_, lm, (i, k), pu) for k, v_ in sec.items() if v_}
            plays.append({"line": ln(lm, i), "name": p.get("name"), "hosts": p.get("hosts"), "become": p.get("become"), "import_playbook": p.get("import_playbook"), "vars": {k: sv(k, x) if isinstance(x, str) else x for k, x in v.items()}, "vars_files": p.get("vars_files"), "roles": [r if isinstance(r, str) else r.get("role") or r.get("name") for r in p.get("roles") or []],
                          "tasks": tasks, "vars_used": sorted(pu), "vars_undefined_in_play": sorted(x for x in pu if x not in v and not x.startswith(("ansible_", "hostvars", "inventory", "item", "groups", "lookup")) and x not in {r.get("register") for sec_ in tasks.values() for r in sec_})})
        return {"format": "ansible_playbook", "plays": plays}
    if isinstance(doc, list) and doc and all(isinstance(t, dict) for t in doc) and ("/tasks/" in f or "/handlers/" in f or any(("name" in t or "block" in t) and next((k for k in t if k not in TASK_KW), None) for t in doc)):
        return {"format": "ansible_tasks", "role": role, "tasks": _ansible_tasks(doc, lm, (), used), "vars_used": sorted(used)}
    if isinstance(doc, dict) and re.search(r"/(defaults|vars|group_vars|host_vars)/|/(defaults|vars)\.ya?ml$", "/" + f):
        return {"format": "ansible_vars", "role": role, "vars": {k: {"line": ln(lm, k), "value": sv(k, v) if isinstance(v, str) else v} for k, v in doc.items()}}
    return None


def ansible_ini(text, f):
    groups, cur, hosts = {}, "ungrouped", []
    for n, l in enumerate(text.splitlines(), 1):
        s = l.split("#")[0].strip()
        if not s:
            continue
        m = re.match(r"\[([^\]:]+)(?::(vars|children))?\]$", s)
        if m:
            cur = (m.group(1), m.group(2))
            groups.setdefault(m.group(1), {"hosts": [], "children": [], "vars": {}, "line": n})
            continue
        gname, kind = cur if isinstance(cur, tuple) else ("ungrouped", None)
        grp = groups.setdefault(gname, {"hosts": [], "children": [], "vars": {}, "line": n})
        if kind == "vars":
            k, _, v = s.partition("=")
            grp["vars"][k.strip()] = sv(k.strip(), v.strip())
        elif kind == "children":
            grp["children"].append(s)
        else:
            parts = s.split()
            grp["hosts"].append({"host": parts[0], "line": n, "vars": {k: sv(k, v) for k, _, v in (x.partition("=") for x in parts[1:])}})
    return {"format": "ansible_inventory", "groups": groups}


def j2(text, f):
    refs = {}
    for m in re.finditer(r"\{\{-?\s*([A-Za-z_][\w.]*)", text):
        refs.setdefault(m.group(1).split(".")[0], []).append(text.count("\n", 0, m.start()) + 1)
    ctl = re.findall(r"\{%-?\s*(if|for|include|import|set)\b", text)
    return {"format": "j2_template", "variables": {k: v[:5] for k, v in sorted(refs.items())}, "control_blocks": len(ctl)}


def read_one(f, text, root):
    """-> (list of item dicts, reasons)"""
    rf, name, reasons = rel(f, root), f.name.lower(), []
    pp = "/" + rf.replace("\\", "/")
    if name.startswith("jenkinsfile") or name.endswith(".jenkinsfile") or name.endswith(".groovy") and "pipeline" in text:
        j = jenkins(text, rf)
        reasons.append(f"{rf}: Jenkinsfile read by regex (declarative best effort); Groovy is not evaluated" + ("; scripted pipeline: stages not extracted" if j["scripted"] else ""))
        return [{"file": rf, "line": 1, **j}], reasons
    if f.suffix == ".j2":
        return [{"file": rf, "line": 1, **j2(text, rf)}], reasons
    if f.suffix in (".ini", ".cfg") or name in ("inventory", "hosts"):
        return [{"file": rf, "line": 1, **ansible_ini(text, rf)}], reasons
    if "/templates/" in pp and "{{" in text and any((f.parent / x).exists() or (f.parent.parent / x).exists() for x in ("Chart.yaml",)):
        return [], [f"{rf}: Helm template, use helm_read to render it"]
    if name == "chart.yaml" or name.startswith("values") and (f.parent / "Chart.yaml").exists():
        return [], []
    docs, err = load_docs(text)
    if err:
        reasons.append(f"{rf}: {err}" + (" (looks like a Go-template: use helm_read)" if "{{" in text else ""))
    items = []
    role = None
    m = re.search(r"/roles/([^/]+)/", pp)
    if m:
        role = m.group(1)
    for d, lm, start in docs:
        if isinstance(d, dict) and "apiVersion" in d and "kind" in d:
            if str(d["apiVersion"]).startswith("tekton.dev"):
                items.append({"file": rf, "line": start, **tekton(d, lm, rf)})
            else:
                o = k8s_object(d, lm, rf)
                if o:
                    items.append({"format": "kubernetes", **o})
        elif isinstance(d, dict) and isinstance(d.get("services"), dict) and not d.get("jobs") and any(isinstance(v, dict) and ({"image", "build"} & set(v)) for v in d["services"].values()):
            items += [{"format": "docker_compose", **s} for s in compose_services(d, lm, rf)]
        elif isinstance(d, dict) and isinstance(d.get("jobs"), dict) and ("on" in d or "True" in d or "/.github/" in pp):
            items.append({"file": rf, "line": start, **github(d, lm, rf)})
        elif (a := ansible_yaml(d, lm, pp, role)):
            items.append({"file": rf, "line": start, **a})
        elif isinstance(d, dict) and (name.startswith(".gitlab-ci") or "stages" in d or any(isinstance(v, dict) and "script" in v for v in d.values())):
            items.append({"file": rf, "line": start, **gitlab(d, lm, rf)})
        elif isinstance(d, dict) and "kind" in d:
            pass
        else:
            reasons.append(f"{rf}: document at line {start} not recognised as a known CI/deploy format")
    return items, reasons


def ci_read(path, format="", reveal=False):
    """Structured reader for deployment and pipeline files (file or directory, multi-document YAML): GitHub Actions (jobs, needs, steps, uses, env, container/services), Tekton Task/Pipeline/PipelineRun (steps+images, tasks, runAfter, params, workspaces), GitLab CI (stages, jobs, image, needs, extends, rules, script), Jenkinsfile (declarative best effort: agent, environment, credentials ids, stages, steps), Ansible (playbooks, roles' tasks/defaults/vars, inventory, .j2 variable use, undefined vars), docker-compose (services, image/build, ports published:target, env, volumes, depends_on, healthcheck, deploy) and Kubernetes/OpenShift (Deployment, StatefulSet, DaemonSet, Job, CronJob, Service, Route, Ingress, ConfigMap, Secret key names, PVC, HPA: containers, images, ports, env incl. secretKeyRef/configMapKeyRef, envFrom, probes, volumes and mounts, resources, replicas) with file:line. Values go through the shared masker; secret VALUES are never printed (fingerprints). format= restricts to one of kubernetes,docker_compose,github_actions,tekton,gitlab_ci,jenkinsfile,ansible. Static text parsing only."""
    fl, notes, bad = read_files(path, CI_EXT, CI_NAMES)
    items, reasons = [], list(notes)
    for f, t in fl:
        if f.suffix == ".groovy" and "pipeline" not in t:
            continue
        its, rs = read_one(f, t, path)
        items += its
        reasons += rs[:6]
    want = {x.strip() for x in format.split(",") if x.strip()}
    if want:
        items = [i for i in items if any(i.get("format", "").startswith(w) for w in want)]
    cnt = {}
    for i in items:
        k = i.get("format", "?") + (":" + i["kind"] if i.get("kind") else "")
        cnt[k] = cnt.get(k, 0) + 1
    return sev("ci_read", path, {"format": format, "reveal": reveal}, f"{len(fl)} file(s), {len(items)} item(s): " + ", ".join(f"{v} {k}" for k, v in sorted(cnt.items())), items, reasons, {"counts": cnt}, unknown=bad)
