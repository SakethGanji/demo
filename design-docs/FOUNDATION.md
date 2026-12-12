# Foundation: how the open-source tools do it, and what we rebuild

Companion to `DESIGN.md`. `DESIGN.md` says what the two bots do; this file says how each
open-source tool implements the same thing, and what to reuse or rebuild. Full detail, with source
paths for every claim, is in `research/ui-tester-tools.md` and `research/data-analyst-tools.md`.

**Where this file and `DESIGN.md` disagree, `DESIGN.md` wins.** Use its tool list and storage
tables, and take a mechanism from this file only when `DESIGN.md` asks for it. The build order is in
`DESIGN.md` section 10. We use the Playwright library and own the browser session; Playwright's MCP
server is the model for our `act` and `observe`, not something we install.

**Status of the facts.** They come from reading each project's source. Nothing was run. Paths and
numbers were correct at the commit read and may have moved; check them against the version you install.

**Three ways to take something:**

| Word | Meaning |
|---|---|
| Use | Install the library and call it |
| Copy | Port the code or algorithm; the licence allows it |
| Rebuild | Read for the idea, write our own; the licence (AGPL, Elastic) or the fit forbids copying |

---

## Part A. UI tester

### A1. Playwright (Apache-2.0) — Use. This is the engine.

| Mechanism | How Playwright does it | What we do |
|---|---|---|
| Page as text | `page.ariaSnapshot({mode:'ai'})` returns YAML, one line per node: `- role "name" [state] [ref=eN]: text`. Includes anything in the accessibility tree or visible; role-less nodes are `generic`; only visible, clickable nodes get a ref | Use for `observe`. Store each snapshot as a file; the run step keeps its path. The model also has `inspect` and `look` |
| Element handle | A page-wide counter. The ref is stored on the DOM node as `{role, name, ref}` and reused on later snapshots while role and name are unchanged. Child frames get a prefix: `f1e2` | Our handle is (observation id, ref). A ref from an older observation is refused |
| Resolve a handle | `page.getByRef(ref)` = `locator('aria-ref=' + ref)`. Looks up the last snapshot in that frame and checks the node is still attached. Otherwise: "Ref not found… capture new snapshot" | Use. On that error the tool returns "observe again"; it does not guess |
| Ref to durable locator | `locator.normalize()` turns the ref into a role/text locator | Use for the Playwright line each `act` returns, and for the alternatives recorded next to a script (`DESIGN.md` 11.2) |
| Wait after an action | `waitForCompletion`: record requests the action started; wait 500 ms; if it navigated wait for `load` (10 s cap); else wait for those document/script/xhr/fetch responses (5 s cap); wait 500 ms again | Copy the rule into `act` and into the helper package that scripts import |
| Dialogs and file choosers | While one is open every other tool returns an error; only the dialog or upload tool clears it | Copy. It is the `dialog open` verdict of the health line |
| Ignore changing text | `convertToBestGuessRegex`: UUIDs, sizes, durations and any number of 2+ digits become regex. Text that adds under 10% beyond the name is dropped | Copy. Run it over an outline before two outlines are compared (`DESIGN.md` Appendix A) |
| Assert a page | Snapshot template match: ordered subsequence by default (`contain`), or `equal` / `deep-equal`; names may be `/regex/` | Not used. `verify` and script assertions check named conditions; the map difference says what changed on a screen |
| Pick a locator | `selectorGenerator.ts` scores candidates, lowest wins: test id 1, `data-test*` 2, role+name 100, placeholder 120, label 140, alt 160, text 180, title 200, CSS id 500, role without name 510, `nth` 10000, CSS path 10,000,000. GUID-like ids rejected. Returns one selector; internal API | Copy the score table (`DESIGN.md` 11.2). We record each candidate that matches exactly one element in a file next to the script. Playwright keeps only the best |
| Step list to code | `actions.d.ts`: `click, fill, press, select, check, uncheck, hover, navigate, setInputFiles, assertText, assertValue, assertChecked, assertVisible, assertSnapshot`, each with a selector. `codegen.ts` renders code per language | Copy the action names for the Playwright line `act` returns. The kept test is a script, written by the bot from the lines that ran |
| Signed-in state | `storageState` = `{cookies[], origins[{origin, localStorage[], indexedDB?}]}` | Use for `signin`: one file per role and subject, encrypted, with an expiry |
| Evidence | Trace zip (version 10): before/after per action, console, network (HAR entries), an aria snapshot per action. A command-line reader lists actions, errors and requests | Use. Trace on for every script run; the failure detail of `script.run` is read from it through the reader |
| Secrets | Model passes a secret *name*; the tool types the value; every reply and file passes through a redactor that swaps values for `<secret>NAME</secret>` | Copy the pattern |

