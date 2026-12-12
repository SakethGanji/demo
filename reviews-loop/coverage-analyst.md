# Coverage check: data analyst

Read-only review of `DESIGN.md`, `PLAYBOOKS.md` and `FOUNDATION.md` against `data-analyst-tools.md`
and `established-tools-overview.md`. Nothing was run, built or installed. Every statement about a
tool comes from the research notes, not from my own check of the tool.

How to read the table:

- **Covered** is about `DESIGN.md` and `PLAYBOOKS.md` only. Something that appears only in
  `FOUNDATION.md` counts as not covered, because the design says the playbook and the design are
  what gets built (see "Surprises", item 1).
- **Verdict**: `None` (covered, nothing to do), `Add now`, `Later`, `Skip`.
- `A1` to `A12` point to the exact text in section 3 of this report.

## 1. Feature inventory

### A. Getting to know the data

| # | Capability | Who has it | Covered by our design | Verdict |
|---|---|---|---|---|
| 1 | List tables, columns and types | LangChain, Postgres MCP Pro, WrenAI, dbt MCP | Yes: table list in every package (3.1, 3.2) | None |
| 2 | Profile a column: counts, empty, distinct, range, top values | DataHub, Dataherald, Elementary monitors | Yes: `profile` | None |
| 3 | Survey a whole source in one pass (row count, date range, last load per table) | Dataherald scanner, Hex | Yes: section 3 code-first table; "getting to know" playbook | None |
| 4 | Sample rows shown next to the schema | LangChain (3 rows), Dataherald, LlamaIndex | Partly: playbook says look at a few rows; done with `sql.run`, not stored | Skip: one query does it |
| 5 | Full value list kept for columns with few values | Dataherald (under 60), Snowflake `is_enum`, Genie | Partly: `sample_values`, "common values" | Add now (A1): an analyst knows every status code |
| 6 | Value search: match the person's word to a value in the data ("Florida" to `FL`) | Genie entity matching, dbt `get_dimension_values`, Dataherald entity checker, LlamaIndex column values, Cortex search, Vanna intermediate query | Partly: playbook covers status columns only; no search | Add now (A1): the research calls this the commonest cause of a wrong filter |
| 7 | Read what the database already says: comments, declared keys, foreign keys, view definitions | LangChain, WrenAI DDL format, DataHub | No: not stated anywhere | Add now (A9): first thing a person does |
| 8 | Scan status and last sync per table | Dataherald | Partly: `dict_table.loaded_at`, `row_count` | Skip: enough |
| 9 | Schema change noticed (column added, removed, type changed); stored items go stale by hash | Elementary, WrenAI `mdl_hash`, verified-example schema hash | No: the re-check covers date range and row count of "where to find" notes only | Add now (A7) |
| 10 | Learn from the database's own query history (which joins people really use) | Dataherald `QueryHistory`, Postgres MCP Pro top queries | No | Later: needs log access |
| 11 | Large schema: fetch a few tables, prune columns | WrenAI v1, Uber, LinkedIn | Yes: 3.2 large sources | None |
| 12 | Group by business area before searching | Uber, Genie spaces | Yes: context outline by area, contexts per subject | None |
| 13 | Write the documentation for a source | Hex, Dataherald, dbt codegen | Yes: proposed notes after first session (5) | None |
| 14 | Mark a table deprecated, name the replacement | DataHub | Yes: look-alike notes ("do not use") | None |
| 15 | Owners: who to ask about a table | DataHub | No | Later: already in section 11 (owners) |

### B. Meaning (semantic layer)

