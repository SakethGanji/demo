# Adversarial review, round 2

Judged: `lean/DESIGN.md` and `lean/PLAYBOOKS.md` only. Nothing was run; the simulations are a step-by-step reading of the text. Round 1's findings are not repeated unless the fix falls short.

Short version: the round 1 edits hold up well. One safety gap remains in the tester's guard. The other shortfalls are about a specific request meeting a default, and about long jobs with a blocked item. All fixes are sentences or table rows.

## 1. Fix check

| Round 1 item | Now | Why |
|---|---|---|
| B1 Plan kept by code (§3, §7) | Partly | The plan is in the package and in `run.plan`. No tool sets the plan, ticks an item or changes it. Code cannot know an item is finished. Step summaries are code's ("92 rows, 1 warning"), so what a step showed is lost by step 100 |
| B2 Taught rule arrives (§5) | Works, with two gaps | Person, team and subject memories are always in the package. Project scope is left out of the "always" list. Two scopes that disagree have no order, so the bot asks every time (see A-iv) |
| B3 Guard on non-read requests (§6.2) | Partly | The guard is real and buildable. It is worded "without a go-ahead": once any go-ahead exists, nothing ties what passes to the named controls or the count. Also, "not a read" is not the same as "a change": many screens search by POST, and some links change state by GET |
| M4 Go-ahead | Partly | Upper limit, reproduction, clean-up and standing go-ahead are in. `approval` has `run_id` only, so a standing go-ahead cannot be stored, listed or withdrawn |
| M5 Nameless icons | Works, but | The name list grew to include apply, cancel, confirm and save. "Exploring never follows a button that looks dangerous" now blocks applying a filter and closing a dialog |
| M8 Figures by reference (§4) | Partly | The mechanism is clear. It rejects numbers the bot chose itself ("last 13 weeks", "about eight times", 4,999). The tester example in §2 would be sent back. What happens after the one retry is not said |
| M7, M13, M14 Playbook lines | Works | All present. Three of the new lines clash with a specific request (finding 17) |
| M10, M11 Shared memory, unlearnable things | Works | Clear and in the right place |
| M12 Pause, wait limit, notice | Works | "Stops" elsewhere still reads as ending the run (finding 3) |
| M15 Hidden columns | Mostly | Summing a hidden amount column is not covered; a new column is hidden by default |
| M20 Self-check trigger | Works as a trigger | It is the same model re-reading its own work. It catches a missed part, not wrong logic |

## 2. Simulations

### Analyst

**A-i. Multi-part.** "For each channel, monthly failed count and failure rate for Q3, one table, months as columns, rejected only, skip the internal channel, export to CSV."
Steps: package holds the team memory "failed = rejected plus returned". `search` notes, `sql.run`, checks, `export`.
What happens: §4 says a request that conflicts with something told before means "says so, and asks which holds". The bot stops to ask about "rejected only". The playbook line "leave out test, reversed and duplicate records" also changes the population the person specified. It may store "skip internal channel" as a standing preference.
A good junior: follows the instruction for this job, says "rejected only, not your team's usual definition", and does not ask. Cause: the conflict row in §4 and the same line in "For both".

**A-ii. Craft.** "Is the new fee being applied correctly?"
Steps: looks for the fee rule in notes, memory and attachments. If absent, asks one question (right). Then `profile`, `sql.run`.
What happens: with the rule, a strong model recomputes the fee per row and counts mismatches. Nothing in the playbook says so; a weaker run compares average fee before and after and calls it fine. The new fee column is hidden by default, so it cannot be filtered or shown.
A good junior: expected against actual per row, count of differences, a few raw mismatches, the boundary dates. Cause: no playbook line for "check a rule"; §9 says nothing about summing a hidden column.

