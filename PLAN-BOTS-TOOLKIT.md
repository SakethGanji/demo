# Bot toolkits: reviewed tool lists and the plan

> **Consolidated in `PLAN-MASTER.md`.** That file is the single plan; where it and this file disagree, it wins.

Five reviewers walked real requests through the tool calls in `PLAN-BOTS-BACKEND.md` sections 14 to 16,
against the stores in `PLAN-BOTS-FLOW.md` section 12. Three took one bot each (eight requests per bot from
different kinds of user), one looked at adding use cases and handoffs, one at infrastructure.
Nothing was run; these are paper walks, plus a read of the engine and jobs-service code.

Where this document and BACKEND 14 to 16 disagree, this one wins.

## 1. Verdict

- The idea holds: each bot is a toolkit (tools, stores, change checks, screen parts) built for one kind of work.
- The tool lists in BACKEND 14 do not. They were written before the stores were revised and cannot reach
  most of them. Every bot failed several of its eight requests.
- Single-bot use cases can be added as a manifest once the shared half is built. Cross-bot ones cannot yet:
  three pieces are missing (bindings between subjects, a chain record, fixed routing).
- The infrastructure can grow, but the plan assumed a job queue, resumable runs and a step-by-step browser
  session. None of the three exists in the code today.

## 2. Problems every bot shared

| Problem | Fix |
|---|---|
| Tools return too much, or an unknown amount | Every result is bounded: a first page, a total, a "cut off" flag and a handle to the rest |
| The model can copy or compare numbers by hand (summaries, `table.add_rows`, difference rows) | Platform tools do the copying and comparing; free text may only reference values, e.g. `{run:12.total}`, and any other digit is rejected |
| One `finish.*` per request, seven separate tools | One `finish(parts[])` with typed parts, so "answer and save" is one card; plus a partial ending with a resume token |
| 12-call cap in 14.1, 40 steps in 15.6 | Budget (steps, minutes, tokens) comes from the use case and is checked every step |
| Tools granted per bot | Tools granted per use case: 8 to 12 visible at a time |
| Three tools that all "find things" | One search and one get per bot |
| Follow-ups lose earlier tool results | A thread carries result handles forward |
| `handoff.input` and `handoff.propose` named in section 16 but in no tool table | Added to the shared list below |

## 3. Shared tools (every bot)

| Tool | Does |
|---|---|
| `finish(parts[])` | Ends the run. Parts: answer, explain, open, track, build, run, clarify, refuse, partial |
| `handoff.input` | Reads the object version handed to this run |
| `handoff.propose` | Checks an object against another use case's `accepts`, lists missing fields, creates a proposal a person confirms |
| `binding.get` | Reads project-level links: process step to site flow, rule to table and column, handbook term to column to screen label |
| `table.*` (create, read, add rows, alter) | Generic tables; `table.read` capped at 50 rows with a total |
| `workflow.*`, `app.*` | Loaded only when the request is a build |

## 4. Data analyst toolkit

What broke in the walks: no tool reads a definition, so "failed" is guessed from sample values; a one-to-many
join double-counts silently; nothing compares two results; nothing reads a past run, so "yesterday it was 312"
cannot be explained; the model retypes rows to fill a table; a plain definition cannot be returned as an answer.

| Tool | Returns | Writes |
|---|---|---|
| `catalog.search` | Top 10 typed hits (metric, query, example, column, table, note) with "10 of N" | no |
| `catalog.get` | One definition and what depends on it | no |
| `schema.describe` (up to 3 tables) | Columns with meaning, unit, code values, an "undocumented" flag, join paths with one-or-many, last load time | no |
| `column.profile` | Platform-computed nulls, distinct count, top values, min and max | no |
| `query.run` | Run handle, total rows, first 20 rows, column totals, data-as-of, and warnings (join fan-out, stale table, unusual volume, undocumented column, unknown code value) | logs a run |
| `run.read` | A filtered page of a stored result | no |
| `run.compare` | Added, removed and changed rows, and whether the query version or the data date differs | no |
| `run.to_table` | Rows copied by the platform into a table | draft |
| `query.save` | New version, golden-case result, reconciliation to known totals, old/new difference | draft |
| `knowledge.propose` | A draft metric, column meaning, join path, table note, example, golden case or known total | draft |
| `check.plan` | An alert built from a fixed template: query, condition, schedule, who to tell | proposal |

Dropped: `query.search`, `query.get`, `fact.search`, `table.list`, `links.dependents` (replaced by `catalog.*`),
`query.new_version` (merged into `query.save`), `note.save` and `fact.propose` (merged into `knowledge.propose`).

Two additions the review forced:
- A "document this dataset" use case. The stores are empty on day one; without it the bot guesses anyway.
- Metric definitions exposed as views a query can select from. Otherwise a definition is a note the model may ignore.

