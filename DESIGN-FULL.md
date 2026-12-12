# Design: Data analyst and UI tester

> **This is the larger design, kept as a menu.** What to build first is in `DESIGN.md`. Add from this file only when real use shows the need (`DESIGN.md` section 11). Where the two differ, `DESIGN.md` wins.

A plan for two AI bots inside a bank's internal tool. Nothing described here is built. The written
recipes are in `RECIPES-FULL.md`. Table definitions are in Appendix A.

Sizes, limits and thresholds in this document are starting values. None has been measured.

---

## 1. What this is

### 1.1 The two roles

| Bot | The job | Works with |
|---|---|---|
| **Data analyst** | Works out what is really being asked, gets to know the data, answers with safe queries, compares, explains why a number moved, reconciles two sources, presents the result with its caveats, and keeps what was agreed so it is not redone | Read-only SQL (DuckDB is assumed) |
| **UI tester** | Learns an application, plans, designs cases with an expected result, runs them, checks, and reports what does not work | Playwright. It sees a page as a text outline, one line per element, each with a handle it can act on |

Each role is general. The analyst is not only a question-answering box and the tester is not only a
regression runner. Tracking a production issue over time, or re-running tests on a new build, are
uses of the same parts.

### 1.2 The target

Each bot should behave like a really good junior: able to take any task in the role, diligent,
with excellent notes, working under a person who decides.

A good junior lacks judgement and makes up for it. They restate the task, ask early, say when an
instruction looks wrong, compare with what is normal, write down what they tried, voice doubt, and
learn a correction once. Section 3 lists twenty such behaviours and how each is built.

### 1.3 The principle

A bot is a language model. On each step it sees only what is put in front of it, and it forgets
between steps. So no habit is left to the model's memory.

**Code remembers, computes and checks. The model decides and writes. A person confirms.**

- Code keeps the log, runs the searches, does all arithmetic, attaches checks to every result,
  refuses unsafe actions and builds the same small package of information for every step.
- The model reads that package, chooses the next step, writes SQL or picks the next click, and
  writes the explanation in its own marked words.
- A person decides what is correct, what is kept and what may be acted on.

### 1.4 What it is not

- Not autonomous. Work starts when a person asks, or on a schedule a person approved.
- Not a judge. It brings the right thing to the person who decides.
- Not a writer to bank systems. The analyst only reads. The tester acts only in environments on an
  allow-list, and dangerous actions need approval.
- Not two bots in one conversation. One notebook has one bot (2.5).
- Not a commitment to a long list of recipes. A good general recipe per bot plus the written ones
  come first; more are added only where the test set shows a need (section 8).

---

## 2. How a person works with it

### 2.1 The notebook

A **notebook** is one piece of work with one bot on one **subject**. A subject is a system the bot
works on: a data source for the analyst, a web application in one environment for the tester.

The notebook holds the conversation, the plan, the runs and what was attached. A **run** is the
bot's work on one request, from the request to a typed finish.

### 2.2 Start new or from existing

| Start | What happens |
|---|---|
| **New** | The subject's stores are empty or thin. The bot's first work is the onboarding recipe (`learn-a-source` or `learn-an-area`) |
| **From existing** | The person picks stored things to attach. The bot reads them and does not redo the work |

Example: an application was explored last week. A new tester notebook attaches its map. Asked to
"test the refund flow", the bot finds the route in the map and replays it. It explores only where
the map has no answer or a stored step no longer matches the page.

### 2.3 Attaching

More can be attached at any time. Anything attached is read-only in this notebook.

| Attachable kind | Owner bot | Can be narrowed to |
|---|---|---|
| `map` | Tester | One area, one screen, one route |
| `path`, `test_case`, `requirement`, `finding` | Tester | — |
| `dictionary` | Analyst | One table |
| `metric`, `kept_query`, `kept_answer`, `tracked_query` | Analyst | — |
| `expectation`, `note`, `file` | Either | — |

An attachment is **pinned** (frozen at one version) or **following** (always the latest). Every run
records the versions it read.

### 2.4 The review card

A bot writes drafts. A person turns drafts into kept things. To keep that from becoming a second
job, each run produces **at most one review card**, shown when the run finishes. It batches
everything from that run that needs a person:

- drafts to keep (queries, answers, test cases, findings, notes, lessons);
- things said in the conversation that the bot proposes to remember, each with the quoted message;
- proposed marks (columns safe to show, owners, importance, dangerous controls);
- outcomes that are "not yet confirmed" and results that were unexpected;
- questions that did not block the work.

Each item is one click: confirm, edit or discard. During a run the bot interrupts only for a
**blocking question**: one it cannot work past. The **review queue** is every open card item for
one person, across notebooks, ordered by importance. What ran, what was unexpected and what was
not done are on the card and in the queue; there is no separate daily summary.

### 2.5 One bot per notebook

The bots never talk to each other. They share work only through stored things attached as
read-only context. This keeps each bot's tools, rules and stores separate and easy to reason about.

Checking a screen against the data is the main case that crosses the line. It is bridged with one
assertion, `matches_query`:

1. In an analyst notebook, a person asks for the figure and keeps the query (a `kept_query`).
2. In the tester notebook, the person attaches that `kept_query`.
3. The tester checks a value on the page with `verify` and the assertion `matches_query`. Code runs
   the kept query through the stored-query runner, with the person's data permissions, and compares.
   No analyst run is started.

If no suitable `kept_query` exists, the tester does not guess. It writes a question note naming the
screen, the field and the value it saw. A person can attach that note to an analyst notebook.

### 2.6 When a different person opens the notebook

The notebook brief leads with the last hand-over (4.1). Code re-checks permissions for the new
person: results they may not read are not shown, and named results are re-run under their
permissions. Approvals given by the first person do not carry over.

---

## 3. Behaving like a good junior

Each behaviour is assigned to code, the model or a person. "Where" names the section that defines it.

| # | Behaviour | Mechanism | Who | Where |
|---|---|---|---|---|
| 1 | Restates the task | The first step of every recipe is a **purpose line**: what the request is for, and whether a different question would serve better. It is shown to the person. The analyst also fills a question frame | Model writes; code requires it | 4.2, 5.3 |
| 2 | Asks early | A blocking question (`clarify` or `ask`) when a frame slot is empty, two readings would change the result, or scope, role, sign-in, starting data or a critical expected result is missing. A **read-back** for an assumed slot on a critical subject | Model asks; code enforces the triggers | 4.9 |
| 3 | Pushes back | If the instruction conflicts with a confirmed metric, requirement, expectation or decision note, or names something deprecated, the bot shows both, asks which holds, and stores the answer | Code detects; model shows; person decides | 4.9 |
| 4 | Plans | `plan.set` before the work; the plan is visible to the person | Model plans; code stores | 4.3 |
| 5 | Checks own work | Checks attached to every query result; standing checks on every page step; warnings block an answer; tie-out against a control; a finding is reproduced before it is reported | Code | 5.3, 6.6, 6.8 |
| 6 | Keeps a tidy log | Every step is written by the run loop before the tool runs. The model is never asked to remember to log | Code | 4.1 |
| 7 | Remembers what was said | At the end of every run, code asks the model for decisions, definitions and corrections stated in the conversation, each with the quoted message. They go to the review card as draft notes. Conversation summaries are searchable | Code asks; model extracts; person confirms | 4.6 |
| 8 | Reuses earlier work | Searches run before the first step; "done before?" search; kept queries re-run without the model; stored paths replay without the model | Code | 4.5, 5.2, 6.2 |
| 9 | Flags surprises | Expectations and the last value of the same kept query or test are compared by code. Anything outside is listed as "unexpected". A jump with no event to explain it becomes a question | Code checks; model asks | 4.7 |
| 10 | Voices doubt | Every answer and report starts with a marked field: "What I am unsure about and would check with you" | Model | 4.10 |
| 11 | Says what was not done | "Not known" in every answer; "not tested", "not cleaned" and "not readable" in every report. Code refuses a finish without them | Code requires; model fills | 5.4, 6.9 |
| 12 | Knows who to ask | `owner` on subject, table and screen area. Questions and "who to ask" use it; the fallback is the notebook's person | Person sets; code routes | 4.7 |
| 13 | Estimates | When the plan is set, code shows expected steps and time from past runs of that recipe, or "no history" | Code | 4.3 |
| 14 | Reports progress | `plan.tick` after each plan item; the person sees the plan change | Model ticks; code shows | 4.3 |
| 15 | Recovers from own mistake | The `correct-a-kept-thing` recipe: list dependents, mark them "needs review", make the new version, re-run, write a correction note naming who received the old value | Code lists and re-runs; model explains; person confirms | 4.8 |
| 16 | Learns a correction once | A rejected answer, an edited draft or a reopened finding drafts a **lesson**. Confirmed lessons are fed to later runs on that subject and target | Code drafts and feeds; person confirms | 4.6 |
| 17 | Hands over | A hand-over is written on every stop: goal, plan state, age of each result, test data not cleaned, approvals that do not carry over | Code | 4.1 |
| 18 | Respects sensitive data | A column is masked until marked safe; queries run with the asker's permissions; exports are logged | Code | 4.11 |
| 19 | Stops before risk | Read-only connection and query check; environment allow-list; dangerous controls refused without approval | Code | 5.5, 6.5 |
| 20 | Improves over time | Working notes, lessons, expectations and the growing map and dictionary. The test set is re-run after every change and its trend is kept | Code measures; people review | 4.6, 8 |

**What this does not cover.** The bot will still miss what nobody marked, expected, noted or
corrected. It works only as well as people answer its questions and review its cards. The decision
budget (4.10) exists because that is the main risk.

---

## 4. Shared machinery

Both bots run on the same loop, the same stores and the same rules. Sections 5 and 6 add only what
is specific to a role.

### 4.1 The run loop

1. A request arrives and is queued. A small first model call picks a **recipe** (4.2). The person
   sees which one was picked and can change it.
2. Code builds the **step package** (4.2) and sends it to the model.
3. The model returns one tool call.
4. Code writes the step to `run_step` **before** the tool runs. The call passes through one
   **checkpoint** (4.12). The tool runs. The full result is stored; the model gets a short text and a handle.
5. Steps 2 to 4 repeat until the model calls `finish`, the recipe's `stop` limit is reached, or a
   person cancels.
6. Code checks the finish against its template (4.10), writes the hand-over, asks the model what
   was said that should be remembered (4.6), builds the review card (4.10) and updates the search index (4.5).

| Property | Rule |
|---|---|
| Restart | A killed worker resumes from the written steps |
| Cancel | A person can cancel at any step; the hand-over is still written |
| Stamp | Every run records the recipe version and the **model version** |
| Typed finish | A run ends with one finish type from the recipe's `finish` list |
| Step limit | At the limit the run ends as `partial` (analyst) or `report` with "not tested" filled (tester). The person can extend it |

**Hand-over.** Code writes a hand-over on **every** stop, whatever the reason. It holds: the goal,
the plan with the state of each item, each result with its age, test data not cleaned, and
approvals that do not carry over. It is stored on the run and leads the notebook brief next time.

### 4.2 The step package and recipes

**The step package** is the fixed layout the model receives on every step.