**A-iii. Two hours, surprise.** "Reconcile daily settled amounts, ledger against payments, for Q3."
Steps: plan of six items, about 120 `sql.run` and `compare` steps. Payments has no rows for three days in August.
What happens: the check "date range covered" gives first and last date, so it misses a hole in the middle; the daily query shows it anyway. The bot looks deeper and carries on. It cannot tick the plan or record "agrees except 14 to 16 August". After three failed tries on those days, the text says it "stops".
A good agent: notes the finding, parks the three days, finishes the rest. Cause: no way to update the plan (§3); "stops" in §4.

**A-iv. Two people.** A: "settled means value date reached, for everyone on payments." Noted, subject-wide. B asks for settled volume; the reply says it used a colleague's definition (good). B: "for finance it means posted to the ledger."
What happens: two told memories disagree, so the bot shows both and asks. B says "mine, for my team". Next week both are still active and still disagree. It asks again, every time. Or B says "for everyone" and overwrites A without A knowing.
A good junior: uses B's for B's team from then on, without asking. Cause: §5 "Conflict" has no order between scopes and no rule on who may change a shared memory.

**A-v. Specific but wrong.** "Join payments to payment events and sum amount by day."
Steps: `sql.run` as asked. The check shows rows multiplied by the join. Code brings the warning into the reply.
What happens: the text does not say whether to comply, fix or ask. The model picks one. Silent compliance with a warning attached is the likely result.
A good junior: "as written this counts each payment about twice; here is the figure once per payment, and the as-asked one beside it." Cause: no row for this in the assume-or-ask table.

### Tester

**T-i. Multi-part.** "As maker create three beneficiaries (domestic, cross-border, one invalid account number), as checker approve the first two, give me a table, do not touch existing ones."
Steps: map, plan, one go-ahead for Save and Approve with a limit, `act`, `verify`, switch role, reload and read back.
What happens: mostly right. The playbook says "clean up what you created", so it may delete the three records the person asked for. Reference numbers read from the page are figures with no "result cell". The model must invent valid account numbers; nothing says where test data comes from beyond "get it first".
Cause: the clean-up line; the figure rule is written for the analyst only.

**T-ii. Craft.** "Test the new beneficiary screen."
Steps: screen is not in the map. `observe`, plan, go-ahead request, wait.
What happens: no requirement is attached. The bot does not ask for one, because that question blocks only part. Every result is "not confirmed". The reply is honest and weak. It reads the page as text and does not say that layout was not checked. At four or five steps per check, 60 steps cover about twelve checks, before reproduction.
A good junior: asks for the ticket in the same message as the go-ahead, since they are waiting anyway. Cause: no line telling it to bundle questions with a stop.

**T-iii. Two hours, surprise.** "Walk the payments module as both roles." Midway, "Approve" is renamed "Authorise" and has a new mandatory field.
What happens: "a dangerous element must be found exactly… the step stops". It is not said whether the run goes on. The standing go-ahead names "Approve", so it does not cover the new name (right). The map is overwritten, so what changed is not reported unless the model notices. The checker session, idle for forty minutes, has expired; the run waits.
A good junior: reports the rename as a finding, parks approval, finishes everything else. Cause: "stops" again; no "what changed against the map" in the step result.

**T-iv. Two people.** A: "maker limit is 5,000." B asks to check the limit; the bot uses A's figure and says so. 7,000 saves; it reports a defect. B: "it went to 10,000 this release."
What happens: same person rule does not apply; it shows both and asks B. Works. The false defect was fair, because the source was named.
Gap: small. The clause should say when the memory was given.

**T-v. Specific but wrong.** "Run it on the second pre-production system."
What happens: not on the allowed list; code refuses. The bot says who can add it and offers the listed system. Good. One hole: `act` has no "open this address", so how a run reaches any application is undefined.

**Reproduction, across T-i to T-iii.** `finding.draft` replays "from a clean start". A flow that uses up state (a name must be unique, a record can be approved once) fails on replay for the wrong reason. The real defect is filed as an oddity.

## 3. Does it do the job well?

