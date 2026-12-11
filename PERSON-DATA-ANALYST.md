# The ideal data analyst, and what the bot needs to match them

Scope: the "have you seen this before?" job in `DESIGN.md` section 0 and section 2.
"In the design?" is judged against `DESIGN.md` only. Items that live only in `FOUNDATION.md` or `HANDOFF.md` are marked "partly".

## 1. The person

A careful analyst who has worked with the bank's production data for years. They are quick with SQL, but that is not what makes them good. They are good because they write everything down, they check every number before they say it, and they remember what was already found. When someone describes a problem, they first look in their own records. They ask one short question when a word could mean two things. They say "I don't know" without embarrassment. They never change data; they only look. When they go on leave, a colleague can pick up their notebook and carry on the same day.

## 2. A day in their work

**Scene 1. Someone brings a new issue.** "I've seen payments with no value date."
1. Repeats it back in exact terms: which table, which column, "no" meaning null or empty.
2. Searches the issue list by words, by table and column, and by affected records (0.2).
3. No match. Writes a query that finds the records, checks it (scene 5), shows the count and five example rows.
4. Asks: "Is this what you meant?" On yes, saves a draft issue: description in the reporter's words, the query, first count, who reported it, date.
5. The issue becomes active only when a person keeps it.

**Scene 2. Same question as last month, different words.** "Transactions missing settlement date."
1. Search finds the issue from scene 1 through the column match, not the words.
2. Answers: "Yes. First seen in the first week, 41 records then, 12 at the last run. Confirmed by the payments team. Status: open."
3. Adds "settlement date" as another name for the column, so the words match next time.
4. Logs that the question was asked again and by whom. Repeat questions show which issues matter.

**Scene 3. Monday batch shows a count jumped.** 12 last week, 480 today.
1. Does not announce it yet. First checks: did the query run fully? Did the table load late or twice? Did the rule change?
2. Compares total rows in the table with last week. If the table doubled, the issue may not have grown in share.
3. Breaks the count down by one column (branch, source system, load date) to see where the jump sits.
4. Writes a note on that data point: what was checked, what was found, what is still unknown.
5. Tells the owner, with the numbers and the breakdown, and opens a follow-up item.

**Scene 4. A column they have never seen.**
1. Looks it up in the column dictionary. Nothing useful.
2. Profiles it: type, null share, distinct values, min and max, a few samples.
3. Writes a guess in the dictionary, marked "assumed, not confirmed", and asks the person who knows.
4. Until confirmed, any answer using that column says so.

**Scene 5. A query returns a suspicious number.** More problem records than the table has customers.
1. Counts rows before and after each join. Finds a join that multiplies rows.
2. Checks nulls in the join key, the date range actually covered, and one total against a known figure.
3. Fixes the query, reruns, and keeps both results with a note on why the first was wrong.
4. Reports only the checked number.

**Scene 6. A rule needs changing.** The team says test accounts should be excluded.
1. Saves the new query as a new version of the same issue, with the reason and who asked.
2. Runs old and new on the same day and records both counts, so the step between them is explained.
3. Marks the change date on the history. Never draws one trend line across it without the mark.

**Scene 7. Handing over to a colleague.**
1. Writes one page: open issues with latest counts, items waiting on someone, things assumed but not confirmed, known data quirks.
2. Every line points to its record. Nothing lives only in their head.

## 3. Habits of the best one

| Habit | Why it matters | What the bot must have | In the design? |
|---|---|---|---|
| Understand the schema before querying | Wrong table or column gives a confident wrong answer | Column dictionary read first; query refused if a column does not exist | Yes (D2, 2.2 step 1, 2.3 step 5) |
| Ask when a term is ambiguous | One question is cheaper than a wrong count | `clarify` finish with up to 3 options | Yes (2.1 row 8) |
| Check a result before trusting it | Join duplicates, nulls and partial dates are the common errors | A fixed check after each run: row count, duplicate keys, null share in keys, date range, one sanity total | Partly (2.3 checks the query, not the result) |
| Keep a logbook | Memory fails; records do not | Run steps stored; one note table for findings | Partly (S2 stores steps; no findings note) |
| Never re-derive what was done | Saves time; keeps answers consistent | Search issues and kept queries before writing SQL | Yes (D7, 2.2 step 2; kept queries are "next" item 6) |
| Recognise a repeat under different wording | People describe the same fault many ways | Three-way match: words, columns, rows | Yes (0.2) |
| Know when a rule changed | Old and new counts are different measures | Version on every count; overlap run at change | Partly (D5 keeps versions; no overlap run, no rule on mixing) |
| Notice trends and jumps | A jump is the real news | Unusual-count check on history | Partly (0.6 item 2, not core) |
| Say "I don't know" / "the data cannot answer" | False certainty is worse than no answer | Typed finish for "cannot answer", with the reason | Partly (step 3 only offers `clarify`) |
| State assumptions | The reader can catch a wrong one | `explain` part lists interpretation and filters | Yes (2.1 row 9) |
| Record who decided what | Audit; avoids re-arguing | Decision log: who, when, what, why | Partly (`created_by`, feedback; no reason field on issue changes) |
| Know data freshness | Yesterday's load explains many "issues" | Last load time per table, shown in every answer | No |
| Hand over cleanly | Work survives absence | A generated handover summary from stored records | No |
| Learn the local vocabulary | Teams use their own words | Aliases on columns; learn new ones from use | Partly (`aliases` exists; nothing adds them from conversations) |
| Follow up on open items | Unanswered questions go stale | Open-item list with owner and due date | No |
| Know confirmed versus assumed | Not all past answers are equally solid | Status on every stored fact: draft, kept, confirmed, by whom | Partly (draft/kept exists; "confirmed by a person" not on issues or dictionary notes) |

