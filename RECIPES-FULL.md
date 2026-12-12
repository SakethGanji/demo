# Recipes

The written procedures the two bots follow. Companion to `DESIGN.md`; section numbers below refer
to it. Nothing here is built. Step limits and decision budgets are starting values.

A recipe is data, not code. The general recipe of each bot and the two onboarding recipes
(`learn-a-source`, `learn-an-area`) come first. The others are written here because they are the
commonest kinds of request. More are added only where the test set shows the general recipe
handles a kind of request badly (section 8).

## Rules for all recipes

**Form.** Every recipe has six keys.

| Key | Meaning |
|---|---|
| `when` | The kind of request it fits. A small first call picks the recipe; the person sees the pick and can change it |
| `prepared` | What code searches for before the first step. The results fill the "prepared matches" block |
| `tools` | The recipe's own tools. The shared tools below are added to every recipe and are not repeated |
| `steps` | The procedure |
| `finish` | The finish types allowed |
| `stop` | `steps`: the step limit. `decisions`: the decision budget, counting blocking questions plus review-card items |

**Shared tools, in every recipe:** `context.search`, `context.read`, `plan.set`, `plan.tick`,
`note.add`, `worknote.write`, `recipe.switch`, `finish`.

**Finish types.**

| | Analyst | Tester |
|---|---|---|
| The work is done | `answer` | `report` |
| A blocking question | `clarify` | `ask` |
| Cannot be done: what is missing, the nearest thing that can be done, who to ask | `cannot_answer` | `cannot_test` |
| Stopped part-way | `partial` | `blocked` |

**Rules.**

1. Step 1 is always the **purpose line**: one line saying what the request is for and whether a
   different question would serve better. It is shown to the person, who may ignore the suggestion.
2. **Push back before working.** If the instruction conflicts with a confirmed metric,
   requirement, expectation or decision note, or names something deprecated, show both, ask which
   holds, and store the answer as a decision note. Code puts such conflicts in the Flags block.
3. **Interrupt only to unblock.** A run stops for a person only on the triggers in 4.9. Every
   other question is a question note (`note.add`) and waits on the review card.
4. **Plan in the open.** `plan.set` before the work and `plan.tick` after each item. The person
   sees both, with expected steps and time from past runs, or "no history".
5. **Write working notes as you go** with `worknote.write`: what was tried, dead ends, where
   things are, what the person prefers. No confirmation is needed.
6. **Numbers by reference.** Any figure in model-written text is a reference such as `{r3.total}`
   or `{t12.failed}`. The model does no arithmetic.
7. **Every finish starts with** "What I am unsure about and would check with you", in the bot's
   own marked words.
8. **Switch freely.** `recipe.switch` may be called as often as needed; each switch is recorded
   with its reason. If nothing fits, use the general recipe.
9. **"What else?"** (up to three further checks, labelled as suggestions) ends analysis and
   exploration recipes only.
10. **Code does the rest, without being asked:** the hand-over on every stop, the question about
    what was said in the conversation, the draft lessons, the one review card, the source line and
    the list of lessons shown. Recipes do not repeat these as steps.
11. **Failure class is read, not chosen.** Code sets the class of every failed test step (6.6).
12. At the step limit the run ends as `partial` (analyst) or as `report` with "not tested" filled
    (tester). The person can extend it.

## Data analyst

```yaml
recipe: general-analysis
when: no other recipe fits, or the request mixes several kinds of work
prepared: working notes; dictionary entries, metrics, kept queries, kept answers, notes, events and lessons that match the request
tools: [data.profile, data.stats, sql.run, kept.run, data.compare, data.breakdown, data.trend, data.match, file.load, result.export]
steps:
  - "Purpose line: what the request is for, and whether a different question would serve better."
  - "Read the working notes, the flags and the prepared matches. Push back on any conflict or deprecated name before working."
  - "Fill the question frame: measure, population, period, grain, purpose. Mark each slot stated, from a metric, or assumed. Clarify on an empty slot or on two readings that change the result. Read back an assumed slot on a critical subject."
  - "plan.set with the results needed, in order."
  - "Work the plan one result at a time. Use kept.run when a metric or kept query fits the frame; otherwise sql.run with the key stated. Read the checks on each result before going on. plan.tick after each item."
  - "Resolve every check warning, or state why it does not apply. Record dead ends with worknote.write."
  - "What else? Name up to three further checks as suggestions."
  - "finish with answer in the template, unsure field first. Use partial if the frame is only partly answered."
finish: [answer, clarify, cannot_answer, partial]
stop: {steps: 40, decisions: 8}
```