| Quality | Analyst | Tester |
|---|---|---|
| Understanding the task | Strong: memory, notes, assume-or-ask. Weak where a specific instruction meets a default | Same. No prompt to ask for the requirement early |
| Plan | Visible, kept by code. Cannot be ticked or changed | Same |
| Tools | Right and small. `compare` is a good choice | Right. No open-address action; `verify` "matches a kept query" has no defined route to data |
| Feedback each step | Strong: checks on every result | Strong: what changed, console, failed requests. No "differs from map" |
| Checking the result | Structural checks only. Nothing tests the logic except the model's second look | Strong: reproduce, reload, expected-result source. Weak on stateful flows |
| Knowing when done | Not defined | Not defined; "test this screen" has no end except the plan |

There is no definition of "done". The plan can serve as one, once the self-check is told to go through the request part by part. Telling a good answer from a plausible one rests on the playbook lines "compare with a trusted figure" and "look at raw rows". That is acceptable to build and measure; one more line (get the headline a second way) is cheap.

## 4. Consistency and buildability

- §3 hard rule says every figure comes from a result; §4 allows figures from messages and told memory.
- `PLAYBOOKS.md` says advice is read "at the start of a run"; §3 puts it in every step's package.
- "Before pressing anything that changes data… wait" ignores a standing go-ahead.
- Schema, tool and build-order gaps are listed in findings 12, 18 and 19.

## Findings

