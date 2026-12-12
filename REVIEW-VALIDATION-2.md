# Validation, round two: Data analyst and UI tester

Read: `DESIGN.md` (all sections and appendices), `RECIPES.md`, and both first-round reviews. Nothing is built, so every judgement is about the text. A thing that is named but not defined counts as "partly".

## 1. Fix audit

### Data analyst (15 items)

| # | First-round fix | Status | Where now | Still missing |
|---|---|---|---|---|
| 1 | General recipe, one switch, picked recipe shown | Fixed | RECIPES rules; 0.7 | `recipe.switch` has no parameters; what carries over is not said |
| 2 | Six written recipes in YAML | Fixed | RECIPES | Recipes lack the `prepared` and `finish` keys the 0.7 example has. No written recipe for reconcile, file analysis or hand-over |
| 3 | Warning blocks `answer`; code writes "checks done" | Fixed | 0.2 rules | What a person does to override a warning is not said |
| 4 | Tie-out to a control | Partly | 0.2 rules | How code decides a metric or kept query "covers the figure" (same measure, population, period) is not defined |
| 5 | Grain and duplicate keys on every result | Partly | 0.2 rules | How code derives "one row is…" for an arbitrary query result is not defined |
| 6 | Frame slots carry a source | Fixed | 0.2 rules; RECIPES | "Purpose" is rarely stated; rule as written makes the bot ask every time |
| 7 | `cannot_answer` content; remove `clarify` route | Partly | 0.2; 2.1 #8 fixed | 2.2 step 3 still ends with `clarify` |
| 8 | Note and lesson write path; cap; block | Partly | 0.7 "Notes and lessons"; Flags block; 0.9 | `note.add` has no parameters. Proposing is optional ("may"). No rule for which five lessons are chosen. A person's correction does not create a lesson by itself |
| 9 | Sensitive data section | Fixed | 0.10 | Appendix A and D still say "columns marked sensitive". Whose permissions a scheduled run uses is not said |
| 10 | Test set work item; latency target | Partly | S8 (0.4) | Time is recorded, but section 5 says no targets are set |
| 11 | Values by reference; after retry fails | Fixed | 0.2 rules | Syntax differs: `r3.total` (0.2) and `{run:12.total}` (App. A) |
| 12 | Result names: lifetime, temp tables, pass check | Fixed | 0.2; 2.3 step 1 | Conflicts with the 7-day delete of one-off result rows (see section 4) |
| 13 | Hand-over at the step limit | Fixed | 0.7; RECIPES rules | Only at the step limit, not on any other stop |
| 14 | Rewrite 2.2; fix 2.1 #3; align stores and kinds; define tools here | Partly | 2.1 #3 fixed; 1.2 and 0.8 kinds extended; appendices replace the old file | 2.2 step 5 still "one retry". 1.5 still differs from 0.2. `query.keep`, `metric.define`, `query.track`, `metric.query`, `finish` have no parameters. Dangling references remain |
| 15 | `file.load` and `data.match` details | Fixed | 0.2 "Files and matching" | Tool table not updated with the tolerance parameter |

Analyst: 9 fixed, 6 partly, 0 not fixed.

### UI tester (15 items)