## 5. UI tester toolkit

What broke: actions had no element handle, so the model named targets from memory; no sign-in role, so a
maker-checker flow is impossible; no wait, no assert, no test data, no baseline or difference tool; no way
to report a finding with evidence; no environment or build, so "validate the release" cannot be expressed;
a site never seen before has no honest outcome.

| Tool | Returns | Writes |
|---|---|---|
| `session.start` (role, environment) | Session, build seen, landing verdict (ok, sign-in page, error), first observation. The platform runs the sign-in recipe; up to 2 sessions per run | no |
| `page.observe` | Matched screen and state, at most 80 elements as `{handle, role, name, value, enabled}`, tables as header plus 5 rows plus a count. No picture goes to the model; one is stored | map, by the platform |
| `page.act` (handle, verb, value) | What changed, the resulting state, which locator worked. A handle from an older observation is rejected | transitions |
| `page.wait` | Met or not, up to 30 seconds | no |
| `page.check` | Pass or fail computed by the platform, the actual value, an evidence id | recorded as an assertion |
| `nav.goto` (state or flow) | The platform replays the known route and checks each step; returns where it stopped | no |
| `site.outline`, `site.get` | The map, with "shown X of Y" | no |
| `data.setup` | Named values from a kept recipe; cleanup runs at the end | test data |
| `flow.save` | A flow draft built from logged steps, not retyped | draft |
| `test.save` | A test draft; checks come from `page.check` | draft |
| `test.run` (tests, environment, role) | Per-test result and a first sorting of failures. No model | run |
| `diff.get` (since date, build or baseline) | Elements added, removed, renamed; tests affected | no |
| `finding.report` | A finding with expected, actual, steps and evidence | draft |

Dropped: `browser.open`, `browser.read`, `site.path` (it invited clicking from memory), `test.explain`.

Purpose is set by the use case, not by new tools. Production validation is the same toolkit with fill and
submit removed. A person records sign-in and test data recipes once; the model never writes a sign-in.

In for the PoC: same-origin frames, a single popup, upload from fixtures, download as "file arrived",
one-time codes from an authenticator. Out: cross-origin frames, canvas and PDF viewers, SMS or push codes,
captcha, waits over 30 seconds, infinite scroll, drag and drop.

## 6. Process analyst toolkit

What broke: a plain compare request used more than 12 calls; the model wrote "expected / found" itself with
no quote check; "every place the 500 limit appears" cannot be proven and a text search misses "five hundred",
50000 cents and named constants; a kept process cannot be read back; nothing shows what changed in a
re-uploaded handbook; a document-only subject reports "no differences" as if all were well; a 300-page
document does not fit the loop.

| Tool | Returns | Writes |
|---|---|---|
| `source.list` | Sources with rank (which wins), version, status, changed-since flag | no |
| `source.changes` | Sections and code units added, removed, changed, and everything that cites them | no |
| `outline` | Child headings or file contents with size, read or not, "N not shown" | no |
| `find` (ranked or exhaustive) | Hits with a total and a cut-off flag; numbers normalised, aliases applied | no |
| `read` (ids, size cap) | Text with positions and version | marks coverage |
| `code.refs` | Where a value is defined, who reads it, where it comes from (code, config, database, switch, unknown) | no |
| `claim.add` (up to 20) | Accepted, or rejected with a reason. The platform requires the quote to match word for word and the value to appear inside the quote | draft |
| `claim.search` | Claims with quotes | no |
| `rule.compare` | Differences written by the platform, rulings applied, claims with no counterpart | draft |
| `process.get`, `process.save` | The graph; on save, checks for dangling steps, one-exit decisions, steps with no claim | draft |
| `coverage.report` | Read and unread per source, tables and images skipped | no |

Reading in sources is a platform job, not a tool. Bulk extraction over a large document is a fixed job that
makes one call per section, not agent steps. Sources and rules belong to the project, not to one subject.
Rulings and source rank are set by a person only.

Dropped: `doc.*` and `repo.*` (merged into `outline`, `find`, `read`), `table.add_rows` for differences,
`fact.propose` for this bot.

Tables inside documents must not be dropped quietly; bank limits live in them. Either read them with their
headers or list them in coverage as not read. Scans, images, cross-repository chains and run-time values
are out for the PoC and reported as unknown.

## 7. Adding a use case

Today it takes code: the catalogue has no `accepts`, `produces` holds display text, tools and budget are
per bot, and the subject kinds are hard-coded in the route and the screen. Target: one manifest file.

```
id, version, bot, title
aliases[], test_requests[]        also the routing test set
subject_kind
accepts[{type, schema_version, count}]
produces[{type}]
bindings_required[]               e.g. process step -> site flow
tools[]                           subset of the bot's toolkit
budget{steps, minutes, tokens, resumable}
playbook                          short text, versioned
outcomes[]                        allowed finish parts
settings_schema                   the form is generated from this
golden_cases[]
```

