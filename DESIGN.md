# Design document: Data analyst and UI tester

What each bot must do, measured against the best products, and how to implement each feature.
Section 0 is self-contained and is what to build. The written recipes are in `RECIPES.md`. Rules, table columns and how to fit this to the target repository are in the appendices.

**Reference products**

| Bot | Closed products (public documentation only) | Open source (source read, not run) |
|---|---|---|
| Data analyst | Databricks Genie, Snowflake Cortex Analyst | WrenAI core, sqlglot |
| UI tester | Momentic, Datadog Synthetic browser tests | Playwright (with its MCP server and test agents) |

For the closed products we know what they do and the formats they publish, not their internal code.
"How we implement" is our design, not theirs.

---

## 0. Core design: two general roles

Sections 1 to 3 list everything the reference products do. This section is what to build. It
describes each bot as the whole job a skilled person does, not one task. The role reviews behind it
are `ROLE-DATA-ANALYST.md` and `ROLE-UI-TESTER.md`.

### 0.1 The two roles

- **Data analyst.** Works out what is really being asked, gets to know the data, answers with safe
  queries, compares, explains why a number moved, reconciles sources, presents the result with its
  caveats, and keeps what was agreed so it is not redone. Tracking a production issue over time is
  one use of the same parts.
- **UI tester.** Checks that an application does what it should and reports what it does not. It
  learns the application, plans, designs cases with an expected result, runs them, checks, and
  reports. Regression, toggles and negative cases are some of the work, not all of it.

Both follow 0.7: code remembers, computes and checks; the model reads, decides and writes; a person
confirms.

### 0.2 Data analyst

**Parts**

| Part | What it does | Tools |
|---|---|---|
| Frame | Turns a request into measure, population, period, grain and purpose. An empty slot means ask | Question frame in every recipe |
| Understand | Tables, columns, meanings, other names, what one row is, known quirks | `context.search`, `context.read` |
| Profile | Describes a table or column | `data.profile`, `data.stats` |
| Query | Writes, checks and runs read-only SQL. Each result gets a name (`r1`, `r2`) and a later query can read it as a table | `sql.check`, `sql.run`, `file.load` |
| Analyse | Fixed templates the model fills in; the database does the arithmetic | `data.compare`, `data.breakdown`, `data.trend`, `data.match` |
| Present | Written answer in a fixed template, a chart description, an export file | `finish`, `result.export` |
| Keep | Saves a query, a measure definition or a whole answer for reuse | `query.keep`, `metric.define`, `note.add` |
| Track | Runs a kept query on a schedule and keeps its values over time | `query.track`, batch runner |

**Tools that compute**

| Tool | Parameters | Returns |
|---|---|---|
| `data.profile` | table, column? | Row count, nulls, distinct values, minimum, maximum, most common values, date range |
| `data.stats` | result or column, measure, by? | Count, mean, median, percentiles, spread, histogram buckets. A rate comes with its numerator and denominator. Results under the minimum count are flagged |
| `data.compare` | measure, by (period, group or source), a, b | Value a, value b, difference, percent change, optional per-group rows |
| `data.breakdown` | measure, columns[], period? | For each column, the values contributing most to the total or the change |
| `data.trend` | measure, period unit, range | Series with incomplete periods marked |
| `data.match` | a, b, key, compare[] | Only in a, only in b, differing; three counts and example rows |
| `file.load` | uploaded CSV or spreadsheet | A temporary read-only table, profiled on load |
| `result.export` | result, format | A draft file; masked columns removed |

**What every `sql.run` result carries** (code, not the model): a summary chosen by shape (single
value, table, series), row counts before and after each join against the table's key, null share,
date range, freshness of each table read, and a truncation flag. The model never pages through rows.

**Answer template.** Every answer has: the answer, how it was derived, assumptions, checks done,
data as-of and period (resolved dates, time zone), and what is not known. An empty section is
refused. Finish types: `answer`, `clarify`, `cannot_answer`.

**Rules that make the answer trustworthy** (all enforced by code)

| Rule | Meaning |
|---|---|
| Frame slots carry a source | Each slot is stated, from a metric, or assumed. Assumed slots are printed under "assumptions". The bot asks only when a slot is empty or two readings would change the result |
| Grain on every result | The summary says what one row is and how many duplicate keys the result itself has, not only its joins |
| Warnings block | An unresolved check warning stops `answer`. The model must fix the query or state why the warning does not apply |
| Tie-out | When a metric, kept query or expectation covers the figure, code compares and prints the difference. If none exists, the answer says "not tied to any control" |
| Checks written by code | The "checks done" section is produced by code from what actually ran. The model cannot edit it |
| Values by reference | The answer cites result fields (`r3.total`); code inserts and rounds the value. If the retry after a rejected number also fails, the run ends as partial with a hand-over |
| `cannot_answer` content | What is missing, the nearest thing that can be answered, and who to ask |

**Named results.** A result name (`r1`) lasts for the notebook. It is registered as a temporary
read-only table with its columns, so a later query over it passes the query check.

**Files and matching.** `file.load` asks for sheet and header row and reports unusable rows.
`data.match` normalises keys (trim, case, leading zeros) and takes a numeric tolerance.

**Stores**

| Store | Holds |
|---|---|
| Dictionary | Tables and columns: type, meaning, other names, sample values, "one row is…", key columns, mask |
| Calendar | Day, business day, month end, reporting period |
| Metrics | The one home for a named measure. Kept and tracked queries point to it |
| Kept queries and kept answers | Query versions, data as-of, result handle. A kept answer is never deleted by the clean-up rules |
| Tracked queries | Kind (issue, measure, check), versions, and points over time; a point may carry a breakdown (`dims`) or a result handle, not only one number |
| Notes | Finding, decision, assumption, quirk, question, event, lesson, open item — attached to a table, query or result |
| Expectations | What is normal for a figure, column or total (0.9) |

**Recipes**