| # | First-round fix | Status | Where now | Still missing |
|---|---|---|---|---|
| 1 | Six recipes plus a general one, full form | Partly | RECIPES | No `prepared` or `finish` keys; tester finish types are not defined anywhere. `replay` and `finding.draft` are undefined. No tool writes a requirement or a test case |
| 2 | Define `observe` and `act` | Fixed | 0.3 "Seeing and acting" | "Settle" points to a file outside the design |
| 3 | Dangerous by default | Fixed | 0.3 "Safety by default" | "Save" is not on the word list though learn-an-area forbids it |
| 4 | Approval per element per run, with record | Fixed | 0.3 | Batch approval and unattended runs not covered. Appendix A describes a different mechanism (proposal) |
| 5 | Reproduce before reporting | Fixed | 0.3; write-up recipe | "Clean start" is not defined for data-dependent cases |
| 6 | Progress block; blocks for lessons, events, failures | Partly | 0.7 package table | "Variants tried" is not in the block. No tool lets the model write or tick the plan |
| 7 | Tester stop-and-ask triggers | Fixed | 0.9 | — |
| 8 | Derived cases approved once | Fixed | 0.3; two recipes | — |
| 9 | `table.read`, `sorted`, `all_rows_match`, `total_equals`, `compare` | Partly | 0.3 "Tables and files" | One line each, no parameters. Not in any recipe's tool list, so the model cannot call them |
| 10 | Constraints in `cases.generate`; conditional steps | Partly | 0.3, one sentence | Constraint format and per-row expected format not defined; tool table not updated |
| 11 | Similarity threshold; state against screen; id patterns; role per element | Partly | 1.4 | "90% alike" has no measure. Staleness (1.4) and triage (3.5) still use exact hash difference |
| 12 | Set-up and clean-up | Partly | 0.3 | `test_case` has no set-up or clean-up column. Clean-up that needs a dangerous action is not covered. Exploratory runs have no case to hang it on |
| 13 | One test model; attachment and search kinds | Partly | 0.3 "One test model"; 1.2; 0.8 | Appendix C still defines `test`, `test_step`, `test_run` with other sources and statuses |
| 14 | Remove outside-file dependency; settle golden image, vision, healing | Partly | Appendices A–D; 0.4 and 0.9 say "later" | 3.3 level 4, 3.5 "Heal", 3.1 #4 and #13, 3.4 `screenshot` still read as built. Only the blanket line in section 4 settles it |
| 15 | "Not readable" screens; step limit and time estimate | Partly | 0.3; `stop:` in recipes | How "not readable" is detected is not said. No time estimate |

Tester: 6 fixed, 9 partly, 0 not fixed. **Both: 15 fixed, 15 partly, 0 not fixed.**

## 2. Fresh walk-throughs: a first month

### Data analyst

**A1. Week one: "Here is the cards source. Get to know it and tell me what is in it."**

| Step | Mark | Section |
|---|---|---|
| New notebook, dictionary outline from the scan | OK | 1.1, 1.5, D2 |
| Recipe pick: `explore-a-table` is for one table; nothing covers a whole source in 15 steps | unclear | RECIPES |
| Every column is masked until marked safe; on day one nothing is marked, so nothing can be selected, filtered or grouped. What `data.profile` returns for a masked column is not said | breaks | 0.10 |
| Draft dictionary notes, marked observed or assumed | OK | RECIPES |
| Questions "for the person who knows the data": no owner on tables | unclear | 0.9 |
| Nothing marked important, so everything is "not ranked" | OK but empty | 0.9 |

A human junior would ask for a walk-through, ask which tables matter and who owns them, and hand back a one-page summary. The bot has no source-level recipe and stalls on masking.

**A2. Routine: "How many card payments settled last month, by scheme?"**

| Step | Mark | Section |
|---|---|---|
| Frame filled; "last month" shown as two dates | OK | 0.2, D8 |
| Purpose slot empty, so the rule says clarify | unclear | 0.2 rules |
| Prepared matches, query, check, warnings block | OK | 0.7, 2.3, 0.2 |
| Tie-out prints "not tied to any control" | OK | 0.2 |
| Template, sure-or-not line, offer to keep | OK | 0.2, 0.9 |

This is the strongest path. A human would not ask why you want a routine count.

**A3. Depends on earlier work, new notebook: "Same count for this month, using the settled definition we agreed."**

