# Design document: Data analyst and UI tester

What each bot must do, measured against the best products, and how to implement each feature.
Table definitions and tool lists not repeated here are in `HANDOFF.md` sections 5 to 8.

**Reference products**

| Bot | Closed products (public documentation only) | Open source (source read, not run) |
|---|---|---|
| Data analyst | Databricks Genie, Snowflake Cortex Analyst | WrenAI core, sqlglot |
| UI tester | Momentic, Datadog Synthetic browser tests | Playwright (with its MCP server and test agents) |

For the closed products we know what they do and the formats they publish, not their internal code.
"How we implement" is our design, not theirs.

---

## 0. Minimum needed, work list, and what to add next

Sections 1 to 4 list everything the reference products do. The two use cases need less. Build this
section first; treat the rest as a menu.

**Use cases**

- **Data analyst:** a general analyst. It learns a database, answers questions with safe queries,
  profiles and compares data, digs into why a number moved, and keeps what was agreed so it is not
  redone. Tracking production issues ("have you seen this before?", a stored query per issue, run in
  batch, counts over time) is one thing it can do with the same parts, not a separate system. See 0.9.
- **UI tester:** learn a site, navigate it, try toggles and negative cases, remember what it did and
  what happened, and check whether the same thing happens now (regression).

### 0.1 Work list: core

"Done when" is the test for each item.

**Shared**