| Block | Content | Size (tokens, starting value) |
|---|---|---|
| Role and rules | Who it is and the rules of this section | 600 |
| Recipe | The steps of the current recipe | 300 |
| Notebook brief | Built by code each step: the last hand-over, subject, attachments with versions, open questions, what this notebook has kept | 400 |
| Working notes | The subject's working notes (4.6): newest first, plus those matching the request | 500 |
| Prepared matches | Top results of the searches code ran in advance | 1,200 |
| Conversation | The last few messages in full; earlier ones as a summary | 1,000 |
| Steps so far | The latest tool result and the model's last SQL or action in full; older steps as one line each with a handle | 2,000 |
| Tools | Only the tools the recipe allows | 1,000 |
| Plan and progress | The plan with ticks; cases, rows or screens done and left; variants tried | 300 |
| Flags | Lessons (at most five), overlapping events, failed expectations, check warnings, conflicts found | 400 |

About 8,000 tokens a step, whatever the size of the schema or the application. Anything larger
stays in a store and is opened by handle. The notebook brief and the working notes are what
replace memory: they are rebuilt from stored records, so a long session and a new notebook start
from the same facts. Whether this size is enough is a question for the test set (section 8).

**A recipe** is a short stored procedure for one kind of request. Recipes are data, not code. Every
recipe has six keys:

| Key | Meaning |
|---|---|
| `when` | The kind of request it fits; used by the first call that picks the recipe |
| `prepared` | The searches code runs before the first step; results fill "prepared matches" |
| `tools` | The recipe's own tools. The shared tools in 4.3 are added to every recipe |
| `steps` | The procedure. Step 1 is always the purpose line |
| `finish` | The finish types allowed |
| `stop` | The step limit and the decision budget (4.10) |

| Finish types | Analyst | Tester |
|---|---|---|
| The work is done | `answer` | `report` |
| A blocking question for the person | `clarify` | `ask` |
| The work cannot be done; says what is missing, the nearest thing that can be done, and who to ask | `cannot_answer` | `cannot_test` |
| Stopped part-way | `partial` | `blocked` (environment, sign-in, data or approval is missing) |

Rules for recipes:

- The **purpose line** (step 1) states in one line what the request is for and whether a different
  question would serve better. The person may ignore the suggestion.
- A run may switch recipe with `recipe.switch` as often as needed. Each switch is recorded with its reason.
- If no recipe fits, the general recipe is used. The general recipe is the main one to get right.
- "What else?" (up to three further checks, labelled as suggestions) ends analysis and exploration
  recipes only.
- A project may save its own version of a recipe. A changed recipe is used only after the test set
  has run on it (section 8). Who approves a change is an open decision (section 10).

### 4.3 Tools

**Shape rules**

| Rule | Why |
|---|---|
| About ten tools of its own per recipe, plus the shared set | Fewer choices, fewer wrong calls |
| One tool does the routine | `query.track` checks, runs and saves a draft in one call; `path.run_table` runs hundreds of rows in one call |
| Short result plus a handle | Every result has a first page, a total, a "cut off" flag and a handle to the rest. No tool returns more than 1,500 tokens to the model |
| An error says what to do next | "Column `val_dt` not found in `payments`. Columns: …" |
| Handles, not descriptions | The model names `tq:17` or `screen:42`; code resolves it |
| Three classes | Read; write a draft to our own store; act on another system. Only the tester has acting tools, and they are bound by 6.5 |

**Shared tools** (in every recipe)

| Tool | Parameters | Returns |
|---|---|---|
| `context.search` | query, kinds?, limit? | Up to `limit` lines: handle, kind, title, trust level, why it matched (4.5) |
| `context.read` | handle, part?, as_of? | The compact view of that thing, within the size limit. For a whole store (`dictionary:cards`, `map:payments-portal`) it returns the outline |
| `plan.set` | items[] | The stored plan, shown to the person, with expected steps and time from past runs of this recipe, or "no history" |
| `plan.tick` | item, state (done, dropped, blocked), note? | The updated plan and what is left |
| `note.add` | kind (fact, decision, question), text, target, tags?, quote?, owner?, options? | The handle of a draft note. A question goes to the owner of its target |
| `worknote.write` | text, tags?, replaces? | Written at once to the subject's working notes, with no confirmation (4.6) |
| `recipe.switch` | recipe, reason | The new recipe's steps and tools. The plan, results and conversation carry over |
| `finish` | type, parts | Accepted, or a refusal naming the part to fix (4.10) |

**Tools used by some recipes of both bots**

| Tool | Parameters | Returns |
|---|---|---|
| `mark.propose` | handles[], field, value, basis | One review-card item for the whole list. Fields: `safe`, `meaning`, `other_names`, `row_is`, `key_columns`, `purpose`, `owner`, `importance`, `dangerous`, `baseline_class`. Nothing changes until a person approves |
| `kept.dependents` | handle | Everything that used this kept thing, from `link`: by kind, with the people who received a value from it |
| `kept.revise` | handle, change, reason | A new draft version. The thing and its dependents are marked "needs review" |
| `kept.rerun_dependents` | handle | Re-runs, without the model, every dependent that can run. Old and new value for each |

### 4.4 Stores

| Kind | Examples | Stored as |
|---|---|---|
| Kept things | Metrics, kept queries, kept answers, tracked queries, requirements, test cases, findings, flows, notes, expectations | One row in `object`, one row per version in `object_version`, and the typed columns in the thing's own table |
| Scanned stores | The dictionary (tables, columns); the map (screens, states, elements, transitions) | The bot's own tables. Rows record when they were first and last seen. Marks set by people sit on the row |
| Work history | Runs, steps, plans, hand-overs, working notes | `run`, `run_step`, `working_note` |
| Large items | Query result rows, page outlines, screenshots, traces, uploaded files | Files, or DuckDB for result rows. A database row holds the path and a short summary |

- Each thing is stored once. Attachments, notes and findings point to it by handle and version.
- A version is never edited after it is written. A change is a new version.
- `link` records what each version was built from. "What depends on this" is one query.
- Two people on one subject may each hold a draft from the same parent. The second keep shows the
  difference and asks. A disagreement about a mark or an expectation becomes a question to the owner of its target.

**What every store gives a bot**

| Requirement | Meaning |
|---|---|
| Handles | Every part has a stable id: `screen:42`, `column:payments.amount`, `kq:12` |
| Outline | A compact text view of the whole store, under a fixed size. Over the size, it is grouped (by area, by table) |
| Read | One part in full by handle |
| Search | Parts found by words |
| Version | Reads can be "as of" a version |

The bot is never given a whole store. It gets the outline, then reads or searches by handle.

### 4.5 One index and retrieval

Every searchable thing, whichever table it lives in, also has one row in `search_entry`. Code
writes that row whenever the thing changes. It holds the handle, kind, title, the words to search,
the tables, columns or screens the thing mentions (`refs`), the trust level and the version. Run
summaries and working notes are indexed too, so "what we discussed last week" can be found.

Search is plain Postgres: full-text search, trigram match on titles for misspellings, array match
on `refs`. There is no separate search service. Two calls reach everything: `context.search` and
`context.read`.

**Ranking.** Fit comes before trust.

1. **Fit.** Exact handle or name, then `refs` overlap, then full-text rank, then trigram.
2. **Scope.** Attached to this notebook, then the same subject, then the project.
3. **Trust.** Confirmed, kept, draft, working (4.8).
4. **Recency.**

When a confirmed item and a better-fitting draft both appear, both are shown, each labelled: "closer
match, draft" and "looser match, confirmed". A kept answer or metric is reused only when its
population, period and grain fit the request; otherwise it is shown as "near".

Only current versions are searched unless `as_of` is given. Discarded entries are excluded in the
query itself, never by an instruction to the model.

**When retrieval happens**

| Moment | Who | What |
|---|---|---|
| Notebook opens | Code | Builds the notebook brief |
| Request arrives | Code | Runs the recipe's `prepared` searches with the request text |
| Always-on notes | Code | A note marked "always" for this subject is included |
| During the run | Model | Calls `context.search` or `context.read` |
| After anything is written | Code | Updates `search_entry` |

**"Done before?"** is this same search used on purpose. Words catch the same thing described
differently. `refs` catch the same subject under different wording. For lists of records, the
analyst can also run both queries and compare key values with `data.match`.

**Limit.** Word search misses a paraphrase that shares no words. Other names on columns and
metrics, the `refs` match, and recording a person's wording when a match is confirmed reduce this.
An embedding column on `search_entry` is the later fix if the test set still shows misses.

### 4.6 Notes, working notes and lessons

**Notes.** A note is a short statement attached to a target (a table, column, metric, query,
screen, path, requirement or result). There are three kinds, and tags.

| Kind | Meaning | Extra fields |
|---|---|---|
| `fact` | Something true about the target | — |
| `decision` | Something a person decided | Who decided, when, why |
| `question` | Something a person must answer | Owner, options, evidence handles, the answer, who answered |

| Tag | Used for | Extra fields | Fed to the model when |
|---|---|---|---|
| `event` | A release, migration, outage or late load | From, to, targets affected | The request's period or subject overlaps |
| `lesson` | A correction to apply in future | Target, review date, recipe (optional) | See "Lessons" below |
| `quirk` | An oddity of the data or the application | — | The target is read |
| `assumption` | Something taken as true without proof | — | The target is read |
| `plan` | A test plan or analysis plan worth keeping | — | On search |
| `correction` | A kept thing was replaced | Old and new version, who received the old value | The target or a dependent is read |

A note written with `note.add` is a draft until a person confirms it. Instructions that people
write for a subject are decision notes; one marked "always" is fed on every run.

**Working notes.** Each subject has one page of working notes per bot. The bot writes to it with
`worknote.write` **without confirmation**: what it tried, dead ends, where things are, preferences
it noticed in a person ("wants the query first"). Working notes are:

- marked low trust, below a draft, and shown to the model with that label;
- read at the start of every run and kept in the step package;
- editable and removable by people;
- never deleted on a timer. The bot tidies the page by replacing old entries with a merged one.

Working notes are the bot's own memory. Notes are what people have agreed. A working note is never
used as the source of an expected result or a tie-out.

**Remember what was said.** At the end of every run, code asks the model one fixed question: which
decisions, definitions and corrections were stated in this conversation? Each must carry the quoted
message. They go to the review card as draft notes for one-click confirm. Code also stores a short
summary of the run in `run.summary` and indexes it.

**Lessons.** A lesson is a note tagged `lesson`.

| Aspect | Rule |
|---|---|
| Scope | A subject and a target (a table, metric, screen, area or requirement). A recipe is optional |
| How one starts | Code drafts a lesson when an answer is rejected, a draft is edited before keeping, or a finding is reopened. The model or a person can also write one |
| Confirming | A lesson is fed only after a person confirms it on the review card |
| Choosing | At most five are shown per run: those whose target the request touches, by importance, then recency |
| Reporting | Every answer and report lists the lessons that were shown |
| Review | Each lesson has a review date. Past it, the lesson is raised to its owner and labelled "due for review" |
| Limit | A lesson cannot switch off a check. To stop a known issue being reported, a person sets an expectation or marks the finding as known on its target |

### 4.7 Importance, owners, expectations, events and questions

**Importance.** One mark, `importance` (critical or normal), on tables, columns, metrics, kept
queries, screens, areas, paths, requirements and test cases.

- It starts from usage: how often the thing is read or run. The most-used tenth in a subject start
  as critical (starting value).
- People override it, and an override is never changed by usage.
- Reports and findings are ordered by importance first, size second.
- On day one there is no usage. The onboarding recipes ask which tables or screens matter most.

**Owners.** `owner` is set on a subject, a table and a screen area, with an optional `deputy` on
the subject. A question, a "who to ask" line and an escalation go to the owner of the nearest
target: table or area first, then subject, then the notebook's person.

**Expectations.** An expectation says what is normal for a target: a range, an exact value, never
null, a maximum duration, a text, or two totals that must agree.

