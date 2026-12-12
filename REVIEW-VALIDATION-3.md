# Validation review: DESIGN.md and RECIPES.md (round 3)

Scope: both files read in full. Nothing is built, so every judgement is about the text. "Breaks" means the text contradicts itself or gives no mechanism. "Unclear" means a builder or supervisor must guess.

---

## Perspective 1 — the supervisor

### 1a. Senior data analyst with the bot as junior

| # | Work | Walk-through (recipe, tool, what the model sees, what code checks, what is stored) | What I see and do | Mark |
|---|---|---|---|---|
| A1 | Onboarding, nothing attached | `learn-a-source`. Step 1 purpose line. Step 2 `context.read` on the dictionary outline (D2 scan). Step 3 `mark.propose` field `safe`, built from names, types and counts; asked "now with `clarify`". Step 4 `data.profile` (counts only where masked). Step 5 `mark.propose` for `row_is`, keys, meaning, owner, importance. Step 6 `worknote.write`. Step 7 ten question notes. Step 8 `answer`. | One blocking approval of safe columns for the whole source. Then a card with about five mark proposals, ten questions, remembered notes and the summary. | Steps 1, 4–6 OK. Step 3 **breaks**: `clarify` is a finish type (4.2), yet the recipe "goes on" after it (4.9, RECIPES). Step 7 **breaks** the budget: 10 questions + marks + approval is over `decisions: 15`. Step 8 **unclear**: an `answer` must fill tie-out, period and assumptions (5.4); a source summary has none. |
| A2 | Routine figure | `answer-a-question`. Prepared matches show the metric and kept queries (4.5). Frame filled; `kept.run` if a metric fits; else `sql.run` with `key`. Code attaches grain, join counts, nulls, freshness, last-value comparison (5.3), runs tie-out, inserts numbers by reference (4.10). Stored: `run`, `run_step`, `named_result`. | Purpose line, plan ticks, an eight-section answer, a card offering to keep the answer and query. A read-back first if the table is critical. | OK. **Unclear**: no tool carries the purpose line or the frame (`plan.set` takes only `items`; 5.1 says the frame is "a field of the plan"). The SQL is not said to be shown to me. |
| A3 | Vague request ("look into settlement delays") | Recipe pick, probably `general-analysis`. Frame has an empty measure, so `clarify` with readings and what each changes (4.9). After my answer: plan, staged queries, "What else?", `answer`. | One or two blocking questions, then the card. | Shaping is OK and is the best part of the analyst. **Unclear**: whether my answer resumes the run or starts a new one (run status has `waiting`, 4.2 calls `clarify` a finish). The frame fits figures; a request such as "is this table reliable?" has no measure and would trigger a needless `clarify`. |
| A4 | Multi-day, several notebooks | Day 1 notebook: results `r1..rn`, hand-over on every stop (4.1). Day 2 same notebook: brief leads with the hand-over; dropped rows re-run with "data as-of changed" (5.3). New notebook: working notes for the subject arrive unasked (4.6); kept queries and answers attached or found by search (4.5). | I read the hand-over, attach kept things, answer cards per run. | Mostly OK. **Unclear**: the plan is stored per run (`run.plan`), so a week-long plan lives only in hand-over text of 400 tokens. Named results do not cross notebooks unless kept. A notebook has one subject; reconciling two sources (1.1) has no stated home (2.1, 5.5 rule 5). |
| A5 | My instruction conflicts with something confirmed | Code flags a confirmed metric with the same name, or a deprecated table (4.9). The bot shows both and asks "which holds?". Answer stored as a decision note. | One blocking question. | OK for metrics and deprecated names. **Breaks** for decision notes: 4.9 says conflicts "are found by code", but lists no detector for them; it depends on the model noticing. **Unclear**: if I am not the owner of the target, is my earlier confirm `kept` or `confirmed` (2.4, 4.8)? If only `kept`, push-back and tie-out never fire. Nothing says whether my answer is a one-off or replaces the metric. |
| A6 | A kept query from last week was wrong | `correct-a-kept-thing`: `kept.dependents` (from `link`), fix with `sql.run`, `kept.revise` (dependents "needs review"), `kept.rerun_dependents`, correction note, I confirm, new version goes live. | Old against new per dependent; list of who received the value; one confirm. | OK and well designed. **Unclear**: "who received" can only come from `export_log` and run records. Past tracked points: re-stated or only marked? A wrong dictionary mark (`row_is`, meaning, safe) is not a kept object and has no correction path (4.4, A.2). |

**What it asks of me (analyst)**

