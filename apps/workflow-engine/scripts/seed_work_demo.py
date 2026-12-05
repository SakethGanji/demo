"""Load three demo pieces of work into a project, one per use case the Work screen has to cover:

1. UI test: walk a site, summarise it, write test cases          (pages, text, cases; a question on one page)
2. Data, as a chain of three phases: understand -> how often is it missing -> a Monday check
                                                                 (table, text, chart, check)
3. Code against documentation                                    (claims, compare, edits, answers; rulings for named people)

Nothing here runs an agent or touches a site, a database or a repository: the outputs are written through the same
API an agent would use (POST /notebooks/{id}/outputs, /threads, /phases), so this shows what the screen can display,
not what the engine can do by itself. Run:  python scripts/seed_work_demo.py [http://localhost:8000] [project]
"""

from __future__ import annotations

import json
import sys
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/") + "/api"
PROJECT = sys.argv[2] if len(sys.argv) > 2 else "default"


def post(path: str, body: dict) -> dict:
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read() or b"{}")


def work(title: str, request: str) -> str:
    return post(f"/projects/{PROJECT}/notebooks", {"title": title, "description": request, "created_by": "you"})["id"]


def out(nb: str, type_: str, title: str, content: dict, key: str | None = None) -> str:
    return post(f"/notebooks/{nb}/outputs", {"type": type_, "title": title, "content": content, "key": key, "by": "agent"})["id"]


def ask(nb: str, output_id: str, body: str, options: list[str], assignee: str, item_key: str | None = None) -> None:
    post(f"/notebooks/{nb}/threads", {"kind": "question", "body": body, "output_id": output_id, "item_key": item_key,
                                      "options": options, "assignee": assignee, "by": "agent"})


def ui_test() -> str:
    nb = work("Look over the store and write tests",
              "Take a look at store.example, go through each page and summarise it, then write test cases for all of them.")
    out(nb, "text", "Summary", {"markdown": "A small online shop: a catalogue with search and filters, a product page with variants, a cart, and a "
                                            "three-step checkout. Prices come from one table on `/pricing`. Account pages sit behind a login that "
                                            "it has not been able to pass yet.\n\n**Main flows**\n\n1. Browse → product → add to cart → checkout\n"
                                            "2. Search and filter the catalogue\n3. Sign in and see past orders (blocked by login)"})
    pages = out(nb, "pages", "Pages", {"total": 14, "items": [
        {"key": "/", "title": "/", "summary": "Hero, 6 featured products, newsletter form", "status": "read"},
        {"key": "/catalog", "title": "/catalog", "summary": "Grid with search, 4 filters, paging", "status": "read"},
        {"key": "/product", "title": "/product/:id", "summary": "Variants, stock, add to cart", "status": "read"},
        {"key": "/cart", "title": "/cart", "summary": "Quantity edit, promo code, totals", "status": "read"},
        {"key": "/pricing", "title": "/pricing", "status": "reading"},
        {"key": "/account", "title": "/account", "summary": "Needs a login", "status": "blocked"},
        {"key": "/checkout", "title": "/checkout", "status": "todo"},
        {"key": "/orders", "title": "/orders", "status": "todo"},
        {"key": "/help", "title": "/help", "status": "todo"}]})
    out(nb, "cases", "Test cases", {"items": [
        {"key": "t1", "title": "Search for “mug” shows only matching products", "status": "passed", "method": "/catalog"},
        {"key": "t2", "title": "Promo code SAVE10 lowers the total by 10%", "status": "failed", "detail": "total unchanged", "method": "/cart"},
        {"key": "t3", "title": "Adding an out-of-stock variant is blocked", "status": "passed", "method": "/product/:id"},
        {"key": "t4", "title": "Quantity 0 removes the line from the cart", "status": "not_run", "method": "/cart"},
        {"key": "t5", "title": "Filter by price keeps the search term", "status": "passed", "method": "/catalog"},
        {"key": "t6", "title": "Newsletter form rejects an address without @", "status": "not_run", "method": "/"}]})
    ask(nb, pages, "/account needs a login. Which account should it use?", ["Test user", "Skip this page"], "you", item_key="/account")
    return nb


def data_chain() -> str:
    nb = work("Missing resolution codes", "Connect to support-prod and help me understand the conversations collection.")
    out(nb, "table", "Fields", {"columns": ["field", "type", "filled", "example"], "row_count": 6, "rows": [
        {"field": "_id", "type": "ObjectId", "filled": "100%", "example": "65f1…a2c"},
        {"field": "channel", "type": "string", "filled": "100%", "example": "whatsapp"},
        {"field": "status", "type": "string", "filled": "100%", "example": "closed"},
        {"field": "closed_at", "type": "date", "filled": "83%", "example": "2026-11-30T14:02Z"},
        {"field": "closed_by", "type": "string", "filled": "83%", "example": "agent:maria"},
        {"field": "resolution_code", "type": "string", "filled": "69%", "example": "refund_issued"}]})
    out(nb, "text", "What this collection is", {"markdown": "48,210 conversations, one per customer contact. A conversation is **closed** by an agent or "
                                                            "a bot; closed ones are supposed to carry a `resolution_code`. About a third do not."})
    post(f"/notebooks/{nb}/phases", {"request": "How often is the resolution code missing, week by week?", "bench": "data", "by": "you"})
    weeks = [("13 Oct", 18), ("20 Oct", 20), ("27 Oct", 16), ("3 Nov", 22), ("10 Nov", 24), ("17 Nov", 58), ("24 Nov", 62), ("1 Dec", 66)]
    query = ('db.conversations.aggregate([\n  { $match: { status: "closed", closed_at: { $gte: weeksAgo(8) } } },\n'
             '  { $group: { _id: "$week", missing: { $sum: { $cond: [{ $not: "$resolution_code" }, 1, 0] } }, total: { $sum: 1 } } }\n])')
    out(nb, "chart", "Missing by week", {"unit": "%", "note": "Share of closed conversations with no resolution code. It tripled from 17 Nov.",
                                          "series": [{"label": w, "value": v, "flag": v > 30} for w, v in weeks], "query": query})
    out(nb, "table", "By channel", {"columns": ["channel", "closed", "missing"], "row_count": 3, "rows": [
        {"channel": "whatsapp", "closed": 2140, "missing": "71%"}, {"channel": "email", "closed": 3020, "missing": "9%"},
        {"channel": "phone", "closed": 1115, "missing": "12%"}]})
    post(f"/notebooks/{nb}/phases", {"request": "Check this every Monday and tell me when it is over 30%.", "bench": "data", "by": "you"})
    check = out(nb, "check", "Monday check", {"schedule": "Every Monday at 09:00", "threshold": "more than 30% are missing", "state": "off", "unit": "%",
                                              "backtest": [{"label": w, "value": v, "passed": v <= 30} for w, v in weeks], "query": query})
    ask(nb, check, "Should bot-closed conversations count? Leaving them out lowers WhatsApp from 71% to 64%.", ["Count them", "Leave them out"], "you")
    return nb