| Recipe | Produces |
|---|---|
| Answer a question (the reference recipe) | Answer with query and caveats |
| Explore or profile a table | Profile and draft dictionary notes |
| Describe a distribution | Statistics and histogram |
| Trend over time | Series and chart |
| Compare two periods, groups or sources | Values, difference, per-group rows |
| Segment | Table by group |
| Find out why a number moved | Ranked contributors, after load and rule checks |
| Reconcile two sources | Unmatched and differing records |
| Data quality review | Findings by column |
| Find unusual records or values | Ranked list with the reason |
| Analyse an uploaded file | Profile, joins to tables, answer |
| Define a measure | Draft metric |
| Done before? | Matches with status and history |
| Track over time (issue, measure, check) | Draft tracked query |
| Change a tracked rule | New version, old and new run on the same day, marker on the history |
| Recurring report | Kept set of queries with a layout |
| Data pull and export | File plus its specification |
| Review a query or a number | Explanation, checks, differences |
| Explain a column, table or past result | Plain explanation with source |
| Write up or hand over | Summary built only from stored records |

**Work list**

| # | Work | Done when |
|---|---|---|
| D1 | Register a source; read-only connection; time and row limits | A write fails at the connection even if the check is bypassed |
| D2 | Schema scan into the dictionary, with grain, key columns and quirk notes that people fill in | The outline of a 200-table source fits the size limit |
| D3 | Query check (2.3) | Ten known-bad statements are refused; a query over `r1` is accepted |
| D4 | `sql.run`: named results, result summary by shape, join and null checks, freshness | A join that multiplies rows produces a warning line |
| D5 | `data.profile`, `data.stats`, minimum-count flag | A new column is described without the model writing SQL |
| D6 | Templates: compare, breakdown, trend, match | "Why did this move?" returns ranked contributors computed by a query |
| D7 | Question frame and answer template, enforced by code | An answer with an empty "assumptions" or "as-of" section is refused |
| D8 | Calendar table and period resolution | "Last month" is shown back as two dates |
| D9 | `file.load` | An uploaded file can be joined to a table in the same session |
| D10 | Chart description drawn by the screen; `result.export` | The model supplies no values for a chart |
| D11 | Keep: kept queries, metrics, kept answers | A kept answer can be reproduced a year later |
| D12 | Track: tracked queries with versions and points; batch runner; history answer | A rule changes without losing earlier points; one failing query does not stop the others |
| D13 | "Done before?" search (0.5) | A reworded question or issue finds the stored one |
| D14 | Notes and open items | A decision shows who made it, when and why |

### 0.3 UI tester

**Parts**

| Part | What it does | Tools and tables |
|---|---|---|
| Learn | Builds and reuses the map of the application | `map.*` (1.4) |
| Plan | Scope, risks, roles, data, when to stop; requirements to cover | `requirement`, plan note, `risk` on screens and paths |
| Design | Cases with an expected result written before the run, and where that expectation came from | `test_case`, `cases.generate` |
| Run | Acts and records; replays stored steps without the model; loops over a table of inputs; switches role mid-flow | `act`, replay, `path.run_table`, step verbs `switch_role`, `capture`, `wait_until` |
| Check | Compares actual with expected; runs standing checks on every step | Assertions (3.4), standing checks below |
| Report | Findings with a lifecycle, results per run, coverage, handover | `finding`, `test_result`, coverage queries |
| Safety | Refuses the wrong environment and dangerous actions; records test data | Environment allow-list, `dangerous` on `element`, `test_data` |

**Where the expected result comes from**

| Source | Meaning | Status until confirmed |
|---|---|---|
| Requirement | A rule or acceptance criterion says so | Pass or fail at once |
| Business | A person stated it | Pass or fail at once |
| Baseline | What a confirmed earlier run showed (the page outline with changing text replaced by patterns) | Pass or fail at once |
| Guess | The model's proposal | "Not yet confirmed"; never shown as pass |

Result statuses: pass, fail, blocked, not run, not yet confirmed.

**Tools that compute**

| Tool | Parameters | Returns |
|---|---|---|
| `cases.generate` | fields with type, minimum, maximum, required, options; technique | Boundary rows (at, just under, just over), class rows, or pairwise combinations, as a table |
| `path.run_table` | path, rows | Runs every row with no model call: counts and the failing rows |
| `wait_until` | condition, timeout | Reloads and checks at intervals |
| `matches_query` (assertion) | kept query, parameters | Whether a value on the page equals the result of a query a person kept in a data notebook |
| `a11y.scan` | screen state | Accessibility issues by rule (axe-core) |
| `file.read` | downloaded file | Rows to compare with the page |

**Standing checks on every step** (code): console errors, failed network requests, step duration, a
screenshot, plain layout facts (overlap, clipped text, sideways scroll), accessibility on each new
screen state. The model receives only the top issues with counts.

**Seeing and acting**

| Tool | Parameters | Returns |
|---|---|---|
| `observe` | scope? (an element handle), find? (text) | The page outline, one line per element with a handle. Over the size limit, the outline is cut to landmarks and the model narrows by scope or find |
| `act` | handle, verb (click, fill, select, check, upload, key, hover), value? | What changed: new screen or state, the differences in the outline, and any standing-check issues |

- A handle is valid only for the observation it came from. After any `act`, old handles are refused.
- "Settle" is Playwright's rule (`FOUNDATION.md` A1): wait, then wait for navigation or for the
  requests the action started, then wait again.
- A screen the outline cannot represent (canvas, a frame that cannot be read, a virtual list) is
  marked "not readable" by code and listed under not tested.

**Safety by default**

- Any element whose name or role suggests delete, submit, approve, send, pay, cancel or confirm is
  treated as dangerous until a person clears it on the map. Nobody has to mark an application first.
- A dangerous action is refused unless a person approves that element for that run. The approval is
  stored with the run: who, which element, when.
- Each test case names a set-up path and a clean-up path. Code runs the clean-up at the end and
  every report shows what was "not cleaned".

**Reproduce before reporting.** Before a finding leaves draft, code replays its steps from a clean
start. Attempts and successes are stored on the finding. One that does not reproduce is filed as an
oddity, not a defect.

**Approval of derived cases.** A case table whose expected values the model derived from a
requirement is shown to a person once before its first run. Only then is its source "requirement".

