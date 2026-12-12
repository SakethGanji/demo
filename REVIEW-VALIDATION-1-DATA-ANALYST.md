# Validation: would the Data analyst design behave like a really good junior analyst?

Scope read: DESIGN.md sections 0.1, 0.2, 0.4–0.9, 1.2, 1.3, 1.5, 2. Nothing is built, so every finding is about the text. "Not written" is treated as "not there".

## 1. Walk-throughs

Common path for every request (0.7, 0.8): code runs prepared searches, a small first call picks a recipe, the model gets a package of about 5,000–6,000 tokens per step, tools are limited to the recipe's list, `sql.run` attaches checks, the answer must fill a six-part template, numbers must appear in a result, the person confirms and keeps.

| # | Request | Trace through the design | Status | Would a good junior do better? |
|---|---|---|---|---|
| 1 | Vague: "How are card payments doing?" | Recipe: answer-a-question. Frame has empty slots, so `clarify` ("An empty slot means ask", 0.2). 2.1 #8 adds up to 3 answerable questions. | OK, but unclear: code can test "slot not empty", not "slot not guessed". Nothing says a slot filled by assumption is marked as such. | Slightly. A junior would propose one default reading ("volume and value, last full month, by week") and ask one question, not five. |
| 2 | "Your total must agree with the finance report" | Recipe: reconcile two sources. `data.match(a, b, key, compare[])` gives only-in-a, only-in-b, differing (0.2). A `matches_total` expectation can hold the rule (0.9). | Partly. Works when both sides are record-level and loadable. Breaks when the other report is only a total: no step for comparing definitions (filters, cut-off time, currency). No numeric tolerance in `data.match`. The recipe itself is one line. | Yes. A junior would line up the two definitions first, then drill by day or group until the gap is isolated. |
| 3 | "Why did settled volume drop last week?" | Recipe: why a number moved, "after load and rule checks" (0.2). Freshness on every result, incomplete periods marked by `data.trend`, events fed by overlap (0.9), `data.breakdown` ranks contributors. | Mostly OK. Unclear: breakdown of a rate (mix versus rate effect) is not defined; the model picks `columns[]` with no guidance; which block carries events is not stated. | About equal, if events are kept up to date. This is the best-covered case. |
| 4 | Unfamiliar table, poor column names | Recipe: explore or profile. `data.profile`, draft dictionary notes. Meanings are "notes that people fill in" (D2). | Partly. Unclear what `data.profile(table)` returns for 150 columns within the size limit. No tool to test a guess about a column (for example "is `st_cd` one value per account?") other than free SQL. Sample values of unmasked personal columns go to the model. | Yes. A junior asks the table owner. The Questions mechanism exists (0.9) but how an owner is found is not written. |
| 5 | Multi-step: build a customer list, then analyse it | Named results `r1`, `r2`, readable as tables (0.2, 2.3 step 1). Older steps kept as one line with handle (0.7). | Partly. Unclear whether `r1` survives into the next run in the same notebook. 2.3 step 5 requires every table and column to be in the dictionary; `r1` is not. 15-step stop with one check retry (2.2) is tight. Assumes results and source tables share one engine (section 5 says DuckDB is an assumption). | No, if it works. Naming intermediates is what a careful junior does. |
| 6 | Uploaded spreadsheet versus database | Recipe: analyse an uploaded file. `file.load` gives a profiled temporary table; `data.match` compares. | Partly. Breaks on real spreadsheets: several sheets, header rows, text-formatted keys, leading zeros. No key normalisation. `file.load` is not in the reference recipe's tool list, so a wrong recipe pick means no access. Masking and retention of the upload are not written. | Yes. A junior cleans keys first and reports how many rows were unusable. |
| 7 | Recurring monthly figure | Recipe: recurring report; kept queries, metric as one home, calendar resolves the period (D8), scheduler (S7), last-value comparison (J3). | Partly. Kept-query parameters (the period) are not defined; "layout" is not defined; delivery is deferred ("emails and notifications", 0.4). | About equal once parameters exist. Reproducibility ("a year later", D11) is better than most juniors. |
| 8 | Production issue: "have you seen this before?" | Recipe: done before? Three matches: words, refs, rows (0.5). Returns status and history. | OK when the earlier work was kept. Breaks when it was not: drafts go after 30 days, steps after 90 (0.8). Paraphrase misses are admitted (0.8). | About equal. A junior with good notes has the same limit. |
| 9 | Data cannot answer ("customer satisfaction by branch") | `cannot_answer` exists (0.2). But 2.2 step 3 and 2.1 #8 say finish with `clarify`. No content is defined for `cannot_answer`. The six-part template refuses empty sections; unclear if it applies. | Unclear. The decision is the model's alone; no code check stops a proxy column being used. | Yes. A junior says what is missing, the nearest thing available, and who might hold it. |
| 10 | First query double counts | `sql.run` reports row counts before and after each join against the table's key (0.2, D4). The model "reads the checks" (recipe step 3). | Partly. Catches join fan-out only when a key is recorded. Does not catch wrong grain in one table, a missing status filter, or duplicated periods. The warning is a line the model may ignore; nothing blocks the answer. How code measures each join inside arbitrary SQL is not written. | Yes. A junior ties the total back to a known control figure before sending. |

