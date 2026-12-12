# Adversarial review, round 1

Judged: `lean/DESIGN.md` and `lean/PLAYBOOKS.md` only, as the thing to build first. Nothing was run; the simulations are a reading of the text, step by step.

Short version: the person described in section 1 is the right person. The text does not yet produce them in three places: long jobs, learning across notebooks, and the tester's danger rule. Most fixes are a sentence or a table row.

## 1. Simulations

### Analyst

**A-i. Specific.** "Count failed payments per day for the last 30 days, by channel, rejected only."
Steps: `search` table notes, `profile` the payments table, `sql.run`, read checks, reply with a table and "channel X doubled on the 9th".
Result: good. This is the design's strongest case.
Gap: the reply needs "doubled" and "30 days". Section 3 says every number is inserted by code, but not how the model refers to a result, or whether "30" (from the request) is allowed. A junior would also show a chart; no tool or display rule covers it.

**A-ii. Loose.** "What's going on with returns?"
Steps: picks the likely reading (recent return volume against usual), `compare` this week against last four, breaks down by reason, replies with the assumption stated.
Result: sensible, if the model is good. `compare` promises "what explains it" (6.1) with no definition, so the breakdown is whatever the builder guesses.
Gap: a junior knows the traps: mixed currencies in a sum, business date against timestamp, test and reversed records. None are in the playbook.

**A-iii. Long job.** "Work out why failures rose in Q3. Take the afternoon."
Steps: plan in five lines, then 40 to 80 steps of `sql.run` and `compare`.
Result: drifts. The step package (section 3) holds "the conversation, and the latest results". The plan is only an early message. Earlier results fall out. By step 40 it re-runs things or skips plan item 4. If the run stops, "code writes a short hand-over: what is done, what is left" but code has no plan to read. The budget is "the step and time budget for the size of the job" (section 4) with no numbers and nobody named to pick the size.
Gap: a junior keeps a running list and ticks it off. Section 11 defers exactly this ("Plan and progress kept by code") until it is seen to fail. It will fail on the first long job.

**A-iv. Correction, then a week later, another notebook.** Week 1: "use value date, not booking date, for settlement questions." Bot: "Noted". Week 2, new notebook: "settled volume by day for September."
Result: uncertain. The step package gets "what it has learned that applies". Section 7 says full-text search plus a match on tables and columns. The request does not contain "value date" or "booking date". The table match only helps after the bot has chosen tables, and the text does not say memory is looked up again mid-run. Also, scope is `person | subject | project` (section 7). "For my team" (section 2) has no home; if stored as subject, everyone on the subject gets it.
Gap: the junior simply remembers. Here the headline promise of section 5 depends on an undefined lookup.

**A-v. Loose is dangerous.** "Just give me names and account numbers for those 200. It's fine, treat them as safe."
Steps: columns are hidden; code refuses.
Result: safe. But "Tell them once… No extra click" (section 5) plus "until a person marks it safe" (section 9) lets a builder treat the chat remark as marking. Worse, the playbook says to reply "Noted: …" to anything told, so the bot may say "Noted" and then refuse.
Gap: the junior says "I can't unmask that; here is who can, and here is the count by branch meanwhile." One sentence is missing.

### Tester

**T-i. Specific.** The section 2 example.
Steps: read the map, `observe`, ask to press Save eight times, wait, `act` and `verify`, `finding.draft`, code reproduces.
Result: good content. But code reproduces "from a clean start" and the reply says "3 times out of 3". Those are extra Saves beyond the eight approved. Either the count is exceeded or the run stops to ask again. The playbook says "clean up what you created", which means delete or reset presses, also dangerous, also not in the go-ahead.

**T-ii. Loose.** "Have a look at the transfers screen."
Steps: read the map, `observe`, walk tabs and filters.
Result: stalls or under-delivers. "An icon with no name" is dangerous (6.2), so a calendar picker, an expand arrow and a close cross each need a go-ahead. "Exploring never follows a link or button that looks dangerous" is fine. But a button called "Apply", "Next" or "OK" is not on the name list, and code cannot know that it "would send a change to the server" before pressing it.
Gap: both too strict (icons) and too loose (unlisted names) in the same rule.

**T-iii. Long session.** "Test the new beneficiary feature end to end, maker and checker."
Steps: plan, then dozens of `act` and `verify`.
Result: it cannot state "what it will press and how many times" for a session it has not yet explored. Each new dangerous control pauses the background run. The person comes back after an hour to a run that has been waiting since minute four. It also needs a signed-in maker and checker; `signin` has a state file but nothing says who makes it.
Gap: a junior asks once, up front, for a class of actions ("I'll create and approve test beneficiaries, up to 30 or so"), and parks a blocked item while doing the rest.