| # | Capability | Who has it | Covered by our design | Verdict |
|---|---|---|---|---|
| 16 | Column descriptions | All | Yes: `dict_column.meaning` | None |
| 17 | Synonyms | Snowflake, Genie, Cube `aliases` | Yes: `other_names` | None |
| 18 | Unit, currency and time zone per column | Cube `format`, the research's own column dictionary | Partly: playbook mentions currency and "which date" | Add now (A8): a few words |
| 19 | Business glossary | DataHub, Metabase | Yes: told memories with scope | None |
| 20 | Named metric with one fixed definition | dbt, WrenAI cubes, Cube, Snowflake, Hex | Partly: told definitions plus kept queries with parameters | Later: add a row to section 11 (L1) |
| 21 | Ask for a metric by name; the platform writes the SQL | dbt `query_metrics`, WrenAI `query_cube`, Cube | No | Later: goes with 20; the design is code-first |
| 22 | Cumulative, conversion and offset metric types | MetricFlow | No | Skip: the bot writes that SQL itself |
| 23 | Figures that cannot be summed (balances), and over what | MetricFlow, Snowflake, Hex `semi_additive` | No | Add now (A8): basic bank craft |
| 24 | Join relationships recorded with their type | WrenAI, Cube, Genie, Snowflake, Looker, Hex | Partly: `key_columns` only; joins are not written down | Add now (A8, A9): as a measured note, not a rule |
| 25 | Joins enforced by rule (no fan-out, at most 2 hops) | MetricFlow | Partly: fan-out is measured after the run (checks) | Skip: measuring is enough and less rigid |
| 26 | Reusable named filters and expressions | Genie, Snowflake `filters` | Partly: told memories, kept queries | Later: with 20 |
| 27 | General and scoped instructions | WrenAI, Genie, Snowflake, Dataherald | Yes: memory scopes, playbooks | None |
| 28 | Hidden columns, private metrics | Genie, Hex, WrenAI | Yes: section 9 (parked) | None |
| 29 | Import an existing semantic layer (dbt, Cube) | Hex | No | Later: only if the bank has one |

### C. Examples and kept work

| # | Capability | Who has it | Covered by our design | Verdict |
|---|---|---|---|---|
| 30 | Verified question-and-SQL pairs, with who and when | Snowflake, Genie, Dataherald, Vanna, WrenAI | Yes: `kept` | None |
| 31 | Retrieve similar pairs for a new question | All of the above | Yes: search by words and meaning; pushed by table (3.2) | None |
| 32 | Near-identical past question returns its SQL directly | WrenAI v1 (0.9) | Yes: `search` then `kept.run`; the model chooses | None |
| 33 | Save own successes automatically | Vanna | Yes: saved as a draft, lower trust | None |
| 34 | Do not save exploratory peeks | WrenAI `is_exploratory` | Yes: only the query behind a final answer is saved | None |
| 35 | Saved query with parameters | dbt `SavedQuery` | Yes: `kept.run` | None |
| 36 | Starter questions shown to new users | Snowflake, Genie | No | Skip: a product feature, not analyst behaviour |

### D. Understanding the request

| # | Capability | Who has it | Covered by our design | Verdict |
|---|---|---|---|---|
| 37 | Classify intent as a fixed stage | WrenAI v1, Cortex Analyst | Partly: the model judges (section 4) | Skip: rigid |
| 38 | Clarifying question | WrenAI, Cortex | Yes: assume or ask (4) | None |
| 39 | Say it cannot be answered and offer the nearest thing | Cortex `suggestions`, dbt MCP | Yes: section 4 | None |
| 40 | Follow-ups build on earlier turns | WrenAI, Genie | Yes: earlier runs in the package | None |
| 41 | Plan before writing SQL | WrenAI v1, Dataherald | Yes: `plan` | None |
| 42 | Today's date supplied, not guessed | Dataherald `SystemTime` | Yes: today's date in every package | None |

### E. Writing and validating a query