**Playwright MCP's output controls — copy all four into our own `observe` and `act`:** after an action the snapshot goes to a file and
the reply carries a link, not the tree; `browser_find` searches snapshot lines and returns matches with
3 lines of context plus ancestor lines; snapshot can be scoped to one element or a depth; console
output goes to a log file and the reply carries counts.

**Playwright test agents (planner, generator, healer).** Three prompt files plus a small tool server.
Take:

- The **seed test**: a test that signs in and sets fixtures, run and paused at its end to hand the
  agent a live page. Ours is the sign-in helper in the package scripts import.
- The **plan file**: suites, tests, steps, each step `perform` plus `expect[]`. Our written test
  plan, a kept document (`DESIGN.md` 11.2), has the same shape.
- The **generator's journal**: each step with the code that actually ran; the test is written from
  the journal and never improvised.
- The **healer's debug run**: one worker, no test timeout, 5 s per action, pause on error with the
  browser live.

Do differently: their healer edits the test file and keeps no memory. Ours tries the alternatives recorded
next to the script first, marks the run repaired, and shows the script change for approval.

### A2. browser-use 0.x (MIT) — Copy the re-find ladder and the loop guards

Version 1.0 removed element identity and replay, so read the 0.13 line.

- **Stored element:** `{node_id, backend_node_id, frame_id, node_name, attributes, bounds, x_path,
  element_hash, stable_hash, ax_name}`.
- **Re-find ladder**, tried in order: `EXACT` (hash of parent path + static attributes + accessible
  name) → `STABLE` (same, dynamic CSS classes filtered out) → `XPATH` → `AX_NAME` → `ATTRIBUTE`
  (unique `name`, `id` or `aria-label`).
- **Static attributes** that count toward the hash: `class, id, name, type, placeholder, aria-label,
  title, role, data-testid, data-test, data-cy, for, href, …`.
- **Loop guards:** stop after 5 failures in a row; detect the same action repeated within the last 20;
  180 s per step; one final answer after failure.

What we do: for `DESIGN.md` 11.2 only. The helper package tries the recorded alternatives (role and
name, label, text, test id) and accepts an exact single match; this ladder is the reference if more
levels are needed. The loop guards are in `DESIGN.md` section 3: the same call with the same
arguments and the same page or result, the same error three times, five failed steps in a row.

### A3. Stagehand (MIT) — Copy the replay-then-heal order

- `act("instruction")` = snapshot + one model call returning `{selector, description, method,
  arguments}` + a plain run of that action. `act(Action)` with a stored action makes no model call.
- **Cache key** (v3): `sha256({instruction, url, variableKeys})`; value is the list of actions.
- **Self-heal:** if the action throws, take a new snapshot, ask the model once with
  `"<method> <description>"`, run the same method on the new selector. Timeouts are not healed.
- **Variables:** the model sees `%name%` and returns the placeholder; values go in at run time.
- **History trimming:** keep the newest aria tree and 2 newest screenshots; replace older ones with a stub.

What we do: `replay` and `script.run` make no model call; the model is called only to judge a
failure. Copy the placeholder idea for secrets and the trimming rule for the step package. Do
differently: Stagehand overwrites the cache entry silently after a heal; ours shows the script
change for approval.

### A4. Midscene.js (MIT) — Copy for canvas and unlabelled elements only

