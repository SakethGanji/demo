# The general data analyst: the whole role, and how far the design covers it

Judged against `DESIGN.md` sections 0, 1.5 and 2 only. This replaces the scope of the earlier profile, which described only issue tracking.

## 1. The whole role

| # | Group | Activity | What the person does |
|---|---|---|---|
| 1 | Request | Find the real question | Asks what decision the number feeds, then restates the request as measure, population, period and grain |
| 2 | Request | Push back | Says when the data cannot answer, or when a different question would serve better |
| 3 | Know the data | Read the schema | Learns tables, columns, meanings and local words |
| 4 | Know the data | Learn the grain and keys | Works out what one row means and what identifies it |
| 5 | Know the data | Profile | Looks at nulls, distinct values, ranges and common values |
| 6 | Quality | Judge fitness | Decides whether duplicates, gaps, test records and late loads matter for this question, and says how they were handled |
| 7 | Query | Write and shape | Joins, filters, groups, pivots, windows; builds a result in stages |
| 8 | Query | Check the result | Counts rows before and after joins; ties one total to a known figure |
| 9 | Describe | Totals, top lists | Counts, sums, rankings |
| 10 | Describe | Distribution and rates | Median, percentiles, spread, shares; every rate with its denominator |
| 11 | Compare | Two periods or groups | Like for like: same definition, same length of period |
| 12 | Compare | Trend | A series over many periods, with seasons and incomplete periods handled |
| 13 | Segment | Segments and cohorts | Splits a population by attribute or by start date and follows each group |
| 14 | Reconcile | Two sources | Matches on a key; lists what is only in A, only in B, and where values differ |
| 15 | Investigate | Why a number moved | Rules out load and definition changes, then finds which parts explain the change |
| 16 | Investigate | Spot the unusual | Finds outlier records and sudden shifts nobody asked about |
| 17 | Define | Measures | Writes one agreed definition and uses it everywhere |
| 18 | Recurring | Reports and monitoring | Same tables every period; watches values against a limit |
| 19 | Ad hoc | Data pull | Produces a list of records to a specification and hands over a file |
| 20 | Ad hoc | Work with a supplied file | Loads a spreadsheet and joins it to database tables |
| 21 | Present | Table and chart | Picks the form that shows the point; labels units and periods |
| 22 | Present | Written summary with caveats | Answer first, then how it was derived, what is assumed and what is unknown |
| 23 | Review | Someone else's query or number | Reads the logic, reruns it, finds why two figures disagree |
| 24 | Record | Reproduce a past answer | Can show the exact query, data date and definition behind an old figure |
| 25 | Record | Document and hand over | Leaves notes, open items and a summary another person can pick up |
| 26 | Record | Not redo work | Looks for earlier answers first |
| 27 | Care | Sensitive data | Shows the minimum; masks or aggregates personal data; hides small groups |
| 28 | Care | Cost and time | Samples or estimates before running a heavy query |

## 2. Coverage

| # | Covered | Where | Missing |
|---|---|---|---|
| 1 | Partly | `clarify` finish; step 1 of the one recipe shown | No fixed question frame (measure, population, period, grain, purpose). Clarify exists to resolve a term, not a purpose |
| 2 | Yes | `cannot_answer` | |
| 3 | Yes | Dictionary, aliases, D2 | |
| 4 | No | | The dictionary has no "one row is…" line and no key. The "duplicate keys" result check has nothing to check against |
| 5 | Yes | `data.profile` | No percentiles or histogram stated |
| 6 | Partly | Result checks, freshness, notes | No stored known quirks per table (test accounts, double loads) fed into every answer |
| 7 | Partly | `sql.check`, `sql.run` | One statement, one retry. A later query cannot read an earlier result. Joins only along declared paths (2.3 step 6) block exploration and reconciliation |
| 8 | Partly | Three appended lines | No reference total; no row count per join stage |
| 9 | Yes | Query | |
| 10 | No | | No statistics tool; nothing forces a denominator |
| 11 | Yes | `data.compare` | No like-for-like guard (part period against full period) |
| 12 | Partly | Query; tracked points | No trend template; no calendar; `tracked_point` holds one value, not a series by group |
| 13 | Partly | `data.breakdown` gives segments | No cohort template |
| 14 | Partly | `data.compare` by source | Compares totals only. No key-level match, and the join rule may refuse it |
| 15 | Yes | `data.breakdown`, D11 | No "rule out load and rule change first" step; no rate or mix split |
| 16 | Partly | 0.6 item 2 | Only on tracked history, and not core. Nothing for outlier records in a table |
| 17 | Partly | Metrics store (1.5, 2.1 row 4) | No work item in 0.1. 0.9 says "Keep", so a definition could live in three places: metric, kept query, tracked measure |
| 18 | Partly | Track, batch runner | A report is a table; a point is one number. No report object |
| 19 | No | | No export, no row-limit path for large pulls, no approval for record-level output |
| 20 | No | | Files can be attached and stored, not queried |
| 21 | Partly | Chart is 0.6 item 4 | Not core; no chart-choice rule |
| 22 | Partly | `explain` part | No fixed answer layout; caveats are not required fields |
| 23 | No | | `sql.check` checks safety, not meaning. No recipe |
| 24 | Partly | Run steps, query versions | Steps deleted after 90 days, one-off queries after 7. Data date kept only on tracked points |
| 25 | Partly | `note` table, notebook brief | No handover summary tool |
| 26 | Yes | 0.2 search | Covers kept and tracked queries only, not past answers or notes |
| 27 | Partly | Masked and hidden columns | No small-group rule; stored result files hold raw rows with no stated access or lifetime rule |
| 28 | Partly | Time and row limits, `EXPLAIN` | No estimate before running; no sampling |

