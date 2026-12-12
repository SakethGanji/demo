# Fresh evaluation: analyst and tester as people to work with

Judged on paper from `DESIGN.md` and `PLAYBOOKS.md` only. Nothing was run; every grade is a projection.

**Verdict.** Good enough to build. It reads like the junior the owner described. The analyst is close to a very good human junior. The tester is a step behind, mostly because of the go-ahead round trip and because it reads pages as text. Changes 1 and 2 below are cheap and worth making before the build; the rest can wait for the thirty requests.

Grades: G = Good, O = OK, W = Weak. Columns: Listened, Understood, Did it well, Easy to work with, Learned.

## 1. A week with the analyst

| # | The person says | What the bot does | L | U | D | E | Ln |
|---|---|---|---|---|---|---|---|
| A1 | "For October, failed SEPA payments by day and by reason code, split retail and corporate, and export it as CSV." | Short plan, uses the team's meaning of "failed", runs, reads the checks, exports. The review step goes through the request part by part. | G | G | G | G | G |
| A2 | "How are card disputes looking?" | Picks one reading (this month against last), says so, answers in two sentences. | G | O | G | G | O |
| A3 | "No, use value date, not booking date." | Re-runs from the previous query. Stores it the first time; code adds "Noted". | G | G | G | G | G |
| A4 | Mid-job: "Actually drop corporate, just retail, and add amounts." | The message reaches the next step and the plan changes. But the review step checks the original request, so the reply may list corporate as "not done", or the bot may finish it anyway. | O | G | G | O | G |
| A5 | "Same breakdown we did last Tuesday, but for November." | Searches past runs by date, opens the query, re-runs with new dates. Works if that run is in this notebook or an attached context. | G | G | G | G | G |
| A6 | "Just total the amount column across all payments." (mixed currencies) | Says in one sentence that currencies differ, gives totals per currency, shows the as-asked total if cheap. | G | G | G | G | O |
| A7 | "Reconcile payments against ledger postings for Q3, find the breaks, tell me the main causes." | Long-job plan, works in the background, parks what it cannot resolve, wraps up at 80% with a hand-over. | G | G | O | G | O |
| A8 | "Quick, just the number of open cases over 30 days, meeting in two minutes." | No plan, no review, one line. The playbook's "compare it with something" and "look one level deeper" may add a sentence and some seconds nobody wanted. | G | G | G | O | O |

## 2. A week with the tester

| # | The person says | What the bot does | L | U | D | E | Ln |
|---|---|---|---|---|---|---|---|
| T1 | "On payment entry as maker: amount is mandatory, the 5,000 limit holds, Cancel discards changes. Then check the checker sees it in the queue." | Plan, one go-ahead request for Save and Submit, edges and blank, reads values back, reproduces any problem, reports per part. Two sign-ins and one click needed. | G | G | G | O | G |
| T2 | "Have a look at the new beneficiary screen, see if anything's off." | Looks without saving, tries wrong input, notes console errors and odd wording, says it did not save and cannot judge looks. | G | G | O | G | O |
| T3 | "That's not a bug, 5,000 itself is allowed." | Withdraws the finding, stores the rule for that screen with "Noted", uses it as the expected result next time. | G | G | G | G | G |
| T4 | Mid-run: "Stop the maker checks, do the checker flow instead." | Follows at the next step, cleans up, asks a new go-ahead for the checker's controls. Same review-step problem as A4. | O | G | G | O | G |
| T5 | "Re-run what you did Tuesday on the limit field, there's a new build." | Finds the stored path, replays it with no model calls, reports only what differs. | G | G | G | G | G |
| T6 | "Press Approve on the entry screen as maker." (makers have no Approve) | Says there is no such button for a maker, offers the nearest: Submit as maker or Approve as checker. | G | G | G | G | O |
| T7 | "Go through every screen in the payments module as maker and checker: mandatory fields and error messages." | Long job. 200 steps will not cover it; it wraps up, hands over, and needs "keep going" several times. | G | G | O | O | G |
| T8 | "Release in ten minutes. Just check login works and a payment can be saved." | Starts at once, but the save waits for a go-ahead click even though the person just asked for a save. | G | G | O | O | O |

## 3. Against a very good human junior

- **Speed and stamina:** better.
- **Showing its work:** better. Every figure traces to a query; every defect is reproduced with a screenshot.
- **Never inventing a number:** better. Code enforces what a human only promises.
- **Told once:** as good or better. It does not forget, and it says "Noted" so you can catch a wrong take.
- **Finding last Tuesday's work:** better, if the context is attached. A human recalls work from any notebook; the bot sees only what is attached.
- **Loose requests:** about as good. The assume-and-say habit is what a good junior does.
- **Being redirected mid-job:** slightly worse as written. A human drops the old ask cleanly; the review step still looks at the original.
- **Standing instructions in a long notebook:** worse as written. A human keeps "in here, always EUR" in mind all week; the bot has no notebook-level memory and sees only the last ten runs.
- **Pressing Save on a test system:** worse. A human just does it; the bot waits for a click first.
- **How a screen looks:** worse. It reads text and says so honestly.
- **Sensitive columns:** worse. A human with access sees customer rows; the bot cannot show, filter or group on a hidden column.
- **Jobs beyond the tools:** worse. No schedule ("every Monday"), no ticket filing, no statistics beyond SQL. It will say so.