When more than a manifest is justified:

| Add | Only when |
|---|---|
| A tool | A new way to observe, or a computation the model must not do. Never for a new phrasing |
| A store | The thing is reused across requests, compared for change, or linked to by part |
| A type | It comes with a schema, a screen part, a difference view and a parts function |
| A screen part | A new type; a use case on existing types adds none |

Ten future use cases were tried. Three fit as a manifest only (weekly metric with alert, handbook v7 against
v8, data anomaly traced to a rule). Four need a new type, tool or binding. Three do not fit at all yet:
checking 25 sampled accounts on screen (needs "for each"), release validation across all three bots (needs
several inputs and one combined verdict), reconciling two datasets (a request is tied to one subject).

## 8. Handoffs and routing

"Typed outputs, no coordinator bot" is not enough by itself. Walking two three-step chains showed: nobody
decides which site implements a process; a half-finished step has no status; a step cannot take two inputs;
a 7-day result expires under a chain built on it.

Three additions, none of them a bot:

- **Chain runner.** A small state machine with no model: `chain_runs` and `chain_steps`, statuses
  (waiting for confirm, running, done, partial, failed, skipped), "for each" and "join" steps, resume from
  a step, a "stale, upstream is v3" flag, one chain view on screen. A person still confirms each next step.
- **Bindings.** A project-level store: process to site flow to dataset, and handbook term to column to
  screen label. The glossary moves here from the Process analyst.
- **Routing funnel.** Subject kind picks the bot; the loaded object's type filters use cases; a word search
  over aliases and test requests gives 3 to 5 candidates; the model chooses among those or asks. The card
  shows "Handled as: X · change". Every manifest's test requests run as a routing check on each change.

Also: `rule` and `finding` become handoff types; `difference-list` gets one shape; a handed-over thing must
be a kept object version, not a raw run.

A fourth bot supplies its own subject kind, tools, stores, outline, change check, runner, types and screen
parts, and gets the loop, envelope, links, drafts, routing, chain runner and builders free. Blocking that
today: hard-coded subject kinds, a brief that assumes tables and columns, an answer card that assumes query
runs, two workflow nodes named for specific bots, and document reading that sits inside one bot.

## 9. Infrastructure

| Load | What limits it | Where it bends |
|---|---|---|
| A person waiting (5 to 30 s) | Model speed and quota, then the single engine process | Around 50 users: one slow source query is felt by everyone |
| Long runs (site walk, ingest) | Browser memory; tokens | The jobs service runs 2 jobs at once today |
| Scheduled re-runs, no model | Browsers, the bank's source database, evidence storage | Bends first. 1,000 kept tests is about 8 browser-hours a day; 10,000 queries queued on one source do not fit a day if they are slow |

What the code lacks against what the plan assumed:

| Need | Today | Smallest fix | When |
|---|---|---|---|
| Job queue | None; work runs inside the API process | A `runs` table that a worker loop claims from | PoC |
| Step-by-step browser session | None; a job is a whole script | Session endpoints on the jobs service: start, act, read, idle timeout | PoC, largest hidden item |
| Run state that survives a crash | None | `runs` plus append-only `run_steps`, written before each tool runs | PoC |
| Cancel and budgets | In-process only; hard-coded | A cancel flag and budget fields checked between steps | PoC |
| Token accounting | Not stored | Token columns on `run_steps`, tagged by reason | PoC |
| Limit per source database and per site | None; schedules fire together | A per-source limit and spread-out schedule times | PoC for the limit |
| Resume | None | PoC: end as "partial, press continue". Later: re-sign-in and replay the recorded path | Later |
| Evidence cleanup | Jobs data never deleted | Nightly delete by age; video only on failure | Pilot |

Data rules: full tool results, screenshots and recordings go to files behind one file-store interface, with
only a summary and a path in Postgres. Never store a row per element per run; keep current elements and
changes. Keep trend points and alert snapshots forever, result rows for 30 days, ad hoc results for 7.

Token rules: handles instead of payloads; only the latest page in full, older steps as one line each; hard
caps in the gateway; a stable prompt prefix so it can be cached; a smaller model for routing and extraction.
A 40-step walk that resends its history costs hundreds of thousands of input tokens, so this is not optional.

Stages: PoC on one box with a background worker and 2 browsers. Pilot with the worker as its own process
and 4 to 8 browsers. Wider use with a browser pool, object storage and per-team quotas. To avoid a rewrite,
decide now: no run state in worker memory, a project id on every row, sessions addressed by id.

## 10. Build order