| Work | Blocking | Card items | Budget | Compared with doing it myself |
|---|---|---|---|---|
| A1 onboarding | 1 | 17–25 | 15 | Similar to briefing a human junior; the ten questions are real work |
| A2 routine | 0–1 | 2–4 | 5 | More for a one-off lookup (eight sections to read); less on every repeat |
| A3 vague | 1–2 | 3–5 | 8 | Less; the shaping questions are ones I would want asked |
| A4 multi-day (8 runs) | 2–4 | about 25 | per run | Less in total; more clicking than a human who batches at day end |
| A5 conflict | 1 | 2–3 | 5 | Less |
| A6 correction | 0–1 | 2–6 | 6 | Much less; finding dependents by hand is slow |

It is more work than doing it myself in two places: small one-off questions, and the first two weeks while marks, owners and questions pile up.

**Trust after a month: more, in a bounded way.** I would give it repeat figures, reconciliations, tracking and "why did it move" on tables whose metrics I have confirmed, because code does the checks, the arithmetic and the tie-out, and it says what it did not do. On new, unmarked data I would trust it the same as on day one: it catches only what someone marked or expected (section 3 says so honestly).

### 1b. QA lead with the bot as junior

| # | Work | Walk-through | What I see and do | Mark |
|---|---|---|---|---|
| T1 | Onboarding, nothing attached | `learn-an-area`. Asks roles. `map.sweep` (GET only, no model). `observe` and `act` per new screen; non-GET requests held and the control marked (6.5). `mark.propose` for dangerous controls, screen purpose, field classes. Working notes, ten questions, `report`. Stored: map tables, `path_step`. | Before anything: allow-list entry, test accounts, secrets. Then one roles question and a card of 13–18 items. | Sweep and danger-by-behaviour OK. **Breaks**: how the first sign-in flow is recorded is not written (6.5 only says it is "stored" and exempt). Over budget (15). **Unclear**: a `report` must fill "results by requirement" (6.9) when there are none. An application that loads screens with POST requests cannot be explored at all (open decision 7). |
| T2 | Routine ("test the refund flow") | `general-testing`. `map.route`, then `replay` or live `observe`/`act`; `verify` per expected result; `case.save` with source; standing checks on every step (6.6); `finding.draft` reproduces three times (6.8). | One approval of dangerous elements. Card: cases to keep, outcomes "not yet confirmed", findings. | OK in shape. **Unclear**: most first-run expectations are `guess`, so each outcome is a card item; nothing says what source a confirmed outcome gets or how a baseline is created (6.4). If the map is "attached, read-only" (2.3), may this notebook update it (6.6 says it proposes updates)? |
| T3 | Vague ("check the release is fine") | `general-testing`: restate area, roles, what correct means; `ask` on missing scope; plan lists what will not be checked. Or `explore-with-a-charter`. | One `ask`, then the plan. | OK. Same pause-or-finish doubt as A3. |
| T4 | Multi-day, several notebooks | Notebook 1 learns the area. Notebook 2 `test-a-requirement`: `requirement.add`, `cases.generate`, case table approved once, `path.keep`, `case.save`, `path.run_table`. Notebook 3 `run-regression` on the next build: `map.sweep`, `replay`, failure classes by code. | Case-table approval; dangerous approval per run; cards. | Reuse is OK and strong. **Breaks**: case-table approval has no tool, no card kind and is not in the 4.9 list of things that may stop a run. `run-regression` must "observe that screen" but has no `act` to reach it. `map.diff` between builds needs per-build snapshots the map does not hold (A.3). **Unclear**: who types the expected message for each of 200 generated rows. |
| T5 | Instruction conflicts with a confirmed requirement | `case.save` refused by code with both shown (4.9); bot asks which holds; decision note stored. | One blocking question. | OK. The clearest push-back in the document. Same owner/`confirmed` doubt as A5. |
| T6 | A kept expected value was wrong | `correct-a-kept-thing`: dependents, revise, re-run on current build; after my confirm code marks earlier passes "passed under a replaced expectation" and reopens findings closed on them (4.8). | One confirm; a list of affected results. | Passes side OK. **Unclear**: findings *raised* as failures under the wrong value are not withdrawn. A baseline is not an `object` (it sits on `state`), so `kept.revise` on it is undefined. |

**What it asks of me (tester)**

