"""The workspace layer over HTTP: outputs projected from cells, versions only when something changed, per-person
"changed since you looked", undo, questions from a pending change (answering applies it), notes, phases, the inbox.
Writes are re-read from the bank DB.
"""

from __future__ import annotations

from typing import Any

import pytest

from .conftest import uniq
from .notebook_support import add, bank_db, nb_api, nb_engine, nb_project, new_notebook, run_and_wait  # noqa: F401

pytestmark = pytest.mark.integration


def ws(api, nb, viewer: str | None = "alice") -> dict[str, Any]:
    r = api.get(f"/notebooks/{nb['id']}/workspace" + (f"?viewer={viewer}" if viewer else ""))
    assert r.status_code == 200, r.text
    return r.json()


def out_for(view: dict[str, Any], cell: dict[str, Any]) -> dict[str, Any]:
    return next(o for o in view["outputs"] if o["key"] == f"cell:{cell['id']}")


def test_cells_become_outputs_and_a_version_is_written_only_when_content_changes(nb_api, nb_project, bank_db):  # noqa: F811
    api = nb_api
    nb = new_notebook(api, nb_project, description="Which wires are stuck?")
    q = add(api, nb, "query", {"connection": "bank", "sql": "SELECT wire_id, status FROM bank.wires WHERE wire_id LIKE 'W%' ORDER BY wire_id"},
            title="Wires")
    v = ws(api, nb)
    assert [p["request"] for p in v["phases"]] == ["Which wires are stuck?"]
    o = out_for(v, q)
    assert (o["type"], o["title"], o["status"], o["head_version"], o["content"]) == ("table", "Wires", "building", 0, None)

    run_and_wait(api, nb)
    o = out_for(ws(api, nb), q)
    assert o["status"] == "ready" and o["head_version"] == 1 and o["changed"] is True
    assert o["content"]["row_count"] == 3 and o["content"]["columns"] == ["wire_id", "status"]

    run_and_wait(api, nb)  # same rows: no new version
    assert out_for(ws(api, nb), q)["head_version"] == 1

    bank_db.query("INSERT INTO bank.wires VALUES (%s, 5, 'stuck', now())", ("W9" + uniq("x"),))
    run_and_wait(api, nb)
    o = out_for(ws(api, nb), q)
    assert o["head_version"] == 2 and o["change"] == "3 → 4 rows"
    hist = api.get(f"/workspace-outputs/{o['id']}/versions").json()
    assert [(h["n"], h["change"], h["head"]) for h in hist] == [(2, "3 → 4 rows", True), (1, "3 rows", False)]
    assert hist[0]["cause"].startswith("run ")
    assert api.get(f"/workspace-outputs/{o['id']}/versions/1").json()["content"]["row_count"] == 3
    assert any(e["kind"] == "output" and "v2" in e["text"] for e in ws(api, nb)["events"])


def test_changed_is_per_person(nb_api, nb_project):  # noqa: F811
    api = nb_api
    nb = new_notebook(api, nb_project)
    q = add(api, nb, "query", {"connection": "bank", "sql": "SELECT 1 AS one"})
    run_and_wait(api, nb)
    o = out_for(ws(api, nb, "alice"), q)
    assert o["changed"] is True
    assert api.post(f"/workspace-outputs/{o['id']}/seen", {"user": "alice"}).json() == {"seen_version": 1}
    assert out_for(ws(api, nb, "alice"), q)["changed"] is False
    assert out_for(ws(api, nb, "bob"), q)["changed"] is True
    assert out_for(ws(api, nb, None), q)["changed"] is False  # nobody is looking