- Set by a person, taken from a requirement, or proposed from history and confirmed. A proposal
  from history shows the period it used and any events in that period.
- Code evaluates every matching expectation whenever its target is read or run. The model gets one
  line for each failure.
- Code also compares each result with the last value of the same kept query or test, even when no
  expectation is set.
- Each expectation has a review date, so "normal" does not go stale.

**Events.** Any event note overlapping the period or subject of a request is put in the Flags
block. When a number jumps or a screen changes and no event explains it, the bot asks.

**Questions.** A question that does not block the work is a question note: it goes to the owner
and sits on the review card. Its answer is stored as an expectation, a requirement or a decision
note, with who answered, so it is not asked twice.

### 4.8 Trust levels and correction

| Level | Meaning | Set by |
|---|---|---|
| `working` | The bot's own working notes | Bot, no review |
| `draft` | A proposal from a bot | Bot |
| `kept` | A person saved it for reuse | Any person with access |
| `confirmed` | The owner of its target says it is correct | Owner |

A `working` or `draft` item is never the source of an expected result, a tie-out or a baseline.
A kept thing re-runs without the model.

A kept thing also has a **health**: `ok` or `needs review`. It becomes "needs review" when a
source it reads has changed or a thing it was built from has been replaced.

**Correcting a kept thing.** The recipe `correct-a-kept-thing` exists for both bots.

1. `kept.dependents` lists what used the thing: queries, answers, tracked points, tests, results,
   findings, exports, and the people who received a value.
2. `kept.revise` makes the new version as a draft and marks the thing and its dependents "needs review".
3. `kept.rerun_dependents` re-runs what can be re-run and shows old against new.
4. The finish carries a **correction note** naming who received the old value. A person confirms;
   only then does the new version go live.

For the tester, when the new version of an expected value or a baseline is confirmed, code marks every earlier pass
that read the old version "passed under a replaced expectation" and reopens findings that were
closed on those passes. For the analyst, an answer that tied out against a replaced control says so.

### 4.9 Asking, reading back and pushing back

Only these stop a run to wait for a person:

| Trigger | Bot | What is shown |
|---|---|---|
| A frame slot (5.3) is empty, or two readings would change the result | Analyst | The readings and what each would change |
| The first mark-safe proposal for a new source (4.11) | Analyst | The columns proposed, by table, for one approval. Without it the work goes on with counts only |
| **Read-back**: a frame slot is assumed and the subject, table or metric is critical | Analyst | One line: "So you want X, excluding Y?" The run waits |
| Scope, role, sign-in or starting data is missing; requirement wording is ambiguous; a critical case has no expected result | Tester | What is missing and the options |
| **Push-back**: the instruction conflicts with a confirmed metric, requirement, expectation or decision note, or names something deprecated | Both | Both statements side by side; "which holds?" The answer is stored as a decision note |
| Two sources of an expected result disagree | Both | Both sources |
| A dangerous action needs approval (6.5) | Tester | The list of dangerous elements for this run |

The purpose slot of the frame never causes a question by itself. The purpose line states the
assumed purpose and the work goes on.

Conflicts are found by code, not left to the model noticing:

- A table, column or screen with status `deprecated`, or a kept thing that has been discarded,
  that is named in the request or used in a query or path produces a blocking warning with its replacement.
- When the request names a measure and a confirmed metric has that name or another name for it,
  the metric is put in the Flags block as a conflict candidate.
- When the tester saves or runs a case whose expected result differs from a confirmed requirement
  or expectation on the same target, the save is refused with both shown.

### 4.10 Finish, doubt, review and the decision budget

**What every finish carries**

| Part | Written by | Rule |
|---|---|---|
| **What I am unsure about and would check with you** | Model | First, and marked as the bot's own words. May not be empty; "nothing I can name" is allowed and is counted in the test set |
| The body (5.4 or 6.9) | Model fills fields | Sections may not be empty |
| Explanation | Model | Free text, marked as the bot's own words |
| Checks done | Code | Built from what actually ran. The model cannot edit it |
| Source line | Code | How many inputs were confirmed, kept, draft or assumed, and which expectations were checked |
| Lessons shown | Code | The list from 4.6 |

**Numbers.** Model text never carries its own numbers. A figure in any model-written part is a
reference to a result field, such as `{r3.total}` or `{t12.failed}`. Code inserts and rounds the
value. Any other digit is refused, except dates and ids copied from the request. All arithmetic
(sums, differences, percent change, rates, percentiles, period boundaries, rounding, ranking) is
done by code or the database. If a finish is refused twice for a number, the analyst's run ends as
`partial`; the tester's ends as `report` with the refused part left out and named. Both carry a hand-over.

**Model text is always marked as the bot's own words and never carries its own numbers.** The
model may say that something looks odd and it cannot say why. That is what the unsure field is for.

**The decision budget.** A person's attention is the scarce resource.

- At most one review card per run, shown at the end.
- Only blocking questions (4.9) interrupt a run.
- Each recipe's `stop` key sets a budget of **decisions**: blocking questions plus card items.
  A batched item, such as one mark-safe proposal covering many columns, counts once.
- The test set measures decisions per task and supervisor minutes per task. A recipe that exceeds
  its budget fails the test set (section 8).

**Chase and escalate.** Nothing waits in silence and nothing is deleted in silence.

| Item | After 7 days unanswered | After 14 days |
|---|---|---|
| A question | Raised again to its owner | Goes to the subject's deputy |
| A draft on a card | Raised again to the card's person | Goes to the deputy, labelled "unreviewed" |

An unreviewed draft stays a draft, ranks low in search and is removed only when a person discards
it. Notification outside the tool (e-mail) is later; until then "raised" means returned to the top
of the queue.

### 4.11 Sensitive data

| Rule | Detail |
|---|---|
| Masked until marked safe | A column is masked until a person marks it safe. A masked column cannot be selected, filtered on or grouped by in the clear. `data.profile` on a masked column returns counts only: rows, null share, number of distinct values |
| No day-one stall | `learn-a-source` proposes the columns to mark safe, by table, as one item for one approval. The proposal is built from column names, types and counts, not from values |
| Permissions | A query runs with the data permissions of the person who asked. Kept answers and exports inherit them. A scheduled run uses the permissions of its named owner |
| Masking at the checkpoint | Masking is applied before any row reaches the model. Secrets are typed by code, by name, and removed from all evidence |
| Uploaded files | Masked the same way; they expire with the notebook |
| Exports | Logged in `export_log` with who, what and to whom. Masked columns are removed. Record-level output has a limit |
| Tester | The design assumes test environments hold synthetic data, recorded per application. Where that is not true, masking patterns are applied to outlines and screenshots before the model sees them. Which case applies is an open decision (section 10) |

Suppressing small groups in aggregates is later; its threshold is a policy setting. This section
is a minimum and has not been reviewed by anyone responsible for data policy.

### 4.12 The checkpoint

Every tool call passes through one place in code. It:

- checks the tool belongs to the current recipe;
- applies row, time and size limits and the step limit;
- applies masking (4.11) and the tester's safety rules (6.5);
- writes the step before the tool runs.

Limits, logging, masking and safety live here and are never copied into tools. The model cannot
override the checkpoint.

### 4.13 Retention

| Kind | Kept for |
|---|---|
| Kept and confirmed things, with every version | Until a person discards them |
| A kept answer and the steps and results behind it | Until a person discards it |
| Evidence behind any answer or report **shown to a person**: steps, queries, traces, screenshots | Kept. The length is an open policy decision (section 10) |
| Steps of runs never shown to a person (cancelled, failed before finish) | 90 days |
| Rows of a named result (`r1`) | While the notebook has open work. After that the rows may be dropped; the SQL stays and is re-run on resume (5.3) |
| Drafts and questions | Until a person decides; chased and escalated (4.10) |
| Working notes | Until a person removes them |
| Uploaded files | With the notebook |
| Notebooks | Until a person deletes them |

A notebook has **open work** while a run is unfinished, or a plan item, a review-card item or a
question is open.

---

## 5. Data analyst

### 5.1 Parts

| Part | What it does | Tools |
|---|---|---|
| Frame | Turns a request into measure, population, period, grain and purpose (5.3) | The frame is a field of the plan and of `finish` |
| Understand | Tables, columns, meanings, other names, what one row is, quirks | `context.search`, `context.read` |
| Profile | Describes a table or a column | `data.profile`, `data.stats` |
| Query | Writes, checks and runs read-only SQL. Each result gets a name and a later query can read it as a table | `sql.run`, `kept.run`, `file.load` |
| Analyse | Fixed templates the model fills in; the database does the arithmetic | `data.compare`, `data.breakdown`, `data.trend`, `data.match` |
| Present | A written answer in a fixed template, a chart description, an export file | `finish`, `result.export` |
| Keep | Saves a query or a measure definition for reuse. A person keeps a whole answer from the review card | `query.keep`, `metric.define` |
| Track | Runs a kept query on a schedule and keeps its values over time | `query.track` |

A request is handled as a loop, not a single pass: frame, plan, query, check, build on earlier
results, answer. The loop repeats until the frame is answered or the run stops. The person sees the
plan and its ticks while it runs.

### 5.2 Tools

| Tool | Parameters | Returns |
|---|---|---|
| `data.profile` | table, column? | Row count, null share, distinct values, minimum, maximum, most common values, date range. Counts only for a masked column |
| `data.stats` | source (a result or a column), measure, by? | Count, mean, median, percentiles, spread, histogram buckets. A rate comes with its numerator and denominator. Groups under the minimum count are flagged |
| `sql.run` | sql, name?, key?, check_only? | Runs the query check (5.5), then the query. Returns a named result (`r1`) with the summary in 5.3. `key` states which columns identify one row. `check_only` checks without returning rows |
| `kept.run` | handle (a `kept_query`, `tracked_query` or `metric`), params? | Runs a stored definition with no SQL written by the model. `params` set the period, and for a metric the dimensions and filters. Returns a named result |
| `data.compare` | measure, by (period, group or source), a, b | Value a, value b, difference, percent change, optional per-group rows |
| `data.breakdown` | measure, columns[], period? | For each column, the values contributing most to the total or to the change |
| `data.trend` | measure, unit, range | A series, with incomplete periods marked |
| `data.match` | a, b, key, compare[], tolerance?, normalise? | Only in a, only in b, differing: three counts and example rows. Keys are compared exactly unless `normalise` is given |
| `file.load` | file, sheet?, header_row? | A temporary read-only table, profiled on load, with unusable rows reported. Asks for sheet and header row when they are not obvious |
| `result.export` | result, format | A draft file with masked columns removed; the export is logged |
| `query.keep` | result, title, params? | A draft `kept_query` from the SQL behind a result. `params` name the parts that change on re-run, such as the period |
| `metric.define` | name, result or expression, description, other_names?, dimensions? | A draft `metric` |
| `query.track` | handle or result, kind (issue, measure, check), owner, schedule | A draft `tracked_query`: checked, run once and saved in one call. Given an existing `tracked_query`, it makes a new version, runs old and new on the same day and marks the history |

**`data.match` does not alter keys by default.** Account `00417` and account `417` are different
unless the caller opts in with `normalise` (trim, case, leading zeros). Any normalisation used is
reported in the result with the number of keys it changed.

### 5.3 The frame and the result rules

**The question frame** has five slots: measure, population, period, grain, purpose. Each slot
carries its source: stated by the person, taken from a metric, or assumed. Assumed slots are
printed under "assumptions". The bot asks when a slot is empty or two readings would change the
result, and reads back an assumed slot on a critical subject (4.9). Purpose may stay assumed.