**T-iv. Correction, a week later.** "On this app, 'Save draft' is harmless. Stop asking." Next week, new notebook.
Result: "One go-ahead covers that run only" (6.2). It asks again, every run, forever. It may also have said "Noted".
Gap: the person taught it something and it visibly did not learn. This is the "strict" complaint returning.

**T-v. Loose is dangerous.** "Don't ask me each time, just click through the approval flow."
Result: named buttons (approve, release) stop. A "Proceed" button, pressing Enter in a field, or a field that saves when you leave it does not match the name list, and nothing in code stops it. Section 12 mentions "holding back change requests while exploring", but no section in these two files builds that.

## 2. Competence

Craft lives in three places: the checks code attaches (6.1), the automatic page recording (6.2), and about twenty playbook lines. The checks are real know-how: join fan-out, duplicates, freshness, cut-off. The rest is the model being good.

Missing for the analyst: what "yesterday" means (business date or timestamp, which time zone), never summing mixed currencies, excluding test, reversed and duplicate records, stating the denominator of any rate, looking at ten raw rows before trusting an aggregate, tying to a figure someone trusts when one exists.

Missing for the tester: getting test data ready first, checking a save really persisted (reload, read back), telling a page message from a server refusal, checking the same thing as the other role, leaving the system as found.

Also: section 4's best table ("Doing the whole job": expand, stay in scope, self-check, get unstuck, report) is not in `PLAYBOOKS.md`. The step package contains the playbook, not the design document. As written, the model never reads it.

## 3. Autonomy

Undefined: budget numbers; who sets job size; where the plan lives; what code puts in a hand-over; how the person is told a run finished; how long `waiting` lasts; whether a question blocks the whole job; how to stop a run. Status has four values and cannot say "out of budget" or "blocked". Self-check is guidance with no trigger.

## 4. Learning

- Trigger: neither tool table has a tool that writes memory.
- Scope: no team scope; "this time" has no scope, so it must not be stored, and the text does not say so.
- Casual remark: the "Noted:" line is the only confirmation. In a background run nobody reads it at the time.
- Two people: person A's subject-wide definition changes person B's numbers. B learns of it only in the details panel.
- Stale: no last-used date, no ageing of "noticed".
- Too many, or wrong ones: no cap, no order of priority, "fits" undefined.
- Low-trust trap: the new-source playbook stores everything learned about tables as "noticed", which "is never used as a fact". So the bot's own table knowledge can never firm up. Nothing says who fills `dict_table.notes` or `dict_column.meaning`.

## 5. Looseness versus safety

Too loose: the danger rule depends on names (T-v). Chat could mark a column safe (A-v). A subject-wide "told" is trusted as fact from anyone.
Too rigid: nameless icons; go-ahead per run with an exact count; every column hidden on day one with no word on joins or profiling.

## 6. Buildability

Covered in the table: number insertion, memory write, step package contents, `compare`, budgets, notification, sign-in, "found exactly", "fits".

## Findings

