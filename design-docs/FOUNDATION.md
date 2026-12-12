# Foundation: how the open-source tools do it, and what we rebuild

Companion to `DESIGN.md`. `DESIGN.md` says what the two bots do; this file says how each
open-source tool implements the same thing, and what to reuse or rebuild. Full detail, with source
paths for every claim, is in `research/ui-tester-tools.md` and `research/data-analyst-tools.md`.

**Where this file and `DESIGN.md` disagree, `DESIGN.md` wins.** This file was written against an
earlier, larger plan. It is still the right reference for how each open-source tool works and what
its licence allows. Its "what we do" columns and build orders do not always match:

| Mentioned here | Status in `DESIGN.md` |
|---|---|
| Tester: stored locators per element, the re-find ladder, heal events; tables `element_locator`, `heal_event`, `path_step`, `auth_state`, `proposals` | Not in the core. A kept test is a Playwright script. Several ways to find an element and repair-as-a-proposal are in `DESIGN.md` section 11.2, stored with the script, without these extra tables |
| Tester: "steps are the source of truth, code is generated from them"; the outline is "the only thing the model sees" | Replaced. The script is the kept test, written from the steps that ran; the bot also has `inspect` and `look` |
| Analyst: `metric.query`, `column.values`, `join_path`, `verified_example`, a `checks` table, "one retry" | Value lookup is in `profile`; joins are notes on the table; kept queries stand in for verified examples; named metrics and stored checks are kept items of kind `metric` and `check` (section 11.1) |

Use the tool list and the storage tables in `DESIGN.md`. Take a mechanism from this file only when
`DESIGN.md` asks for it.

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
| Page as text | `page.ariaSnapshot({mode:'ai'})` returns YAML, one line per node: `- role "name" [state] [ref=eN]: text`. Includes anything in the accessibility tree or visible; role-less nodes are `generic`; only visible, clickable nodes get a ref | Use as the only thing the model sees of a page. Store each snapshot as a file; the run step keeps its path |
| Element handle | A page-wide counter. The ref is stored on the DOM node as `{role, name, ref}` and reused on later snapshots while role and name are unchanged. Child frames get a prefix: `f1e2` | Our handle is (observation id, ref). A ref from an older observation is refused |
| Resolve a handle | `page.getByRef(ref)` = `locator('aria-ref=' + ref)`. Looks up the last snapshot in that frame and checks the node is still attached. Otherwise: "Ref not found… capture new snapshot" | Use. On that error the tool returns "observe again"; it does not guess |
| Ref to durable locator | `locator.normalize()` turns the ref into a role/text locator | Use to fill `element_locator` rows when an element is first seen |
| Wait after an action | `waitForCompletion`: record requests the action started; wait 500 ms; if it navigated wait for `load` (10 s cap); else wait for those document/script/xhr/fetch responses (5 s cap); wait 500 ms again | Copy the rule into our act tool. Record which branch ended the wait in `path_step.settled_by` |
| Dialogs and file choosers | While one is open every other tool returns an error; only the dialog or upload tool clears it | Copy. Same "modal state" field on the browser session |
| Ignore changing text | `convertToBestGuessRegex`: UUIDs, sizes, durations and any number of 2+ digits become regex. Text that adds under 10% beyond the name is dropped | Copy. Run it over a snapshot to get `screen.skeleton_yaml`; two pages with the same skeleton are the same screen |
| Assert a page | Snapshot template match: ordered subsequence by default (`contain`), or `equal` / `deep-equal`; names may be `/regex/` | Use `expect(locator).toMatchAriaSnapshot()` for `test_step.assertion` |
| Pick a locator | `selectorGenerator.ts` scores candidates, lowest wins: test id 1, `data-test*` 2, role+name 100, placeholder 120, label 140, alt 160, text 180, title 200, CSS id 500, role without name 510, `nth` 10000, CSS path 10,000,000. GUID-like ids rejected. Returns one selector; internal API | Copy the score table. We keep **every** candidate that matches exactly one element, with its score, as `element_locator` rows. Playwright keeps only the best |
| Step list to code | `actions.d.ts`: `click, fill, press, select, check, uncheck, hover, navigate, setInputFiles, assertText, assertValue, assertChecked, assertVisible, assertSnapshot`, each with a selector. `codegen.ts` renders code per language | Copy the action names as our `test_step.verb` values. Steps are the source of truth; code is generated from them |
| Signed-in state | `storageState` = `{cookies[], origins[{origin, localStorage[], indexedDB?}]}` | Use for `auth_state`: one file per sign-in role, encrypted, with an expiry |
| Evidence | Trace zip (version 10): before/after per action, console, network (HAR entries), an aria snapshot per action. A command-line reader lists actions, errors and requests | Use. Trace on for every test run; triage reads it through the reader, not a viewer |
| Secrets | Model passes a secret *name*; the tool types the value; every reply and file passes through a redactor that swaps values for `<secret>NAME</secret>` | Copy the pattern |

