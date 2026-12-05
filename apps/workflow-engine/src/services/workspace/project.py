"""Pure functions: turn a notebook cell (as ``NotebookService.full`` returns it) into an output's content, and say
in one line how two versions of an output differ. No database access here, so this is unit-tested on its own.

Output types and their content:
- ``table``   {columns, rows (≤50), row_count, truncated, cell_id}        rows come paged from /notebook-cells/{id}/rows
- ``cases``   {items: [{key, title, status, detail, cell_id, checks}]}     one item per http cell; status passed|failed|not_run
- ``gallery`` {items: [{key, title, status, detail}], artifacts, cell_id}  one item per browser step
- ``change``  {table, diff, row_count, state}                              state pending|applied|discarded
- ``text``    {markdown}
- ``data``    {value}                                                      anything else, shown as JSON

Written by a caller, never projected (the studio renders them; the engine only stores and versions them):
- ``pages``   {total, items: [{key, title, summary, status}]}               a loop over pages; status read|reading|blocked|todo
- ``chart``   {unit, note, query, series: [{label, value, flag}]}
- ``check``   {query, threshold, schedule, state, backtest: [{label, value, passed}]}   state off|on
- ``claims``  {items: [{key, title, detail, status, source, sure}]}         status matches|differs|undocumented|not_found
- ``compare`` {items: [{key, title, doc, doc_source, code, code_source, example, sure, ruling, ruled_by}]}
- ``edits``   {items: [{key, page, before, after, source, owner, status}]}  suggested changes to a document
- ``answers`` {items: [{key, question, by, on, answer, sources, sure}]}
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

KIND_LABEL = {"query": "Query", "data": "Data", "rule": "Check", "store": "Saved rows", "change": "Change",
              "http": "API call", "browser": "Browser", "note": "Note", "for_each": "For each", "workflow": "Workflow"}
SKIPPED_KINDS = {"ask", "wait", "approval", "person"}  # never an output of their own
CASES_KEY = "cases"


def digest(content: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(content, sort_keys=True, default=str).encode()).hexdigest()[:32]


def title_of(cell: dict[str, Any]) -> str:
    return (cell.get("title") or "").strip() or f"{KIND_LABEL.get(cell['kind'], cell['kind'])} {cell['name']}"


def _case(cell: dict[str, Any]) -> dict[str, Any]:
    latest = cell.get("latest") or {}
    out = latest.get("output") or {}
    spec = cell.get("spec") or {}
    if not latest:
        status, detail = "not_run", None
    elif latest.get("status") == "error":
        status, detail = "failed", (latest.get("error") or {}).get("message")
    elif out.get("passed") is False:
        failed = [a for a in out.get("assertions") or [] if not a.get("passed")]
        status, detail = "failed", (failed[0].get("message") or failed[0].get("label")) if failed else "an expectation failed"
    else:
        status, detail = "passed", None
    return {"key": cell["name"], "cell_id": cell["id"], "title": title_of(cell), "status": status, "detail": detail,
            "method": spec.get("method"), "url": spec.get("url"), "http_status": out.get("status"), "ms": latest.get("ms"),
            "checks": [{"label": a.get("label"), "passed": bool(a.get("passed"))} for a in out.get("assertions") or []]}


def cases_content(cells: list[dict[str, Any]]) -> dict[str, Any]:
    return {"items": [_case(c) for c in cells]}


def cell_content(cell: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
    """``(type, content)`` for one cell; content is None while the cell has no result yet."""
    kind = cell["kind"]
    latest = cell.get("latest") or {}
    out = latest.get("output") if isinstance(latest.get("output"), dict) else {}
    if kind == "note":
        return "text", {"markdown": (cell.get("spec") or {}).get("markdown") or ""}
    if kind == "change":
        if not latest:
            return "change", None
        state = {"needs_approval": "pending", "applied": "applied", "discarded": "discarded"}.get(latest.get("status"), latest.get("status"))
        return "change", {"table": (cell.get("spec") or {}).get("table"), "diff": out.get("diff") or [],
                          "row_count": out.get("row_count") or 0, "state": state, "cell_id": cell["id"]}
    if kind == "browser":
        if not latest:
            return "gallery", None
        items = [{"key": str(s.get("index")), "title": " ".join(str(x) for x in (s.get("group"), s.get("action")) if x),
                  "status": s.get("status"), "detail": s.get("error")} for s in out.get("steps") or []]
        return "gallery", {"items": items, "artifacts": out.get("artifacts") or [], "cell_id": cell["id"],
                           "status": out.get("status"), "error": out.get("error")}
    if not latest:
        return ("table" if kind in ("query", "data", "rule", "store") else "data"), None
    if latest.get("status") == "error":
        return ("table" if kind in ("query", "data", "rule", "store") else "data"), {"error": latest.get("error")}
    if isinstance(out.get("rows"), list):
        rows = out["rows"]
        cols = out.get("columns") or (list(rows[0].keys()) if rows and isinstance(rows[0], dict) else [])
        return "table", {"columns": cols, "rows": rows[:50], "row_count": out.get("row_count", len(rows)),
                         "truncated": bool(out.get("truncated")) or len(rows) > 50, "cell_id": cell["id"]}
    return "data", {"value": out}


def output_status(cell: dict[str, Any], running: bool) -> str:
    latest = cell.get("latest")
    if not latest:
        return "building" if running else "ready" if cell["kind"] == "note" else "building"
    if latest.get("status") == "needs_approval":
        return "waiting"
    if latest.get("status") == "error" or (latest.get("output") or {}).get("passed") is False:
        return "failed"
    return "ready"


def _items(content: dict[str, Any]) -> dict[str, dict[str, Any]] | None:
    items = content.get("items")
    if not isinstance(items, list):
        return None
    return {str(i.get("key")): i for i in items if isinstance(i, dict)}


def describe_change(old: dict[str, Any] | None, new: dict[str, Any]) -> str:
    """One line a person can read: what is different in ``new`` compared with ``old``."""
    if old is None:
        a = _items(new)
        if a is not None:
            return f"{len(a)} item{'s' if len(a) != 1 else ''}"
        if "row_count" in new:
            return f"{new['row_count']} row{'s' if new['row_count'] != 1 else ''}"
        return "first version"
    a, b = _items(old), _items(new)
    if a is not None and b is not None:
        added = [k for k in b if k not in a]
        gone = [k for k in a if k not in b]
        changed = [k for k in b if k in a and b[k] != a[k]]
        flips = [f"{b[k].get('title') or k}: {a[k].get('status')} → {b[k].get('status')}"
                 for k in changed if a[k].get("status") != b[k].get("status")]
        parts = ([f"{len(added)} added"] if added else []) + ([f"{len(gone)} removed"] if gone else [])
        if flips:
            parts.append("; ".join(flips[:3]) + (f" and {len(flips) - 3} more" if len(flips) > 3 else ""))
        elif changed:
            parts.append(f"{len(changed)} changed")
        return ", ".join(parts) or "no visible change"
    if "state" in new and old.get("state") != new.get("state"):
        return f"{old.get('state')} → {new.get('state')}"
    if "row_count" in new and "row_count" in (old or {}):
        if old["row_count"] != new["row_count"]:
            return f"{old['row_count']} → {new['row_count']} rows"
        return "same number of rows, different values"
    if "markdown" in new:
        return "text edited"
    if new.get("error") and not old.get("error"):
        return "now failing"
    if old.get("error") and not new.get("error"):
        return "no longer failing"
    return "updated"