```yaml
recipe: learn-a-source
when: a data source is new, or a notebook starts new on a subject whose dictionary is thin
prepared: working notes; the dictionary outline; attached files; notes and events for the subject
tools: [data.profile, data.stats, sql.run, mark.propose]
steps:
  - "Purpose line: what the person wants to use this source for, and what they most need to know first."
  - "Read the dictionary outline with context.read and any attached files. plan.set."
  - "mark.propose with field safe: the columns to mark safe, by table, as one proposal built from names, types and counts. Ask for this one approval now with clarify. If it is not given, go on with counts only."
  - "Choose the tables likely to be critical from usage counts, row counts and joins. For each, use data.profile to find what one row is, the key columns, duplicates, the date range and the last load."
  - "mark.propose for row_is, key_columns, meaning, owner and importance. State the basis of each: observed, read in a file, or assumed."
  - "Record what was learned and what stayed unclear with worknote.write."
  - "Write the ten questions that matter most as question notes: which tables matter, who owns them, known quirks, what is deprecated, what must not be quoted. Address each to an owner where one is known."
  - "finish with answer: a one-page summary of what the source holds, the critical tables, owners, what is still masked, and the questions."
finish: [answer, clarify, cannot_answer, partial]
stop: {steps: 40, decisions: 15}
```

```yaml
recipe: answer-a-question
when: a figure, a list or an explanation from the data is asked for
prepared: working notes; dictionary entries, metrics, kept queries, kept answers, notes, events and lessons that match the request
tools: [data.profile, data.stats, sql.run, kept.run, data.compare, result.export]
steps:
  - "Purpose line: what the figure is for, and whether a different question would serve better."
  - "Read the flags and the prepared matches. Push back on any conflict or deprecated name before working."
  - "Fill the question frame. Clarify on an empty slot or on two readings that change the result. Read back an assumed slot on a critical subject. Do not ask about purpose alone."
  - "plan.set. If a kept answer fits the frame in population, period and grain, use it. If a metric or kept query fits, run it with kept.run. A near match is shown as near, not used."
  - "Otherwise query in stages with sql.run, stating the key. plan.tick after each result."
  - "Resolve every check warning, or state why it does not apply."
  - "finish with answer in the template, unsure field first. If the data cannot answer, finish with cannot_answer."
finish: [answer, clarify, cannot_answer, partial]
stop: {steps: 15, decisions: 5}
```

```yaml
recipe: explore-a-table
when: one table or a few columns are new or unfamiliar
prepared: working notes; the table's dictionary entry; notes, events and expectations on the table; kept queries that read it
tools: [data.profile, data.stats, sql.run, mark.propose]
steps:
  - "Purpose line: what the person will use the table for, and so which columns matter."
  - "plan.set. Profile the table with data.profile, then the columns that matter. A masked column gives counts only; propose columns to mark safe with mark.propose if values are needed."
  - "State what one row is and which columns identify it. Check for duplicates with sql.run."
  - "mark.propose for row_is, key_columns and meaning, each marked observed or assumed."
  - "Record quirks and dead ends with worknote.write. Write questions for the table's owner as question notes."
  - "What else? Name up to three further checks as suggestions."
  - "finish with answer: the profile, what one row is, what looks odd, and the questions."
finish: [answer, clarify, cannot_answer, partial]
stop: {steps: 15, decisions: 6}
```

```yaml
recipe: compare
when: A is set against B - two periods, two groups or two sources
prepared: working notes; metrics and kept queries for the measure; events overlapping either side; notes and lessons on the tables
tools: [sql.run, kept.run, data.compare, data.match, data.stats, file.load]
steps:
  - "Purpose line: what the comparison is for, and whether these are the right two sides."
  - "Read the flags and the prepared matches. Push back on any conflict before working."
  - "Fix the measure and both sides in the frame. Confirm both sides cover complete periods. plan.set."
  - "Run data.compare. plan.tick."
  - "For two sources that should agree, run data.match on the key. Keys are compared exactly. Use normalise only if the person asked for it or agrees, and report it."
  - "finish with answer: both values, the difference, the groups or records that explain it, and what stays unexplained."
finish: [answer, clarify, cannot_answer, partial]
stop: {steps: 15, decisions: 5}
```

