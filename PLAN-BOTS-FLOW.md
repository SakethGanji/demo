# How it works end to end, in plain terms

> **Consolidated in `PLAN-MASTER.md`.** That file is the single plan; where it and this file disagree, it wins.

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
| Saved queries, versions, runs | storage likely fine; correctness uncertain | plain storage, but a query can be stored perfectly and still be wrong (section 12) |
| Schedules and workflows | likely fine | the workflow engine exists |
| Site map storage and change detection | uncertain | storage is plain tables, but telling pages apart and telling real change from noise is the hardest part (section 12) |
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

## 12. Adversarial review and what it changes

Four reviewers were asked to break sections 1 to 11: one per bot's storage and one for the shared half.
What follows replaces the earlier sections where they disagree. Section 5's exact-hash fingerprint,
section 6's "a saved query is the memory" and section 7's "a process is an ordered list" do not survive.

### 12.1 What held

- The model never computes numbers or comparisons; the platform does.
- Draft until kept; kept things re-run without the model.
- Links pinned to a version ("built on v2, v3 available").
- The platform, not the model, writes the site map.
- Plain Postgres. Named flows before free exploration.

### 12.2 Shared half: one envelope for every kept thing

The design had a table per kind of thing, a separate drafts table, and links without version columns.
Replace with three tables used by every bot:

| Table | Holds |
|---|---|
| `objects` | id, type, project, subject, owner, pointer to the live version, health (ok, needs review, stale) |
| `object_versions` | never edited after writing: number, parent version, state (draft, kept, discarded), the payload, a fingerprint, which request created it, which playbook version |
| `links` | from a version to an object, pinned to a version or following the live one, with the part used (column, element, section) |

What falls out for free, for every type: a draft is a version in state draft; a branch is a draft whose
parent is the live version; keeping it moves the live pointer and undo moves it back; "what depends on
this" is one query; "v3 available" means the pinned version is not the live one.

Each bot still has its own side tables for bulky, searchable internals (page elements, table rows, document
sections). Runs are evidence, not objects.

Other corrections to the shared half:

- **A request is a run, not a quick turn.** A site walk takes minutes and far more than 12 tool calls. A
  run has a status, a step budget set by the use case, progress the screen can show, cancel, and a
  "partial, can resume" ending.
- **An outcome can have parts.** "Answer this and save it" is an answer plus a draft, in one card.
- **Follow-ups need a thread.** "No, exclude closed accounts" must see the previous tool results.
- **The outline must say what it left out.** "40 of 312 saved queries shown, search for the rest."
  A cut-off outline that looks complete makes the bot create duplicates. The platform should search on the
  request text before the model's first step, not hope the model searches.
- **A pack is more than four boxes.** Besides Look, Remember, Notice, Show it needs: a rule for when two
  things are the same thing; an outline builder with a size budget; search over its own objects; a runner
  for kept things that uses no model; a way to say which parts an object depends on; a way to draw a
  difference; a fixed set of test requests to check it against.
- **Stamp a version on everything**: payload shape, fingerprint method, playbook, tool, catalogue. Changing
  the fingerprint method otherwise marks the whole world as changed.

### 12.3 UI tester: stores

"Page" is the wrong dot on the map, and an exact hash is the wrong test of sameness. The same address
shows different things depending on who is signed in, whether a list is empty, whether a dialog is open,
or whether the session expired.

| Store | Holds | Why |
|---|---|---|
| Screens | route pattern and a skeleton of the main area, matched by similarity | identity that survives small changes |
| States | a screen plus what is open (dialog, tab, wizard step) and the kind of data (empty, filled, error) | one address, several real situations |
| Views per context | which elements exist for which sign-in role and feature flag | an approver sees a button a clerk does not |
| Elements, with several locators each | name, kind, and ranked ways to find it, with how often each worked | one locator breaks; a fallback is used and reported |
| Transitions | from state, action, to state, with conditions; one action may have several results | "Submit" can succeed or show an error |
| Flows | a named path with what must be true before it starts | tests hang off flows, not pages |
| Sign-in recipes | how to sign in as each role | bank flows need two people (maker and checker) |
| Test data recipes | how to create and clean up what a test needs | without them kept tests stop working within days |
| Baselines | the approved reading of each state | what "changed" is compared against |
| Varies and flaky list | regions and tests known to be unstable | stops repeat false alarms |
| Tests, runs, recordings | as before | |

Change detection in layers, cheapest first:

1. On every step: which build is this; did we land on the sign-in page or an error page (decide this
   before comparing anything); wait for the page to settle; compare the set of elements with a tolerance.
2. When something drifts or fails: compare against the baseline in detail; try the next locator and record
   that a fallback was used; retry once to rule out a fluke.
3. On a schedule or before a release: visit every known state for every role; picture comparison.

At the moment of acting the bot must read the live page. The stored map tells it where to go and what to
expect; it must never click from memory. A route from the map is replayed and checked step by step.

### 12.4 Data analyst: stores

