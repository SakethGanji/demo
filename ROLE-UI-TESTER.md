# The general UI tester: the whole role, and how far the design covers it

Companion to `DESIGN.md`. It uses that document's names (U1–U10, section numbers, table names) and does not change it. It replaces the scope of the earlier `person-ui-tester.md`, which was briefed as a regression side check. The role here is the full job of a skilled tester. Regression, toggles and negative cases are examples of it.

## 1 and 2. The whole role, and coverage

One table, so each activity is read once. "Covered" is judged strictly: a feature only listed in the section 3 menu, with no work item, counts as "partly" at best.

| # | Activity | What the person does | Covered | Where in the design, and what is missing |
|---|---|---|---|---|
| **A** | **Knowing what "correct" means** | | | |
| 1 | Requirements and acceptance criteria | Reads the requirement, splits it into checkable statements, asks about unclear ones | No | A file can be attached (1.2). Nothing stores a requirement or links a test to one |
| 2 | Learning the application | Walks every screen as each role and draws a map | Yes | U3, U4, 1.4 |
| 3 | Test plan and risk | Writes what will and will not be tested, by which roles, in what order, and why | No | No plan object, no risk mark |
| **B** | **Designing tests** | | | |
| 4 | Design techniques | Derives cases with classes, boundaries, decision tables, state transitions, pairs | Partly | 0.4 has fixed templates per field type. No at-limit values, no combinations, no decision table. State transitions exist in the map but no cases are derived from them |
| 5 | Expected result before acting | Writes what should happen, and where that comes from, before the click | Partly | One row in 0.7 ("stored with its source"). No field, table or work item. U9 confirms only after the run |
| 6 | Test data preparation and cleanup | Creates the records a test needs and removes them after | No | Only `value_ref` variables |
| **C** | **Running tests** | | | |
| 7 | Functional testing of a feature | Checks each rule of a feature against the expected behaviour | Partly | `act` and assertions (3.4) can do it. The work list has no way to state the rule being checked |
| 8 | Negative and error handling | Enters wrong input and checks the message and that nothing was saved | Yes | U8, 0.4. "Nothing was saved" is not checked |
| 9 | Exploratory testing | Explores an area with a mission and a time limit, notes what looks wrong | Partly | "Learn a site" maps; it does not hunt for defects. No charter, no session notes |
| 10 | End-to-end flows across screens and roles | Follows one business case from start to finish, across roles | Partly | Paths and `flow` (3.1 row 8). A route has one role. No carrying of a value (a reference number) from one step to a later one |
| 11 | Permissions | Tries each action as each role, including by direct address | Partly | U2, "wrong role" variant. No role-by-action table |
| 12 | Data-driven runs | Runs one test over many rows of inputs | No | Values are variables, but there is no table of rows and no loop |
| 13 | Session, timeout, navigation, concurrency | Tries back, refresh, two tabs, expiry, two users on one record | Partly | Back and repeat-submit only (0.4) |
| 14 | Files: upload, download, export, print | Uploads good and bad files; opens the export and compares it with the screen | Partly | `download` assertion (3.4) says a file arrived. Nothing reads it. No upload tool |
| 15 | Emails and notifications | Checks the message was sent, to whom, with what content | No | One-time codes only (3.1 row 10, later) |
| 16 | Waiting on later results | Submits, then checks again when the batch or approval has finished | No | "Wait to settle" (U1) covers one page load only |
| 17 | UI against the data behind it | Compares what the screen shows with the stored record | No | Cross-bot attach is 0.6 item 10. No check uses it |
| **D** | **Qualities beyond function** | | | |
| 18 | Browsers and screen sizes | Repeats key tests in each supported browser and size | No | Not mentioned |
| 19 | Accessibility | Checks keyboard use, labels, contrast, focus order | No | The outline uses accessibility roles, but nothing is checked |
| 20 | Visual and layout | Notices overlap, cut-off text, misalignment, wrong colour | Partly | Screenshot assertion (3.4, build step 8). The model sees text only |
| 21 | Usability, consistency, content, spelling | Notes confusing wording, inconsistent labels, typing errors | Partly | Labels are in the map. No check, no recipe |
| 22 | Basic performance | Notes slow pages and slow steps | No | Step time is not recorded |
| **E** | **When the application changes** | | | |
| 23 | Regression | Reruns earlier tests on a new build and compares | Yes | U6, U7, U9 |
| 24 | Smoke check after deployment | Runs a short fixed set to see the build is usable | Partly | Replay and scheduler exist. No named set |
| 25 | Verifying a fix or new feature | Reruns the failing case, then tests nearby | Partly | Replay works. No link from a defect to its path |
| 26 | Maintaining tests | Updates tests when screens change | Yes | 3.3, 3.5, `map.diff`, proposals |
| **F** | **Reporting and working with others** | | | |
| 27 | Defect reporting and tracking | Writes steps, expected, actual, evidence, severity; avoids duplicates; follows status | Partly | `finding` table (0.7) and "Write up a finding". No status, severity, duplicate search or shortest steps |
| 28 | Retesting | Rechecks each fixed defect on the new build | No | — |
| 29 | Test report and coverage | Says what was tested, what passed, what was not tested | Partly | U10 reports one run. Coverage (0.6 item 5) counts visits to the map, not requirements checked |
| 30 | Documentation and handover | Leaves notes a colleague can continue from | Partly | Notebook brief and notes. No handover summary |
| 31 | Working with developers and the business | Asks questions, agrees what is a defect, reports clearly | Partly | `clarify` finish; note kind "question". Answers are not tied to a requirement |