```yaml
recipe: why-did-it-move
when: a number changed and needs explaining
prepared: working notes; the metric or kept query for the number; events overlapping the period; expectations and tracked points for it; notes and lessons on the tables
tools: [sql.run, kept.run, data.compare, data.breakdown, data.trend, data.profile]
steps:
  - "Purpose line: what the explanation is for, and whether the change is real or needs confirming first."
  - "Fill the frame for the number and both periods. plan.set."
  - "Rule out the data first: last load, load size, a changed rule or metric version, events for the period."
  - "Run data.trend to place the change in time. plan.tick."
  - "Run data.breakdown on the likely columns. Follow the largest contributor one level down."
  - "If no event explains the change, write a question note to the owner."
  - "What else? Name up to three further checks as suggestions."
  - "finish with answer: what explains the change, how much of it, and what stays unexplained."
finish: [answer, clarify, cannot_answer, partial]
stop: {steps: 25, decisions: 6}
```

```yaml
recipe: done-before
when: a problem or question is described that may already be known
prepared: working notes; kept queries, kept answers, tracked queries, metrics, notes and run summaries that match by words or by the tables and columns named
tools: [sql.run, kept.run, data.match, query.keep, query.track]
steps:
  - "Purpose line: what the person needs - the old answer, a fresh run of it, or to know whether this is new."
  - "Restate the request as table, column and condition."
  - "Read the prepared matches. Fit comes before trust; when a confirmed match and a closer draft both appear, show both."
  - "If one fits, answer from its record and history, and re-run it with kept.run if a fresh value is wanted."
  - "Otherwise write a query with sql.run, show the count and five rows, and ask if this is what was meant. For a list of records, compare its keys with the nearest stored query using data.match."
  - "On yes, query.keep, or query.track if it should run again."
  - "finish with answer: each match with why it matched, its trust level and its history; or the new result."
finish: [answer, clarify, cannot_answer, partial]
stop: {steps: 15, decisions: 4}
```

```yaml
recipe: track-over-time
when: a value, an issue or a check should run on a schedule, or a tracked rule should change
prepared: working notes; metrics, kept queries and tracked queries that match; expectations on the measure; the owner of the tables
tools: [sql.run, kept.run, metric.define, query.keep, query.track]
steps:
  - "Purpose line: what will be watched and what someone will do when it moves."
  - "Agree the rule in words and as a query. Point to a metric if one exists; if the measure has no home, metric.define."
  - "Run it once with sql.run or kept.run. Show the value and the checks."
  - "query.keep, then query.track with kind, owner and schedule."
  - "For a rule change on an existing tracked query, call query.track on it: code makes a new version, runs old and new on the same day and marks the history."
  - "finish with answer: the rule, the first value, the schedule, the owner, and what would count as unexpected."
finish: [answer, clarify, cannot_answer, partial]
stop: {steps: 15, decisions: 5}
```

```yaml
recipe: correct-a-kept-thing
when: a kept query, metric, answer or tracked query is found to be wrong, and its handle is given or found
prepared: working notes; the kept thing with its versions; notes and lessons on it
tools: [kept.dependents, kept.revise, kept.rerun_dependents, sql.run, kept.run]
steps:
  - "Purpose line: what is wrong, since when, and what the person needs first - the right number or the list of who was affected."
  - "kept.dependents on the handle. Show what used it and who received a value from it. plan.set."
  - "Work out the fix with sql.run and show old against new for one period."
  - "kept.revise with the change and the reason. The thing and its dependents are now marked needs review."
  - "kept.rerun_dependents. Show old and new value for each dependent. List the ones that could not be re-run."
  - "Record what caused the mistake with worknote.write."
  - "finish with answer: the correction note - what was wrong, the new version, each dependent with old and new value, and who received the old value. A person confirms before the new version goes live."
finish: [answer, clarify, cannot_answer, partial]
stop: {steps: 20, decisions: 6}
```