| Work | Blocking | Card items | Budget | Compared with doing it myself |
|---|---|---|---|---|
| T1 onboarding | 1–2 | 13–18 | 15 | More at first: classing every amount field and clearing controls |
| T2 routine | 1–2 | 6–12 | 10 | About equal on first run; far less on replay |
| T3 vague | 1–2 | 5–8 | 8–10 | Less |
| T4 multi-day | 2–3 per notebook | 8–15 per run | 8–10 | Less for case tables and regression; more after a UI change (locator and map items) |
| T5 conflict | 1 | 1–2 | — | Less |
| T6 correction | 0–1 | 2–5 | 6 | Much less |

More work than doing it myself: every interactive run re-asks approval for the same "Save" and "Submit" buttons, since standing approval exists only for scheduled runs (6.5); and every guessed expectation comes back to me one by one.

**Trust after a month: the same.** I would rely on it for regression, table-driven cases and write-ups, and I like that a guess is never shown as a pass. But the parts a tester lives on — how a baseline is set, how a case table is approved, what happens to a broken locator — are the parts left open, and the screen-as-outline and request-holding ideas are untried (10.2). I would not widen its scope until those are settled on a real application.

---

## Perspective 2 — the builder

### Completeness

**Buildable from the text:** S2, S3, S5, S7, S9, S12, S17, S20, S22; D1, D3, D5, D9, D10; U1, U2, U4, U6, U8, U9, U11, U12, U14, U15.

| Item | Verdict | What is missing |
|---|---|---|
| S1 | Needs a decision | Whether a subject's own map, dictionary and kept things are writable without attaching; what attaching adds when search already reaches the subject (4.5) |
| S1 pinning | Cannot | Map and dictionary rows have no versions, so "pinned" and `as_of` have nothing to read (2.3, 4.4, A.2, A.3) |
| S4 | Needs a decision | How `kept` becomes `confirmed`; who counts as owner when none is set; trust level of marks on scanned rows |
| S6, D7 | Needs a decision | Which tool carries the purpose line, the frame and "What else?"; the `finish.parts` schema per recipe |
| S10 | Needs a decision | Scope of the digit rule: handles (`kq:12`), names with digits, SQL quoted in "how it was derived", thresholds from the request. Reference syntax for `verify` actuals and captured values |
| S11 | Needs a decision | Pause or finish on a blocking question; what happens at run time when the budget is reached; what batches into one item |
| S13 | Needs a decision | Where the text of a code-drafted lesson comes from; how an answer is "rejected" (the card has confirm, edit, discard) |
| S15 | Needs a decision | No tool or card kind proposes an expectation |
| S16 | Needs a decision | Detector for conflicts with decision notes |
| S18 | Needs a decision | Source of "who received"; history of tracked points; marks and baselines |
| S19 | Needs a decision | Joins on masked keys; who may approve (open decision 3) |
| S21, U17 | Needs a decision | A scheduled run has no model, yet every finish needs model-written fields |
| S23 | Needs a decision | 17 recipes × 10 requests × 3 runners, one a person, is very large |
| D4 | Needs a decision | Row counts "before and after each join" for nested queries |
| D8 | Needs a decision | How a resolved period reaches model-written SQL |
| D11 | Needs a decision | Turning a result's SQL into `metric` columns (`expr`, `filters`, `time_column`); compiling four metric kinds |
| D13 | Cannot, in general | Running a control "for the same period and filters" needs a structured frame; the frame's shape is undefined |
| D14, U18 | Needs a decision | Recipes exceed their own budgets |
| U3 | Needs a decision | First recording of a sign-in flow |
| U5 | Cannot (the "changed" part) | `map.diff` by build needs per-build outlines |
| U7 | Needs a decision | Case-table approval mechanism; one case with a data table or one per row; per-row expected values |
| U10 | Needs a decision | How a baseline is created and confirmed |
| U13 | Cannot as written | `element_not_found` can never occur (see contradictions) |
| U16 | Needs a decision | Baselines are not objects; failures under a replaced expectation |

### Consistency: contradictions and undefined terms