**Tables and files**

| Tool or assertion | Does |
|---|---|
| `table.read` | Reads a column or all rows across pages |
| `sorted`, `all_rows_match`, `total_equals` | Order, a filter holding for every row, a total; computed by code |
| `compare` | Rows of a downloaded file against values on the page, with sums done by code |

`cases.generate` accepts constraints ("field B is required when A is X"). `path.run_table` accepts
conditional steps and, per row, the expected message and the field it appears on.

**One test model.** A `path` is what was done. A test is a path plus purpose, requirement, data,
expected result and assertions (`test_case`). "Flow" means a named path that other tests can call.

**Variant templates** used by `cases.generate` and for any recorded path: empty, too long, wrong
format, special characters; zero, negative, at the limit, just under, just over; each required
field left out; each toggle state; each dropdown option; back mid-way, repeat submit, refresh,
second tab, session timeout, wrong role.

**Stores**

| Store | Holds |
|---|---|
| Map | Screens, states, elements with ranked locators, transitions, risk and dangerous marks |
| Paths | Steps with the outcome after each |
| Requirements and test cases | `requirement(id, text, source, status)`; `test_case(requirement_id, path_id, data, expected, expected_source, status)` |
| Results | One row per test run: test, build, role, browser, viewport, result, failure class, duration |
| Findings | Defect, oddity or question: steps, expected, actual, severity, status, build found, build fixed, evidence |
| Test data | What each run created, and whether it was cleaned up |
| Sign-in states | One saved session per role |
| Notes | Plan, decision, assumption, question, event, lesson, open item |
| Expectations | What is normal for a screen or path: duration, text, totals (0.9) |

**Recipes**

| Recipe | Produces |
|---|---|
| Learn a site or an area | Map |
| Plan testing | Plan draft with scope, risks and what will not be tested |
| Test against a requirement | Requirements, cases, results |
| Design cases for a form or rule | Case table with expected results |
| Run cases over a table | Result per row |
| Record a path | Path with outcomes |
| Explore with a charter | Session notes and draft findings, within a step budget |
| Test a flow across roles | One test with role switches |
| Check permissions | Role-by-action table |
| Smoke check | Short pass or fail list |
| Run regression on a build | Differences from before |
| Verify a fix | Retest result and nearby checks |
| Check quality aspects | Findings on accessibility, browsers, sizes, layout, speed, wording |
| Check the screen against the data | Match or mismatch |
| Investigate a failure | Class and explanation |
| Write up a finding | Defect, oddity or question, after a duplicate search |
| Report and hand over | Tested, failed, blocked, not tested, open questions |

**Work list**

| # | Work | Done when |
|---|---|---|
| U1 | Browser session: observe, act, settle, dialogs | A click on a stale handle is refused, not guessed |
| U2 | Safety: allowed environments, dangerous elements, test data record | A dangerous button is never pressed without a person's approval |
| U3 | Sign-in per role; `switch_role`; `capture` | A maker-then-checker flow runs as one test |
| U4 | Map writer (1.4) | Visiting the same page twice creates one screen |
| U5 | Map tools: outline, search, screen, route | "How do I reach X as role Y" is answered without opening a browser |
| U6 | Path recording with outcomes | A finished session can be listed step by step |
| U7 | Requirements and test cases with expected result and its source | A case from a requirement passes or fails on its first run |
| U8 | `cases.generate` and variant templates | Boundary and pairwise rows are produced by code |
| U9 | Replay without the model; `path.run_table`; `wait_until`; browser and viewport parameters | 200 rows run with zero model calls |
| U10 | Checks: assertions against expected; baseline comparison; `matches_query` | A changed label is reported; a changed date or counter is not |
| U11 | Standing checks on every step; `a11y.scan`; `file.read` | A console error on a passing step appears in the report |
| U12 | Findings with lifecycle, duplicate search, retest of fixed findings | A finding marked fixed is replayed on the next build |
| U13 | Result history; failure classes (3.5) plus blocked, data missing, expected unclear | "How did this behave in the last five builds" is one query |
| U14 | Coverage and report: by requirement first, by map second; against the plan | Every report lists what was not tested |
| U15 | Plan note with risk order; exploratory session with a charter | High-risk paths run first |

### 0.4 Shared work list and order