| Step | Build | Proves |
|---|---|---|
| 0 | Reconcile the documents: BACKEND 14 to 16 rewritten to match this file and FLOW 12 | One source of truth |
| 1 | Shared half: envelope, `runs` and `run_steps`, tool gateway with caps and budgets, `finish(parts)`, manifest loader, routing funnel, token logging | The loop |
| 2 | Data analyst toolkit on the IVR subject, starting with "document this dataset" | One bot end to end |
| 3 | Add two more use cases by manifest only (weekly alert; one other) | The manifest claim. Any other file touched counts as a failure |
| 4 | Browser session spike: 40 actions on one held session, two roles at once, kill and replay | The UI tester is buildable |
| 5 | UI tester on one named flow recorded by a person | Second bot |
| 6 | Bindings and the chain runner, with one handoff (process to test) | Cross-bot |
| 7 | Process analyst: claims, quote check, platform compare, coverage | Third bot |

## 11. Cheap tests that decide go or stop

| Question | Test | Pass |
|---|---|---|
| Does the model invent numbers? | 30 requests; count digits in free text that trace to no result cell | Zero |
| Does it catch wrong SQL? | Seed a one-to-many join and an undocumented code column | A warning or a question every time |
| Does it duplicate definitions? | One metric asked in 10 wordings | At most 1 new saved query |
| Can it explain a changed number? | Change the data, then the query version | The card names the right cause both times |
| Can screens be told apart? | Hand-label 30 observations from the demo site | 90% agreement |
| Is an observation small and usable? | Act on row N of a table, 20 times | 20 of 20 |
| Do recordings replay? | 3 model-free replays with fresh test data | 3 of 3 before a test can be kept |
| Is change detection quiet? | Same suite twice on an unchanged build, then change one label and remove one button | Empty, then exactly 2 items |
| Are claims read correctly? | Hand-label 30 claims | Measure before building compare |
| Does compare find real gaps? | Plant 10 known differences; delete one check from the code | Found against false counted; the deleted one reads "missing", not "clean" |
| Do runs survive a restart? | Kill the engine mid-run | "Interrupted, continue", not a spinner |
| Is the source database safe? | Schedule 200 queries in the same minute | Queued, not fired together |

## 12. Covering the cases that did not fit

Three kinds of request did not fit the first design. Each gets a planned answer so nothing is left open.

| Case | Example | Planned answer |
|---|---|---|
| Do the same thing for many items | Check 25 sampled accounts on screen | A "for each" step in the chain runner. Each item is its own small run with its own budget; the chain collects results and shows "22 passed, 3 failed". Capped at 50 items for the PoC |
| Several inputs, one verdict | Release validation across process, tests and data checks | `accepts` allows several inputs. A "join" step waits for all of them. A new type `verdict` lists each part with its status and coverage, and its own screen part. A release or build id is carried by the chain |
| More than one subject in a request | Reconcile two datasets; process plus the site that implements it | A request has one main subject and optional extra subjects, taken from bindings or picked by the person. Tools take a subject argument. Comparing two results is `run.compare`, already planned |
| A site never seen before | "Here is a new address, tell me what is there" | A "map this site" use case: a person records sign-in and one walk in take-over mode; the bot observes and names screens. Free exploration stays out |
| A subject with nothing documented | A dataset on day one | The "document this dataset" use case. Answers on undocumented columns carry a visible warning |
| Only one side exists | A handbook with no code | Coverage says "code side: no source". The outcome is an explanation or a process, never "no differences" |
| A question with no data behind it | "How are we doing on complaints?" with no complaints table | Clarify with options, or refuse saying what was searched and not found |
| A plain definition question | "What does code 7 mean?" | An `explain` part that cites a dictionary entry or a section, with no run needed |
| A follow-up or correction | "No, exclude closed accounts" | Same thread; earlier results are available by handle |
| "Why did the number change?" | 312 yesterday, 298 today | `run.compare` names the cause: data date, query version, or both |
| A long job | Site walk, 300-page ingest | A run with progress, cancel and "partial, continue". Bulk extraction is a fixed job, not agent steps |
| Something upstream changed | Handbook v8, query v3, a screen changed | Dependents are marked "needs review"; a chain shows "stale"; a new handoff covers only the changed parts |
| A step fails or half-finishes in a chain | 9 of 14 steps tested | Status "partial" with coverage; the next step runs on the subset only if a person confirms |
| A use case that needs something new | Accessibility check | Follow the rule in section 7: a new tool only for a new way to observe. Expected and allowed, but counted |
| A request no use case matches | Anything else | A default "free question" use case per bot with the read-only tools, or clarify with the nearest candidates |
| A fourth bot | API tester, Document reviewer | Remove the five hard-coded assumptions in section 8 during step 1, and move document reading to a shared library |

## 13. Types that can be handed over

Replaces the list in BACKEND 16.1. Every type has a schema version, a screen part, a difference view and a
parts function. Only kept object versions are handed over.