def test_a_downstream_output_records_its_source_and_goes_stale(nb_api, nb_project):  # noqa: F811
    api = nb_api
    nb = new_notebook(api, nb_project)
    src = add(api, nb, "query", {"connection": "bank", "sql": "SELECT wire_id FROM bank.wires WHERE status = 'sent'"}, title="Sent wires")
    dep = add(api, nb, "query", {"connection": "bank", "sql": "SELECT wire_id, amount FROM bank.wires WHERE wire_id = ANY(%(ids)s)",
                                 "params": {"ids": "{{cells.c1.rows.wire_id}}"}}, title="Their amounts")
    run_and_wait(api, nb)
    v = ws(api, nb)
    d = out_for(v, dep)
    assert d["sources"] == [{"output_id": out_for(v, src)["id"], "title": "Sent wires", "version": 1, "head_version": 1, "stale": False}]
    assert d["stale"] is False
    r = api.patch(f"/notebook-cells/{src['id']}", {"spec": {"connection": "bank", "sql": "SELECT wire_id FROM bank.wires WHERE status = 'stuck'"}})
    assert r.status_code == 200, r.text
    assert out_for(ws(api, nb), dep)["stale"] is True, "the source cell was edited after this output was built"
    run_and_wait(api, nb)
    d = out_for(ws(api, nb), dep)
    assert d["stale"] is False and d["sources"][0]["version"] == 2


def test_http_cells_share_one_test_cases_output(nb_api, nb_engine, nb_project):  # noqa: F811
    api = nb_api
    nb = new_notebook(api, nb_project)
    add(api, nb, "http", {"method": "GET", "url": f"{nb_engine.base_url}/api/notebook-templates", "expect": {"status": 200}}, title="Templates load")
    add(api, nb, "http", {"method": "GET", "url": f"{nb_engine.base_url}/api/notebooks/nope", "expect": {"status": 200}}, title="Missing notebook")
    run_and_wait(api, nb, continue_on_fail=True)
    v = ws(api, nb)
    cases = [o for o in v["outputs"] if o["type"] == "cases"]
    assert len(cases) == 1 and len(v["outputs"]) == 1
    assert [(i["title"], i["status"]) for i in cases[0]["content"]["items"]] == [("Templates load", "passed"), ("Missing notebook", "failed")]
    assert cases[0]["status"] == "failed"


def test_a_pending_change_is_a_question_and_answering_apply_writes_it(nb_api, nb_project, bank_db):  # noqa: F811
    api = nb_api
    wid = uniq("Q").replace("-", "_")
    bank_db.query("INSERT INTO bank.wires VALUES (%s, 10, 'stuck', now())", (wid,))
    nb = new_notebook(api, nb_project, created_by="alice")
    ch = add(api, nb, "change", {"connection": "bank_rw", "table": "bank.wires", "key": {"wire_id": [wid]},
                                 "set": {"status": "released"}, "reason": "test"}, title="Release the wire")
    assert run_and_wait(api, nb, triggered_by="alice")["status"] == "needs_you"
    v = ws(api, nb)
    o = out_for(v, ch)
    assert o["status"] == "waiting" and o["content"]["state"] == "pending" and o["open_questions"] == 1
    q = next(t for t in v["threads"] if t["kind"] == "question" and t["state"] == "open")
    assert (q["output_id"], q["options"], q["assignee"], q["action"]) == (o["id"], ["Apply", "Discard"], "alice", "apply_cell")
    assert len([t for t in ws(api, nb)["threads"] if t["kind"] == "question"]) == 1, "reading twice asks once"
    inbox = api.get(f"/projects/{nb_project['id']}/workspace/inbox?assignee=alice").json()
    assert q["id"] in [t["id"] for t in inbox] and api.get(f"/projects/{nb_project['id']}/workspace/inbox?assignee=nobody").json() == []

    assert api.post(f"/workspace-threads/{q['id']}/answer", {"answer": "maybe", "by": "bob"}).status_code == 422
    assert bank_db.query("SELECT status FROM bank.wires WHERE wire_id = %s", (wid,)) == [("stuck",)]
    r = api.post(f"/workspace-threads/{q['id']}/answer", {"answer": "Apply", "by": "bob"})
    assert r.status_code == 200, r.text
    assert r.json()["state"] == "answered" and r.json()["answered_by"] == "bob"
    assert bank_db.query("SELECT status FROM bank.wires WHERE wire_id = %s", (wid,)) == [("released",)]
    assert api.post(f"/workspace-threads/{q['id']}/answer", {"answer": "Apply", "by": "bob"}).status_code == 409
    o = out_for(ws(api, nb), ch)
    assert o["content"]["state"] == "applied" and o["open_questions"] == 0 and o["change"] == "pending → applied"


