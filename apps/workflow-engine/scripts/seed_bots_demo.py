"""Load the "Bots that learn" demo into a project: three bots with their works, what the project knows, skills,
what each work used and learned, and routines.

It first makes sure the three demo works of ``seed_work_demo.py`` exist (and creates them through that script's own
functions when they do not), hands each to a bot, then writes everything else through the bots API
(``routes/bots.py``), the same calls the studio and an agent make. Nothing here runs an agent: this shows what the
screens can display. Safe to run again: things are found by name or title and only what is missing is created.

Run:  python scripts/seed_bots_demo.py [http://localhost:8000] [project]
Prints the ids and writes them to ``IDS_FILE`` for the people building the screens.
"""

from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))
import seed_work_demo as work_demo  # noqa: E402  (reads the same [base] [project] arguments)

BASE, PROJECT = work_demo.BASE, work_demo.PROJECT
IDS_FILE = Path("/tmp/claude-0/s/909262433444/scratchpad/bots-demo.json")
ME = "you"

# key -> (bot name, the title of its demo work, the seed_work_demo function that creates the work)
CAST = {"ui": ("UI tester", "Look over the store and write tests", work_demo.ui_test),
        "data": ("Data analyst", "Missing resolution codes", work_demo.data_chain),
        "map": ("Process analyst", "What does billing really do?", work_demo.process_map)}


def call(method: str, path: str, body: dict | None = None) -> Any:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read() or b"null")


def get(path: str) -> Any:
    return call("GET", path)


def post(path: str, body: dict | None = None) -> Any:
    return call("POST", path, body or {})


def skill_body(when: str, steps: list[str], pitfalls: list[str], verify: list[str]) -> str:
    """A skill in its four sections."""
    numbered = "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))
    bullets = lambda items: "\n".join(f"- {i}" for i in items)  # noqa: E731
    return f"## When to use\n\n{when}\n\n## Steps\n\n{numbered}\n\n## Pitfalls\n\n{bullets(pitfalls)}\n\n## How to verify\n\n{bullets(verify)}\n"


# -- bots and works ----------------------------------------------------------------------------------------------------
def bots_and_works() -> tuple[dict[str, str], dict[str, str]]:
    """The three bots (the roster creates them on first read) and their works, each work handed to its bot."""
    roster = {b["name"]: b["id"] for b in get(f"/projects/{PROJECT}/bots")}
    existing = {n["title"]: n["id"] for n in get(f"/projects/{PROJECT}/notebooks")}
    bots, works = {}, {}
    for key, (bot_name, title, create) in CAST.items():
        bots[key] = roster[bot_name]
        works[key] = existing.get(title) or create()
        call("PUT", f"/notebooks/{works[key]}/bot", {"bot_id": bots[key]})
    return bots, works


def outputs_of(work: str) -> dict[str, str]:
    """Output title -> id of a work."""
    return {o["title"]: o["id"] for o in get(f"/notebooks/{work}/workspace")["outputs"]}


def access_and_notes(bots: dict[str, str]) -> None:
    profile = {
        "ui": ("Use the test user for anything behind a login. Never place a real order: stop at the payment step.",
               [("connection", "store-example", "store.example (site)", "never"), ("login", "store-test-user", "store test user (login)", "ask")]),
        "data": ("Weeks start on Monday. “Missing” always means closed conversations with no resolution code.",
                 [("connection", "support-prod", "support-prod (read only)", "never")]),
        "map": ("Give the file and line for every step. When the docs and the code differ, ask which one is intended.",
                [("connection", "billing-service", "billing-service (repository)", "never"),
                 ("connection", "process-handbook", "Process handbook (docs)", "ask")]),
    }
    for key, (notes, access) in profile.items():
        call("PATCH", f"/bots/{bots[key]}", {"core_notes": notes})
        call("PUT", f"/bots/{bots[key]}/access", {"items": [{"kind": k, "ref_id": r, "label": lb, "approval": a} for k, r, lb, a in access]})


