# The best possible UI tester, and what the bot needs to match them

Companion to `DESIGN.md`. It uses that document's names (U1–U10, `screen`, `path_step`, section numbers) and does not change it.

## 1. The person

A careful, curious tester who has checked the same internal applications for years. They learn a screen before they judge it. They always know what they expect before they click. They change one thing at a time, write down what they did as they do it, and can tell you next month how a screen behaved last month. They are sceptical of their own findings: they reproduce a problem before reporting it and they separate "the application is wrong" from "the test environment is having a bad day". They never touch real customer data, and they can say plainly what they did not test.

## 2. A day in their work

**First day on an unfamiliar application.** They do not test yet. They sign in as each role and walk every menu. They sketch a map: screens, what each is for, how to get from one to another, which buttons save or send something. They mark dangerous buttons (delete, approve, submit) in red. They write questions for the business ("what is the payment limit for a maker?"). Written in: the map, the questions list.

**A form with ten fields.** Before typing, they list what could go wrong: each required field left empty, amount at the limit, one cent over, zero, negative, letters in a number field, a date in the past, pasted text with spaces. Beside each case they write the expected result, and where they learned it (a rule, the business, or "guess"). Then they run the cases one by one, restoring the form each time. Written in: the case list, with expected and actual side by side.

**A toggle that changes other fields.** They note the full form with the toggle off, switch it on, and note it again. They compare: which fields appeared, vanished, became required, were cleared. They switch it back and check that the form returns to the start and that values typed earlier are not silently lost or silently sent. Written in: the map, as two states of one screen.

**A new build arrives.** They read what changed. They run the highest-risk paths first, then the areas near the change, then the rest. For each step they compare today with their notes. A changed label is noted as a change, not a defect, until someone confirms. They recheck every defect marked "fixed" in this build. Written in: the test log, the defect list.

**Something looks odd but no rule says it is wrong.** A total is off by a cent after rounding; a page takes eight seconds; a word is misspelt. They do not raise a defect and do not ignore it. They record it as an oddity with a screenshot and ask the business. Once answered it becomes a defect or a known, accepted behaviour. Written in: known oddities, questions list.

**A test fails.** They ask, in order: Is the environment up, and am I still signed in? Does it fail again? Did the screen change (button moved or renamed)? Is my test data still there? Only then: is the application wrong? They reduce the failure to the fewest steps that still show it. Written in: the test log, with the class of failure.

**Writing up a defect.** They search the defect list first so they do not report it twice. Then: a one-line title, build, role, test data, numbered steps, expected, actual, evidence, how often it happens, and how bad it is. Written in: the defect list.

**Handing over.** They leave a short note: what was tested, on which build, what passed, what failed, what was not tested and why, open questions, test data left behind. A colleague can continue without asking.

## 3. Habits of the best one

| Habit | Why it matters | What the bot must have | In the design? |
|---|---|---|---|
| Build a map before testing | You cannot judge what you do not understand | Map writer and map tools | Yes: U3, U4, 1.4 |
| Know the expected result before acting | Without it, any outcome looks fine | An `expected` field on each step or variant, with its source | Partly: U9 confirms after the fact only |
| Change one thing at a time | Shows which change caused the result | Variants that differ from the path in one step | Yes: 0.4 |
| Boundary and negative thinking | Defects sit at the edges | Variant kinds per field type; add "exactly at the limit" and "just under" | Yes: 0.4, minus the at-limit cases |
| State and order dependence | Real users go back, refresh, double-click, time out | Flow variants | Partly: back, repeat submit; no refresh, two tabs, timeout |
| Role and permission differences | A checker must not do a maker's work | Sign-in per role; same path run as each role | Partly: U2, "wrong role" variant; no role comparison |
| Test data setup and cleanup | Stale data causes false failures | Record of data created, with a cleanup path | No (only `value_ref` variables) |
| Notice what nobody asked about | Many real defects have no test | Console and network errors, step timing, screenshot, spelling and totals checks | Partly: errors in 0.3; no timing, totals, spelling |
| Reproduce before reporting | One-off glitches waste people's time | Rule: rerun a failing step before calling it a defect | Partly: "Flaky" class, 3.5 |
| Minimal reproduction steps | Developers fix short reports faster | A tool that replays with steps removed until the failure goes away | No |
| Evidence | A claim without proof is not trusted | Trace, both outcomes, screenshot | Yes: U10, 3.1 row 17 |
| Not reporting the same defect twice | Duplicates bury real findings | Defect list with a "seen before?" search | No (0.2 has this for data issues) |
| Know what was not tested | Silence must not be read as "pass" | Coverage query over the map | Partly: planned, 0.6 item 5 |
| Prioritise by risk | Time is always short | A risk mark on screens and paths; run order by risk | No |
| Recheck fixed defects | Fixes fail or break something nearby | Each defect links to the path that shows it; rerun on new build | No |
| Separate environment from defect | Avoids false alarms | Fixed failure classes | Yes: 3.5 (planned, 0.6 item 7) |
| Keep a test log | Proves what was done, and when | Every step written with its outcome | Yes: S2, U5 |
| Remember earlier builds | Regression means "compared with before" | Outcome stored per path, per build | Partly: build on screens, `map.diff`; no result history per path |
| Know when to stop | Endless testing finds little | Step limit plus a stated scope and budget per request | Partly: step limit, S2 |
| Never destructive on real data | One wrong click can move money | Environment allow-list; elements marked dangerous; confirm before acting | No |