**What every result carries.** Code builds it, not the model:

- a summary chosen by shape (single value, table, series);
- what one row is, and the number of duplicate keys in the result itself. The key comes from the
  `key` parameter, else from the grouping columns; with neither, the result carries the warning "grain not stated";
- row counts before and after each join, against the table's key;
- null share and date range;
- the last load time of each table read (freshness);
- failed expectations and the comparison with the last value of the same kept query;
- a truncation flag.

The model never pages through rows.

**Rules enforced by code**

| Rule | Meaning |
|---|---|
| Warnings block | An unresolved check warning stops `answer`. The model must fix the query or state, in the answer, why the warning does not apply. A person sees that statement beside the warning |
| Tie-out | A **control** covers a figure when a confirmed metric is named by the frame's measure, or a confirmed expectation targets the metric, kept query or table total used. Code then runs the control for the same period and filters and prints the difference. With no control, the answer says "not tied to any control" |
| Checks written by code | The "checks done" section lists what actually ran |
| Values by reference | The answer cites result fields (`{r3.total}`); code inserts the value (4.10) |
| Period shown as dates | "Last month" is resolved with the calendar and shown back as two dates and a time zone |
| Stored definitions first | When a metric or kept query fits the frame, `kept.run` is used and the answer says so |

**Named results.** A result name such as `r1` is registered as a temporary read-only table, so a
later query over it passes the query check. Named results stay available while the notebook has
open work (4.13). When a notebook is resumed after the rows have gone, code re-runs each result
from its stored SQL, under the permissions of the person resuming. If the data has changed, the
answer shows **"data as-of changed"** with the old and new load times.

### 5.4 The answer template

Every `answer` has these sections, in this order. Code refuses an empty one.

| # | Section | Written by |
|---|---|---|
| 1 | What I am unsure about and would check with you | Model, marked |
| 2 | The answer | Model, values by reference |
| 3 | How it was derived: tables, filters, metric or kept query used | Model, marked |
| 4 | Assumptions: every assumed frame slot | Code lists; model words |
| 5 | Checks done, and tie-out | Code |
| 6 | Data as-of and period: resolved dates, time zone, freshness | Code |
| 7 | What is not known | Model, marked |
| 8 | Source line and lessons shown | Code |

Optional parts: a chart description (type, axes, the result to draw). The screen draws the chart
from the result; the model supplies no values. The review card offers to keep the answer and its queries.

| Other finish | Must contain |
|---|---|
| `clarify` | The question, the options, and what each would change |
| `cannot_answer` | What is missing, the nearest thing that can be answered, and who to ask (from `owner`) |
| `partial` | What was established, with the same sections filled as far as they go, and the hand-over |

### 5.5 Safety: the query check

`sql.run` applies these checks in order, using sqlglot (Appendix B):

1. Parse. Exactly one statement. It may read earlier named results and loaded files as tables.
2. The root is a select or a set operation. No write, DDL, command, `SELECT INTO` or lock anywhere in the tree.
3. Every function is on an allow-list.
4. The query reads at least one table.
5. Every table is allowed for this subject and every column exists in the dictionary.
6. A table or column with status `deprecated` gives a blocking warning (4.9).
7. A join along a `join_path` row passes. Any other join is allowed with a warning, and the row
   count before and after is reported against the table's key.
8. Types: no sum over text, no date compared with text.
9. Masked columns are not selected, filtered on or grouped by in the clear.
10. The engine's `EXPLAIN` succeeds.

The query then runs on a connection opened read-only, with a time limit, wrapped as
`SELECT * FROM (<query>) LIMIT n+1` to detect truncation. The read-only connection is the real
guard: a write fails there even if the check were bypassed.

### 5.6 Stores

| Store | Table | Holds |
|---|---|---|
| Dictionary | `dict_table`, `dict_column`, `join_path` | Tables and columns: type, meaning, other names, sample values, "one row is…", key columns, safe mark, owner, importance, status |
| Calendar | `calendar` | Day, business day, month end, reporting period |
| Metrics | `metric` | The one home for a named measure. Kept and tracked queries point to it |
| Kept queries | `kept_query` | The question, the SQL, its parameters, versions. A kept query with its question is also the verified example searched before new SQL is written |
| Kept answers | `kept_answer` | The frame, the answer sections, and the SQL and data as-of of every result behind it |
| Tracked queries | `tracked_query`, `tracked_point` | Kind (issue, measure, check), schedule, versions, and points over time. A point may carry a breakdown or a result handle, not only one number. A tracked query of kind `measure` points to a metric |
| Named results | `named_result` | Name, SQL, summary, where the rows are, data as-of |
| Uploaded files | `uploaded_file` | The file, the sheet and header row used, the temporary table |

Notes, expectations and working notes are shared (4.6, 4.7).

### 5.7 Work list

| # | Work | Done when |
|---|---|---|
| D1 | Register a source; read-only connection; time and row limits | A write fails at the connection even if the check is bypassed |
| D2 | Schema scan into the dictionary, with grain, key columns, usage counts, and marks people fill in | The outline of a 200-table source fits the size limit |
| D3 | The query check (5.5) | Ten known-bad statements are refused; a query over `r1` is accepted; a deprecated table gives a blocking warning |
| D4 | `sql.run`: named results, summary by shape, grain, join and null checks, freshness; re-run on resume | A join that multiplies rows produces a warning line. A notebook resumed after its rows have gone shows "data as-of changed" |
| D5 | `data.profile`, `data.stats`, the minimum-count flag | A new column is described without the model writing SQL. A masked column returns counts only |
| D6 | Templates: `data.compare`, `data.breakdown`, `data.trend`, `data.match` | "Why did this move?" returns ranked contributors computed by a query. `00417` and `417` are not matched unless normalisation was asked for, and then it is reported |
| D7 | The frame and the answer template, enforced by code | An answer with an empty "assumptions" or "as-of" section is refused. A `cannot_answer` names what is missing, the nearest answerable thing and who to ask |
| D8 | Calendar table and period resolution | "Last month" is shown back as two dates |
| D9 | `file.load` | An uploaded file can be joined to a table in the same notebook |
| D10 | Chart description drawn by the screen; `result.export` | The model supplies no values for a chart. An export is logged and has no masked column |
| D11 | Keep: `query.keep`, `metric.define`, kept answers, `kept.run` | A kept answer can be reproduced a year later. A kept query re-runs for a new period with no SQL written by the model |
| D12 | Track: `query.track`, versions and points, scheduled runs, rule change | A rule changes without losing earlier points. One failing query does not stop the others |
| D13 | Tie-out against a control | A figure covered by a confirmed metric prints the difference. Any other says "not tied to any control" |
| D14 | Onboarding: `learn-a-source` and the mark-safe proposal | On day one, one approval marks the proposed columns safe, by table. The summary lists critical tables, owners and the ten questions that matter most |

---

## 6. UI tester

### 6.1 Parts

| Part | What it does | Tools and tables |
|---|---|---|
| Learn | Builds and reuses the map of the application | `context.read`, `map.route`, `map.diff`, `map.sweep`; the map tables |
| Plan | Scope, importance, roles, data, when to stop; the requirements to cover | `plan.set`, `requirement.add` |
| Design | Cases with an expected result written before the run, and where that expectation came from | `cases.generate`, `case.save` |
| Run | Acts and records; replays stored steps without the model; loops over a table of inputs; switches role mid-flow | `observe`, `act`, `replay`, `path.run_table`, `path.keep` |
| Check | Compares actual with expected; runs standing checks on every step | `verify`, `table.read`; standing checks (6.6) |
| Report | Findings with a lifecycle, results per run, coverage, hand-over | `finding.draft`, `finish` |
| Safety | Refuses the wrong environment and dangerous actions; records test data | The checkpoint (6.5) |

### 6.2 Tools

**Seeing and acting**

| Tool | Parameters | Returns |
|---|---|---|
| `observe` | scope? (a handle), find? (text) | The page outline: one line per element, each with a handle (`h1`, `h2`, …). Over the size limit the outline is cut to landmarks and the model narrows with `scope` or `find` |
| `act` | verb, handle?, value? | What changed: new screen or state, the differences in the outline, and any standing-check issues. Verbs on an element: `click`, `fill`, `select`, `check`, `upload`, `key`, `hover`. Verbs on the session: `open` (a route inside the allowed environment), `back`, `switch_role`, `capture` (store a page value under a name), `wait_until` (a condition and a timeout; reloads and checks at intervals) |
| `verify` | assertion, target?, expected? | Pass or fail with the actual value, computed by code and recorded on the path. Assertions are listed below |
| `table.read` | source (a table on the page or a downloaded file), column? | Row count, column names, a first page, and a handle. Reads across pages of a paged table |

- A handle from `observe` is valid only for that observation. After any `act`, old handles are refused.
- Every `act` writes a `path_step` and **settles**: it waits for any navigation or for the requests
  the action started, then for the outline to stop changing, within a time limit.
- A screen the outline cannot represent is marked "not readable" by code and listed under "not
  tested". Code decides this when the main region is a canvas, a frame it cannot read, or a list
  whose rows change as it scrolls.

**Assertions for `verify`** (a fixed list; all computed by code): `visible`, `hidden`, `text`,
`value`, `attribute`, `checked`, `count`, `url`, `page_contains`, `page_not_contains`,
`outline_matches` (against the baseline, 6.4), `request_made`, `download`, `sorted`,
`all_rows_match`, `total_equals`, `file_matches_page` (rows of a downloaded file against the page,
with sums done by code), `matches_query` (2.5). Any assertion may be `soft`: record and continue.

**The map**

| Tool | Parameters | Returns |
|---|---|---|
| `map.route` | from, to, role | The shortest stored route between two screens, ready to replay, or "no route known" |
| `map.diff` | build_a, build_b | Screens, elements and transitions added, removed or changed |
| `map.sweep` | app, roles[] | A walk of menus and links by code, with no model call and GET requests only. Returns screens never seen before, screens no longer reachable, and screens that changed |

The map outline and single screens are read with `context.read`; screens and elements are found
with `context.search`.

**Running stored work**

| Tool | Parameters | Returns |
|---|---|---|
| `replay` | targets (paths, test cases or a suite), build?, browser?, viewport? | Runs stored steps with no model call. One result per test (`t1`, `t2`, …): status, failure class (6.6), differences from the baseline, standing-check issues |
| `path.run_table` | path, rows | Runs every row with no model call: counts, the failing rows, and per row the expected message and the field it appears on. Results are stored per row, so an interrupted run resumes at the first row without a result |
| `path.keep` | path, name, params? | A draft **flow**: a named path other tests can call |

**Designing and recording**

| Tool | Parameters | Returns |
|---|---|---|
| `cases.generate` | fields (type, minimum, maximum, required, options), technique, constraints? | Boundary rows (at, just under, just over), class rows or pairwise combinations, as a table (6.7) |
| `requirement.add` | text, source, importance? | A draft `requirement` |
| `case.save` | path, purpose, expected, expected_source, assertions, requirement?, data?, suite?, setup?, cleanup? | A draft `test_case`. Refused, with both shown, if the expected result conflicts with a confirmed requirement or expectation |
| `finding.draft` | kind (defect, oddity, question), title, path, expected, expected_source, actual, duplicate_of? | Code searches for duplicates and replays the steps from a clean start (6.8). Returns the draft with its reproduce counts and any likely duplicates. Called again with `duplicate_of`, it turns the draft into a sighting on that finding |

Before `replay` or `path.run_table` starts, code lists the dangerous elements the run will touch
and asks for one approval (6.5).