A whole saved query mixes four things that change separately: what is measured, at what grain, with which
filters, over which period. The same "failed call" rule ends up copied into several queries and drifts.

| Store | Holds | Why |
|---|---|---|
| Metric definitions | a named measure, its table and time column, its fixed filters, allowed breakdowns, an owner | one place that says what "missing cents" means |
| Saved queries | runnable SQL, declaring which metric versions it uses | still the thing a workflow runs |
| Verified examples | a question, its SQL, the expected result | how the bot finds an existing definition when the wording differs |
| Column dictionary | meaning, unit, timezone, what each code value means | most wrong queries come from guessing these |
| Join paths | which keys join which tables, and whether one row matches one or many | stops silent double counting |
| Table notes | when it loads, how late data arrives, known gaps | one line each in the outline |
| Golden cases | a fixed period and the rows expected | run by the platform on every new version |
| Known totals | an outside figure to reconcile against | catches quiet breakage |
| Runs | version, parameters, result, and "data as of" | every number has a date it was true |
| Alert snapshots | the result, threshold and version that fired an alert, never changed | an alert stays explainable after the query changes |
| Freshness and volume | latest load time and daily row counts per table | cheap guards before a scheduled run |
| Sensitive columns | which columns are personal data and how to mask them | results are copied into our own database and into prompts |

Change detection in layers: columns changed; data not loaded yet; row volume outside its usual band; a
new code value in a column the query filters on; a join key no longer unique; last week recomputed and
different from what was stored (meaning history was rewritten); a known total no longer matches.

History, honestly: each point on a trend carries the query version and data date. A chart shows where the
definition changed. A recount is a second line marked "restated", never an overwrite. Some sources keep no
history, so their queries are marked "cannot be recounted".

### 12.5 Process analyst: stores

An ordered list cannot show two things happening at once, a loop back, a timer, or an exception, and the
model will flatten them into something that looks complete. And most differences are about a number or a
condition, not about a step.

| Store | Holds | Why |
|---|---|---|
| Sources | each document, repository, config file; which wins when they disagree; from when it applies | "the handbook is right" needs a rule |
| Sections | text keyed by its heading path, not its page number | a re-flowed PDF must not look like a rewrite |
| Code units | one function or one config key, at a commit | a file is too coarse; a moved function is not a change |
| Claims | one statement from one source in a fixed form (what, comparison, value, unit, who it applies to, must or may) with the exact quote | the unit that gets compared |
| Rules | a named limit or condition and the value each source gives it | the refund limit is one rule used by several processes |
| Glossary | the handbook's word, the code's name, the screen's label for the same thing | "goodwill credit" is `REFUND_AUTO` |
| Processes | a small graph: steps with a kind (task, decision, wait, sub-process, end) and arrows with conditions | a straight list is just the simplest case |
| Differences | a pair of claims, a type, a status | not a free-form table row |
| Rulings | a person's decision on a difference, with an end date | applied automatically on later runs |
| Coverage | which sections and files were actually read | without it "no differences" proves nothing |

The comparison changes: each side is extracted separately into claims, the quote is checked word for word
against its source or the claim is thrown out, and the platform compares the values. A code value records
where it comes from (written in the code, a config file, a database, a switch), so "set at run time,
unknown" is a valid answer instead of a false difference.

For a handoff to be usable, a step also needs: what must be true before it, what you can observe after it,
which role does it, the edge values worth testing (499, 500, 501), and for the Data analyst which table and
status value show that the step happened.

### 12.6 The cost claim, corrected

"The model's share shrinks" is not safe to promise. Kept things need upkeep that uses the model: working
out why a test failed, repairing a locator, explaining a change, re-reading a changed handbook. Upkeep
grows with the number of kept things times how often their sources change. Measure from the first day:
cost per request tagged by reason (new, triage, repair, re-check), how long a kept thing survives, how many
"needs review" items are waiting, and how often each change detector raises a false alarm.

### 12.7 Before writing code

1. One envelope for objects and versions, with pinned links and draft as a state.
2. Requests as runs with progress, budgets per use case, partial endings and multi-part outcomes.
3. Per bot, the stores above at their smallest useful size:
   Data analyst: metric definitions, column dictionary, data-as-of on runs, alert snapshots.
   UI tester: screens and states with similarity matching, sign-in recipes, landing check, several locators.
   Process analyst: claims and rules, process as a small graph, quote checking, coverage.
4. Measurement of cost and quality, and a fixed set of test requests per bot.
5. Version stamps on everything.

Put off on purpose: free site exploration, picture comparison, generating SQL from metric definitions,
meaning-based search (start with word search and aliases, measure how often it misses), chains that start
by themselves, bot-built apps, full process notation.

### 12.8 What this does to the plan

The first version is larger than section 11 implied, mostly in the shared half and in the Data analyst's
stores. The order still holds: shared half and Data analyst first, then the UI tester on one named flow,
then one handoff. The strategy holds too, and the review strengthens the case for it: every one of these
stores is specific to one kind of work, which is exactly what a generic assistant cannot have.
