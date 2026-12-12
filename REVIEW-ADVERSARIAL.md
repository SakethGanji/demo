# Adversarial review: why this design may not produce "a really good junior"

Scope: `DESIGN.md` section 0 and `RECIPES.md` read in full; sections 1 to 3 and the appendices skimmed. Position taken: the design will not deliver the owner's goal. Estimates below are mine and are labelled as such; the design gives no measurements (section 5).

Short version: the design builds a careful, well-audited form-filler. It is strong on "does not make things up" and weak on "behaves like a person you can hand work to". It moves the judgement, the memory upkeep and the initiative onto the supervisor, and then depends on that supervisor never tiring.

## 1. Unlike a human junior

| Trait of a human junior | What the design gives | What it will feel like |
|---|---|---|
| Continuity | A notebook brief of 300 tokens rebuilt each step (0.7), plus stores. "The bot forgets between steps" is stated | A colleague who re-reads a one-paragraph file about you before every sentence. It knows what was kept, not what was discussed, tried and dropped |
| Initiative | Only "what else?": up to three suggestions at the end (0.9). Scheduled runs only for tracked queries | It never comes back with "I looked at X because Y worried me". Work happens only when asked |
| Relationship with a supervisor | A review queue per person and question owners (0.9). Nothing about one person's preferences, level of detail, or trust earned | Every supervisor is the same supervisor. It does not learn that one wants the query first and another wants the headline |
| Growth over months | Lessons: one line per recipe and subject, at most five shown (0.7 flags block) | Growth is capped at five sentences per recipe. The design does not say which five when there are twenty |
| Tacit norms | Only what someone wrote as a note, expectation or event | Unwritten norms ("we never quote that table to the regulator") do not exist until after the mistake |
| Notices the task is wrong | The frame asks when a slot is empty or "two readings would change the result" (0.2). No step asks "is this the right question?" | It answers the question asked, neatly, with caveats. A degree point: `cannot_answer` does offer "the nearest thing that can be answered" |
| Manages own time | Fixed step limits (15, 25–40, 60) and a hand-over at the limit | It stops at step 15 mid-thought and hands back, whether one step or thirty remained |
| Juggles tasks | One notebook, one bot, one recipe, one switch (RECIPES rules) | A request that is half question, half reconciliation is forced into `general-analysis` or split by the person |
| Admits confusion early | Stop-and-ask on a frame gap, a dangerous action, conflicting expectations, or budget end (0.9). Confidence line built by code; "the model does not rate its own confidence" | It cannot say "I am not sure I understood this table". Its doubt is counted from input statuses, not expressed. Late surprises follow |
| Knows who to ask | A question has an owner field (0.9). How the owner is found is not said | Questions land on whoever opened the notebook, or on nobody |

The deepest gap: a junior's notes are their own. Here every note is a draft until a person confirms it (0.7), and drafts die after 30 days (0.8). The bot has no private working memory at all. "Excellent note-taking" becomes "excellent note-proposing".

## 2. The supervisor's side

What a person must do, per the design:

| Duty | Section | Frequency (my estimate) |
|---|---|---|
| Unmask each column | 0.10 | Once per column; a 200-table source may have thousands |
| Fill grain, keys, quirks in the dictionary | D2 | Once per table, then upkeep |
| Mark importance | 0.9 J1 | Once per table, column, metric, screen, path, requirement |
| Set or confirm expectations; keep review dates | 0.9 | Continuous |
| Write events | 0.9 | Every release, migration, late load |
| Answer questions | 0.9 | 0–3 per task |
| Keep or discard drafts, notes, lessons | 0.7, Appendix A | 2–5 per task |
| Approve each dangerous element, per run | 0.3 | Several per run |
| Clear dangerous marks on the map | 0.3 | Once per element |
| Approve case tables | 0.3 | Once per table, possibly hundreds of rows |
| Confirm baselines, heal proposals, map updates | 0.3, 3.3, 3.5 | Tens per changed build |
| Re-check sampled kept things; read the daily summary | 0.9 | Each period, each day |

