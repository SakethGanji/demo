# Architecture per bot, borrowed from the established tools

Five researchers read the official documentation and engineering write-ups of the established tools in each
area and reported what to adopt. This document turns that into the architecture of each bot and of the
shared half. It refines `PLAN-BOTS-TOOLKIT.md` (tools) and `PLAN-BOTS-FLOW.md` section 12 (stores); where
they differ, this document wins.

How to read the sources: a claim with a link was read at that link during this research. A claim marked
*(unverified)* comes from the researcher's background knowledge and was not confirmed. Several fetches were
blocked or rate-limited, so the unverified list is real; it is collected in section 7.

## 1. The pattern all of them share

Every mature tool in these areas has the same four parts. Our bots get the same four.

| Part | What it is | UI tester | Data analyst | Process analyst |
|---|---|---|---|---|
| A structured view of the system | What the model is shown instead of the raw thing | Accessibility snapshot with element handles | Pruned schema with meanings and join paths | Outline of sections and code symbols |
| A stored model that grows | What is remembered between sessions | Application map: screens, states, element fingerprints, flows | Semantic model: metrics, column dictionary, join paths, verified examples | Claims, rules, process graph, trace links |
| A deterministic runner | Re-runs kept work with no model | Playwright replay of stored steps | Saved SQL through a validation pipeline | Platform-side comparison of rule values |
| A check object with states | Scheduled, with alert rules | Scheduled test with retries | Monitor on a query or table | Re-check when a source changes |

The model only sits between the first and second parts: it reads the structured view and proposes additions
to the stored model. Everything after that runs without it.

## 2. UI tester

### 2.1 How the established tools do it