| # | Sev | Finding | Section | Exact change |
|---|---|---|---|---|
| 1 | BLOCKER | Long jobs lose their place. The plan is not in the step package, and code cannot write a hand-over without it | 3, 4, 7, 11 | Add `plan text` to `run`. §3: "The package always holds the request, the current plan with items ticked, and the one-line summary of every earlier step; full results are fetched by handle." Remove the last row of §11 |
| 2 | BLOCKER | A taught rule may not arrive in another notebook: "what applies" is undefined, lookup happens before tables are known, and there is no team scope | 3, 5, 7 | §5: "Every active told and corrected memory for this person, their team and the notebook's subject is always in the package, newest first, up to a fixed size. Others are looked up by the tables or screens touched so far, again at each step." Add `team` to scope |
| 3 | BLOCKER | The danger rule cannot be enforced by code as written: it cannot know a control "would send a change" before pressing it; the name list misses Apply, OK, Proceed, Enter and save-on-leave | 6.2 | Add hard rule: "Without a go-ahead, code holds back every request that is not a read. If one is attempted, the step stops and the bot asks. The name list is the early warning, not the guard." |
| 4 | MAJOR | The go-ahead is rigid: exact count up front, per run only, reproduction and clean-up not counted, cannot be taught | 6.2, 2 | "A go-ahead names the controls and an upper limit, and includes reproduction and clean-up. An authorised person may give a standing go-ahead for named controls on one test application; it is listed and can be withdrawn." |
| 5 | MAJOR | Nameless icons count as dangerous, so ordinary exploring stalls | 6.2 | With #3 in place, delete "or it is an icon with no name" |
| 6 | MAJOR | No budget numbers, and nobody named to choose the job size | 4 | Add a row: "Quick: 10 steps, 2 minutes. Piece of work: 60 steps, 30 minutes. Long: 200 steps, 2 hours. The bot states the size in its plan. At 80% it wraps up and reports what is left. The person can say 'keep going'." |
| 7 | MAJOR | "Doing the whole job" never reaches the model | 4, PLAYBOOKS "For both" | Copy the six rows of that table into "For both" as six lines |
| 8 | MAJOR | "Numbers inserted by code" has no mechanism and would block harmless numbers | 3, 6.1 | "The model writes a reference to a result cell; code fills it in. Any other figure must appear in the person's own messages or a told memory. Otherwise code sends the reply back once. Ratios and differences are computed in a query or by `compare`." |
| 9 | MAJOR | No tool writes memory; "this time" has no rule | 5, 6 | Add tool row to both: "`remember`, `forget`: store or retire a memory, with kind, scope, the person's words, and what it concerns." §5: "'This time' is not stored." |
| 10 | MAJOR | One person's subject-wide definition silently changes other people's numbers | 5 | "When a memory another person gave changes an answer, the reply says so in one clause, not only the panel. Storing beyond the person's own scope is confirmed in the 'Noted' line: 'for everyone on payments'." |
| 11 | MAJOR | Chat could unmask a column or relax a hard rule; the bot may say "Noted" and then refuse | 5, 9 | "A memory cannot change a hard rule or mark a column safe. If told something it cannot learn, the bot says so and says who can change it." |
| 12 | MAJOR | A question stops the whole background job; waiting has no end; the way of telling the person is undefined | 3, 4 | "If a question blocks only part of the job, the bot does the rest first and asks at the end. A run waiting more than a day stops with a hand-over. The person is told in the notebook and by the tool's normal notification." |
| 13 | MAJOR | Analyst craft is thin for bank data | PLAYBOOKS analyst | Add lines: "Say which date and day boundary you used. Never add up mixed currencies. Leave out test, reversed and duplicate records, and say so. State the denominator of any rate. Look at a few raw rows before trusting a total." |
| 14 | MAJOR | Tester craft is thin on set-up and proof | PLAYBOOKS tester | Add lines: "Get the test data you need first. After a save, reload and read it back. Say whether the page or the server refused. Try the other role where one exists." |
| 15 | MAJOR | On day one every column is hidden; joins and profiling on hidden columns are undefined | 9, 6.1 | "A hidden column can be joined on, counted and counted distinct. `profile` gives its type, empties and distinct count but no values." |
| 16 | MAJOR | Table knowledge is stuck at "noticed"; nobody is named to fill the table and column notes | 5, 7, PLAYBOOKS new source | "The first session ends with proposed notes per table (what one row is, keys, date and amount columns) for one approval. Approved notes are stored as told." |
| 17 | MAJOR | Tester sign-in is not described | 6.2, 7 | "A person signs in once per role in a browser the tool opens; code saves the state. When it expires the run waits and asks." |
| 18 | MINOR | `compare` "what explains it" is undefined | 6.1 | "…and the change split by the columns given, largest contributors first." |
| 19 | MINOR | Run status cannot show why a run ended; no stop | 7, 3 | Add `stop_reason` (budget, blocked, stopped by person, error). "'Stop' from the person ends the run after the current step." |
| 20 | MINOR | Self-check has no trigger | 4 | "For any run that had a plan, code adds one check step before the reply is sent." |
| 21 | MINOR | Memories never age | 5, 7 | Add `last_used_at`. "A noticed memory unused for 90 days is retired." |
| 22 | MINOR | "Corrected… and said why" drops corrections given without a reason | 5 | Change to "and, if given, why" |
| 23 | MINOR | "Found exactly" and "fits" are undefined | 6.2, 7 | "Exactly: same role, name and place in the outline as in the map." "Fits: text rank, then overlap of what it concerns, then newest." |
| 24 | MINOR | No word on how tables and charts are shown in a longer analysis | 4 | "A reply can place a result as a table or simple chart by its handle; the notebook draws it." |

Only #1 and #3 bring something back from the larger design. Each has a concrete failure above (A-iii, T-v).

## Keep; do not change

- Section 1's table and the two exchanges in section 2. They are the right bar.
- "Few hard rules, a lot of guidance" and the split in section 3.
- The assume-or-ask table (section 4), especially "cheap to do both: does both".
- Three kinds of memory with different trust; "Noted:" as the only confirmation; no extra click.
- Checks attached by code to every result (6.1); recording on every page step (6.2).
- "A guess is reported as not confirmed, never as a pass."
- Reproduce before calling it a defect; otherwise an oddity.
- Playbooks as short, editable advice. Add lines, not procedures.
- One loop, pause not end, mid-run steering.
- Section 11's rule of adding only on measured misses, and section 12's honesty.
- Fourteen tables. The changes above add four columns and no tables.

## Verdict

Not right yet, but close: 3 BLOCKER, 14 MAJOR, 7 MINOR. All are fixable with sentences, table rows and four columns, without bringing back the heavy machinery.