**Playwright MCP's output controls — copy all four:** after an action the snapshot goes to a file and
the reply carries a link, not the tree; `browser_find` searches snapshot lines and returns matches with
3 lines of context plus ancestor lines; snapshot can be scoped to one element or a depth; console
output goes to a log file and the reply carries counts.

**Playwright test agents (planner, generator, healer).** Three prompt files plus a small tool server.
Take:

- The **seed test**: a test that signs in and sets fixtures, run and paused at its end to hand the
  agent a live page. This is our "how to get in" context item, executed.
- The **plan file**: suites, tests, steps, each step `perform` plus `expect[]`. Our `flow` and
  `test_step` rows hold the same shape.
- The **generator's journal**: each step with the code that actually ran; the test is written from
  the journal and never improvised.
- The **healer's debug run**: one worker, no test timeout, 5 s per action, pause on error with the
  browser live.

Do differently: their healer edits the test file and keeps no memory. Ours looks the element up in the
stored map first, proposes a locator change with evidence, and a person approves it.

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

What we do: `element.stable_hash` and `element.static_attributes` are this design. On replay, try the
scored locators first, then this ladder; record which level matched in `path_step.locator_used`. A
match below `STABLE` passes the step and opens a `heal_event` for review.

### A3. Stagehand (MIT) — Copy the replay-then-heal order

- `act("instruction")` = snapshot + one model call returning `{selector, description, method,
  arguments}` + a plain run of that action. `act(Action)` with a stored action makes no model call.
- **Cache key** (v3): `sha256({instruction, url, variableKeys})`; value is the list of actions.
- **Self-heal:** if the action throws, take a new snapshot, ask the model once with
  `"<method> <description>"`, run the same method on the new selector. Timeouts are not healed.
- **Variables:** the model sees `%name%` and returns the placeholder; values go in at run time.
- **History trimming:** keep the newest aria tree and 2 newest screenshots; replace older ones with a stub.

What we do: replay runs stored steps with no model; a model call happens only on a miss. Keep the
one-attempt limit. Copy the variable placeholders for `value_ref` and the trimming rule for the run
loop. Do differently: Stagehand overwrites the cache entry silently after a heal; ours becomes a
proposal.

### A4. Midscene.js (MIT) — Copy for canvas and unlabelled elements only

The model locates by screenshot and returns coordinates. Midscene then asks the page for the XPaths at
that point and stores `{prompt, xpaths[]}`. Replay tries each XPath; if one resolves, it clicks the
centre with no model call. Cache modes: `read-write`, `read-only`, `write-only`.

What we do: a fallback locator kind `vision_xpath` for elements with no accessibility node. Pipeline
runs use read-only: use the map, never change it.

### A5. Skyvern (AGPL-3.0) — Rebuild the idea, copy nothing

After a block runs through the agent it generates code for that block and versions it. The next run
uses the code and falls back to the agent. Only blocks that actually ran are cached, so branches fill
in over several runs. Calls carry `ai='fallback'` (try selector, then model) or `ai='proactive'`
(always ask the model, for values produced at run time).

What we do: `path` rows fill in run by run the same way; `test_step` gets a `soft` flag for the
"always ask" case.

### A6. UI tester build order

1. Browser session: Playwright, modal state, settle rule, secrets redactor.
2. `observe`: aria snapshot to file, find-in-snapshot, scoped snapshot.
3. `act`: resolve ref, run, settle, write `path_step`.
4. Map writer: skeleton → `screen`/`state`; scored locators + stable hash → `element`,
   `element_locator`; `transition` per action.
5. Replay: stored steps, locator ladder, no model.
6. Heal: one model attempt, result as a proposal.
7. Test generation from steps; trace on; triage from the trace reader.