# -- what the project knows --------------------------------------------------------------------------------------------
def entries(bots: dict[str, str], works: dict[str, str], outs: dict[str, dict[str, str]]) -> dict[str, str]:
    """About fourteen entries across subjects and states. Returns title -> id of every one (old and new), and adds a
    second version to a few of the new ones. An entry is: who, subject, kind, title, text, then optional fields."""
    P, C, O = "project_system", "current", "from_output"
    wanted = [
        ("ui", "site", "page", "/cart", "Quantity edit, promo code, totals.", {"origin": P, O: "Pages"}),
        ("ui", "site", "page", "/catalog", "Grid with search, 4 filters, paging.", {
            "origin": P, O: "Pages", "edit": "Grid with search, 4 filters (price, colour, size, in stock), paging at 24 per page."}),
        ("ui", "site", "page", "/", "Hero, 6 featured products, newsletter form.", {"origin": P, O: "Pages"}),
        ("ui", "site", "login_hint", "/account uses the test user",
         "Sign in with the stored login “store test user”. Never use a real customer account.", {}),
        ("ui", "site", "page", "/pricing", "One table with every plan and price. The catalogue reads its prices from here.",
         {"origin": P, "state": "proposed", O: "Pages", "by_kind": "bot"}),
        ("ui", "site", "page", "/checkout has three steps",
         "Address, delivery, payment. The last walk found a fourth step (gift wrap) that was not there before.", {"origin": P, "state": "changed"}),
        ("data", "data", "fact", "conversations: one row per customer contact",
         "48,210 rows in support-prod. A conversation is closed by an agent or a bot; closed ones should carry a resolution_code.",
         {"origin": P, O: "Fields"}),
        ("data", "data", "metric", "Missing rate", "Share of closed conversations with no resolution_code, per week.", {
            "origin": P, O: "Missing by week",
            "edit": "Share of closed conversations with no resolution_code, per week (weeks start on Monday). Over 30% is worth a message."}),
        ("data", "data", "fact", "WhatsApp is where the codes go missing",
         "71% of closed WhatsApp conversations have no code, against 9% for email and 12% for phone. It tripled from 17 Nov.",
         {"origin": P, O: "By channel"}),
        ("data", "data", "fact", "closed_at is empty on 17% of rows",
         "Those are conversations that are still open. Filter on status = closed before counting anything by week.",
         {"origin": P, "state": "proposed", O: "Fields", "by_kind": "bot"}),
        ("map", "code", "fact", "Refunds under 200 are approved automatically",
         "refunds/approve.py:41. Anything higher waits for someone with the role refunds_manager (auth/roles.py:33).",
         {"origin": P, O: "Differences"}),
        ("map", "code", "fact", "A failed card is retried 3 times over 7 days",
         "dunning/retry.py:88. After the third try the plan is paused.",
         {"origin": P, O: "Workflows", "edit": "dunning/retry.py:88. After the third try the plan is paused. Checked against 1,412 retries: none had a 4th try."}),
        ("map", "docs", "fact", "The handbook says a failed card is retried 4 times",
         "Process handbook › Dunning › §1. The code stopped doing the 4th try in 2024; an edit to the page is drafted.",
         {"origin": P, "state": "out_of_date", O: "Documentation"}),
        ("ui", "decision", "decision", "Should the walk skip pages behind a login?",
         "No. Use the test user, and skip only pages that need a real payment.", {}),
        ("map", "decision", "decision", "Is the 4th card retry still intended?", "The code is right; the 4th try was dropped in 2024.", {"by": "maya"}),
        ("data", "decision", "decision", "Which weeks are the baseline for the missing rate?", "The six weeks before 17 Nov.", {}),
    ]
    have = {e["title"]: e["id"] for e in get(f"/projects/{PROJECT}/memory")}
    for who, subject, kind, title, text, extra in wanted:
        if title in have:
            continue
        by = extra.get("by", ME)
        e = post(f"/projects/{PROJECT}/memory", {
            "subject": subject, "kind": kind, "title": title, "text": text, "bot_id": bots[who], "by": by, "from_work_id": works[who],
            "origin": extra.get("origin", "person"), "state": extra.get("state", C), "by_kind": extra.get("by_kind", "person"),
            "from_output_id": outs[who].get(extra.get(O, ""))})
        have[title] = e["id"]
        if "edit" in extra:
            call("PATCH", f"/memory/{e['id']}", {"text": extra["edit"], "by": by})
    return have