The model locates by screenshot and returns coordinates. Midscene then asks the page for the XPaths at
that point and stores `{prompt, xpaths[]}`. Replay tries each XPath; if one resolves, it clicks the
centre with no model call. Cache modes: `read-write`, `read-only`, `write-only`.

What we do (`DESIGN.md` 11.2): `look` gives the point, `act` clicks at it, and the script records the
point and the picture. Pipeline runs can switch repair off.

### A5. Skyvern (AGPL-3.0) — Rebuild the idea, copy nothing

After a block runs through the agent it generates code for that block and versions it. The next run
uses the code and falls back to the agent. Only blocks that actually ran are cached, so branches fill
in over several runs. Calls carry `ai='fallback'` (try selector, then model) or `ai='proactive'`
(always ask the model, for values produced at run time).

What we do: the same idea, kept simple. The bot explores by hand, then writes a script from the
steps that ran; later runs use the script.

---

## Part B. Data analyst

### B1. sqlglot (MIT) — Use. This is the validator.

| Mechanism | How | What we do |
|---|---|---|
| Parse | `parse(sql, dialect)` returns a list of statement trees | Exactly one statement or refuse |
| Resolve names | `qualify(tree, schema=…, on_qualify=fn)`: normalises identifiers, qualifies tables, expands `*`, qualifies columns, then raises `OptimizeError` with column, table, line and position if one cannot be resolved. `on_qualify` fires once per table | Pass our column dictionary as `schema`. The table allow-list check lives in `on_qualify`. The error text goes back to the bot with the nearest valid names, so the next try is not a guess |
| Types | `annotate_types` | Use to catch a sum over text, a date compared with a string |
| Lineage | `lineage(column, sql, schema)` returns a node tree per output column. Follows select expressions only | `DESIGN.md` 11.1: fill `kept.uses` when a query is kept. Tables and columns are enough to start; a walk over `traverse_scope` adds columns used in `WHERE`, `JOIN`, `GROUP BY` |
| Do not use | The rest of `optimize` (pushdowns, merges, simplify) rewrites the query | Skip, so saved SQL equals what the person saw |

Trap: `exp.DML` and `exp.DDL` do not cover `Drop`, `Alter`, `TruncateTable`, `Grant`, `Set`, `Use`,
and anything unparsed becomes `exp.Command`. A deny-list leaks. Use the allow-list in B2.

### B2. WrenAI current core (Apache-2.0) — Copy the read-only check and the tool surface

The older `wren-ai-service` pipeline is AGPL: ideas only.

- **Read-only check** (`core/wren/src/wren/read_only.py`), four rules: one statement; no DML, DDL,
  Command, `SELECT INTO` or lock anywhere in the tree; root is Select/Union/Intersect/Except; every
  function on an allow-list of about 90, with unknown and schema-qualified functions refused. Plus:
  refuse a query that reads no table. Plus `is_exploratory`: a bare select with no filter, grouping or
  aggregate is not offered for saving.
- **Run tool:** returns `{columns, rows, row_count, truncated}`; default 1,000 rows, hard cap 10,000;
  truncation detected by fetching limit + 1.
- **Dry run:** validate against the engine without returning rows.
- **Memory tables:** `schema_items(text, vector, item_type, model_name, item_name, data_type,
  expression, mdl_hash)` and `query_history(nl_query, sql_query, datasource, tags)`. `mdl_hash` on
  each item is how a stale index is detected.
- **Workflow prompt order:** read model → get instructions → recall similar queries → write SQL →
  dry run → run → prefer the named metric over hand-written aggregates → optionally store.

From the AGPL pipeline, rebuild these ideas: return the stored SQL directly when a past question
matches at 0.9 similarity or more; classify intent first so three of four intents end without SQL;
retrieve 10 tables / 100 columns; at most 3 correction rounds and none after a timeout; schema shown
to the model as DDL with a JSON comment per column (`-- {"alias":…, "description":…}`).

What we do: port `read_only.py` (the snippet in `DESIGN.md` Appendix B is this). Copy the limit + 1
trick. For staleness we do not hash: a note or kept item records what it was based on (`based_on`)
and code compares on use. The workflow order is playbook advice, not a forced sequence.