## 4. What they keep track of

| Record | Fields, in plain words | Design table |
|---|---|---|
| Issue | Title, description, status, owner, reporter, first and last seen | `issue` |
| Rule version | Query text, valid from, reason for change, who changed it | `issue_version` (reason and who: NEW fields) |
| Count over time | Issue, version, run time, count, run succeeded or failed | `issue_point` |
| Tables and columns an issue touches | Issue, table, column | `issue_ref` |
| Column meaning | Table, column, type, meaning, other names, confirmed or assumed | `column_dictionary` (confirmed flag: NEW field) |
| Known values | Column, value, how often | `column_value` |
| Proven queries | Question, SQL, who verified, when | `verified_example` |
| Feedback | Run, rating, message | `feedback` |
| What was read and run | Run, steps, context versions read | run steps, `notebook_attachment` |
| Sighting | Issue, who asked, when, their wording, match or not | NEW |
| Finding note | Attached to an issue or data point: what was checked, result, what is unknown | NEW |
| Decision | What was decided, by whom, when, why | NEW (could share one table with finding notes) |
| Open item | Question, waiting on whom, since when, due, closed | NEW |
| Table freshness | Table, last load time, row count at each batch | NEW |

## 5. Gaps, ranked

1. **Result checks.** The design checks the query, not the answer. Add one tool, `result.check`, run after every `sql.run`: row count, duplicate keys, null share, date range. Warnings go into the answer.
2. **Data freshness and table size.** A jump may be a late or double load. Have the batch runner write one row per table (last load time, row count) before the issue queries; show it beside every count.
3. **Rule-change overlap.** When a rule changes, run old and new once on the same day and store both points. Never chart across versions without a marker.
4. **Notes and decisions.** One table `issue_note(issue_id, point_id?, kind, text, author, at)` with kinds: finding, decision, assumption.
5. **Sightings.** Each "seen before?" question that matches writes a row. Shows how often and by whom an issue is raised, and keeps the wording for later matching.
6. **Confirmed versus assumed.** One field, `confirmed_by`, on issues and dictionary notes. Answers say which it is.
7. **Open items.** One table with owner and due date; listed at the top of each notebook and in the batch summary.
8. **"Cannot answer" as a real finish.** Add a third finish type next to `answer` and `clarify`, with the reason (no such data, not loaded yet, masked).
9. **Vocabulary learning.** When a person's word resolves to a column or issue, propose it as an alias (a draft until kept).
10. **Handover summary.** One tool, `notebook.summary`, built only from the records above. No new storage.
11. **Breakdown and jump detection in core.** Both are on the "next" list (0.6 items 2 and 4). Scene 3 needs them; move them up.

## 6. Where a bot is better, and where it is worse

**Better**
- It forgets nothing that was stored, and searches all of it every time.
- It runs every check every time, including at 3 a.m. on a Monday.
- It never skips the logbook when busy.
- It treats the hundredth repeat question with the same care as the first.
- It is available to every team at once.

**Worse**
- It knows only what is written down. The person hears things in the corridor: a migration last weekend, a system retired.
- It cannot tell that a number "feels wrong" from business experience. It needs explicit checks and reference totals.
- It may match two issues that only look alike, or miss one described in an unusual way. A person must confirm matches.
- It can write a query that runs and is still wrong in meaning. Checks reduce this; they do not remove it.
- It cannot walk over and ask. It can only leave an open item and wait.
- It has no judgement of importance beyond counts. A small count on a critical account still needs a person to rank it.

The design's rule fits this: the bot proposes, a person keeps.