# -- skills ------------------------------------------------------------------------------------------------------------
def skills(bots: dict[str, str], works: dict[str, str]) -> tuple[dict[str, str], set[str]]:
    """Five skills. Returns name -> id of every one, and the names created by this run (they get their uses)."""
    walk_v1 = skill_body("You are asked to look over a site you have not seen, or to check what changed on one you have.",
                         ["Open the start page and list every link in the navigation and the footer.",
                          "Visit each page once. Write one line: what it is for and what a person can do there.",
                          "Mark a page blocked when it needs a login."],
                         ["Paging and filters make the same page look like many. Count it once."],
                         ["Every page in the navigation has a line or a reason why not."])
    walk_v2 = walk_v1.replace("Mark a page blocked when it needs a login.",
                              "When a page needs a login, use the skill “Log in with the test user”; mark it blocked only if that fails.")
    walk_v3 = walk_v2.replace("- Paging and filters make the same page look like many. Count it once.",
                              "- Paging and filters make the same page look like many. Count it once.\n"
                              "- A page that only redirects (for example /home to /) is not a page.")
    wanted = [
        ("ui", "Walk a site and summarise each page", "Visit every page of a site once and say in one line what each is for.", walk_v1, {
            "edits": [(walk_v2, "log in instead of giving up on blocked pages"), (walk_v3, "do not count redirects as pages")]}),
        ("ui", "Log in with the test user", "Get past a login with the stored test account, without ever seeing the password.",
         skill_body("A page you have to read or test sits behind a login.",
                    ["Ask for the login “store test user”. The password is filled in for you; you never see it.",
                     "Submit the form and wait for the account name in the header.", "Carry on with what you were doing."],
                    ["Never type a password yourself, and never use a customer's account.",
                     "After three failed tries the site locks the account for 15 minutes: stop after one."],
                    ["The header shows “Test User”.", "/account loads without sending you back to /login."]), {"lock": True}),
        ("data", "Weekly missing-rate by channel", "How many closed conversations have no resolution code, per week and per channel.",
         skill_body("Someone asks how complete the resolution codes are, or the Monday check needs its number.",
                    ["Take conversations with status = closed and closed_at in the last 8 weeks.",
                     "Group by week (weeks start on Monday) and by channel.", "Missing rate = rows with no resolution_code ÷ all rows, as a percentage.",
                     "Flag every week over 30%."],
                    ["closed_at is empty for open conversations: filter on status first.",
                     "The current week is not finished. Say so, or leave it out."],
                    ["The weekly totals add up to the number of closed conversations in the period.",
                     "The week of 17 Nov shows the jump (58%)."]), {"pin": True, "notebook_id": works["data"]}),
        ("map", "Compare a doc section with the code", "Put what a handbook section says next to what the code does, step by step.",
         skill_body("A process is described in the docs and implemented in the code, and someone wants to know if they agree.",
                    ["Split the doc section into single claims, one per sentence that states a rule or a number.",
                     "For each claim find the code that decides it, and note the file and line.",
                     "Write both side by side. Mark each pair: matches, differs, not found.", "For each difference ask a person which side is intended."],
                    ["A constant can be overridden by configuration: check before you quote a number.", "No code found is not proof that it does not exist: say where you looked."],
                    ["Every claim has a file and line, or the list of places searched.", "A sample of real records agrees with what you say the code does."]),
         {"by_kind": "bot", "by": "Process analyst"}),
        ("map", "Read the nightly ledger export", "Check that the file for finance was written last night and has the usual number of lines.",
         skill_body("Finance asks whether the old ledger export still runs.",
                    ["Find the last run of legacy/export.py in the job log.", "Compare the line count of its file with the day before."],
                    ["The job sits behind a switch that looks turned off; no run was found in 90 days."],
                    ["A file dated last night exists."]), {"state": "stale"}),
    ]
    have = {s["name"]: s["id"] for s in get(f"/projects/{PROJECT}/skills")}
    created = set()
    for who, name, description, body, extra in wanted:
        if name in have:
            continue
        by = extra.get("by", ME)
        sk = post(f"/projects/{PROJECT}/skills", {"bot_id": bots[who], "name": name, "description": description, "body": body, "by": by,
                                                  "by_kind": extra.get("by_kind", "person"), "state": extra.get("state"),
                                                  "notebook_id": extra.get("notebook_id")})
        for new_body, change in extra.get("edits", []):
            call("PATCH", f"/skills/{sk['id']}", {"body": new_body, "change": change, "by": by})
        for act in ("lock", "pin"):
            if extra.get(act):
                post(f"/skills/{sk['id']}/{act}", {"by": by})
        have[name] = sk["id"]
        created.add(name)
    return have, created


