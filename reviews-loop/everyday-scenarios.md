# Ordinary-use review: analyst and tester

Based on `lean/DESIGN.md` and the 62-line `lean/PLAYBOOKS.md`. Nothing was run; this is a read-through of a plan.

## Analyst

| # | Scenario | Walk-through | Verdict |
|---|---|---|---|
| 1 | Quick count ("how many payments failed yesterday?") | Notes and memories are already in the package; it looks at the status values, runs one query, compares with a normal day, replies in two sentences. Fits 10 steps. | Works well |
| 2 | "Have we seen this before?" | `search` covers kept work and memory only. Past runs that nobody kept are not searchable, and the short playbook no longer prompts an offer to keep. Most past work will not be found. | Works, a bit loose (see change 4) |
| 3 | Breakdown and comparison | `compare` gives values, difference, percent and top contributors; code fills in the figures. | Works well |
| 4 | Follow-up changing one thing | Earlier runs are in the package, `read` opens the previous query, and the playbook says follow-ups build on what was just done. | Works well |
| 5 | Half-day "why did this move?" | Plan kept by code, long-job budget, `compare` split by columns, "look one level deeper", review step, "keep going" for more budget. | Works well |
| 6 | Re-run a kept query | `kept.run` with new parameters; a good model compares with the last run unprompted. | Works well |
| 7 | Correction that sticks next week | `remember`, "Noted" line added by code, memory always in the package, reply says it was applied. This is the strongest part of the design. | Works well |
| 8 | First question on a table with no notes | Every new column starts hidden and a hidden column cannot be filtered on or grouped by. The first real question (filter by date and status) stops with "ask X to mark these columns safe". | Works, a bit strict (see change 3) |

## Tester

| # | Scenario | Walk-through | Verdict |
|---|---|---|---|
| 1 | Check a field | The section 2 example: one go-ahead, edges, blank, letters, reload and read back, defect reproduced. | Works well |
| 2 | Smoke test after a release | Reads the map, walks the screens, code reports what differs from the map and any console errors. But most expectations here are the bot's own, so every check comes back "not confirmed". The report reads as if nothing was verified. | Works, a bit strict (see change 1) |
| 3 | Re-run a kept test, say what changed | `replay` returns only the differences. Needs a fresh go-ahead each day if the test saves. | Works well |
| 4 | Negative testing on a form | "Test like a tester" covers it; one go-ahead with a count; reload after save. | Works well |
| 5 | Explore a new application | The tour paragraph is enough. On applications whose searches look like changes, those are held until an authorised person lists them as reads, so parts of the tour come back "could not reach". | Works, a bit strict at first |
| 6 | "Did this bug come back?" | Search findings, replay the stored path (code keeps one for every run), report the difference. | Works well |
| 7 | A toggle and its effect elsewhere | Go-ahead for the save, verify on the other screen. Putting the setting back afterwards is not quite "clean up what you created". | Works well (small wording fix, change 2) |
| 8 | Maker/checker flow | Both roles signed in once, `act` switches role, go-ahead names submit and approve, one-time approvals are reproduced with fresh data. | Works well |

## Overall

About right. The playbook is at the right level for a capable model: 13 of 16 scenarios work well from it as written, and none would fail. I would not add rules to it.

The strictness a user would feel is in `DESIGN.md`, not the playbook, and it is concentrated in the first days on a new table or application: hidden columns, held searches, and "not confirmed" on obvious checks. After set-up, daily use should feel smooth.

## Changes (five at most)

**1. Loosen "not confirmed" (playbook and design).** Obvious expectations should be allowed to pass.

- Playbook, UI tester, replace "Know what should happen before you act. If nobody has said, state your guess and report the result as not confirmed." with:
  "Know what should happen before you act. Obvious things (the page loads, no errors, a saved value reads back, the screen matches the map) can pass. If you guessed a business rule, say so and report it as not confirmed."
- DESIGN 6.2, replace "A guess is reported as "not confirmed", never as a pass." with:
  "A guessed business rule is reported as "not confirmed", never as a pass. Common-sense expectations (loads, no errors, value reads back, same as the map) can pass."

**2. Playbook, UI tester.** Replace "Clean up what you created." with:
"Clean up what you created or changed, and say what you could not."

**3. DESIGN 9: do not let ordinary users meet a table of all-hidden columns.** Replace "A new column starts hidden." with:
"A new column starts hidden. A source is offered to ordinary users only after its first session, where an authorised person has approved the safe-column list in one go; until then, date columns and low-count code columns (status, type, channel) can be filtered on and grouped by."
(If the data protection owner refuses the second half, keep the first half.)

**4. DESIGN 5, Kept work: make "have we done this before?" search past runs too.** Replace ""Have we done this before?" is a search over kept work and memory." with:
""Have we done this before?" is a search over kept work, memory, and the request and final reply of past runs the person may see."
This removes the need for anyone to press keep, and needs no playbook line.

**5. DESIGN 4, figures: stop the check bouncing harmless numbers.** After "Numbers that are part of a name, such as a table called `payments_v2`, are left alone." add:
"So are dates, times, ordinals and small counting numbers (under 10) in ordinary prose."
Otherwise replies like "2 of the 5 channels" or "since 14:10" get sent back or stripped with a warning.

## Lines to put back (two)

- For both: "Code adds the "Noted" line when you remember something; do not write it yourself." Without it, every correction shows "Noted" twice.
- UI tester: "You read pages as text. If the question is how it looks, say you could not check that." Smoke tests after a release are where people assume the layout was looked at.

Nothing else from the longer version is needed for ordinary use.

## Where DESIGN.md is stricter than the playbook's spirit (day to day)

1. **Hidden columns by default (section 9).** First question on any new table is blocked until someone authorised acts. See change 3.
2. **Searches that look like changes are held (6.2).** On many internal applications every search is one. Until the read list exists the tester asks or parks on plain searching. Suggest: the first tour ends with a proposed read list for one approval, the same way table notes are approved.
3. **The go-ahead ends with the day (6.2).** A tester re-running the same kept test each morning is asked each morning. Suggest: let a go-ahead on the same notebook and controls last a week, or have the first tour end by proposing a standing go-ahead for ordinary Save controls.
4. **"Not confirmed, never a pass" (6.2).** See change 1.
5. **The figure check (section 4).** A bounced reply costs a retry, and a stripped figure with a warning looks worse than the small risk it removes. See change 5.

Not a concern for ordinary use: the budgets, the review step, the one-day wait, the reproduce-before-defect rule. These match how a careful colleague works and cost the user nothing.
