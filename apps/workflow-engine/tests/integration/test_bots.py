"""Bots that learn over HTTP: the roster and its derived status, what the project knows (versions, undo, search),
skills (versions, lock, revert, use counts), what a work used and learned (an answered question, a remembered output,
keep / discard / undo), routines (the schedule in words, a real run of a work), and search / ask.
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

import pytest

from .conftest import uniq
from .notebook_support import add, bank_db, nb_api, nb_engine, nb_project, new_notebook  # noqa: F401

pytestmark = pytest.mark.integration


def ok(r, status: int = 200) -> Any:
    assert r.status_code == status, r.text
    return r.json()


@pytest.fixture()
def project(nb_api) -> dict[str, Any]:  # noqa: F811
    """A fresh project per test, so counts and search results are exact."""
    return ok(nb_api.post("/projects", {"name": uniq("bots")}), 201)


def bots_of(api, project) -> dict[str, dict[str, Any]]:
    return {b["slug"]: b for b in ok(api.get(f"/projects/{project['id']}/bots"))}


def output(api, nb, type_: str, title: str, content: dict[str, Any]) -> str:
    return ok(api.post(f"/notebooks/{nb['id']}/outputs", {"type": type_, "title": title, "content": content}), 201)["id"]


def question(api, nb, body: str, output_id: str | None = None) -> dict[str, Any]:
    return ok(api.post(f"/notebooks/{nb['id']}/threads", {"kind": "question", "body": body, "output_id": output_id, "assignee": "bea"}), 201)


def learned(api, nb) -> dict[str, Any]:
    return ok(api.get(f"/notebooks/{nb['id']}/learned"))


def test_default_bots_are_created_once_and_status_follows_the_works(nb_api, project):  # noqa: F811
    api = nb_api
    first = ok(api.get(f"/projects/{project['id']}/bots"))
    assert [(b["name"], b["avatar"], b["status"], b["current"]) for b in first] == [
        ("UI tester", "apps", "idle", None), ("Data analyst", "data", "idle", None), ("Process analyst", "backend", "idle", None)]
    assert first[0]["role"] == "Walks a site and writes its tests" and first[0]["instructions"]
    assert first[0]["counts"] == {"works": 0, "skills": 0, "knows": 0, "routines": 0}
    assert [b["id"] for b in ok(api.get(f"/projects/{project['id']}/bots"))] == [b["id"] for b in first], "a second read creates nothing"

    made = ok(api.post(f"/projects/{project['id']}/bots", {"name": "UI tester", "role": "A second one", "by": "alice"}), 201)
    assert made["slug"] == "ui-tester-2" and made["state"] == "active" and made["created_by"] == "alice"
    ui = first[0]
    patched = ok(api.patch(f"/bots/{ui['id']}", {"core_notes": "Use the test user.", "state": "paused"}))
    assert (patched["core_notes"], patched["state"], patched["name"]) == ("Use the test user.", "paused", "UI tester")
    assert api.patch(f"/bots/{ui['id']}", {"core_notes": "x" * 2001}).status_code == 422
    access = [{"kind": "connection", "ref_id": "store", "label": "store.example (site)", "approval": "never"},
              {"kind": "login", "ref_id": "test-user", "label": "test user", "approval": "ask"}]
    assert ok(api.put(f"/bots/{ui['id']}/access", {"items": access})) == access
    assert ok(api.put(f"/bots/{ui['id']}/access", {"items": access[:1]})) == access[:1]

    # a work handed to the bot: its question makes the bot need you, its pages give the progress
    nb = new_notebook(api, project, title="Walk the store")
    assert ok(api.get(f"/notebooks/{nb['id']}/workspace"))["bot"] is None
    assert ok(api.put(f"/notebooks/{nb['id']}/bot", {"bot_id": ui["id"]})) == {"bot_id": ui["id"]}
    assert api.put(f"/notebooks/{nb['id']}/bot", {"bot_id": "bot_nope"}).status_code == 422
    pages = output(api, nb, "pages", "Pages", {"total": 5, "items": [{"key": "/", "title": "/", "summary": "Home", "status": "read"},
                                                                    {"key": "/cart", "title": "/cart", "status": "todo"}]})
    assert ok(api.get(f"/notebooks/{nb['id']}/workspace"))["bot"] == {"id": ui["id"], "name": "UI tester", "role": ui["role"], "avatar": "apps"}
    row = bots_of(api, project)["ui-tester"]
    assert (row["status"], row["open_questions"], row["counts"]["works"]) == ("idle", 0, 1)
    assert {k: row["current"][k] for k in ("id", "title", "status", "open_questions", "outputs", "progress")} == {
        "id": nb["id"], "title": "Walk the store", "status": "idle", "open_questions": 0, "outputs": 1, "progress": "1 of 5 pages"}
    question(api, nb, "Which login?", pages)
    detail = ok(api.get(f"/bots/{ui['id']}"))
    assert (detail["status"], detail["open_questions"], detail["current"]["status"], detail["access"]) == ("needs_you", 1, "needs_you", access[:1])
    assert [w["id"] for w in ok(api.get(f"/bots/{ui['id']}/works"))] == [nb["id"]]
    assert ok(api.put(f"/notebooks/{nb['id']}/bot", {"bot_id": None})) == {"bot_id": None}
    assert bots_of(api, project)["ui-tester"]["current"] is None

    born = ok(api.post(f"/projects/{project['id']}/notebooks", {"title": "Born with a bot", "bot_id": ui["id"]}), 201)
    assert learned(api, born)["bot"]["id"] == ui["id"]
    assert api.post(f"/projects/{project['id']}/notebooks", {"title": "x", "bot_id": "bot_nope"}).status_code == 422


def test_entry_lifecycle_versions_undo_and_search(nb_api, project):  # noqa: F811
    api = nb_api
    ui = bots_of(api, project)["ui-tester"]
    base = f"/projects/{project['id']}/memory"
    e = ok(api.post(base, {"subject": "site", "kind": "page", "title": "/cart", "text": "Quantity edit, promo code, totals", "bot_id": ui["id"],
                           "by": "alice"}), 201)
    assert (e["state"], e["version"], e["origin"], e["bot_name"], e["confirmed_by"], e["uses"]) == ("current", 1, "person", "UI tester", "alice", 0)
    assert bots_of(api, project)["ui-tester"]["counts"]["knows"] == 1
    assert api.post(base, {"subject": "nonsense", "kind": "fact", "title": "x", "text": "y", "by": "a"}).status_code == 422

    e2 = ok(api.patch(f"/memory/{e['id']}", {"text": "Quantity edit, promo code, totals, gift wrap", "by": "bob"}))
    assert e2["version"] == 2 and e2["text"].endswith("gift wrap")
    assert ok(api.patch(f"/memory/{e['id']}", {"text": e2["text"], "by": "bob"}))["version"] == 2, "nothing changed, no version"
    undone = ok(api.post(f"/memory/{e['id']}/undo", {"by": "alice"}))
    assert (undone["version"], undone["text"]) == (3, "Quantity edit, promo code, totals")
    versions = ok(api.get(f"/memory/{e['id']}/versions"))
    assert [(v["n"], v["text"].endswith("gift wrap"), v["by"], v["head"]) for v in versions] == [
        (3, False, "alice", True), (2, True, "bob", False), (1, False, "alice", False)]

    checked = ok(api.post(f"/memory/{e['id']}/checked", {"by": "alice"}))
    assert checked["checked_at"] and checked["version"] == 3

    # a proposed entry is kept or discarded; only a proposed one
    p1 = ok(api.post(base, {"subject": "data", "kind": "fact", "title": "Orders table", "text": "One row per order", "by": "bot", "by_kind": "bot",
                            "state": "proposed", "origin": "project_system"}), 201)
    p2 = ok(api.post(base, {"subject": "data", "kind": "fact", "title": "Refunds table", "text": "One row per refund", "by": "bot", "by_kind": "bot",
                            "state": "proposed"}), 201)
    assert p1["confirmed_by"] is None
    kept = ok(api.post(f"/memory/{p1['id']}/keep", {"by": "alice"}))
    assert (kept["state"], kept["confirmed_by"], kept["version"]) == ("current", "alice", 2)
    assert api.post(f"/memory/{p1['id']}/keep", {"by": "alice"}).status_code == 409
    assert ok(api.post(f"/memory/{p2['id']}/discard", {"by": "alice"}))["state"] == "forgotten"
    assert api.post(f"/memory/{p1['id']}/nonsense", {"by": "alice"}).status_code == 422

    # an out-of-date entry that a person checks is current again
    stale = ok(api.patch(f"/memory/{p1['id']}", {"state": "out_of_date", "by": "checker", "by_kind": "bot"}))
    assert stale["state"] == "out_of_date"
    assert ok(api.post(f"/memory/{p1['id']}/checked", {"by": "alice"}))["state"] == "current"

    # lists leave forgotten entries out unless asked; filters; search finds a path with or without its slash
    assert {x["title"] for x in ok(api.get(base))} == {"/cart", "Orders table"}
    assert [x["title"] for x in ok(api.get(base + "?state=forgotten"))] == ["Refunds table"]
    assert [x["title"] for x in ok(api.get(base + "?subject=data"))] == ["Orders table"]
    assert [x["title"] for x in ok(api.get(base + f"?bot={ui['id']}"))] == ["/cart"]
    for q in ("cart", "/cart", "promo code", "prom"):
        assert [x["title"] for x in ok(api.get(base, params={"q": q}))] == ["/cart"], q
    assert ok(api.get(base, params={"q": "zebra"})) == []

    forgotten = ok(api.post(f"/memory/{e['id']}/forget", {"by": "alice"}))
    assert forgotten["state"] == "forgotten" and api.post(f"/memory/{e['id']}/forget", {"by": "alice"}).status_code == 409
    assert ok(api.get(base, params={"q": "cart"})) == []
    assert ok(api.post(f"/memory/{e['id']}/undo", {"by": "alice"}))["state"] == "current", "forgetting can be undone"
    assert api.post(f"/memory/{p2['id']}/undo", {"by": "a"}).status_code == 200 and api.get("/memory/mem_nope/versions").status_code == 404


def test_skill_versions_lock_revert_and_use_counts(nb_api, project):  # noqa: F811
    api = nb_api
    ui = bots_of(api, project)["ui-tester"]
    base = f"/projects/{project['id']}/skills"
    sk = ok(api.post(base, {"bot_id": ui["id"], "name": "Walk a site", "description": "Visit every page", "body": "## Steps\n\n1. Open it", "by": "alice"}), 201)
    assert (sk["state"], sk["head_version"], sk["created_by_kind"], sk["bot_name"], sk["slug"], sk["kept_as"]) == (
        "active", 1, "person", "UI tester", "walk-a-site", None)
    assert (sk["uses"], sk["finished"], sk["failed"], sk["corrected"], sk["last_used_at"]) == (0, 0, 0, 0, None)
    assert api.post(base, {"bot_id": "bot_nope", "name": "x", "by": "a"}).status_code == 422

    assert ok(api.patch(f"/skills/{sk['id']}", {"description": "Visit every page once", "by": "alice"}))["head_version"] == 1, "no new body, no version"
    v2 = ok(api.patch(f"/skills/{sk['id']}", {"body": "## Steps\n\n1. Open it\n2. List the links", "change": "list the links", "by": "bob"}))
    assert v2["head_version"] == 2 and v2["description"] == "Visit every page once"

    assert ok(api.post(f"/skills/{sk['id']}/lock", {"by": "alice"}))["locked"] is True
    refused = api.patch(f"/skills/{sk['id']}", {"body": "changed", "by": "bob"})
    assert refused.status_code == 409 and refused.json()["detail"]["code"] == "skill_locked"
    assert api.post(f"/skills/{sk['id']}/revert", {"to": 1, "by": "bob"}).status_code == 409
    assert ok(api.patch(f"/skills/{sk['id']}", {"name": "Walk a whole site", "by": "bob"}))["name"] == "Walk a whole site", "a locked skill can be renamed"
    assert ok(api.post(f"/skills/{sk['id']}/unlock", {"by": "alice"}))["locked"] is False

    assert api.post(f"/skills/{sk['id']}/revert", {"to": 2, "by": "alice"}).status_code == 409
    assert api.post(f"/skills/{sk['id']}/revert", {"to": 9, "by": "alice"}).status_code == 404
    v3 = ok(api.post(f"/skills/{sk['id']}/revert", {"to": 1, "by": "alice"}))
    assert (v3["head_version"], v3["body"]) == (3, "## Steps\n\n1. Open it")
    assert [(v["n"], v["change"], v["by"], v["head"]) for v in ok(api.get(f"/skills/{sk['id']}/versions"))] == [
        (3, "back to v1", "alice", True), (2, "list the links", "bob", False), (1, "first version", "alice", False)]

    # a skill a bot wrote is a draft until a person approves it; pin, archive, restore
    draft = ok(api.post(base, {"bot_id": ui["id"], "name": "Log in", "body": "steps", "by": "UI tester", "by_kind": "bot"}), 201)
    assert (draft["state"], draft["created_by_kind"]) == ("draft", "bot")
    assert ok(api.post(f"/skills/{draft['id']}/approve", {"by": "alice"}))["state"] == "active"
    assert api.post(f"/skills/{draft['id']}/approve", {"by": "alice"}).status_code == 409
    assert ok(api.post(f"/skills/{draft['id']}/pin", {"by": "alice"}))["pinned"] is True
    assert [s["name"] for s in ok(api.get(base))] == ["Log in", "Walk a whole site"], "pinned first"
    assert ok(api.post(f"/skills/{draft['id']}/archive", {"by": "alice"}))["state"] == "archived"
    assert bots_of(api, project)["ui-tester"]["counts"]["skills"] == 1
    assert ok(api.post(f"/skills/{draft['id']}/restore", {"by": "alice"}))["state"] == "active"
    assert [s["id"] for s in ok(api.get(base + f"?bot={ui['id']}"))] == [draft["id"], sk["id"]] and ok(api.get(base + "?bot=bot_other")) == []

    # uses are counted from the works that used it
    nb = new_notebook(api, project, title="Walk the store")
    for outcome in ("finished", "finished", "corrected", "failed", None):
        use = ok(api.post(f"/notebooks/{nb['id']}/uses", {"ref_kind": "skill", "ref_id": sk["id"], "how": "followed", "outcome": outcome}), 201)
    assert (use["title"], use["how"], use["outcome"]) == ("Walk a whole site", "followed", None)
    assert api.post(f"/notebooks/{nb['id']}/uses", {"ref_kind": "skill", "ref_id": "skl_nope", "how": "followed"}).status_code == 422
    got = ok(api.get(f"/skills/{sk['id']}"))
    assert (got["uses"], got["finished"], got["failed"], got["corrected"]) == (5, 2, 1, 1) and got["last_used_at"]
    uses = ok(api.get(f"/skills/{sk['id']}/uses"))
    assert len(uses) == 5 and {(u["work_id"], u["work_title"], u["version"]) for u in uses} == {(nb["id"], "Walk the store", 3)}
    assert [u["outcome"] for u in uses] == [None, "failed", "corrected", "finished", "finished"]


def test_an_answered_question_is_remembered_as_a_decision(nb_api, nb_project, bank_db):  # noqa: F811
    api = nb_api
    data = bots_of(api, nb_project)["data-analyst"]
    nb = new_notebook(api, nb_project, title="Wires")
    ok(api.put(f"/notebooks/{nb['id']}/bot", {"bot_id": data["id"]}))
    t = question(api, nb, "Should bot-closed wires count?")
    assert learned(api, nb) == {"bot": {"id": data["id"], "name": "Data analyst", "role": data["role"], "avatar": "data"}, "used": [], "proposals": []}
    assert ok(api.post(f"/workspace-threads/{t['id']}/answer", {"answer": "Leave them out", "by": "bea"}))["state"] == "answered"

    [p] = learned(api, nb)["proposals"]
    assert (p["state"], p["target"], p["subject"], p["origin"], p["title"], p["text"], p["decided_by"], p["bot_id"], p["work_id"]) == (
        "kept", "knowledge", "decision", "person", "Should bot-closed wires count?", "Leave them out", "bea", data["id"], nb["id"])
    assert p["source"] == {"kind": "thread", "id": t["id"], "label": "bea answered a question"} and p["applied_ref"]["kind"] == "entry"
    [e] = ok(api.get(f"/projects/{nb_project['id']}/memory?subject=decision"))
    assert e["id"] == p["applied_ref"]["id"]
    assert (e["kind"], e["title"], e["text"], e["origin"], e["state"], e["confirmed_by"], e["from_thread_id"], e["from_work_id"], e["from_work_title"],
            e["bot_id"]) == ("decision", "Should bot-closed wires count?", "Leave them out", "person", "current", "bea", t["id"], nb["id"], "Wires",
                             data["id"])

    # undo forgets the entry; undoing twice is refused
    undone = ok(api.post(f"/learn-proposals/{p['id']}/undo", {"by": "bea"}))
    assert undone["state"] == "undone" and api.post(f"/learn-proposals/{p['id']}/undo", {"by": "bea"}).status_code == 409
    assert ok(api.get(f"/projects/{nb_project['id']}/memory?subject=decision")) == []
    assert [x["id"] for x in ok(api.get(f"/projects/{nb_project['id']}/memory?state=forgotten"))] == [e["id"]]

    # remember=false: answered, nothing learned
    t2 = question(api, nb, "Which account?")
    ok(api.post(f"/workspace-threads/{t2['id']}/answer", {"answer": "Skip", "by": "bea", "remember": False}))
    assert len(learned(api, nb)["proposals"]) == 1

    # Apply / Discard of a pending change is an approval, not knowledge
    wid = uniq("L").replace("-", "_")
    bank_db.query("INSERT INTO bank.wires VALUES (%s, 10, 'stuck', now())", (wid,))
    add(api, nb, "change", {"connection": "bank_rw", "table": "bank.wires", "key": {"wire_id": [wid]}, "set": {"status": "released"},
                            "reason": "test"}, title="Release the wire")
    run = ok(api.post(f"/notebooks/{nb['id']}/runs", {"triggered_by": "alice"}), 202)
    wait_until(lambda: ok(api.get(f"/notebook-runs/{run['id']}"))["status"] == "needs_you")
    apply_q = next(x for x in ok(api.get(f"/notebooks/{nb['id']}/workspace"))["threads"] if x["action"] == "apply_cell" and x["state"] == "open")
    assert bots_of(api, nb_project)["data-analyst"]["status"] == "needs_you"
    ok(api.post(f"/workspace-threads/{apply_q['id']}/answer", {"answer": "Discard", "by": "bea"}))
    assert len(learned(api, nb)["proposals"]) == 1 and ok(api.get(f"/projects/{nb_project['id']}/memory?subject=decision")) == []

    # forgetting a learned entry from the knowledge page marks its proposal undone in the work
    t3 = question(api, nb, "Round the amounts?")
    ok(api.post(f"/workspace-threads/{t3['id']}/answer", {"answer": "To two decimals", "by": "maya"}))
    p3 = learned(api, nb)["proposals"][0]
    assert p3["state"] == "kept"
    ok(api.post(f"/memory/{p3['applied_ref']['id']}/forget", {"by": "alice"}))
    assert learned(api, nb)["proposals"][0]["state"] == "undone"


def wait_until(done, timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if done():
            return
        time.sleep(0.1)
    raise AssertionError("timed out")


def test_remember_an_output_then_keep_discard_and_undo(nb_api, project):  # noqa: F811
    api = nb_api
    ui = bots_of(api, project)["ui-tester"]
    nb = new_notebook(api, project, title="Walk the store")
    ok(api.put(f"/notebooks/{nb['id']}/bot", {"bot_id": ui["id"]}))
    pages = output(api, nb, "pages", "Pages", {"total": 3, "items": [
        {"key": "/", "title": "/", "summary": "Home", "status": "read"}, {"key": "/cart", "title": "/cart", "summary": "Quantity edit, promo code", "status": "read"},
        {"key": "/pricing", "title": "/pricing", "status": "reading"}]})
    made = ok(api.post(f"/workspace-outputs/{pages}/remember", {"by": "alice"}))
    assert [(p["title"], p["text"], p["subject"], p["state"], p["origin"], p["target"], p["applied_ref"]) for p in made] == [
        ("/", "Home", "site", "proposed", "project_system", "knowledge", None),
        ("/cart", "Quantity edit, promo code", "site", "proposed", "project_system", "knowledge", None)]
    assert made[0]["source"] == {"kind": "output", "id": pages, "label": "Pages · v1"} and made[0]["bot_id"] == ui["id"]
    assert ok(api.post(f"/workspace-outputs/{pages}/remember", {"by": "alice"})) == [], "already proposed"
    assert ok(api.get(f"/projects/{project['id']}/memory")) == [], "a proposal is not knowledge until a person keeps it"

    kept = ok(api.post(f"/learn-proposals/{made[1]['id']}/keep", {"by": "alice"}))
    assert (kept["state"], kept["decided_by"], kept["applied_ref"]["kind"]) == ("kept", "alice", "entry") and kept["decided_at"]
    [e] = ok(api.get(f"/projects/{project['id']}/memory"))
    assert (e["id"], e["subject"], e["kind"], e["title"], e["text"], e["state"], e["origin"], e["bot_id"], e["from_work_id"], e["from_output_id"],
            e["confirmed_by"]) == (kept["applied_ref"]["id"], "site", "page", "/cart", "Quantity edit, promo code", "current", "project_system",
                                   ui["id"], nb["id"], pages, "alice")
    assert e["fingerprint"] and api.post(f"/learn-proposals/{made[1]['id']}/keep", {"by": "alice"}).status_code == 409
    assert ok(api.post(f"/learn-proposals/{made[0]['id']}/discard", {"by": "alice"}))["state"] == "discarded"
    assert api.post(f"/learn-proposals/{made[0]['id']}/undo", {"by": "alice"}).status_code == 409

    # a page read later and the discarded one are proposed; the kept one is not proposed again
    ok(api.put(f"/workspace-outputs/{pages}/content", {"content": {"total": 3, "items": [
        {"key": "/", "title": "/", "summary": "Home", "status": "read"}, {"key": "/cart", "title": "/cart", "summary": "Quantity edit, promo code", "status": "read"},
        {"key": "/pricing", "title": "/pricing", "summary": "One table of plans", "status": "read"}]}}))
    again = ok(api.post(f"/workspace-outputs/{pages}/remember", {"by": "alice"}))
    assert [(p["title"], p["source"]["label"]) for p in again] == [("/", "Pages · v2"), ("/pricing", "Pages · v2")]

    assert ok(api.post(f"/learn-proposals/{kept['id']}/undo", {"by": "bob"}))["state"] == "undone"
    assert ok(api.get(f"/projects/{project['id']}/memory")) == []
    assert [p["title"] for p in ok(api.post(f"/workspace-outputs/{pages}/remember", {"by": "alice"}))] == ["/cart"], "undone, so it can be proposed again"

    # the other output types
    claims = output(api, nb, "claims", "Workflows", {"items": [{"key": "refund", "title": "Refund a payment", "detail": "6 steps", "status": "differs",
                                                               "source": "refunds/approve.py:41"}]})
    [c] = ok(api.post(f"/workspace-outputs/{claims}/remember", {"by": "alice"}))
    assert (c["subject"], c["title"], c["text"]) == ("code", "Refund a payment", "6 steps. Against the docs: differs. Source: refunds/approve.py:41.")
    check = output(api, nb, "check", "Monday check", {"query": "SELECT 1", "threshold": "more than 30% are missing", "schedule": "Every Monday at 09:00"})
    [m] = ok(api.post(f"/workspace-outputs/{check}/remember", {"by": "alice"}))
    assert (m["subject"], m["title"]) == ("data", "Monday check") and "more than 30% are missing" in m["text"] and "SELECT 1" in m["text"]
    assert ok(api.get(f"/memory/{ok(api.post(f'/learn-proposals/{m['id']}/keep', {'by': 'alice'}))['applied_ref']['id']}/versions"))[0]["state"] == "current"
    assert [e["kind"] for e in ok(api.get(f"/projects/{project['id']}/memory"))] == ["metric"]
    table = output(api, nb, "table", "Fields", {"columns": ["field", "type"], "row_count": 2, "rows": [{"field": "_id", "type": "ObjectId"}, {"field": "x", "type": "int"}]})
    [f] = ok(api.post(f"/workspace-outputs/{table}/remember", {"by": "alice"}))
    assert f["text"].startswith("2 rows with the columns field, type.") and "field: _id, type: ObjectId" in f["text"]
    text = output(api, nb, "text", "Summary", {"markdown": "A small shop."})
    assert [(p["title"], p["text"]) for p in ok(api.post(f"/workspace-outputs/{text}/remember", {"by": "alice"}))] == [("Summary", "A small shop.")]
    cases = output(api, nb, "cases", "Tests", {"items": [{"key": "t1", "title": "Search works", "status": "passed"}]})
    assert ok(api.post(f"/workspace-outputs/{cases}/remember", {"by": "alice"})) == [], "test cases hold nothing to know"

    # a proposal written by a caller: a skill is created when it is kept, and archived when that is undone
    assert api.post(f"/notebooks/{nb['id']}/proposals", {"title": "No source", "text": "x"}).status_code == 422
    sp = ok(api.post(f"/notebooks/{nb['id']}/proposals", {"target": "skill", "title": "Check a promo code", "text": "## Steps\n\n1. Apply it",
                                                         "source": {"kind": "step", "id": "c4", "label": "Step 4"}}), 201)
    assert (sp["state"], sp["origin"], sp["source"]["label"]) == ("proposed", "bot", "Step 4")
    ref = ok(api.post(f"/learn-proposals/{sp['id']}/keep", {"by": "alice"}))["applied_ref"]
    skill = ok(api.get(f"/skills/{ref['id']}"))
    assert ref["kind"] == "skill" and (skill["name"], skill["state"], skill["created_by_kind"], skill["bot_id"]) == ("Check a promo code", "active", "bot", ui["id"])
    ok(api.post(f"/learn-proposals/{sp['id']}/undo", {"by": "alice"}))
    assert ok(api.get(f"/skills/{ref['id']}"))["state"] == "archived"


def test_the_learned_view_lists_what_a_work_used_once(nb_api, project):  # noqa: F811
    api = nb_api
    ui = bots_of(api, project)["ui-tester"]
    nb = new_notebook(api, project, title="Walk the store")
    assert learned(api, nb) == {"bot": None, "used": [], "proposals": []}
    e = ok(api.post(f"/projects/{project['id']}/memory", {"subject": "site", "kind": "login_hint", "title": "/account uses the test user", "text": "…",
                                                         "by": "alice"}), 201)
    sk = ok(api.post(f"/projects/{project['id']}/skills", {"bot_id": ui["id"], "name": "Walk a site", "body": "steps", "by": "alice"}), 201)
    ok(api.post(f"/notebooks/{nb['id']}/uses", {"ref_kind": "entry", "ref_id": e["id"], "how": "loaded"}), 201)
    ok(api.post(f"/notebooks/{nb['id']}/uses", {"ref_kind": "skill", "ref_id": sk["id"], "how": "followed", "outcome": "failed"}), 201)
    ok(api.post(f"/notebooks/{nb['id']}/uses", {"ref_kind": "skill", "ref_id": sk["id"], "how": "followed", "outcome": "finished"}), 201)
    used = learned(api, nb)["used"]
    assert [(u["ref_kind"], u["ref_id"], u["title"], u["how"], u["outcome"]) for u in used] == [
        ("skill", sk["id"], "Walk a site", "followed", "finished"), ("entry", e["id"], "/account uses the test user", "loaded", None)]
    assert used[0]["since"] == sk["created_at"] and used[1]["since"] == e["created_at"]
    assert ok(api.get(f"/projects/{project['id']}/memory"))[0]["uses"] == 1
    assert api.get("/notebooks/nb_nope/learned").status_code == 404


def test_routines_schedule_in_words_next_run_and_a_real_run(nb_api, nb_project):  # noqa: F811
    api = nb_api
    data = bots_of(api, nb_project)["data-analyst"]
    base = f"/projects/{nb_project['id']}/routines"
    nb = new_notebook(api, nb_project, title="Monday check")
    add(api, nb, "query", {"connection": "bank", "sql": "SELECT 1 AS one"})
    r = ok(api.post(base, {"name": "Monday missing-rate check", "bot_id": data["id"], "target_kind": "notebook", "target_ref": nb["id"],
                           "cron": "0 9 * * 1", "deliver": {"to": "inbox"}, "by": "alice", "schedule_text": "ignored", "live": False}), 201)
    assert (r["schedule_text"], r["live"], r["enabled"], r["bot_name"], r["deliver"], r["last_status"]) == (
        "Every Monday at 09:00", True, True, "Data analyst", {"to": "inbox"}, None)
    nxt = datetime.fromisoformat(r["next_run_at"])
    assert nxt > datetime.now() and (nxt.weekday(), nxt.hour, nxt.minute) == (0, 9, 0) and (nxt - datetime.now()).days < 7

    words = {"0 */2 * * *": "Every 2 hours", "*/15 * * * *": "Every 15 minutes", "30 7 * * *": "Every day at 07:30", "0 8 1 * *": "On the 1st of every month at 08:00",
             "0 9 * * 1-5": "Every weekday at 09:00", "0 9 * * 1,4": "Every Monday and Thursday at 09:00", "5 4 * 2 *": "5 4 * 2 *"}
    for cron, text in words.items():
        assert ok(api.patch(f"/routines/{r['id']}", {"cron": cron}))["schedule_text"] == text
    every = ok(api.patch(f"/routines/{r['id']}", {"every_seconds": 7200}))
    assert (every["schedule_text"], every["cron"], every["every_seconds"]) == ("Every 2 hours", None, 7200)
    assert 7190 < (datetime.fromisoformat(every["next_run_at"]) - datetime.now()).total_seconds() <= 7200
    assert api.patch(f"/routines/{r['id']}", {"cron": "not a cron"}).status_code == 422
    assert api.patch(f"/routines/{r['id']}", {"every_seconds": 5}).status_code == 422
    assert api.post(base, {"name": "x", "target_kind": "notebook", "target_ref": "nb_nope", "by": "a"}).status_code == 422
    paused = ok(api.patch(f"/routines/{r['id']}", {"enabled": False}))
    assert (paused["enabled"], paused["next_run_at"], paused["live"]) == (False, None, True)
    assert ok(api.patch(f"/routines/{r['id']}", {"enabled": True, "deliver": {"to": "email", "address": "a@example.com"}}))["deliver"] == {
        "to": "email", "address": "a@example.com"}

    # run now: a real run of the notebook; the routine run closes when the notebook run ends
    run = ok(api.post(f"/routines/{r['id']}/run", {"by": "alice"}))
    assert (run["status"], run["work_id"], run["finished_at"]) == ("running", nb["id"], None)
    wait_until(lambda: ok(api.get(f"/routines/{r['id']}/runs"))[0]["status"] != "running")
    [done] = ok(api.get(f"/routines/{r['id']}/runs"))
    assert (done["id"], done["status"], done["summary"], done["work_id"]) == (run["id"], "ok", "Finished (run 1)", nb["id"]) and done["finished_at"]
    full = ok(api.get(f"/notebooks/{nb['id']}"))
    assert (full["status"], full["runs"][0]["triggered_by"], full["runs"][0]["via_agent"]) == ("done", "alice", "routine")
    listed = next(x for x in ok(api.get(base + f"?bot={data['id']}")) if x["id"] == r["id"])
    assert (listed["last_status"], listed["last_summary"]) == ("ok", "Finished (run 1)") and listed["last_run_at"]
    assert bots_of(api, nb_project)["data-analyst"]["counts"]["routines"] == 1

    # a routine that does not point at a work is stored, not run, and says so
    stored = ok(api.post(base, {"name": "Docs drift", "target_kind": "work_request", "request": "Compare the docs", "every_seconds": 3600, "by": "alice"}), 201)
    assert (stored["live"], stored["schedule_text"], stored["bot_id"], stored["bot_name"]) == (False, "Every hour", None, None)
    skipped = ok(api.post(f"/routines/{stored['id']}/run", {"by": "alice"}))
    assert skipped["status"] == "skipped" and "only runs routines that point at a work" in skipped["summary"] and skipped["finished_at"]
    by_hand = ok(api.post(base, {"name": "By hand", "by": "alice"}), 201)
    assert (by_hand["schedule_text"], by_hand["next_run_at"], by_hand["live"]) == ("Only when started by hand", None, False)

    # history written by a caller
    ok(api.post(f"/routines/{stored['id']}/runs", {"status": "quiet", "summary": "Nothing new", "started_at": "2026-01-05T09:00:00"}), 201)
    assert [(x["status"], x["summary"]) for x in ok(api.get(f"/routines/{stored['id']}/runs"))] == [
        ("skipped", skipped["summary"]), ("quiet", "Nothing new")]
    assert ok(api.get(base))[1]["last_status"] == "skipped", "the newest run is the last one"


def test_the_scheduler_starts_a_due_routine(nb_api, nb_project):  # noqa: F811
    """A routine on a 60 second interval is fired by the engine's own tick (every 30 s), with nobody calling run."""
    api = nb_api
    nb = new_notebook(api, nb_project, title="Ticked")
    add(api, nb, "query", {"connection": "bank", "sql": "SELECT 1 AS one"})
    r = ok(api.post(f"/projects/{nb_project['id']}/routines", {"name": "Every minute", "target_kind": "notebook", "target_ref": nb["id"],
                                                              "every_seconds": 60, "by": "alice"}), 201)
    wait_until(lambda: any(x["status"] == "ok" for x in ok(api.get(f"/routines/{r['id']}/runs"))), timeout=125)
    assert ok(api.get(f"/notebooks/{nb['id']}"))["runs"][0]["triggered_by"] == "routine"
    ok(api.patch(f"/routines/{r['id']}", {"enabled": False}))


