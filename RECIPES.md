# Recipes

The written procedures the bots follow. Companion to `DESIGN.md` 0.7. Each bot starts with six
written recipes and one general one. The longer lists in `DESIGN.md` 0.2 and 0.3 are added later as
more recipes; that needs no code.

**Rules for all recipes**

- A small first call picks the recipe. The person sees which one was picked and can change it.
- A run may switch recipe once (`recipe.switch`), with the reason recorded.
- If none fits, the general recipe is used.
- Every recipe may call `context.search`, `context.read`, `note.add` and `finish`; these are not repeated below.
- At the step limit, code writes a hand-over (results so far, the open step) and the person can extend.

## Data analyst

```yaml
recipe: general-analysis
when: no other recipe fits, or the request mixes several kinds of work
tools: [data.profile, data.stats, sql.check, sql.run, data.compare, data.breakdown, data.trend, data.match, file.load]
steps:
  1. Fill the question frame. Mark each slot stated, from a metric, or assumed.
  2. Write a short plan: the results needed, in order. Show it if more than three.
  3. Work the plan one result at a time; read the checks on each before going on.
  4. Answer in the template.
stop: 40 steps

recipe: answer-a-question
when: a figure, a list or an explanation is asked for
tools: [data.profile, data.stats, sql.check, sql.run, data.compare]
steps:
  1. Fill the question frame. An empty slot, or two readings that change the result: clarify.
  2. Read the prepared matches. If a kept answer or metric fits, use it.
  3. Query in stages. Resolve every check warning before answering.
  4. Answer in the template.
stop: 15 steps

recipe: explore-a-table
when: data is new or unfamiliar
tools: [data.profile, data.stats, sql.check, sql.run]
steps:
  1. Profile the table, then the columns that matter for the request.
  2. State what one row is and which columns identify it; check for duplicates.
  3. Propose dictionary notes as drafts, each marked observed or assumed.
  4. List questions for the person who knows the data.
stop: 15 steps

recipe: compare
when: "A against B": periods, groups or sources
tools: [sql.check, sql.run, data.compare, data.match, data.stats]
steps:
  1. Fix the measure and both sides. Confirm both cover complete periods.
  2. Run data.compare. For two sources that should agree, run data.match on the key.
  3. Report values, difference, and the groups or records that explain it.
stop: 15 steps

recipe: why-did-it-move
when: a number changed and needs explaining
tools: [sql.check, sql.run, data.compare, data.breakdown, data.trend, data.profile]
steps:
  1. Rule out the data first: freshness, load size, rule changes, events for the period.
  2. Run data.trend to place the change in time.
  3. Run data.breakdown on the likely columns; follow the largest contributor one level down.
  4. Report what explains the change, how much of it, and what remains unexplained.
stop: 25 steps

recipe: done-before
when: a problem or question is described and may already be known
tools: [sql.check, sql.run, query.keep, query.track]
steps:
  1. Restate it as table, column and condition.
  2. Read the prepared matches. If one fits, answer from its record and history.
  3. Otherwise write a query, show the count and five rows, and ask if this is what was meant.
  4. On yes, keep the query, or track it if it should run again.
stop: 15 steps

recipe: track-over-time
when: a value, issue or check should run on a schedule
tools: [sql.check, sql.run, metric.define, query.keep, query.track]
steps:
  1. Agree the rule in words and as a query. Point to a metric if one exists.
  2. Run it once; show the value and the checks.
  3. Save as a draft tracked query with kind, owner and schedule.
  4. For a rule change: new version, run old and new the same day, mark the history.
stop: 15 steps
```

## UI tester

```yaml
recipe: general-testing
when: no other recipe fits, or the request mixes several kinds of work
tools: [map.outline, map.search, map.screen, map.route, observe, act, replay, cases.generate, path.run_table, finding.draft]
steps:
  1. Restate the request: area, roles, what "correct" means and where that comes from.
  2. Ask if scope, role, sign-in, starting data or the expected result is missing.
  3. Write a short plan: what will be checked, in order, and what will not.
  4. Work the plan; keep the progress list current.
  5. Report: done, failed, blocked, not tested.
stop: 60 steps

recipe: learn-an-area
when: an application or area is new, or the map is missing or stale
tools: [map.outline, map.screen, observe, act]
steps:
  1. Read the map outline. List what is already known.
  2. Sign in as each role given. Walk menus and links breadth first. Do not submit, save or delete.
  3. For each new screen: observe, note its purpose, list elements that look dangerous.
  4. Stop at the step limit. Report screens found, screens not reached, questions.
stop: 60 steps

recipe: test-a-requirement
when: a requirement or acceptance criteria are given
tools: [map.search, map.screen, map.route, observe, act, cases.generate, path.run_table, finding.draft]
steps:
  1. Split the text into single requirements. Ask about any that are ambiguous.
  2. For each, propose cases with the expected result. Show the case table once for approval.
  3. Record the base path if none exists. Run the cases.
  4. For each failure: reproduce, then draft a finding.
  5. Report by requirement: pass, fail, blocked, not run.
stop: 60 steps

recipe: design-and-run-cases
when: a form or rule has many inputs or conditions
tools: [map.screen, observe, act, cases.generate, path.run_table, finding.draft]
steps:
  1. Read the screen. List each field: type, limits, required, options, what it depends on.
  2. Generate rows with cases.generate. Add expected message and field for each row.
  3. Show the table for approval. Run it with path.run_table.
  4. Reproduce failures; draft findings.
stop: 40 steps

recipe: run-regression
when: a new build arrives, or a set of stored tests should be rerun
tools: [replay, map.diff, finding.draft]
steps:
  1. Select tests by suite or risk. State what is excluded.
  2. Replay without the model. Read only the differences.
  3. For each difference: changed screen, defect, environment, or expected unclear.
  4. Retest findings marked fixed in this build.
  5. Report differences, new findings, not tested.
stop: 30 steps

recipe: explore-with-a-charter
when: "look for problems in X" within a budget
tools: [map.screen, map.search, observe, act, finding.draft]
steps:
  1. Write the charter: mission, area, roles, step budget.
  2. Try what the map shows was never exercised, then variants of what was.
  3. Record each oddity as it appears, with the step.
  4. At the budget: session notes, draft findings, what was not reached.
stop: 60 steps

recipe: write-up-a-finding
when: something is wrong or odd
tools: [replay, finding.draft]
steps:
  1. Search findings for a duplicate. If found, add a sighting to it.
  2. Reproduce from a clean start. If it does not reproduce, file it as an oddity.
  3. Write: title, build, role, data, steps, expected with source, actual, evidence.
  4. Leave severity for a person.
stop: 15 steps
```
