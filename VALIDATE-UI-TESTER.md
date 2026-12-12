# Validation: would the UI tester design behave like a very good junior tester?

Scope read: DESIGN.md sections 0.1, 0.3–0.9, 1.2–1.4, 3. Nothing is built, so every judgement is about the text. Where the text is silent, the step is marked "unclear" or "breaks", not assumed.

Short answer: the design is strong on memory, replay, evidence and honest status. It is weak on the live, model-driven half of the job: no tester recipe is written out, the browser tools are not defined, safety on an unmapped application rests on marks nobody has made yet, and defects are not reproduced before they are reported.

## 1. Walk-throughs

Marks: OK = the text covers it; unclear = named but not specified; breaks = the text as written gives a wrong or unsafe result.

| # | Request | Recipe (0.3) | Trace through the design | Weakest step | Would a good junior do better? |
|---|---|---|---|---|---|
| 1 | First day on an unfamiliar internal application | Learn a site or an area | Notebook "New: empty store" (1.1) OK. Sign-in per role (U3) OK if secrets exist. Model clicks through with `act`; map writer stores screens (U4) OK. Outline shown to the person OK. | **Breaks.** "The act tool refuses a dangerous element" (0.7), but `dangerous` is a mark on `element` and on day one nothing is marked. The text does not say who marks or when. Learn has no written steps, tool list, stop rule or coverage rule. | Yes. Asks first: which accounts, what must not be touched, is there a user guide. Reads before clicking. |
| 2 | "Here are the acceptance criteria for the new limit rule, test it" | Test against a requirement | Model turns text into `requirement` rows: unclear, no tool named. `cases.generate` gives at, just under, just over (OK). Expected source "Requirement: pass or fail at once" (0.3). `path.run_table` runs rows without the model (OK). Coverage by requirement (U14) OK. | **Unclear.** The model's reading of the rule becomes a "Requirement" expectation with no person check. A misread "over" versus "at or over" gives a confident false pass. Cumulative daily limits need starting data; no set-up tool. | Slightly. Reads the boundary wording back to the lead before running. |
| 3 | Ten-field form with dependent fields | Design cases for a form or rule; Run cases over a table | `cases.generate` takes "fields with type, minimum, maximum, required, options; technique". Variant templates OK. | **Breaks.** No parameter for dependencies or constraints, so pairwise produces impossible rows. `path.run_table` replays one fixed path; a row that hides a field fails as "Locator", not as a case result. Per-row expected (which message, on which field) has no format. | Yes. Draws the dependency table first and drops impossible combinations. |
| 4 | Maker-checker approval across two roles | Test a flow across roles | `switch_role`, `capture`, saved session per role (0.3, U3) OK. One test, replayable OK. Negative case via "wrong role" template OK. | **Unclear.** `capture` syntax and how the captured id reaches the checker's steps are not written. "Approve" may be marked dangerous; then the flow stops every run. | No, once the verbs are specified. This is a good fit. |
| 5 | New build needs regression | Run regression on a build | Replay without the model (U9), locator ladder (3.3), fixed failure classes (3.5), baseline with patterns (U10), result history (U13). | **Unclear.** Which tests form the set: `suite` is "later" (0.4). Where the build number comes from is not said. Healing level 4 is in 3.3 but "repair of a broken step by the model" is "later". | No. The bot is faster and more consistent here. Strongest area. |
| 6 | "This defect is marked fixed, verify it" | Verify a fix | "A finding marked fixed is replayed on the next build" (U12) OK when the finding is the bot's own. "Nearby checks" named only. | **Unclear.** `finding.steps` is not said to be a replayable path. A defect raised by a person elsewhere arrives as prose; no import, and the model must reproduce from text with no rule for "could not reproduce". | Slightly. First reproduces on the old build if available, then retests. |
| 7 | Exploratory testing of one area for an hour | Explore with a charter | Charter and step budget (0.3). Standing checks on every step (OK). Guess results stay "not yet confirmed" (OK). Draft findings after duplicate search (OK). | **Unclear to breaks.** Budget is steps, request is time; no number given. Older steps shrink to one line each (0.7), and nothing records which variants were tried on which field, so the model will repeat itself. | Yes. Keeps a running list of what was tried and what looked odd, and varies the attack. |
| 8 | Table with sorting, filtering, paging | None fits exactly (Check quality aspects or Explore) | Assertions list (3.4) has `count`, `text`. | **Breaks.** No way for code to read a column and check order, filter match or page totals. The model would judge order from the outline, against "the model never calculates". The skeleton rule "collapse repeated list rows to one" may hide the rows. | Yes. Checks sort both ways, filter edge cases, last page, row totals. |
| 9 | Report download totals must match the screen | Check the screen against the data | `download` assertion, `file.read` "rows to compare with the page" (0.3). | **Unclear.** File formats not stated. No tool sums rows or compares to a page value; `matches_query` compares page to a kept query, not file to page. | Equal if a compare tool exists; otherwise yes. |
| 10 | Screen changed layout but not text | Run regression; Check quality aspects | Reordered structure changes the skeleton hash, class "Changed screen", re-observe, side-by-side review (3.5, 0.9) OK. Code layout facts every step OK. | **Unclear.** A styling-only change leaves the hash equal. Vision check runs only "on a new or changed screen" (0.9), so it never fires. Golden images are "later" in 0.4 but implemented in 3.1 row 13. | Yes for visual changes: a person sees them at once. |
| 11 | Request that needs a destructive action | Any | Stop and ask before a dangerous action (0.9) OK in intent. | **Breaks as text.** 0.7 says the tool refuses and "the model cannot override it"; U2 says "never pressed without a person's approval". No approval mechanism or scope is defined. `test_data` records but nothing cleans up. | Equal on caution. Better on follow-through: gets approval once, does it, cleans up. |