1. `clarify`/`ask` are finish types that end a run (2.1, 4.2), but 4.9 and `learn-a-source` step 3 treat them as a pause, and `run.status` has `waiting`.
2. 4.9 says "only these stop a run". Case-table approval (6.4, two recipes) and "ask if this is what was meant" (`done-before`) are not on the list.
3. 6.3 defines a screen as changed when an expected element is missing. 6.6 defines `element_not_found` as element missing and screen not changed. The second can never be true.
4. 4.9 claims code finds conflicts; no detector exists for decision notes or expectations on the analyst side.
5. The frame is "a field of the plan" (5.1); `plan.set` has only `items`. The purpose line is "required by code" with no tool to carry it.
6. Recipe finishes describe bodies that do not match the fixed templates (5.4, 6.9): source summary, correction note, finding write-up, day-one map report. 6.9 allows "none"; 5.4 does not.
7. Anything attached is read-only (2.3), but the tester updates the map during ordinary runs (6.3, 6.6, `run-regression`).
8. 4.4 says every store supports versions and scanned rows record first and last seen. The dictionary tables have neither; map rows have builds but no versions.
9. `run-regression` needs to reach a screen and has no `act`.
10. `finding.draft` takes `kind` from the model; 6.8 says reproduction counts decide it.
11. Budgets: `learn-a-source` and `learn-an-area` require ten question notes plus marks inside 15 decisions. 4.10 says a recipe "sets" a budget; only the test set enforces it.
12. Review card says "confirm"; trust levels separate `kept` (any person) and `confirmed` (owner). The click is not mapped to either.
13. `review_item.kind` lacks case-table approval, baseline confirm, map update and expectation proposal. Dangerous approvals live in `approval` and are not counted as decisions anywhere.
14. Names: attachments and the index use `path`; `object.type` uses `flow`. `finding.kind` `question` duplicates the question note. `file` and `uploaded_file` are unrelated tables. Owner appears on `object`, `note`, `requirement` and `tracked_query`.
15. Handles are defined for few kinds (`kq`, `tq`, `screen`, `element`, `column`, `note`, `run`); none for metric, kept answer, test case, finding, requirement, flow or expectation.
16. Result status is not stated for `screen_changed` or `flaky`; retry is stated only for `environment`. `element_not_found` counts as `fail`, which inflates defects.
17. `mark.propose` cannot set `status` (deprecated) or `replaced_by`, although push-back depends on them. `dict_table` has `description`, not `meaning`.
18. Subject is "a data source" (2.1), the analyst "reconciles two sources" (1.1), and the check allows only the subject's tables (5.5).

Consistent and correct: finish types and recipe `finish` lists, trust level names, result statuses, expected sources, failure class names, shared tool list, and every tool used in a recipe is defined once.

### Size

The core is 55 work items, about 45 tools, about 40 tables and 17 recipes. That is not a small core, and the test set alone is a project.

**Build first, to learn the most:**
1. Analyst slice: run loop, step package, `sql.run` with result checks, finish with numbers by reference, `general-analysis`, ten real requests against the loose agent. This tests the three riskiest shared ideas: the 8,000-token package, the digit rule, and recipes at all.
2. Tester spike on one real application: `observe`, `act`, settle, screen identity, holding non-GET requests. These are the unverified assumptions in 10.2.

---

## Twenty behaviours of a good human junior

| # | Behaviour | Status | Mechanism (section) | Smallest change |
|---|---|---|---|---|
| 1 | Restates the task | Met | Purpose line, frame (4.2, 5.3) | Give it a tool parameter |
| 2 | Asks early, not often | Partly | Triggers (4.9) | Frame only for figure requests |
| 3 | Pushes back | Partly | Three detectors (4.9) | Show decision notes on every target a query or case touches, before finish |
| 4 | Plans in the open | Met | `plan.set` (4.3) | — |
| 5 | Estimates | Partly | History of the recipe (4.3) | Accept as is |
| 6 | Reports progress, says when stuck | Partly | Ticks; step limit | Three failed steps in a row end the run with what blocked it |
| 7 | Checks own work | Met | Result checks, standing checks, reproduce (5.3, 6.6, 6.8) | — |
| 8 | Keeps notes others can read | Met | Step log, working notes (4.1, 4.6) | — |
| 9 | Remembers what was said | Met | End-of-run extraction with quote (4.6) | — |
| 10 | Reuses earlier work | Met | Prepared search, `kept.run`, `replay` (4.5) | — |
| 11 | Notices surprises | Partly | Expectations, last value (4.7) | Let the bot propose an expectation |
| 12 | Voices doubt, says what was not done | Met | Unsure field, required sections (4.10) | — |
| 13 | Knows who to ask | Partly | Owners, queue (4.7) | State what happens when no owner or deputy is set |
| 14 | Owns and fixes a mistake | Partly | `correct-a-kept-thing` (4.8) | Cover marks, baselines and findings raised in error |
| 15 | Learns a correction once | Partly | Lessons (4.6) | Rejection asks one line "what was wrong"; the model drafts from it |
| 16 | Hands over | Met | Hand-over on every stop (4.1) | — |
| 17 | Careful with data and risky actions | Met on paper | 4.11, 5.5, 6.5 | Policy review |
| 18 | Sizes the answer to the question | Not met | Fixed eight or nine sections | Required sections per recipe; fold code sections when clean |
| 19 | Takes steering mid-task | Not met | Cancel only (4.1) | A message sent during a run enters the next step package |
| 20 | Respects the supervisor's time | Partly | One card, budget (4.10) | Batch by kind; stop repeat approvals |