def test_own_outputs_versions_and_undo(nb_api, nb_project):  # noqa: F811
    api = nb_api
    nb = new_notebook(api, nb_project)
    r = api.post(f"/notebooks/{nb['id']}/outputs", {"type": "text", "title": "Summary", "key": "summary", "content": {"markdown": "one"}, "by": "agent"})
    assert r.status_code == 201, r.text
    oid = r.json()["id"]
    assert api.post(f"/notebooks/{nb['id']}/outputs", {"type": "text", "title": "Again", "key": "summary", "content": {}}).status_code == 409
    assert api.put(f"/workspace-outputs/{oid}/content", {"content": {"markdown": "two"}, "cause": "your note", "by": "alice"}).json()["head_version"] == 2
    assert api.put(f"/workspace-outputs/{oid}/content", {"content": {"markdown": "two"}, "by": "alice"}).json()["head_version"] == 2, "same content, no version"
    assert api.post(f"/workspace-outputs/{oid}/revert", {"to": 2, "by": "alice"}).status_code == 409
    assert api.post(f"/workspace-outputs/{oid}/revert", {"to": 9, "by": "alice"}).status_code == 404
    assert api.post(f"/workspace-outputs/{oid}/revert", {"to": 1, "by": "alice"}).json()["head_version"] == 3
    o = next(o for o in ws(api, nb)["outputs"] if o["id"] == oid)
    assert o["content"] == {"markdown": "one"}
    hist = api.get(f"/workspace-outputs/{oid}/versions").json()
    assert [(h["n"], h["cause"]) for h in hist] == [(3, "undo to v1"), (2, "your note"), (1, None)]
    assert ws(api, nb)["outputs"][0]["id"] == oid, "it survives a sync: it has no source cell"


def test_notes_questions_reassign_and_phases(nb_api, nb_project):  # noqa: F811
    api = nb_api
    nb = new_notebook(api, nb_project, title="Look at wires")
    q = add(api, nb, "query", {"connection": "bank", "sql": "SELECT 1 AS one"})
    oid = out_for(ws(api, nb), q)["id"]
    n = api.post(f"/notebooks/{nb['id']}/threads", {"kind": "note", "body": "Leave out sent wires", "output_id": oid, "by": "alice"})
    assert n.status_code == 201 and n.json()["state"] == "open"
    t = api.post(f"/notebooks/{nb['id']}/threads", {"kind": "question", "body": "Which account?", "output_id": oid,
                                                   "options": ["Test user", "Skip"], "assignee": "bea", "by": "agent"}).json()
    assert api.post(f"/notebooks/{nb['id']}/threads", {"kind": "question", "body": "x", "apply": True}).status_code == 422
    assert out_for(ws(api, nb), q)["status"] == "waiting"
    assert api.post(f"/workspace-threads/{t['id']}/reassign", {"assignee": "maya", "by": "bea"}).json()["assignee"] == "maya"
    a = api.post(f"/workspace-threads/{t['id']}/answer", {"answer": "Neither, use the staging login", "by": "maya"}).json()
    assert a["state"] == "answered" and a["answer"] == "Neither, use the staging login"
    assert api.post(f"/workspace-threads/{n.json()['id']}/answer", {"answer": "x"}).status_code == 422

    ph = api.post(f"/notebooks/{nb['id']}/phases", {"request": "Now count them by status", "bench": "data", "by": "alice"})
    assert ph.status_code == 201 and ph.json()["n"] == 2
    q2 = add(api, nb, "query", {"connection": "bank", "sql": "SELECT status, count(*) FROM bank.wires GROUP BY 1"})
    v = ws(api, nb)
    assert [(p["n"], p["request"], p["outputs"]) for p in v["phases"]] == [(1, "Look at wires", 1), (2, "Now count them by status", 1)]
    assert out_for(v, q2)["phase_id"] == v["phases"][1]["id"] and out_for(v, q)["phase_id"] == v["phases"][0]["id"]
    kinds = [e["kind"] for e in v["events"]]
    assert {"note", "question", "answer", "phase"} <= set(kinds)