Estimate: a plain analyst question produces three to six decisions. Ten questions a day is 30 to 60 queue items for one person. A regression run after a visible UI change could produce dozens of heal and map proposals. For a single figure a competent person could pull in ten minutes, reading the frame, the assumptions, the checks and the drafts takes about as long. The bot only wins on repeat work, and repeat work only exists after the keeping was done.

Predictable behaviour under load:

- **Rubber-stamping.** "Confirmed" becomes the top trust rank (0.8) and gives "pass or fail at once" (0.3). The design's whole safety case rests on a click made at item 40 of a queue.
- **Fatigue with dangerous approvals.** Approval is per element per run (0.3). People will approve in bulk or clear the mark on the map for good.
- **Absent owner.** Unanswered questions sit in the brief; drafts are deleted at 30 days (0.8). The design does not say the bot chases, escalates or re-proposes. Knowledge is silently lost.
- **Two people disagreeing.** Appendix B says the second keep "shows the difference and asks". It does not say who wins, and expectations, importance and lessons have no such rule at all. The stop-and-ask fires when two expectation sources disagree, then waits on the same two people.

The design admits this in one sentence (end of 0.9). It treats it as a caveat. It is the main risk.

## 3. Failure stories

Each follows the design as written.

**Analyst**

1. **The assumed population.** Asked for "payment volume last month" for a pricing paper. The model fills population as "all payments", marked assumed. It sees only one reading, so no question is asked. Reversed payments are included. No join, so no warning. No metric exists, so the answer says "not tied to any control". The figure, 6% high, goes into the paper; the assumptions section is not read. Allowed by 0.2 "Frame slots carry a source": it asks only when the model itself sees two readings.
2. **Normal learned from a bad month.** History proposes "daily count between 900 and 1,100". A feed was double-loading that quarter. A person confirms from the queue. After the fix, true values near 600 are flagged "unexpected" daily and the team learns to ignore the flag. Allowed by 0.9 expectations "proposed from history and confirmed"; the sampling that might catch it (J9) is "later".
3. **The wrong prior answer.** Asked for "active customers, retail". A confirmed kept answer for "active customers" (all segments) exists on the same subject; a draft retail one also exists. Ranking puts trust before match (0.8), so the confirmed one is first. Recipe step 2 says "if a kept answer or metric fits, use it". The tie-out then agrees with the same kept query, so the confidence line looks strong. Allowed by 0.8 ranking and `answer-a-question` step 2.
4. **The reconciliation that matched too well.** "Reconcile the ledger extract with the payments table." No reconcile recipe is written yet; `compare` is picked. `data.match` normalises keys: trim, case, leading zeros (0.2). Accounts `00417` and `417` are different accounts in one source. They are matched as one. The report shows zero unmatched. Allowed by 0.2 "Files and matching" and by RECIPES listing only six written recipes.

**Tester**

5. **The button called "Release".** In `learn-an-area` the bot walks a payments area. The recipe says "do not submit, save or delete", which is an instruction to the model. The code rule covers names suggesting delete, submit, approve, send, pay, cancel or confirm (0.3). "Release batch", "Post", "Save", and an icon-only button match none. The bot clicks "Release". The environment is on the allow-list, but the test batch belonged to another team and triggered e-mails. Allowed by 0.3 "Safety by default": a word list, and "save" is in the recipe but not the list.
6. **The baseline that hides the fee.** A person confirms a run of the transfer screen; it becomes a baseline. Changing text is replaced by patterns (0.3), and U10 says a changed date or counter is not reported. A later build shows a fee of 15.00 instead of 1.50. It matches the amount pattern. Pass. Allowed by 0.3 baseline source and U10.
7. **The map that did not know.** A new build adds an "override limit" screen behind a new menu entry. `run-regression` replays stored paths and reads "only the differences". Staleness is detected only when a stored element is missing or a skeleton hash differs on replay (1.4). No stored path passes the new screen. The report shows all tests passing; coverage "by map" is complete against the old map. Allowed by 1.4 staleness and `run-regression` step 2.
8. **The lesson that silenced a defect.** A person corrects: "slow load on the statements page is known, do not report it". It becomes a lesson fed to "every run of that recipe on that subject" (0.9). Three months on, a different statements screen takes forty seconds. The model, holding the lesson, records nothing. No duration expectation was set. Allowed by 0.9 lessons: free text, scoped to recipe and subject, no expiry stated.