Count: 7 yes, 16 partly, 5 no.

## 3. Is the design general or still shaped around issue tracking?

**Verdict: general in its headline, issue-shaped in its detail.** Section 0.9 names six sound parts, but it generalises by renaming ("where it says issue, read tracked query"). The core work list, the only written recipe, the search and the storage still assume the unit of work is a scalar count that is saved and rerun. Most analyst work is a one-off, multi-step answer that ends in a table, a chart and a paragraph.

| Where | Wording | Why it does not generalise | General form |
|---|---|---|---|
| 0.1 D6–D10 | Five of eleven items are keep, track, search, batch, history | Half the core serves recurrence; presenting, statistics, files and export have no item | Add core items for multi-step results, statistics, export, charts |
| 0.1 D10 | "first seen, last seen" | Issue language | "A series over time for any tracked value" |
| 0.2 | "Rows: compare the key values returned… same records affected" | Only meaningful for lists of bad records | Keep for record lists; for other work match on measure, tables and filters |
| 0.2 | Search runs "over kept and tracked queries" | Past answers, notes and definitions are not searched | Search every kind in `search_entry` |
| 0.7 | Only recipe written out is `done-before`: "describes a data problem" | The model for all recipes is the issue one | Write out "answer a question" as the reference recipe |
| 0.7 | Prepared matches: "issues, screens, columns, notes" | Issues named; metrics and past answers not | "Definitions, columns, kept queries, past answers, notes" |
| 0.7 | Result checks are three fixed lines | Fit a count over one table | Checks chosen by result shape (aggregate, list, series) |
| 0.6 item 2 | Unusual values "on tracked history" | Detection only for what is already tracked | A statistics tool usable on any column or series |
| 0.8 | "column dictionary, issues, kept queries"; "aliases on columns and issues" | Old names | Tracked queries, metrics |
| 0.8 | `search_entry.kind` list | No metric, example, table, result or file kind | Add them |
| 0.9 | `tracked_point(… value …)` | One number per run; no breakdown by branch, no table | Add an optional `dims` column, or store the result handle |
| 0.9 | Issue "status open or closed"; one `status` for all kinds | Measures and checks do not open and close | Status values per kind |
| 0.9 | "Define a measure everyone uses: Keep" | Conflicts with the metric table in 1.5 and 2.1 | One home: the metric; kept and tracked queries point to it |
| 0.9 | "Reconcile two sources: compare by source" | Totals only | A key-level match template |
| 0.9 | Last paragraph: "read `tracked_query`…" | The rename is a footnote; sections 1, 2 and `HANDOFF.md` still say issue | Do the rename in the text |
| 2.1 | "already in our design: tracked issues" | Old name | Tracked queries |
| 2.2 | Seven steps, one query, "one retry" | A single-question pipeline | A loop: plan, query, check, build on the result, answer |
| 2.3 steps 1, 6 | "exactly one statement"; joins only on `join_path` | Blocks staged work, uploaded files and reconciliation | Allow named earlier results as inputs; undeclared joins allowed with a warning and a row-count check |
| 2.5 | Gold question and SQL | Tests question answering only | Ten cases per recipe, as 0.7 already says |

## 4. Missing general capabilities, ranked

