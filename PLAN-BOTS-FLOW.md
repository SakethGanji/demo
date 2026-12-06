# How it works end to end, in plain terms

This is the engineering picture without the detail: what the user does, what the screen shows, what the
backend does, where things are stored, how each bot remembers and notices change, and how it grows. Nothing
here is built except where it says so. Tool names and tables are in `PLAN-BOTS-BACKEND.md` sections 14 to 16.

## 1. The idea in four lines

- A **project** holds **subjects**: a dataset, a site, a process.
- Three **bots** work on them. Each bot is specific on the inside and the same on the outside.
- Everything a bot makes is a **draft** until a person keeps it. Kept things are the memory.
- Kept things can be run again without the model: a saved query, a kept test, a workflow.

The last line is what makes it affordable and trustworthy over time. The model is used to work something
out once. After that the platform repeats it.

## 2. One request, start to finish

| Step | The user | The screen | The backend | Stored |
|---|---|---|---|---|
| 1 | opens a subject | the subject, its tables, what is loaded | reads the subject and a short outline of what it knows | nothing new |
| 2 | types a request | "working", then each tool call as it happens | builds the prompt: the bot's playbook, the outline, whatever is loaded, the tool list | the request |
| 3 | waits a few seconds | tool calls appear one by one | the model picks a tool; the platform checks the call, runs it, returns the result; repeat | every call and its result |
| 4 | reads the outcome card | one of seven cards | the model ends the turn with one outcome | drafts, if any were made |
| 5 | presses Keep, or ignores it | the thing moves from draft to kept | marks it kept, records who | the kept thing, with version 1 |
| 6 | comes back next week | the kept thing is there; the bot already knows it | the outline now includes it | nothing new |

Three rules sit under this table:

- The model never writes to the screen directly. The card is drawn from structured data.
- The model never computes a number. The platform runs the query or the test and reports the result.
- The model cannot keep, delete, or switch anything on. Those are a person's buttons.

## 3. The parts

```
 Screen (studio)
     |
 Engine  ---------------------------------------------------------------
   Ask loop            one turn: prompt, tool calls, outcome
   Tool registry       which bot may call which tool, with what arguments
   Drafts and keeps    what is proposed, what a person accepted
   Links               what was built from what, at which version
   Workflow engine     runs kept things on a schedule (exists today)
     |
 Bot packs  ------------------------------------------------------------
   Data analyst        UI tester            Process analyst
   query runner        browser worker       document and code reader
     |                      |                     |
 Storage  --------------------------------------------------------------
   One Postgres database (everything structured)
   One file store (screenshots, videos, uploaded documents)
     |
 Outside  --------------------------------------------------------------
   The bank's databases (read only), test sites, repositories, the model
```

A **bot pack** is the unit we build. It has four things:

| Part of a pack | Question it answers | Data analyst | UI tester | Process analyst |
|---|---|---|---|---|
| Look | how does it see the world? | describe tables, run a read-only query | open a page, read it, act on it | read a document section, read a code file |
| Remember | in what shape does it store what it learned? | saved queries with versions; the schema | a map of pages and links; kept tests | processes as steps, each with its source |
| Notice | how does it know something changed? | the table's columns differ from last time | the page's structure differs from last time | the section or file differs from last time |
| Show | which components display it? | query card, result table, trend | step timeline, browser frame, site map | step flow, sources side by side, differences |

Adding a fourth bot later means filling in these four boxes. Everything else is shared.

## 4. What is shared and what is specific

| Shared by every bot | Specific to one bot |
|---|---|
| the Ask bar and the seven outcomes | its Look tools |
| drafts and keeps | its storage shape |
| generic tables, notes, facts | its change detector |
| links ("built on v2, v3 available") | its components |
| handoffs between bots | its playbook |
| workflow and app builders | |
| the log of every tool call | |

