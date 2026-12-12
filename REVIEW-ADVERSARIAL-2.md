# Adversarial review: Data analyst and UI tester design

Scope: `DESIGN.md` and `RECIPES.md` as written now. Nothing is built, so every objection is about what the text allows or requires. Matters of degree are marked. The counts 39 tools and 48 tables are taken from the brief; the 17 recipes were checked (9 analyst, 8 tester).

---

## 1. The sceptical user

### 1.1 "How many payments failed yesterday?"

Assumed, to be fair: the source is onboarded, the status column is marked safe, and `payments` is critical (the most-used tenth starts critical, 4.7). On day one a masked status column cannot be filtered on (4.11), so there is no answer before the mark-safe approval.

```
[Recipe picked: answer-a-question · change]                        (4.1)
Purpose: you want yesterday's failures, probably for daily
monitoring. A failure rate against a normal day may serve better.  (4.2)

BLOCKING QUESTION — "failed" has two readings:                     (4.9)
  (a) rejected by us   (b) rejected by us plus returned by the other bank
  Each would change the count. Which?
> a
READ-BACK — So you want payments rejected by us, by value date
11 Dec, all channels, excluding returns? The run waits.            (4.9, critical table)
> yes
Plan: 1. count rejected payments for 11 Dec  [ ]  Expected: no history  (4.3)

ANSWER                                                             (5.4)
1 What I am unsure about and would check with you:
  whether value date or booking date is the one you mean.
2 The answer: 1,204 payments failed on 11 Dec.
3 How it was derived: table payments, status = REJECTED, value date.
4 Assumptions: period basis = value date (assumed); population = all channels (assumed).
5 Checks done: grain stated; no joins; nulls 0%. Not tied to any control.
6 Data as-of: 11 Dec 00:00 – 12 Dec 00:00 CET; last load 12 Dec 05:10.
7 What is not known: whether returns are counted elsewhere.
8 Source: 0 confirmed, 0 kept, 2 assumed inputs. Lessons shown: none.

REVIEW CARD (4 items): keep query? · keep answer? ·                (2.4)
remember "failed = rejected by us" (quote)? · question to owner: are returns counted elsewhere?
```

Two waits, one plan, eight sections, four clicks. The number is on line 12.

A good human junior sends: *"1,204 failed yesterday (rejected by us; returns not counted, say if you want them). That is about double a normal day; most are one batch at 14:10. Query attached."*

The human puts the number first, picks the likely reading and says so, and compares with normal. The bot compares only if an expectation or an earlier kept query exists (4.7).

Degree: once "failed = rejected" is a confirmed note, the blocking question should go. The read-back, the eight sections and the card stay.

### 1.2 "Check the new limit field works"

```
[Recipe picked: design-and-run-cases · change]
Purpose: to confirm the limit rule is enforced before release.
ASK (blocking) — missing: role; the limit value and the message
expected above it; starting data.                                  (4.9)
> maker; limit 5,000; should refuse above
Plan: 1 list fields 2 generate cases 3 approve table 4 run 5 report. No history.
CASE TABLE FOR APPROVAL (boundary rows first): 4,999 accept ·
5,000 accept · 5,001 refuse · empty · letters · negative …         (6.4)
> approve
APPROVAL — this run will press "Save" (dangerous: word). Approve?  (6.5)
> approve

REPORT                                                             (6.9)
1 Unsure: whether 5,000 itself is allowed; I took "above" as exclusive.
2 Screens never seen before: none.
3 Results: 8 run, 7 pass, 1 fail.
4 Findings: 5,001 is accepted (reproduced 3 of 3).
5 Unexpected: 1 console error; 2 accessibility issues.
6 Not tested: checker role; other currencies.
7 Not cleaned: none. Dangerous actions carried out: Save × 11.
8 Build 2026.12.3, test, maker, one browser, one viewport.
9 Source: 1 business. Lessons shown: none.

REVIEW CARD (6 items): keep 8 cases · keep base flow · keep finding ·
remember "limit is 5,000" · class of "Limit" (fixed/computed/free) · draft requirement
```

Three waits and six clicks. A human junior sends: *"Limit field: 5,001 saves when it should be refused, screenshot attached. 4,999, 5,000, blank and letters behave. Not checked as checker. Is 5,000 itself allowed?"*