### B3. dbt semantic interfaces + MetricFlow (Apache-2.0) — Copy the schema and the join rule

- **Schema:** `SemanticModel{entities, measures, dimensions}`; `Entity.type` = primary / unique /
  natural / foreign; `Measure{agg, expr, non_additive_dimension}`; `Metric.type` = simple / ratio /
  cumulative / derived; `SavedQuery{metrics, group_by, where, order_by, limit}`.
- **Join rule** (`semantic_model_join_evaluator.py`): a join is allowed only when it lands on a
  primary, unique or natural key. Joining *to* a foreign key is refused. At most 2 hops. Its comment:
  "Valid joins are the non-fanout joins."
- **dbt-mcp tool descriptions** are long prompts with worked examples: query with a small limit first;
  when the listed metrics cannot answer, do not call the tool, suggest a nearby question; rate a model
  healthy / questionable / unhealthy from last run and freshness before using its data.

What we do: a named metric is a kept query of kind `metric` (`DESIGN.md` 11.1); borrow the field
ideas, not the engine. Joins are notes on the table, each measured as one-to-one or one-to-many. A
join that multiplies rows is caught by the fan-out check and warned about, not refused. Do not
install MetricFlow.

### B4. Vanna 2 (MIT) — Copy the result split and the example memory

- Every tool returns `{success, result_for_llm, ui_component, error, metadata}`: a short string for
  the model, the full table for the person.
- `run_sql` gives the model CSV cut at 1,000 characters plus a file path for the full result.
- `ToolMemory{question, tool_name, args, success}`: a verified example is "the question plus the exact
  tool arguments that worked", for any tool. The prompt orders search before running and save after
  success.
- Hook `transform_args(tool, args, user)` can rewrite arguments or reject: the place for row-level filters.

What we do: bounded results with a handle are this split. Kept queries stand in for verified
examples: code saves the query behind every final answer as a searchable draft, and "keep" marks it
kept. Masking and row filters (parked, `DESIGN.md` section 0) would sit in one pre-call hook. Do
differently: Vanna has no read-only check (it reads the first word of the SQL).

### B5. LangChain SQL toolkit, LlamaIndex, Dataherald — Copy small pieces

- **LangChain:** the schema tool returns `CREATE TABLE` text plus 3 sample rows in a comment, cells
  cut at 300 characters. Its checker prompt lists eight classic mistakes (`NOT IN` with NULLs, `UNION`
  vs `UNION ALL`, `BETWEEN` for exclusive ranges…). Copy the sample-row format; turn the eight
  mistakes into tree checks where sqlglot can see them.
- **LlamaIndex:** per-column value retrieval — "here are relevant values of text columns" chosen by
  the question. Ours is `profile` with `find`.
- **Dataherald:** the scanner stores distinct values as `categories` when a column has fewer than 60,
  plus 3 sample rows, with a scan status per table. A tool gives the system time, and the prompt bans
  `current_date()` so answers are repeatable. An entity checker confirms a string value exists before
  filtering on it. Copy all three: `dict_column.sample_values` (all values when few), today's date
  fixed per run in the package, and the filter-value check on every result.

### B6. Postgres MCP Pro (MIT) — Copy the layering

Three layers: parse with the database's real parser and allow-list statement, node and function types;
run inside a read-only transaction and roll back; 30 s timeout.

What we do: the same three on the bank source: the sqlglot allow-list, a read-only connection, a
statement timeout. The notebook's local DuckDB holds only fetched results and attached files, and
queries on it pass the same check. The parser check is never the only layer.

### B7. Cube (Apache-2.0 core) — Copy field ideas

`aliases` on dimensions and measures (other names people use); `primaryKey` on a dimension to stop
double counting across joins; `mask` (the value returned when policy hides a column); no many-to-many
joins; a `/dry-run` endpoint. What we do: `dict_column.other_names`, and `dict_table.key_columns` for the
fan-out check. Masking is parked (`DESIGN.md` section 0).

### B8. Elementary (Apache-2.0) — Copy the anomaly method

