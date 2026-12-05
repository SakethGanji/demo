"""The platform's catalogue of what each bot may be asked to do (PLAN-BOTS.md section 1a).

A bot is not handed free text: it offers a fixed list of use cases, defined here by the platform team and the same in
every project. A use case names the steps it runs (a notebook template), what it needs from the project (a connection),
whether it can propose a change to a real system, and the outputs it produces. A use case with no template needs the
agent, which is not built yet: it is listed so people can see what is coming, and cannot be started.

To add or change a use case, edit this file. Nothing here is editable from a project.
"""

from __future__ import annotations

from typing import Any

from ..notebook import templates

NEEDS_AGENT = "Needs the agent, which is not built yet."

#: bot slug -> its use cases, in the order they are offered
CATALOGUE: dict[str, tuple[dict[str, Any], ...]] = {
    "data-analyst": (
        {"key": "stuck-payments", "title": "Stuck payments check", "template": "stuck-wires", "needs": "connection", "writes": True,
         "description": "Finds payments stuck longer than the settlement window, keeps the ones over the review limit, and "
                        "proposes releasing the oldest. Nothing is changed until a person applies it.",
         "produces": ["Stuck payments", "Over the review limit", "Proposed release"]},
        {"key": "missing-codes", "title": "Missing resolution codes", "template": "missing-codes", "needs": "connection", "writes": False,
         "description": "Shows how often closed conversations have no resolution code, week by week and by channel, and "
                        "lists the weeks over 30%.",
         "produces": ["Missing by week", "By channel", "Weeks over 30%"]},
        {"key": "explain-table", "title": "Explain a table", "template": None, "needs": "connection", "writes": False,
         "description": "Reads one table and describes its columns, gaps and oddities in plain words.",
         "produces": ["Summary", "Columns", "Things to check"]},
    ),
    "ui-tester": (
        {"key": "walk-site", "title": "Walk a site and write its tests", "template": None, "needs": "site", "writes": False,
         "description": "Opens every page it can reach, says what each is for, and writes test cases for the main flows.",
         "produces": ["Summary", "Pages", "Test cases"]},
        {"key": "rerun-tests", "title": "Run the kept tests again", "template": None, "needs": "site", "writes": False,
         "description": "Runs the test cases it wrote before and shows what changed since the last run.",
         "produces": ["Test cases", "What changed"]},
    ),
    "process-mapper": (
        {"key": "docs-vs-code", "title": "Compare the docs with the code", "template": None, "needs": "repository", "writes": False,
         "description": "Lists what the code really does, compares it with the documentation, and shows each difference side by side.",
         "produces": ["Workflows", "Differences", "Documentation", "Questions"]},
    ),
}


#: use cases done by several roles in turn. Each step is one role; it reads the output of the step before it.
CHAINS: tuple[dict[str, Any], ...] = (
    {"key": "processes-end-to-end", "title": "Check the processes end to end",
     "description": "Maps what the code and the docs say each process does, tests each one through the site, checks what landed in "
                    "the data, and shows the three side by side.",
     "steps": [
         {"bot": "process-mapper", "title": "Map the processes", "produces": ["Workflows"]},
         {"bot": "ui-tester", "title": "Test each one in the site", "produces": ["Test cases"]},
         {"bot": "data-analyst", "title": "Check what landed in the data", "produces": ["Data checks", "Differences"]},
     ]},
)


def chains() -> list[dict[str, Any]]:
    """The chains as the studio shows them. A chain needs the agent for every step, so none can be started yet."""
    return [{**c, "steps": [dict(s) for s in c["steps"]], "available": False, "unavailable_reason": NEEDS_AGENT} for c in CHAINS]


def use_cases(bot_slug: str | None) -> list[dict[str, Any]]:
    """The use cases of a bot as the studio shows them: each with ``available`` and, when it is not, the reason."""
    out = []
    for u in CATALOGUE.get(bot_slug or "", ()):
        reason = None
        if u["template"] is None:
            reason = NEEDS_AGENT
        else:
            try:
                templates.get_template(u["template"])
            except templates.TemplateNotFound:
                reason = "Its steps are not installed on this engine."
        out.append({"key": u["key"], "title": u["title"], "description": u["description"], "needs": u["needs"],
                    "writes": u["writes"], "produces": list(u["produces"]), "available": reason is None, "unavailable_reason": reason})
    return out


def find(bot_slug: str | None, key: str) -> dict[str, Any] | None:
    return next((u for u in CATALOGUE.get(bot_slug or "", ()) if u["key"] == key), None)