## UI tester

```yaml
recipe: general-testing
when: no other recipe fits, or the request mixes several kinds of work
prepared: working notes; the map outline; screens, requirements, test cases, findings, notes, events and lessons that match the request
tools: [map.route, observe, act, verify, table.read, replay, cases.generate, path.run_table, case.save, finding.draft]
steps:
  - "Purpose line: what the testing is for, and whether a different check would serve better."
  - "Restate the request: area, roles, what correct means and where that comes from. Push back on any conflict with a confirmed requirement or expectation."
  - "Ask if scope, role, sign-in, starting data or a critical expected result is missing."
  - "plan.set: what will be checked, in order of importance, and what will not."
  - "Work the plan. Reuse stored routes with map.route and stored paths with replay. Use verify for every expected result; save cases with case.save and their source. plan.tick after each item."
  - "For each failure, read the failure class, then finding.draft."
  - "Record dead ends and what was learned about the application with worknote.write."
  - "finish with report in the template, unsure field first: results, findings, not tested, not cleaned."
finish: [report, ask, blocked, cannot_test]
stop: {steps: 60, decisions: 10}
```

```yaml
recipe: learn-an-area
when: an application or an area is new, or the map is missing or old
prepared: working notes; the map outline; attached files such as a user guide; notes and events for the application
tools: [map.sweep, observe, act, mark.propose]
steps:
  - "Purpose line: what the person will test here first, and so which parts to learn first."
  - "Ask for the roles to use if none is given. Read the map outline and any attached guide. plan.set."
  - "map.sweep for each role. It follows menus and links with GET requests only."
  - "For each new screen, by area: observe, state its purpose, and list its controls. Open dialogs and tabs with act. Do nothing dangerous; a control that would send a non-GET request is held by code and marked."
  - "mark.propose for dangerous controls found, the purpose of each screen, and the class of each amount, rate or total: fixed, computed or free."
  - "Record how the application is laid out and what could not be reached with worknote.write."
  - "Write the ten questions that matter most as question notes: which screens matter, who owns each area, which controls are safe to use, what test accounts and data exist."
  - "finish with report: screens found, screens not reached and why, screens not readable, dangerous controls, and the questions."
finish: [report, ask, blocked, cannot_test]
stop: {steps: 60, decisions: 15}
```

```yaml
recipe: test-a-requirement
when: a requirement or acceptance criteria are given
prepared: working notes; requirements, test cases, flows, findings, expectations, notes and lessons that match; the screens the text names
tools: [map.route, observe, act, verify, requirement.add, cases.generate, case.save, path.keep, path.run_table, finding.draft]
steps:
  - "Purpose line: what the requirement protects, and whether the cases should go beyond its wording."
  - "Split the text into single requirements with requirement.add. Ask about any that is ambiguous. Push back if one conflicts with a confirmed requirement."
  - "plan.set. For each requirement, propose cases with the expected result. Use cases.generate for limits and combinations."
  - "Show the case table once for approval, boundary rows first. Only then is its source requirement."
  - "Record the base path if none exists and name it with path.keep. Save the cases with case.save."
  - "Run the cases with path.run_table or verify. plan.tick per requirement."
  - "For each failure, read the failure class, then finding.draft."
  - "finish with report by requirement: pass, fail, blocked, not run, not yet confirmed."
finish: [report, ask, blocked, cannot_test]
stop: {steps: 60, decisions: 10}
```

```yaml
recipe: design-and-run-cases
when: a form or a rule has many inputs or conditions
prepared: working notes; the screen and its elements; requirements, expectations and test cases on it; notes and lessons on it
tools: [observe, act, verify, table.read, cases.generate, case.save, path.keep, path.run_table, finding.draft]
steps:
  - "Purpose line: which rule or risk the cases are for."
  - "Read the screen. List each field: type, limits, required, options, what it depends on, and where each rule comes from."
  - "plan.set. Generate rows with cases.generate, with constraints between fields. Add the expected message and field for each row."
  - "Show the table once for approval, boundary rows first."
  - "Record one base path, name it with path.keep, and save the cases with case.save."
  - "Run the table with path.run_table. Check any result table on the page with table.read and verify. plan.tick."
  - "For each failing row, read the failure class, then finding.draft."
  - "finish with report: rows run, rows failed, variants not tried, not cleaned."
finish: [report, ask, blocked, cannot_test]
stop: {steps: 40, decisions: 8}
```