| # | Capability | Simplest way to add | Who |
|---|---|---|---|
| 1 | Later query builds on an earlier result | Every stored result gets a name (`r3`) and is readable as a table in the same read-only session. No write to the source | Code |
| 2 | Grain and double counting | Two dictionary fields per table: "one row is…" and key columns. `sql.run` reports row count before and after each join against them | Person fills, code checks |
| 3 | The real question | One question frame in every recipe: measure, population, period, grain, purpose. Empty slot means clarify; filled frame is shown in the answer | Model fills, person confirms |
| 4 | Statistics beyond counts | One tool `data.stats`: count, mean, median, percentiles, spread, histogram buckets; rate returned with numerator and denominator | Code |
| 5 | Written answer with caveats | One answer template: answer, how derived, assumptions, checks, freshness, not known. Empty sections are refused | Model writes, code enforces |
| 6 | Time handling | One calendar table (day, business day, month end, reporting period) and one rule: every answer states period, time zone and as-of date. Incomplete periods flagged | Code and person |
| 7 | Too small or too uncertain to report | A minimum-count setting. `data.stats` and `data.compare` mark results below it; the answer must say so or withhold | Code |
| 8 | Uploaded files | Load CSV or Excel into the session as a temporary read-only table, profile it on load | Code |
| 9 | Export | One tool `result.export(handle, format)`; writes a draft file, logged, masked columns removed, limit on record-level output | Code, person keeps |
| 10 | Charts | Move 0.6 item 4 into core: chart spec over a result handle | Model picks, screen draws |
| 11 | Reconciliation at key level | One template `data.match(a, b, key, compare[])`: only in A, only in B, differing | Code |
| 12 | Review an existing query | One recipe: explain in words, run the checks, rerun, list differences from a stated definition | Model, with code checks |
| 13 | Reproduce a past answer | A kept answer stores its query versions, data as-of and result handle, and is exempt from the 90-day delete | Code |
| 14 | Large results | Result summary by code: shape, first rows, per-column statistics. The model never pages through rows | Code |
| 15 | Cost and runtime | `sql.check` returns estimated rows scanned; over a limit, run on a sample first | Code |
| 16 | Sensitive data | Small-group suppression in aggregates; access and lifetime rule on result files | Code, person sets policy |
| 17 | Trend and cohort | Two more templates beside compare and breakdown | Code |
| 18 | Table quirks | Note kind `quirk` on a table, always included in prepared matches for that table | Person writes, code feeds |

## 5. Recipes a general analyst needs

| Recipe | When it applies | Produces | In design? |
|---|---|---|---|
| Answer a question | A one-off figure or list | Answer with query and caveats | Yes |
| Explore or profile a table | New or unfamiliar data | Profile and draft dictionary notes | Yes |
| Compare two periods, groups or sources | "A against B" | Values, difference, per-group rows | Yes |
| Find out why a number moved | A change needs explaining | Ranked contributors, after load and rule checks | Yes |
| Done before? | A question may already be answered | Matches with status and history | Yes |
| Track over time | A value should run on a schedule | Draft tracked query | Yes |
| Change a tracked rule | A definition changes | New version with overlap run | Yes |
| Explain a column, table or past result | "What is this?" | Plain explanation with source | Yes |
| Trend over time | "How has this developed?" | Series, chart, incomplete periods marked | No |
| Describe a distribution | "What is typical, what is extreme?" | Statistics and histogram | No |
| Segment or cohort | "Which groups behave differently?" | Table by segment or start period | No |
| Reconcile two sources | Two figures should agree | Unmatched and differing records | Partly (inside compare) |
| Data quality review | Before relying on a table | Findings list by column | No |
| Find unusual records or values | Open-ended scan | Ranked list with reason | No |
| Define a measure | A figure needs one meaning | Draft metric | No |
| Build a recurring report | Same tables every period | Kept set of queries with a layout | No |
| Data pull and export | Someone needs the records | File plus specification | No |
| Analyse an uploaded file | Data arrives as a spreadsheet | Profile, joins to tables, answer | No |
| Review a query or number | A second opinion is asked | Explanation, checks, differences | No |
| Write up or hand over | Work is passed on | Summary built from stored records | No |

Eight exist, one partly, eleven are missing. Each is a recipe plus, at most, one tool from section 4.

## 6. What must stay out of the model's hands

| Code computes | Fed to the model as |
|---|---|
| All arithmetic: sums, differences, percent change, shares | Named fields in the tool result; the model copies, never calculates |
| Rates | Numerator, denominator, rate, in one row |
| Statistics: median, percentiles, spread, outlier limits | One line per column |
| Sample size and "too small" | A flag and the count |
| Sampling | Code picks the sample and states its size and method |
| Row counts through joins, duplicate keys | One warning line, only when something is wrong |
| Period boundaries, business days, time zone conversion | Resolved dates shown back: "last month = 1 to 30 November" |
| Rounding and units | Already formatted values |
| Ranking and top lists | Top rows plus "and n others totalling x" |
| Reconciliation matching | Three counts and five example rows each |
| Jump detection | Flag, expected range, actual value |
| Chart values | The model gives only a chart spec over a handle |
| Number check on the answer | Reject and retry, as designed |
| Masking and small-group suppression | Values already removed before the model sees them |

## 7. What the earlier narrow profile got right and should be kept

- Check the result, not only the query.
- Freshness and table size beside every figure.
- Rule changes: versions, an overlap run, a marker on the history.
- Notes, decisions and assumptions in one table.
- Confirmed against assumed, visible in every answer.
- "Cannot answer" as a proper finish.
- Learning local words as aliases, proposed as drafts.
- Open items with an owner.
- Handover summary built only from stored records.
- The list of where a bot is weaker than a person: it knows only what is written down, and a query can run and still be wrong in meaning.
- The rule: the bot proposes, a person keeps.