---

## Part B. Data analyst

### B1. sqlglot (MIT) — Use. This is the validator.

| Mechanism | How | What we do |
|---|---|---|
| Parse | `parse(sql, dialect)` returns a list of statement trees | Exactly one statement or refuse |
| Resolve names | `qualify(tree, schema=…, on_qualify=fn)`: normalises identifiers, qualifies tables, expands `*`, qualifies columns, then raises `OptimizeError` with column, table, line and position if one cannot be resolved. `on_qualify` fires once per table | Pass our column dictionary as `schema`. The table allow-list check lives in `on_qualify`. The error text goes back to the model for its one retry |
| Types | `annotate_types` | Use to catch a sum over text, a date compared with a string |
| Lineage | `lineage(column, sql, schema)` returns a node tree per output column. Follows select expressions only | Use for direct links. Write our own walk over `traverse_scope` for columns used in `WHERE`, `JOIN`, `GROUP BY` (indirect links) |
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
trick, the content-hash staleness field on `column_dictionary`, and the workflow order as the bot's
recipe.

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

What we do: `metric` and `join_path` follow these field names. Validation step: every join in the
query must match a `join_path` row whose target side is a key, else refuse with the allowed paths
listed. Reuse the description style for `metric.query`. Do not install MetricFlow as the engine; with
DuckDB and a small metric set, our own compiler from `metric` rows to SQL is simpler.

### B4. Vanna 2 (MIT) — Copy the result split and the example memory

- Every tool returns `{success, result_for_llm, ui_component, error, metadata}`: a short string for
  the model, the full table for the person.
- `run_sql` gives the model CSV cut at 1,000 characters plus a file path for the full result.
- `ToolMemory{question, tool_name, args, success}`: a verified example is "the question plus the exact
  tool arguments that worked", for any tool. The prompt orders search before running and save after
  success.
- Hook `transform_args(tool, args, user)` can rewrite arguments or reject: the place for row-level filters.

What we do: bounded results with a handle are this split. `verified_example` stores question + tool +
arguments. One pre-call hook for masking and row filters. Do differently: Vanna has no read-only check
(it reads the first word of the SQL), and it saves examples automatically; ours are saved only when a
person keeps the answer.

### B5. LangChain SQL toolkit, LlamaIndex, Dataherald — Copy small pieces

- **LangChain:** the schema tool returns `CREATE TABLE` text plus 3 sample rows in a comment, cells
  cut at 300 characters. Its checker prompt lists eight classic mistakes (`NOT IN` with NULLs, `UNION`
  vs `UNION ALL`, `BETWEEN` for exclusive ranges…). Copy the sample-row format; turn the eight
  mistakes into tree checks where sqlglot can see them.
- **LlamaIndex:** per-column value retrieval — "here are relevant values of text columns" chosen by
  the question. Copy as `column.values(column, search)`.
- **Dataherald:** the scanner stores distinct values as `categories` when a column has fewer than 60,
  plus 3 sample rows, with a scan status per table. A tool gives the system time, and the prompt bans
  `current_date()` so answers are repeatable. An entity checker confirms a string value exists before
  filtering on it. Copy all three: `column_dictionary.categories`, a `now` value fixed per run, and a
  value check in validation.

### B6. Postgres MCP Pro (MIT) — Copy the layering

Three layers: parse with the database's real parser and allow-list statement, node and function types;
run inside a read-only transaction and roll back; 30 s timeout.

What we do: the same three with our engine. For DuckDB that means sqlglot allow-list, then a
connection opened `read_only=True`, then a statement timeout. The parser check is never the only layer.

### B7. Cube (Apache-2.0 core) — Copy field ideas

`aliases` on dimensions and measures (other names people use); `primaryKey` on a dimension to stop
double counting across joins; `mask` (the value returned when policy hides a column); no many-to-many
joins; a `/dry-run` endpoint. What we do: `aliases` and `mask` columns on `column_dictionary`; refuse
many-to-many in `join_path`.

### B8. Elementary (Apache-2.0) — Copy the anomaly method

One query per monitor: bucket the metric by time, take mean and standard deviation over the training
window, then `score = (value − mean) / stddev`; flag when `|score|` passes the sensitivity. Zero
standard deviation gives score 0. Defaults: 14 days back, sensitivity 3, at least 7 training points,
both directions, 2 backfill days. Monitors: row count, freshness, null %, min/max, zero %, length.
Schema change kinds: column added, removed, type changed.