| # | Capability | Who has it | Covered by our design | Verdict |
|---|---|---|---|---|
| 43 | One statement, must be a query | WrenAI, Postgres MCP Pro | Yes: Appendix B | None |
| 44 | Function allow-list; refuse a query that reads no table | WrenAI, Postgres MCP Pro | Yes: Appendix B | None |
| 45 | Every name resolved against the schema | sqlglot, WrenAI | Yes: Appendix B | None |
| 46 | A refused query returns the valid names | WrenAI planner | Partly: sqlglot names the bad column only | Add now (A6): one sentence |
| 47 | Type checks (sum over text, date against string) | sqlglot `annotate_types` | No: only in FOUNDATION | Later: the engine error covers most |
| 48 | Check for classic SQL mistakes | LangChain checker (8 mistakes) | No: only in FOUNDATION | Add now (A5): cheap, catches silent wrong answers |
| 49 | Dry run or compile without running | WrenAI, dbt, Cube | No | Later (L2): errors already come back fast |
| 50 | Explain plan, cost or row estimate | Postgres MCP Pro, overview step 8 | No | Later (L2) |
| 51 | Bounded repair loop | WrenAI v1 (3 rounds) | Yes: parks after about three tries (4) | None |
| 52 | No retry after a timeout | WrenAI v1 | No | Add now (A6) |
| 53 | Confidence score | Dataherald | No | Skip: the bot says what it is unsure of in words |
| 54 | Comment on every SQL clause | Dataherald | No | Skip |

### F. Running

| # | Capability | Who has it | Covered by our design | Verdict |
|---|---|---|---|---|
| 55 | Read-only role | Postgres MCP Pro | Yes: section 0, 6.1 | None |
| 56 | Read-only transaction as a second layer | Postgres MCP Pro | Yes: read-only connection plus the check | None |
| 57 | Time limit, row limit, cut-off flag | WrenAI, Postgres MCP Pro | Yes: hard rules, checks | None |
| 58 | Short result to the model, full result to the person | Vanna | Yes: summary and handle | None |
| 59 | Reuse earlier results | WrenAI cache, Vanna files | Yes: `named_result`, results usable as tables | None |
| 60 | Run with the asker's permissions | Vanna, WrenAI | Yes: section 9 (parked) | None |
| 61 | Python on fetched results | Vanna, Hex, Julius | Yes: `code.run` | None |
| 62 | Refuse when parser and server read text differently | Postgres MCP Pro | No | Skip: Postgres-specific |
| 63 | Log of every call | Vanna | Yes: every step logged | None |

### G. Checking the result and the data

| # | Capability | Who has it | Covered by our design | Verdict |
|---|---|---|---|---|
| 64 | Join that multiplies or drops rows | MetricFlow prevents; none measure | Yes: rows before and after each join | None (A3 adds "no match" counts) |
| 65 | Empty share, duplicate keys | Great Expectations, Soda, Elementary | Yes: checks | None |
| 66 | Freshness, and "late compared with expected" | dbt freshness, Elementary, Soda, Monte Carlo | Partly: "how fresh"; nothing says against what | Add now (A3) |
| 67 | Volume: latest load against a usual one (half-loaded) | Elementary, Monte Carlo, Datadog | Partly: "suddenly nothing" on results; note re-check on row count | Add now (A3) |
| 68 | Period complete: asked-for dates inside the data, last period whole | Elementary time buckets | Partly: missing business days inside the range only | Add now (A3) |
| 69 | Out of line with history, by a stated method | Elementary (3 standard deviations, 7 points minimum) | Partly: the sign is listed; no method, no "not enough history" | Add now (A4) |
| 70 | Weekday pattern taken into account | Elementary `seasonality` | No | Add now (A4): bank volumes are weekday-shaped |
| 71 | Impossible or invalid values | Great Expectations, Soda | Yes: "impossible" sign | None |
| 72 | New or unknown code value | Soda `invalid`, overview step 10 | No | Add now (A4): one table row |
| 73 | Parts sum to the total; a second way agrees | None | Yes: signs table; second calculation | None |
| 74 | Filter value not in the data; empty result explained | Dataherald checker (before); Genie rates an empty result bad | No | Add now (A2, A3) |
| 75 | Rule checked row by row | Great Expectations, Soda | Yes: `code.run` | None |
| 76 | Stored expectations and contracts | Great Expectations, Soda | No | Later: section 11 (expectations) |
| 77 | Tie-out to a control total | None named | No | Later: section 11 |
| 78 | Health of upstream jobs before answering | dbt `get_model_health` | Partly: freshness only | Later: needs the pipeline's status |