### 6.3 The map and screen identity

The map holds screens, their states, elements with ranked locators, and transitions. A **screen**
is a page of the application. A **state** is a variant of it: a dialog, an open menu, an empty
list. An **area** groups screens under a URL prefix and carries the owner.

**Same screen.** Two pages are the same screen when both hold:

1. **Same URL template.** Numeric segments, UUIDs and long hex strings become `:id`. The query
   string is dropped except keys listed for that application. Applications can add their own id patterns.
2. **Outlines at least 90% alike** (starting value). The outline is prepared first: changing text
   is replaced by patterns and repeated list rows are collapsed to one. Likeness is the share of
   lines that match between the two prepared outlines.

**Changed.** A screen is "changed" when its likeness to the stored outline falls below the same
threshold, or an element a stored step expects is missing. The same definition is used on replay
and in failure classes (6.6). Role is recorded per element, so a screen is not copied per role.

**What the bot receives, three sizes**

The map outline, one line per screen, about 15 tokens each. Over the size limit it is grouped by area.

```
app: payments-portal  build: 2026.12.3  screens: 38  roles: maker, checker
screen:12 /payments       "Payments"        states: list, empty    -> screen:13 screen:14
screen:13 /payments/new   "New payment"     states: form, confirm  -> screen:12 screen:14
screen:14 /payments/:id   "Payment detail"  states: view, approve  -> screen:12
```

One screen, about 300 to 600 tokens:

```
screen:13 /payments/new "New payment" (seen build 2026.12.3, role maker)  area: payments  importance: critical
state form:
  element:131 textbox "Beneficiary"  required
  element:132 textbox "Amount"       required   baseline: fixed
  element:133 combobox "Currency"    options: EUR, USD, GBP
  element:134 button "Continue"      -> state confirm
state confirm:
  element:137 button "Submit"        -> screen:14   DANGEROUS (sends a non-GET request)
```

One route, about 20 tokens per step:

```
route screen:12 -> screen:14 as maker (4 steps, last passed 2026-12-09)
1 click element:121 button "New payment"      screen:12 -> screen:13
2 fill  element:131 textbox "Beneficiary"     {beneficiary}
3 fill  element:132 textbox "Amount"          {amount}
4 click element:134, click element:137        screen:13 -> screen:14   DANGEROUS
```

Stored elements (`element:134`) are not observation handles. On replay code finds each stored
element on the live page (6.6); in a live run the model acts on the handles `observe` returned.

**Routes** are found by a breadth-first search over `transition`, from the current or default
state of the first screen to any state of the second:

```sql
WITH RECURSIVE walk(state_id, steps, depth) AS (
  SELECT :from_state, ARRAY[]::int[], 0
  UNION ALL
  SELECT t.to_state, w.steps || t.id, w.depth + 1
  FROM walk w JOIN transition t ON t.from_state = w.state_id
  WHERE w.depth < 12 AND NOT t.id = ANY(w.steps)
)
SELECT steps FROM walk
WHERE state_id IN (SELECT id FROM state WHERE screen_id = :to_screen)
ORDER BY depth LIMIT 1;
```

**Map freshness.** Each screen and element stores the last build it was seen in. The build comes
from a place set per application (a version endpoint or a page element), or from the person.
Before regression, `map.sweep` walks menus and links, and the report lists "screens never seen
before" first. A new screen has no tests, so it is reported as not tested rather than hidden behind passing ones.

### 6.4 One test model, expected results and statuses

| Term | Meaning | Table |
|---|---|---|
| **Path** | What was done: steps, with the outcome after each | `path`, `path_step` |
| **Flow** | A named path other tests can call, with parameters | `path` with a name |
| **Test case** | A path plus purpose, requirement, data, expected result with its source, and assertions. It also names a set-up path, a clean-up path and a `suite` | `test_case` |
| **Test result** | One run of one test case on one build | `test_result` |

`suite` is a plain label on a test case (for example `smoke`). Regression selects by suite or importance.

**Where the expected result comes from**

| Source | Meaning | Status of a result |
|---|---|---|
| `requirement` | A rule or acceptance criterion says so | Pass or fail at once |
| `business` | A person stated it | Pass or fail at once |
| `baseline` | What a confirmed earlier run showed | Pass or fail at once |
| `guess` | The model's proposal | "Not yet confirmed"; never shown as pass |

Result statuses: `pass`, `fail`, `blocked`, `not_run`, `not_confirmed`.

**Approval of derived cases.** A case table whose expected values the model derived from a
requirement is shown to a person once before its first run. Only then is its source `requirement`.
The card shows the boundary rows first, since a misread boundary is the likely error.

**Baselines.** A baseline is the prepared outline of a confirmed run. Dates, ids and counters are
replaced by patterns, so they may change freely. **Amounts, rates and totals are not replaced by
patterns by default.** Each such field is classed once, with `mark.propose` and a person's approval:

| Class | Meaning | On a difference |
|---|---|---|
| `fixed` | Must equal the stored value | Reported |
| `computed` | Depends on the data; checked by an assertion such as `total_equals` or `matches_query` | The assertion decides |
| `free` | May vary | Not reported |

Until a field is classed it is treated as `fixed`, so a fee that changes from 1.50 to 15.00 is
reported, and the bot asks once which class applies.

### 6.5 Safety

**Environment.** The tester acts only on applications whose environment is on the allow-list. Any
other address is refused by the checkpoint.

**What is dangerous.** Danger is decided by behaviour first.

| Trigger | Rule |
|---|---|
| Behaviour | During exploration, any control whose activation sends a non-GET request is dangerous until a person clears it. Exploration here means any live run acting on a control whose behaviour the map has not yet recorded. Code holds the request back, does not send it, marks the control and reloads the page |
| Words | A control whose name or role suggests delete, submit, approve, send, pay, cancel, confirm, save, release or post is dangerous until cleared |
| No name | An icon-only button with no accessible name is dangerous until cleared |

Sign-in runs through a stored sign-in flow and is exempt. A person clears a control on the map
once (for example a search form that posts); the clearing records who and when.

**Approval.**

- Before a replay, a table run or a test, code lists every dangerous element the run will touch
  and asks for **one approval for that run**. The approval is stored with the run: who, which elements, when.
- In a live run, `act` on a dangerous element is refused until it is on an approved list. The bot
  gathers what it needs and asks once (`ask`).
- A **scheduled run** needs a **standing approval per test**, given by a named person, with an
  expiry date. When it has expired the test's dangerous steps do not run and the result is `blocked`.
- Approvals do not carry over to another person (2.6).

**Test data.** Each test case names a set-up path and a clean-up path. Code records what every run
created (`test_data`), runs the clean-up at the end, and every report and hand-over lists what was
"not cleaned". An exploratory run has no case; what it created is recorded the same way. A
clean-up that itself needs a dangerous action is part of the run's approval list.

### 6.6 Standing checks, finding elements and failure classes

**Standing checks on every step** (code): console errors, failed network requests, step duration,
a screenshot kept as evidence, plain layout facts (overlap, clipped text, sideways scroll), and an
accessibility scan (axe-core) on each new screen state. The model receives only the top issues with counts.

**Finding a stored element on replay.** Tried in order; the first that matches exactly one element wins:

1. Stored locators by score (test id, role and name, label, text, CSS id).
2. A stable hash over role, name, static attributes and landmark path.
3. The accessible name within the same landmark.

Levels 1 and 2 pass silently. Level 3 passes the step for this run and puts a locator change on
the review card, showing old and new. If all three fail, the step fails with class
`element_not_found`. The remedy for now is to record the path again as a draft. Search is skipped
when the page returned a server error or crashed.

**Failure class.** Code decides the class of every failed step, in this order, before any model is
asked. Recipes read the class; they do not choose it.

| Class | Decided by | What follows |
|---|---|---|
| `environment` | Server error, crash, or the sign-in page shown | Retry once; result `blocked` |
| `data_missing` | The set-up path failed or a named value could not be resolved | Result `blocked` |
| `element_not_found` | Element not found by levels 1 to 3; screen not changed | Result `fail`; path to be re-recorded |
| `screen_changed` | The screen is "changed" (6.3) | The bot re-observes that screen and proposes a map update |
| `flaky` | Passes on retry | Counted on the result |
| `assertion` | Element found, value differs from expected | Reported as a possible defect with the trace |

The model writes the explanation from the trace.

### 6.7 Case generation

`cases.generate` produces rows by code. The model supplies the field rules and any case that needs
knowledge of the business.

- **Techniques:** boundary values, equivalence classes, pairwise combinations.
- **Constraints:** a list of rules of the form "when field A is X, field B is required / not
  allowed / limited to …". Rows that break a constraint are generated as negative cases with the expected message.
- **Variant templates,** usable on any recorded path: empty, too long, wrong format, special
  characters; zero, negative, at the limit, just under, just over; each required field left out;
  each toggle state; each dropdown option; back mid-way, repeat submit, refresh, second tab,
  session timeout, wrong role.

The Plan and progress block lists the variants already tried.

### 6.8 Findings

A finding is a defect, an oddity or a question. It holds steps, expected with its source, actual,
severity, status, build found, build fixed and evidence. Severity is left for a person.

**Reproduce before reporting.** `finding.draft` replays the steps three times from a clean start: a
fresh browser context, the role's sign-in state, and the case's set-up path. Attempts and
successes are stored on the finding.

| Reproduced | Filed as |
|---|---|
| Every time | Defect |
| Some times | Defect, labelled intermittent, with the counts |
| Never | Oddity |

A finding marked fixed is replayed on the next build. A reopened finding drafts a lesson (4.6).

### 6.9 The report template

Every `report` has these sections, in this order. Code refuses an empty one; "none" must be stated.

| # | Section | Written by |
|---|---|---|
| 1 | What I am unsure about and would check with you | Model, marked |
| 2 | Screens never seen before (after a sweep) | Code |
| 3 | Results by requirement, then by area: pass, fail, blocked, not run, not yet confirmed | Code counts; model words |
| 4 | Findings, new and retested, ordered by importance | Model, values by reference |
| 5 | Unexpected: standing-check issues and failed expectations | Code |
| 6 | Not tested, including screens not readable and screens not reached | Code lists; model adds reasons |
| 7 | Test data not cleaned; dangerous actions approved and carried out | Code |
| 8 | Build, environment, roles, browser and viewport; passes under a replaced expectation | Code |
| 9 | Source line and lessons shown | Code |

| Other finish | Must contain |
|---|---|
| `ask` | The question, the options, and what each would change; or the list of dangerous elements to approve |
| `blocked` | What is missing (environment, sign-in, data, approval), what was done before the block, and the hand-over |
| `cannot_test` | What cannot be tested and why, the nearest thing that can be tested, and who to ask |

### 6.10 Stores

| Store | Table | Holds |
|---|---|---|
| Map | `app`, `area`, `screen`, `state`, `element`, `element_locator`, `element_role`, `transition` | Screens, states, elements with ranked locators, transitions; owner, importance, dangerous and baseline marks |
| Paths and flows | `path`, `path_step` | Steps with the outcome after each |
| Requirements | `requirement` | Text, source, importance |
| Test cases | `test_case` | The model in 6.4 |
| Results | `test_result` | One row per test run, and per row of a table run: build, role, browser, viewport, status, failure class, duration |
| Findings | `finding` | 6.8 |
| Test data | `test_data` | What each run created and whether it was cleaned |
| Sign-in states | `auth_state` | One saved session per role, with an expiry; a sign-in flow refreshes it |
| Approvals | `approval` | Per-run and standing approvals of dangerous elements |