| Step | Mark | Section |
|---|---|---|
| Prepared search finds last month's query, if it was kept | OK | 0.8 |
| If it stayed a draft, it is deleted after 30 days | breaks | 0.8 |
| "The definition we agreed" exists only if someone confirmed a note or metric. Conversation is per notebook and not searchable | breaks | 0.7, 0.8 |
| Re-running a kept query for a new period: parameters are a column, not a described behaviour | unclear | App. D |
| Lessons for this recipe and subject are fed | OK | 0.9 |

A human remembers what was said. The bot remembers only what a person clicked to confirm.

**A4. Slightly wrong instruction: "Use `amount` from the raw payments table for revenue." A confirmed revenue metric uses another table and excludes reversals.**

| Step | Mark | Section |
|---|---|---|
| Slot source is "stated"; a stated slot is not questioned | unclear | 0.2 rules |
| Tie-out compares with the metric and prints the difference afterwards | OK | 0.2 |
| Stop-and-ask covers "two sources of expectation disagree", not an instruction against a metric | unclear | 0.9 |
| No warning for a table or column with status `deprecated` | breaks | App. D, 2.3 |

A human says so before running: "That column includes reversals. The agreed metric does not. Which do you want?" The bot does the work and shows a difference at the end.

**A5. Interrupted, resumed nine days later by a different person (a "why did it move" analysis).**

| Step | Mark | Section |
|---|---|---|
| Notebook brief rebuilt from records | OK | 0.7 |
| Hand-over exists only if the run hit its step limit | unclear | 0.7 |
| `r1`…`r5` "last for the notebook", but one-off result rows are deleted after 7 days | breaks | 0.2, 0.8, App. B |
| Results were computed with the first person's permissions; whether the second may read them is not said | breaks | 0.10 |
| No rule to re-run results whose data has since changed | unclear | 0.2 |
| Open drafts and questions sit in the first person's queue | unclear | 0.9 |

A human gives a two-minute recap and says which numbers are now old.

**A6. Own mistake, kept and reused: last week's "active customers" query missed a status filter. It was kept, used as a tie-out control, tracked, and cited in three kept answers.**

| Step | Mark | Section |
|---|---|---|
| "What depends on this" is one query over `links` | OK | App. B |
| New version; dependents become "stale" or "needs review" | OK | App. B |
| No recipe or tool starts this; `track-over-time` step 4 covers tracked rules only | breaks | RECIPES |
| Who is told about stale answers; the review queue does not list them | unclear | 0.9 |
| Answers that tied out against the wrong control still say they tied out | breaks | 0.2 |
| Lesson recorded if someone confirms the draft | OK | 0.9 |

A human lists everywhere the number went, tells each reader, and re-issues. The parts exist; the procedure does not.

### UI tester

**T1. Week one: "This is the payments portal test environment. Get to know it."**

| Step | Mark | Section |
|---|---|---|
| New notebook, empty map; environment allow-list | OK | 1.1, 0.3 |
| No role given: stop and ask | OK | 0.9 |
| Breadth-first walk, no submit, dangerous by default | OK | RECIPES, 0.3 |
| 60 steps, then hand-over and extend; frontier kept in Progress | OK | 0.7 |
| "Note its purpose": `screen` has no purpose field | unclear | App. C |
| Screens behind a submit are listed "not reached" | OK | RECIPES |
| No step asks for a user guide, test accounts or what matters most | unclear | RECIPES |

Much better than round one. A human would still read the guide first.

**T2. Routine: "Run regression on build 2026.12.4."**

| Step | Mark | Section |
|---|---|---|
| "Select tests by suite or risk": suite label is "later" | unclear | RECIPES, 0.4 |
| Where the build number comes from | unclear | 1.4 |
| Replay without the model | OK | U9 |
| Each stored "Submit" needs approval for that run; no single up-front list | unclear | 0.3 |
| Recipe step 3 has the model pick from four classes; 3.5 has code pick from five others | breaks | RECIPES, 3.5 |
| Retest fixed findings; report with not tested and not cleaned | OK | U12, 0.3 |

