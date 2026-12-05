"""The workspace projection's pure functions: a cell becomes an output's content, and two versions get one line."""

from __future__ import annotations

from src.services.workspace import project as P


def _cell(kind, name="c1", latest=None, **kw):
    return {"id": f"cell_{name}", "name": name, "kind": kind, "title": kw.pop("title", None), "spec": kw.pop("spec", {}),
            "latest": latest, **kw}


def test_rows_become_a_table_capped_at_50():
    rows = [{"id": i} for i in range(80)]
    typ, content = P.cell_content(_cell("query", latest={"status": "success", "output": {"rows": rows, "row_count": 20000, "truncated": True}}))
    assert typ == "table"
    assert content["columns"] == ["id"] and len(content["rows"]) == 50
    assert content["row_count"] == 20000 and content["truncated"] is True


def test_a_cell_without_a_result_has_no_content_yet():
    assert P.cell_content(_cell("query")) == ("table", None)
    assert P.cell_content(_cell("browser")) == ("gallery", None)


def test_a_note_is_text_without_running():
    assert P.cell_content(_cell("note", spec={"markdown": "# hi"})) == ("text", {"markdown": "# hi"})


def test_pending_change_reads_as_pending():
    typ, content = P.cell_content(_cell("change", spec={"table": "bank.wires"},
                                        latest={"status": "needs_approval", "output": {"diff": [{"key": {"id": 1}}], "row_count": 1}}))
    assert typ == "change" and content["state"] == "pending" and content["row_count"] == 1


def test_http_cells_are_cases_with_pass_fail_and_reason():
    ok = _cell("http", "c1", title="List wires", latest={"status": "success", "ms": 12, "output": {"status": 200, "passed": True, "assertions": [{"label": "status is 200", "passed": True}]}})
    bad = _cell("http", "c2", latest={"status": "success", "output": {"status": 500, "passed": False, "assertions": [{"label": "status is 200", "passed": False, "message": "got 500"}]}})
    todo = _cell("http", "c3")
    items = P.cases_content([ok, bad, todo])["items"]
    assert [i["status"] for i in items] == ["passed", "failed", "not_run"]
    assert items[1]["detail"] == "got 500" and items[0]["title"] == "List wires" and items[2]["title"] == "API call c3"


def test_describe_change_names_what_flipped():
    a = {"items": [{"key": "c1", "title": "List", "status": "passed"}, {"key": "c2", "title": "Promo", "status": "passed"}]}
    b = {"items": [{"key": "c1", "title": "List", "status": "passed"}, {"key": "c2", "title": "Promo", "status": "failed"},
                   {"key": "c3", "title": "New", "status": "not_run"}]}
    assert P.describe_change(None, a) == "2 items"
    assert P.describe_change(a, b) == "1 added, Promo: passed → failed"
    assert P.describe_change({"row_count": 3}, {"row_count": 5}) == "3 → 5 rows"
    assert P.describe_change({"state": "pending"}, {"state": "applied"}) == "pending → applied"


def test_digest_ignores_key_order():
    assert P.digest({"a": 1, "b": [1, 2]}) == P.digest({"b": [1, 2], "a": 1})
    assert P.digest({"a": 1}) != P.digest({"a": 2})