### 1.3 Where it will annoy

| Irritant | Section | Why it bites |
|---|---|---|
| The answer is second, after a doubt paragraph | 4.10, 5.4 | A reader burned before reads the hedge first and stops trusting the number |
| Eight or nine sections, none may be empty | 5.4, 6.9 | "None" five times is noise; real caveats hide among them |
| Purpose line always proposes a different question; the recipe pick is shown | 4.1, 4.2 | Unasked advice, and a choice a business user cannot make |
| Read-back on critical subjects | 4.9, 4.7 | Critical means most used, so the commonest questions wait most. People learn to type "yes" |
| Review card after every run | 2.4, 4.10 | Budgets allow 4 to 15 decisions per run. What happens when a live run exceeds its budget is not stated |
| No digit except by reference | 4.10 | The bot cannot write "top 3", "2 tables" or `payments_v2`. Two refusals end the run as `partial` |

Would a person keep using it? For recurring, audited figures, yes. For quick questions, probably not.

---

## 2. The risk and audit officer

### 2.1 Sensitive data reaching the model or leaving

| Path | Allowed by | Smallest control |
|---|---|---|
| A free-text column (`narrative`, `reference`) is marked safe in one batch approval built from names, types and counts | 4.11, `learn-a-source` | Code scans values (never shown to the model) for account-like and name-like patterns; free-text columns are never in a batch |
| Working notes are free text written with no confirmation, shared per subject, and read by every later run for every person | 4.6, 4.2 | Code refuses literals copied from results; notes carry the writer's permission scope; drop `about_person` or get it approved as staff data |
| Run summaries and quoted messages are indexed and found from other notebooks | 4.5, 4.6 | Search filtered by the reader's permissions on the tables in `refs` |
| Engine error text can carry values ("could not convert 'J. Smith'"); so can an account number typed into a request | 4.3 error rule, 4.2 conversation block; 4.11 masks rows only | The same mask on errors and conversation text, before the model and the index |
| A masked column in a join key, sort, window or min/max; safe columns narrowed to one customer | 5.5 item 9 names only select, filter, group; suppression is later (4.11) | "May not appear outside `COUNT`"; a minimum group size from the first release |
| Tester outlines and screenshots where test data is not synthetic | 4.11, 10.1 item 2 | Decide before any tester run; default to masking on |
| Where the model runs is not stated | whole document | State it. If it is outside the bank, every safe-marked value leaves |
| Export limit is unset; a draft export needs no approval | 4.11, 10.1 item 10 | No record-level export until the limit is set |

### 2.2 Destructive action

| Path | Allowed by | Smallest control |
|---|---|---|
| `map.sweep` follows links by GET with no model call. A GET link that logs out, cancels or approves is followed | 6.2 | Apply the danger word list to link names and URLs in the sweep |
| One approval per run names elements, not how many times or with what values. `path.run_table` can press Submit hundreds of times | 6.5, 6.2 | The approval shows the count and the value range; a cap per run |
| `finding.draft` replays three times from clean; each replay repeats approved dangerous steps | 6.8 | Reproduction counts toward the approved total |
| Level 3 element matching "passes the step for this run", including a Delete in a clean-up path | 6.6 | No level 3 match on a dangerous element; the step blocks |
| A control is cleared once, for ever; a standing approval is tied to a test case, not a version, while a called flow follows its live version | 6.5, A.1 | Clearing lapses when the element changes; approvals bind to a version |
| Read-only claim. The check is good. But the same connection also registers named results and loaded files as tables, and an engine's read-only mode may not cover file reads, file writes or network extensions | 5.3, 5.5, App. B | State how temporary tables exist on a read-only connection; disable external access in the engine; test it in D1 |

### 2.3 How a wrong figure becomes "confirmed"