def test_search_and_ask(nb_api, project):  # noqa: F811
    api = nb_api
    bots = bots_of(api, project)
    ui, data = bots["ui-tester"], bots["data-analyst"]
    nb = new_notebook(api, project, title="Walk the store")
    ok(api.put(f"/notebooks/{nb['id']}/bot", {"bot_id": ui["id"]}))
    pages = output(api, nb, "pages", "Pages", {"total": 1, "items": [{"key": "/cart", "title": "/cart", "summary": "Quantity edit, promo code, totals", "status": "read"}]})
    t = question(api, nb, "Which login should the checkout walk use?", pages)
    ok(api.post(f"/workspace-threads/{t['id']}/answer", {"answer": "The staging account", "by": "bea", "remember": False}))
    e = ok(api.post(f"/projects/{project['id']}/memory", {"subject": "site", "kind": "fact", "title": "Promo codes", "text": "SAVE10 gives ten percent off",
                                                         "bot_id": data["id"], "by": "alice"}), 201)
    sk = ok(api.post(f"/projects/{project['id']}/skills", {"bot_id": ui["id"], "name": "Check a promo code", "description": "End to end",
                                                          "body": "## Steps\n\n1. Apply the promo code", "by": "alice"}), 201)
    gone = ok(api.post(f"/projects/{project['id']}/memory", {"subject": "site", "kind": "fact", "title": "Promo banner", "text": "old", "by": "alice"}), 201)
    ok(api.post(f"/memory/{gone['id']}/forget", {"by": "alice"}))

    hits = ok(api.get(f"/projects/{project['id']}/search", params={"q": "promo code"}))
    assert [(h["kind"], h["id"]) for h in hits] == [("entry", e["id"]), ("skill", sk["id"]), ("output", pages)], "a known fact first; nothing forgotten"
    assert all(h["rank"] > 0 and h["snippet"] for h in hits) and hits[0]["rank"] >= hits[1]["rank"] >= hits[2]["rank"]
    assert (hits[0]["title"], hits[0]["snippet"], hits[0]["bot_id"], hits[0]["work_id"]) == ("Promo codes", "SAVE10 gives ten percent off", data["id"], None)
    assert (hits[2]["title"], hits[2]["snippet"], hits[2]["work_id"], hits[2]["work_title"], hits[2]["output_id"], hits[2]["bot_id"]) == (
        "Pages", "Quantity edit, promo code, totals", nb["id"], "Walk the store", pages, ui["id"])

    [answer] = ok(api.get(f"/projects/{project['id']}/search", params={"q": "staging account"}))
    assert (answer["kind"], answer["id"], answer["title"], answer["snippet"], answer["work_id"], answer["output_id"]) == (
        "answer", t["id"], "Which login should the checkout walk use?", "The staging account", nb["id"], pages)
    assert ok(api.get(f"/projects/{project['id']}/search", params={"q": "zebra"})) == [] and ok(api.get(f"/projects/{project['id']}/search")) == []

    # ask: no model, so no answer; a sentence still finds its sources
    asked = ok(api.post(f"/projects/{project['id']}/ask", {"q": "How much does the SAVE10 voucher take off?", "by": "alice"}))
    assert (asked["ai"], asked["answer"], asked["status"], asked["suggest_bot_id"]) == (False, None, "partly", data["id"])
    assert asked["sources"][0]["id"] == e["id"]
    nothing = ok(api.post(f"/projects/{project['id']}/ask", {"q": "zebra crossing", "by": "alice"}))
    assert nothing == {"status": "unknown", "answer": None, "ai": False, "sources": [], "suggest_bot_id": ui["id"]}


