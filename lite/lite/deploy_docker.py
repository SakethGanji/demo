"""dockerfile_read: Dockerfile instructions with line numbers (stages, ARG/ENV, COPY/ADD, EXPOSE, USER, WORKDIR, ENTRYPOINT/CMD, HEALTHCHECK, RUN summaries)."""
from __future__ import annotations
import json, re, shlex
from .deploy_common import read_files, rel, sev, sv, as_port, mask_text

INSTR = {"FROM", "ARG", "ENV", "COPY", "ADD", "EXPOSE", "USER", "WORKDIR", "ENTRYPOINT", "CMD", "HEALTHCHECK", "RUN", "LABEL", "VOLUME", "STOPSIGNAL", "SHELL", "ONBUILD", "MAINTAINER"}
RUN_KINDS = [("pkg_install", r"\b(apt(-get)?|apk|yum|dnf|zypper)\s+(-\S+\s+)*(install|add)\b"), ("pip_install", r"\bpip3?\s+install\b"), ("npm_install", r"\b(npm|yarn|pnpm)\s+(ci|install|add)\b"),
            ("build", r"\b(go build|mvn|gradle|dotnet (publish|build)|cargo build|make|npm run build|tsc|javac)\b"), ("download", r"\b(curl|wget)\b"), ("pipe_to_shell", r"(curl|wget)[^|]*\|\s*(sudo\s+)?(ba)?sh\b"),
            ("user_add", r"\b(useradd|adduser|addgroup|groupadd)\b"), ("permissions", r"\b(chmod|chown)\b"), ("cleanup", r"rm -rf")]


def logical_lines(text):
    """-> [(first_line, last_line, instruction, rest)] handling comments, backslash continuations and heredocs"""
    out, lines, i, n = [], text.splitlines(), 0, 0
    n = len(lines)
    esc = "\\"
    while i < n:
        raw = lines[i]
        s = raw.strip()
        m = re.match(r"#\s*escape\s*=\s*(\S)", s, re.I)
        if m and not out:
            esc = m.group(1)
        if not s or s.startswith("#"):
            i += 1
            continue
        start, buf = i + 1, raw.rstrip()
        while buf.endswith(esc) and i + 1 < n:
            i += 1
            nxt = lines[i]
            buf = buf[:-1] + " " + ("" if nxt.strip().startswith("#") else nxt.strip())
        hd = re.findall(r"<<-?\s*[\"']?(\w+)[\"']?", buf)
        for tag in hd:
            while i + 1 < n:
                i += 1
                buf += "\n" + lines[i]
                if lines[i].strip() == tag:
                    break
        m = re.match(r"\s*([A-Za-z]+)\s*(.*)$", buf, re.S)
        if m and m.group(1).upper() in INSTR:
            out.append((start, i + 1, m.group(1).upper(), m.group(2).strip()))
        else:
            out.append((start, i + 1, "?", buf.strip()))
        i += 1
    return out


def _exec_or_shell(rest):
    r = rest.strip()
    if r.startswith("["):
        try:
            v = json.loads(r)
            if isinstance(v, list):
                return {"form": "exec", "argv": [str(x) for x in v]}
        except ValueError:
            pass
    return {"form": "shell", "command": r}


def _kv(rest):
    """ENV/ARG/LABEL: `k=v k2="v 2"` or legacy `k v`"""
    if "=" not in rest.split(None, 1)[0] if rest.split() else True:
        p = rest.split(None, 1)
        return [(p[0], p[1] if len(p) > 1 else "")] if p else []
    try:
        toks = shlex.split(rest, posix=True)
    except ValueError:
        toks = rest.split()
    return [tuple(t.split("=", 1)) if "=" in t else (t, "") for t in toks]


def _flags(rest):
    fl, words = {}, rest.split()
    while words and words[0].startswith("--"):
        k, _, v = words.pop(0)[2:].partition("=")
        fl[k] = v or True
    return fl, words


