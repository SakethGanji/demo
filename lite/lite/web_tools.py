"""Bridge to the Node web/JavaScript analysers (lite/web): each tool runs `node web/cli.js <tool> <path>` under run_supervised and returns
the evidence JSON that cli.js prints (same budgeted record shape as the Python tools; full output in the store dir under LITE_HOME/web)."""
from __future__ import annotations
import json
from pathlib import Path
from .common import CFG, EVID_DIR, HOME, ToolError, make_evidence, page as _epage, run_supervised
from .wrapfw import _netns_ok

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
WEB_NAMES = ["identify", "templates", "unpack", "sourcemap", "endpoints", "secrets", "rules", "constants", "libs", "routes", "electron", "har", "harlist", "page"]


def _run(tool, path, extra=(), timeout=300):
    cli = WEB_DIR / "cli.js"
    if not (WEB_DIR / "node_modules" / "acorn").exists():
        raise ToolError("engine_unavailable", "web analysers need `npm ci` in " + str(WEB_DIR), "cd web && npm ci")
    store = HOME / "web"
    store.mkdir(parents=True, exist_ok=True)
    r = run_supervised([CFG["node"], str(cli), tool, *([str(path)] if path else []), "--store", str(store), *extra], timeout=timeout, mem_mb=3000, no_net=_netns_ok())
    try:
        res = json.loads(r.stdout)
    except ValueError:
        raise ToolError("web_failed", f"web {tool} failed (rc={r.rc}, killed={r.killed or 'no'}): {(r.stderr or r.stdout)[-300:]}")
    if tool == "page" or "error" in res or not res.get("raw_path"):
        return res
    return _to_lite(tool, path, extra, res)


def _to_lite(tool, path, extra, res):
    """Re-store a node result as a standard Lite evidence record (LITE_HOME/evidence/<id>.json, `id`, `raw_output`, paged by `page`) so every tool cites its evidence the same way."""
    rawp = Path(res["raw_path"])
    raw = json.loads(rawp.read_text())
    rec = raw["record"]
    inp = Path(path) if path and Path(path).is_file() else None
    out = make_evidence("web_" + tool, engine={"name": "lite-web", "version": rec.get("tool_version"), "runtime": rec.get("runtime")}, input_path=inp, command=["node", "web/cli.js", tool],
                        params={"paths": rec["input"]["paths"], "input_sha256": rec["input"]["sha256"], **{k: v for k, v in (extra and dict(zip(extra[::2], extra[1::2])) or {}).items()}},
                        summary=rec.get("summary", ""), items=raw["items"], limitations=rec.get("limitations", []), partial=rec.get("partial", False), partial_reasons=rec.get("partial_reasons", []))
    rawp.unlink(missing_ok=True)
    return out


def web_identify(path):
    """Web: classify a front-end tree/bundle/.asar (frameworks, bundlers, minification, source maps)."""
    return _run("identify", path)


def web_unpack(path):
    """Web: beautify/unpack bundles (Wakaru when available, prettier fallback) so other web_* tools see readable code."""
    return _run("unpack", path)


def web_sourcemap(path):
    """Web: source maps in a bundle: recovered original file names and embedded sources."""
    return _run("sourcemap", path)


def web_endpoints(path):
    """Web: HTTP/WebSocket/GraphQL endpoints (fetch, XHR, axios, jQuery, Angular HttpClient, forms) with method, resolved base URL, honest unresolved flags."""
    return _run("endpoints", path)


def web_secrets(path):
    """Web: secrets by VALUE and context (JWT, cloud keys, webhook/signing secrets, private keys, basic-auth URLs)."""
    return _run("secrets", path)


def web_rules(path):
    """Web: client-side validation/business rules (ranges via constants, regexes, enums, messages)."""
    return _run("rules", path)


def web_constants(path):
    """Web: constant tables/maps (fee schedules, tiers, enums) in the JavaScript."""
    return _run("constants", path)


def web_libs(path):
    """Web: third-party libraries and versions bundled in the front end."""
    return _run("libs", path)


def web_routes(path):
    """Web: client-side routes (React/Vue/Angular routers)."""
    return _run("routes", path)


def web_electron(path):
    """Web: Electron app (.asar or tree): main/preload, nodeIntegration/contextIsolation flags, IPC channels."""
    return _run("electron", path)


def web_har(path, har):
    """Web: correlate static endpoints in path with a recorded HAR (method+path, host-insensitive, flagged); har = HAR file."""
    return _run("har", path, ["--har", str(har)])


def web_harlist(har):
    """Web: list every HAR entry (status, mime, size, time, auth/signature header names, post body keys)."""
    return _run("harlist", None, ["--har", str(har)])


def web_templates(path):
    """Web: HTML/template files: framework directives (ng-*, data-bind, v-*, Backbone/Underscore <% %> templates), forms and fields with validation attributes, links, script includes, API URLs embedded in templates."""
    return _run("templates", path)


def web_page(evidence_id, cursor=0):
    """Web: next page of a stored web_* result (same as `page` with cursor '<id>:<offset>'; evidence_id = the result's id, cursor = offset)."""
    if (EVID_DIR / f"{evidence_id}.json").exists():
        return _epage(f"{evidence_id}:{int(cursor)}")
    return _run("page", evidence_id, ["--cursor", str(int(cursor))])


WEB = {"web_" + n: globals()["web_" + n] for n in WEB_NAMES}
