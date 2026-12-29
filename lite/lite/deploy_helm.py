"""helm_read: Helm chart (directory or .tgz) -> Chart.yaml, values*.yaml, and templates RENDERED against the values by deploy_gotpl (a Go-template subset). Nothing is executed (no helm binary, no cluster lookups, no files read by templates)."""
from __future__ import annotations
import io, tarfile
from pathlib import Path
import yaml
from .common import ToolError
from .deploy_common import load_docs, ln, g, sv, sev, mask_text, read_text
from .deploy_gotpl import Renderer, TplError, Unsupported, NONDET

MAX_FILES, MAX_BYTES = 600, 2 << 20


def load_chart(path):
    """-> ({relpath: text}, notes). Directory (chart root) or .tgz/.tar.gz (members read in memory, size/count capped, unsafe names skipped)."""
    p = Path(path)
    if not p.exists():
        raise ToolError("not_found", f"no such path: {path}")
    files, notes = {}, []
    if p.is_dir():
        for f in sorted(p.rglob("*")):
            if f.is_symlink() or not f.is_file() or f.suffix in (".png", ".jpg", ".gz", ".tgz", ".zip"):
                continue
            if len(files) >= MAX_FILES:
                notes.append(f"chart listing capped at {MAX_FILES} files")
                break
            t, nn = read_text(f, MAX_BYTES)
            notes += nn
            if t is not None:
                files[str(f.relative_to(p))] = t
    else:
        try:
            tf = tarfile.open(p, "r:*")
        except (tarfile.TarError, OSError) as e:
            raise ToolError("unreadable", f"{p}: not a tar/tgz archive ({e})")
        with tf:
            for m in tf:
                if len(files) >= MAX_FILES:
                    notes.append(f"archive listing capped at {MAX_FILES} members")
                    break
                parts = m.name.split("/")
                if not m.isfile() or ".." in parts or m.name.startswith("/") or m.size > MAX_BYTES:
                    if m.isfile():
                        notes.append(f"skipped member {m.name[:80]} (unsafe name or > {MAX_BYTES >> 20} MB)")
                    continue
                data = tf.extractfile(m).read()
                try:
                    files["/".join(parts[1:]) if len(parts) > 1 else m.name] = data.decode("utf-8")
                except UnicodeDecodeError:
                    notes.append(f"skipped non-UTF-8 member {m.name[:80]}")
    return files, notes


def deep_merge(a, b):
    out = dict(a)
    for k, v in b.items():
        out[k] = deep_merge(out[k], v) if isinstance(out.get(k), dict) and isinstance(v, dict) else v
    return out


def set_path(d, dotted, val):
    ks = dotted.split(".")
    for k in ks[:-1]:
        d = d.setdefault(k, {})
    d[ks[-1]] = yaml.safe_load(val) if val.strip() else val


def render_chart(files, release="release-name", namespace="default", values_files=(), sets=(), only=None):
    """-> dict(chart, values, rendered=[{file,text,linemap,docs,unsupported,warnings,error}], reasons)"""
    reasons = []
    cy, _ = (load_docs(files["Chart.yaml"])[0] or [({}, {}, 1)])[0][:2] if "Chart.yaml" in files else ({}, {})
    cy = cy if isinstance(cy, dict) else {}
    vals = {}
    for vf in ["values.yaml", *values_files]:
        if vf in files:
            d = (load_docs(files[vf])[0] or [({}, 0, 0)])[0][0]
            vals = deep_merge(vals, d) if isinstance(d, dict) else vals
    for s in sets:
        k, _, v = s.partition("=")
        set_path(vals, k.strip(), v)
    chart = {"Name": cy.get("name"), "Version": cy.get("version"), "AppVersion": cy.get("appVersion"), "Description": cy.get("description"), "Type": cy.get("type", "application"), "ApiVersion": cy.get("apiVersion")}
    ctx = {"Values": vals, "Chart": chart, "Release": {"Name": release, "Namespace": namespace, "Service": "Helm", "IsInstall": True, "IsUpgrade": False, "Revision": 1},
           "Capabilities": {"KubeVersion": {"Version": "v1.28.0", "Major": "1", "Minor": "28"}, "APIVersions": []}, "Template": {}, "Files": {}}
    r = Renderer(ctx)
    for f, t in sorted(files.items()):
        if f.startswith("templates/") and (f.endswith(".tpl") or Path(f).name.startswith("_")):
            try:
                r.add_defs(t)
            except TplError as e:
                reasons.append(f"{f}: template parse error: {e}")
    out = []
    for f, t in sorted(files.items()):
        if not f.startswith("templates/") or f.endswith((".tpl", ".txt", ".md")) or Path(f).name.startswith("_") or "/tests/" in f:
            continue
        if only and f not in only:
            continue
        r.unsupported, r.warnings = {}, []
        ctx["Template"] = {"Name": f"{chart['Name']}/{f}", "BasePath": f"{chart['Name']}/templates"}
        rec = {"file": f, "text": "", "linemap": [], "docs": [], "unsupported": {}, "warnings": [], "error": None}
        try:
            rec["text"], rec["linemap"] = r.render_file(t, ctx)
        except (TplError, RecursionError) as e:
            rec["error"] = str(e)[:200]
            reasons.append(f"{f}: render failed: {str(e)[:120]}")
        except Exception as e:      # noqa
            rec["error"] = f"{type(e).__name__}: {str(e)[:150]}"
            reasons.append(f"{f}: render failed: {rec['error']}")
        rec["unsupported"], rec["warnings"] = dict(r.unsupported), list(r.warnings)
        if r.unsupported:
            reasons.append(f"{f}: unsupported template function(s) not evaluated: {', '.join(sorted(r.unsupported))}")
        if r.warnings:
            reasons.append(f"{f}: {len(r.warnings)} template evaluation warning(s), first: {r.warnings[0][:100]}")
        if "<unsupported:" in rec["text"]:
            rec["text"] = rec["text"].replace("<unsupported:", "UNSUPPORTED_")
        docs, err = load_docs(rec["text"]) if rec["text"].strip() else ([], None)
        rec["docs"] = [d for d in docs if isinstance(d[0], dict)]
        if err:
            reasons.append(f"{f}: rendered output is not valid YAML ({err})")
        out.append(rec)
    if any(k.startswith("charts/") for k in files):
        reasons.append("subcharts under charts/ are not rendered")
    if any(isinstance(cy.get("dependencies"), list) for _ in [0]) and cy.get("dependencies"):
        reasons.append("Chart.yaml dependencies are not fetched or rendered")
    return {"chart": cy, "chart_lines": load_docs(files["Chart.yaml"])[0][0][1] if "Chart.yaml" in files and load_docs(files["Chart.yaml"])[0] else {}, "values": vals, "rendered": out, "reasons": reasons, "ctx_chart": chart}