Count: 4 yes, 16 partly, 11 no.

## 3. Is the design general, or still shaped around regression replay?

**Verdict: it is still shaped around regression replay.** The engine is general: browser, map, recording, replay, assertions, drafts. What decides "correct" is not. In almost every place, the expected result is "what happened last time, once a person confirmed it". A general tester's expected result comes first from a requirement or rule, and only sometimes from an earlier run.

| Where | What is regression-specific | General form |
|---|---|---|
| Section 0 use case | "Check whether the same thing happens now (regression)" is the stated goal | "Check that the application does what it should, and report what it does not" |
| 1.1 example | "Test the refund flow" means "look up the route and replay it" | It means: find the rules for refunds, design cases, run them, report |
| U7, 0.3 | The only comparison is today's outline against a stored outline | A check compares actual with an expected result. The stored outline is one kind of expected result |
| U9 | The baseline is confirmed after the run | Expected is written before the run with its source; U9 remains for cases with no rule |
| U8, 0.4 | Cases come only from a recorded path, one change each | Cases come from a field's rules or a requirement; a recorded path is one source |
| U5 | A path records what happened, not why it was run | A test case adds purpose, requirement, starting data and expected result |
| 3.2 | A test is steps plus assertions | Same, plus the fields above |
| 0.7 recipes | Six recipes: learn, record, regression, variants, failure, finding | See section 5 |
| 3.5 | Every class assumes a stored test being replayed | Add: requirement not met, test data missing, expected result unclear, blocked |
| 0.6 item 5 | Coverage is "which screens and elements were visited" | Coverage is first "which requirements have a passing, failing or missing test" |
| 0.8 `search_entry.kind`, 1.2 attachment kinds | No requirement, test case or plan | Add those kinds |
| U10 | A report on one run against its baseline | A report against the plan: done, failed, blocked, not tested |
| 0.5 step 4 | Milestone named "batch and regression" | "Run a set of tests without the model" |

What already generalises and needs no change: U1–U4, U6 as the run engine, 3.3, 3.4, drafts, the step package, the store contract.

## 4. Missing general capabilities, ranked