What we do: `issue_point` is the metric series; `check_results` holds value, mean, stddev, score. The
bot never judges "unusual" itself — the query does. Keep the minimum-training-size rule: under 7
points the result is "not enough history".

### B9. Great Expectations (Apache-2.0) and Soda Core 4 (Elastic 2.0 — ideas only) — Copy the check shape

- **Great Expectations:** check = `{type, kwargs, severity}`; result = `{success, observed_value,
  element_count, unexpected_count, unexpected_percent, partial_unexpected_list}`. `result_format`
  (BOOLEAN_ONLY / BASIC / SUMMARY / COMPLETE) sets how much failing data leaves the database.
- **Soda:** check kinds `schema, row_count, missing, invalid, duplicate, freshness, aggregate,
  failed_rows`; threshold `{metric, must_be_less_than, …, level: warn|fail}`; outcomes `PASSED,
  FAILED, WARN, NOT_EVALUATED`.

What we do: our `checks` row is type + parameters + threshold + level; `check_results` uses the result
keys above. Add a result-detail setting per check, defaulting to counts only. Do not install either
library: each check type is one SQL template, and we already have the runner.

### B10. OpenLineage, DataHub (Apache-2.0) — Copy the record shapes

- **OpenLineage column lineage:** per output column, `inputFields[{dataset, field, transformations[
  {type: DIRECT | INDIRECT, subtype}]}]`, plus a dataset-level list for filters, joins and grouping.
- **DataHub:** column profile `{uniqueCount, nullCount, min, max, mean, median, stdev, quantiles,
  sampleValues}`; glossary term `{name, definition, source}`; owner types; deprecation
  `{deprecated, note, replacement}`.

What we do: `saved_query_lineage` rows are `(query, output_column, source_table, source_column,
type)`. Profile fields go on `column_dictionary`. A deprecated column in a query is a validation
warning that names the replacement.

### B11. Data analyst build order

1. Engine connection: read-only, timeout, limit + 1.
2. Validator: parse → one statement → allow-list → qualify against the dictionary → join rule → types.
3. Dictionary scan: columns, types, categories under 60, 3 sample rows, content hash.
4. `sql.run` with the result split and stored result handle.
5. Metrics: `metric` rows compiled to SQL; `metric.query`.
6. Verified examples, saved only when a person keeps an answer; search before writing SQL.
7. Lineage on save.
8. Checks and issues: SQL templates, z-score query, `issue_point` series.

---

## Part C. Shared by both bots

| Mechanism | Seen in | Rule to build |
|---|---|---|
| Short result for the model, full result for the person | Vanna, Playwright MCP | Every tool returns `{for_model, handle, for_person}`; `for_model` has a size cap |
| Search inside a large result | Playwright `browser_find` | One `result.find(handle, text)` tool with context lines |
| Trim old observations | Stagehand, browser-use | Keep the newest page snapshot / result preview in history; replace older ones with a one-line stub that keeps the handle |
| Loop guards | browser-use, Vanna, Stagehand | Step budget; stop on 5 failures in a row; same-action detection over the last 20; one forced final answer when the budget ends |
| Secrets by name | Playwright MCP, browser-use, Stagehand | Model handles names; the platform substitutes values and redacts output |
| Examples earned, not assumed | Vanna, WrenAI | Store what worked with exact arguments; ours only after a person keeps it |
| Staleness by hash | WrenAI `mdl_hash`, Playwright skeleton | Every indexed or stored item carries the hash of what it was built from |
| Change by proposal | none of them (all overwrite silently) | Heals, new examples and definition changes go through `proposals` |

## Licences

| May use or copy | Ideas only |
|---|---|
| Playwright, sqlglot, dbt-semantic-interfaces, MetricFlow, dbt-mcp, WrenAI `core/`, Elementary, Great Expectations, OpenLineage, DataHub (Apache-2.0); browser-use, Stagehand, Midscene, Vanna, LangChain, LlamaIndex, Postgres MCP Pro (MIT) | Skyvern, WrenAI `wren-ai-service` (AGPL-3.0); Soda Core 4 (Elastic 2.0) |

Confirm each licence at the version installed; they were read from the repositories, not from a legal review.
