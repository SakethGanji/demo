# Overview in plain words

Read this first for the idea. `HANDOFF.md` is the full specification; `FOUNDATION.md` says which
open-source tool each mechanism comes from. Nothing here is built yet; this is a plan.

## What we are building

Two specialist assistants ("bots") inside the existing chat/notebook screen:

- **UI tester**: opens a website in a real browser, learns how it is laid out, walks through it, and
  turns what it did into repeatable tests.
- **Data analyst**: answers questions about data by writing and running safe, read-only queries, and
  tracks data problems over time.

Each bot has a fixed set of tools and its own memory. What changes from project to project is the
context people attach: definitions, instructions, examples, and things the bots saved earlier.

## How a person uses it

1. Open a notebook and pick one bot. A notebook has one bot; a person works with one bot at a time.
2. Attach context: a system, a file, a note, a definition, or part of what a bot saved before.
3. Ask. The bot works step by step with its tools and shows a draft.
4. Keep what is right. Only kept things become permanent and reusable.

If a request needs the other bot, the bot stops and says which notebook to open and what to attach
there. The two bots share work only through saved things attached as read-only context.

## Rules both bots follow

| Rule | In practice |
|---|---|
| Every statement has a source | Computed by a query, quoted from a document, observed on a page, or chosen by a person |
| The model never does arithmetic | Numbers come from a query result; a number not found in a result is rejected |
| Draft until kept | Nothing is saved or changed without a person keeping or approving it |
| Read, draft, or propose | Tools either read, make a draft, or propose a change. No tool changes a real system directly |
| Small results | Tools return a short summary and a handle; the full result is stored and searchable |
| Secrets stay out | The bot uses the name of a password; the platform types the value |

## UI tester

**What it does:** explore a site, record a path, write a test from it, run tests, explain a failure,
and suggest a fix when a button moved or was renamed.

**What it remembers (its store):**

| Stored thing | Plain meaning |
|---|---|
| Screens and states | Each distinct page, and its variants (dialog open, empty list…) |
| Elements | Each button, field or link, with several ways to find it again, ranked |
| Transitions | "Clicking this on that screen leads to that screen" |
| Paths | The exact route one run took, step by step |
| Flows and tests | A named route with expected results; the test code is generated from the steps |
| Sign-in states | Saved logged-in sessions per role, encrypted |
| Run evidence | A trace of every test run: actions, console, network |

**How it works:** Playwright drives the browser. The bot sees the page as a short text outline in
which each clickable thing has a tag; it acts by tag. After each action it waits for the page to
settle, then records the step. Replaying a test uses the stored steps with no AI. AI is called only
when a step cannot find its element, once, and the result is a proposed fix for a person to approve.

## Data analyst

**What it does:** answer a question with a query, explain where a number came from, reuse agreed
metric definitions, save a query, track an issue over time, and run scheduled checks.

**What it remembers (its store):**

| Stored thing | Plain meaning |
|---|---|
| Column dictionary | Every table and column, its type, meaning, sample values, other names for it |
| Metrics | Agreed definitions ("active customer" = …) that compile to a query |
| Join paths | Which tables may be joined, and how, without double counting |
| Verified examples | Questions with the query that a person confirmed was right |
| Saved queries and lineage | Kept queries, and which source columns each output column came from |
| Issues | A tracked data problem: the rule, its history of changes, and a count each time it runs |
| Checks and results | Scheduled rules with pass, warn or fail and the measured value |

**How it works:** the bot writes a query; before it runs, a checker confirms it is a single read-only
statement, uses only allowed tables and functions, names real columns, and joins only along approved
paths. Then it runs on a read-only connection with a time limit and a row limit. "Unusual" values are
decided by a statistics query over history, not by the bot's opinion.

## Context and version control

- Context is searched, not all loaded: the bot pulls what matches the request.
- Each item records who added it, when, and whether it was stated, observed or assumed.
- A bot's store can be attached in parts (one screen's map, one path, one issue's table).
- An attachment is either **pinned** to a version or **following** the latest. Every run records the
  exact versions it used, so an old answer can be explained and reproduced. Versions can be compared
  and restored.

## How one request runs

1. The request goes into a queue; a worker picks it up.
2. The bot picks a recipe (a short how-to for that kind of request) and searches context.
3. It loops: choose a tool, the step is written down, the tool runs, the bot reads the short result.
   Limits: 15 steps for a question, 60 for a site walk; it stops if it repeats itself or fails 5 times.
4. It finishes with typed parts: an answer, an explanation, something to open, something to keep, a
   question back to the person, or a refusal with the reason.
5. If the worker crashes, the run resumes from the written steps.

## What we take from open source

| Need | Taken from |
|---|---|
| Browser, page outline, waiting, locators, traces | Playwright (installed) |
| Finding an element again after the page changed | browser-use (older version), Stagehand |
| Elements with no label (canvas) | Midscene |
| Query checking and lineage | sqlglot (installed), WrenAI's read-only check |
| Metric definitions and safe joins | dbt / MetricFlow design |
| Short result for the bot, full for the person; saved examples | Vanna |
| Unusual-value detection | Elementary |
| Check and result shapes | Great Expectations, Soda (ideas) |

Three projects are read for ideas only because of their licences: Skyvern, the older WrenAI service,
Soda Core 4.

## Decisions still open

| Decision | Why it matters |
|---|---|
| May the UI tester run against production, or only test environments? | Decides which actions are allowed at all |
| How is a system (site or database) registered, and by whom? | Never designed; everything starts from it |
| How large may an attached store view be? | Sets how much of a site map or table fits in one request |
| Is DuckDB the query engine for all sources? | The read-only and timeout layers are written for it |
| Does "version control" mean what is described above? | It was read from a short message |
| Who may approve proposals (healed locators, new definitions)? | No roles are defined yet |

## Where each thing is documented

| Topic | File and section |
|---|---|
| Rules | `HANDOFF.md` 2 |
| Context, notebooks, versions | `HANDOFF.md` 3 |
| Run loop | `HANDOFF.md` 4 |
| Shared storage and tools | `HANDOFF.md` 5, 6 |
| UI tester: tools, tables, execution | `HANDOFF.md` 7 |
| Data analyst: tools, tables, validation | `HANDOFF.md` 8 |
| Sharing between bots, checks, recipes | `HANDOFF.md` 9, 10, 11 |
| Fitting into the existing repository | `HANDOFF.md` 13 |
| How each open-source tool does it | `FOUNDATION.md`, then `research/` |
| Parked: third bot, new screens, mockups | `later/` |