| Type | Produced by | Accepted by |
|---|---|---|
| `metric` | Data analyst | Data analyst |
| `saved-query` | Data analyst | Data analyst, workflows |
| `result` (a kept run) | Data analyst | UI tester (sample to check), Process analyst (evidence) |
| `table` | any | any, apps |
| `screen-flow` | UI tester | UI tester, Process analyst |
| `test-suite` | UI tester | UI tester, workflows |
| `test-result` (a kept run) | UI tester | Data analyst (what the tests left behind) |
| `finding` | UI tester, Data analyst | Data analyst (count affected), Process analyst |
| `process` | Process analyst | UI tester (steps to test), Data analyst (steps to evidence) |
| `rule` | Process analyst | Data analyst (count violations), UI tester (edge values) |
| `difference` (a pair of claims) | Process analyst | UI tester, Data analyst |
| `verdict` | chain runner | people |

## 14. Use cases planned, per bot

All are a manifest on the toolkits above unless marked.

| Bot | Use cases |
|---|---|
| Data analyst | Document this dataset · Answer a question · Explain a column or code · Compare two periods · Explain a changed number · Save and version a query · Weekly figure with alert · Reconcile to a known total · Pre-fill a tracker from a result · Count violations of a rule (needs binding) · Count customers affected by a finding (needs binding) · Reconcile two datasets (needs extra subject) |
| UI tester | Map this site (person-led) · Walk and document a flow · Propose tests for a flow · Run kept tests · Validate a release (read-only) · Scheduled smoke check · Reproduce a reported issue · What changed since a date or build · Maker-checker flow (two roles) · Flow needing test data · Check a screen against a process (needs binding) · Check sampled accounts on screen (needs "for each") · Accessibility check (needs one new tool) |
| Process analyst | Explain a process · Map a process from documents · Compare handbook with code · Find every place a rule appears · What a handbook update affects · Compare two versions of a document · Turn a process into test steps (handoff) · Turn a rule into a data check (handoff) · Trace an anomaly to a rule |
| Chains | Process to tests · Rule to data check · Finding to affected customers · Data sample to screen check · Release validation (all three, one verdict) |

## 15. Tables to plan for

| Group | Tables |
|---|---|
| Kept things | `objects`, `object_versions`, `links` |
| Work | `runs`, `run_steps`, `threads` |
| Catalogue | manifests as files, loaded and checked at start; `usecase_versions` for what a run used |
| Cross-bot | `bindings`, `handoffs`, `chain_runs`, `chain_steps` |
| Data analyst side tables | column dictionary, join paths, freshness and volume, result rows |
| UI tester side tables | screens, states, elements and locators, transitions, baselines |
| Process analyst side tables | sources, sections, code units, claims, coverage |
| Files, not Postgres | screenshots, recordings, full tool results, original documents |

## 16. Second review: decisions that close the gaps

Four more reviewers read the plan cold: a plain-terms explainer, a sweep of 40 requests from twelve bank
areas, a test of every bot-to-bot combination, and a sceptical stakeholder. They found contradictions and
holes. Each is settled here; where this section disagrees with an earlier one, this section wins.

### 16.1 Contradictions settled

| Was unclear | Decision |
|---|---|
| Seven cards, one `finish.*`, or nine parts | One `finish(parts[])`; nine part kinds |
| 12 calls or 40 steps | Budget per use case. Defaults: 15 steps for a question, 60 for a walk |
| A request that is two use cases ("answer, and alert me weekly") | The router may pick a use case plus follow-on parts from the same bot; the card also offers computed "next steps" |
| Is an alert, workflow or app a kept thing | Yes. `alert`, `workflow` and `app` are types in the envelope, so they can be pinned and go stale |
| Who runs scheduled things | The existing workflow engine's scheduler, through the new `runs` queue with a per-source limit |
| No tool saves a rule or a Data analyst finding | `rule.save` for the Process analyst; `finding.report` moves to the shared tools |
| Runs are evidence, yet a result is handed over | A person "keeps" a run; that creates a `result` object pointing at it, exempt from deletion |
| `table.add_rows` | The model may add rows only through `run.to_table` or with text a person typed; never numbers of its own |
| Chains starting by themselves | Not in the PoC |
| Step 6 hands over a process before the Process analyst exists | Step 6 uses a hand-written process. The browser spike moves to run alongside step 1 |
| Personal data in samples | Columns marked sensitive are masked before any row reaches the model |
| A rejected digit | One retry with the reason, then the run ends "partial". Dates and ids copied from the request are allowed |
| Searching before the model starts | The platform searches the request text against kept things and puts the hits in the first prompt |
| How long things live | Drafts 30 days, threads and run steps 90 days, anything kept or referenced by a chain: until discarded |
| "Needs review" against "stale" | Needs review: a source it reads changed. Stale: something it was built from has a newer version |
| Two people on one subject | Two drafts from the same parent are allowed; the second keep shows the difference and asks. Test sign-ins are booked per run |
| Two projects in one request | Out. Things are shared by copying a kept version into the other project |