### H. Answering

| # | Capability | Who has it | Covered by our design | Verdict |
|---|---|---|---|---|
| 79 | Summary of the result in words | Genie, Cortex | Yes: the reply | None |
| 80 | Figures only from results | WrenAI (no-table rule) | Yes, and stronger: code fills in figures | None |
| 81 | Chart from a result | Vanna, Metabase, Hex | Yes: chart by handle; `code.run` | None |
| 82 | Choosing the chart type | Vanna | Partly: left to the model | Skip: the model knows |
| 83 | Say which verified query or definition was used | Cortex `verified_query_used` | Yes: reply clause and details panel | None |
| 84 | Data as-of | dbt | Yes: details panel | None |
| 85 | Compare two periods or runs, with contributors | None open | Yes: `compare` | None |
| 86 | Suggested follow-up questions | Genie, Cortex | Partly: one offer per reply | Skip: more would be padding |
| 87 | Show the SQL and steps | Genie | Yes: details panel | None |
| 88 | Progress while working | Genie status | Yes: updates, visible steps | None |

### I. Learning

| # | Capability | Who has it | Covered by our design | Verdict |
|---|---|---|---|---|
| 89 | Learn from a correction | Vanna memory. Genie: "feedback alone doesn't change behavior" | Yes: told and corrected (5) | None |
| 90 | Thumbs up or down per answer | Cortex, Genie | No | Later (L4): useful for measuring |
| 91 | Bot proposes, person approves | Genie "Request review" | Yes: proposed notes | None |
| 92 | People edit the knowledge directly | Genie, WrenAI | Yes: notes panel | None |
| 93 | Stored knowledge goes stale when the data changes | WrenAI hash, verified-example hash | Partly: "where to find" notes only | Add now (A7) |
| 94 | Fine-tuning | Dataherald | No | Skip |

### J. Evaluation

| # | Capability | Who has it | Covered by our design | Verdict |
|---|---|---|---|---|
| 95 | Benchmark of real questions, re-run after changes | Genie | Yes: thirty requests (10) | None |
| 96 | A rule for "same result" | Genie (order ignored, 4 significant digits) | No | Later (L4): needed once measuring is automated |
| 97 | Assertions on which tools were called | Vanna | No | Skip |
| 98 | Retrieval misses counted apart from reasoning misses | LinkedIn | Yes: 3.2 | None |

### K. Lineage

| # | Capability | Who has it | Covered by our design | Verdict |
|---|---|---|---|---|
| 99 | Which tables and columns a figure comes from | sqlglot, OpenLineage | Partly: the query is shown | Later (L3) |
| 100 | What depends on a column or query | dbt, DataHub | No | Later: section 11 (correction with dependents) |
| 101 | Where a table itself comes from | dbt `get_lineage`, DataHub | No | Later (L3): needs the bank's catalogue |

### L. Wider work