def uses(works: dict[str, str], entry_ids: dict[str, str], skill_ids: dict[str, str], new_skills: set[str]) -> None:
    """What each work used. Only written on the run that created the skills, so running again does not inflate the counts."""
    if "Walk a site and summarise each page" not in new_skills:
        return

    def use(work: str, kind: str, ref: str, how: str, outcome: str | None = None) -> None:
        post(f"/notebooks/{works[work]}/uses", {"ref_kind": kind, "ref_id": ref, "how": how, "outcome": outcome})

    for outcome in ["finished"] * 7 + ["corrected"] + ["finished"] * 4:  # 12 uses: 11 finished, 1 corrected
        use("ui", "skill", skill_ids["Walk a site and summarise each page"], "followed", outcome)
    use("ui", "skill", skill_ids["Log in with the test user"], "loaded")
    for title, how in (("/account uses the test user", "loaded"), ("/cart", "searched"), ("/catalog", "searched"),
                       ("Should the walk skip pages behind a login?", "loaded")):
        use("ui", "entry", entry_ids[title], how)
    for _ in range(6):
        use("data", "skill", skill_ids["Weekly missing-rate by channel"], "followed", "finished")
    for title, how in (("Missing rate", "loaded"), ("conversations: one row per customer contact", "loaded"),
                       ("WhatsApp is where the codes go missing", "searched"), ("Which weeks are the baseline for the missing rate?", "loaded")):
        use("data", "entry", entry_ids[title], how)
    use("map", "skill", skill_ids["Compare a doc section with the code"], "followed", "corrected")
    for title, how in (("Refunds under 200 are approved automatically", "searched"), ("A failed card is retried 3 times over 7 days", "loaded"),
                       ("Is the 4th card retry still intended?", "loaded")):
        use("map", "entry", entry_ids[title], how)


# -- what each work learned --------------------------------------------------------------------------------------------
def proposals(works: dict[str, str], outs: dict[str, dict[str, str]]) -> None:
    """Three or four proposals on each work, some decided. Skipped for a work that already has any."""
    out = lambda work, title: {"kind": "output", "id": outs[work][title], "label": title}  # noqa: E731
    step = lambda label: {"kind": "step", "id": "step", "label": label}  # noqa: E731
    P = "project_system"
    wanted = {
        "ui": [
            ("proposed", {"title": "/product/:id", "text": "Variants, stock, add to cart.", "subject": "site", "kind": "page", "origin": P, "source": out("ui", "Pages")}),
            ("kept", {"title": "Promo code SAVE10 does not change the total", "text": "Entering SAVE10 on /cart is accepted but the total stays the same. "
                      "The test “Promo code SAVE10 lowers the total by 10%” fails because of it.", "subject": "site", "kind": "fact", "origin": P,
                      "source": out("ui", "Test cases")}),
            ("discarded", {"title": "The newsletter form is in the footer of every page", "text": "Seen on /, /catalog and /cart.", "subject": "site",
                           "kind": "fact", "origin": P, "source": out("ui", "Pages")}),
            ("proposed", {"target": "skill", "title": "Check a promo code end to end", "source": step("Steps 9 to 14 of this walk"),
                          "text": skill_body("A shop has promo codes and you are writing its cart tests.",
                                             ["Put one product in the cart and note the total.", "Enter the code and apply it.",
                                              "Compare the new total with the old one."],
                                             ["A code can be accepted and still change nothing: compare the numbers, not the message."],
                                             ["The total went down by the amount the code promises."])}),
        ],
        "data": [
            ("kept", {"title": "Missing rate by week", "text": "Share of closed conversations with no resolution code. Alert when more than 30% are missing.",
                      "subject": "data", "kind": "metric", "origin": P, "source": out("data", "Missing by week")}),
            ("proposed", {"title": "Bot-closed conversations never carry a code", "text": "Every conversation closed by a bot has an empty resolution_code. "
                          "Leaving them out lowers WhatsApp from 71% to 64%.", "subject": "data", "kind": "fact", "origin": P, "source": out("data", "By channel")}),
            ("proposed", {"title": "The jump on 17 Nov matches the WhatsApp bot release", "text": "The vendor's release notes list an auto-close feature shipped that week.",
                          "subject": "data", "kind": "fact", "origin": "outside", "source": step("Read the vendor's release notes")}),
            ("discarded", {"title": "Phone has the fewest closed conversations", "text": "1,115 in the period.", "subject": "data", "kind": "fact",
                           "origin": P, "source": out("data", "By channel")}),
        ],
        "map": [
            ("kept", {"title": "The customer gets an email after a refund is sent", "text": "refunds/notify.py:17. The email has the amount and the expected arrival date. "
                      "The handbook does not mention it yet.", "subject": "code", "kind": "fact", "origin": P, "source": out("map", "Documentation")}),
            ("proposed", {"title": "The old ledger export looks switched off", "text": "legacy/export.py:5 is behind a switch; no run was found in 90 days. "
                          "Not confirmed in production.", "subject": "code", "kind": "fact", "origin": P, "source": out("map", "Differences")}),
            ("proposed", {"title": "Yearly plan proration is documented but not in billing-service", "text": "“Plan changes” describes it; 312 files searched, nothing found.",
                          "subject": "docs", "kind": "fact", "origin": P, "source": out("map", "Workflows")}),
            ("discarded", {"title": "A chargeback dispute has 8 steps", "text": "disputes/flow.py:30, from the bank notice to the outcome.", "subject": "code",
                           "kind": "fact", "origin": P, "source": out("map", "Workflows")}),
        ],
    }
    for work, items in wanted.items():
        if get(f"/notebooks/{works[work]}/learned")["proposals"]:
            continue
        for state, body in items:
            p = post(f"/notebooks/{works[work]}/proposals", body)
            if state != "proposed":
                post(f"/learn-proposals/{p['id']}/{'keep' if state == 'kept' else 'discard'}", {"by": ME})