| # | Work | Done when |
|---|---|---|
| S1 | Notebook and attachment tables; start new or from existing (1.2) | A run lists the versions it read |
| S2 | Run loop: queue, step written before the tool runs, step limit, typed finish | A killed worker resumes from its written steps |
| S3 | Tool result shape: short text for the model, handle, full result stored | No tool returns more than the size limit to the model |
| S4 | Store contract and the search index (0.8) | Both bots' stores answer search and read through the same two calls |
| S5 | Recipes as data; the step package (0.7) | Adding a kind of request needs no code |
| S6 | Secrets by name | No secret value appears in a step or log |
| S7 | Scheduler (reuse the target repository's if it has one) | A job runs at a set time and records the outcome |
| S8 | Test set: ten agreed requests per written recipe, rerun after any change; time per step and per answer recorded | A change to a recipe shows its effect on outcomes and on time before it is used |

Order:

1. S1 to S6, S8.
2. One thing end to end: D1–D4, D7; U1–U3.
3. Know the subject: D2, D5, D8; U4–U6.
4. The general work: D6, D9, D10; U7–U11.
5. Remember and repeat: D11–D14; U12–U15; S7.

Later, in order of value: unusual-value detection on any series; repair of a broken step by the
model as a proposal; golden-image comparison; cohort template; run-cost estimate and sampling;
small-group suppression; shortest reproduction (`path.minimise`); smoke `suite` label; emails and
notifications; value matching (2.4); benchmark per recipe (2.5).

### 0.5 "Done before?" search

One search over everything in the index (0.8): kept and tracked queries, kept answers, metrics,
notes, findings, test cases. Three matches, combined into one ranked list:

| Match | How | Catches |
|---|---|---|
| Words | Full-text search over title, description and rule text | The same thing described differently |
| References | The tables, columns, measures or screens each thing mentions (`search_entry.refs`) | Same subject, different wording |
| Rows | For lists of records only: run both queries and compare the key values | The same records affected |

The answer lists each match with why it matched, its status, and its history if tracked. If nothing
matches, the bot does the work and offers to keep or track it.

### 0.6 Changes to the later sections

- **2.2** is a loop, not one query: frame, query, check, build on the result, answer.
- **2.3** allows earlier named results and loaded files as inputs, and allows a join that is not a
  declared path with a warning and a row-count check.
- **Measures** have one home, the metric. A tracked query of kind `measure` points to a metric.
- **Retention:** kept answers and the steps behind them are exempt from the 30, 90 and 7-day deletes.
- **3.2:** a test is steps and assertions plus purpose, requirement, starting data and expected result.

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
| Check a result before trusting it | Code | `sql.run` attaches checks chosen by the result's shape: row counts through joins, duplicate keys, null share, date range |
| Know data freshness | Code | Every result carries the last load time of each table read |
| Never do anything destructive | Code | The act tool refuses a dangerous element or a non-test environment; the model cannot override it |
| Compare then and now | Code | Outline matching; the model receives only the differences |
| Generate cases | Code | `cases.generate` and the variant templates (0.3). The model supplies field rules and cases that need knowledge of the business |
| Classify a failure | Code | Fixed checks (3.5) |
| Numbers in the answer are real | Code | Every number in the answer must appear in a result, or the answer is rejected once and retried |
| All arithmetic and statistics | Code | Sums, differences, percent change, rates with numerator and denominator, percentiles, period boundaries, rounding, ranking. The model copies named fields and never calculates |
| Understand the question; ask when unclear | Model | Chooses `answer`, `clarify` or `cannot_answer` |
| Write the SQL; choose the next click | Model | Within the tools the recipe allows |
| Say what a result means; state assumptions | Model | The `explain` part |
| Propose the expected result of a test case | Model | Stored with its source: rule, business, or guess |
| Decide what is correct, keep, confirm | Person | Drafts and "not yet confirmed" until then |

#### What the model is given on each step

A fixed layout, in this order. Sizes are starting values to tune, not measured.

| Block | Content | Size (tokens) |
|---|---|---|
| Role and rules | Who it is, the rules in Appendix A | 600 |
| Recipe | The procedure for this kind of request (below) | 300 |
| Notebook brief | Generated from the tables each step: subject, attachments with versions, open items, what this notebook has kept so far | 300 |
| Prepared matches | Top results of the searches run in advance: definitions, columns, kept queries, past answers, screens, test cases, notes | 800 |
| Conversation | The last few messages in full; earlier ones as a summary | 1,000 |
| Steps so far | The latest tool result in full; older ones as one line each with their handle | 1,500 |
| Tools | Only the tools the recipe allows | 800 |
| Progress | Kept by code: current recipe step, the plan, cases or screens done and left | 300 |
| Flags | Lessons for this recipe (at most five), events that overlap, failed expectations and check warnings | 400 |

About 6,000 to 7,000 tokens a step, whatever the size of the site map or the schema. Anything larger
stays in the store and is opened by handle when needed.

The notebook brief is what replaces memory. It is rebuilt from stored records on every step, so a
long session or a new notebook starts from the same facts.

#### Recipes: the direction

A recipe is a short stored procedure for one kind of request. A small first call picks the recipe;
the run then follows it.

```yaml
recipe: answer-a-question
when: a person asks for a figure, a list or an explanation from the data
prepared: dictionary entries, metrics, kept queries, past answers and notes that match the request
tools: [context.search, context.read, data.profile, sql.check, sql.run, data.compare, data.stats, finish]
steps:
  1. Fill the question frame: measure, population, period, grain, purpose. An empty slot: clarify.
  2. Read the prepared matches. If a kept answer or metric fits, use it.
  3. Otherwise query in stages; read the checks attached to each result before going on.
  4. Answer in the template: answer, how derived, assumptions, checks, as-of, not known.
finish: [answer, clarify, cannot_answer]
stop: 15 steps
```

The written recipes are in `RECIPES.md`: six per bot plus one general recipe used when none fits.
The person sees which recipe was picked and can change it; a run may switch recipe once. The longer
lists in 0.2 and 0.3 are added later as more recipes. Recipes are data, not code.

Step limits: 15 for a question, 25 to 40 for an analysis, 60 for site work. At the limit, code
writes a hand-over (results so far, the open step) and the person can extend.

Notes and lessons: every recipe may propose a note or a lesson with `note.add`. It is a draft until
a person confirms it.

#### Tools shaped for a model

| Rule | Why |
|---|---|
| At most about ten tools per recipe | Fewer choices, fewer wrong calls |
| One tool does the routine | `query.track` checks, runs and saves the draft in one call; `path.run_table` runs hundreds of rows in one call; the model does not chain five steps |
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
| Bot stores | Site map, paths, requirements, test cases, results, findings; dictionary, metrics, kept queries and answers, tracked queries | Each bot's own tables (1.4, 1.5) |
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
  kind,          -- table | column | metric | query | answer | tracked | file | screen | element | route |
                 -- path | requirement | test_case | finding | expectation | item | note | run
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
  confirmed things stay, including a kept answer and the steps behind it. Deleting a thing deletes its `search_entry` row.

#### Limits of this approach

Word search misses a paraphrase that shares no words ("missing value date" against "null
settlement day"). Three things reduce this: other names on columns, metrics and tracked queries, the `refs` match on
tables and columns, and recording each person's wording when a match is confirmed. If the test sets
in 0.7 still show misses, add an embedding column to `search_entry` (pgvector) and merge its results
into step 3 of the ranking. Nothing else changes.

### 0.9 Covering the judgement gaps

The target is a very diligent junior with excellent notes, working under someone who decides. A
junior lacks judgement and makes up for it in six ways: asks, is told what matters, compares with
what is normal, hears what changed, learns from every correction, and shows their work for review.
Each of those is built in. None of it makes the bot a judge; it makes sure the right thing reaches
the person who is.

| Gap | What a good junior does | How the bot does it | Who |
|---|---|---|---|
| Does not know what matters | Is told which accounts, tables and screens are critical, and puts those first | An `importance` mark (critical, normal) on tables, columns, metrics, screens, paths and requirements. Reports and findings are ordered by importance first, size second. Anything it could not rank is listed as "not ranked" | Person marks; code orders |
| Cannot sense that something is wrong | Compares with what is normal | **Expectations** (below) checked against every result and page. Every result is also compared with the last value of the same kept query or test. Anything outside is listed under "unexpected" | Person or history sets; code checks |
| Does not hear what changed | Reads the release notes; is told about the migration | **Events**: dated notes about releases, migrations, outages, late loads, with the tables or screens affected. Any event overlapping the period or subject of a request is put in front of the model. When a number jumps or a screen changes and no event explains it, the bot asks | Person or a feed writes; code feeds |
| Cannot decide what is correct | Asks, once, and writes down the answer | **Questions**: a question with evidence and options goes to an owner. The answer is stored as an expectation, a requirement or a note, with who answered. The same question is not asked twice | Model asks; person answers; code stores |
| Does not invent a new angle | Learns from each thing they missed | **Lessons**: when a person corrects the bot or finds something it missed, that becomes a standing line for that recipe and subject. Each recipe also ends with "what else?": up to three further checks, labelled as suggestions | Person corrects; code feeds; model suggests |
| Cannot see what the text outline hides | Looks at the screen | A screenshot on every step. Code tests plain layout facts. On a new or changed screen, a vision model answers a short fixed list (overlapping, cut off, unreadable, looks broken). Changed screens are shown to a person side by side | Code and model; person reviews |

**Expectations**

```sql
expectation(id, target,         -- a metric, kept query, column, screen or path
            kind,               -- range | equals | never_null | max_duration | matches_total | text
            rule jsonb,         -- e.g. {"min": 900, "max": 1100} or {"total_of": "query:12"}
            source,             -- person | history | requirement
            set_by, set_at, review_date)
```

- Set by a person ("daily payments are between 900 and 1,100"; "this page loads in under 3 seconds";
  "these two totals must agree"), taken from a requirement, or proposed from history and confirmed.
- Code evaluates every matching expectation whenever its target is read or run. The model receives
  one line for each one that failed.
- Expectations have a review date, so "normal" does not go stale.

**Events, questions and lessons** are kinds of note, so they use the table and search already in
the design:

| Kind | Fields beyond the note | Fed to the model when |
|---|---|---|
| `event` | From, to, tables or screens affected | The request's period or subject overlaps |
| `question` | Owner, options, evidence handles, answer, answered by | Listed in the notebook brief until answered |
| `lesson` | Recipe, subject | Every run of that recipe on that subject |

**Showing the work**

| Mechanism | What it does |
|---|---|
| Sure or not sure | Every answer and result ends with a fixed line built by code: how many of its inputs were confirmed, kept, or guessed, and which expectations were checked. The model does not rate its own confidence |
| Review queue | One list per person of everything waiting on them: drafts to keep, questions, proposals, unconfirmed outcomes, unexpected results. Ordered by importance |
| Stop and ask | The bot stops for a person before a dangerous action, when the question frame has a gap, when two sources of expectation disagree, and when its step budget ends without an answer |
| Re-checking what was kept | Kept and confirmed things carry a review date. A few are sampled each period for a person to look at again, so an old mistake does not stay "confirmed" for ever |
| Daily summary | What ran, what was unexpected, what is waiting, what was not done |

**Work items**

| # | Work | Done when |
|---|---|---|
| J1 | `importance` marks and importance-first ordering | A small count on a critical table appears above a large count on a normal one |
| J2 | Expectations, evaluated by code on every read and run | A total outside its range appears under "unexpected" without the model noticing it |
| J3 | Comparison with the last value of the same kept query or test | A figure that doubled since last run is flagged even with no expectation set |
| J4 | Events, fed by overlap | A question about a week with a migration shows the migration note |
| J5 | Questions with owner, answer stored as a rule | A question answered once is not asked again |
| J6 | Lessons, fed per recipe and subject; "what else?" step | A correction made on Monday changes Tuesday's run |
| J7 | Vision check on new or changed screens; side-by-side review | Overlapping text is reported although the outline is unchanged |
| J8 | Sure-or-not line; review queue; stop-and-ask rules; daily summary | Nothing waits on a person without appearing in their queue |
| J9 | Review dates and sampling of kept things | Each period a person re-checks a sample |

Build J1, J5, J6 and J8 with step 2 of the order in 0.4; J2 to J4 with step 5. J7 (vision check)
and J9 (sampling), the daily summary, golden-image comparison and repair of a broken step by the
model are later.

**Stop-and-ask triggers for the tester:** scope unclear, no role or sign-in, no starting data,
ambiguous requirement wording, no expected result for a case marked critical.

**What still is not covered.** These reduce the gaps; they do not close them. The bot will still
miss what nobody marked, expected, noted or corrected, and it works only as well as people keep
answering its questions and reviewing its queue.

### 0.10 Sensitive data

- A column is masked until a person marks it safe. A masked column cannot be selected, filtered on
  or grouped by in the clear.
- Queries run with the data permissions of the person who asked. Kept answers and exports inherit them.
- Uploaded files are masked the same way and expire with the notebook.
- Exports are logged, with a limit on record-level output.
- Small groups in aggregates can be suppressed; the threshold is a policy setting.

This is the minimum for a bank and has not been reviewed by anyone responsible for data policy.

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

- `kind`: `site_map`, `path`, `flow`, `dictionary`, `metric`, `saved_query`, `answer`, `tracked_query`, `requirement`, `test_case`, `finding`, `expectation`, `file`, `note`.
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

**Tables** (columns in Appendix C): `screen`, `state`, `element`, `element_locator`,
`transition`, `path`, `path_step`, `flow`.

**Screen identity.** Two pages are the same screen when both match:

1. URL template: replace numeric segments, UUIDs and long hex strings with `:id`; drop the query
   string except keys listed for that app.
2. Skeleton hash: take the aria snapshot, replace changing text with patterns (Playwright's
   `convertToBestGuessRegex`), collapse repeated list rows to one, hash the result.

A dialog, open menu or empty list on the same screen is a `state` of it, not a new screen.

Exact equality of the skeleton hash is too strict. Two pages with the same URL template whose
skeletons are at least 90% alike are one screen; the threshold is a starting value to tune. Apps can
add their own id patterns to the URL template. Role is recorded per element, so one screen is not
copied per role.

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
| 3 | Declared joins | Left, right, condition, type | `relationships` | `relationships` with join type | `join_path`; other joins are allowed with a warning and a row-count check (2.3) |
| 4 | Named measures, filters, dimensions | SQL expressions of three kinds | `metrics`, `filters`, `dimensions`, `facts` | Cubes: measures, dimensions | `metric(kind, name, expr, aliases, instructions)`; compiled to SQL by `metric.query` |
| 5 | Instructions | General instructions, up to 100 | `custom_instructions`, split by stage | Instructions with scope | Context items of kind instruction, with a scope; searched per request |
| 6 | Verified question and SQL pairs | Example SQL queries | `verified_queries` with who and when | `store_query`, `recall_queries` | `verified_example`; searched before SQL is written; the answer says when one was used |
| 7 | Matching a word to a stored value | Up to 120 columns, 1,024 values each | `sample_values`, search service | — | `column_value` table (2.4) |
| 8 | Answer or suggest, never guess | Suggested questions | Returns SQL or suggestions, never both | — | `finish` is `answer`, `clarify`, or `cannot_answer` with the nearest answerable questions |
| 9 | Says how it got there | `thoughts`, query description | Text block with interpretation | — | `explain` part: the interpretation, tables, filters, metric used |
| 10 | Visible progress | Status: fetching, filtering, asking, executing | Streaming | — | `runs.status` values in 2.2, sent to the screen as events |
| 11 | Read-only, limits | Runs on a warehouse | Caller runs the SQL | Read-only check; 1,000 rows, cap 10,000 | 2.3 |
| 12 | Check without running | — | — | `dry_run` | `sql.check`: full check plus engine `EXPLAIN`, no rows |
| 13 | Feedback | Yes / Fix it / Request review | Positive or negative with message | — | `feedback(run_id, rating, message)`; "request review" opens a proposal |
| 14 | Benchmark of gold questions | Up to 500, automatic rating | — | — | 2.5 |
| 15 | Masked and filtered data | Masked columns excluded from sampling | — | Row and column access rules | `column_dictionary.mask`; masked columns never sampled or shown |
| 16 | Charts | Yes | No | No | Chart drawn by the screen from the result and a chart spec; the model never produces values |

Beyond these products, already in our design: tracked queries, analysis templates, kept answers, lineage.

### 2.2 Request pipeline

This is a loop, not a single pass: steps 4 to 6 repeat, each query building on earlier named results, until the frame is answered or the step limit is reached.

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

1. Parse; exactly one statement per call. It may read earlier named results (`r1`) and loaded files as tables.
2. Root is a select or set operation; no write, DDL, command, `SELECT INTO` or lock anywhere in the tree.
3. Every function is on an allow-list.
4. The query reads at least one table.
5. `qualify` against the dictionary: every table is allowed for this subject, every column exists.
6. A join along a `join_path` row passes. Any other join is allowed with a warning, and the row count before and after is reported against the table's key.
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

See 0.4. Features in sections 2 and 3 that are not in the work lists of 0.2 to 0.4 are later.

## 5. Not verified

- Genie, Cortex Analyst, Momentic and Datadog are described from public documentation; internals are unknown.
- The site-map views in 1.4 and their token counts are estimates; none has been measured.
- The URL template and skeleton rules have not been tried on a real application.
- DuckDB as the engine is an assumption about the target repository.
- Two independent reviews scored the design before these fixes: 6 out of 10 for the Data analyst and 5.5 for the UI tester (`VALIDATE-*.md`). The fixes have not been re-scored.
- No time targets are set. Whether the bots are fast enough to be useful is unknown until the test set runs.
- The role coverage in section 0 comes from two reviews that reasoned about how skilled people work; no analyst or tester has reviewed it.

---

## Appendix A. Rules every bot follows

| Rule | Meaning |
|---|---|
| Every statement has a source | Computed (a result cell), quoted (a matched span of text), observed (a page check) or chosen (one value from a fixed list, evidence beside it). There is no free-text claim |
| The model never computes | Numbers, comparisons and differences are produced by the platform. Free text may only reference values, for example `{run:12.total}`. Any other digit is rejected, except dates and ids copied from the request |
| Output is drawn, not written | A result is fields filled from sources; wording comes from templates. Raw model text is never shown as a finding |
| Draft until kept | Whatever a bot writes is a draft. A person keeps it. Kept things re-run without the model |
| Three classes of tool | Read; write to our own store (always a draft); act on another system. An acting tool only creates a proposal; a person approves and the platform carries it out once |
| Bounded results | Every tool result has a first page, a total, a "cut off" flag and a handle to the rest |
| One checkpoint | Every tool call passes through one place that checks the tool belongs to the role, applies caps, budgets and masking, and logs the step |
| Only current entries are read | Discarded, disputed and out-of-date entries are excluded in the query itself on every read path, never by an instruction to the model |
| Sensitive data is masked | Columns marked sensitive are masked before any row reaches the model. Secrets are typed by the platform by name and removed from all evidence |

## Appendix B. Shared storage

**One envelope for every kept thing**

| Table | Holds |
|---|---|
| `objects` | id, type, project, subject, owner, pointer to the live version, health (ok, needs review, stale) |
| `object_versions` | Never edited after writing: number, parent version, state (draft, kept, discarded), payload, fingerprint, the run that created it, the recipe version |
| `links` | From a version to an object, pinned to a version or following the live one, with the part used (column, element, file section), a type, and the far end's fingerprint so a change makes the link "suspect" |

What this gives every type without extra code: a draft is a version in state draft; keeping moves the live
pointer and undo moves it back; "what depends on this" is one query; "v3 available" means the pinned
version is not the live one.

- **Needs review:** a source the thing reads has changed.
- **Stale:** something it was built from has a newer version.

**Other shared tables**

| Table | Holds |
|---|---|
| `subjects` | Project, kind (web application, dataset), the sources it is built on, environment |
| `context_items` | The notes, files, links and other context, with scope, basis, trigger, owner, validity dates |
| `notebook`, `notebook_attachment` | A notebook is also the thread that carries earlier results forward |
| `runs` | Notebook, role, recipe version, trigger (person, schedule, event), status, budget, progress, outcome parts, the list of versions read |
| `run_steps` | One row per model call or tool call: tool, arguments, result summary, result handle, tokens, error. Append-only, written before the tool runs |
| `proposals` | Actions and links awaiting a person |
| `recipes`, `recipe_versions` | Shipped with a role, or saved by a project with its own settings |
| `checks`, `check_results` | Scheduled checks |

Each bot adds its own tables for bulky, searchable internals. Definitions and
examples  live in those tables, not in `context_items`.

**Files and lifetimes**

Full tool results, screenshots, traces and original files go to a file store; the database holds a
summary and a path. Query results may live in DuckDB instead.

| Kind | Kept for |
|---|---|
| Drafts | 30 days |
| Notebooks | Until deleted by a person |
| Run steps | 90 days |
| One-off result rows | 7 days |
| Result rows of kept queries | 30 days |
| Trend points, alert snapshots, anything kept | Until discarded |

- A run is evidence, not a kept thing. When a person keeps a run, a `result` object is created that
  points at it and the run is exempt from deletion.
- Two people on one subject: two drafts from the same parent are allowed; the second keep shows the
  difference and asks.
- Every row carries a project id. Everything carries a version stamp: payload shape, fingerprint method,
  recipe, tool.


Where section 0 differs (kept answers are never deleted; `tracked_query` replaces `checks` and issue tables), section 0 wins.

## Appendix C. UI tester tables

Starting point for columns. Section 0.3 adds `requirement`, `test_case`, `test_result`, `finding`,
`test_data`, and `risk` and `dangerous` marks; where names differ, section 0.3 wins.

```sql
app(id, project_id, name, base_url, environment)

screen(id, app_id, route_pattern,          -- /accounts/:id/refund
       skeleton_yaml,                      -- aria tree of the main region: roles and structure only
       noise_rules jsonb, title, first_seen_build, last_seen_build)

state(id, screen_id,
      open_kind, open_name,                -- dialog | tab | wizard_step | none
      data_kind,                           -- empty | filled | error
      baseline_snapshot_file, baseline_version)

element(id, state_id, role, name, label, placeholder, test_id, text,
        landmark_path,                     -- "main > region 'Refund' > heading 'Amount'"
        nearby_text, frame_path, static_attributes jsonb,
        pinned_attributes jsonb,           -- must match before a heal is accepted
        stable_hash, last_seen_build, status)      -- live | pending | gone

element_locator(element_id, kind,          -- testid | role_name | placeholder | label | alt | text | title | css_id | css | xpath
        selector, score, hits, misses, last_ok_run)

element_context(element_id, signin_role, feature_flag)   -- who sees it

transition(id, from_state, element_id, verb, to_state, condition, times_seen)
           -- one action may have several rows: success, validation error

path(id, app_id, run_id, signin_role, build, started_at,
     transition_ids int[])                 -- a walk: references into the map, nothing copied
path_step(path_id, n, transition_id, value_ref, locator_used, settled_by, snapshot_file)

flow(id, app_id, name, preconditions jsonb, path_id)      -- a path a person named and kept
```

```sql
test(id, flow_id, slug, expected_source,    -- requirement | decision | observed
     generated_code, version)
test_step(test_id, n, element_id, verb, value_ref, assertion jsonb, soft)
test_run(id, test_id, environment, signin_role, build, status,   -- passed | flaky | failed | quarantined
         attempt, category, trace_file)
test_run_step(run_id, n, locator_used, healed, settled_by, aria_snapshot_file, console_errors, failed_requests)
auth_state(signin_role, environment, storage_state_encrypted, captured_at, ttl)
quarantine(test_id, reason, since, review_by)
```

## Appendix D. Data analyst tables and the read-only check

Starting point for columns. Section 0.2 adds grain and key columns to the dictionary, a calendar
table, kept answers, `tracked_query` / `tracked_version` / `tracked_point` (0.2), notes and
expectations; where names differ, section 0.2 wins.

```sql
metric(id, name, description, synonyms text[], domain,
       type,                      -- simple | ratio | derived | cumulative
       base_table, agg, expr, filters jsonb, time_column, default_grain,
       allowed_dimensions text[], numerator_id, denominator_id,
       non_additive jsonb,        -- {dimension, take: last|avg}
       owner, version, status, verified_by, verified_at)

column_dictionary(table_name, column_name, data_type, description, synonyms text[],
       unit, timezone, is_enum, enum_values jsonb, sample_values jsonb,
       is_primary_key, sensitive, mask jsonb,
       status,                    -- documented | undocumented | deprecated
       written_by, schema_hash, profiled_at)

join_path(id, left_table, right_table, column_pairs jsonb,
       relationship,              -- one_to_one | many_to_one | one_to_many | many_to_many
       measured_left_unique, measured_right_unique, key_verified_at, source)

verified_example(id, question, paraphrases text[], sql, metrics_used, tables_used,
       expected_result_ref, domain, schema_hash, verified_by, verified_at, status)

saved_query(id, name, version, sql, dialect, params jsonb, metric_versions jsonb)
saved_query_lineage(query_id, version, output_column, input_table, input_column,
       link,                      -- direct | indirect
       subtype)                   -- aggregation | filter | join | group_by

run(id, query_id, query_version, qualified_sql, tables_read text[], total_rows,
    truncated, data_as_of, warnings jsonb, result_ref, correction_attempts, feedback jsonb)
```

Read-only check with sqlglot (the allow-list form; a deny-list leaks):

```python
stmts = sqlglot.parse(sql, dialect=d)
assert len(stmts) == 1
s = stmts[0]
assert isinstance(s, (exp.Select, exp.Union, exp.Intersect, exp.Except))
assert not any(isinstance(n, (exp.DML, exp.DDL, exp.Command, exp.Into, exp.Lock)) for n in s.walk())
for f in s.find_all(exp.Func):
    assert not isinstance(f, exp.Anonymous) and f.key in ALLOWED_FUNCTIONS   # about 90 names
assert list(s.find_all(exp.Table))                                           # must read a table
q = qualify(s, schema=dictionary_schema, dialect=d,
            on_qualify=check_table_allowed)   # raises OptimizeError on an unknown column
```

## Appendix E. Fitting this to the target repository

For the agent planning the work in the other repository. That repository is an old fork with its own
additions (DuckDB data processing, custom agents). The job is a plan, not a build.

**E.1 Take stock first**

Write down, with files, tables and routes, what the target has for each of these. This is part 1 of
`CONVERSION-PLAN.md`.

- **Its DuckDB data processing:** what it loads, where data lives, how queries are written and run, what
  it stores of results, what limits and checks it has.
- **Its custom agents:** how an agent is defined, what loop runs it, how tools are registered and called,
  what is logged, how context is given, what it may write, how a person approves anything.
- **Its existing way of attaching context** to an agent or chat: files, notes, knowledge, instructions.
- A workflow engine or scheduler; a stream of events to the browser; a Playwright service; model
  provider code; projects and data connections.
- Anything that already does UI testing or answers questions about data.

**E.2 Give every existing piece a verdict**

| Verdict | Meaning | What happens |
|---|---|---|
| **Adopted** | The target's own work does this job and stays; the design changes to use it | Kept as the one implementation; extended where the design needs more |
| **Merged** | Both have something the other lacks | One implementation taking from both; leftovers deleted |
| **Converted** | Its logic is still wanted in a new shape | Rewritten into the new part; the old home deleted in the same step |
| **Replaced** | The design does the same job a better way | Deleted in the step that delivers the replacement; needs a stated reason |
| **Unrelated** | Nothing here touches it | Left alone, listed for the person to confirm |

Adopted and Merged are the expected verdicts for the DuckDB processing, the custom agents and any
existing context feature.

**E.3 What may change and what must hold**

| May change freely to fit the target | Must hold whatever is chosen |
|---|---|
| Names of tools, tables, calls and modules | Every rule in section 2 |
| Which engine runs a query; where results are stored | Each bot has a fixed toolkit and its own stored knowledge that grows |
| Whether the loop is new or the target's agent runtime | A run survives a restart and can be cancelled |
| Table shapes, as long as versions, drafts and links exist | Context has a basis and a scope, and only current entries are read |
| The order of work | |

**Custom agents.** Do not build a second agent runtime. Check the target's against this list and extend
it where it falls short: records each step before the tool runs and can rebuild a run from that record;
enforces a budget and supports cancel; passes every tool call through one checkpoint; returns bounded
results with handles; ends with typed outcome parts; writes only drafts and turns actions into proposals;
carries earlier results forward within a notebook. Then decide how the two bots relate to the agents
already there: a bot becomes one of the target's agents with a fixed toolkit, or an existing agent
becomes a recipe inside a bot. If users can define agents freely, say whether that stays and how such
agents are held to section 2.

**DuckDB.** Suggestions from people who have not seen the target's code:

- It is likely the engine behind `query.run` and `metric.query`. The validation in 8.5 still applies.
- Uploaded tabular files load into it. Stored results, and the tools that page, compare and copy them,
  can live in it.
- Column profiling, freshness and volume checks and learned bands are analytical queries it runs well.
- It does not supply meaning. Metric definitions, the column dictionary, join paths and verified examples
  are still needed, wherever they are stored.
- Decide what is the source of truth when the same data is in a bank database and in DuckDB, and how an
  answer states its data date.

**E.4 Keep it simple; keep the architecture clean**

- Prefer what the target already has over something new that does the same job.
- No abstraction for a case that does not exist yet. Two bots need two modules with the same shape, not
  a plug-in system.
- No new service, queue or store where an existing one will do.
- If two designs are equally good, take the one with fewer parts.
- If a part would cost far more than it is worth or cannot be done well in the target, do not force it:
  record it under Decisions with what is planned instead.
- One direction of dependency: the screen calls the API; the API calls the loop and the stores; the loop
  calls a bot; tools are reached only through the checkpoint.
- One module per bot, each with the same four things: its tools, its stores, its runner for kept work,
  its change check. A bot never imports the other; one reads the other's work only as attached context.
- The model sits behind one interface. Each tool is one small function with typed input and bounded typed
  output. Caps, budgets, logging and masking live in the checkpoint, never copied into tools.
- Storage access in one layer per store. No SQL written inline in routes or tools.
- Follow the target's conventions for naming, layout, errors and tests.
- Every module added has tests for its behaviour.

**E.5 Removing old code**

A Converted or Replaced piece is removed completely in the same step as its replacement: source, routes,
tables, tests, configuration, documentation. Tables are dropped with a migration, and existing rows are
not carried over unless the person asks (raise this as a question). After each step the application
builds and starts, no reference to a removed name remains, and the tests of untouched parts still pass.

**E.6 The plan file**

`CONVERSION-PLAN.md`, at the root of the target repository:

1. **What the target has.** From 13.1.
2. **Verdicts.** One row per existing piece: where it is, verdict, what it becomes, the step that removes it.
3. **Fit.** For the DuckDB processing, the custom agents and any context feature: what is kept, what the
   design gives up or gains, what is deleted.
4. **Module layout** and the direction of dependency, stated once.
5. **The work, in slices you define.** Per slice: tables added and dropped; modules; tools; calls; what
   the existing screen must show; what is deleted; which "done when" tests in section 0 prove it.
6. **Removal list.**
7. **Decisions** made where this design is silent or was not followed.
8. **Questions for the person.**

Stop after writing it.

---