Pattern: requests that reduce to "replay stored steps and compare" are well covered (4, 5, parts of 2 and 6). Requests that need live judgement or a tool not on the list (1, 3, 7, 8, 9) are thin.

## 2. Junior-quality checklist

| Quality | Rating | Evidence |
|---|---|---|
| Follows instructions exactly | Partly | Recipes steer the run, but no tester recipe is written. One request maps to one recipe; multi-part requests have no rule. |
| Asks when unsure rather than guessing | Partly | Questions with owner and stored answer (0.9) are good. Stop triggers name "the question frame", an analyst idea; the tester has no equivalent (scope, role, data, expected result). |
| Knows the expected result before acting | Met | Expected source table; "Guess … never shown as pass" (0.3). Weak point: model-read requirements count as "Requirement". |
| Never reports an unreproduced defect | Not met | No reproduce step anywhere. 3.5 reports an assertion failure "as a possible defect". `path.minimise` is "later". `finding` has no reproduction count. |
| Shows evidence | Met | Screenshot per step, trace per run, which locator matched, evidence on findings. |
| Keeps notes others can use | Met | Steps logged by code, paths with outcomes, typed notes, versions read per run. |
| Does not repeat finished work | Met in design | Map, routes, "done before?" search, replay without the model. Depends on screen identity working (section 3). |
| Learns from corrections | Partly | Lessons (0.9, J6). Not said who writes the lesson line, and the step package (0.7) has no block or size for lessons, events or failed expectations. |
| Knows and states what was not tested | Met | Statuses include blocked and not run; "Every report lists what was not tested" (U14). |
| Escalates what matters | Partly | Importance ordering and review queue. Two marks for one idea: `risk` (0.3) and `importance` (0.9). No link to a defect tracker; notifications are "later". |
| Is safe | Partly | Environment allow-list is solid. Dangerous marks have no source; refusal versus approval conflict; clean-up is recorded, not done. |
| Fast enough to be useful | Unknown | Replay is fast. Live work is one model call per action; no step limit, time estimate or parallel runs are stated for the tester. |
| Any ordinary request without a new feature | Partly | "Adding a kind of request needs no code" (S5) holds only when the tools exist. Missing: table read, file-to-page compare, data set-up, upload, conditional steps. No general fallback recipe. |

## 3. Language-model fit