```yaml
recipe: run-regression
when: a new build arrives, or a set of stored tests should be run again
prepared: working notes; test cases by suite and importance; findings marked fixed; events for the build; lessons on the areas covered
tools: [map.sweep, map.diff, replay, observe, finding.draft]
steps:
  - "Purpose line: what the build changes, and so what the run must show."
  - "map.sweep. List screens never seen before first; they have no tests."
  - "Select tests by suite or importance. State what is excluded. plan.set."
  - "replay the selection. Code first lists the dangerous elements the run will touch and asks for one approval."
  - "Read only the differences. For each failed step, read the class code set: screen_changed - observe that screen so the map is updated, and compare with map.diff; assertion - finding.draft; environment or data_missing - list as blocked; element_not_found - list the path for re-recording; flaky - list with its count."
  - "replay the tests of findings marked fixed in this build. plan.tick."
  - "finish with report: never-seen screens, differences, new findings, retest results, not tested."
finish: [report, ask, blocked, cannot_test]
stop: {steps: 30, decisions: 8}
```

```yaml
recipe: explore-with-a-charter
when: the request is to look for problems in an area within a budget
prepared: working notes; the map of the area; findings, notes, events and lessons on it; paths already recorded there
tools: [map.route, observe, act, verify, table.read, finding.draft]
steps:
  - "Purpose line: what kind of problem matters most here, and whether the area is the right one."
  - "Write the charter with plan.set: mission, area, roles, step budget."
  - "Try first what the map shows was never exercised, then variants of what was. Keep the list of variants tried current with plan.tick."
  - "Record each oddity as it appears, with its step, using worknote.write."
  - "For anything that looks wrong, finding.draft. Code reproduces it before it leaves draft."
  - "What else? Name up to three further checks as suggestions."
  - "finish with report at the budget: session notes, draft findings, what was not reached."
finish: [report, ask, blocked, cannot_test]
stop: {steps: 60, decisions: 8}
```

```yaml
recipe: write-up-a-finding
when: something is wrong or odd and should be reported
prepared: working notes; findings that match by words or by screen; the requirement or expectation that gives the expected result; lessons on the screen
tools: [replay, observe, act, finding.draft]
steps:
  - "Purpose line: who will read the finding and what they need to act on it."
  - "Make sure the steps are a stored path. If not, record them with observe and act."
  - "finding.draft with title, path, expected with its source, and actual. Code searches for duplicates and replays the steps from a clean start."
  - "If a likely duplicate is returned and it is the same problem, call finding.draft again with duplicate_of to add a sighting."
  - "Read the reproduce counts. Every time - defect. Some times - defect marked intermittent. Never - oddity."
  - "finish with report: build, role, data, steps, expected with source, actual, evidence, reproduce counts. Leave severity for a person."
finish: [report, ask, blocked, cannot_test]
stop: {steps: 15, decisions: 4}
```

```yaml
recipe: correct-a-kept-thing
when: a kept test case, expected result, baseline, requirement or flow is found to be wrong, and its handle is given or found
prepared: working notes; the kept thing with its versions; results and findings that read it; notes and lessons on it
tools: [kept.dependents, kept.revise, kept.rerun_dependents, replay]
steps:
  - "Purpose line: what is wrong, since which build, and what the person needs first - the corrected result or the list of what relied on it."
  - "kept.dependents on the handle. Show the tests, results and findings that used it, and who received a report. plan.set."
  - "kept.revise with the change and the reason. The thing and its dependents are now marked needs review."
  - "kept.rerun_dependents on the current build. Show old and new status for each test. Use replay for any test that needs a different build."
  - "Record what caused the mistake with worknote.write."
  - "finish with report: the correction note - what was wrong, the new version, each affected result and finding, and who received the old result. A person confirms before the new version goes live; code then marks earlier passes that read the old version as passed under a replaced expectation and reopens findings closed on them."
finish: [report, ask, blocked, cannot_test]
stop: {steps: 20, decisions: 6}
```