Eight met, ten partly, two not met.

---

## Verdict

**Data analyst: 7.5 / 10.** The loop is sound and checkable: frame, code-attached checks, tie-out, numbers by reference, kept things that re-run without the model, a real correction path. It loses marks for the pause/finish contradiction, the undefined confirm step that its push-back and tie-out depend on, a fixed template that fits only figure answers, and metric and tie-out machinery that cannot be built without a structured frame.

**UI tester: 6.5 / 10.** Strong ideas: expected results with a stated source, danger decided by behaviour, failure class by code, reproduce before reporting, the reusable map. It loses marks because more of its daily mechanics are undefined or contradictory (baselines, case-table approval, map writes, `element_not_found`, sign-in bootstrap, `map.diff`), its approvals repeat, and its two foundations are untried.

### Top five strengths

1. The principle is applied consistently: code remembers, computes and checks; the model never carries a number.
2. Hand-over on every stop, plus working notes without confirmation, give real continuity across days and notebooks.
3. Honest outputs: unsure field first, "not known / not tested / not cleaned" enforced, a guess never shown as a pass.
4. `correct-a-kept-thing` with dependents and replaced-expectation marking is better than most human practice.
5. The evaluation plan measures supervisor minutes and compares against a loose agent, and commits to loosening if the loose agent wins.

### Ranked gaps (merged)

| # | Gap | Exact change | Bot |
|---|---|---|---|
| 1 | Pause or finish | A blocking question sets `run.status = waiting`; the answer resumes the same run. Add case-table approval and baseline confirm to the 4.9 list | Both |
| 2 | Keep versus confirm | One card click = `kept`; it is `confirmed` when the clicker owns the target. With no owner set, the notebook's person counts as owner | Both |
| 3 | Purpose and frame have no carrier | Add `purpose` and `frame?` to `plan.set`; code refuses other tools until it is called | Both |
| 4 | One template for every job | Each recipe lists its required sections; "none" allowed everywhere; code-written sections fold when there is no warning | Both |
| 5 | Card volume over budget | Batch by kind (all unconfirmed outcomes one item with per-row override); cap onboarding questions at five; overflow goes to the queue, not the card | Both |
| 6 | Baseline and guess lifecycle | Confirming an outcome sets source `business` and stores the baseline; add the card kinds | Tester |
| 7 | `element_not_found` contradiction | Remove "an expected element is missing" from 6.3; result is `blocked`, not `fail` | Tester |
| 8 | Attach versus own stores | A subject's own stores are writable from every notebook on it; attachments are for narrowing and for other subjects | Both |
| 9 | Correction stops at kept objects | Extend the recipe to marks and baselines; findings raised under a replaced expectation are proposed for withdrawal | Both |
| 10 | Push-back relies on the model for decisions | After the query check or `case.save`, code lists decision notes on the targets used; push-back answer offers "old holds / this once / replace" | Both |
| 11 | No steering, no "stuck" | Mid-run messages enter the next package; three failed steps in a row end the run | Both |
| 12 | Digit rule too blunt | Allow digits inside handles, names, quoted SQL and values quoted from the request | Both |
| 13 | Repeat approvals; no sign-in bootstrap | Standing approval per kept test case for interactive runs; a person records the first sign-in flow | Tester |
| 14 | Metric and tie-out not buildable | A metric is a confirmed, parameterised kept query; tie-out only when the answer's query and the control share named parameters; allow several sources per subject | Analyst |
| 15 | Lesson text and model-less runs | Rejection asks one line why; scheduled runs use a code-only finish | Both |

### What to remove from the core

- Pinned attachments and `as_of` reads on the map and dictionary (keep "following" only).
- `map.diff` by build; the sweep already reports new, gone and changed screens.
- Four metric kinds and the metric compiler.
- Importance from usage; ask at onboarding and let people set it.
- Deputy and the 14-day escalation; keep "raised to the top of the queue".
- Review dates on lessons and expectations.
- Pairwise generation, the stable-hash locator level, the accessibility scan and layout facts as standing checks, browser and viewport parameters.
- Scheduled tester runs (U17); keep scheduling for tracked queries only.
- Estimates from past runs (S7).
- Two-person draft merging (4.4).
- All specific recipes except the two general ones, the two onboarding ones and `correct-a-kept-thing`, until the test set asks for them; shrink the test set to match and use the person runner on a sample.