| # | Capability | Who has it | Covered by our design | Verdict |
|---|---|---|---|---|
| 102 | One question across two sources | WrenAI, Hex, ThoughtSpot | Partly: `compare` across sources; several contexts | Later: wait for a real request |
| 103 | A file handed over (CSV, Excel) | Julius, ChatGPT, Hex (all unverified in the research) | No | Add now (A10): daily work for an analyst. Owner's call |
| 104 | Export | dbt exports, Vanna | Yes: `export` | None |
| 105 | Notebook and sharing | Hex | Yes: host notebook, contexts | None |
| 106 | Scheduling | Hex, Metabase, Monte Carlo | No | Later: stated |
| 107 | Dashboards and apps | Hex, Metabase | No | Later: stated |
| 108 | Monitor a metric over time, learned bands | Elementary, Monte Carlo, Datadog | No | Later: section 11 |
| 109 | Alerts | Metabase, Monte Carlo, Great Expectations | No | Later: section 11 |
| 110 | Index and database health advice | Postgres MCP Pro | No | Skip: a DBA's job |
| 111 | Running pipeline jobs | dbt MCP | No | Skip |
| 112 | Loop guards: repeated call, repeated error | browser-use, Vanna, Stagehand | Partly: parks after about three tries | Add now (A11) |

### Counts

112 rows.

| Covered | Rows |
|---|---|
| Yes | 55 |
| Partly | 22 |
| No | 35 |

| Verdict | Rows |
|---|---|
| None needed | 55 |
| Add now | 20 rows, which are 12 text changes (A1 to A12) |
| Later | 22 |
| Skip | 15 |

## 2. Introspection check

What a good analyst notices without being told, and whether the design makes the bot notice it.

| # | What a person notices | In the design today | Text to add |
|---|---|---|---|
| 1 | The data is stale, or today's load has not arrived | Partly. "How fresh each table is" and "data as of" exist. Nothing says fresh against what | A3 |
| 2 | The table is empty or half-loaded | Partly. "Suddenly nothing" is a sign on results; the note re-check sees row count | A3 (latest day against a usual day) |
| 3 | A join multiplied or dropped rows | Yes for multiplied. Dropped is implied by "rows before and after" but the playbook names only multiplied | A3, A12 (first line) |
| 4 | A filter matched nothing because of spelling or case | No | A2, A3, A12 |
| 5 | The person's word matches no value in the data | No. Only "look at all the values of a status" | A1, A12 |
| 6 | Two tables disagree | Yes. "Does not add up" sign; second independent calculation; row-by-row matching in `code.run` | None |
| 7 | A number is implausible | Yes. Signs table. The method is not stated | A4 |
| 8 | The question cannot be answered from this data | Yes. Section 4: says what is missing and the nearest thing it can do | None |
| 9 | The definition of a term is unknown and matters | Yes. Assume or ask; a noticed memory never fills in a meaning; an empty search is said | None |
| 10 | The period asked for is not fully in the data | Partly. Missing business days inside the range only | A3 |
| 11 | The result depends heavily on one choice (which date, which status) | Partly. "Be clear which date you used"; nothing tests the other choice | A12 |
| 12 | The query is too slow or too big | Partly. Time limit, row limit, cut-off flag. Nothing on what to do after a timeout | A6, A12. An estimate before running is Later (L2) |
| 13 | Its own query is wrong, not the data | Partly. Review step; second calculation. The tester has "suspect the script first"; the analyst has no such line | A5, A12 |
| 14 | It has been going in circles | Partly. Parks an item after about three tries; nothing detects a repeated call | A11 |
| 15 | A note it relies on is out of date | Partly. Only "where to find" notes are re-checked | A7 |
| 16 | It needs a decision from the person | Yes. A question pauses the run; the rest is done first | None |

Six covered, eight partly, two not covered. The two (4 and 5) are the same gap seen from two sides,
and it is the largest one.

## 3. "Add now": exact text

### A1. `DESIGN.md` 6.1, tool table: replace the `profile` row

| Tool | What it does |
|---|---|
| `profile` | Describe a table or column: counts, empty values, distinct values, range, common values. For a column with few distinct values (under about 60, a starting value) it returns all of them with counts and stores them. With `find`, it returns the values in that column, or in every text column of the table, that match a word ignoring case, spaces and small spelling differences, with counts |

In section 7, `dict_column`: change `sample_values` to `sample_values  -- all values with counts when few`.

### A2 and A3. `DESIGN.md` 6.1: replace the "Checks code attaches" sentence