### 16.2 Bindings, specified

A binding says "this is the same thing over there": process step to screen flow, rule to table and column,
handbook term to column to screen label, dataset to site. Each has an environment (test or production) and
is a versioned object. `binding.propose` drafts one with evidence; a person confirms on a small form.
`handoff.propose` reports a missing binding and opens that form.

### 16.3 Chains, specified

- A chain is a manifest too: aliases, test requests, steps as use-case ids, required bindings, and for a
  join the rule that combines results (for example "any failed part fails the verdict; partial is shown as partial").
- Chain manifests sit in the same routing funnel. When a request matches one, the platform shows a **plan
  card**: the steps, the subjects, any missing bindings. One approval starts it; each step still asks before it runs.
- Step kinds: single, fork (one thing to two bots), for each, join.
- A chain carries a context: environment, build, period and data-as-of date. Every step reads it.
- For each: an item is a pinned row reference; `sample.draw` picks items with a recorded seed; one
  confirmation covers the batch; flows take parameters; the collected output is a typed result.
- After any run the card lists possible next steps, computed from what was produced, who accepts it, and
  which bindings exist. No model decides this.
- A broad request with no subject open ("check refunds are working") is looked up through bindings to its
  process, site and dataset, then matched to a chain or answered with 3 to 5 options.

### 16.4 Who accepts what (replaces section 13)

| Type | Made by | Data analyst accepts | UI tester accepts | Process analyst accepts |
|---|---|---|---|---|
| `metric` | Data | yes | to check a figure on screen | to check against the handbook |
| `saved-query` | Data | yes | | |
| `result` | Data | compare, reconcile | sample to check | as evidence |
| `finding` | any | count affected | reproduce, make a test | trace to a rule |
| `screen-flow` | UI | | yes | compare with process |
| `test-suite` | UI | | yes | |
| `test-result` | UI | what the tests left behind | re-run failures | as evidence |
| `process` | Process | steps to evidence | steps to test | yes |
| `rule` | Process | count violations | edge values | yes |
| `difference` | Process | count cases | check on screen | yes |
| `alert`, `workflow`, `app` | any | shown as dependents; go stale | same | same |
| `verdict` | chain | | | exported, or attached to an evidence pack |
| `evidence-pack` | a person | a bundle of kept results, runs and screenshots that is never deleted and can be exported as a file | | |

`table` is no longer accepted "by anyone": a use case must name the columns it needs.
Every pair of bots, in both directions and to itself, now has at least one carrying type.

### 16.5 Additions from the bank sweep

Of 40 realistic requests: 12 work on one bot, 7 need a chain, 5 should be refused, and 16 were real gaps.
The gaps had three causes, each with an addition:

| Cause | Addition | When |
|---|---|---|
| Input is a file someone hands over | "Uploaded file" as an extra subject for the Data analyst: CSV, spreadsheet or text PDF table loaded into a temporary table with the same profiling and warnings | PoC |
| Output must last or leave | `evidence-pack` type and export; `sample.draw` (seeded, by group) | PoC, both small |
| Evidence lives in another system | A read-only connector as a Data analyst source (ticketing first, logs second); one outbound notify channel in workflows | Design for; build one if time allows |
| Something that is not a database, site or document | The fourth-bot seam (API tester first; terminal and mobile later) | Design for only |

Still out: audio, scanned images, native mobile apps, mainframe screens, external sites.

### 16.6 What it will not do, said plainly

1. Act on production: release payments, key in data, raise tickets.
2. Give judgements: "compliant", "top risks", "confusing". It gives counts, differences and evidence.
3. Read what is not registered in the project.
4. Combine bots in ways nobody defined, or start a chain by itself.
5. Answer with no data or definition behind it. It asks or declines.

The sentence to say to a stakeholder: "It answers questions about the datasets, web applications and
documented processes we have registered, using use cases we add one at a time. It combines bots along
chains we have defined, with a person confirming each step. Anything else it says it cannot do."

### 16.7 Still open, for people to decide

| Decision | Recommendation |
|---|---|
| Who owns kept things and clears "needs review" | A named steward per subject |
| Who documents the first dataset | An operations expert, with hours agreed first |
| Cost ceiling per request | Measure for two weeks under hard caps, then set it |
| What happens when a go/stop test fails | Narrow that bot's scope once and retest, then stop |
| How long each build step takes | Not sized yet |

## 17. Framework decisions for growing past three bots

