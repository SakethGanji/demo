# Adversarial review, round 4

Judged: `lean/DESIGN.md` and `lean/PLAYBOOKS.md` only. Nothing was run. Everything below is a reading of the text.

Short version: 12 of the 18 round 3 fixes work and 6 are partly done. No BLOCKER. 4 MAJOR, 13 MINOR. All fixes are sentences, plus one column.

## 1. Fix check (round 3 findings)

| # | Round 3 finding | Now | Why |
|---|---|---|---|
| 1 | Hidden sums and joins | Works; one side effect | The 10-row floor and the join rule are in §9. "Not to an earlier result" now blocks staged work on a hidden key (finding 11) |
| 2 | Who records a go-ahead | Works | Code writes the row. No tool or reply kind carries the request (finding 3) |
| 3 | Learn from one correction | Partly | §5 is right. Playbook line 16 still says to note anything the person "tells you how they want" (finding 6) |
| 4 | Pick up a stopped run | Works | Does not say whether the next message is a continuation or a new request (finding 9) |
| 5 | Model's own number via `note` | Works | "Arguments of a tool call" still includes the model's own `note`, `plan` and `remember` text (finding 12) |
| 6 | Told at once when parked | Partly | The sentence is there. The loop has no way to send a line without ending or pausing the run (finding 3) |
| 7 | Plain question on a new source | Partly | Fixed in §5, which the model never reads. The playbook is unchanged (finding 5) |
| 8 | Wrong reading that passes checks | Works | |
| 9 | Package order | Works | §3 now describes the package three ways (finding 10) |
| 10 | Memory overflow | Works | Sentence is clumsy; "the rest" and "Others" overlap |
| 11 | "Place in the outline" | Works | |
| 12 | Build order and tools | Works | Reproduction in step 3 needs the replay engine from step 5 (finding 15) |
| 13 | Things with no home | Works | The opening still calls `DESIGN-FULL.md` only "a menu" (finding 16) |
| 14 | Sign-in parks; hand-over lists leftovers | Works | Code has no stated source for "what it created" (finding 15) |
| 15 | Anyone can stop | Partly; contradiction | "Stop… come from the person who started the run. Anyone in the notebook can stop a run." (finding 10) |
| 16 | Page text is not an instruction | Works | |
| 17 | Words used two ways | Partly | "Subject" fixed. §4 uses "review step" and "self-check" for the same thing. "Approval" still means two things |
| 18 | Both-cheap line; quote check | Works | The line sits ten bullets away from the one it qualifies |
| Rigidity | Merge and cut "For both" | Partly | Merges done. The list grew from 21 to 27 flat bullets |

## 2. Findings