def test_a_bot_only_starts_the_use_cases_the_platform_gave_it(nb_api, nb_project, bank_db):  # noqa: F811
    api = nb_api
    data = bots_of(api, nb_project)["data-analyst"]
    cases = {u["key"]: u for u in data["use_cases"]}
    assert list(cases) == ["stuck-payments", "missing-codes", "explain-table"]
    assert cases["stuck-payments"]["available"] and cases["stuck-payments"]["writes"] and not cases["missing-codes"]["writes"]
    assert not cases["explain-table"]["available"] and cases["explain-table"]["unavailable_reason"]

    start = lambda **body: api.post(f"/bots/{data['id']}/start", {"by": "bea", **body})  # noqa: E731
    assert start(use_case="anything-else", connection="bank").status_code == 404
    assert start(use_case="explain-table", connection="bank").status_code == 409
    assert start(use_case="stuck-payments").status_code == 422
    assert start(use_case="stuck-payments", connection="bank").status_code == 422  # read-only, and it proposes a change

    made = ok(start(use_case="stuck-payments", connection="bank_rw"), 201)
    assert made["run_id"] and made["bot"] == "Data analyst"
    for _ in range(60):
        cur = bots_of(api, nb_project)["data-analyst"]["current"]
        if cur and cur["status"] in ("needs_you", "done", "failed"):
            break
        time.sleep(0.5)
    assert (cur["id"], cur["title"], cur["status"]) == (made["notebook_id"], "Stuck payments check", "needs_you")
    # reading the work turns its steps into outputs, and the pending change into a question for a person
    ws = ok(api.get(f"/notebooks/{made['notebook_id']}/workspace"))
    assert len(ws["outputs"]) == 4 and [t["kind"] for t in ws["threads"] if t["state"] == "open"] == ["question"]
    assert bots_of(api, nb_project)["data-analyst"]["status"] == "needs_you"

    ok(api.patch(f"/bots/{data['id']}", {"state": "paused"}))
    assert start(use_case="stuck-payments", connection="bank_rw").status_code == 409