**Checks code attaches to every result:** rows before and after each join, and how many rows on each
side found no match; duplicate keys; share of empty values; date range covered, any missing business
days inside it, whether the period asked for goes beyond the data, and whether the first or last
period is only partly there; how fresh each table is, and whether its newest data is older than the
last business day or than its notes say is usual; rows in the latest day against a usual day; for
every text value written in a filter, whether it exists in that column and, if not, the nearest
values that do ("no rows for 'Declined'; the column has 'DECLINED', 4,210 rows"); whether the result
was cut off.

### A4. `DESIGN.md` 6.1, signs table: replace the first row, add one row, add one sentence

| Sign | Example |
|---|---|
| Out of line with its own history | Today's count is more than 3 standard deviations from the earlier periods in the result, like weekday against like weekday when there are enough. With fewer than 7 earlier points code says "not enough history", never "normal". Starting values |
| Something new | A status, type or code value that the notes do not list, or that was not there last time |

After the table: "History is the earlier periods in the same result, or earlier runs of the same kept query."

### A5. `DESIGN.md` 6.1: add after the checks sentence

"Code also reads the query itself for known traps and warns: `NOT IN` over a column with empty
values, an end date compared with a timestamp (the last day is lost), `UNION` where `UNION ALL` was
meant, whole-number division, an average of averages."

### A6. `DESIGN.md` 6.1: add to the "Hard rules" paragraph

"A refused or failed query comes back with what was wrong and the valid names nearest to it, so the
next try is not a guess. A query that timed out is not run again as it was: the bot narrows it
(shorter period, fewer columns, aggregate first) or says it is too big and why."

### A7. `DESIGN.md` 5: replace the "Notes are re-checked" bullet

- **Notes are re-checked, not trusted for ever.** A table note, a "where to find" note and a kept
  query each record what they were based on (the table's columns and types, its date range and row
  count, or the screen's outline). When the bot uses one, code compares that with how things are now.
  If a column was added, removed or changed type, or the rest no longer matches, it is flagged, the
  bot is told to check again, and it is updated or retired. A told definition that names a value (a
  status code) is flagged the same way when that value is no longer in the data. A wrong note is
  caught on next use instead of being carried forward.

### A8. Table notes and bank habits

`DESIGN.md` 5, "Table and screen knowledge": replace the bracket "(for a table: what one row is, its
keys, its date and amount columns)" with:

"(for a table: what one row is, its keys, how it joins to the other tables and whether each join is
one-to-one or one-to-many as measured, its date and amount columns with their currency, unit and time
zone, and which amounts are balances that cannot be added up across dates)"

`DESIGN.md` 7: add `joins jsonb` to `dict_table` and `unit` to `dict_column`.

`PLAYBOOKS.md`, Data analyst: replace the "Bank data habits" line with:

"- Bank data habits: be clear which date you used and in which time zone a day is cut, do not add up
  different currencies, do not add up balances or other snapshots across dates, watch for test and
  reversed records, and look at all the values of a status before you filter on it."

### A9. `PLAYBOOKS.md`: replace the "get to know a new source" paragraph

"**When asked to get to know a new source:** first read what the database already says: comments,
declared keys and links between tables, view definitions. Then find the tables that matter, what one
row is in each, their keys, how they join (measure it: one-to-one or one-to-many), dates and
amounts. Propose notes and which columns are safe to show, for one approval. End with what you could
not work out."

### A10. `DESIGN.md` 6.1: add after the tool table (owner's call)

"A CSV or Excel file attached to the notebook is a table like any other: `profile` and `sql.run` work
on it and the same checks apply. The details panel says the figure came from a file, which one and
who attached it."

### A11. `DESIGN.md` 3, "One loop": add at the end of the paragraph