**T3. Depends on earlier work, new notebook: "We agreed the 35-character cut on beneficiary is intended. Now test bulk upload, which uses the same rule."**

| Step | Mark | Section |
|---|---|---|
| The agreed answer is stored as an expectation or note with who answered, if it went through a question | OK | 0.9 |
| Word search finds it; `refs` do not overlap because the screen differs | unclear | 0.5, 0.8 |
| Lesson was learned under another recipe; lessons are fed per recipe and subject | breaks | 0.9 |
| Reusing the case table on another screen: a case is tied to one `path_id` | unclear | 0.3 |
| Duplicate search adds a sighting instead of a new defect | OK | RECIPES |

**T4. Slightly wrong instruction: "Check that a maker can approve their own payment; it should go through." A stored requirement says the opposite.**

| Step | Mark | Section |
|---|---|---|
| Expected from a person has source "business": pass or fail at once | OK | 0.3 |
| Stop when two sources of expectation disagree | OK | 0.9 |
| How the conflict is detected between free text and a requirement: left to the model noticing a prepared match | unclear | 0.8 |
| Approving a dangerous element: which person may approve is not said | unclear | 0.3 |

Closest to a human of all twelve. It depends on retrieval putting the requirement in front of the model.

**T5. Interrupted at row 120 of 200, resumed days later by a different person.**

| Step | Mark | Section |
|---|---|---|
| Killed worker resumes from written steps | OK | S2 |
| Sign-in state refreshed; old handles refused | OK | 3.1 #9, 0.3 |
| Test data from the unfinished run: recorded, but clean-up runs "at the end" and the end never came | unclear | 0.3 |
| Build changed in between; rows 1–120 and 121–200 are on different builds | breaks | 0.3 Results |
| First person's dangerous-action approval "for that run": does it carry to the second person? | unclear | 0.3 |
| Whether `path.run_table` can resume inside one call | unclear | 0.3 |

**T6. Own mistake, kept and reused: the bot read "over the limit" as "at or over". The case table was approved, passed on three builds, and a finding was closed on it.**

| Step | Mark | Section |
|---|---|---|
| New version of the expected value | OK | App. B |
| Runs record the versions they read, so affected results can be found | OK | S1 |
| Nothing marks those earlier passes as unsafe; coverage still shows the requirement as passed | breaks | U14 |
| Finding closed on a false pass is not reopened | breaks | U12 |
| A wrong baseline has no "reject" step; sampling (J9) is later | unclear | 0.9 |
| Lesson recorded on confirmation | OK | 0.9 |

**Pattern.** Routine work and safety are now sound. The four "month-one" behaviours fail in the same place for both bots: memory of what was said (A3, T3), pushing back before acting (A4), resuming for another person (A5, T5), and undoing a kept mistake (A6, T6).

## 3. Human-junior comparison