def _flatten(o, lm, path=(), out=None, cap=400):
    out = [] if out is None else out
    if len(out) >= cap:
        return out
    if isinstance(o, dict):
        for k, v in o.items():
            _flatten(v, lm, path + (k,), out, cap)
    elif isinstance(o, list) and o and all(isinstance(x, (dict, list)) for x in o):
        for i, v in enumerate(o):
            _flatten(v, lm, path + (i,), out, cap)
    else:
        out.append((path, o))
    return out


def obj_summary(doc, lm, linemap=None):
    o = doc[0]
    src = (lambda l: linemap[l - 1] if linemap and 0 < l <= len(linemap) else l)
    return {"kind": o.get("kind"), "name": g(o, "metadata", "name"), "namespace": g(o, "metadata", "namespace"), "line": src(doc[2]), "rendered_line": doc[2]}


def helm_read(path, values_file="", set="", release_name="release-name", namespace="default", include_rendered=False, reveal=False):
    """Helm chart (directory or .tgz): Chart.yaml (name/version/appVersion/dependencies), every values*.yaml (flattened key paths with line numbers, values masked by the shared masker), and each template RENDERED against values.yaml (+ values_file=a.yaml,b.yaml overlays, set=a.b=1,c=2) with a small own Go-template interpreter (if/else/with/range/define/include/template/tpl, .Values/.Release/.Chart/.Capabilities, ~100 sprig-style functions incl. default quote toYaml nindent required). Rendered Kubernetes objects are listed with the TEMPLATE line that produced them; include_rendered=true adds the rendered YAML (masked, 6000 chars per file). Unsupported/non-deterministic functions (randAlphaNum, lookup, genCA, subcharts ...) render as markers and make the result partial with the function names. Never executes helm, scripts or cluster calls."""
    files, notes = load_chart(path)
    if "Chart.yaml" not in files:
        sub = [k for k in files if k.endswith("/Chart.yaml")]
        if sub:
            base = sub[0][:-len("Chart.yaml")]
            files = {k[len(base):]: v for k, v in files.items() if k.startswith(base)}
    reasons = list(notes)
    if "Chart.yaml" not in files:
        reasons.append("no Chart.yaml found (not a Helm chart root)")
    vf = [x.strip() for x in values_file.split(",") if x.strip()]
    res = render_chart(files, release_name, namespace, vf, [x for x in set.split(",") if "=" in x])
    reasons += res["reasons"]
    items = []
    cy, clm = res["chart"], res["chart_lines"]
    items.append({"file": "Chart.yaml", "kind": "chart", "line": 1, **{k: cy.get(k) for k in ("name", "version", "appVersion", "apiVersion", "type", "description")}, "dependencies": [{"name": d.get("name"), "version": d.get("version"), "repository": d.get("repository"), "line": ln(clm, "dependencies", i)} for i, d in enumerate(cy.get("dependencies") or []) if isinstance(d, dict)]})
    for f in sorted(files):
        if f.startswith("charts/") or "/" in f or not (f.startswith("values") and f.endswith((".yaml", ".yml"))):
            continue
        docs, err = load_docs(files[f])
        if err:
            reasons.append(f"{f}: {err}")
        for o, lm, _ in docs[:1]:
            for pth, v in _flatten(o, lm):
                key = ".".join(str(x) for x in pth)
                items.append({"file": f, "kind": "value", "key": key, "line": ln(lm, *pth), "value": sv(key, v) if isinstance(v, str) else v})
    for rec in res["rendered"]:
        it = {"file": f"{rec['file']}", "kind": "template", "rendered_lines": rec["text"].count("\n") + 1 if rec["text"] else 0, "objects": [obj_summary(d, d[1], rec["linemap"]) for d in rec["docs"]], "unsupported_functions": rec["unsupported"] or None, "error": rec["error"]}
        if include_rendered:
            it["rendered"] = mask_text(rec["text"])[:6000]
        items.append({k: v for k, v in it.items() if v is not None})
    nobj = sum(len(r["docs"]) for r in res["rendered"])
    return sev("helm_read", path, {"values_file": values_file, "set": set, "release_name": release_name, "namespace": namespace, "include_rendered": include_rendered, "reveal": reveal},
               f"chart {cy.get('name')} {cy.get('version')}: {sum(1 for i in items if i['kind'] == 'value')} values, {len(res['rendered'])} templates rendered -> {nobj} object(s)", items, reasons,
               {"rendering": "own Go-template subset interpreter (deploy_gotpl); not byte-identical to helm"}, limitations=["templates rendered by a Go-template subset, not by helm: whitespace and rarely used functions may differ"])