Two smaller ones: an intermittent double-submit defect "does not reproduce" and is filed as an oddity (0.3); a 200-row case table is approved "once" and one misread boundary becomes source "requirement".

## 4. Structural objections

- **Too rigid for "can do anything".** Thirteen recipes are written; about 37 are listed. Anything else goes to a general recipe that is a four-line outline. One switch per run. A matter of degree: recipes are data, so adding is cheap. But the claim "anything in the role" then depends on someone writing and testing recipes for ever.
- **6–7k tokens is thin.** 800 tokens for prepared matches must hold definitions, columns, kept queries, past answers and notes. A six-table query needs more column knowledge than that. Older steps shrink to one line each, so the model cannot see the SQL it wrote three steps ago without spending a step to reopen it, against a 15-step limit. A page with 300 elements exceeds the 1,500-token step block and is "cut to landmarks". The sizes are "not measured" (0.7). Current models handle far more context; the limit buys cost control and pays in comprehension.
- **Worse than a free agent?** For safety and arithmetic, no: code-side checks, values by reference and the read-only connection are real gains. For understanding, probably yes. Appendix A says "there is no free-text claim" and "raw model text is never shown as a finding". That removes the channel through which a junior says "this looks odd and I cannot say why". The design never proposes testing against a looser agent with the same tools.
- **Apparatus weight.** Eight note kinds, expectations, importance, events, questions, lessons, review dates, sampling, a queue and a daily summary. Each is sensible. Together they are a second job. Stores that are half-maintained are worse than none, because code treats them as truth.
- **Two bots apart.** 1.1 says a notebook has one bot. The bridge is `matches_query` against a query "a person kept in a data notebook" (0.3). So "the screen shows the wrong balance" needs a person to run one bot, keep a query, open the other bot and attach it. A human pair would talk.
- **Scope.** 46 numbered work items plus recipes and a "later" list. Section 5 says prior reviews scored it 6 and 5.5 out of 10, no practitioner has reviewed it, and no time targets exist. The risk is a year of plumbing before anyone learns whether the bot is pleasant to work with.

## 5. What the design never says

| Topic | State in the design |
|---|---|
| Day one on a new system | "New: starts with an empty store" (1.1). Everything is masked (0.10), nothing is marked, every button word-matched as dangerous. No onboarding conversation is described |
| Cold start | With no expectations, metrics or importance, every answer reads "not tied to any control" and "not ranked". The first weeks are the worst weeks, and first impressions set trust |
| Concurrency | Covered only for two drafts of one object (Appendix B). Not for two people steering one notebook, or conflicting marks |
| Undoing a kept mistake | Undo moves the pointer back and dependants are one query (Appendix B). Nothing recalls answers already exported or tells the people who used them |
| Cost | Not estimated. My estimate: a 40-step analysis is about 280k input tokens; vision calls are extra |
| Latency | "No time targets are set" (section 5). Fifteen sequential model calls is unlikely to feel conversational |
| Model upgrade | Version stamps cover payload, fingerprint, recipe and tool (Appendix B). Model version is not listed. Lessons and recipes tuned to one model may misfire on the next |
| Evaluation | Ten requests per written recipe (S8). No hard cases, no measure of supervisor time, no comparison with a person or a simpler agent |
| Recipe ownership | "Shipped with a role, or saved by a project" (Appendix B). Who approves a change is not said |
| Audit | Run steps are deleted at 90 days, drafts at 30 (0.8). An unkept answer pasted into an e-mail has no evidence after three months. 0.10 says no one responsible for data policy has reviewed it |

## 6. Steelman, then verdict

**The strongest case for the design**