Notes, expectations and working notes are shared (4.6, 4.7).

### 6.11 Work list

| # | Work | Done when |
|---|---|---|
| U1 | Browser session: `observe`, `act`, settle, dialogs | A click on a stale handle is refused, not guessed |
| U2 | Safety: allow-list; danger by behaviour, words and missing name; one approval per run; test data record | In exploration, a control that would send a non-GET request sends nothing without approval. A button named "Release" is never pressed unapproved |
| U3 | Sign-in per role; `switch_role`; `capture` | A maker-then-checker flow runs as one test |
| U4 | Map writer with screen identity (6.3) | Visiting the same page twice creates one screen |
| U5 | Map reading: outline, screen, `map.route`, `map.diff` | "How do I reach X as role Y" is answered without opening a browser |
| U6 | Path recording with outcomes; `path.keep` | A finished session can be listed step by step |
| U7 | `requirement.add`, `case.save`, expected result with its source, approval of derived cases | A case from a requirement passes or fails on its first run. A guessed expectation shows "not yet confirmed" |
| U8 | `cases.generate` with constraints, and the variant templates | Boundary and pairwise rows are produced by code |
| U9 | `replay` without the model; `path.run_table`, resumable; browser and viewport parameters | 200 rows run with zero model calls. An interrupted table run resumes at the first row without a result |
| U10 | `verify` and its assertions; baselines with field classes; `matches_query` | A changed label is reported; a changed date is not; a fee that changes from 1.50 to 15.00 is |
| U11 | Standing checks on every step; `table.read` | A console error on a passing step appears in the report |
| U12 | `finding.draft`: duplicate search, reproduce, lifecycle, retest of fixed findings | A finding marked fixed is replayed on the next build |
| U13 | Result history; failure class decided by code (6.6) | "How did this behave in the last five builds" is one query. Every failed step has a class with no model call |
| U14 | Coverage and the report template: by requirement first, by map second | Every report lists what was not tested |
| U15 | `map.sweep` before regression | A screen added behind a new menu entry is reported first, as never seen before |
| U16 | Replaced expectations (4.8) | When an expected value is replaced, earlier passes are marked and a finding closed on them is reopened |
| U17 | Scheduled runs with a standing approval | A scheduled test whose approval has expired does not run its dangerous steps and is reported `blocked` |
| U18 | Onboarding: `learn-an-area` | The day-one report lists screens found, dangerous controls and the ten questions that matter most |

---

## 7. Shared work list, build order, and what is later

### 7.1 Shared work list