| Path | Allowed by | Smallest control |
|---|---|---|
| One-click confirm in a batch card; `kept` by any person with access | 2.4, 4.8 | Items that create a control, expectation, baseline or decision cannot be batch-confirmed and show their evidence |
| No stated rule that the asker cannot confirm their own work; owner falls back to the notebook's person | 4.7, 4.8 | Confirmed needs an owner who is not the asker, or is labelled "self-confirmed" |
| An expectation proposed from history that contains the error becomes a tie-out control; a baseline is taken from a run that already showed the defect; a model-derived case table, approved once, becomes source `requirement` | 4.7, 5.3, 6.4 | History never counts as a control; baseline confirmation shows the screen; derived cases stay labelled "derived, approved by X" |
| The model waives a blocking warning by stating why it does not apply | 5.3 | Count waivers per run in the source line; a waiver on a critical target needs a person |
| A "decision" extracted from chat is confirmed with one click and later blocks other people's requests | 4.6, 4.9 | Code checks the quote is verbatim and spoken by a person; only the owner may confirm a decision |

**Accountability.** The record shows who clicked, not whether they read, and the design rewards clicking fast (decision budget, supervisor minutes). Who answers for a confirmed wrong figure is not stated. "Who received the old value" cannot cover a copied number.

**Model version.** Stamped, and it triggers the test set (4.1, 8). No pass bar is stated before a new version serves users.

**Retention.** Almost everything is kept "until a person discards it" (4.13): no maximum, no erasure path, no legal hold.

---

## 3. The language-model realist

| Assumed behaviour | Likelihood of failure | What it looks like | Cheapest guard or measurement |
|---|---|---|---|
| Picking a recipe from overlapping `when` lines (`done-before` fits almost any question) | Medium | "Why did it move" handled as a plain answer; no switch, because models rarely abandon a path | Start with the general recipe only, as 7.2 already says; log a confusion table |
| Following steps over 40–60 turns with older steps as one-liners | High for the long recipes | Loses its place; repeats a query; skips "read the flags". Several steps have no tool call, so code cannot see them | Code passes a "current step" pointer; steps without a tool call become code actions |
| Step limits. `plan.tick` and `worknote.write` are tool calls, so each costs a step (4.1). The purpose line has no tool at all | High | `answer-a-question` (15 steps) ends as `partial` after three queries | Ticks, notes and the purpose line ride as fields on other calls and are not counted |
| Honest doubt, and a purpose line that is not filler | High | "I assumed failed means status failed" every time; a suggested other question on every request, because it was asked for | Code lists candidate doubts from facts (assumed slots, waived warnings, no tie-out, draft inputs); the model words one. "No suggestion" allowed. Measure hit rate on planted faults |
| Extracting what was said without inventing | Medium–high | A question ("exclude internal transfers?") or the bot's own proposal becomes a "decision" | Allow an empty list; verify the quote and the speaker in code |
| Working notes labelled low trust are treated as low trust | High | Text in context is used as fact. Newest first means newest errors weigh most. Merging loses where a note came from | Each note cites a step handle; run the test set with notes on and off |
| About 18 tools described in 1,000 tokens | High | `case.save` has ten parameters, `act` twelve verbs, `verify` eighteen assertions. Descriptions get cut; wrong calls follow | Measure the real schema size first; it is likely several times larger |
| An 8,000-token package on real systems | High | "Role and rules" at 600 tokens cannot hold section 4. A four-table join does not fit 1,200 tokens of prepared matches, so steps go on `context.read` | Run the loose agent first and see what context it actually used |
| Values by reference | Medium | `{r2.total}` in the sentence about `r3`. The number is real and the claim is wrong; the mechanism adds false comfort | Each reference carries its label; code prints label and value together |
| Pages the outline misrepresents | High in older applications | Unnamed `div` controls all become "dangerous: no name". A toast vanishes before the page settles, so `verify` fails 3 of 3 and a false defect is filed. Errors shown by colour only are missed. "Not readable" covers three cases only (6.2) | Record outlines during settle, not only after; per screen, the share of unnamed controls; a screenshot check on any failed assertion before filing |

---

## 4. The minimalist

The document already says the general recipes come first (1.4, 7.2) and that the package is loosened if a loose agent does as well (8). The minimalist takes that literally: build the loose agent first, inside the hard guards, and add structure only on a measured miss.

**Keep (the core to build first)**