def test_a_deleted_cell_hides_its_output_and_deleting_the_notebook_removes_everything(nb_api, nb_project):  # noqa: F811
    api = nb_api
    nb = new_notebook(api, nb_project)
    q = add(api, nb, "query", {"connection": "bank", "sql": "SELECT 1 AS one"})
    run_and_wait(api, nb)
    oid = out_for(ws(api, nb), q)["id"]
    assert api.delete(f"/notebook-cells/{q['id']}").status_code == 204
    assert ws(api, nb)["outputs"] == []
    assert len(api.get(f"/workspace-outputs/{oid}/versions").json()) == 1, "history is kept"
    assert api.delete(f"/notebooks/{nb['id']}").status_code == 204
    assert api.get(f"/workspace-outputs/{oid}/versions").status_code == 404
    assert api.get(f"/notebooks/{nb['id']}/workspace").status_code == 404


def test_caller_written_output_types_are_stored_and_versioned(nb_api, nb_project):  # noqa: F811
    api = nb_api
    nb = new_notebook(api, nb_project)
    made = {}
    for typ, content in [("pages", {"total": 2, "items": [{"key": "/", "title": "/", "summary": "Home", "status": "read"}]}),
                         ("chart", {"unit": "%", "series": [{"label": "w1", "value": 9}]}),
                         ("check", {"query": "SELECT 1", "threshold": "over 30%", "schedule": "Mondays 09:00", "state": "off", "backtest": []}),
                         ("claims", {"items": [{"key": "refund", "title": "Refund a payment", "status": "differs"}]}),
                         ("compare", {"items": [{"key": "limit", "title": "Limit", "doc": "500", "code": "200"}]}),
                         ("edits", {"items": [{"key": "e1", "page": "Dunning", "before": "4", "after": "3", "status": "draft"}]}),
                         ("answers", {"items": [{"key": "q1", "question": "Who approves?", "answer": "Refunds managers"}]})]:
        r = api.post(f"/notebooks/{nb['id']}/outputs", {"type": typ, "title": typ.title(), "key": typ, "content": content})
        assert r.status_code == 201, r.text
        made[typ] = r.json()["id"]
    assert api.post(f"/notebooks/{nb['id']}/outputs", {"type": "nonsense", "title": "x", "content": {}}).status_code == 422
    v = ws(api, nb)
    assert [o["type"] for o in v["outputs"]] == list(made)
    r = api.put(f"/workspace-outputs/{made['pages']}/content", {"by_kind": "agent", "content": {"total": 2, "items": [
        {"key": "/", "title": "/", "summary": "Home", "status": "read"}, {"key": "/cart", "title": "/cart", "summary": "Cart", "status": "read"}]}})
    assert r.json() == {"id": made["pages"], "head_version": 2, "change": "1 added"}
    r = api.put(f"/workspace-outputs/{made['claims']}/content", {"content": {"items": [{"key": "refund", "title": "Refund a payment", "status": "matches"}]}})
    assert r.json()["change"] == "Refund a payment: differs → matches"
    # a question can sit on one item of an output
    t = api.post(f"/notebooks/{nb['id']}/threads", {"kind": "question", "body": "Which is intended?", "output_id": made["compare"],
                                                   "item_key": "limit", "options": ["The doc is right", "The code is right"], "assignee": "bea"})
    assert t.status_code == 201 and t.json()["item_key"] == "limit"