"Code watches for going in circles: the same call with the same arguments a second time, the same
error three times in a row, or five failed steps in a row. The next package says so ("you ran this
at step 12; the result is at handle X"). After one more, the item is parked."

### A12. `PLAYBOOKS.md`, Data analyst: change one line, add four

Replace "Read the checks that come back…" with:

"- Read the checks that come back with each result. Rows multiplied or dropped by a join, a mostly
  empty column, a filter value that is not in the data, or a period that is only partly loaded
  usually mean the query is wrong or the data is not ready."

Add:

"- Before you filter on a name or code the person used, find it in the data with `profile` and
  `find`. If nothing matches, say what the column does hold. A zero from a filter that matched
  nothing is not an answer.
- When a number surprises you, suspect your own query first: the join, the filter, the date. Then
  the load. Only then the business.
- If the answer hangs on one choice (which date, which status, which table), run the other choice
  once. If the number moves a lot, say so and lead with it.
- If a query times out, do not run it again as it is. Narrow it, or say it is too big."

## 4. "Later": rows to add to `DESIGN.md` section 11

Not for now. Listed so the triggers are written down.

| # | If you see this | Add |
|---|---|---|
| L1 | Two people get different figures for the same named thing | Named metrics with one definition, asked for by name; named filters |
| L2 | Queries on large tables time out or cost too much | Check-without-running, and a size estimate before running |
| L3 | People ask where a column comes from or what uses it | Lineage, from kept queries and from the bank's catalogue |
| L4 | Nobody can tell whether answers are getting better | A thumb on each answer; a written rule for "same result" in the measurements |
| L5 | The bot does not know who to ask about a table | Owners on table notes |

## 5. Surprises

1. **`FOUNDATION.md` Part B describes a different, larger design.** It says "what we do" for
   `metric.query`, `column.values`, `join_path`, `verified_example`, `column_dictionary`, `checks`,
   `issue_point`, a `now` fixed per run, and a build order with metrics, lineage and checks. None of
   those tables or tools are in `DESIGN.md`. `DESIGN.md` says the three files are all a builder needs,
   so a builder would find two answers. It also says "one retry" where the design says about three
   tries. The research checklist (section 4 of `data-analyst-tools.md`) is likewise scored against an
   older plan (`HANDOFF.md`), not this design. Part B needs a pass to match the design, or a line on
   top saying which parts are for later.
2. **The design is ahead of the tools on introspection.** No tool in the research measures rows
   before and after a join, compares two periods with contributors, flags "too tidy" results, or
   checks a figure a second way. The research marks the first two "no open tool has it".
3. **The design is behind the tools in one place: matching words to values.** Genie, dbt, Dataherald,
   LlamaIndex, Cortex and old Vanna all have some form of it. The research overview calls it the
   commonest cause of a wrong filter. The current design dropped the `column.values` tool the
   research proposed. A1 puts it back inside `profile`.
4. **Most open-source SQL agents enforce nothing.** Vanna reads the first word of the SQL. LangChain's
   read-only rule is a sentence in a prompt. Only WrenAI and Postgres MCP Pro check the parsed query.
   Appendix B already follows WrenAI.
5. **Genie does not learn from feedback** ("Feedback alone doesn't change agent behavior"). The
   "tell it once" rule in the design is stronger than the commercial product.
6. **No tool notices its own going in circles in a useful way, and none re-checks its own knowledge
   except by a schema hash.** Both are cheap to copy (A7, A11).
7. **The semantic layer is the centre of every commercial product, and the design has none.** Told
   definitions plus kept queries with parameters stand in for it. That fits "like a person" and
   code-first. The risk is two kept queries defining the same word differently; L1 is the trigger.
8. **File upload is the main feature of the chat tools the research did not read** (Julius, ChatGPT
   data analysis, both marked unverified). The research also says they break "our rule that the model
   never computes numbers"; that note is out of date, since the design now has `code.run`.
9. **Licences:** WrenAI's old pipeline is AGPL and Soda Core 4 is Elastic 2.0. Ideas only from both.