def process_map() -> str:
    nb = work("What does billing really do?", "Show me every workflow the billing code really implements and compare it with our process docs.")
    claims = out(nb, "claims", "Workflows", {"items": [
        {"key": "refund", "title": "Refund a payment", "detail": "6 steps · customer asks, agent checks, money goes back", "status": "differs", "source": "refunds/approve.py:41", "sure": 3},
        {"key": "invoice", "title": "Send the monthly invoice", "detail": "4 steps · on the 1st, per account", "status": "matches", "source": "invoicing/monthly.py:12", "sure": 3},
        {"key": "retry", "title": "Retry a failed card", "detail": "5 steps · 3 tries over 7 days", "status": "differs", "source": "dunning/retry.py:88", "sure": 2},
        {"key": "ledger", "title": "Export to the old ledger", "detail": "nightly file to finance · no run found in 90 days", "status": "undocumented", "source": "legacy/export.py:5", "sure": 1},
        {"key": "dispute", "title": "Chargeback dispute", "detail": "8 steps · bank notice to outcome", "status": "matches", "source": "disputes/flow.py:30", "sure": 3},
        {"key": "proration", "title": "Yearly plan proration", "detail": "documented on “Plan changes”", "status": "not_found", "source": "searched 312 files", "sure": 2}]})
    compare = out(nb, "compare", "Differences", {"items": [
        {"key": "limit", "title": "Refund a payment · step 3 · auto-approval limit", "doc": "Refunds up to 500 are approved automatically.",
         "doc_source": "Process handbook › Refunds › §2.1", "code": "Refunds under 200 are approved automatically; the rest wait for the refunds manager.",
         "code_source": "refunds/approve.py:41", "example": "Example: order 88213, refund 320, waited 2 days for approval", "sure": 3},
        {"key": "tries", "title": "Retry a failed card · step 2 · number of tries", "doc": "A failed card is retried 4 times over 10 days.",
         "doc_source": "Process handbook › Dunning › §1", "code": "A failed card is retried 3 times over 7 days, then the plan is paused.",
         "code_source": "dunning/retry.py:88", "example": "Checked against 1,412 retries last month: none had a 4th try", "sure": 3,
         "ruling": "The code is right; the 4th try was dropped in 2024.", "ruled_by": "maya"},
        {"key": "ledger", "title": "Export to the old ledger · whole workflow", "doc": "Nothing. No page mentions it.", "doc_source": "searched 41 pages",
         "code": "A nightly job writes a file for finance. It is behind a switch that looks turned off.", "code_source": "legacy/export.py:5",
         "example": "No run found in 90 days · could not confirm the switch in production", "sure": 1}]})
    out(nb, "edits", "Documentation", {"items": [
        {"key": "e1", "page": "Process handbook › Dunning › §1", "before": "A failed card is retried 4 times over 10 days.",
         "after": "A failed card is retried 3 times over 7 days, then the plan is paused.", "source": "dunning/retry.py:88", "owner": "priya", "status": "draft"},
        {"key": "e2", "page": "Process handbook › Refunds › new §2.4 “Customer email”",
         "after": "After the money is sent back, the customer gets an email with the amount and the expected arrival date.",
         "source": "refunds/notify.py:17", "owner": "bea", "status": "draft"}]})
    out(nb, "answers", "Questions", {"items": [
        {"key": "q1", "question": "What happens to a refund if the bank is down?", "by": "you", "on": "Refund a payment · step 4",
         "answer": "It is tried again every 15 minutes for 24 hours. After that it is marked “stuck” and nobody is told.",
         "sources": ["refunds/send.py:60", "jobs/retry_queue.py:12"], "sure": 2},
        {"key": "q2", "question": "Who can approve a refund over the limit?", "by": "bea", "on": "Refund a payment · step 3",
         "answer": "Anyone with the role “refunds_manager”. Today that is 3 people.", "sources": ["auth/roles.py:33"], "sure": 3}]})
    ask(nb, compare, "Which is intended: 200 or 500?", ["The doc is right", "The code is right"], "bea", item_key="limit")
    ask(nb, compare, "Is the old ledger export still used?", ["Still used", "Dead, remove it"], "maya", item_key="ledger")
    ask(nb, claims, "Documented, but not found in billing-service. Is it in another repository?", ["It was never built"], "you", item_key="proration")
    return nb


if __name__ == "__main__":
    for name, fn in (("ui-test", ui_test), ("data", data_chain), ("process-map", process_map)):
        print(name, fn())