The aim is many agents over time, each built by the platform team for named use cases, with every tool
call under our control and tracked. Not a general assistant and no free-form writing. These decisions make
the foundation fit that aim. Where they disagree with earlier sections, they win.

### 17.1 The rule (revised: the role is fixed, the use cases are not)

What we fix is the **role**: which tools an agent has, how it stores what it learns, and the guards on its
output. Inside that role the agent is free to work out how to serve a request. Use cases are not a gate.

| Layer | Who makes it | Fixed or adaptive |
|---|---|---|
| **Role** | Platform team | Fixed: the tools, the shapes of memory, the guards (every statement has a source; drafts until kept), the screen parts |
| **Project knowledge** | The agent, as it works; a person keeps it | Adaptive: the site map, what figures mean, the rules, the list of business things. This is how an agent learns what a project is about |
| **Recipes** | Platform team ships some; any project can save its own | Adaptive: a named way of doing a recurring job, with hints, a budget and example requests. A recipe steers; it does not permit |

- A request inside the role is attempted with the role's general guidance, whether or not a recipe matches.
  A matching recipe makes it more reliable and cheaper.
- A request outside the role (needs a tool or a kind of system the role does not have) is declined, with
  a pointer to the agent that can, if there is one.
- When a project keeps asking for the same thing, a person can save the run as a recipe for that project.
  Recipes that many projects save are candidates to ship with the role.
- "Job card" in sections 7 and 17.2 to 17.5 now means recipe. The whole role toolkit (about a dozen tools)
  is visible to the agent; a recipe may narrow it.

What needs the platform team: a new tool, a new shape of memory, a new kind of system, a new agent.
What does not: a new question, a new recurring job, a new project.

Worked examples of growth:

| Need | What is added | By whom |
|---|---|---|
| "Each month, list dormant accounts with activity" | Nothing. Asked ad hoc, then saved as a project recipe | The team |
| "Check this flow for accessibility problems" | One read tool in the UI tester role (run an accessibility scan on the current page) | Platform team |
| "Answer from the spreadsheet I was sent" | A new kind of system (uploaded file) under the Data analyst role | Platform team |
| "Find what went wrong around 14:05" | A new agent, Log investigator: a new kind of system (log source), tools to search a time window, count by pattern and compare two windows, memory of known error signatures and normal volumes. It accepts a finding from the UI tester and hands a result to the Data analyst | Platform team |

### 17.2 Seven decisions

| # | Decision | Replaces |
|---|---|---|
| 1 | **Split "subject kind" from "agent".** A subject kind (dataset, web application, document set, later API, ticket queue, uploaded file) owns the connector, the memory, the change checks and the screen parts. An agent is a named set of job cards over one or more subject kinds. Two agents on the same kind share its memory | "A bot owns its stores"; "subject kind picks the bot". Routing now goes straight to job cards |
| 2 | **One orchestrator.** "Run an agent job" becomes a node in the existing workflow engine. A chain is a workflow limited to agent-job, for-each, join and wait-for-person nodes | The separate chain runner |
| 3 | **Three classes of tool.** Read; write to our own store (always a draft); act on another system. An acting tool never acts: it creates a proposed action showing exactly what will happen. A person approves, the platform carries it out once and records the result | Read-only as the only mode |
| 4 | **Every statement has a source.** Computed (a result cell), quoted (a matched span of text), observed (a page check), or chosen (one value from a fixed list, with the evidence beside it). Output is fields filled from these; wording comes from templates. There is no free-text claim | The number rule alone |
| 5 | **Kept jobs that need the model are allowed, narrowly.** Only for sorting or extracting into fixed fields (for example "which queue does this complaint belong to"). Pinned to a job-card version, checked against fixed examples on every change, with a share of results sent to a person | "A kept thing never uses the model" |
| 6 | **Three ways work starts.** A person asks; a schedule; an event (a file arrives, a ticket opens, a kept thing goes stale). All three create the same kind of run with the same job card | Person-typed requests only |
| 7 | **One list of business things per project** (refund, account, payment). Each entry records where the thing appears: column, screen field, handbook term, API field. Entries are versioned objects with links, so when a column or screen changes the entry is flagged like anything else. Agents propose entries from evidence; a person confirms | Pairwise bindings |

### 17.3 What control and tracking look like

Every run records: who or what started it, the job card and its version, each tool call with inputs and a
result summary, the source of each statement on the card, what a person kept or approved, and what was
declined. From that, per use case: how often it is used, how often its drafts are kept, corrected or
discarded, and which requests it could not serve.

### 17.4 Adding an agent, as a checklist

1. Which subject kinds does it work on? Existing ones cost nothing. A new kind needs: connector, memory with
   a sameness rule, change check, search and outline, screen parts.