| Kind | List |
|---|---|
| Tables (14) | `notebook` (subject folded in), `run`, `run_step`, `kept` (one table, typed, versioned: queries, cases, findings), `note` (one table: text, target, state draft/kept, flag "always"), `review_item`, `export_log`, `dict_table`, `dict_column`, `named_result`, `screen` (outline and elements as one document), `path` (steps as one document), `test_result`, `approval` |
| Tools (15) | Shared: `search`, `read`, `note`, `ask`, `finish`. Analyst: `profile`, `sql.run`, `kept.run`, `compare`, `export`. Tester: `observe`, `act`, `verify`, `replay`, `finding.draft` |
| Recipes (4) | One general and one onboarding per bot |
| Rules | Checkpoint; read-only check and connection; masking; step logged before the tool runs; numbers inserted by code; expected result with a source; reproduce before reporting; one approval for dangerous actions; a hand-over on stop |

**Drop, and what is lost**

| Dropped | Lost |
|---|---|
| Importance, owners, deputy, chase and escalate | Routing of questions; ordering by importance. The notebook's person gets everything |
| Four trust levels (keep two), tags, lessons, events, expectations as separate things | Typed feeding rules. A note on a target, shown when the target is read, covers most of it |
| Working notes as a separate unconfirmed store | Memory of dead ends. Also the largest unreviewed risk goes |
| `metric`, `tracked_query`, `tracked_point`, `join_path`, `calendar` as tables | Scheduled tracking and tie-out, until someone asks for them |
| `state`, `element`, `element_locator`, `element_role`, `transition`; `map.route`, `map.diff`, `map.sweep` | Route replay without the model and three-level healing. Regression at scale waits |
| `cases.generate`, `path.run_table`, `path.keep`, `case.save`, `requirement.add`; pinned attachments | Coverage by requirement; table runs; version pinning |
| `plan.set`, `plan.tick`, `recipe.switch`, purpose line, mandatory doubt field, decision budget as machinery | Visible ticking. The plan becomes a field; decisions stay a measure |
| `correct-a-kept-thing` and `kept.*` | Dependents and recipients on correction; needs `link`, which returns when kept things are many |

This core is weaker at regression, tracking and correction. It is not weaker at "answer my question well" or "test this field well".

---

## 5. Eight failure stories

**Analyst**

1. **The suggestion that became policy.** A person muses "maybe exclude internal transfers?". The end-of-run extraction lists it as a decision, with the quote. It is confirmed among six card items. Weeks later the push-back rule stops other teams' requests that include internal transfers. *Allowed by 4.6, 2.4, 4.9.*
2. **The note nobody agreed.** The bot guesses that code `RJ2` means "failed" and writes a working note. Next week another person asks about failures on a normal-importance table. The note fills the measure slot; there is no read-back. Nothing stops a working note filling a frame slot. *Allowed by 4.6, 4.9.*
3. **Yesterday's kept answer.** The failures answer is kept at 09:00. A late load lands at 11:00. At 15:00 a colleague asks the same question. The frame fits, so the kept answer is used. The stale count goes to a meeting; the as-of line was in section 6 of 8. *Allowed by 4.5 and `answer-a-question` step 4.*
4. **Normal, learned from a bad quarter.** An expectation is proposed from 90 days that include a double count, and confirmed. It is now a control. The corrected figure is flagged "unexpected"; the wrong one prints a clean tie-out. *Allowed by 4.7, 5.3.*

**Tester**

5. **Eleven saves became two hundred.** One approval lists "Submit". `path.run_table` runs 200 rows; two failures are each replayed three times. The test system feeds a shared downstream. Clean-up fails half-way and is listed, faithfully, under "not cleaned". *Allowed by 6.5, 6.2, 6.8.*
6. **The healed delete.** A clean-up path's Delete button loses its test id. Level 3 finds a button of the same name in the same landmark: another row. The step passes. Another team's test record is gone. The locator change waits on a card. *Allowed by 6.6, 6.5.*
7. **Fixed by default, free by fatigue.** Every unclassed amount is `fixed`. Balances change on each run, so the first regression lists hundreds of differences. A reviewer approves one `mark.propose` setting them all `free`. A fee later moves from 1.50 to 15.00 and is not reported — the exact case 6.4 names. *Allowed by 6.4, 4.3 (`mark.propose` takes a list).*
8. **The sweep that signed everyone out.** `map.sweep` follows every link by GET. One is "End all sessions" on an admin page; another is "Export all". Human testers lose their sessions and an export is created. No model was involved and no approval was asked, because the request was a GET. *Allowed by 6.2, 6.5.*