| # | Sev | Finding and case | Section | Exact change |
|---|---|---|---|---|
| 1 | MAJOR | A follow-up run cannot see the previous query. Case: the §2 exchange. "Include returns" is a new run. It gets the earlier request and final reply only. The model rewrites the query from scratch, perhaps with a different day boundary, so 1,391 and 1,204 are not comparable | 3; analyst playbook | Replace the last sentence of the order paragraph with: "Earlier runs in the notebook appear as request, final reply and the names of their results; `read` opens the query or steps behind one." Playbook, replace "If this has been done before…": "A follow-up starts from the previous query or steps. Change only what was asked. If it was done before in other work, start from that." |
| 2 | MAJOR | Read literally, the playbook pads every reply. The analyst has ten "say" lines: reading used, memory used, what was added, date and day boundary, exclusions, status values, which table and why, what a rate is out of. A model that obeys them answers "how many failed yesterday?" in eight clauses. | For both | Add as the second bullet: "Where this says 'say', put it in the reply only if it could change how the person reads the answer. Otherwise put it in a step `note`; code shows notes in the details. A quick question gets a reply of a sentence or two." §4 details panel: add "and the step notes". |
| 3 | MAJOR | The loop has "pick a tool or reply" and nothing else. Three promised behaviours have no way to happen: the one-line heads-up when parking (round 3 fix 6), a side question from the person during a two-hour job, and a go-ahead request "with fields". | 3 | After "It picks a tool or replies." add: "A reply is one of three kinds, marked by the model: final (the run ends), question (the run waits; a go-ahead request is a question with its fields), or update (posted, and the run carries on). Parking a plan item posts an update. A side question from the person gets an update, and the job continues." |
| 4 | MAJOR (tester) | The go-ahead covers one run and can only be given on the bot's request. Case: 09:00 "go" for Save on the limits screen. 09:20 "also try 5,000.01": asks again. Six requests, six prompts for the same control. Also "check the limit field, you may press Save up to 10 times" still gets "OK?". | 6.2, 3, 7 | Replace "That covers the run, including…" with: "That covers the run and later runs in the same notebook on the same controls, until the limit is used up or the day ends, including reproducing a problem and cleaning up. If the request itself names controls and a limit, the bot sends the go-ahead request already filled in, for one click." §3: replace "A go-ahead does not carry over." with "A go-ahead carries over only while its day and limit last." §7: add `expires_at` to `approval`. |
| 5 | MINOR | The model reads the playbook, not §5. "Getting to know a new source" says "Ask which ones matter most" with no line on when it applies. A plain question on a source with no notes may start the tour | Both "getting to know" playbooks; 8 | First bullet in each: "Use this only when asked to get to know it. For an ordinary request on something with no notes, learn only what the request needs, answer, and offer the notes once at the end. If you need columns marked safe, list exactly which." §8 table: "When asked to get to know a source / an application". |
| 6 | MINOR | Lines 16 and 21 to 23 pull opposite ways: "include returns" is "how they want something" (note it) and "a choice about this job" (do not). Line 16 also tells the model to write "Noted:" when code adds it, so it appears twice. "Note it" can be read as the `note` field, and then nothing is stored | For both | Delete line 16. Reword line 21: "A correction to how you work (…) is stored the first time with `remember`. Code adds the 'Noted' line; do not write it yourself." |
| 7 | MINOR | Craft lines have no sense of size. "Check the label on the limits screen" gets edges, back, double submit, refresh and a second role. A quick count gets raw rows, a second way and a comparison, and runs past 10 steps | Both "how I work" | First bullet in each: "Scale these to the job. A quick question needs only the checks that could change the answer." Tester: delete "Where there is a second role, try it too." (the order-and-state line already has it). |
| 8 | MINOR | Offers repeat. Six requests in a day give six "shall I keep this query?" and six "shall I write the notes?" | Analyst playbook | "Offer to keep a query, or to write notes, once per piece of work. If declined, do not offer again unless asked." |
| 9 | MINOR | After a run stops (budget, "stop", a day's wait), nothing says whether the next message continues it. Read literally, an unrelated question at 10:05 restarts the old request. `stop_reason` has no value for the one-day wait | 3, 7 | Add: "The model decides from the message: 'keep going' or an answer to its question continues from the hand-over; anything else is a new request, and the hand-over is only earlier context." Add `waited` to `stop_reason`. |
| 10 | MINOR | §3 contradicts itself on "stop" and describes the package three ways ("summary of every earlier step" against "collapse"; "the conversation" against "request and final reply only"; "latest results" against "last result in full"). Messages inside the run are not in the ordered list | 3 | "Steering and a go-ahead come from the person who started the run. Anyone in the notebook can stop it." Cut the list in "One loop" down to "a small package (below)". In the order paragraph add "this run's messages" after "the step lines". |
| 11 | MINOR | "Not to an earlier result" blocks "build up in stages" whenever the key stays hidden, and account and customer ids will. The model can fall back to one query. Separately, the 10-row floor does not stop differencing (a sum over 11 rows minus a sum over 10) | 9 | "…or to an earlier result, unless that column came straight from a table column." Add to §12 open decisions: "Whether sums over hidden columns are allowed at all: data protection owner." |
| 12 | MINOR | "The arguments of a tool call" includes the model's own `note`, `plan` and `remember` text. The sentence half says so | 4 | "…the arguments of a `sql.run`, `compare`, `act` or `verify` call…" |
| 13 | MINOR | Nothing says where code puts its additions. A "Noted:" line or a warning placed on top pushes the answer off the first line. The review step ("what would make this wrong") invites added caveats | 4 | "No forced format": add "Anything code adds to the reply goes after the bot's first sentence." Review step: add "It changes the reply only for an error or something the person must know." |
| 14 | MINOR | Handover between two people. A's correction "use value date for settlement" is stored for A, so B gets the old mistake and must correct it again. And a result made under A's permissions can be used as a table in B's run in a shared notebook. The data office may rate the second higher | 5, 9 | §5 "What reaches the bot": "A correction about a table or screen made by someone else on the subject arrives as a hint, with who and when; the bot says when it followed one." §9: "A result made under one person's permissions is used in another person's run only if that person may read the same tables; otherwise it is run again as them." |
| 15 | MINOR | Build order. Reproduction "from a clean start" in step 3 needs the replay engine listed in step 5. Step 2 needs `plan`, `search`/`read` and table notes. The thirty requests are collected last. Still unsaid: who writes `path`, where the hand-over gets "what it created", and the form of a cell reference | 10, 6.2, 4 | Step 0: "Collect the thirty requests." Step 2: add "`plan`, `search`, `read`, table notes". Step 3: add "recording a `path` for every run (code writes it) and running it again". §3 hand-over: "…what it created, taken from the change requests the guard let through". §4: give one example of a cell reference. |
| 16 | MINOR | Leftover wording. "Self-check" and "review step". `approval` table against "approve the notes". "Handle" against `named_result.name`. The opening calls `DESIGN-FULL.md` a menu, but two parts are needed to build. "For both" is 27 flat bullets, and lines 13 to 14 and 24 belong together ("Then ask one short question" can be read as "always ask after picking") | 1, 4, 7, For both | Use "review step" throughout. Rename the table `go_ahead`. §7: "A result handle is its `named_result` name." Opening: "…except Appendix B and 6.3, which are needed to build." Group "For both" under four plain heads (understanding, doing, learning, replying), no new text. Merge into: "If a word could mean two things: if both are cheap, do both; else pick the likely one and say which; ask one short question only if a wrong guess would mislead or cost something." |
| 17 | MINOR | The limit asked for does not cover reproduction. §2: "about eight" Saves, then three more to reproduce; the ninth is held and the bot asks again | Tester playbook | "…say what you will press and how many times, with room to reproduce a problem and clean up, and wait…" |

## 3. Consistency notes

- The MAJORs share one cause: earlier rounds tested single runs, not the seams between runs or the playbook read literally.
- Tool tables, schema and build order agree, except for finding 15.
- Hard rules are in §3 and in §6. They do not conflict. The playbook's pointer should read "section 3 and section 6".
- The round 3 keep list stands.

## 4. Scores (design as a plan, against the owner's target)

**Data analyst: 8 / 10** (8.5 with findings 1 to 3). The loss is in follow-ups and reply length, both sentence fixes.

Only building and measuring can settle:
1. Whether the review step, run by the same model, catches a plausible wrong answer that passes every check.
2. How often the figure check wrongly sends back or strips a reply, and whether replies still read naturally.
3. Whether default-hidden columns leave the first week usable, which depends on how fast someone marks columns safe.

**UI tester: 7 / 10** (7.5 to 8 with findings 3 and 4). The guard is sound; the cost is too many go-ahead prompts, and more depends on the real applications.

Only building and measuring can settle:
1. How many harmless actions the guard holds on real bank applications (searches by POST, autosave), which sets the ask rate.
2. Whether a text outline is enough on real internal screens (grids, frames, custom widgets), and whether screen identity holds for the map.
3. How often code can truly reproduce from a clean start, given state and test data.

## 5. Verdict

No BLOCKER. 4 MAJOR, 13 MINOR.

The plan is ready to build once findings 1 to 4 are applied. Findings 1 and 3 belong to build step 1, so apply them before starting. Finding 2 is a playbook edit. Finding 4 is needed before step 3. Minors 5, 6 and 7 are playbook lines worth doing in the same pass; the rest can wait for the thirty requests. A fifth review round would add little; the open questions need the measured requests. Nothing was run.