2. Its job cards: tools, budget, accepts, produces, allowed outcomes, test requests, fixed examples.
3. Any new tool, classed as read, write-own or act. An acting tool needs its proposal form and its record of result.
4. Any new type, with schema, screen part, difference view.
5. Any chain it takes part in, as a workflow.

### 17.5 Three levels an agent can reach

| Level | The agent | Trust comes from |
|---|---|---|
| 1 | Observes and produces checkable drafts | The platform computing, matching and checking |
| 2 | Also proposes actions on other systems | A person approving each one; the platform doing it once |
| 3 | Also runs kept sorting or extraction with the model | Fixed examples and sampled review |

The first three bots are level 1. Nothing above is needed to build them, except decisions 1 and 2, which
shape the tables and should be made before the shared half is built.

### 17.6 Still outside, on purpose

Free-form writing and advice, open research, agents inventing their own chains, and anything on a system
not registered in the project.

## 18. Capability target: most of what the specialist products do, in one place

The aim is roughly 80% of what a bank team uses day to day from each kind of specialist product (AI test
tools, AI data tools, monitoring tools, process tools), with the agents usable together. Not 80% of every
feature those products ship. The capability lists below are from general knowledge of those product
categories, not from a fresh survey.

Principle: build on engines, do not rebuild them. Playwright drives the browser, the bank's databases run
the SQL, the workflow engine schedules, the bank's existing log and ticket systems hold their own data.
What we build is the agent, its memory, the guards and the screens.

### 18.1 UI tester against AI test tools

| Capability | Plan |
|---|---|
| Tests from a plain request or a recorded walk | In |
| Locators that repair themselves | In (several locators per element, fallback reported) |
| Sign-in roles, two people in one flow, test data | In |
| Scheduled runs and smoke checks on production | In |
| Failure evidence: steps, screenshot, recording | In |
| Sorting failures: real change, flaky, environment | In |
| What changed since a build | In |
| Console and network errors attached to a finding | **Add** |
| Run on a release (a hook the pipeline calls) | **Add** |
| Many tests at once | **Add** (a pool of browsers; infrastructure, not design) |
| Picture comparison of screens | **Add** (was deferred; needed to reach this level) |
| API checks alongside screen checks | **Add** as tools in the same role |
| Pass rates and flakiness over time | **Add** as a screen over stored runs |
| Accessibility scan | **Add**, one tool |
| Browser matrix, native mobile, load testing | Leave out |

### 18.2 Data analyst against AI data tools and data monitoring

| Capability | Plan |
|---|---|
| Plain question to SQL, with the schema understood | In |
| Shared definitions of figures | In (metric definitions) |
| Saved, versioned queries; scheduled reports; alerts | In |
| Freshness, volume and schema monitors | In |
| Comparing periods and explaining a changed number | In |
| Small apps and trackers from a result | In |
| Charts: trend, breakdown, comparison | **Add** as result card kinds (the platform draws them from the result) |
| Export to a file | **Add** |
| Uploaded files and more than one source in a question | **Add** (section 16.5) |
| Explain or tidy an existing query | **Add**, as a recipe |
| Where a figure comes from, table by table | Partly: we know what our own queries read, not the bank's upstream pipelines |
| Full dashboards, notebooks for free analysis, writing to the bank's databases | Leave out |

### 18.3 Monitoring tools

We do not collect or store logs, metrics or traces. The bank already has that.

| Capability | How it is covered |
|---|---|
| Scheduled browser checks | UI tester smoke checks |
| Monitors and alerts on data | Data analyst alerts |
| Searching logs around an incident | A later agent (Log investigator) reading the bank's log system through a connector |
| Dashboards of live system health | Leave out |

### 18.4 Process analyst against process and document tools

| Capability | Plan |
|---|---|
| Comparing a document with code, and two versions of a document | In |
| Finding every place a rule appears | In |
| Drawing a process as a map | In |
| Checking real cases against the process (how many skipped a step) | **Add**: Process analyst hands the process to the Data analyst, which counts from event data |
| Discovering a process from event data alone | Leave out for now |

### 18.5 Where this goes beyond the separate products

- One job across all three: a handbook rule, counted in the data, tested on screen, with one trail of evidence.
- One memory of the project: a business term means the same column, screen field and handbook phrase to every agent.
- Bank shapes built in: maker and checker, evidence packs, recorded sampling.

### 18.6 What decides whether it reaches that level

Breadth is not the risk; the tables above are mostly "in" or small additions. Depth is. Two things decide it,
and both are already marked uncertain: whether kept tests stay stable as the application changes, and
whether generated SQL is right on the bank's real tables. The go/stop tests in section 11 measure both.

## 19. Not checked

- No tool was built or run; tool counts and the 80-element cap are proposals.
- Browser memory per session is an estimate.
- The accuracy limit of about 20 visible tools is a reviewer's estimate; step 3 and the routing check measure it.