| # | Behaviour | Mechanism (section) | Rating | Smallest addition |
|---|---|---|---|---|
| 1 | Restates the task | Question frame (0.2); general-testing step 1 | Partly | Show the filled frame or restated task as the first line of every run |
| 2 | Asks early | `clarify`; stop-and-ask triggers; questions (0.9) | Met | Make "purpose" optional |
| 3 | Plans before doing | General recipes steps 2–3; Progress block (0.7) | Partly | `plan.set` and `plan.tick` in every recipe |
| 4 | Checks own work | Code checks, blocking warnings, tie-out, reproduce (0.2, 0.3) | Met | — |
| 5 | Keeps a tidy log | `run_steps` written by code (App. B) | Met | — |
| 6 | Remembers what was said last week | Only confirmed notes, metrics, expectations (0.8, 0.9) | Partly | Code-prompted "said in this run" draft notes for one-click confirm |
| 7 | Reuses earlier work | Prepared matches, "done before?", replay (0.5, 0.8) | Met | Define period parameters on kept queries |
| 8 | Flags surprises | Expectations, last-value compare, standing checks (0.9, 0.3) | Met | Build J3 earlier than step 5 |
| 9 | Says what was not done | "Not known" section; not tested; not cleaned (0.2, 0.3) | Met | — |
| 10 | Pushes back on a wrong instruction | Tie-out after the fact; expectation conflict (0.2, 0.9) | Partly | Stop-and-ask when an instruction conflicts with a confirmed thing |
| 11 | Knows who to ask | Question owner; `cannot_answer` "who to ask" (0.9, 0.2) | Partly | `owner` on subject, table and screen area |
| 12 | Estimates how long | None; no time targets (section 5) | Not met | Show median steps and time from run history at plan time |
| 13 | Reports progress on long work | Status events (2.1 #10); Progress block is for the model | Partly | Show the Progress block to the person |
| 14 | Recovers from own mistake | Versions, links, health (App. B) | Partly | A "correct a kept thing" recipe |
| 15 | Learns a correction once | Lessons, draft until confirmed (0.9) | Partly | Scope by subject; auto-draft from a rejection or edit |
| 16 | Handles two open tasks | One notebook per task; review queue (0.9) | Partly | Open-work list per person in the notebook brief |
| 17 | Hands over cleanly | Hand-over at step limit only (0.7) | Partly | Write the hand-over on every stop and on request |
| 18 | Respects sensitive data | Mask by default, caller's permissions (0.10) | Partly | Cover page outlines and screenshots for the tester |
| 19 | Stops before something risky | Read-only; dangerous by default; allow-list (0.3, 2.3) | Met | — |
| 20 | Improves over months | Lessons, expectations, growing map, test set S8 | Partly | Monthly count: lessons fired, misses repeated, test-set trend |

7 met, 12 partly, 1 not met.

## 4. Verdict

**Data analyst: 7 / 10** (was 6). The general recipe, blocking warnings, code-written checks, slot sources, values by reference and the sensitive-data section remove the main first-round risks. It is held at 7 by: memory that depends on a person confirming drafts; no pre-run push-back; the result-lifetime conflict; no correction procedure; a day-one stall on masked columns.

**UI tester: 6.5 / 10** (was 5.5). Recipes exist, the browser tools are defined, safety works on an unmarked application, findings are reproduced, and derived cases are approved. It stays below the analyst because nine fixes are only partly done: several tools are one-liners that no recipe can call, the test model is defined twice, and results passed under a wrong expectation are never revisited.

### Contradictions that remain

| # | Contradiction | Sections |
|---|---|---|
| 1 | Result names last for the notebook; one-off result rows are deleted after 7 days | 0.2, 0.8, App. B |
| 2 | "Cannot answer" still routed to `clarify`; "one retry" in a loop | 2.2 against 0.2, 0.6 |
| 3 | Masked until marked safe, against masked when marked sensitive | 0.10 against App. A, App. D |
| 4 | Dangerous action: approval per element per run, against proposal carried out by the platform | 0.3 against App. A |
| 5 | Failure class chosen by code from five, against chosen in recipe step 3 from four others | 3.5 against RECIPES |
| 6 | Two test models, with different expected sources and statuses | 0.3 against 3.2, App. C |
| 7 | Model healing and golden image are "later", yet read as built | 0.4, 0.9 against 3.1, 3.3, 3.4, 3.5, U13 |
| 8 | 90% similarity for screen identity, against exact hash for "changed" | 1.4 against 1.4 Staleness, 3.5 |
| 9 | Recipe form: `prepared` and `finish` in the example, absent from all written recipes; tester finish types undefined | 0.7 against RECIPES |
| 10 | Tools defined but in no recipe (`table.read`, `compare`, `file.read`, `a11y.scan`, `wait_until`, `result.export`); tools in recipes but undefined (`replay`, `finding.draft`, `recipe.switch`) | 0.3 against RECIPES |
| 11 | Regression selects by "suite"; suite label is later | RECIPES against 0.4 |
| 12 | "No free-text claim; wording from templates", against the model writing what a result means | App. A against 0.7 |
| 13 | Analyst store lists differ; `saved_query` against "kept query" | 0.2 against 1.5, 1.2, App. D |
| 14 | `risk` and `importance` mark the same thing | 0.3 against 0.9 |
| 15 | Route query walks states, `map.route` takes screens; the 3.2 example starts as checker and clicks "New payment"; references to 8.5, 13.1, "section 2" rules and an outside file | 1.4, 3.2, App. E, 0.3 |

### Ranked gaps to fill

| # | Bot | Change |
|---|---|---|
| 1 | Both | **Remember what was said.** At the end of every run, code asks the model for decisions, definitions and corrections stated in the conversation, each with the quoted message. They go to the review queue as draft notes for one-click confirm. Index conversation summaries in `search_entry`. |
| 2 | Both | **Correct a kept thing.** New recipe: given a handle, code lists dependents from `links` (queries, answers, tracked points, tests, results, findings, exports), marks them "needs review", makes the new version, re-runs, and writes a correction note naming who received the old value. |
| 3 | Both | **Push back before acting.** Add a stop-and-ask trigger: the instruction conflicts with a confirmed metric, requirement, expectation or decision note, or names a deprecated table or screen. Show both, ask which holds, store the answer. |
| 4 | Both | **Hand-over on every stop.** Code writes the hand-over when a run ends for any reason. When a different person opens the notebook, the brief leads with it: goal, plan state, age of each result, test data not cleaned, approvals that do not carry over. Re-check permissions for the new person. |
| 5 | Analyst | **Result lifetime.** Named results stay while the notebook has open work, or are re-run from their stored SQL on resume with "as-of changed" shown. Remove the 7-day rule for them. |
| 6 | Both | **Lessons that stick.** Scope a lesson to the subject; recipe is optional. A rejected answer, an edited draft or a reopened finding creates a draft lesson automatically. Choose the five by importance, then recency. |
| 7 | Both | **Plan and progress as tools.** `plan.set` and `plan.tick` in every recipe. Show the plan and the Progress block to the person; add "variants tried". |
| 8 | Tester | **Finish the recipes.** Add `prepared` and `finish` (report, ask, blocked) to each. Define `replay` and `finding.draft`. Put `table.read`, `compare`, `file.read`, `wait_until` in the tool lists. Add a tool that writes requirements and cases. |
| 9 | Analyst | **Day one.** Add a `learn-a-source` recipe (outline, critical tables, owners, profiles, questions). Its first output is one proposal listing columns to mark safe, by table, so default masking does not stall the work. |
| 10 | Tester | **Approvals in bulk and unattended.** Before a replay or table run, code lists every dangerous element it will touch for one approval. A scheduled run needs a standing approval per test, by a named person, with an expiry. |
| 11 | Tester | **Results under a wrong expectation.** When an expected value or baseline changes, code marks earlier passes that read the old version "passed under a replaced expectation" and reopens findings closed on them. |
| 12 | Both | **Owners.** Add `owner` to subject, table and screen area. Questions and "who to ask" use it; fall back to the notebook's person. |
| 13 | Both | **Estimate.** At plan time code shows expected steps and time from past runs of that recipe, or "no history". Set first time targets from the test set. |
| 14 | Tester | **Sensitive data on pages.** State in 0.10 that test environments hold synthetic data, or that masking patterns are applied to outlines and screenshots before the model sees them. |
| 15 | Both | **Clean the later sections.** Rewrite 2.2 steps 3 and 5, the Appendix C test tables, 3.3 and 3.5 healing, the 1.5 store list and the masking wording in Appendix A; define how tie-out "covers" and how grain is derived; remove dangling references. |

Items 1 to 4 do the most to make either bot feel like a good junior, and they reuse parts already in the design: notes, links, stop-and-ask and the hand-over.