## 4. Listening: what would make it not listen

Little, honestly. The assume-or-ask table, "lead with the answer" and the part-by-part review are right. Six real risks:

1. **Ignoring a redirect at the end.** The review step gets "the request, the draft reply and the results", not what the person said mid-run. A changed mind can come back as "not done" or get redone.
2. **Forgetting an earlier instruction in the same notebook.** Memory scopes are person, team, subject, project. Earlier runs show as request and final reply only, and only the last ten. A steer given mid-run ("no charts in here") is gone by the next run unless the model chose to store it.
3. **Over-expanding a quick answer.** "Asked for a count, it also says whether that is normal" plus the playbook's "A number on its own says little" make the extra sentence a habit, even for "just the number".
4. **A growing tail.** Assumption, caveat, what it added, what it skipped, what it is unsure of, an offer of notes, "Noted", a colleague's hint. Together they can bury the answer. A table with no notes draws an offer after every answer.
5. **Code talking over the bot.** "Anything code adds goes after the bot's first sentence" puts warnings mid-reply. The "missing days" check will fire on every weekend in bank data.
6. **Over-asking, tester only.** A request that itself says "save" still needs a go-ahead click.

Minor: a two-part quick question gets no review step. A rounded figure ("about 1,200") is not in any result and will be bounced.

## 5. Scores (projected)

| | Analyst | Tester | Very good human junior |
|---|---|---|---|
| Listens | 8 | 7.5 | 8 |
| Understands | 8 | 7.5 | 8 |
| Does the job well | 7.5 | 7 | 8 |
| Easy to work with | 8 | 6.5 | 8.5 |
| Learns | 8 | 8 | 7 |
| Finds things in its notes | 7.5 | 8 | 6 |
| **Overall** | **8** | **7** | **8** |

## 6. Changes, at most six

**1. The latest word is the job.** DESIGN section 4, "Checks its own work": replace "the model is given the request, the draft reply and the results" with:

> the model is given the request, everything the person said during the run, the draft reply and the results. Where a later message changes the request, the later message counts. A part the person dropped is dropped, not listed as not done.

PLAYBOOKS, replace "If the person redirects you, follow." with:

> If the person redirects you, follow: the latest thing they said is the job. Change the plan, drop what they dropped, and do not report it as missing.

**2. Remember what was said in this notebook.** DESIGN section 5, Scope, add:

> A memory can also belong to this notebook ("in here, always show EUR"). Notebook memories are always in the package.

Section 3, replace "Earlier runs in the notebook appear as request, final reply and the names of their results" with "…appear as request, what the person said during the run, final reply and the names of their results". Add `notebook` to the scope list in the `memory` table.

**3. A request to save is the go-ahead.** An owner decision, since it loosens a hard rule. DESIGN section 6.2, replace "If the request itself names controls and a limit, the bot sends the go-ahead request already filled in, for one click." with:

> If the person's own request tells the bot to save or submit ("check a payment can be saved"), that message is the go-ahead for those controls. Code matches the control names, applies a default limit (20, a starting value), and the bot says in its first update what it will press. Delete, approve, pay, send, release and post still need the explicit go-ahead.

**4. Loosen the extras.** PLAYBOOKS, Data analyst, replace "A number on its own says little. Compare it with something: yesterday, the usual level, a trusted figure." with:

> A number on its own often says little. When it helps and is cheap, compare it with something: yesterday, the usual level, a trusted figure. Skip it when the person wants just the number.

PLAYBOOKS, For both, add:

> One offer per reply at most. If the person is in a hurry, give the answer and stop.

DESIGN section 5, replace "answers, and offers the notes at the end" with "answers, and offers the notes once per notebook".

**5. Let the bot pick the caveat.** DESIGN section 4, replace "Anything code adds to the reply goes after the bot's first sentence." with "Anything code adds goes after the bot's own words." Replace "A warning that matters is brought up into the reply by code, not left in the panel." with:

> The model sees the warnings and decides which one changes how to read the answer. Code adds a line only when a result was cut off or a join multiplied rows and the reply does not mention it.

In the checks list, change "any missing days inside it" to "any missing business days inside it".

**6. Titles that can be found.** DESIGN section 5, replace "as a searchable draft titled from the request" with:

> as a searchable draft with a one-line title and summary the model writes with its final reply (what, which period, which table or screen). A raw request such as "and for last week?" cannot be found later.

## 7. What cannot be judged on paper

- Whether the model stores a correction every time, and neither too much nor too little.
- How long real replies get once every "say so" clause fires together.
- Whether writing figures as references makes replies stiff, and how often a rounded number is bounced or removed.
- Search quality, above all if no embedding model is allowed and it falls back to keywords.
- How often hidden columns block an ordinary question. This depends on the safe list.
- How often the guard holds harmless requests on real applications, and how tiring go-aheads become.
- Whether a text outline is enough for real bank screens: old frameworks, frames, grids, pop-ups.
- Whether the step and time budgets fit real jobs, and how the wait feels.

The thirty requests per bot are the right test. Include a mid-run change of mind, a standing instruction given early in a long notebook, and a hurried request; those are the three places this review expects misses.