| # | Work | Done when |
|---|---|---|
| S1 | Notebook and attachment tables; start new or from existing (1.2) | A notebook can attach a stored thing and a run lists the versions it read |
| S2 | Run loop: queue, step written before the tool runs, step limit, typed finish | A killed worker resumes a run from its written steps |
| S3 | Tool result shape: short text for the model, handle, full result stored | No tool returns more than the size limit to the model |
| S4 | Store contract: outline, open, search, version (1.3) | Both bots' stores answer the same four calls |
| S5 | Secrets by name | No secret value appears in a run step or log |
| S6 | Scheduler for batch runs (reuse the target repository's if it has one) | A job runs at a set time and records success or failure |

**Data analyst**

| # | Work | Done when |
|---|---|---|
| D1 | Register a source; read-only connection; time and row limits | A write statement fails at the connection even if the check is bypassed |
| D2 | Schema scan into the column dictionary: tables, columns, types, row counts, 3 sample rows; a person can add notes | The outline of a 200-table source fits the size limit |
| D3 | Query check, steps 1 to 5 of 2.3 | Ten known-bad statements are all refused with a reason |
| D4 | `sql.run` with stored result | Truncation is reported when the result exceeds the limit |
| D5 | `data.profile`: one call that describes a table or column (0.9) | A column never seen before can be described without the model writing SQL |
| D6 | Kept queries: `saved_query` with versions; `query.keep` | A kept query can be found and rerun from another notebook |
| D7 | Tracked queries: `tracked_query`, `tracked_point`; `query.track` (0.9) | A rule can change without losing earlier values; an issue is a tracked query of kind `issue` |
| D8 | "Done before?" search (0.2) | A reworded question or issue description finds the stored one |
| D9 | Batch runner: run every active tracked query, write one point each | One failing query does not stop the others |
| D10 | History answer: first seen, last seen, values over time | Every number in the answer is found in a query result |
| D11 | Analysis helpers: `data.compare`, `data.breakdown` (0.9) | "Why did this move?" is answered with a ranked breakdown, computed by a query |

**UI tester**

| # | Work | Done when |
|---|---|---|
| U1 | Browser session: observe (page as text), act, wait to settle, dialogs | A click on a stale handle is refused, not guessed |
| U2 | Sign-in: saved session per role | A second run starts signed in without typing credentials |
| U3 | Map writer: screens, states, elements, locators, transitions (1.4) | Visiting the same page twice creates one screen |
| U4 | Map tools: outline, search, screen, route | "How do I reach X as role Y" is answered without opening a browser |
| U5 | Path recording: every step with the page outcome after it | A finished session can be listed step by step with outcomes |
| U6 | Replay without the model, locator levels 1 and 2 of 3.3 | A recorded path replays with zero model calls |
| U7 | Compare then and now (0.3) | A changed label is reported; a changed date or counter is not |
| U8 | Variants: negative and toggle cases from a recorded path (0.4) | Each variant has a recorded outcome and a status |
| U9 | Baseline confirm: a person marks an outcome as expected | Unconfirmed outcomes are reported as "not yet confirmed", never as pass |
| U10 | Run report with trace | A failed step links to its trace and both outcomes |

### 0.2 "Done before?" search

Three matches, combined into one ranked list:

| Match | How | Catches |
|---|---|---|
| Words | Full-text search over the title, description and rule text of kept and tracked queries | Same question or problem described differently |
| Tables and columns | sqlglot lists the tables and columns in each stored query; kept in `search_entry.refs`; compare with the new query or the tables named | Same data, different wording |
| Rows | Run the new query and each candidate's query; compare the key values returned | Same records affected |

The same search serves "have you seen this issue before?" and "did we already answer this?". The
answer lists each match with why it matched, its status, and its history if it is tracked. If
nothing matches, the bot does the work and offers to keep or track it.

### 0.3 Compare then and now

- Stored per step: the page outline after the step, with changing text (dates, ids, counters)
  replaced by patterns.
- On replay: match today's outline against the stored one with Playwright's snapshot matching.
- Reported differences: element missing, element added, text changed, different screen reached,
  step could not run. Plus new console errors and failed network requests.

### 0.4 Variants

From one recorded path the bot proposes cases; a person picks which to keep.

| Kind | Cases generated |
|---|---|
| Text field | Empty, too long, wrong format, leading and trailing spaces, special characters |
| Number or amount | Zero, negative, over the limit, non-numeric |
| Date | Past, far future, wrong format |
| Required field | Each one left out in turn |
| Toggle or checkbox | Each state |
| Dropdown | Each option, up to a limit |
| Flow | Back button mid-way, repeat the submit, wrong role |

Each variant is a path that shares the recorded steps and changes one thing. Its first outcome is
"not yet confirmed" until a person marks it expected.

### 0.5 Order

1. S1 to S5.
2. D1 to D4 and U1 to U2 (each bot can do one thing end to end).
3. D5 to D7 and U3 to U5 (each bot remembers).
4. D8 to D9 and U6 to U7 (batch and regression).
5. U8 to U10, S6.

### 0.6 What to add next, in order of value

| # | Addition | What it gives | Section |
|---|---|---|---|
| 1 | UI: console and network errors recorded on every step | Catches defects no assertion was written for | 3.1 row 17 |
| 2 | Data: unusual-value detection on tracked history | The batch run flags a tracked value that jumped, without a fixed threshold | `FOUNDATION.md` B8 |
| 3 | UI: heal by the model, as a proposal | Fewer false failures after small page changes | 3.3 levels 3, 4 |
| 4 | Data: charts drawn by the screen from a result and a chart description | Trends and comparisons are readable at a glance; the model produces no values | 2.1 row 16 |
| 5 | UI: coverage from the map | Which screens and elements were never exercised | query over `transition.times_seen` |
| 6 | Data: kept queries as examples | Later questions reuse proven SQL | 2.1 row 6 |
| 7 | UI: failure classes | Separates environment problems from real changes | 3.5 |
| 8 | Data: value matching | Filters use real stored values | 2.4 |
| 9 | Both: notify an owner | A person hears about a jump or a regression | `HANDOFF.md` 10 |
| 10 | Cross-bot attach | A UI finding attached to a data notebook, and the reverse | 1.2 |

Everything else in sections 2 and 3 is later.

### 0.7 Making it work for a language model

The profiles (`PERSON-*.md`) describe a person. The bot is a language model: it sees only what is put
in front of it on each step, it holds a limited amount, and it forgets between steps. So the habits
are not left to the model. Each one is assigned to code, to the model, or to a person.

**Principle:** code remembers, checks and repeats. The model reads, decides and writes. A person confirms.

#### Who does what

| Habit of the best person | Done by | How |
|---|---|---|
| Keep a logbook | Code | Every step is recorded by the run loop. The model is never asked to remember to log |
| Look in the records first | Code | Before the model's first step, the platform runs the searches and puts the top matches in front of it |
| Check a result before trusting it | Code | `sql.run` appends three lines to every result: row count against table size, duplicate keys, null share and date range |
| Know data freshness | Code | Every result carries the last load time of each table read |
| Never do anything destructive | Code | The act tool refuses a dangerous element or a non-test environment; the model cannot override it |
| Compare then and now | Code | Outline matching; the model receives only the differences |
| Generate standard negative cases | Code | Templates per field type (0.4). The model adds cases that need knowledge of the business |
| Classify a failure | Code | Fixed checks (3.5) |
| Numbers in the answer are real | Code | Every number in the answer must appear in a result, or the answer is rejected once and retried |
| Notice a jump | Code | Statistics query over the history |
| Understand the question; ask when unclear | Model | Chooses `answer`, `clarify` or `cannot_answer` |
| Write the SQL; choose the next click | Model | Within the tools the recipe allows |
| Say what a result means; state assumptions | Model | The `explain` part |
| Propose the expected result of a test case | Model | Stored with its source: rule, business, or guess |
| Decide what is correct, keep, confirm | Person | Drafts and "not yet confirmed" until then |

Core additions from the profiles: result checks, freshness, the destructive guard, a notes table
(`note(target, kind, text, author, at)` with kinds finding, decision, assumption, question), a
`finding` table for the UI tester (defect, oddity, question, pointing at a path and step), and the
`cannot_answer` finish. The other profile gaps join the list in 0.6.

#### What the model is given on each step

A fixed layout, in this order. Sizes are starting values to tune, not measured.

| Block | Content | Size (tokens) |
|---|---|---|
| Role and rules | Who it is, the rules in `HANDOFF.md` 2 | 600 |
| Recipe | The procedure for this kind of request (below) | 300 |
| Notebook brief | Generated from the tables each step: subject, attachments with versions, open items, what this notebook has kept so far | 300 |
| Prepared matches | Top results of the searches run in advance: issues, screens, columns, notes | 800 |
| Conversation | The last few messages in full; earlier ones as a summary | 1,000 |
| Steps so far | The latest tool result in full; older ones as one line each with their handle | 1,500 |
| Tools | Only the tools the recipe allows | 800 |

About 5,000 to 6,000 tokens a step, whatever the size of the site map or the schema. Anything larger
stays in the store and is opened by handle when needed.

The notebook brief is what replaces memory. It is rebuilt from stored records on every step, so a
long session or a new notebook starts from the same facts.

#### Recipes: the direction

A recipe is a short stored procedure for one kind of request. A small first call picks the recipe;
the run then follows it.

```yaml
recipe: done-before
when: a person describes a data problem or question and asks whether it is known
prepared: search of kept and tracked queries by words and by tables named; column dictionary entries for those tables
tools: [context.search, context.read, sql.check, sql.run, query.keep, query.track, finish]
steps:
  1. Restate the problem as table, column and condition. If a term has two meanings, clarify.
  2. Read the prepared matches. If one fits, answer from its history.
  3. Otherwise write a query, check it, run it, show the count and five rows.
  4. Ask whether this is what was meant. On yes, keep the query, or track it if it should run again.
finish: [answer, clarify, cannot_answer, track]
stop: 15 steps
```

| Data analyst recipes | UI tester recipes |
|---|---|
| Answer a question | Learn a site or an area |
| Explore or profile a table | Record a path |
| Compare two periods, groups or sources | Run regression on a build |
| Find out why a number moved | Propose and run variants |
| Done before? / seen this issue before? | Investigate a failure |
| Track something over time (issue, measure, check) | Write up a finding |
| Change a tracked rule | |
| Explain a column, table or past result | |

Recipes are data, not code. Adding a kind of request means adding a recipe.

#### Tools shaped for a model

| Rule | Why |
|---|---|
| At most about ten tools per recipe | Fewer choices, fewer wrong calls |
| One tool does the routine | `query.track` checks, runs, and saves the draft in one call; the model does not chain five steps |
| Short result plus a handle | The full result never enters the context |
| An error says what to do next | "Column `val_dt` not found in `payments`. Columns: …" |
| Handles, not descriptions | The model names `e134` or `tracked:17`; code resolves it |

#### How to know it works

For each recipe, keep ten real requests with the outcome a person agreed on. Run them after any
change to a recipe, a rule or a block size. Record steps used, tokens used and whether the outcome
matched. This is the only way to tune the sizes above.


### 0.8 Storing and retrieving

**Goal:** anything the bots know or have stored can be pulled when a request needs it, and nothing
is loaded when it does not.

#### What is stored, and where

| Kind | Examples | Stored as |
|---|---|---|
| Knowledge | Definitions, instructions, how-to-get-in recipes, notes, files, examples | Rows in `context_items`, written or approved by people |
| Bot stores | Site map, paths, findings; column dictionary, issues, kept queries | Each bot's own tables (1.4, 1.5) |
| Work history | Runs, steps, notes, decisions | `runs`, `run_steps`, `note` |
| Large items | Page snapshots, query results, traces, uploaded files | Files; a row holds the path, size and a short summary |

Each thing is stored once. Attachments, notes and findings point to it by handle and version; they
do not copy it.

#### One index over everything

Every searchable thing, whichever table it lives in, also has one row here. The row is written or
updated by code whenever the thing changes.

```sql
search_entry(
  handle,        -- 'screen:42', 'tracked:17', 'column:payments.val_dt', 'item:88', 'note:301'
  kind,          -- screen | element | route | tracked | column | query | item | note | finding | run
  bot,           -- which bot owns it, or null for knowledge
  project_id, subject_id,
  title,         -- one line shown to the model
  body,          -- the words to search: names, labels, descriptions, aliases, rule text
  refs text[],   -- tables, columns, screens it mentions
  status,        -- draft | kept | confirmed
  version, updated_at,
  tsv            -- full-text index over title and body
)
```

Plain Postgres: full-text search on `tsv`, trigram match on `title` for misspellings, array match on
`refs`. No separate search service.

#### Two calls for everything

| Call | Parameters | Returns |
|---|---|---|
| `context.search` | `query`, `kinds?`, `limit` | Up to `limit` lines: handle, kind, title, status, why it matched |
| `context.read` | `handle`, `part?`, `as_of?` | The compact view of that thing (1.4, 1.5), within the size limit |

The store-specific tools (`map.route`, `column.values`) stay for questions that need
structure, such as the shortest route between two screens.

#### Ranking

1. **Scope.** Things attached to this notebook first, then the same subject, then the project.
2. **Trust.** Confirmed before kept before draft.
3. **Match.** Exact handle or name, then `refs` overlap, then full-text rank, then trigram.
4. **Recency** as the tie-break.

Only current versions are searched unless `as_of` is given. A pinned attachment is read at its
pinned version.

#### When retrieval happens

| Moment | Who | What |
|---|---|---|
| Notebook opens | Code | Builds the notebook brief: attachments, their outlines, open items |
| Request arrives | Code | Runs the recipe's prepared searches with the request text; top results go into the "prepared matches" block |
| Knowledge with a trigger | Code | An item marked "always" for this subject is included; an item with trigger words is included when the request contains them |
| During the run | Model | Calls `context.search` or `context.read` when it needs more |
| After a kept result | Code | Writes or updates the `search_entry` row so the next request can find it |

#### Size limits and lifetimes

- Every compact view and every search result list has a token limit. Over the limit, the view is
  grouped (by area, by table) and the model drills down by handle.
- Drafts are deleted after 30 days, run steps after 90, one-off query rows after 7. Kept and
  confirmed things stay. Deleting a thing deletes its `search_entry` row.

#### Limits of this approach

Word search misses a paraphrase that shares no words ("missing value date" against "null
settlement day"). Three things reduce this: aliases on columns and issues, the `refs` match on
tables and columns, and recording each person's wording when a match is confirmed. If the test sets
in 0.7 still show misses, add an embedding column to `search_entry` (pgvector) and merge its results
into step 3 of the ranking. Nothing else changes.

### 0.9 A general analyst, built from six parts

The Data analyst is not an issue tracker. It has six general parts; every kind of request,
including issue tracking, is a recipe that combines them.

| Part | What it does | Tool |
|---|---|---|
| Understand | Tables, columns, meanings, sample values, other names | Dictionary, `context.search`, `context.read` |
| Profile | Describe a table or column: row count, nulls, distinct values, minimum, maximum, most common values, date range | `data.profile` (DuckDB `SUMMARIZE` plus fixed queries) |
| Query | Write, check and run read-only SQL; result checks and freshness attached | `sql.check`, `sql.run` |
| Analyse | Fixed query templates the model fills in, so the arithmetic is done by the database | `data.compare`, `data.breakdown` |
| Keep | Save a query and its meaning so it is reused | `query.keep` |
| Track | Run a kept query on a schedule and keep its values over time | `query.track`, batch runner |

**Analysis templates**

| Tool | Parameters | Returns |
|---|---|---|
| `data.compare` | `query` or table, `measure`, `by` (period, group or source), `a`, `b` | Value for a, value for b, difference, percent change; optional per-group rows |
| `data.breakdown` | `query` or tracked handle, `measure`, `columns[]`, `period?` | For each column, the values that contribute most to the total or to the change, ranked |

Both compile to SQL that passes the same check as any other query.

**What a true analyst does, and which parts cover it**

| Work | Parts used |
|---|---|
| Answer a one-off question | Understand, Query |
| Get to know new data | Understand, Profile |
| Totals, trends, top lists | Query |
| This month against last; one branch against another | Analyse (compare) |
| Reconcile two sources | Analyse (compare by source), Query for the unmatched rows |
| Why did a number move | Analyse (breakdown), Profile |
| Find odd records | Profile, Query |
| Define a measure everyone uses | Keep |
| Recurring report or data check | Keep, Track |
| Production issue: seen before, track, count over time | "Done before?" search, Keep, Track |
| Explain how a figure was produced | Stored run steps and query versions |

**One tracking table for all kinds**

```sql
tracked_query(id, subject_id, kind,        -- 'issue' | 'measure' | 'check'
              title, description, status, owner, review_date, query_id, created_from_run)
tracked_version(tracked_id, n, query_version, rule_text, why, changed_by, changed_at)
tracked_point(tracked_id, run_id, at, value, query_version, data_as_of, restated)
```

- An **issue** is a tracked query whose value is a count of bad records; status open or closed.
- A **measure** is a tracked query whose value is a figure people watch.
- A **check** is a tracked query with a threshold; a point outside it raises a notice.

Where `HANDOFF.md` and sections 1 and 2 say `issue`, `issue_version`, `issue_point`, `issue.track`
and `issue.get`, read `tracked_query`, `tracked_version`, `tracked_point`, `query.track` and
`context.read` on a `tracked:` handle. Scheduled checks (`checks`, `check_results`) fold into the
same tables.

---

## 1. Notebook and context

### 1.1 Behaviour

- A notebook has one bot. Opening one offers two starts:
  - **New**: the bot starts with an empty store for the chosen system and fills it as it works.
  - **From existing**: the person picks stored things to attach. The bot reads them and does not redo the work.
- More context can be attached at any time: a file, a note, a definition, or a part of either bot's store.
- Example: a site was explored last week. A new UI tester notebook attaches that site map. Asked
  "test the refund flow", the bot looks up the route in the map and replays it. It explores only
  where the map has no answer or a stored step no longer matches the page.

### 1.2 Storage

```sql
notebook(id, project_id, bot, subject_id, title, created_by, created_at)
notebook_attachment(id, notebook_id, kind, target_id, part_handle,
                    mode,            -- 'pinned' | 'following'
                    pinned_version, added_by, added_at, removed_by, removed_at)
```

- `kind`: `site_map`, `path`, `flow`, `dictionary`, `metric`, `saved_query`, `tracked_query`, `file`, `note`.
- `part_handle` narrows an attachment to a part: one screen, one route, one table's columns.
- `pinned` freezes the version; `following` takes the latest. Each run records the versions it read.

### 1.3 What every attachable store must provide

| Requirement | Meaning |
|---|---|
| Handles | Every part has a stable id the bot can name: `screen:42`, `route:7`, `column:payments.amount` |
| Outline | A compact text view of the whole store, under a fixed size |
| Open | Return one part in full by handle |
| Search | Find parts by words |
| Version | Every part has a version; reads can be "as of" a version |

The bot is never given a whole store. It gets the outline, then opens or searches by handle.

### 1.4 Site map: the UI tester's store

**Tables** (full columns in `HANDOFF.md` 7): `screen`, `state`, `element`, `element_locator`,
`transition`, `path`, `path_step`, `flow`.

**Screen identity.** Two pages are the same screen when both match:

1. URL template: replace numeric segments, UUIDs and long hex strings with `:id`; drop the query
   string except keys listed for that app.
2. Skeleton hash: take the aria snapshot, replace changing text with patterns (Playwright's
   `convertToBestGuessRegex`), collapse repeated list rows to one, hash the result.

A dialog, open menu or empty list on the same screen is a `state` of it, not a new screen.

**Search index.** One text column per screen: title, headings, element names and labels, route
template. Index it with Postgres full-text search (`tsvector`). No vector database is needed to start.

**What the bot receives, three sizes**

Outline (`map.outline`), one line per screen, about 15 tokens each:

```
app: payments-portal  build: 2026.12.3  screens: 38  roles: maker, checker
s12 /payments              "Payments"          states: list, empty      -> s13 s15 s20
s13 /payments/new          "New payment"       states: form, confirm    -> s12 s14
s14 /payments/:id          "Payment detail"    states: view, approve    -> s12
```

One screen (`map.screen`), elements with handles, about 300 to 600 tokens:

```
s13 /payments/new "New payment" (seen build 2026.12.3, role maker)
state form:
  e131 textbox "Beneficiary"  required
  e132 textbox "Amount"       required
  e133 combobox "Currency"    options: EUR, USD, GBP
  e134 button "Continue"      -> state confirm
state confirm:
  e137 button "Submit"        -> s14 (state view)
```

One route (`map.route`), ready to replay, about 20 tokens per step:

```
route s12 -> s14 as maker (4 steps, last passed 2026-12-09)
1 click e121 button "New payment"        s12 -> s13
2 fill  e131 textbox "Beneficiary"  {beneficiary}
3 fill  e132 textbox "Amount"       {amount}
4 click e134, click e137                 s13 -> s14
```

**Tools**

| Tool | Parameters | Returns |
|---|---|---|
| `map.outline` | `app`, `area?` | Outline above; if over the size limit, grouped by first URL segment |
| `map.search` | `query`, `limit` | Matching screens and elements with handles |
| `map.screen` | `screen`, `state?` | One screen |
| `map.route` | `from`, `to`, `role` | Shortest stored route, or "no route known" |
| `map.diff` | `version_a`, `version_b` | Screens, elements and transitions added, removed, changed |

**Route query.** A breadth-first search over `transition` with a recursive query:

```sql
WITH RECURSIVE walk(state_id, steps, depth) AS (
  SELECT :from_state, ARRAY[]::int[], 0
  UNION ALL
  SELECT t.to_state, w.steps || t.id, w.depth + 1
  FROM walk w JOIN transition t ON t.from_state = w.state_id
  WHERE w.depth < 12 AND NOT t.id = ANY(w.steps)
)
SELECT steps FROM walk WHERE state_id = :to_state ORDER BY depth LIMIT 1;
```

**Staleness.** Each screen and element stores the last build it was seen in. On replay, a step whose
element is not found, or a screen whose skeleton hash differs, marks that part "changed" and the bot
re-observes only that screen.

### 1.5 The Data analyst's stores

| Store | Outline | Open by handle |
|---|---|---|
| Dictionary | One line per table: name, row count, description | One table: columns, types, meanings, sample values |
| Metrics | One line per metric: name, description | Definition, allowed dimensions, compiled SQL |
| Verified examples | Found by search only | Question and SQL |
| Kept queries | Found by search only | Question, SQL, versions, last result summary |
| Tracked queries (issues, measures, checks) | Title, kind, status, latest value | Rule, version history, the table of values over time |

---

## 2. Data analyst

### 2.1 Features

| # | Feature | Genie | Cortex Analyst | WrenAI | How we implement |
|---|---|---|---|---|---|
| 1 | Curated set of tables per space | Up to 50 tables or views | Tables listed in the model | Models | `subject` lists allowed tables; enforced when the query is checked (2.3) |
| 2 | Column meanings and other names | Descriptions, synonyms, hidden columns | `description`, `synonyms` | Column properties | `column_dictionary(description, aliases, hidden)` |
| 3 | Declared joins | Left, right, condition, type | `relationships` | `relationships` with join type | `join_path`; a query may join only along these (2.3) |
| 4 | Named measures, filters, dimensions | SQL expressions of three kinds | `metrics`, `filters`, `dimensions`, `facts` | Cubes: measures, dimensions | `metric(kind, name, expr, aliases, instructions)`; compiled to SQL by `metric.query` |
| 5 | Instructions | General instructions, up to 100 | `custom_instructions`, split by stage | Instructions with scope | Context items of kind instruction, with a scope; searched per request |
| 6 | Verified question and SQL pairs | Example SQL queries | `verified_queries` with who and when | `store_query`, `recall_queries` | `verified_example`; searched before SQL is written; the answer says when one was used |
| 7 | Matching a word to a stored value | Up to 120 columns, 1,024 values each | `sample_values`, search service | — | `column_value` table (2.4) |
| 8 | Answer or suggest, never guess | Suggested questions | Returns SQL or suggestions, never both | — | `finish` part is `answer` or `clarify` with up to 3 answerable questions |
| 9 | Says how it got there | `thoughts`, query description | Text block with interpretation | — | `explain` part: the interpretation, tables, filters, metric used |
| 10 | Visible progress | Status: fetching, filtering, asking, executing | Streaming | — | `runs.status` values in 2.2, sent to the screen as events |
| 11 | Read-only, limits | Runs on a warehouse | Caller runs the SQL | Read-only check; 1,000 rows, cap 10,000 | 2.3 |
| 12 | Check without running | — | — | `dry_run` | `sql.check`: full check plus engine `EXPLAIN`, no rows |
| 13 | Feedback | Yes / Fix it / Request review | Positive or negative with message | — | `feedback(run_id, rating, message)`; "request review" opens a proposal |
| 14 | Benchmark of gold questions | Up to 500, automatic rating | — | — | 2.5 |
| 15 | Masked and filtered data | Masked columns excluded from sampling | — | Row and column access rules | `column_dictionary.mask`; masked columns never sampled or shown |
| 16 | Charts | Yes | No | No | Chart drawn by the screen from the result and a chart spec; the model never produces values |

Beyond these products, already in our design: tracked issues, scheduled checks, lineage.

### 2.2 Request pipeline

| Step | Status shown | What happens |
|---|---|---|
| 1 | `reading_context` | Load attachments' outlines; search instructions, metrics, verified examples with the question |
| 2 | `matching` | If a verified example matches closely, reuse its SQL with new parameters. Look up quoted words in `column_value` |
| 3 | `deciding` | Can the listed tables and metrics answer? If not, finish with `clarify` and suggestions |
| 4 | `writing` | Use a metric if one fits; otherwise write SQL |
| 5 | `checking` | The check in 2.3. On failure the error goes back to the model for one retry |
| 6 | `running` | Read-only connection, time limit, row limit + 1 |
| 7 | `answering` | Answer drawn from result fields; number check; `explain` part; offer to keep |

### 2.3 Query check (sqlglot, order matters)

1. Parse; exactly one statement.
2. Root is a select or set operation; no write, DDL, command, `SELECT INTO` or lock anywhere in the tree.
3. Every function is on an allow-list.
4. The query reads at least one table.
5. `qualify` against the dictionary: every table is allowed for this subject, every column exists.
6. Every join matches a `join_path` row and lands on a key; many-to-many refused.
7. `annotate_types`: no sum over text, no date compared with text.
8. Hidden or masked columns are not selected in the clear.
9. Engine `EXPLAIN` succeeds.

Then run with: DuckDB connection `read_only=True`; an interrupt after the time limit; wrap as
`SELECT * FROM (<query>) LIMIT n+1` to detect truncation.

### 2.4 Value matching

```sql
column_value(column_id, value, value_norm, count)   -- text columns with few distinct values
```

Filled by the dictionary scan for text columns under a distinct-value limit (Genie uses 1,024 values
and 127 characters; Dataherald uses 60). Masked columns are skipped. Tool
`column.values(column?, search)` returns matches by normalised text and trigram similarity. A filter
on a text value that is not in this table is a check warning.

### 2.5 Benchmark

```sql
benchmark_question(id, subject_id, question, gold_sql)
benchmark_run(id, subject_id, started_at, context_versions jsonb)
benchmark_result(run_id, question_id, rating, produced_sql, reason)
```

Rating, following Genie's published rule: **good** when the result sets are equal ignoring row order,
numbers compared to four significant digits, first 5,000 rows; **bad** on error, empty result or
extra columns; otherwise **needs review**. Run it after any change to instructions, metrics or
examples, and compare with the previous run.

---

## 3. UI tester

### 3.1 Features

| # | Feature | Momentic | Datadog Synthetics | Playwright | How we implement |
|---|---|---|---|---|---|
| 1 | Steps written in plain language | `click: Checkout`, `assert: …` in YAML | Recorded steps | Code | `test_step(verb, element_id, description, value_ref, assertion)`; code is generated from steps |
| 2 | Recording by doing | AI `act` | Browser recorder | Codegen recorder | The bot acts through `act`; every action writes a `path_step` |
| 3 | Several ways to find one element | Position, look, text, nearby structure | Set of locators, each unique | One best selector, scored | `element_locator` rows: every unique candidate with Playwright's score, plus a stable hash |
| 4 | Step cache: no AI on a passing replay | Per step, saved on pass, 14-day expiry | — | — | Stored steps replay directly; the model is called only on a miss |
| 5 | Heal for this run | Re-find from the description | Recompute broken locators after a passing run | Healer edits the test | 3.3 |
| 6 | Permanent fix | Pull request with the edit | Silent update | Edit | A proposal showing old and new locator with evidence; a person approves |
| 7 | Recover from surprises | Temporary steps, at most 3 per run | — | — | Up to 3 extra steps (close banner, dismiss dialog), logged, never saved to the test |
| 8 | Reusable blocks | Modules with parameters | Subtests, two levels | Fixtures | A `flow` can call another flow with parameters |
| 9 | Sign-in reuse | Saved cookies and storage per role with a lifetime | Cookies, headers, certificates | `storageState` | `auth_state(role, file, expires_at)`; a sign-in flow refreshes it |
| 10 | One-time codes | Email, SMS, TOTP | Email, TOTP | — | TOTP from a named secret; email and SMS later |
| 11 | Variables and secrets | Environment values | Variables, secret flag | Secrets by name | `value_ref` names a variable; values substituted at run time and hidden in output |
| 12 | Assertions | Text, element, attribute, style, AI assert, soft variants | Content, attribute, presence, URL, file, request count | Snapshot match, `expect` | Fixed list in 3.4 |
| 13 | Visual check | Golden image diff; AI visual assert | Screenshots per step | `toHaveScreenshot` | `toHaveScreenshot` with stored golden files; AI visual judgement later |
| 14 | Network | Mock, record, request steps | HTTP step, request assertions | `route`, HAR | `request` step and `mock` step through Playwright routing |
| 15 | Failure classification | Bug, flake and other classes; routes to heal, warn, fail | Retry rules | Trace | 3.5 |
| 16 | Quarantine | Flaky tests run without blocking | — | `fixme` | `quarantine(test_id, reason, until)` set by rule on pass rate |
| 17 | Evidence | Run viewer with cache hit or miss | Screenshot per step, HAR | Trace zip | Playwright trace per run; step record says which locator matched |
| 18 | Schedule and pipeline | Command line, sharding | Schedules, locations, alerts | Test runner | Generated tests run with the Playwright runner; schedule through `checks` |
| 19 | Site map reused across sessions | — | — | — | Section 1.4. None of the three has this |

### 3.2 Test storage

Steps are rows. Two text forms are generated from them: a Momentic-style YAML for people to read and
review, and Playwright code to run.

```yaml
test: refund-payment
start: route s12 as checker
steps:
  - click: e121 "New payment"
  - fill: {into: e132 "Amount", value: "{amount}"}
  - assert: {element: e140 "Status", text: "Refunded"}
```

### 3.3 Finding an element on replay

Tried in order; the first that matches exactly one element wins:

1. Stored locators by score (test id, role and name, label, text, CSS id).
2. Stable hash over role, name, static attributes and landmark path.
3. Accessible name within the same landmark.
4. Model: new snapshot plus the element's description, one attempt.

Levels 1 and 2 pass silently and update hit counts. Level 3 or 4 passes the step for this run and
creates a `heal_event` and a proposal. A locator typed by a person is never healed: the test fails,
as in Datadog. Healing is skipped when the page returned a server error or crashed.

### 3.4 Assertions

`visible`, `hidden`, `text`, `value`, `attribute`, `checked`, `count`, `url`, `page_contains`,
`page_not_contains`, `snapshot` (aria template), `screenshot`, `request_made`, `download`. Each may
be `soft` (record and continue).

### 3.5 Failure triage

After a failed run, a fixed order of checks produces a class before any model is asked:

| Class | Decided by | Action |
|---|---|---|
| Environment | Server error, crash, sign-in page shown | Retry once; no heal |
| Locator | Element not found, screen skeleton unchanged | Heal (3.3) |
| Changed screen | Skeleton hash differs | Re-observe the screen; propose a map update |
| Flaky | Passes on retry | Count; quarantine by rule |
| Assertion | Element found, value differs | Report as a possible defect with trace evidence |

The model writes the explanation from the trace; it does not choose the class.

---

## 4. Build order

| Step | Data analyst | UI tester |
|---|---|---|
| 1 | Read-only connection, limits | Browser session, observe, act, settle |
| 2 | Query check 1 to 5 | Map writer: screens, states, elements, locators |
| 3 | Dictionary scan and `column_value` | Outline, search, screen, route tools |
| 4 | Verified examples and instructions search | Replay with locator levels 1 and 2 |
| 5 | Metrics and join check | Tests from steps; assertions; trace |
| 6 | Answer-or-suggest, explain, feedback | Heal levels 3 and 4 with proposals |
| 7 | Benchmark | Triage, quarantine, sign-in reuse |
| 8 | Issues and checks | Visual checks, network steps, reusable flows |

Shared, built first: notebooks and attachments (1.2), the run loop, proposals.

## 5. Not verified

- Genie, Cortex Analyst, Momentic and Datadog are described from public documentation; internals are unknown.
- The site-map views in 1.4 and their token counts are estimates; none has been measured.
- The URL template and skeleton rules have not been tried on a real application.
- DuckDB as the engine is an assumption about the target repository.