1. It puts each failure-prone habit where it is reliable: arithmetic, logging, checks and refusals in code.
2. Every figure traces to a result and every expectation to a source; a bank needs exactly that.
3. Small fixed context makes cost and behaviour predictable and independent of schema or site size.
4. Recipes as data let the team improve behaviour without code and measure each change.
5. It is honest about its limits (0.9, section 5), which most designs of this kind are not.

**Verdict.** It will produce a trustworthy tool. It will not, as written, produce something that feels like a good junior. Three objections matter most.

| # | Objection | Smallest change that answers it |
|---|---|---|
| 1 | The supervisor is the hidden engine and will stall (0.9 last paragraph). Confirmation at volume becomes rubber-stamping, and "confirmed" is then treated as truth | Set a decision budget: at most one review card per task, batched at the end, with only blocking questions asked during. Measure decisions per task in the test set (S8) and fail a recipe that exceeds the budget |
| 2 | The bot cannot doubt. It cannot question the task, its inputs, or a confirmed thing; its uncertainty is counted, not voiced (0.9 "sure or not sure", Appendix A) | Add one free-text field to every answer and report, shown first and clearly marked as the bot's own view: "what I am unsure about and what I would check with you". No digits rule still applies |
| 3 | No continuity or working memory of its own: 300-token brief, drafts that expire, five lessons | Give each subject a "working notes" page the bot writes without confirmation, marked low trust, read at the start of each run, editable by people. Never deleted on a timer |

**Ranked gaps to fill**

1. **Doubt channel.** The free-text "unsure / would check" field above.
2. **Bot's own working notes** per subject and per supervisor (preferences, things tried, dead ends).
3. **Decision budget and batching** for the queue; track supervisor minutes per task as a first-class measure.
4. **Challenge the task.** First step of every recipe: one line, "what this is for and whether a different question would serve it better". Optional to act on.
5. **Read back before work.** For any assumed frame slot on a critical subject, show a one-line read-back and wait, as a junior would say "so you want X, excluding Y?".
6. **Match before trust, and show conflicts.** In 0.8 ranking, never let status outrank fit; when a confirmed and a better-matching draft both appear, show both.
7. **Day-one onboarding recipe.** A guided first session per system: the bot explores, then asks the ten questions that matter most (key tables or screens, what is dangerous, who owns what).
8. **Danger by default, not by word list.** In exploration, treat any control that causes a non-GET request as dangerous until cleared; keep the word list as a hint only.
9. **Numbers in baselines.** Do not pattern out amounts, rates and totals by default; ask once per field whether it should be fixed, computed or free.
10. **Map freshness on every build.** A cheap menu-and-link sweep before regression; report "screens never seen before" first.
11. **Lessons with scope and expiry.** Each lesson names the target it applies to and a review date; show the model which lessons it applied, in the report.
12. **Chase and escalate.** Unanswered questions and expiring drafts are raised again, then go to a named deputy; nothing is deleted in silence.
13. **Recall path.** When a kept thing is undone, list every answer, export and test that used it and notify the people who received them.
14. **Joint work.** Let one notebook call the other bot for a single bounded request ("give me the query for this balance"), with the result attached as a draft.
15. **Evaluate against alternatives.** Run the test set also with a loose agent given the same tools and a large context, and with a person; record outcome, time, cost and supervisor effort. Stamp the model version on every run.

**What to remove**

- Per-element, per-run approval of dangerous actions; approve per test or suite instead.
- The daily summary as a separate thing; fold it into the queue.
- Importance as a separate manual mark; start from usage and what people ask about, let people override.
- "What else?" on short recipes; keep it for analysis and exploration only.
- Five of the eight note kinds; keep fact, decision and question, with tags.
- The one-switch limit on recipes and the rule that raw model text is never shown (Appendix A); allow marked free text.
- The 30-day silent delete of drafts.
- The unwritten two-thirds of the recipe lists as a commitment; build the general recipe well and add specific ones only where the test set shows a need.
- The vision checklist and golden images until the text path is proven (already "later"; drop them from the plan).