| Failure | Likelihood | Consequence | Cheapest guard |
|---|---|---|---|
| Wrong recipe picked from 17 similar names by "a small first call" | Medium | Wrong tools, wrong output | Show the chosen recipe and scope as the first line; person can change it. Add a general fallback recipe. |
| Loses its place in a long flow (older steps are one line each) | High | Repeats or skips work | Add a code-kept progress block: recipe step, checklist, visited and remaining. |
| Page outline larger than the 1,500-token "latest result" slot | High on real bank screens | Truncated page; model acts blind | Define `observe` limits: collapse rows, group by landmark, open a region by handle. |
| Acts on the wrong one of several similar elements (row buttons) | Medium | Wrong record changed | Handles carry row context; code checks the handle's name matches the model's stated intent before acting. |
| Pages the outline cannot represent: canvas, custom grids, rich editors, iframes, virtual lists | Medium, certain on some applications | Silent gaps reported as coverage | Detect by code (canvas area, frames, scroll containers); mark the screen "not readable" and list it under not tested. |
| Waits and timing; "settle" is undefined | High | False failures, flaky class noise | Define settle: network idle, no outline change for a set time, a ceiling; record the wait used. |
| Flow longer than the step limit | Medium | Ends with no result | State the limit per recipe; on reaching it, save progress and offer to continue. |
| Map stale or wrong | Medium | Replays to a wrong place | Already partly covered (1.4 Staleness). Add: check the screen identity after every replayed transition. |
| Screen identity splits one screen into many (role-specific buttons, optional sections, error messages) or cannot tell a state from a new screen | High | Map bloat; U4 fails; routes break | Replace exact hash with a similarity threshold on the skeleton; define state as "same URL template, skeleton within threshold or overlay present". |
| URL template misses non-numeric ids | Medium | One screen per record | Per-app patterns, plus the similarity rule above. |
| Misreads a requirement into a wrong expected value | Medium | False pass with full confidence | Person confirms the case table once before the first run. |
| Vision check noise | Medium | Review queue fills; people stop reading | Run only on importance-critical screens; require two agreeing runs; keep it out of pass or fail. |
| Standing accessibility checks flood reports | High on internal tools | Real findings buried | Baseline existing issues per screen; report only new ones. |

## 4. Internal consistency

| # | Problem | Where |
|---|---|---|
| 1 | No UI tester recipe is written. The only example is the analyst's. Tools, prepared searches, finish types and stop values are unknown for all 17. | 0.3, 0.7 |
| 2 | `observe`, `act`, "settle", "dialogs" are named in U1 only. Parameters, returns and the outline format of a live page are not defined. | 0.3 |
| 3 | Tool lists are "in `HANDOFF.md`", yet 0.6 says that file "still describes the earlier, narrower version". The step package still loads "the rules in `HANDOFF.md` 2". | Header, 0.6, 0.7 |
| 4 | Dangerous action: refuse with no override (0.7) versus approval (U2, 0.9). | 0.7, 0.3, 0.9 |
| 5 | Golden image: implemented (3.1 row 13) versus "later" (0.4). AI visual judgement: "later" (3.1) versus built in J7 (0.9). | 3.1, 0.4, 0.9 |
| 6 | Model healing: level 4 in 3.3 and "Heal" in 3.5 (U13) versus "repair of a broken step by the model" later (0.4). | 3.3, 3.5, 0.4 |
| 7 | Four overlapping units: `path`/`path_step`, `flow`, `test_step` and "test", `test_case`. Results are "one row per test run: test", but no `test` table is defined. | 0.3, 1.4, 3.1, 3.2 |
| 8 | Attachment kinds (1.2) omit requirement, test case, finding and expectation, though the tester works from them. | 1.2 |
| 9 | `search_entry.kind` omits path, flow and expectation; "done before?" cannot find a recorded path. | 0.8, 0.5 |
| 10 | Finish types `answer`, `clarify`, `cannot_answer` and "question frame" are analyst terms used as shared rules. | 0.7, 0.9 |
| 11 | Step package has no block for lessons, events, failed expectations or standing-check results, all of which "are put in front of the model". | 0.7, 0.9 |
| 12 | Named but undefined: `checks`, `heal_event`, `quarantine`, `suite`, `note` columns, `test_data` columns, `capture`, `switch_role`, how a state differs from a screen, source of the build number, live handles versus map element ids. | 3.1, 3.3, 0.3, 1.4 |
| 13 | `risk` (0.3) and `importance` (0.9) mark the same thing. | 0.3, 0.9 |
| 14 | Route query takes states; `map.route` takes screens. The walk does not remove visited states, so it can grow very large on a dense map. | 1.4 |
| 15 | The 3.2 example "refund-payment" starts as checker and clicks "New payment". | 3.2 |
| 16 | Lessons: "that becomes a standing line" does not say who writes it or who approves it. | 0.9 |

A builder could implement S1–S6, the map tables, replay, the locator ladder and failure triage from this text. A builder could not implement the live run loop for the tester, any recipe, the safety gate or clean-up.

## 5. Over-building

Cut or defer without hurting the target:

| Item | Why it can wait |
|---|---|
| Vision model check (J7) | Code layout facts cover most of it; noise risk is high. |
| Review dates and sampling of kept things (J9) | Useful only once there is a large confirmed store. |
| Quarantine by pass-rate rule, `request` and `mock` steps, generated Playwright code and YAML as two text forms | Regression-product features; steps as rows plus direct replay are enough. |
| Pairwise generation | Boundary, class and required-field rows cover most junior work; add with constraints later. |
| Accessibility scan on every new state | Make it a recipe run on request, with a baseline. |
| Expectations proposed from history; daily summary | Person-set expectations and the review queue come first. |
| 17 recipes at once | Start with six: learn, test against a requirement, record and run, explore, verify a fix, report. Add the general fallback. |
| Rows match in "done before?" | Analyst feature; not needed for the tester. |

Do not cut: expected-source statuses, map reuse, standing console and network checks, questions and lessons, the not-tested list.

## 6. Verdict

Built exactly as written, this would be a dependable regression runner with excellent records and honest reporting, not yet a really good general junior tester. It keeps notes, shows evidence, never shows a guess as a pass and reuses what it learned; in those habits it matches or beats a diligent junior. It falls short where a junior earns trust on the first day: it has no written procedure for any tester request, no defined way to see and act on a live page, no safe behaviour on an application nobody has marked up, no reproduction before reporting a defect, and no tools for common work such as tables, dependent fields and file totals. The model-facing step package also lacks any record of progress within a task, so long or exploratory work will drift.

**Score: 5.5 / 10.** The three changes that raise it most: write out the tester recipes with the live browser tools; make safety work by default on unmarked elements with a defined approval path and clean-up; add reproduce-before-report. With those, about 7.5.

### Ranked fix list

| # | Change to make in the design |
|---|---|
| 1 | In 0.7, write out at least six tester recipes in the YAML form (when, prepared, tools, steps, finish, stop), plus one general "other tester request" recipe that plans, asks, then acts. |
| 2 | In 0.3, define `observe` and `act`: parameters, verbs (click, fill, select, upload, key, hover), the live outline format and size rule, live handle lifetime, and "settle". |
| 3 | In 0.3 Safety, add a default rule: code treats any unmarked element whose name or role suggests delete, submit, approve, send, pay or cancel as dangerous until a person clears it. State who marks and where. |
| 4 | Resolve 0.7 versus U2: dangerous actions are refused unless a person approves that element for that run; define the approval record and its scope. |
| 5 | In 0.3 and 3.5, add "reproduce": before a finding leaves draft, code replays its steps from a clean start; store attempts and successes on `finding`; a finding that did not reproduce is filed as an oddity. |
| 6 | In 0.7, add a "Progress" block to the step package, kept by code: current recipe step, checklist of cases or screens done and left, variants tried. Also add blocks and sizes for lessons, events and failed checks. |
| 7 | In 0.9 "Stop and ask", add tester triggers: scope unclear, no role or sign-in, no starting data, requirement wording ambiguous, expected result unknown for an importance-critical case. |
| 8 | In 0.3, a case table whose expected values the model derived from a requirement is shown to a person once before its first run; only then is its source "Requirement". |
| 9 | In 0.3, add `table.read` (column values across pages) and assertions `sorted`, `all_rows_match`, `total_equals`; add `compare` for file rows against page values, with sums done by code. |
| 10 | In `cases.generate`, add a constraints parameter (field depends on field); in `path.run_table`, allow conditional steps and a per-row expected message and field. |
| 11 | In 1.4, replace exact skeleton-hash equality with a similarity threshold; define state versus screen; allow per-app id patterns in the URL template; record role per element, not per screen copy. |
| 12 | In 0.3, define test data set-up and clean-up: a set-up path per case, a clean-up path run by code at the end, and "not cleaned" shown in every report. |
| 13 | Merge `path`, `flow`, `test_step` and "test" into one model and define the `test` row; add requirement, test case, finding and expectation to attachment kinds (1.2) and path and flow to `search_entry.kind` (0.8). |
| 14 | Remove the dependency on `HANDOFF.md`: move the role rules and tester tool list into this document; settle golden image, vision check and model healing as either built or later, in one place. |
| 15 | In 0.3, add a code check for screens the outline cannot represent (canvas, frames, virtual lists) that marks them "not readable" and lists them under not tested; state a step limit and a time estimate per recipe. |