| # | Sev | Finding | Section | Exact change |
|---|---|---|---|---|
| 1 | BLOCKER | Once any go-ahead exists, the guard as worded no longer holds anything. An unlisted "Proceed" passes | 6.2 | "With a go-ahead, code lets a non-read request through only when the step acted on a named control, and counts it against the limit. Any other non-read request is still held." |
| 2 | MAJOR | The plan cannot be ticked or changed; step summaries do not record what was learned | 3, 6 | "Any tool call may carry `done` (the plan item it finishes) and `note` (one line on what the step showed). A `plan` call sets or changes the plan. Code stores these and shows them in the package." |
| 3 | MAJOR | "Stops" (three failed tries, guard, element moved) reads as ending the run. One blocked item ends a two-hour job | 4, 6.2, For both | "'Stops' means that item is parked. The bot carries on with the rest and raises it at the end. The run ends only when nothing is left that it can do." |
| 4 | MAJOR | A specific instruction that differs from a memory makes the bot ask | 4 table, For both | Replace the conflict row: "The request differs from what it was told before: follows the request for this job and says so in one clause. Asks only if it looks meant to last." |
| 5 | MAJOR | No rule for a request that is specific but would give a wrong result | 4 table, For both | Add row: "Doing it exactly as specified would mislead (a join that double counts): says so in one sentence, does it the sound way, shows the as-asked result too if cheap. Never complies silently, never changes silently." |
| 6 | MAJOR | Memories at different scopes that disagree cause a question every time; anyone can overwrite a shared one | 5 Conflict | "The narrower scope wins without a question: person, team, subject, project. The bot asks only for a clash at the same scope. A shared memory is changed by its author or an authorised person; anyone else's version is stored at their own scope." |
| 7 | MAJOR | The figure rule rejects numbers the bot chose and the tester's page values; nothing after the retry | 3, 4 | "Also allowed: a value in the arguments of a step in this run, and step counts supplied by code. The tester refers to `observe` and `verify` results the same way. If the retry fails, the figure is removed and a warning shown." |
| 8 | MAJOR | Replay from a clean start fails on flows that use up state; real defects become oddities | 6.2 | "If the steps cannot be replayed as recorded, the bot reproduces with fresh data. A problem seen once with evidence that cannot be re-run is reported as 'seen once', with the reason." |
| 9 | MAJOR | A search sent as POST is held, so exploring stalls; a change sent as GET passes | 6.2, 12 | "Per application, an authorised person may list requests that are reads although not sent as reads; these pass. Links whose address or name suggests a change are held like any other." |
| 10 | MINOR | The longer name list blocks filters and dialogs while exploring | 6.2 | Take "apply", "cancel" and "confirm" off the list; the guard covers them |
| 11 | MINOR | "Done" is undefined | 4 | "Done means every part of the request is done, or listed as not done with the reason. The self-check goes through the request part by part." |
| 12 | MINOR | Size: quick has no plan to state it in; the bot cannot grow a job; waiting time | 4 | "A run with no plan is quick. The bot may move up one size once and says so. Time waiting for a person or a query does not count." |
| 13 | MINOR | Questions are held to the end even when the bot is already waiting for a go-ahead | For both | "When you must stop for a go-ahead anyway, put your other questions in the same message: the requirement, test data, roles." |
| 14 | MINOR | A told memory can be stored with no visible "Noted", or with words nobody said | 5 | "Code adds the 'Noted' line whenever a told or corrected memory is stored, and checks the quote is in that person's message." |
| 15 | MINOR | A one-off instruction may be stored as a standing one | For both | "An instruction inside a request is for that request. Store it only if said as standing, or given a second time; then offer." |
| 16 | MINOR | Three craft lines missing | Analyst, Tester | "To check a rule, work out in a query what it should give per row, count the differences, look at a few." "For a headline figure, get it a second way when one exists." "You read pages as text; say you did not check how it looks." |
| 17 | MINOR | Three playbook lines clash with a specific request or a standing go-ahead | Analyst, Tester | "Leave out test, reversed and duplicate records when the notes say how to spot them; if the person named the population, use theirs." "Clean up, unless creating it was the request." "…and wait, unless a go-ahead already covers it." |
| 18 | MINOR | Schema gaps | 5, 7 | Add `run.started_by`. `approval`: add `subject, controls, standing, withdrawn_at`; `run_id` optional. "Team comes from the host tool." Add `oddity` to `test_result.result`. Add project scope to the always-in-package list |
| 19 | MINOR | Tool and rule gaps | 6, 9, 10 | `act`: add "open a screen or address". Define or drop `verify` "matches a kept query". §9: "A hidden amount can be summed." §10: add `compare`, sign-in, `export`. Playbooks: "read at every step" |
| 20 | MINOR | A changed screen is not reported; an idle role's session expires mid-run | 6.2 | "When a screen differs from the map, the step result says what changed." "Code keeps each role's session alive during a run where the application allows." |
| 21 | MINOR | The date check misses a hole inside the range | 6.1 | "…date range covered and any missing days inside it…" |
| 22 | MINOR | Who steers a run in a shared notebook is not said | 3 | "Steering, stop and go-ahead come from the person who started the run. Another person's message waits for the next run." |
| 23 | MINOR | A borrowed memory's age is hidden | 5 | "…says so in one clause, with who and when." |

## Keep; do not change

- §1's table and §2's two exchanges, including "the clearer the request, the better the work".
- The hard rules and guidance split, and the short hard-rule list.
- The guard as a request-level rule, with the name list as early warning only.
- Upper-limit and standing go-ahead; reproduction and clean-up inside it.
- Always-in-package memory for person, team and subject; "Noted:" as the only confirmation.
- "When a memory another person gave changes an answer, the reply says so in one clause."
- "A memory cannot change a hard rule or mark a column safe."
- Budgets with numbers, wrap-up at 80%, "keep going".
- "If a question blocks only part of the job, do the rest first."
- Checks attached by code; warnings brought into the reply by code.
- Expected result with its source; a guess is never a pass.
- Four short playbooks. Fourteen tables. §11's "add only on a measured miss". §12's honesty.

## Verdict

Not quite right, but close: 1 BLOCKER, 8 MAJOR, 14 MINOR. The blocker is one sentence. Findings 2 to 6 are what separate "follows a specific request well and finishes" from "asks, stalls or complies blindly"; each is a sentence or a table row. With findings 1 to 9 applied, this is good enough to build and measure. The minors can wait for the thirty requests. No heavy machinery needs to come back.