Summary: 1 clean pass (3), 7 partly, 2 unclear or failing (9, 10 in the non-join cases).

## 2. Junior-quality checklist

| Quality | Rating | Evidence |
|---|---|---|
| Follows instructions exactly | Partly | Instructions as scoped context items (2.1 #5) and lessons (0.9). An instruction given in chat lives only in the conversation summary; no rule turns it into a standing note. |
| Asks when unsure | Partly | Frame gap, expectation conflict and budget end all stop and ask (0.9). Only gaps in five named slots are detected by code. Doubt about a column's meaning or a join is left to the model. |
| Never states an unchecked number | Partly | Number-in-result check (0.7). It proves the number exists, not that it is the right number or correctly labelled. Matching rule (rounding, dates, counts in prose) is not defined. After one retry the outcome is not written. |
| Shows work | Met | Template (derived, assumptions, checks, as-of, not known), `explain` part, sure-or-not line built by code. |
| Keeps notes others can use | Partly | Steps are logged by code. Findings, quirks and assumptions need `note.add`, which is not in the reference recipe's tools. Who writes a quirk found mid-analysis is not written. |
| Does not repeat finished work | Partly | Prepared matches and "done before?" (0.5). Depends on a person keeping results; unkept work expires. |
| Learns from corrections | Partly | Lessons (J6). How a chat correction becomes a lesson, who confirms it, and how many lessons fit in the package are not written. |
| Knows and states its limits | Partly | "Not known" section, sure-or-not line. `cannot_answer` is undefined and contradicted by section 2. |
| Escalates what matters | Partly | Importance marks, "unexpected" list, review queue (0.9). All depend on people marking in advance; the design says so. |
| Safe with sensitive data | Not met | Read-only is solid (D1, 2.3). But masking is opt-in per column; masked columns can still be used in filters and grouping (2.3 step 8 covers select only); profile samples and uploads reach the model and the step log; no per-person data permission; kept answers are searchable project-wide. |
| Fast enough | Not shown | No latency target, no time-limit value, no step-time estimate. Each step is a model call; join checks add queries. |
| Any ordinary request without a new feature | Partly | "Adding a kind of request needs no code" (S5). But only 1 of 20 recipes is written, there is no fallback recipe, a recipe cannot hand over to another, and the tool list is fenced per recipe. |

## 3. Language-model fit

| Failure | Likelihood | Consequence | Cheapest guard |
|---|---|---|---|
| Wrong recipe picked among 20 with overlapping names (compare, trend, segment, why moved, reconcile) | High | Needed tool is missing; run ends at 15 steps or gives a thinner answer | Cut to about 6 recipes plus a general one; let the model call `recipe.switch` once; show the picked recipe to the person |
| Wrong table among similar ones | High in a 200-table source | Plausible wrong figure that passes every check | Prefer confirmed metrics and kept queries; require the answer to name tables and "one row is…"; code adds a line when a similarly named table with higher trust exists |
| SQL correct in form, wrong in meaning (filter, grain, status) | High | The main source of wrong answers; no check sees it | Code states the grain of the result; mandatory tie-out to a control total or metric when one exists; show the frame and filters back before a costly run |
| Warning line ignored | Medium | Fan-out or stale data reaches the answer | Code, not the model, writes "checks done"; an unresolved warning blocks `answer` until the model fixes it or the person accepts it |
| Package too small | Medium | Wide tables, long breakdowns and many lessons do not fit 800 and 1,500 tokens | Give lessons, events and failed expectations a named block with a cap; allow a larger step for explore recipes |
| Package too large | Low | Cost and slower steps | Measure, as 0.7 already says |
| Too many tools | Low per recipe | — | Keep the limit of ten |
| Tasks beyond 15 steps | Medium for cases 2, 5, 6 | Stops with no answer | On stop, code writes a hand-over (results so far, next step) and the person can grant more steps |
| Retrieval returns wrong or no items | Medium | Work is redone, or an old answer is reused wrongly | Show "why it matched" to the person; reuse of a kept answer needs matching period and as-of; build the test set before adding embeddings |
| Frame slots filled by guessing | Medium | Hidden assumption, no question asked | Each slot carries a source: stated, from metric, assumed. Assumed slots are printed by code under "assumptions" |
| Number check passed with the wrong number | Medium | False assurance | Answer cites result field handles (`r3.total`); code renders the value |

## 4. Internal consistency

| # | Problem | Where |
|---|---|---|
| 1 | Finish types disagree: three in 0.2; two in 2.1 #8; 2.2 step 3 sends "cannot answer" to `clarify` | 0.2, 2.1, 2.2 |
| 2 | 2.2 is still a fixed seven-step pipeline with "one retry"; 0.6 says it is a loop. Not rewritten | 0.6, 2.2 |
| 3 | 2.1 #3 says joins "only along" declared paths; 2.3 step 6 allows others with a warning | 2.1, 2.3 |
| 4 | `explain` part (0.7, 2.1 #9) is not one of the six template sections (0.2) | 0.2, 0.7 |
| 5 | "An empty section is refused" forces filler when nothing is unknown; not stated for `clarify` and `cannot_answer` | 0.2 |
| 6 | Tools named but not defined: `query.keep`, `metric.define`, `metric.query`, `note.add`, `query.track`, `finish`, `column.values` parameters versus deferred value matching | 0.2, 2.1, 2.4 |
| 7 | Stores disagree: 1.5 has "Verified examples" (not in 0.2); 0.2 has Calendar, Notes, Expectations, kept answers (not in 1.5) | 0.2, 1.5 |
| 8 | Attachment kinds use `saved_query` (elsewhere "kept query"), include undefined `flow`, and lack kept answer and expectation | 1.2 |
| 9 | `search_entry.kind` has no value for verified example or expectation | 0.8 |
| 10 | Undefined terms: subject versus source, importance (no column), proposal, lineage, owner of a question, minimum count value, batch runner versus scheduler, "layout" | 0.2, 0.9, 2.1 |
| 11 | Rules and table definitions live in HANDOFF.md, which 0.6 says is out of date | header, 0.6, 0.7 |
| 12 | The step package has no block for events, lessons, failed expectations or triggered knowledge, though 0.9 feeds all four | 0.7, 0.9 |
| 13 | The test set is "the only way to tune" but has no work item; the benchmark is deferred | 0.4, 0.7, 2.5 |
| 14 | 2.2 step 2 and 2.4 rely on value matching, which 0.4 defers | 0.4, 2.2 |
| 15 | 2.3 steps 4–5 need a table in the dictionary; a query over `r1` or a loaded file has none | 2.3, D3 |
| 16 | 19 of 20 recipes have a name and an output only. Not buildable | 0.2 |
| 17 | Per-join row counts "against the table's key": no method given for nested SQL or missing keys | 0.2, D4 |
| 18 | Scope of result names (`r1`): per run or per notebook; lifetime | 0.2, 0.8 |
| 19 | What the person sees (result table, warnings, picked recipe) is not described | 2.2 |

## 5. Over-building

Cut or defer without hurting the target:

- 20 recipes. Six cover the role: answer, explore, compare or explain a change, reconcile (including files), keep or track, write up. Plus one general recipe.
- "Change a tracked rule" as a recipe, and rule versioning with same-day double runs. Defer.
- Rows match in "done before?" (runs two queries per candidate). Defer.
- J9 sampling of kept things, the daily summary, history-proposed expectations. Defer until there is kept content.
- Importance marks at step 2 of the order. Nothing exists to rank yet.
- Pinned versus following attachments with part handles. Start with "following" only.
- Trigram search, `data.stats` histograms, "find unusual records", chart specs. Later.
- The feature-comparison columns in 2.1. They are research, not design.

Do not cut: frame, result checks, named results, compare, breakdown and match templates, keep, notes, questions, lessons, the test set.

## 6. Verdict

Built as written, this would be a careful, well-documented answerer of clear questions, not yet a really good general junior analyst. The core ideas are right: code computes and checks, results are named, answers carry assumptions and as-of dates, a person confirms. Three things hold it back. First, generality rests on 20 recipes of which one is written, with no fallback and no way to move between them, so an ordinary mixed request can land in a recipe without the tool it needs. Second, the checks catch form (join fan-out, nulls, freshness) but not meaning (wrong table, wrong grain, missing filter), and a warning does not block an answer; that is where a model fails most. Third, the note-taking and learning that define the target have no written path: who writes a quirk note, how a correction becomes a lesson, where lessons fit in the package. Sensitive-data handling is below what a bank would accept, and speed is not addressed.

**Score: 6 / 10.** The three changes that raise it most: (1) a general recipe plus one permitted recipe switch, with fewer recipes; (2) blocking, code-written checks and a mandatory tie-out to a control figure; (3) a defined write path for notes and lessons, with the test set as a work item before step 3.

### Ranked fix list

| # | Change to make in the design |
|---|---|
| 1 | 0.7: add a `general-analysis` recipe with the core tools; allow one `recipe.switch` per run; show the picked recipe to the person. |
| 2 | 0.2: reduce to about six written recipes; write each in the same YAML form as the reference recipe. |
| 3 | 0.7 and D4: an unresolved check warning blocks `answer`. Code writes the "checks done" section; the model cannot edit it. |
| 4 | 0.2: add a tie-out step. When a metric, kept query or expectation covers the figure, code compares and prints the difference; if none exists, the answer says "not tied to any control". |
| 5 | 0.2: every result summary states its grain ("one row is…") and duplicate-key count for the result itself, not only for joins. |
| 6 | 0.2: each frame slot carries a source (stated, metric, assumed). Code prints assumed slots under "assumptions". Ask only when a slot is empty or two readings change the result. |
| 7 | 0.2 and 2.2: define `cannot_answer` content (what is missing, nearest available, who to ask). Remove the `clarify` route for it in 2.1 #8 and 2.2 step 3. |
| 8 | 0.9: define the lesson and note write path. The model proposes a note or lesson with `note.add` in every recipe; the person confirms; cap lessons per package and add a block for lessons, events and failed expectations to the 0.7 table. |
| 9 | New section: sensitive data. Columns are masked by default until marked safe; masked columns barred from filters and grouping as well as select; uploads masked and expired; queries run with the person's data permissions; kept answers inherit them. |
| 10 | 0.4: add work item "test set: ten agreed requests per recipe" to step 2; add a latency target per step and per answer. |
| 11 | 0.7: answers cite result fields by handle (`r3.total`); code renders and rounds the value. Define what happens after the one retry fails. |
| 12 | 0.2 and 2.3: state that result names live for the notebook, are registered as temporary tables with columns, and pass check steps 4–5. |
| 13 | 0.7: on reaching the step limit, code writes a hand-over (results so far, open step) and the person can extend. |
| 14 | Rewrite 2.2 as the loop; fix 2.1 #3; align the store lists in 0.2, 1.2, 1.5 and the kinds in 0.8; define every tool with parameters in this document, not in HANDOFF.md. |
| 15 | `file.load` and `data.match`: add sheet and header choice, key normalisation (trim, case, leading zeros), numeric tolerance, and a count of unusable rows. |
