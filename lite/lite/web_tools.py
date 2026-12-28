"""Bridge to the Node web/JavaScript analysers (lite/web): each tool runs `node web/cli.js <tool> <path>` under run_supervised and returns
the evidence JSON that cli.js prints (same budgeted record shape as the Python tools; full output in the store dir under LITE_HOME/web)."""
from __future__ import annotations
import json
from pathlib import Path
from .common import CFG, HOME, ToolError, run_supervised
from .wrapfw import _netns_ok

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
WEB_NAMES = ["identify", "unpack", "sourcemap", "endpoints", "secrets", "rules", "constants", "libs", "routes", "electron", "har", "harlist", "page"]


def _run(tool, path, extra=(), timeout=300):
    cli = WEB_DIR / "cli.js"
    if not (WEB_DIR / "node_modules" / "acorn").exists():
        raise ToolError("engine_unavailable", "web analysers need `npm ci` in " + str(WEB_DIR), "cd web && npm ci")
    store = HOME / "web"
    store.mkdir(parents=True, exist_ok=True)
    r = run_supervised([CFG["node"], str(cli), tool, *([str(path)] if path else []), "--store", str(store), *extra], timeout=timeout, mem_mb=3000, no_net=_netns_ok())
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise ToolError("web_failed", f"web {tool} failed (rc={r.rc}, killed={r.killed or 'no'}): {(r.stderr or r.stdout)[-300:]}")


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


def web_page(evidence_id, cursor=0):
    """Web: next page of a stored web_* result (evidence_id from the earlier result's id; cursor = its next_cursor)."""
    return _run("page", evidence_id, ["--cursor", str(int(cursor))])


WEB = {"web_" + n: globals()["web_" + n] for n in WEB_NAMES}