# -- routines ----------------------------------------------------------------------------------------------------------
def routines(bots: dict[str, str], works: dict[str, str]) -> None:
    have = {r["name"] for r in get(f"/projects/{PROJECT}/routines")}
    wanted = [
        {"name": "Monday missing-rate check", "bot_id": bots["data"], "target_kind": "notebook", "target_ref": works["data"], "cron": "0 9 * * 1",
         "request": "Work out last week's missing rate and tell me when it is over 30%.", "deliver": {"to": "inbox"}},
        {"name": "Nightly store smoke test", "bot_id": bots["ui"], "target_kind": "notebook", "target_ref": works["ui"], "cron": "0 2 * * *",
         "request": "Run the store's test cases and report the ones that fail.", "deliver": {"to": "inbox"}, "enabled": False},
        {"name": "Docs drift, first of the month", "bot_id": bots["map"], "target_kind": "work_request", "cron": "0 8 1 * *",
         "request": "Compare the billing code with the process handbook and list what changed since last month.",
         "deliver": {"to": "email", "address": "priya@example.com"}},
    ]
    for body in wanted:
        if body["name"] in have:
            continue
        r = post(f"/projects/{PROJECT}/routines", {**body, "by": ME})
        if body["name"] != "Monday missing-rate check":
            continue
        now = datetime.now()
        last_monday = (now - timedelta(days=now.weekday())).replace(hour=9, minute=0, second=0, microsecond=0)
        if last_monday > now:
            last_monday -= timedelta(days=7)
        past = [("ok", "58% of closed conversations had no resolution code (limit 30%). Sent to your inbox."),
                ("ok", "62% missing (limit 30%). Sent to your inbox."),
                ("quiet", "Still over the limit at 61%, and nothing new since last week. Nothing sent."),
                ("ok", "66% missing, the highest so far. Sent to your inbox.")]
        for weeks_ago, (status, summary) in zip((3, 2, 1, 0), past):
            started = last_monday - timedelta(days=7 * weeks_ago)
            post(f"/routines/{r['id']}/runs", {"status": status, "summary": summary, "work_id": works["data"], "started_at": started.isoformat(),
                                               "finished_at": (started + timedelta(seconds=41)).isoformat(), "by": "routine"})


if __name__ == "__main__":
    bots, works = bots_and_works()
    outs = {key: outputs_of(work) for key, work in works.items()}
    access_and_notes(bots)
    entry_ids = entries(bots, works, outs)
    skill_ids, new_skills = skills(bots, works)
    uses(works, entry_ids, skill_ids, new_skills)
    proposals(works, outs)
    routines(bots, works)
    ids = {"project": PROJECT, "bots": bots, "works": works, "skills": list(skill_ids.values())}
    IDS_FILE.parent.mkdir(parents=True, exist_ok=True)
    IDS_FILE.write_text(json.dumps(ids, indent=2) + "\n")
    print(json.dumps(ids, indent=2))
    print(f"written to {IDS_FILE}")
