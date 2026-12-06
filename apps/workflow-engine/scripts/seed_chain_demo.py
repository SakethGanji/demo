"""Demo of a chain of roles on one work: the process analyst lists the processes, the UI tester tests each one in the
site, the data analyst checks what landed in the data. Written through the API an agent would use, so it shows what
the screen displays for a chain; the engine cannot run a chain by itself yet (it needs the agent).

Run:  python scripts/seed_chain_demo.py [http://localhost:8000] [project]
"""

from __future__ import annotations

import json
import sys
import urllib.request
from typing import Any

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/") + "/api"
PROJECT = sys.argv[2] if len(sys.argv) > 2 else "default"


def call(method: str, path: str, body: dict | None = None) -> Any:
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read() or b"{}")


def main() -> str:
    bots = {b["slug"]: b["id"] for b in call("GET", f"/projects/{PROJECT}/bots")}
    chain = call("GET", f"/projects/{PROJECT}/chains")[0]
    nb = call("POST", f"/projects/{PROJECT}/notebooks", {"title": chain["title"], "description": chain["description"], "created_by": "you"})["id"]
    call("PUT", f"/notebooks/{nb}/bot", {"bot_id": bots["process-mapper"]})

    def out(type_: str, title: str, content: dict) -> str:
        return call("POST", f"/notebooks/{nb}/outputs", {"type": type_, "title": title, "content": content, "by": "agent"})["id"]

    first = call("GET", f"/notebooks/{nb}/workspace")["phases"][0]
    call("PATCH", f"/workspace-phases/{first['id']}", {"bot_id": bots["process-mapper"], "title": "Map the processes"})
    out("claims", "Workflows", {"items": [
        {"key": "refund", "title": "Refund a payment", "detail": "6 steps · customer asks, agent checks, money goes back", "status": "differs", "source": "refunds/approve.py:41", "sure": 3},
        {"key": "retry", "title": "Retry a failed card", "detail": "5 steps · 3 tries over 7 days", "status": "differs", "source": "dunning/retry.py:88", "sure": 2},
        {"key": "invoice", "title": "Send the monthly invoice", "detail": "4 steps · on the 1st, per account", "status": "matches", "source": "invoicing/monthly.py:12", "sure": 3},
        {"key": "dispute", "title": "Chargeback dispute", "detail": "8 steps · bank notice to outcome", "status": "matches", "source": "disputes/flow.py:30", "sure": 3}]})

    call("POST", f"/notebooks/{nb}/phases", {"request": "Test each process through the site, following the steps in Workflows.", "by": "you",
                                              "bot_id": bots["ui-tester"], "title": "Test each one in the site"})
    out("cases", "Test cases", {"items": [
        {"key": "t1", "title": "Refund of 150 is approved without a manager", "status": "passed", "method": "Refund a payment"},
        {"key": "t2", "title": "Refund of 320 is approved without a manager", "status": "failed", "detail": "waits for the refunds manager", "method": "Refund a payment"},
        {"key": "t3", "title": "A failed card shows “retry 1 of 3” on the account page", "status": "passed", "method": "Retry a failed card"},
        {"key": "t4", "title": "Monthly invoice can be downloaded on the 1st", "status": "passed", "method": "Send the monthly invoice"},
        {"key": "t5", "title": "A dispute can be opened from the payment page", "status": "not_run", "detail": "needs a test payment with a chargeback", "method": "Chargeback dispute"}]})

    call("POST", f"/notebooks/{nb}/phases", {"request": "For each test, check the rows it should have written.", "by": "you",
                                              "bot_id": bots["data-analyst"], "title": "Check what landed in the data"})
    out("table", "Data checks", {"columns": ["process", "test", "expected row", "found"], "row_count": 4, "rows": [
        {"process": "Refund a payment", "test": "150, no manager", "expected row": "refunds.status = approved", "found": "yes"},
        {"process": "Refund a payment", "test": "320, no manager", "expected row": "refunds.status = approved", "found": "no · status = waiting"},
        {"process": "Retry a failed card", "test": "retry 1 of 3", "expected row": "retries.attempt = 1", "found": "yes"},
        {"process": "Send the monthly invoice", "test": "download on the 1st", "expected row": "invoices.sent_at on the 1st", "found": "yes"}]})
    diff = out("compare", "Differences", {"items": [
        {"key": "limit", "title": "Refund a payment · auto-approval limit", "doc": "Refunds up to 500 are approved automatically.",
         "doc_source": "Process handbook › Refunds › §2.1", "code": "The site held a refund of 320 for the refunds manager, and the row stayed “waiting”.",
         "code_source": "Test t2 · refunds table", "example": "The code sets the limit at 200 (refunds/approve.py:41). The site and the data agree with the code, not the doc.", "sure": 3},
        {"key": "tries", "title": "Retry a failed card · number of tries", "doc": "A failed card is retried 4 times over 10 days.",
         "doc_source": "Process handbook › Dunning › §1", "code": "The account page shows “retry 1 of 3”, and no card has a 4th attempt in the data.",
         "code_source": "Test t3 · retries table", "example": "Checked against 1,412 retries last month", "sure": 3}]})
    call("POST", f"/notebooks/{nb}/threads", {"kind": "question", "body": "The doc says 500, the site and the data say 200. Which is intended?", "output_id": diff,
                                               "item_key": "limit", "options": ["The doc is right", "The site is right"], "assignee": "bea", "by": "agent"})
    return nb


if __name__ == "__main__":
    print(main())