One query per monitor: bucket the metric by time, take mean and standard deviation over the training
window, then `score = (value − mean) / stddev`; flag when `|score|` passes the sensitivity. Zero
standard deviation gives score 0. Defaults: 14 days back, sensitivity 3, at least 7 training points,
both directions, 2 backfill days. Monitors: row count, freshness, null %, min/max, zero %, length.
Schema change kinds: column added, removed, type changed.

What we do: the series is `kept_result` (each value of a kept query) or the earlier periods in the
same result. Code works out "out of line"; the bot decides whether it matters. Keep the
minimum-training-size rule: under 7 points the result is "not enough history".

### B9. Great Expectations (Apache-2.0) and Soda Core 4 (Elastic 2.0 — ideas only) — Copy the check shape

- **Great Expectations:** check = `{type, kwargs, severity}`; result = `{success, observed_value,
  element_count, unexpected_count, unexpected_percent, partial_unexpected_list}`. `result_format`
  (BOOLEAN_ONLY / BASIC / SUMMARY / COMPLETE) sets how much failing data leaves the database.
- **Soda:** check kinds `schema, row_count, missing, invalid, duplicate, freshness, aggregate,
  failed_rows`; threshold `{metric, must_be_less_than, …, level: warn|fail}`; outcomes `PASSED,
  FAILED, WARN, NOT_EVALUATED`.

What we do (`DESIGN.md` 11.1): a stored check is a kept query of kind `check` that must return no
rows, or a value within a range; each run is a `kept_result` row. Do not install either library.

### B10. OpenLineage, DataHub (Apache-2.0) — Copy the record shapes

- **OpenLineage column lineage:** per output column, `inputFields[{dataset, field, transformations[
  {type: DIRECT | INDIRECT, subtype}]}]`, plus a dataset-level list for filters, joins and grouping.
- **DataHub:** column profile `{uniqueCount, nullCount, min, max, mean, median, stdev, quantiles,
  sampleValues}`; glossary term `{name, definition, source}`; owner types; deprecation
  `{deprecated, note, replacement}`.

What we do: `kept.uses` holds the tables and columns a kept query is built on (`DESIGN.md` 11.1).
`profile` returns the profile fields. A replaced note or kept item points to what replaced it.

---

## Part C. Shared by both bots

| Mechanism | Seen in | Rule to build |
|---|---|---|
| Short result for the model, full result for the person | Vanna, Playwright MCP | Every tool returns a short summary and a handle; the full result is in the details panel |
| Search inside a large result | Playwright `browser_find` | `observe` with matching lines for a page; `profile` with `find` for values; any result is opened by handle |
| Trim old observations | Stagehand, browser-use | The step package holds one line per earlier step and the last result in full; older results are fetched by handle |
| Loop guards | browser-use, Vanna, Stagehand | Budgets (for now a progress report, not a stop); five failed steps in a row; the same call, arguments and page or result. The item is parked, not the run |
| Secrets by name | Playwright MCP, browser-use, Stagehand | Model handles names; the platform substitutes values and redacts output |
| Examples earned, not assumed | Vanna, WrenAI | Code saves the query or path behind every final answer as a draft; a person's "keep" makes it kept, and kept comes before draft in search |
| Staleness by hash | WrenAI `mdl_hash`, Playwright skeleton | Notes and kept items record what they were based on (`based_on`); code compares on use |
| Change by proposal | none of them (all overwrite silently) | A repaired script is shown as a change for approval; a named metric is changed only by a person; a note the bot wrote is low trust until approved |

## Licences

| May use or copy | Ideas only |
|---|---|
| Playwright, sqlglot, dbt-semantic-interfaces, MetricFlow, dbt-mcp, WrenAI `core/`, Elementary, Great Expectations, OpenLineage, DataHub (Apache-2.0); browser-use, Stagehand, Midscene, Vanna, LangChain, LlamaIndex, Postgres MCP Pro (MIT) | Skyvern, WrenAI `wren-ai-service` (AGPL-3.0); Soda Core 4 (Elastic 2.0) |

Confirm each licence at the version installed; they were read from the repositories, not from a legal review.