The shared half is where the control is: one place decides what a bot may do, one place records it, one
place holds the drafts. The specific half is where the quality is.

## 5. UI tester: how it stores and reads a site

### What a site is, stored

A site is a graph: pages are the dots, and "click this, land there" are the lines. A graph database is not
needed. Two plain tables hold it:

- **pages**: the address pattern, a title, a fingerprint, when it was last read.
- **links**: from page, the action taken, to page.

Plus one more for what is on each page:

- **elements**: page, name, kind (button, field, table), and how to find it again.

A real site is tens to a few thousand page patterns. That is small for a database.

### Two things that make it work

**One row per kind of page, not per address.** `/product/17` and `/product/23` are the same page with
different data. The platform turns the address into a pattern (`/product/:id`) and checks the structure
matches, so the map stays small.

**A fingerprint of structure, not content.** For each page the platform lists its named parts in order
(heading "Cart", field "Promo code", button "Apply", table "items") and hashes that list. Text, prices and
row counts are left out. Two visits to the same page with different carts give the same fingerprint.

### How it retrieves "what does the site look like"

Three levels, cheapest first:

| Level | What it is | When it is used | Size |
|---|---|---|---|
| Outline | one line per page: address, title, how you get there | every turn, in the prompt | about 30 words a page |
| Page detail | the elements on one page and where each action leads | when the bot is about to act on that page | a few hundred words |
| Path | the clicks from page A to page B | when it needs to get somewhere | computed by the platform, not reasoned by the model |

The model does not hold the whole site in its head and does not plan routes. It asks "how do I get to
checkout" and the platform answers from the links table. For a very large site the outline is cut to the
section being worked on, with search for the rest.

### How it knows the site changed

Every time the browser lands on a page, in any run, the platform recomputes the fingerprint and compares.

| What differs | What it means | What happens |
|---|---|---|
| nothing | same page | nothing |
| the fingerprint | structure changed | the element lists are compared, the page gets a new version, tests that use a changed element are listed |
| an element cannot be found | something a test depends on moved or was renamed | the test is marked "needs a look" before it is reported as failed |
| structure is the same but a test fails | the behaviour changed, or there is a bug | this is a real finding |
| an address nobody has seen | a new page | added to the map |

So the map tells apart "the site was redesigned" from "the site is broken", which is the question a tester
is asked most.

### Where it is likely to be hard

- Pages that change their structure on every load (experiments, personalised layouts). The fix is to mark
  such a page as "varies" after it flips twice and compare more loosely.
- Single-page apps where the address does not change. The fingerprint still works; the address pattern
  does not, so the page is identified by fingerprint alone.
- Getting test data into the right state (an order old enough to refuse a return). This is the usual hard
  part of testing and no map fixes it.
- Free exploration. A bot wandering a site gets lost or repeats itself. Starting from a given flow
  ("walk the returns flow") is much more reliable than "explore everything".

## 6. Data analyst: how it stores and reads a dataset

**Stored.** The schema as it was last seen (tables, columns, types, a few sample values). Saved queries,
each with every version, who changed it and why. Each run: which version, when, how many rows, and a small
copy of the result. Definitions as facts ("a whole-dollar balance is not an error").

**Retrieved.** The outline in the prompt is table names, one line each, and the names of saved queries.
Before writing a new query the bot searches the saved ones, because the most common mistake is defining
the same thing twice in two slightly different ways. Column detail is fetched only for the tables in play.
Large results never go to the model: the platform returns at most a couple of hundred rows, and the model
asks for totals and groupings instead of raw data.

**Change.** Each saved query records the columns it uses. Before a scheduled run the platform compares the
table's columns with the stored schema. If a column a query uses is gone or has changed type, the query is
marked "needs review" and so is everything built on it. Two cheap guards catch quieter problems: the result
suddenly being empty, and a total that no longer matches a known figure.

**Hard part.** A query that is wrong but looks right. The defences are showing twenty real examples before
anything is kept, and a second person on any query that feeds an alert.