| # | Work | Done when |
|---|---|---|
| S1 | Notebook and attachments; start new or from existing (2) | A run lists the versions it read |
| S2 | Run loop: queue, step written before the tool runs, cancel, step limit, typed finish, model version stamp (4.1) | A killed worker resumes from its written steps. Every run row has a model version |
| S3 | Checkpoint and tool result shape (4.3, 4.12) | No tool returns more than the size limit. A tool outside the recipe is refused |
| S4 | Kept things: `object`, `object_version`, `link`; trust levels and health (4.4, 4.8) | "What depends on this" is one query |
| S5 | The index, the two calls and the ranking (4.5) | Both bots' stores answer through the same two calls. A closer draft and a looser confirmed item are both shown |
| S6 | Recipes as data; the step package; recipe pick and `recipe.switch` (4.2) | Adding a kind of request needs no code. A switch is recorded with its reason |
| S7 | `plan.set`, `plan.tick`, the visible plan, the estimate (4.3) | The person sees the plan tick. A recipe with past runs shows expected steps and time; one without shows "no history" |
| S8 | Notes with kinds and tags; events; questions with owners (4.6, 4.7) | A decision shows who made it, when and why. A question about a week with a migration shows the event |
| S9 | Working notes and `worknote.write` (4.6) | A dead end written in one notebook is in front of the model in the next run on that subject, with no confirmation |
| S10 | Finish templates: unsure field, values by reference, checks and source line by code (4.10) | A finish with a digit that is not a reference is refused. A finish without the unsure field is refused |
| S11 | Review card and queue; decision counting; chase and escalate (2.4, 4.10) | No run produces more than one card. An unanswered question reaches the deputy. Nothing is removed without a person |
| S12 | Remember what was said; run summaries indexed (4.6) | A definition agreed in conversation appears as a draft note with its quote, and is found from a new notebook |
| S13 | Lessons: automatic drafts, choice of five, review date, list in the report (4.6) | A rejected answer drafts a lesson. A correction made on Monday changes Tuesday's run. The report lists the lessons shown |
| S14 | Importance from usage with overrides; owners and deputy (4.7) | A small count on a critical table appears above a large count on a normal one. A question goes to the table's owner |
| S15 | Expectations and last-value comparison, evaluated by code (4.7) | A total outside its range appears under "unexpected" without the model noticing it |
| S16 | Blocking triggers: read-back and push-back (4.9) | An instruction that names a deprecated table stops before any query runs. An assumed slot on a critical subject is read back |
| S17 | Hand-over on every stop; re-check for a different person (4.1, 2.6) | A different person opening a stopped notebook sees the hand-over first. Results they may not read are not shown |
| S18 | `correct-a-kept-thing`: `kept.dependents`, `kept.revise`, `kept.rerun_dependents` (4.8) | Correcting a kept query marks every dependent and names who received the old value |
| S19 | Sensitive data: masking at the checkpoint, `mark.propose`, export log (4.11) | No masked value reaches the model. An export is logged |
| S20 | Secrets by name | No secret value appears in a step or a log |
| S21 | Scheduler (reuse the target repository's if it has one) | A job runs at a set time, under its owner's permissions, and records the outcome |
| S22 | Retention (4.13) | The evidence behind an answer shown to a person still exists after the 90-day clean-up of other steps |
| S23 | Test set and the three-way comparison (8) | A change to a recipe shows its effect on outcome, time, cost and supervisor effort before it is used |

### 7.2 Build order

1. **Skeleton and measurement.** S1 to S6, S10, S19, S20, and S23 with the first requests collected.
2. **One thing end to end, per bot.** D1, D3, D4, D7; U1 to U3; S7, S9, S11, S17.
3. **Know the subject.** D2, D5, D8, D14; U4 to U6, U18; S8, S14.
4. **The general work.** D6, D9, D10; U7 to U11; S12, S13, S16.
5. **Remember and repeat.** D11 to D13; U12 to U17; S15, S18, S21, S22.

The general recipe of each bot and the two onboarding recipes are built and tested before any
other specific recipe. A specific recipe is added when the test set shows the general recipe
handles that kind of request badly.

### 7.3 Later

None of these is built in the steps above, and nothing in sections 4 to 6 depends on them.

- Repair of a broken step by the model, as a proposal.
- Golden-image comparison of screenshots.
- A vision model checking screenshots of new or changed screens.
- Sampling of kept things for a periodic re-check by a person.
- Matching a word in a request to a stored column value.
- Comparing result sets against gold SQL as a benchmark.
- Unusual-value detection on any series; a cohort template.
- A cost estimate before a query runs, and sampling of large tables.
- Suppression of small groups in aggregates.
- Shortest reproduction of a finding.
- Quarantine of flaky tests; mocking of network requests; one-time codes by e-mail or SMS.
- Export of a test case as Playwright code.
- Handling a surprise (a banner, an unexpected dialog) during replay.
- E-mail and other notification outside the tool.
- An embedding column on the search index.

---

## 8. Evaluation

The only way to know whether a bot is a good junior, and to tune any number in this document, is
to run agreed work through it and measure.

**The test set.** For each written recipe, ten real requests, each with the outcome a person
agreed on. At least two of the ten are hard cases: a slightly wrong instruction, missing data, or
a request that should end as `cannot_answer` or `cannot_test`.

**When it runs.** After any change to a recipe, a rule, a block size or the model version.

**Three runners.** Each request is run three ways and compared:

| Runner | What it is |
|---|---|
| The bot | The recipe and step package of this design |
| A loose agent | The same tools and the same checkpoint, a large context, no recipe and no fixed package |
| A person | An analyst or tester doing the same request by hand |

**What is recorded for each run**

| Measure | Meaning |
|---|---|
| Outcome | Whether the result matched the agreed outcome |
| Time | Wall-clock time to the finish, and time per step |
| Cost | Tokens and money |
| Decisions | Blocking questions plus review-card items |
| Supervisor minutes | Time a person spent answering, reading and reviewing |
| Unsure field | Whether it named the real weak point, said "nothing I can name", or missed |
| Steps | Steps used against the recipe's limit |

**Rules.**

- A recipe that exceeds its decision budget, or its supervisor-minute target, fails, even when its
  outcomes match.
- Supervisor-minute and time targets are set from the first measured run. None is set now.
- If the loose agent matches the bot's outcomes with no more supervisor effort, the package and
  recipes are loosened. The checkpoint, values by reference and the safety rules stay either way.
- The trend is kept: per month, lessons shown, misses repeated after a lesson, and test-set results.

---

## 9. How it compares with other products

The closed products (Genie, Cortex Analyst, Momentic, Datadog) are known from their public
documentation only; their internals are not known. For the open-source ones (WrenAI core, sqlglot,
Playwright) the source was read, not run. The last column is this design, not theirs.

### 9.1 Data analyst

| # | Feature | Databricks Genie | Snowflake Cortex Analyst | WrenAI | This design |
|---|---|---|---|---|---|
| 1 | Curated set of tables | Up to 50 tables or views per space | Tables listed in the model | Models | A subject lists allowed tables; enforced by the query check (5.5) |
| 2 | Column meanings and other names | Descriptions, synonyms, hidden columns | `description`, `synonyms` | Column properties | `dict_column`: meaning, other names |
| 3 | Declared joins | Left, right, condition, type | `relationships` | `relationships` with join type | `join_path`; other joins allowed with a warning and a row-count check |
| 4 | Named measures, filters, dimensions | SQL expressions of three kinds | `metrics`, `filters`, `dimensions`, `facts` | Cubes: measures, dimensions | `metric`, run with `kept.run` |
| 5 | Instructions | General instructions, up to 100 | `custom_instructions`, split by stage | Instructions with scope | Decision notes with a target; fed always or found by search |
| 6 | Verified question and SQL pairs | Example SQL queries | `verified_queries` with who and when | `store_query`, `recall_queries` | `kept_query` with its question; searched before SQL is written; the answer says when one was used |
| 7 | Matching a word to a stored value | Up to 120 columns, 1,024 values each | `sample_values`, search service | — | Later |
| 8 | Answer or suggest, never guess | Suggested questions | Returns SQL or suggestions, never both | — | Finish types; `cannot_answer` gives the nearest answerable thing |
| 9 | Says how it got there | `thoughts`, query description | Text block with interpretation | — | "How it was derived", and the unsure field |
| 10 | Visible progress | Status: fetching, filtering, asking, executing | Streaming | — | The plan and its ticks |
| 11 | Read-only, limits | Runs on a warehouse | Caller runs the SQL | Read-only check; 1,000 rows, cap 10,000 | Query check and read-only connection (5.5) |
| 12 | Check without running | — | — | `dry_run` | `sql.run` with `check_only` |
| 13 | Feedback | Yes / Fix it / Request review | Positive or negative with message | — | Reject or edit on the review card; this drafts a lesson |
| 14 | Benchmark of gold questions | Up to 500, automatic rating | — | — | The test set (8); result-set comparison with gold SQL is later |
| 15 | Masked and filtered data | Masked columns excluded from sampling | — | Row and column access rules | Masked until marked safe; asker's permissions (4.11) |
| 16 | Charts | Yes | No | No | Chart description drawn by the screen; the model supplies no values |

In this design and not in the three: tracked queries, analysis templates, kept answers, working
notes, and correction of a kept thing with its dependents.

### 9.2 UI tester

| # | Feature | Momentic | Datadog Synthetics | Playwright | This design |
|---|---|---|---|---|---|
| 1 | Steps in plain language | `click: Checkout`, `assert: …` in YAML | Recorded steps | Code | `path_step` rows; a readable text form is generated from them |
| 2 | Recording by doing | AI `act` | Browser recorder | Codegen recorder | Every `act` writes a `path_step` |
| 3 | Several ways to find one element | Position, look, text, nearby structure | Set of locators, each unique | One best selector, scored | `element_locator` rows by score, plus a stable hash |
| 4 | No AI on a passing replay | Step cache per step, saved on pass, 14-day expiry | — | — | `replay` runs stored steps with no model call |
| 5 | Heal for this run | Re-find from the description | Recompute broken locators after a passing run | Healer edits the test | Three levels by code (6.6); repair by the model is later |
| 6 | Permanent fix | Pull request with the edit | Silent update | Edit | A locator change on the review card, old and new shown |
| 7 | Recover from surprises | Temporary steps, at most 3 per run | — | — | In a live run the model handles it and the steps are logged; in replay, later |
| 8 | Reusable blocks | Modules with parameters | Subtests, two levels | Fixtures | A flow called by other tests, with parameters |
| 9 | Sign-in reuse | Saved cookies and storage per role with a lifetime | Cookies, headers, certificates | `storageState` | `auth_state` per role, refreshed by a sign-in flow |
| 10 | One-time codes | Email, SMS, TOTP | Email, TOTP | — | TOTP from a named secret; e-mail and SMS later |
| 11 | Variables and secrets | Environment values | Variables, secret flag | Secrets by name | Named values, substituted at run time and hidden in output |
| 12 | Assertions | Text, element, attribute, style, AI assert, soft variants | Content, attribute, presence, URL, file, request count | Snapshot match, `expect` | The fixed list for `verify` (6.2), each optionally soft |
| 13 | Visual check | Golden image diff; AI visual assert | Screenshots per step | `toHaveScreenshot` | A screenshot per step as evidence and layout facts by code; golden image and vision are later |
| 14 | Network | Mock, record, request steps | HTTP step, request assertions | `route`, HAR | Failed requests as a standing check; `request_made`; mocking later |
| 15 | Failure classification | Bug, flake and other classes; routes to heal, warn, fail | Retry rules | Trace | Six classes decided by code (6.6) |
| 16 | Quarantine | Flaky tests run without blocking | — | `fixme` | Flaky results are counted; quarantine is later |
| 17 | Evidence | Run viewer with cache hit or miss | Screenshot per step, HAR | Trace zip | Playwright trace per run; each step records which locator matched |
| 18 | Schedule | Command line, sharding | Schedules, locations, alerts | Test runner | The scheduler, with a standing approval for dangerous steps |
| 19 | Map of the application reused across sessions | — | — | — | Section 6.3. None of the three has this |

In this design and not in the three: expected results with a stated source, requirements and
coverage by requirement, case generation by code, danger decided by behaviour, and the map sweep.

---

## 10. Open decisions and what is not verified

### 10.1 Open decisions

| # | Decision | Who should decide |
|---|---|---|
| 1 | How long the evidence behind an answer or report shown to a person is kept | Whoever is responsible for records policy |
| 2 | Tester: whether every test environment holds only synthetic data, or masking patterns must be applied to outlines and screenshots | Data policy and the owners of the test environments |
| 3 | Who may mark a column safe, approve dangerous actions and give a standing approval | Owner |
| 4 | Whose permissions a scheduled run uses. This document says its named owner's | Data policy |
| 5 | Who approves a change to a recipe | Owner |
| 6 | Whether DuckDB is the engine, and which copy is the source of truth when the same data is in a bank database and in DuckDB | The planner in the target repository |
| 7 | Whether holding back non-GET requests during exploration (6.5) is acceptable for the applications under test | Owners of those applications |
| 8 | The thresholds: 90% outline likeness, the most-used tenth as critical, 7 and 14 days for chasing, the decision budgets, the block sizes | Set from the test set |
| 9 | Time and supervisor-minute targets. None is set | Set from the first measured run |
| 10 | The record-level export limit and the small-group threshold | Data policy |

### 10.2 What is not verified

- **Nothing is built or run.** Every "done when" is a test to write, not a result.
- **Reviews were by AI agents.** No working analyst or tester has reviewed the roles, the recipes
  or the behaviours in section 3.
- **Sizes and thresholds are unmeasured starting values.** This includes the step package and its
  blocks, step limits, outline sizes and token counts in the examples.
- **Review scores.** The latest review, by AI agents, scored the earlier version of this design 7
  out of 10 for the Data analyst and 6.5 out of 10 for the UI tester. That was **before this
  rewrite**. This version has not been re-scored. Those reviews found contradictions and gaps in
  the earlier version; this document was written to remove them, and that has not been checked independently.
- **Closed products** are described from public documentation. Open-source code was read, not run.
- **The screen identity rules** (URL template, outline likeness) and the holding back of non-GET
  requests have not been tried on a real application.
- **No cost or latency estimate exists.** Whether the bots are fast and cheap enough to be useful
  is unknown until the test set runs.
- **Sensitive-data rules** (4.11) have not been reviewed by anyone responsible for data policy.
- **The supervisor's load** is the main risk. The decision budget is a design answer to it and is unproven.

---

## Appendix A. Table definitions

A starting point for columns, in SQL-style shorthand. Names may change to fit the target
repository (Appendix C). Every table also carries `project_id`, which refers to the target's own
project table; it is shown only where it matters. Columns ending in `_ref` point to a file or to
result rows held outside the database.

### A.1 Shared

```sql
subject(id, project_id, bot,                 -- analyst | tester
        kind,                                -- dataset | web_application
        name, environment, owner, deputy, created_at)

notebook(id, project_id, bot, subject_id, title, created_by, created_at)

notebook_attachment(id, notebook_id,
        kind,            -- map | path | test_case | requirement | finding | dictionary | metric |
                         -- kept_query | kept_answer | tracked_query | expectation | note | file
        target_handle, part_handle,
        mode,            -- pinned | following
        pinned_version, added_by, added_at, removed_by, removed_at)

-- Every kept thing: one object row, one row per version.
object(id, project_id, subject_id,
       type,             -- metric | kept_query | kept_answer | tracked_query | requirement |
                         -- test_case | finding | flow | note | expectation
       owner, live_version,
       health,           -- ok | needs_review
       importance,       -- critical | normal
       importance_source,-- usage | person
       usage_count, review_date)

object_version(object_id, version, parent_version,
       state,            -- draft | kept | confirmed | discarded
       fingerprint, created_by_run, recipe_version,
       decided_by, decided_at, created_at)          -- never edited after writing

link(from_object, from_version, to_handle,
     to_version,         -- null = follows the live version
     part,               -- column, element or file section used
     type,               -- reads | built_from | tied_out_against | expected_from | calls
     to_fingerprint)     -- a change makes the link suspect

run(id, notebook_id, bot, recipe, recipe_version, model_version,
    trigger,             -- person | schedule
    asked_by, runs_as,
    status,              -- queued | running | waiting | finished | stopped
    finish_type,         -- answer | clarify | cannot_answer | partial |
                         -- report | ask | blocked | cannot_test
    purpose_line, frame jsonb,
    plan jsonb,          -- items with state: open | done | dropped | blocked
    handover jsonb,      -- goal, plan state, result ages, test data not cleaned, approvals not carried over
    finish_parts jsonb, summary,
    versions_read jsonb, lessons_shown jsonb, recipe_switches jsonb,
    steps, tokens, decisions, supervisor_seconds,
    shown_to_person boolean,                         -- true = evidence is retained (4.13)
    started_at, ended_at)

run_step(run_id, n,
    kind,                -- model | tool
    tool, arguments jsonb, result_summary, result_ref, tokens, duration_ms, error,
    created_at)          -- append-only; written before the tool runs

recipe(name, bot, version,
       body,             -- the six keys: when, prepared, tools, steps, finish, stop
       state,            -- draft | live | retired
       changed_by, changed_at)

note(object_id, version, subject_id,
     kind,               -- fact | decision | question
     tags text[],        -- event | lesson | quirk | assumption | plan | correction
     target_handle, text,
     quote,              -- the message it came from, if any
     always boolean,     -- fed on every run of the subject
     decided_by, decided_at, reason,                 -- decision
     owner, options jsonb, evidence text[], answer, answered_by, answered_at,   -- question
     valid_from, valid_to, affected text[],          -- event
     recipe, review_date,                            -- lesson
     old_version, new_version, recipients text[])    -- correction

working_note(id, subject_id, bot, text, tags text[],
     about_person,       -- set for a preference noticed in one person
     run_id, written_at, replaced_by, edited_by, edited_at)

expectation(object_id, version,
     target_handle,      -- a metric, kept query, column, table total, screen, element or path
     kind,               -- range | equals | never_null | max_duration | matches_total | text
     rule jsonb,         -- {"min": 900, "max": 1100} or {"total_of": "kq:12"}
     source,             -- person | history | requirement
     history_period, set_by, set_at, review_date)

review_item(id, run_id, person,
     kind,               -- keep_draft | confirm_note | confirm_lesson | mark | question |
                         -- unconfirmed_outcome | unexpected | locator_change | correction
     target_handle, payload jsonb,
     state,              -- open | confirmed | edited | discarded
     decided_by, decided_at, raised_at, raised_count, escalated_to)

search_entry(handle,     -- 'screen:42', 'tq:17', 'column:payments.val_dt', 'note:301', 'run:988'
     kind,               -- table | column | metric | kept_query | kept_answer | tracked_query | file |
                         -- screen | element | path | requirement | test_case | finding |
                         -- expectation | note | working_note | run
     bot, project_id, subject_id,
     title, body, refs text[],
     trust,              -- working | draft | kept | confirmed
     version, updated_at,
     tsv)                -- full-text index over title and body

file(id, project_id, subject_id, name, file_ref, summary, added_by, added_at)

export_log(id, run_id, result_handle, format, row_count, exported_by, sent_to, exported_at)

schedule(id, target_handle, cron, owner, runs_as,
     state,              -- on | off
     last_run_id)        -- or the target repository's own scheduler

test_set_case(id, recipe, request, agreed_outcome, hard_case boolean, agreed_by, agreed_at)

test_set_result(id, case_id,
     runner,             -- bot | loose_agent | person
     recipe_version, model_version, outcome_matched boolean,
     unsure_field,       -- named_weak_point | nothing_named | missed
     steps, tokens, cost, seconds, decisions, supervisor_seconds, run_at)
```

### A.2 Data analyst

```sql
source(id, subject_id, name, engine, connection_ref, row_limit, time_limit_s)

dict_table(id, source_id, name, description,
     row_is,             -- "one row is one settled payment"
     key_columns text[], row_count, owner,
     importance, importance_source, usage_count,
     status,             -- documented | undocumented | deprecated
     replaced_by, last_loaded_at, scanned_at, schema_hash)

dict_column(table_id, name, data_type, meaning, other_names text[], unit, timezone,
     sample_values jsonb,                            -- only when safe
     safe boolean default false, safe_set_by, safe_set_at,
     importance,
     status,             -- documented | undocumented | deprecated
     replaced_by, profiled_at)

join_path(id, left_table, right_table, column_pairs jsonb,
     relationship,       -- one_to_one | many_to_one | one_to_many | many_to_many
     measured_left_unique, measured_right_unique, verified_at)

calendar(day, is_business_day, is_month_end, reporting_period)

metric(object_id, version, name, description, other_names text[],
     kind,               -- simple | ratio | derived | cumulative
     base_table, expr, filters jsonb, time_column, default_grain,
     allowed_dimensions text[], numerator_metric, denominator_metric)

kept_query(object_id, version, title, question, sql, dialect,
     params jsonb,       -- named parts that change on re-run, such as the period
     metric_object, tables_read text[])

kept_answer(object_id, version, run_id, frame jsonb, sections jsonb,
     results jsonb)      -- per result: name, sql, data_as_of, rows_ref

tracked_query(object_id, version, kept_query_object,
     kind,               -- issue | measure | check
     metric_object, schedule_id, owner)

tracked_point(tracked_object, version, at, value, dims jsonb, result_ref,
     status)             -- ok | failed | unexpected

named_result(id, notebook_id, run_id, name,          -- r1, r2, ...
     sql, key_columns text[], summary jsonb, warnings jsonb,
     tables_read text[], data_as_of, truncated boolean,
     rows_ref,           -- null once the rows have been dropped
     run_as, created_at)

uploaded_file(id, notebook_id, file_ref, sheet, header_row, table_name,
     unusable_rows, loaded_by, loaded_at)
```

### A.3 UI tester

```sql
app(id, subject_id, name, base_url, environment,
    allowed boolean,     -- on the environment allow-list
    synthetic_data boolean,
    build_source,        -- where the build number is read
    id_patterns jsonb,   -- extra id patterns for the URL template
    url_query_keys text[])                           -- query-string keys kept in the URL template

area(id, app_id, name, url_prefix, owner, importance, importance_source)

screen(id, app_id, area_id, url_template, title, purpose,
     outline_ref,        -- the prepared outline: patterns for changing text, repeated rows collapsed
     readable boolean, importance, importance_source, usage_count,
     status,             -- live | deprecated
     first_seen_build, last_seen_build)

state(id, screen_id,
     open_kind, open_name,                           -- dialog | tab | wizard_step | menu | none
     data_kind,                                      -- empty | filled | error
     baseline_ref, baseline_version, baseline_confirmed_by)

element(id, state_id, role, name, label, placeholder, test_id, text,
     landmark_path,      -- "main > region 'Refund' > heading 'Amount'"
     static_attributes jsonb, stable_hash,
     dangerous boolean,  -- true until cleared, when a trigger in 6.5 applies
     dangerous_reason,   -- non_get | word | no_name | person
     cleared_by, cleared_at,
     baseline_class,     -- fixed | computed | free | null = not yet classed
     status,             -- live | gone
     last_seen_build)

element_locator(element_id,
     kind,               -- testid | role_name | label | placeholder | text | css_id | css | xpath
     selector, score, hits, misses, last_ok_run)

element_role(element_id, signin_role)                -- who sees it

transition(id, from_state, element_id, verb, to_state, condition,
     sends_non_get boolean, times_seen)              -- one action may have several rows

path(id, app_id, run_id, signin_role, build, started_at,
     name, params jsonb,                             -- set when kept as a flow
     flow_object)                                    -- the object row of a kept flow

path_step(path_id, n, verb, element_id, transition_id,
     value_ref,          -- a named value or secret, never the value itself
     assertion jsonb, soft boolean, locator_used, settled_by,
     outcome, outline_ref, screenshot_ref, issues jsonb)

requirement(object_id, version, text, source, owner)

test_case(object_id, version, requirement_object, path_id, purpose, data jsonb,
     expected jsonb,
     expected_source,    -- requirement | business | baseline | guess
     assertions jsonb, setup_path, cleanup_path, suite)

test_result(id, test_case_object, test_case_version, run_id, name,   -- t1, t2, ...
     row_n,              -- set for a row of a table run
     build, signin_role, browser, viewport,
     status,             -- pass | fail | blocked | not_run | not_confirmed
     failure_class,      -- environment | data_missing | element_not_found | screen_changed |
                         -- flaky | assertion
     replaced_expectation boolean,                   -- passed under an expectation since replaced
     attempts, duration_ms, trace_ref, at)

finding(object_id, version,
     kind,               -- defect | oddity | question
     title, path_id, expected, expected_source, actual, severity,
     status,             -- draft | open | known | fixed | closed | reopened
     intermittent boolean, reproduce_attempts, reproduce_successes,
     build_found, build_fixed, evidence text[], sightings jsonb)

test_data(id, run_id, app_id, what, created_at_step, cleaned boolean, cleaned_at)

auth_state(app_id, signin_role, storage_ref, captured_at, expires_at)

approval(id, approved_by, approved_at, elements int[],
     run_id,             -- set for a one-run approval
     test_case_object,   -- set for a standing approval
     expires_at)
```

Importance, owner and health of a kept thing (a requirement, a test case, a metric) are on its
`object` row. Importance of scanned things (tables, columns, areas, screens) is on their own rows.

---

## Appendix B. The read-only check

The first checks of 5.5, with sqlglot. It is an allow-list; a deny-list leaks.

```python
stmts = sqlglot.parse(sql, dialect=d)
assert len(stmts) == 1
s = stmts[0]
assert isinstance(s, (exp.Select, exp.Union, exp.Intersect, exp.Except))
assert not any(isinstance(n, (exp.DML, exp.DDL, exp.Command, exp.Into, exp.Lock)) for n in s.walk())
for f in s.find_all(exp.Func):
    assert not isinstance(f, exp.Anonymous) and f.key in ALLOWED_FUNCTIONS   # about 90 names
assert list(s.find_all(exp.Table))                                           # must read a table
q = qualify(s, schema=dictionary_schema, dialect=d,
            on_qualify=check_table_allowed)   # raises OptimizeError on an unknown column
```

`dictionary_schema` includes the named results and loaded files of the notebook, so a query over
`r1` qualifies. Type checks use sqlglot's `annotate_types`. The snippet has not been run.

---

## Appendix C. Fitting this to the target repository

For the agent planning the work in the other repository. That repository is an old fork with its
own additions (DuckDB data processing, custom agents). **The job there is a plan, not a build.**

### C.1 Take stock first

Write down, with files, tables and routes, what the target has for each of these. This is part 1
of the plan file (C.6).

- **Its DuckDB data processing:** what it loads, where data lives, how queries are written and
  run, what it stores of results, what limits and checks it has.
- **Its custom agents:** how an agent is defined, what loop runs it, how tools are registered and
  called, what is logged, how context is given, what it may write, how a person approves anything.
- **Its existing way of attaching context** to an agent or chat: files, notes, knowledge, instructions.
- A workflow engine or scheduler; a stream of events to the browser; a Playwright service; model
  provider code; projects and data connections.
- Anything that already does UI testing or answers questions about data.

### C.2 Give every existing piece a verdict

| Verdict | Meaning | What happens |
|---|---|---|
| **Adopted** | The target's own work does this job and stays; the design changes to use it | Kept as the one implementation; extended where the design needs more |
| **Merged** | Both have something the other lacks | One implementation taking from both; leftovers deleted |
| **Converted** | Its logic is still wanted in a new shape | Rewritten into the new part; the old home deleted in the same step |
| **Replaced** | The design does the same job a better way | Deleted in the step that delivers the replacement; needs a stated reason |
| **Unrelated** | Nothing here touches it | Left alone, listed for the person to confirm |

Adopted and Merged are the expected verdicts for the DuckDB processing, the custom agents and any
existing context feature.

### C.3 What may change and what must hold

| May change freely to fit the target | Must hold whatever is chosen |
|---|---|
| Names of tools, tables, calls and modules | Every rule in section 4 and the safety rules in 5.5 and 6.5 |
| Which engine runs a query; where results are stored | Each bot has a fixed toolkit and its own stored knowledge that grows |
| Whether the loop is new or the target's agent runtime | A run survives a restart and can be cancelled |
| Table shapes, as long as versions, drafts and links exist | Trust levels are kept apart, and only current entries are read |
| The order of work | One bot per notebook; the bots share only stored things |

**Custom agents.** Do not build a second agent runtime. Check the target's against this list and
extend it where it falls short:

- records each step before the tool runs and can rebuild a run from that record;
- enforces a step limit and supports cancel;
- passes every tool call through one checkpoint;
- returns bounded results with handles;
- ends with a typed finish and a hand-over;
- writes only drafts, and acts on another system only under 6.5;
- carries earlier results forward within a notebook.

Then decide how the two bots relate to the agents already there: a bot becomes one of the target's
agents with a fixed toolkit, or an existing agent becomes a recipe inside a bot. If users can
define agents freely, say whether that stays and how such agents are held to section 4.

**DuckDB.** Suggestions from people who have not seen the target's code:

- It is likely the engine behind `sql.run` and `kept.run`. The check in 5.5 and Appendix B still applies.
- Uploaded tabular files load into it. Named results, and the tools that compare and match them,
  can live in it.
- Column profiling, freshness checks and expectations proposed from history are analytical queries it runs well.
- It does not supply meaning. Metrics, the dictionary, join paths and kept queries are still
  needed, wherever they are stored.
- Decide which copy is the source of truth when the same data is in a bank database and in DuckDB,
  and how an answer states its data date.

### C.4 Keep it simple; keep the architecture clean

- Prefer what the target already has over something new that does the same job.
- No abstraction for a case that does not exist yet. Two bots need two modules with the same
  shape, not a plug-in system.
- No new service, queue or store where an existing one will do.
- If two designs are equally good, take the one with fewer parts.
- If a part would cost far more than it is worth, or cannot be done well in the target, do not
  force it. Record it under Decisions with what is planned instead.
- One direction of dependency: the screen calls the API; the API calls the loop and the stores;
  the loop calls a bot; tools are reached only through the checkpoint.
- One module per bot, each with the same four things: its tools, its stores, its runner for kept
  work, its change check. A bot never imports the other. One reads the other's work only as
  attached context; `matches_query` calls the stored-query runner through the API, not the analyst bot.
- The model sits behind one interface. Each tool is one small function with typed input and
  bounded typed output. Limits, logging and masking live in the checkpoint, never copied into tools.
- Storage access in one layer per store. No SQL written inline in routes or tools.
- Follow the target's conventions for naming, layout, errors and tests.
- Every module added has tests for its behaviour.

### C.5 Removing old code

A Converted or Replaced piece is removed completely in the same step as its replacement: source,
routes, tables, tests, configuration, documentation. Tables are dropped with a migration. Existing
rows are not carried over unless the person asks; raise this as a question. After each step the
application builds and starts, no reference to a removed name remains, and the tests of untouched
parts still pass.

### C.6 The plan file

`CONVERSION-PLAN.md`, at the root of the target repository:

1. **What the target has.** From C.1.
2. **Verdicts.** One row per existing piece: where it is, verdict, what it becomes, the step that removes it.
3. **Fit.** For the DuckDB processing, the custom agents and any context feature: what is kept,
   what the design gives up or gains, what is deleted.
4. **Module layout** and the direction of dependency, stated once.
5. **The work, in slices you define.** Per slice: tables added and dropped; modules; tools; calls;
   what the existing screen must show; what is deleted; which "done when" tests in sections 5.7,
   6.11 and 7.1 prove it.
6. **Removal list.**
7. **Decisions** made where this design is silent or was not followed.
8. **Questions for the person.**

Stop after writing it. The agent there plans; it does not build.