- **Playwright locators.** Recommended order is role, then text, label, placeholder, alt, title, then test
  id; CSS and XPath are a last resort. Locators are strict: an action fails if more than one element
  matches. Each action re-resolves the locator against the live page. [docs](https://playwright.dev/docs/locators)
- **Playwright actionability.** Before a click the element must be visible, stable for two animation
  frames, the hit target, enabled and not inert, or the action times out. [docs](https://playwright.dev/docs/actionability)
- **Accessibility snapshot.** A YAML tree of `role "name" [state]`. A stored template is a constraint, not
  a full dump: omitted parts are ignored and regular expressions are allowed. [docs](https://playwright.dev/docs/aria-snapshots)
- **Playwright MCP.** The model is shown the accessibility snapshot, not a picture, by default. Actions
  take an element reference from that snapshot. There is a find-by-text call over the snapshot that is
  cheaper than a full snapshot, and a depth setting. [repo](https://github.com/microsoft/playwright-mcp)
- **Playwright test agents.** A planner writes a plan, a generator runs it against the live application and
  writes test code, a healer replays a failing test, patches locators or waits, and re-runs. [docs](https://playwright.dev/docs/test-agents)
- **Trace.** Per action: page snapshots before, at input and after, plus network, console and a film
  strip. [docs](https://playwright.dev/docs/trace-viewer)
- **Stagehand.** `observe` returns an action with a selector; passing that to `act` runs it with no model
  call. Saved actions replay from a cache. [docs](https://docs.stagehand.dev/v3/basics/observe)
- **mabl.** Records over 30 attributes plus landmarks per element. On a miss it heals by partial match;
  low-confidence matches fail. The stored element model is updated only after a passing run, and every heal
  is logged. [docs](https://help.mabl.com/docs/how-auto-heal-works)
- **Datadog browser tests.** Same idea: a set of locators per element, updated only after a successful
  run, with the advice to add assertions so a silent change is not accepted. [docs](https://docs.datadoghq.com/synthetics/guide/browser-test-self-maintenance/)
- **Retries.** Playwright classifies a test as passed, flaky (failed then passed) or failed. [docs](https://playwright.dev/docs/test-retries)
- **Pictures.** Playwright's screenshot comparison has a per-pixel threshold of 0.2 and baselines per
  browser and platform. [docs](https://playwright.dev/docs/test-snapshots) Applitools recommends a "layout" match level over ignore regions. [docs](https://applitools.com/docs/eyes/concepts/best-practices/match-levels)
- **Same-state detection.** Crawljax compares pages after stripping noise such as timestamps through a
  chain of comparators, tuned per site. [paper](https://arxiv.org/pdf/2001.01128v1.pdf)

### 2.2 What we build

**What the model sees of a page.** Generated from Playwright's accessibility snapshot, not our own page
walk. Up to 80 elements as `{handle, role, name, value, enabled}`, with a "shown X of Y" count. Three ways
to narrow: scope to a container, limit depth, find by text. A handle is valid for one observation only. No
picture is sent to the model.

**Element fingerprint (what is stored per element).**

| Field | Use |
|---|---|
| Role and accessible name | First locator |
| Label or placeholder | Second |
| Test id, if the application has one | Third |
| Visible text | Fourth |
| Landmark path: the enclosing region and heading | Tells apart the 40 "Edit" links |
| Nearby text, state | Tie-breakers |
| CSS or XPath | Last resort, flagged |
| How often each locator worked | Ranking over time |

**Healing rules.** A fallback locator is used only if it matches exactly one element. It is reported as a
heal. The stored fingerprint is updated only after the whole run passes. A kept test is never edited
silently. A low-confidence match fails the step instead of guessing.

**State identity.** A screen is the route pattern plus the skeleton (roles and structure only) of the main
region. A state adds the open dialog, the tab and the kind of data. Before comparing, noise listed for that
site (dates, counters, ids) is stripped. Matching is by similarity with a threshold. Sign-in and error
pages are recognised first and kept out of the comparison.

**Kept test format.** The stored step list is the source of truth: element fingerprint, verb, value,
assertion. Playwright code is generated from it for running and for a person to read. This was undecided
before.

**Assertions.** Role and name assertions, and accessibility-snapshot templates for the stable part of a
screen. Exact values only where the value is the point.

**Evidence.** A real Playwright trace for every failure and every saved flow, plus the accessibility
snapshot per step. The trace was missing from the plan.

**Change detection.** Three layers as before. Layer 1 compares structure with a tolerance on every step.
Layer 2 compares against the baseline snapshot when something drifts. Layer 3 compares pictures on a
schedule, with a fixed browser, viewport and operating system, and a per-state list of masked regions.

**Flakiness.** One retry in a fresh browser context. Results are passed, flaky or failed. A flaky list
stops repeat alarms. Failures are grouped by cause before anyone looks at them.

## 3. Data analyst

### 3.1 How the established tools do it

- **dbt MetricFlow.** Tables are nodes, shared keys ("entities") are edges. Joins are derived from the key
  types, not written by hand, which is how double counting is avoided. Metric types are simple, ratio,
  derived, cumulative and conversion. [docs](https://docs.getdbt.com/docs/build/about-metricflow)
- **Looker.** Every join declares its relationship: one to one, many to one, one to many, many to many,
  "to calculate accurate measures". [docs](https://docs.cloud.google.com/looker/docs/reference/param-explore-join-relationship)
- **Snowflake semantic views.** Per table: dimensions with synonyms, description, sample values and an
  enum flag; metrics with an expression and "non-additive dimensions"; relationships by column pairs.
  Verified queries carry the question, the SQL, who verified it and when. [spec](https://docs.snowflake.com/en/user-guide/views-semantic/semantic-view-yaml-spec)
- **Databricks Genie.** Example SQL is matched to the question. Reusable SQL expressions are preferred over
  text instructions. The advice is five tables or fewer per space, and a benchmark of reviewed questions. [docs](https://docs.databricks.com/aws/en/genie/best-practices)
- **Uber QueryGPT.** Picks a business domain first, which sharply narrows the search; a person confirms the
  table list; columns are pruned before the model sees a table because wide tables overflow the prompt. [blog](https://www.uber.com/blog/query-gpt/)
- **LinkedIn SQL Bot.** A graph of tables, columns, common joins and example queries; ranking narrows to
  about seven tables; example queries improved table recall more than descriptions did; a validation step
  corrects invented tables and columns. [paper](https://arxiv.org/html/2507.14372v1)
- **Learned thresholds.** Monitors that learn a normal band do not alert during a training period. [Datadog](https://www.datadoghq.com/blog/data-observability/), [TestGen](https://docs.datakitchen.io/testgen/monitor-tables/)
- **Lineage.** OpenLineage records, per output column, the input columns and whether the link is direct or
  indirect. [spec](https://openlineage.io/docs/spec/facets/dataset-facets/column_lineage_facet/)
- **sqlglot.** Parses SQL in over 30 dialects into a tree and can resolve names against a schema. [repo](https://github.com/tobymao/sqlglot)

### 3.2 What we build

**Metric definition.**

| Field | Note |
|---|---|
| name, description, synonyms | Synonyms carry retrieval |
| base table, expression | An aggregation over a column or SQL expression |
| fixed filters | The definition of "failed", written once |
| time column, default grain | |
| allowed breakdowns | |
| type | simple, ratio of two metrics, or derived |
| additive or not | A balance cannot be summed over time |
| owner, version, status, verified by and when | |

**Column dictionary entry.** Description, type, unit, timezone, an enum flag with each code's meaning,
sample values, synonyms, sensitive flag and mask, status (documented, undocumented, deprecated), and
whether a person or the bot wrote it.

**Join path.** Two tables, the column pairs, the relationship (one to one, many to one, one to many, many
to many) and when the key was last verified unique. The relationship is measured by profiling, not typed in
by a person. That measurement is also the "join key no longer unique" change check.

**Finding the right definition.** Four steps: filter by business domain; search metric names and synonyms,
example questions, and table and column descriptions together; rank and cap at about seven tables; prune
each table to the relevant columns. A person confirms the table list when it is ambiguous. Every stored
object carries a domain tag.

**Verified examples.** Question, paraphrases, SQL, the metrics and tables it uses, the expected result, who
verified it and when, and a hash of the schema at that time, so an example goes stale when its tables
change. The same rows are the benchmark for retrieval accuracy.

**SQL validation, in this order, before anything runs.**

1. Parse in the target dialect; reject on error.
2. Allow one read statement only.
3. Resolve every table and column against the dictionary; reject unknown names.
4. Check the allow-list and sensitive columns.
5. Check each join against the stored join paths; flag a one-to-many or many-to-many join followed by a sum or count.
6. Compare use of a metric with its definition: filters and additivity.
7. Add a row limit and a timeout.
8. Ask the database for its plan or dry run; reject if the estimate is over budget.
9. Run on a read-only role.
10. After the run: stale table, unusual volume, unknown code value, totals.

Steps 3, 5, 6 and 8 are new. The first six need no model and no database.

**Lineage.** Each saved query is parsed to list the tables and columns it reads, stored per output column
with a direct or indirect link. "What depends on this column" becomes a derived index, not something people
maintain.

**Monitors.** Covered by the shared check object in section 5. A learned band stays in a "learning" state,
with no alerts, for a minimum number of runs.

## 4. Process analyst

### 4.1 How the established tools and standards do it

- **Process mining.** An event log needs a case id, an activity and a timestamp *(unverified)*. The newer
  object-centric standard links each event to several objects instead of one case. [OCEL 2.0](https://www.ocel-standard.org/)
  Conformance checking replays each case against the model and lists deviations *(unverified)*.
- **BPMN and DMN.** A small subset of BPMN covers most processes. A DMN decision table is inputs, outputs,
  rows of rules and a hit policy *(unverified; the specification would not load)*.
- **Code structure.** Aider builds a map of a repository from tree-sitter definitions and references,
  ranked by how often a symbol is referenced. [write-up](https://aider.chat/2023/10/22/repomap.html)
  Sourcegraph's SCIP gives every symbol a stable string and records each occurrence with its role. [format](https://github.com/sourcegraph/scip/blob/main/scip.proto)
- **Citations.** The Anthropic Citations API returns the exact cited text with its location and guarantees
  the pointer is valid. It cannot be combined with structured output in the same call. [docs](https://platform.claude.com/docs/en/build-with-claude/citations)
- **Traceability.** Requirements tools use typed, directed links that become "suspect" when either end
  changes, until a person clears them *(unverified)*.

### 4.2 What we build

**Rule, shaped like one row of a decision table.** Rule id, name, inputs, condition, unit, who it applies
to, outcome, must or may. A rule holds one value per source, which is what gets compared.

**Claim.** The quote, its location (heading path and character offsets, or page), and the rule fields it
supports.

**Process graph, a named subset of BPMN.** Start, end, task, either-or decision, parallel split, wait or
timer, sub-process, and arrows with conditions. Parallel split is added. Nothing else from BPMN, and no
BPMN file format.

**Identity.** A section is its heading path plus a hash of its normalised text; a renamed section is
matched by title similarity and flagged for a person. A code unit is a stable symbol string (repository,
path, symbol), so a moved function is a rename, not a change. A config value is `file#key`.

**Finding code.** A tree-sitter index of definitions and references feeds `find` and `code.refs`, with
exhaustive text search for numbers and constants. No embeddings to start with.

**Reading documents.** A layout-aware parser, so tables arrive with their headers; bank limits live in tables.

**Quote check, two steps.** First get the quote (with citations if available), then fill the rule fields in
a second step. The platform re-matches the quote against the stored text after normalising spaces and case,
and requires the value to appear inside the quote.

**Checking real cases against a process (handoff to the Data analyst).** The Process analyst sends the
graph, a mapping from each step to the event value that shows it happened, and which columns are the case
id, activity and time. The Data analyst sorts each case by time and flags: a pair of steps with no arrow
between them, a missing mandatory step, a wrong start or end. It returns counts per kind of deviation and
an example case for each. This covers order and omission. It does not cover parallel branches or loops
correctly; the result says so.

**Trace links.** Typed links, pinned to versions at both ends: derived from, implemented by, checked by,
tested by, evidenced by. They form the chain from a handbook sentence to a rule, to code, to a data check,
to a screen test, to evidence. When either end changes the link becomes suspect.

## 5. Shared: the check object, scheduling, and the later Log investigator

### 5.1 How the monitoring tools do it

- **Datadog monitors.** Rolling or cumulative evaluation window; alert and warning thresholds with separate
  recovery thresholds; five choices for what missing data means; one notification for the whole or one per
  group. [docs](https://docs.datadoghq.com/monitors/configuration/)
- **Datadog downtimes.** A muted monitor still evaluates and changes state; only notifications stop. If it
  is still alerting when the mute ends, it notifies. [docs](https://docs.datadoghq.com/monitors/downtimes/)
- **Datadog synthetic alerting.** A single failed run never alerts. Order: scheduled run, fast retries,
  then a minimum duration that starts after the last retry and resets if the condition clears. [docs](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/)
- **Grafana.** States are normal, pending, alerting, recovering, no data, error. A pending period delays
  alerting. Missing data and errors each have their own handling. [docs](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/)
- **Alertmanager.** Groups alerts by label, waits before the first notification, repeats on an interval,
  and lets one alert silence others that share labels. [docs](https://prometheus.io/docs/alerting/latest/configuration/)
- **Datadog's investigation agent.** Forms several hypotheses and marks each validated, invalidated or
  inconclusive. An early version fed all tool output into one prompt and named the wrong cause because of
  noise from unrelated services; the redesign ties every query to a hypothesis. [write-up](https://www.datadoghq.com/blog/building-bits-ai-sre.md)

### 5.2 The check object (one shape for data alerts and scheduled tests)

| Group | Fields |
|---|---|
| What | kind, target, pinned version of the query or test, owner |
| When | interval, a start offset derived from the id, active hours, delay for slow sources |
| Rule | window, aggregation, comparison; warn and alert thresholds; separate recovery threshold |
| Patience | fast retries and their delay; minimum duration after the last retry; "keep alerting for" |
| Missing data | one of: ok, keep last state, no data, alert. Errors are handled separately from missing data |
| Groups | keys to split by (per branch, per product), one notification per group or one overall |
| State | ok, pending, alerting, recovering, no data, error, muted. "Needs review" is a separate flag |
| Mute | what it covers, a window or recurrence, reason, who |
| Notify | route, wait before first notice, repeat interval, a notice on recovery, a key to fold repeats |
| Depends on | a parent check; when the source is down its dependants stay quiet |
| Evidence | a pointer to the snapshot, never raw rows |

Rules: one failure never alerts. A muted check still evaluates. A paused check shows as paused, not as
missing data. A check that ran late or not at all becomes "no data", not "ok".

### 5.3 Scheduling kept things

- Start times are spread by hashing the check id into its interval.
- Concurrency is limited per target (each source database, each site), not only per worker.
- Retries happen inside the same slot and count against the target's limit.
- A run that misses its slot is recorded as late, never dropped silently.

### 5.4 Log investigator (designed now, built later)

Reads the bank's existing log system through a connector. We store no logs.

| Tool | Returns (always bounded) |
|---|---|
| `log_count_by` | Top 20 groups with counts, for a service, filter and time window |
| `log_patterns` | Top 15 message patterns with counts, first and last seen, two masked samples |
| `compare_windows` | What is new, gone or changed in rate against a baseline window |
| `log_sample` | Up to 20 masked, truncated lines |
| `trace_lines` | Up to 100 lines for one request id, in time order |
| `service_neighbors` | Upstream and downstream services |

- The agent sends structured arguments; the connector writes the query in the log system's language. The
  model never writes raw query text. This is our decision, not something found in another tool.
- It remembers known error signatures, normal volume per service by hour of week, and a service map.
- Every query is tied to a hypothesis, and each hypothesis ends as supported, refuted or inconclusive.
  The platform, not the model, owns the budget and the stop rule. "Inconclusive" is a valid result.
- It hands on a finding with fixed fields: window, scope, ranked signatures with counts, change against
  baseline, request ids, and the hypotheses ruled out.

Not built, because the bank's tool does it: log storage, clustering at scale, health dashboards, anomaly
detection on telemetry, paging and incident handling.

## 6. Shared: sessions, memory and runs

### 6.1 How the agent platforms do it

- **Devin.** Knowledge items have a trigger description and are retrieved when the work matches it, not
  loaded all at once. Devin suggests new items and a person accepts them. Playbooks are reusable prompts
  with a procedure, forbidden actions and what is required from the user. Devin is merging both into
  "skills". [knowledge](https://docs.devin.ai/product-guides/knowledge), [playbooks](https://docs.devin.ai/product-guides/creating-playbooks)
- **Claude Code.** Skills load in stages: a short description is always present, the body loads when used.
  Sub-agents start with a fresh context and return only a summary. [skills](https://code.claude.com/docs/en/skills), [sub-agents](https://code.claude.com/docs/en/sub-agents)
- **Anthropic guidance.** Cap tool results and say how to narrow the next call; keep decisions and drop raw
  tool output when compacting; retrieve by lightweight identifier. [context](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents), [tools](https://www.anthropic.com/engineering/writing-tools-for-agents)
- **Temporal and LangGraph.** Every step is recorded; after a crash the run replays from the record and
  does not repeat finished work. A paused run resumes on the same thread, and anything done before the
  pause must be safe to repeat. [Temporal](https://docs.temporal.io/workflow-execution), [LangGraph](https://docs.langchain.com/oss/python/langgraph/interrupts)
- **Antigravity.** A review policy per kind of artifact: ask for review, or always proceed. [codelab](https://codelabs.developers.google.com/getting-started-google-antigravity)
- **Several agents at once.** Anthropic measured about 15 times the tokens of a chat for its multi-agent
  system. [write-up](https://www.anthropic.com/engineering/built-multi-agent-research-system) Cognition argues against
  parallel agents that write, because their actions carry decisions the others cannot see. [write-up](https://cognition.com/blog/dont-build-multi-agents)

### 6.2 What we build

| Area | Decision | Change to the plan |
|---|---|---|
| Session | A session is a thread of runs. Each run has a role, a recipe version, a budget and a status. Context is rebuilt from stored steps and result handles, never from worker memory. Branching is a new thread whose parent is a step | Adds a thread id and a parent step |
| Step log | One row per model call or tool call, written before the tool runs and completed after. Column names follow the OpenTelemetry conventions for AI agents (operation, tool name, tokens, error, parent) so it can be exported later | Aligns names |
| Surviving a crash | Our own engine on Postgres. On restart, replay stored results; never re-run a finished tool. An acting tool carries a key so it runs once. Old steps are pruned on a schedule | Adds the run-once key and pruning |
| Prompt order | Fixed part first (role, guards, recipe), then the project outline, then retrieved items, then recent steps. Older steps shrink to one line; results stay as handles. After compaction the recipe is attached again | Adds re-attaching the recipe |
| Project knowledge | Each item has a trigger description, a scope and a version. Retrieved by trigger match at the start and by search during the run. The agent proposes, a person keeps. A replaced item is kept with the dates it was valid, not overwritten | Adds triggers and validity dates |
| Recipes | One concept, not three stores. A recipe has a short description that is always loaded, a body loaded on use, the tools it narrows to, a budget, forbidden actions and what it needs from the person | Adds two fields |
| Waiting for a person | The run pauses in a stored "waiting" state. Approval resumes it as a new step, so nothing before the pause runs twice. A review policy per role: always ask, or proceed | Adds the policy |
| Handoff | A typed object version and a short summary are passed, never the conversation. The receiver starts fresh. Steps run in order; nothing writes in parallel | Adds the no-parallel-writers rule |
| Changing a role | Any change to a role's prompt, tool descriptions or tool set must pass a fixed set of about 20 requests per role plus a held-back set, judged on outcomes. New versions roll out gradually; runs in flight stay on the version they started with | Extends the test gate from kept model jobs to every role change |

## 7. What was not verified

Nothing here was built or tested; it is a reading of documentation.

- **UI testing:** how Playwright MCP resolves an element reference; Playwright's code generator
  heuristics; the browser-use library (third-party sources only); testRigor, Functionize and Percy were
  not checked; the research paper on near-duplicate page states could not be read.
- **Data:** Great Expectations, Soda, dbt tests, Monte Carlo, DataHub, OpenMetadata, Hex, Metabase and
  DataGrip were not confirmed; whether sqlglot's lineage module is good enough for us.
- **Process:** the pm4py field names, the DMN details, and the entity models of Celonis and the governance
  tools; classic event-log fields are from memory.
- **Monitoring:** Datadog anomaly and forecast monitors, Watchdog and SLOs; PagerDuty's dedup key
  behaviour; the investigation products other than Datadog's.
- **Agent platforms:** Antigravity's internals; Devin's wiki, snapshots and child sessions; the OpenAI
  items; the memory libraries; the exact OpenTelemetry attribute names.

One constraint is ours alone: "every statement has a source, no free-text claims". The researchers found
no counterpart in any platform, so there is nothing to validate it against except our own go/stop tests.