## 7. Process analyst: how it stores and reads a process

**Stored.** Documents are split into sections, each with a stable reference (page and heading) and its own
fingerprint. Code is tracked per file with the commit it was read at. A process is an ordered list of
steps; each step has who does it, what happens, where it branches, and the section or code line it came
from. Differences are rows in a table: what the handbook says, what the code does, the evidence.

**Retrieved.** Search over sections finds where something is described; the bot then reads that section in
full. A step always carries its source, so "why does it say this" is one click and not a second question
to the model.

**Change.** When a new version of the handbook is uploaded or the repository moves on, the platform
compares fingerprints section by section and file by file. Only the steps that cite a changed section or
file are read again. That is why a re-run can say "re-read 3 changed files" and finish in a minute.

**Hard part.** Turning prose into steps is judgement, and it is the least checkable thing any of the three
bots does. The rule that every step must cite a source keeps it honest, and a person keeps the process
before anything is built on it.

## 8. How it grows over time

**The prompt stays the same size.** A subject with ten kept things and one with a thousand send the same
kind of outline. Everything else is looked up when needed.

**The model's share of the work goes down.** In week one almost every request needs the model. By month
three most of the activity is kept tests, saved queries and workflows running by themselves. The model is
used for new questions and for explaining failures.

**Change is found where it happens.** Each bot notices change in its own material, and the links carry it
to whatever was built on top: a changed column flags a query, which flags a workflow.

**Use cases are added one at a time.** A new use case is an entry in the catalogue that says which bot, what
it accepts and what it produces. If it needs a new tool, the tool goes into that bot's pack.

## 9. How it scales

| What is limited | Why | How it is handled |
|---|---|---|
| browsers | each run is a real browser using real memory | a queue with a fixed number of browser workers; kept tests run without the model, so they are quick |
| the bank's databases | we must not slow them down | read-only access, a time limit and a row limit on every query, a replica where there is one |
| the model | cost and rate limits | a cap on tool calls per turn; kept things do not call it |
| storage | screenshots and videos are large | files go to the file store with a retention period; the database keeps only references |
| many teams | data must not mix | every row carries its project; a bot pack is shared code and holds no team's data |

The database itself is not the limit. All three bots store thousands of rows per subject, not millions.

## 10. How confident we can be

| Piece | Hunch | Why |
|---|---|---|
| The ask loop with tools and outcome cards | likely fine | a well-trodden pattern |
| Saved queries, versions, runs | likely fine | plain storage; the engine already runs read-only queries |
| Schedules and workflows | likely fine | the workflow engine exists |
| Site map storage and change detection | likely fine | plain tables and a hash |
| Kept tests re-run as scripts | likely fine | the browser service exists |
| Letting the bot explore a site by itself | uncertain | works on simple flows, gets lost on complex ones |
| Extracting a process from documents | uncertain | depends on how well the documents are written |
| Bot-built apps being good enough to use | uncertain | plans are easy; polish is not |
| Facts staying true as things change | uncertain | needs people to review them |
| People actually keeping things | unknown | this is behaviour, not engineering |
| What one request costs | unknown | has to be measured |

The uncertain rows are all about quality, not about whether it can be built. None of them blocks a first
version, and each can be narrowed: start the UI tester on a named flow, start the Process analyst on one
well-written handbook.

## 11. The order that removes the most doubt first

1. The shared half and the Data analyst, on the IVR subject. This proves the loop, drafts and keeps, saved
   queries and one workflow.
2. The UI tester's map on one site, walking a flow we name. This proves the fingerprint, the map and
   change detection before any free exploration.
3. A handoff: one process, tested through the site. This proves two bots can work on each other's output.
4. The Process analyst on one handbook and one folder of code.

After step 1 we know whether the design holds. After step 3 we know whether the combination is worth more
than the parts.