def parse_dockerfile(text):
    """-> {stages:[...], instructions:[...], reasons:[...]}; every instruction has line/end_line/stage"""
    ins, stages, reasons, cur = [], [], [], None
    args = {}
    for a, b, op, rest in logical_lines(text):
        it = {"op": op, "line": a, "end_line": b}
        if op == "?":
            reasons.append(f"dockerfile.unknown_instruction at line {a}: {rest.split()[0][:30]}")
            continue
        if op == "FROM":
            fl, w = _flags(rest)
            img = w[0] if w else ""
            alias = w[2] if len(w) >= 3 and w[1].lower() == "as" else None
            resolved = re.sub(r"\$\{(\w+)(?::?-([^}]*))?\}|\$(\w+)", lambda m: args.get(m.group(1) or m.group(3), m.group(2) or m.group(0)), img)
            cur = {"index": len(stages), "name": alias, "image": resolved, "line": a, "platform": fl.get("platform")}
            if resolved != img:
                cur["image_raw"] = img
            if "$" in resolved:
                reasons.append(f"dockerfile.unresolved_arg in FROM at line {a}: {img}")
            stages.append(cur)
            it.update(image=resolved, stage_name=alias)
        elif op == "ARG":
            it["args"] = []
            for k, v in _kv(rest):
                it["args"].append({"name": k, "default": sv(k, v) if v else None})
                if v:
                    args[k] = v
        elif op in ("ENV", "LABEL"):
            it["vars"] = {k: sv(k, v) for k, v in _kv(rest)}
        elif op in ("COPY", "ADD"):
            fl, w = _flags(rest)
            if rest.lstrip().startswith("["):
                try:
                    w = [str(x) for x in json.loads(rest)]
                except ValueError:
                    pass
            it.update(sources=w[:-1], dest=w[-1] if w else None, **{k: v for k, v in (("from", fl.get("from")), ("chown", fl.get("chown")), ("chmod", fl.get("chmod"))) if v})
            if op == "ADD" and any(re.match(r"https?://", s) for s in w[:-1]):
                it["remote_source"] = True
        elif op == "EXPOSE":
            it["ports"] = [{"port": as_port(p), "proto": (p.split("/") + ["tcp"])[1], "raw": p} for p in rest.split()]
        elif op in ("USER", "WORKDIR", "STOPSIGNAL", "MAINTAINER"):
            it["value"] = rest
        elif op == "VOLUME":
            it["paths"] = json.loads(rest) if rest.startswith("[") and rest.endswith("]") else rest.split()
        elif op in ("ENTRYPOINT", "CMD", "SHELL"):
            it.update(_exec_or_shell(rest))
            it["command_masked"] = mask_text(" ".join(it.get("argv") or [it.get("command", "")]))
        elif op == "HEALTHCHECK":
            fl, w = _flags(rest)
            if w and w[0].upper() == "NONE":
                it["none"] = True
            else:
                cmd = " ".join(w[1:]) if w and w[0].upper() == "CMD" else rest
                it.update(options=fl, command=mask_text(cmd))
                mm = re.search(r"https?://[^/\s:]*:?(\d+)?(/[^\s'\"]*)?", cmd)
                if mm:
                    it["probe_port"], it["probe_path"] = (as_port(mm.group(1)) if mm.group(1) else None), mm.group(2)
        elif op == "RUN":
            body = rest if rest.startswith("<<") or not rest.startswith("[") else " ".join(json.loads(rest)) if rest.endswith("]") else rest
            kinds = [k for k, rx in RUN_KINDS if re.search(rx, body)]
            pk = []
            for m in re.finditer(r"(?:install|add)\s+((?:-{1,2}[\w-]+(?:=\S+)?\s+)*)((?:[\w.+:=/@-]+\s*)+)", body):
                pk += [p for p in m.group(2).split() if not p.startswith("-") and p not in ("&&", "install", "add")][:20]
            it.update(kinds=kinds, packages=pk[:20] or None, text=mask_text(body)[:200])
        elif op == "ONBUILD":
            it["trigger"] = rest[:100]
        it["stage"] = cur["index"] if cur else None
        ins.append(it)
    return {"stages": stages, "instructions": ins, "reasons": reasons}


def stage_summary(d):
    """final-stage facts used by deploy_graph: expose, env, user, workdir, entrypoint/cmd, healthcheck, config copies"""
    last = len(d["stages"]) - 1
    s = {"image": d["stages"][-1]["image"] if d["stages"] else None, "expose": [], "env": {}, "user": None, "workdir": None, "entrypoint": None, "cmd": None, "healthcheck": None, "copies": [], "volumes": []}
    for it in d["instructions"]:
        if it["stage"] != last:
            continue
        o = it["op"]
        if o == "EXPOSE":
            s["expose"] += [{"port": p["port"], "line": it["line"]} for p in it["ports"] if p["port"]]
        elif o == "ENV":
            for k, v in it["vars"].items():
                s["env"][k] = {"value": v, "line": it["line"]}
        elif o in ("USER", "WORKDIR"):
            s[o.lower()] = {"value": it["value"], "line": it["line"]}
        elif o in ("ENTRYPOINT", "CMD"):
            s[o.lower()] = {"argv": it.get("argv") or [it.get("command")], "line": it["line"]}
        elif o == "HEALTHCHECK":
            s["healthcheck"] = {**{k: it.get(k) for k in ("none", "command", "probe_port", "probe_path")}, "line": it["line"]}
        elif o in ("COPY", "ADD") and "from" not in it and it["dest"]:
            s["copies"].append({"dest": it["dest"], "sources": it["sources"], "line": it["line"]})
        elif o == "VOLUME":
            s["volumes"] += [{"path": p, "line": it["line"]} for p in it["paths"]]
    return s


def dockerfile_read(path, reveal=False):
    """Parse Dockerfiles (a file or a directory of *Dockerfile*/Containerfile/*.dockerfile): per instruction with line numbers: FROM stages (+ARG substitution), ARG/ENV (values masked by the shared masker), COPY/ADD sources and destination (--from, --chown), EXPOSE ports, USER, WORKDIR, ENTRYPOINT/CMD (exec or shell form), HEALTHCHECK (command, probe port/path), VOLUME, RUN summaries (package installs, build steps, downloads, pipe-to-shell). data.files[].final_stage summarises the last stage. Static text parsing only."""
    fl, notes, bad = read_files(path, {".dockerfile"}, set(), lambda f: re.search(r"(?i)(dockerfile|containerfile)", f.name) is not None)
    items, files, reasons = [], [], list(notes)
    for f, t in fl:
        d = parse_dockerfile(t)
        rf = rel(f, path)
        reasons += [f"{rf}: {r}" for r in d["reasons"]]
        for it in d["instructions"]:
            items.append({"file": rf, **it})
        files.append({"file": rf, "stages": d["stages"], "final_stage": stage_summary(d) if d["stages"] else None})
        if not d["stages"]:
            reasons.append(f"{rf}: no FROM instruction")
    if not fl:
        reasons.append("no Dockerfile found")
    return sev("dockerfile_read", path, {"reveal": reveal}, f"{len(fl)} Dockerfile(s), {len(items)} instructions, {sum(len(x['stages']) for x in files)} stage(s)", items, reasons, {"files": files}, unknown=bad)