## 4. What they keep track of

| Record | Fields, in plain words | Design table |
|---|---|---|
| Map | Screens, their states, elements, how to move between them, last build seen | `screen`, `state`, `element`, `element_locator`, `transition` |
| Sign-in recipes | Role, saved session, expiry | `auth_state` |
| Paths walked | Each step, value used, page outcome after it | `path`, `path_step`, `flow` |
| Test cases | Base path, the one thing changed, expected result, source of expectation, status | Variants (0.4); `expected` and `source` are NEW fields |
| Confirmed baselines | Outcome, who confirmed, when | U9 |
| Run history | Path, build, role, date, result, failure class, link to evidence | Partly (run steps, U10); a per-build result row is NEW |
| Defect list | Title, steps (a path), expected, actual, build found, severity, status, evidence, build fixed, times seen | NEW |
| Known oddities | What, where, evidence, question asked, answer, accepted or not | NEW |
| Questions for the business | Question, screen, asked on, answer, answered by role | NEW (can share the oddity table) |
| Test data used | Record created, where, by which run, cleaned up or not | NEW |
| Coverage notes | Per screen and element: exercised or not, by role, last build | Derived from `transition.times_seen`; planned |
| Risk marks | Per screen or element: high, normal, dangerous | NEW (two columns) |
| Handover note | Scope, done, not done, open items | Generated from the above; no table needed |

## 5. Gaps, ranked

1. **No guard against destructive actions.** Add an allow-list of test environments and a `dangerous` flag on `element`; the bot stops and asks before using one.
2. **No expected result before acting.** Add `expected` and `expected_source` to the variant; the bot fills a guess, a person confirms it.
3. **No defect list.** One `finding` table (kind: defect, oddity, question) pointing at a path and a step.
4. **No duplicate check.** Reuse the "seen before?" search (0.2) over `finding`: words, screen, element.
5. **No recheck of fixed defects.** A finding marked "fixed" has its path replayed on the next build automatically.
6. **No result history per build.** One row per path run: build, role, result, class. This answers "how did it behave before?".
7. **No test data record.** One `test_data` table: what was created, by which run, cleaned or not.
8. **No risk order.** A `risk` column on `screen` and `path`; replay runs high risk first.
9. **Coverage only planned.** Bring 0.6 item 5 forward and print "not tested" in every run report.
10. **Thin unasked checks.** Record step duration; add refresh, second tab and session-timeout flow variants; add a role comparison of the same path.
11. **No shortest reproduction.** A `path.minimise` tool that drops steps and replays.

## 6. Where a bot can be better, and where worse

| Better than a person | Worse than a person |
|---|---|
| Never skips writing the log | Does not know what the business intended |
| Remembers every earlier build exactly | Misses what the text outline does not show: layout, colour, overlap |
| Replays hundreds of paths the same way, at night | Cannot tell an odd result from an important one |
| Compares every element, not only the one being looked at | May confirm a wrong behaviour as "same as before" |
| Tries every variant without getting bored | Weak at inventing new attacks from domain knowledge |
| Reports coverage honestly if asked to | Slower and less sure on unfamiliar or unusual screens |

The honest position: the bot is a strong record-keeper and repeat-checker, and a weak judge. That is why drafts stay drafts and first outcomes stay "not yet confirmed" until a person decides.