| # | Capability | Simplest way to add it | Who |
|---|---|---|---|
| 1 | Test from a requirement | Two tables: `requirement(id, text, source, status)` and `test_case(requirement_id, path_id, data, expected, expected_source, status)`. Results are pass, fail, blocked, not run, or not yet confirmed | Model splits the text and proposes cases. Person confirms. Code checks |
| 2 | Safe handling of destructive actions and test data | Promote the 0.7 guard to a work item: allowed environments, a `dangerous` flag on `element`, and a `test_data` table of records each run created, with a cleanup path | Code. Person approves each dangerous action |
| 3 | Test plan | One template stored as a note of kind `plan`: scope, out of scope, risks, roles, data, browsers, when to stop. Add a `risk` column on `screen` and `path` | Model drafts. Person approves. Code reports against it |
| 4 | Data-driven runs | One tool: `path.run_table(path, rows)`. Code loops with no model calls and returns counts plus the failing rows | Code |
| 5 | Test design by code | One tool: `cases.generate(fields, technique)`. From type, minimum, maximum, required and options it returns boundary, class or pairwise rows as a table for item 4 | Model supplies field rules and expected results. Code computes. Person picks |
| 6 | Multi-role flows | Two step verbs: `switch_role` (opens that role's saved session) and `capture` (stores a value from the page as a variable) | Code |
| 7 | Defect lifecycle and retest | Add to `finding`: severity, status, build found, build fixed, path, tracker reference. Search it before writing a new one. A finding marked fixed is replayed on the next build | Code searches and replays. Model writes. Person sets severity |
| 8 | Coverage against requirements | One query: each requirement with its test cases and latest results. Map coverage stays as the second view | Code |
| 9 | Exploratory session | One recipe with a charter: mission, area, step budget. Code runs the standing checks on every step (console, network, accessibility, timing, broken links). Output is session notes and draft findings | Model chooses where to look. Code checks |
| 10 | Waiting on later results | One step verb: `wait_until(condition, timeout)`, which reloads and checks at intervals. For longer waits, a scheduled second run | Code |
| 11 | UI against data | An assertion `matches_query(kept_query, parameters)`. It runs a query a person already kept in a data notebook, through the same read-only connection. No second bot is needed | Code. Person kept the query |
| 12 | Accessibility | One tool: `a11y.scan` (axe-core) on each new screen state, plus a keyboard-only walk of a path | Code. Model summarises |
| 13 | Browsers and screen sizes | Two run parameters on replay: `browser` and `viewport` | Code |
| 14 | Visual and layout | A screenshot on every step. Code tests plain facts: overlap, clipped text, sideways scroll, element off screen. Golden image comparison moves up from build step 8 | Code. Person reviews pictures |
| 15 | Files | `file.read` turns a downloaded CSV, spreadsheet or PDF into rows to compare with the page. A small set of upload files: valid, empty, too large, wrong type | Code |
| 16 | Result history | One row per test run: test, build, role, browser, result, class, duration. Gives history, flakiness and slow-step detection | Code |
| 17 | Smoke set | A `suite` label on paths | Person labels. Code runs |
| 18 | Emails and notifications | Later: a test mailbox read by one tool | Code |

## 5. Recipes a general tester needs

| Recipe | When it applies | Produces | Exists? |
|---|---|---|---|
| Learn a site or an area | New application or area | Map | Yes |
| Record a path | A person describes a flow | Path with outcomes | Yes |
| Plan testing | Start of a piece of work | Plan draft | No |
| Test against a requirement | A requirement or criteria are given | Requirements, cases, results | No |
| Design cases for a form or rule | Many inputs or conditions | Case table with expected results | Partly (variants) |
| Run cases over a table | A case table exists | Result per row | No |
| Explore with a charter | "Look for problems in X" | Session notes, draft findings | No |
| Test an end-to-end flow across roles | Maker then checker | One test with role switches | No |
| Check permissions | "Who can do what" | Role-by-action table | No |
| Smoke check | After a deployment | Short pass or fail list | No |
| Run regression on a build | New build | Differences from before | Yes |
| Verify a fix | A defect is marked fixed | Retest result, nearby checks | No |
| Check quality aspects | Accessibility, browsers, sizes, layout, speed, wording | Findings by kind | No |
| Check UI against data | A value on screen has a known source | Match or mismatch | No |
| Investigate a failure | A test failed | Class and explanation | Yes |
| Write up a finding | Something is wrong or odd | Defect, oddity or question | Yes |
| Report and hand over | End of work | Tested, failed, not tested, open questions | No |

## 6. What must stay out of the model's hands

| Job | Why code | What the model receives |
|---|---|---|
| Refusing dangerous actions and wrong environments | One wrong click can move money | "Refused: e137 is marked dangerous. Ask the person." |
| Generating boundary, class and pairwise rows | Models miscount and skip combinations | Row count and the first five rows, with a handle |
| Looping over a data table | Hundreds of identical steps | "200 rows: 196 pass, 4 fail", and the failing rows |
| Comparing actual with expected | Must be exact and repeatable | Differences only |
| Accessibility, layout, console, network and timing checks | Rule-based | Top issues by rule, with counts and a handle |
| Reading files and comparing with the page | Exact values | Mismatched cells only |
| Coverage and report numbers | Every number must come from a stored row | The table, ready to describe |
| Duplicate search for findings | Runs before the model writes | Top three matches with status |
| Recording test data and cleanup | Must not be forgotten | "3 records left behind", with handles |
| Result status | "Not yet confirmed" must never become "pass" | Status as a fixed word |

The model keeps: reading requirements, proposing cases and expected results, choosing where to explore, judging what looks odd, and writing findings. A person decides what is correct.

## 7. What the earlier narrow profile got right, and should be kept

- Expected result before acting, stored with its source (rule, business, guess).
- Guard against destructive actions as the first gap.
- One `finding` table for defects, oddities and questions, with a duplicate search.
- Recheck of fixed defects on the next build.
- Result history per path and build.
- A record of test data created.
- Risk marks and risk-first order.
- "Not tested" printed in every report.
- Shortest reproduction steps (`path.minimise`).
- Fixed failure classes before any model explanation.
- The honest position: a strong record-keeper and repeat-checker, a weak judge. Drafts stay drafts until a person decides.