---

## 6. Steelman

- Memory, arithmetic and safety sit in code; the model only chooses and words. That is the right split.
- It names its own main risk (the supervisor's load) and says how it will measure it.
- It commits to comparing itself with a loose agent and loosening if that wins. Few designs put their own structure up for test.
- The tester's safety rules (danger by behaviour, expected results with a source, reproduce before reporting) are better than common practice.
- It is honest that nothing is built, measured or reviewed by a practitioner.

---

## 7. Verdict

### 7.1 The three objections that most threaten the goal

| # | Objection | Smallest change |
|---|---|---|
| 1 | **It does not talk like a good junior.** A simple request costs two or three waits, eight or nine sections and four to six clicks | Answer first, in one or two sentences with the one caveat that matters. The rest is code-filled and folded. Read-back becomes a stated assumption unless the result is exported or kept. Card items only for what the person asked to keep, plus real conflicts |
| 2 | **"Confirmed" means "clicked".** Batch one-click confirmation is the only guard on controls, baselines, decisions and safe marks, while unconfirmed working notes steer later runs | Anything that becomes a control, baseline, decision or safe mark is confirmed singly, with evidence shown, by an owner who is not the asker. Working notes hold handles and procedure only, never literals or meanings |
| 3 | **Too much is designed before anything is measured, and several parts rest on model self-report** (doubt, purpose, ambiguity, waivers) | Build the core in section 4 with the loose agent, run thirty real requests per bot, then add only the structure a measured miss calls for. Replace self-report with code-derived candidates the model words |

### 7.2 Ranked gaps

| # | Gap | Change |
|---|---|---|
| 1 | Answer buried | Number or verdict first; one caveat; the rest folded (5.4, 6.9) |
| 2 | Batch confirmation of high-impact items | Single confirm, with evidence, by a non-asking owner (2.4, 4.8) |
| 3 | Working notes: unreviewed, shared, permanent | Handles and procedure only; code refuses result literals; may not fill a frame slot; lapse when the target changes (4.6) |
| 4 | Sensitive text paths outside result rows | Mask errors, conversation, summaries and notes; filter search by the reader's permissions (4.5, 4.11) |
| 5 | Approval ignores volume | Approval shows count and values; reproduction counts; cap per run (6.5, 6.8) |
| 6 | Healing on dangerous steps | No level 3 match on a dangerous element (6.6) |
| 7 | Sweep follows unsafe GET links | Word list applied to links; person-approved exclusions (6.2) |
| 8 | Digit rule too strict; references can be misattributed | Allow digits inside identifiers and small counts from code; print label with value (4.10) |
| 9 | Step limits eaten by bookkeeping | Ticks and notes as fields, not steps; purpose line as a field of the plan (4.1) |
| 10 | Doubt field will be boilerplate | Code lists candidates from facts; the model words one; drop the field if the hit rate is low (4.10, 8) |
| 11 | Extraction invents decisions | Empty list allowed; verbatim quote and human speaker checked in code (4.6) |
| 12 | History-based expectations and inherited baselines act as truth | Not usable as a control; baseline confirmation shows the screen (4.7, 6.4) |
| 13 | Kept answer reused when data moved | Reuse only if data as-of is unchanged; else re-run its query (4.5) |
| 14 | Silent on model location, version gate, retention ceiling and read-only on temporary tables | Four sentences in 4.11, 4.1, 4.13 and 5.5 |

### 7.3 Removal list

Remove now, and add back only on a measured need:

- The shown purpose line; the doubt paragraph at the top; read-back as a blocking wait.
- The recipe pick shown to the user; `recipe.switch`; the thirteen specific recipes.
- `plan.tick` as a tool; "What else?" suggestions.
- Importance from usage; deputy; the 7- and 14-day chase.
- Tags on notes; lessons and events as separate concepts; `about_person`; `working` as a trust level.
- Until the core is in use: tracked queries and scheduling, `map.diff`, `path.run_table`, pairwise generation, standing approvals, pinned attachments.
- Refusal of empty sections; code omits a section with nothing in it.
