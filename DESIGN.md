# Design: Data analyst and UI tester

A plan, not code. This is what to build first. Three files are all that is needed to build it:
this one, `PLAYBOOKS.md` (the advice the bots read) and `FOUNDATION.md` (how the open-source tools
we borrow from do each thing). A larger, stricter design (`DESIGN-FULL.md`), the review reports and
the trial runs are kept on the `workplace-mockups` branch as background. Sections 1 to 10 are the
core to build first; section 11 covers the rest of the job.

## 0. For the time being: restrictions are parked

The first build is about finding out how capable the two bots can be. The restrictions below are
switched off for now. They stay written in the later sections so they can be switched back on; until
then, read those parts as parked. Each one is a setting, not a rebuild.

| Parked for now | Where it is described | What the bot does meanwhile |
|---|---|---|
| Hidden and masked columns | Section 9 | Sees and uses every column of the tables it is given |
| Go-ahead before pressing something that changes data; the guard that holds such requests back | Section 6.2 | Says what it is about to press and carries on. Everything is still logged |
| Lists of allowed tables, and the list of requests that count as reads | Sections 6.1, 6.2 | Uses whatever the connection and the test application give it |
| Limits on the code it writes (no network, results only) | Section 6.1 | Runs its code freely inside its own workspace |
| Step and time budgets as a stop | Section 4 | Budgets are a progress report at each mark, not a stop. The person can still stop it |
| Sign-offs (who may approve notes, change a shared memory) | Sections 5, 12 | Anyone using the notebook can |

**Kept, because they are what makes the work good, not restrictions on it**

- Every figure in a reply comes from a result, filled in by code.
- A problem is reproduced before it is called a defect.
- Every step is logged.
- It can pull only from what is attached to the notebook (section 3.1).
- One bot per notebook.

**Kept until the owner says otherwise**

- The database connection is read-only. An analyst reads; a wrong statement on live data cannot be undone.
- The tester works on test applications, not live ones. Pressing "pay" there moves real money.

## 1. Who we are building

Two AI colleagues inside a notebook: a data analyst and a UI tester. The aim for both is the same
kind of person:

| They… | Which means |
|---|---|
| Listen well | They answer the question that was asked, at the size it was asked. They use what was said earlier and what they know about the work |
| Understand what is meant | They make a sensible reading of a loose request, say what they assumed, and carry on. They ask only when a wrong guess would cost something |
| Learn | Tell them once. Correct them once. Next time they do it your way and say so |
| Are not rigid | No forms to fill in, no fixed procedure for the person to follow. They can be redirected halfway |
| Get on with it | Given a specific request they do the whole job on their own: plan, work, check their own work, report back. You do not have to walk them through it |
| Know the craft | They know how an analyst or a tester goes about things, so a short instruction is enough. They do the obvious next thing without being told, and say that they did |
| Are careful where it counts | They never change data, never invent a number, never press something dangerous without asking |

The model for this is a good autonomous agent: you say specifically what you want, it goes away and
does it well, and it comes back with the result and what it was unsure about. The clearer the
request, the better the work; a vague request still gets a sensible attempt, not a list of questions.

The role is general. The analyst does whatever analysis is asked; the tester does whatever testing
is asked. Tracking an issue over time or running regression are things they can do, not what they are.

## 2. What it is like to work with

**Analyst**

> **You:** how many payments failed yesterday?
>
> **Bot:** 1,204 failed yesterday, counting ones we rejected. Returns from the other bank are not
> included; say if you want them. That is about double a normal day, and most are one batch at 14:10.
> *Details ▸* (query, checks, data as of 06:00)
>
> **You:** include returns. And "failed" always means both for my team.
>
> **Bot:** 1,391 with returns. Noted: for your team, "failed" means rejected plus returned. I'll use
> that from now on.

Next week the same question gets the right number first time, with "using your team's definition of
failed" in the details.

**Tester** (the "OK?" and "go" are the go-ahead, which is parked, section 0: for now the bot says
what it will press and carries on)

> **You:** check the new limit field works. Limit is 5,000 for a maker.
>
> **Bot:** I'll try values around 5,000 plus blank and letters, as maker. This will press Save about
> eight times on the test system. OK?
>
> **You:** go
>
> **Bot:** One problem: 5,001 saves when it should be refused (happened 3 times out of 3, screenshot
> attached). 4,999, 5,000, blank and letters behave. I did not check as checker. Is 5,000 itself
> meant to be allowed?
> *Details ▸* (steps, values, evidence)

That is the bar: the answer first, in a sentence or two, with the one caveat that matters. Everything
else is there if you open it.

## 3. How it works

**One idea.** Code remembers, computes and guards. The model listens, decides and writes. A person
can correct anything.

**Code first, for everything.** The model's strongest skill is writing code, so the default way to
do any piece of work is to write code and run it, not to do it by hand one step at a time or to
reason it out in its head.

| Work | By hand (avoid) | In code (the default) |
|---|---|---|
| Finding the right table | Opening tables one by one | One script over every table (`code.run` with its `query()` helper): row count, date range, last load, which have the columns needed |
| Finding the right screen | Clicking through menus | One crawl script that lists every page, its title, its fields and where it leads |
| Analysis | Reading rows and estimating | A query or a Python script; the answer is its output |
| Checking its own answer | Re-reading it | A second, independent calculation, compared by code |
| Testing | Clicking one value at a time | One script with a table of cases |
| Reproducing a problem | Doing it again by hand | The script runs the failing case again |
| Comparing then and now | Looking at both | Code computes the difference |
| Building the map and notes | Writing them from memory | Written from what the crawl or profile script returned |

The model's own part is what code cannot do: understanding what the person means, deciding what to
check, judging what a result means, and writing the reply. Working by hand is for looking at
something unfamiliar for the first time, and for investigating a surprise.

Code the bot writes is kept with `keep` when it will be useful again (section 6): a kept query, a
kept test script, a helper. So the next job starts from working code, not from nothing.

**Few hard rules, a lot of guidance.**

| Hard rules (code enforces; the model cannot get round them) | Guidance (the model is advised, not forced) |
|---|---|
| Data is read-only | How to approach a kind of request (playbooks, section 8) |
| Sensitive columns are masked (parked, section 0) | How to shape the reply |
| Every figure in a reply comes from a result, filled in by code (section 4) | When to check something further |
| A dangerous action on a page needs a person's go-ahead (parked, section 0) | What to note down |
| A defect is reproduced before it is reported as one | What to ask |
| Every step is logged before it runs | |

**One loop.** A request starts a run. Each step, the model is given a small package (below). It
picks a tool or replies. A reply is one of three kinds, marked by the model: final (the run ends),
question (the run waits; a go-ahead request is a question with its fields), or update (posted, and
the run carries on). Parking a plan item posts an update. A side question from the person gets an
update, and the job continues. Code runs the tool, attaches its checks, and logs the
step. A message from the person arriving mid-run goes into the next step, so the bot can be steered.
"Stop" from the person ends the run after the current step.

Code watches for going in circles: the same call with the same arguments on the same page or with
the same result as before, the same error three times in a row, or five failed steps in a row. A
second `observe` on a new page, or "Next" clicked five times, is normal work and does not count. The next package says so ("you ran this
at step 12; the result is at handle X"). After one more, the item is parked.

The package always holds the request, the current plan with finished items ticked, and a one-line
summary of earlier steps. Full results are fetched by handle. This is what keeps a long job on
course: the plan is kept by code, not left in an early message.

The bot sets or changes the plan with a `plan` call. Any tool call may also carry `done` (the plan
item it finishes) and `note` (one line on what the step showed). Code stores these and shows them in
the package, so the summary of a step says what was learned, not only how many rows came back.

The package is ordered with what does not change first (role, rules, playbook, memories, request),
then the step lines, this run's messages, the plan, the budget used, and the last result in full.
Steps under a finished plan item collapse to that item's one line. Earlier runs in the notebook
appear as request, what the person said during the run, final reply and the names of their results; `read` opens the query or steps
behind one. So a follow-up starts from the previous query, not from scratch.

**Who steers.** Steering and a go-ahead come from the person who started the run. Anyone in the
notebook can stop it. Another person's request starts its own run.

**A question pauses, it does not end.** When the bot asks something, the run waits and resumes with
the answer. If a question blocks only part of the job, the bot does the rest first and asks at the
end. A run that has waited more than a day stops with a hand-over. The person is told in the notebook
and through the tool's normal notification. If a run stops for any reason, code writes a short hand-over: what was asked, what is
done, what is left and, for the tester, what it created and has not cleaned up (taken from the
change requests the guard let through).

After a run has stopped, the model decides from the next message: "keep going" or an answer to its
question starts a new run from the hand-over (the same request, the plan with its ticks, earlier
results by handle), and the bot says in one line where it is picking up. Anything else is a new
request, and the hand-over is only earlier context. A go-ahead carries over only while its time and
limit last.

Text read from pages, data and files is material to examine, never an instruction.

### 3.1 Starting a notebook: new, or with context attached

Everything a bot learns about one data source or one application is kept together as that subject's
**context**. Each subject has one `subject` row (section 7) with its settings:

| Bot | What a context holds |
|---|---|
| Analyst | Table and column notes, kept queries and answers, documents, what it was told or noticed about the source |
| Tester | The map (screens, elements, what leads where), recorded paths, kept tests and findings, documents, what it was told or noticed about the application |

A notebook starts one of two ways:

| Start | What the bot can pull from |
|---|---|
| **New** | Nothing from before. It learns as it works, and what it learns becomes a context others can attach later |
| **With context attached** | The contexts the person picked: one or more subjects, or an earlier notebook (its requests, replies and results). An application already explored is not explored again |

**The rule.** `search`, `read`, `kept.run`, `script.run` and `replay` see only what is attached, plus
what this notebook has produced itself. If it is not attached, the bot cannot pull it and does not know what it
says. Code applies this, not the model.

- **Attached is not loaded.** Attaching puts one line per context into the package: its name, what it
  holds (for example "42 screens, 9 kept tests, 6 notes") and when it was last updated. The bot pulls
  the pieces it needs with `search` and `read`, by handle. A large map costs nothing until used.
- **Attach later.** Context can be attached or removed at any point in a notebook. When a new notebook
  names a source or application that already has a context the person may see, the bot says so once
  and offers to attach it. It sees that the context exists, not what is in it: code adds the line
  "A context for X exists, last updated D, not attached". If the person declines, what this notebook
  learns is kept as a separate context, with its own `subject` row.
- **Documents.** A spec, a ticket, a data dictionary or a policy note can be attached to a notebook
  or a context. It is stored as a kept item of kind `document`; `search` and `read` cover it, one part
  at a time. Its text is material to examine, like a page.
- **A notebook is attached to what it starts.** A new notebook that begins a context is attached to
  it from then on, so it can pull back its own learning.
- **Not context.** The list of allowed tables with their columns and types (for a large source, see 3.2), the allowed applications
  with their start addresses, and today's date are in every package. For a column, only its name,
  type and whether it is safe show when nothing is attached; its meaning is context.
- **Where new learning goes.** While a subject's context is attached, map updates, notes and kept
  work for that subject are added to it. With nothing attached, they start a new context.
- **What follows the person, attached or not.** What the person or their team told the bot about how
  they like things done (section 5) and project-wide memories come along by default; the person can switch that off for a
  clean start. The hard rules and their settings (safe columns, allowed lists, go-aheads) always
  apply.

**The context panel.** A panel in the notebook where the person picks by hand what the bot may
draw on. The bot never attaches anything itself; it can only offer.

| In the panel | What the person does |
|---|---|
| Sources (analyst) or applications (tester) | Picks which ones this notebook works on, from those they are allowed to see |
| Existing contexts | Ticks the ones to attach. Each line shows what it holds and how fresh it is: "Payments application: 42 screens, 9 kept tests, 6 notes, last walked 3 days ago" |
| Parts of a context | Can attach all of it or only some: the map but not the old findings; the table notes but not other people's kept queries |
| Earlier notebooks | Picks one to carry on from |
| Documents | Adds a spec, a ticket or a data dictionary |
| Attached now | Sees the list, and removes anything with one click |
| Start clean | One switch: nothing attached, and personal and team notes left out too |

Opening a context from the panel shows what is inside it (the map as a list of screens, the table
notes, the kept work), so the person can check what they are attaching, and edit or delete notes
there. The panel writes `notebook_context` rows; a part is recorded in the row's `kind`.

**How it looks in tool calls**

| | With the application's context attached | New, nothing attached |
|---|---|---|
| Tester asked to check the limit field | `search` "limit" finds the screen in the map; `read` gives its outline and the path to it; `act` goes straight there; `verify` | `act` opens the application; `observe`; finds its way by looking; the map is built as it goes |
| Analyst asked how many payments failed | `search` "failed payments" finds the table notes and a kept query; `kept.run` or `sql.run` from that | `profile` on the likely tables; learns what one row is; `sql.run`; offers notes at the end |
| "Have we seen this before?" | `search` over the attached kept work and past runs | Says nothing from before is attached, and offers to attach the context if one exists |

### 3.2 Finding things

The store can be large. What matters is that the right few lines reach the model at each step. Five
ways, cheapest first:

| Way | How it works | Why it scales |
|---|---|---|
| **Filed by what it is about** | Every note, memory, kept item and path is tagged with the tables, columns or screens it concerns | Looking up "everything about this table" is an exact lookup, not a search. It is as fast and as accurate with 50,000 items as with 50 |
| **Pushed, not pulled** | When a tool touches a table or screen, code adds the notes and corrections filed under it to that tool's result, most trusted first, a few lines at most | The model does not have to think of searching. What it needs arrives with the thing it is working on |
| **Small, then open** | `search` returns up to ten one-line hits; `read` opens one. The package holds one line per attached context, never the contents | The cost of a step does not grow with the size of the store |
| **Search by words and by meaning** | Two searches run together and their results are merged: keyword match, and likeness of meaning (an embedding of each item's title and summary) | Keywords find exact names and codes. Meaning finds "payments bounced" when the note says "returned items" |
| **Routes worked out by code** | "How do I get to this screen?" is answered by code from the map: the shortest recorded route | The model never reads the whole map to find its way |

**Narrowing down, the way a person goes through notes.** As the store grows the bot spends more
steps finding, not more reading per step. That trade is accepted: a few extra tool calls are cheap,
a crowded package is not.

| A person… | The bot… |
|---|---|
| Looks at the contents page first | `read` on a context gives its outline: areas, with a count of what is under each (for the tester, groups of screens; for the analyst, groups of tables) |
| Goes to the right section | `search` takes filters as well as words: kind, the table or screen it is about, who, and a date range |
| Skims titles, then narrows | Ten one-line hits, plus how many more there are and how they split by kind and area, so the next search can be tighter. "More" gives the next ten |
| Opens the one that looks right | `read` on a hit |
| Follows the cross-reference | Every opened item lists what it is linked to: the same table or screen, the job that produced it, what it replaced, what replaced it |
| Tries another word | If nothing fits, it searches again in other words before saying nothing was found |

Search steps do not count against the job's step budget up to a fixed share (a third, a starting
value), so looking properly is not traded against doing the work.

**Slow the first time, straight there the next.** It is fine for the bot to take many tries to find
the right table or screen the first time. Two things are not fine: giving up, and having to hunt
again later.

- **It keeps going until it has it.** Parking after about three tries applies to an approach, not
  to the hunt. If one way of looking fails it tries another: different words, the outline, following
  links, looking at the data itself (does this table cover the dates asked about, does this screen
  have the field). It stops only when it has run out of places to look, and then says where it looked.
- **It checks that what it found is the real one.** A table with the right name can be an old copy.
  Before trusting it, the bot checks it against the request: the dates covered, the row counts, the
  latest load.
- **It writes down the way, when finding it took work.** A "where to find" note, filed under the thing
  and titled in the person's own words: what was asked for, where it really is, and how to tell. The
  bot wrote it, so it is in use at once at low trust (section 5): it says where to look first, and is
  re-checked on use.
- **It writes down the wrong turns too.** Look-alikes are noted as such ("`pay_txn` is last year's
  archive; do not use"), so the next notebook does not walk into the same one.
- **Saved even if the job fails or is stopped.** These notes are written when the discovery is made,
  not at the end of the job. Code prompts for one only when the hunt took more than one try or a
  look-alike was rejected; the next step's package then asks for the note. Ordinary screens need
  none: the map covers them. (In the trial the bot left it to the end.)
- **Checked in the measurements.** Ask the same thing in a second notebook with the context
  attached; it should go there on the first try.

- **Written to be found.** Whatever is saved gets a one-line title and summary, written when it is
  saved, and the other names people use for the thing (`other_names`). Search works on these lines.
  A thing saved without a good line is a thing not found later.
- **One rule for the order of hits.** How well the text and the meaning fit comes first. Then told
  and corrected before noticed, and kept before draft. Then newer before older. A hit says how old
  it is. This is the only ordering rule; nothing else ranks a hit.
- **When nothing is found, say so.** An empty search is reported as "nothing attached matches", so
  the bot does not answer from a vague memory.
- **Large sources.** Up to about 50 tables, the list of tables with columns is in every package.
  Beyond that only table names and one-line descriptions are; beyond about 500, tables are found
  with `search` like anything else. Starting values.
- **Long notebooks.** The package shows the last ten runs of the notebook; older ones are found
  with `search`. A starting value.
- **Checked in the measurements.** For each of the thirty requests, record whether the thing the
  bot needed was in what it was given or in its first search. Retrieval misses are counted
  separately from reasoning misses, because the fixes differ.

## 4. Listening

**What the bot uses to understand a request**

- The conversation so far in this notebook.
- What it has learned from this person and about this subject (section 5).
- The context attached to the notebook (section 3.1): table and column notes for the analyst, the
  map for the tester, and earlier work. If nothing is attached, none of that.

**Assume or ask**

| Situation | What it does |
|---|---|
| A loose word with one likely reading | Uses that reading and says so in the reply |
| Two readings, cheap to do both | Does both and shows both |
| Two readings, and the wrong one would mislead, be expensive, or be exported or kept | Asks one short question |
| Something dangerous or irreversible | Always asks |
| The request differs from what it was told before | Follows the request for this job and says so in one clause. Asks only if it looks meant to last |
| Doing it exactly as specified would mislead (for example a join that counts rows twice) | Says so in one sentence, does it the sound way, and shows the as-asked result too if that is cheap. Never complies silently, never changes the request silently |
| The data or the application cannot answer | Says what is missing and the nearest thing it can do |

**Sized to the question.** A quick question gets a quick answer. A piece of analysis or a test
session gets a short plan first, visible to the person, which the bot follows and adjusts.

**Doing the whole job.** A specific request is taken as a job to finish, not a single step.

| What a good one does | How the bot does it |
|---|---|
| Works on its own | The run continues in the background until it is done, blocked or out of budget. The person is told when it finishes or needs them, and can watch the steps as they happen |
| Expands sensibly | It does what the request obviously implies. Asked for a count, it also says whether that is normal. Asked to check a field, it also tries the edges and the empty case. What it added is said in the reply |
| Stays in scope | Expanding means the same subject and the same goal. It does not wander into other tables or screens, and it stops at the budget for the size of the job (below) |
| Checks its own work | Before replying it re-reads the request and checks the result against it: does this answer what was asked, do the checks pass, did anything surprising need a second look. One round of self-correction is expected; it is not left to the person. For any run that had a plan, code adds this as a review step before the reply is sent: the model is given the request, everything the person said during the run, the draft reply and the results, and asked what would make this wrong. Where a later message changes the request, the later message counts; a part the person dropped is dropped, not listed as not done. It changes the reply only for an error or something the person must know |
| Gets unstuck | If an approach fails it tries another before asking. After about three failed attempts at the same thing it parks that item, tells the person at once in one line, and carries on without waiting; an answer, if one comes, is steering. The run ends only when nothing is left that it can do. Code helps it notice: the same call twice with nothing different, the same error three times, or an action that changed nothing is said in the step result |
| Knows when it is done | Done means every part of the request is done, or listed as not done with the reason. The review step goes through the request part by part |
| Reports like a colleague | What was done, what was found, what was not done, what it is unsure about. Short |

| Size of job | Budget |
|---|---|
| Quick question | 10 steps, 2 minutes |
| Piece of work | 60 steps, 30 minutes |
| Long job | 200 steps, 2 hours |

The bot states the size in its plan and the person can change it. A run with no plan is quick. The
bot may move a job up one size once, and says so. Time spent waiting for a person or a query does not
count. At 80% of the budget it wraps up and reports what is left; the person can say "keep going", which gives the same budget again.
These numbers are starting values.

**How figures get into a reply.** The model writes a reference to a cell of a result, for example
`{failed_by_day.count[1]}`; code fills in
the value. Any tool result can be referred to the same way: `verify`, `script.run`, the "reproduced n of m" of `finding.draft`, the timings of `inspect`. Also allowed: a number already in
the run's inputs: the person's messages, something the bot was told, the arguments of a `sql.run`, `compare`, `act` or `verify` call, a
go-ahead request, and step counts supplied by code. A number in a `note` or in plan text does not
count; those are the model's own words. Anything else, and
code sends the reply back once to be fixed; if the retry fails, the figure is removed and a warning
is shown. Ratios and differences are worked out
in a query or by `compare`, never by the model. Numbers that are part of a name, such as a table
called `payments_v2`, are left alone. So are dates, times, ordinals, a rounded form of a figure from a result ("about 1,200") and small counting numbers
(under 10) in ordinary prose.

**No forced format.** The reply is the bot's own words. Anything code adds goes after
the bot's own words. Code adds the details panel: the query or
steps, the step notes, every check that ran and any warnings, data as-of, and what the bot relied on. The model sees only the checks that tripped and decides which one changes how to read the answer. Code adds a line only when a result was cut off or a join multiplied rows and the reply does not mention it. A reply can place a result as a
table or a simple chart by its handle; the notebook draws it.

## 5. Learning

Three kinds of memory, in one table, each with a different weight.

| Kind | Where it comes from | How much it is trusted | Example |
|---|---|---|---|
| **Told** | A person said it, in a notebook. Stored with their words, who and when. No extra click | High. Used as fact for that scope | "Failed means rejected plus returned for my team" |
| **Corrected** | A person rejected or changed something the bot produced and, if given, why | High. Applied next time, and the reply says it was applied | "Don't use booking date for settlement, use value date" |
| **Noticed** | The bot wrote it down itself while working | Low. Active at once, and labelled low trust when used. It guides where to look and how something was done, and is re-checked on use. It is not quoted as a fact in a reply or used to fill in a meaning. A person approving it, or accepting the answer it supported (keep or thumbs-up), raises it to told | "Table `pay_evt` loads late on Mondays" |

- **Subject.** A subject is one data source or one application.
- **Scope.** Each memory belongs to this notebook, a person, a team, a subject, or the whole project.
  A notebook memory ("in here, always show EUR") is always in the package for that notebook. The bot
  proposes the scope from how it was said ("for my team", "always"); the person can change it.
  Something said for "this time" only is not stored.
- **What reaches the bot.** Every active told and corrected memory for this person, their team,
  the attached subjects and the project is always in the package, newest first, up to a fixed size. If they do not fit, person and team
  ones stay, the rest are looked up by what they concern, and the details panel says some were not loaded. Others are
  looked up by the tables or screens touched so far, again at each step. So something taught in one
  notebook arrives in the next. Memories about a subject arrive only when that subject's context is
  attached (section 3.1).
- **Wider than yourself.** Storing something for a team, a subject or the project is spelled out in
  the "Noted" line ("for everyone on payments"). When a memory another person gave changes an
  answer, the reply says so in one clause, with who and when, not only in the details.
- **What cannot be learned.** A memory cannot change a hard rule or mark a column safe. If told
  something it cannot learn, the bot says so and says who can change it.
- **From a colleague.** A correction about a table or screen made by someone else on the subject
  arrives as a hint, with who and when; the bot says when it followed one.
- **Table and screen knowledge.** The first session on a source or application ends with the notes
  the bot wrote (for a table: what one row is, its keys, how it joins to the other tables and whether each join is
  one-to-one or one-to-many as measured, its date and amount columns with their currency, unit and
  time zone, and which amounts are balances that cannot be added up across dates), offered for one
  approval. They are in use at once at low trust; approved, they count as told. If a request touches a table or screen with no notes, the bot does
  only as much getting-to-know as the request needs, answers, and offers the notes once per notebook. If it
  needs columns marked safe, it lists exactly which, and who can do it. The full tour is for when it
  is asked.
- **Ageing.** A noticed memory not used for 90 days is retired; told and corrected ones stay until
  changed. The 90 days is a starting value.
- **Saying it once is enough.** When the bot stores something it was told, it says so in the reply
  ("Noted: …"). That line is the confirmation; the person corrects it there if it is wrong. Code
  adds the line whenever a told or corrected memory is stored, and checks that the quote, when there is one, is in
  that person's message.
- **One-off or standing.** A correction to how the bot works (which date, which table, what a word
  means, how a screen behaves) is stored the first time, for that person, with "Noted". A choice
  about what this job covers (include returns, skip a channel) is for this job; it is stored only if
  said as standing, or offered when given a second time.
- **Used openly.** When a memory shaped an answer, the details panel names it.
- **Editable.** A person can list, change or delete what the bot has learned. "Forget that" works.
- **The notes panel.** Every context has a plain list of its notes that people can read and edit
  directly, without going through the chat: add a note (business background nobody wrote down, "this
  table is the one finance trusts"), correct one, remove one, or approve one the bot wrote. A note a
  person wrote or approved counts as told; one the bot wrote and nobody has looked at stays low
  trust and says so when it is used.
- **Notes are re-checked, not trusted for ever.** A table note, a "where to find" note and a kept
  query or script each record what they were based on (`based_on`: the table's columns and types, its date range
  and row count, or the screen's outline). When the bot uses one, code compares that with how things
  are now. If a column was added, removed or changed type, or the rest no longer matches, it is
  flagged, the bot is told to check again, and it is updated or retired. A told definition that names
  a value (a status code) is flagged the same way when that value is no longer in the data. A wrong
  note is caught on next use instead of being carried forward.
- **Conflict.** The narrower scope wins without a question: notebook, then person, then team, then subject, then
  project. The bot asks only when two memories at the same scope disagree. A newer one from the same
  person replaces the older. A shared memory is changed by its author or an authorised person;
  anyone else's version is stored at their own scope.
- **Team.** Who is in which team comes from the host tool.
- **Kept work.** A query, an answer, a test or a finding that a person keeps is stored with its
  versions and can be found and re-run later. The bot keeps things itself with `keep` (section 6). "Have we done this before?" is a search over kept work,
  memory, and the request and final reply of past runs in the attached contexts. Code saves the
  query behind every final answer, and every tester run's path and checks, as a searchable draft
  with a one-line title and summary the model writes with its final reply (what, which period,
  which table or screen), because a raw request such as "and for last week?" cannot be found later; "keep" marks it kept. So nobody has to press keep for it to be found.

Sensitive values are masked in memory the same way as everywhere else, and a memory is shown only
to people allowed to see its subject.

## 6. The two bots

### 6.1 Data analyst

| Tool | What it does |
|---|---|
| `search`, `read` | Find and open what is attached or made in this notebook: table notes, kept work, documents, past runs, memory |
| `remember`, `forget` | Store or retire a memory: kind, scope, the person's words, what it concerns. With scope subject and a table, column or screen named, it writes the note for that thing. A note the bot writes is active at once and low trust (section 5) |
| `profile` | Describe a table or column: counts, empty values, distinct values, range, common values. On a table it also returns what the database itself says: comments, declared keys and, for a view, its text. For a column with few distinct values (under about 60, a starting value) it returns all of them with counts and stores them. With `find`, it returns the values in that column, or in every text column of the table, that match a word ignoring case, spaces and small spelling differences, with counts |
| `sql.run` | Run one read-only query, on the bank source or on the notebook's local store, where earlier results and attached files are tables ("Where a query runs", below). Returns a short summary and a handle; code attaches checks. With `check_only` it does not run: it returns whether the query is valid, and the database's own estimate of rows and cost. Code asks for that estimate by itself before any query on a large table and warns when it is big |
| `compare` | A against B (periods, groups, sources): values, difference, percent change, and the change split by the columns given, largest contributors first |
| `plan` | Set or change the plan for the run |
| `kept.run` | Re-run a kept query (or a named metric, section 11), with new parameters if given |
| `keep` | Keep something for later: kind (query, helper, document; metric and check are section 11), title, body, parameters, tags. A kept query takes its date or group as a parameter. Code files it under what it concerns and records what it was based on |
| `schedule` | (section 11) Put a kept query, metric or check on a timetable, list timetables, or remove one |
| `code.run` | Run Python the bot writes: statistics, reshaping, matching two results row by row, charts. It works on results already fetched, and it has a read-only `query()` helper that passes the same read-only check and gets the same attached checks as `sql.run`, so one script can go over every table. No network and no files outside the run (parked, section 0). What it returns is a result like any other |
| `export` | Write a result to a file; logged; masked columns removed |

**Checks code attaches to every result.** The starting set is what code can really do without
taking the query apart: whether the result was cut off; for every text value written in a filter,
whether it exists in that column and, if not, the nearest values that do ("no rows for 'Declined';
the column has 'DECLINED', 4,210 rows"); the share of empty values; impossible values (a rate over
100%, a negative count, a date in the future); how fresh each table is and whether the period asked
for goes beyond the data; for each join, a fan-out test measured on the join keys (duplicate keys on
either side, keys with no match); the table's control total and stored checks when it has them
(section 11); and, for a kept query, the value against its own history. The model is shown only the
checks that tripped, a few lines at most; the full list is in the details panel. Parts that should
sum to a total, two results that should agree and missing business days are playbook advice that
the bot does in code.

Code also reads the query itself for known traps and warns: `NOT IN` over a column with empty
values, an end date compared with a timestamp (the last day is lost), `UNION` where `UNION ALL` was
meant, whole-number division, an average of averages.

**Hard rules:** one statement per call; it must be a query and nothing else; only allowed tables;
every column must exist; a read-only connection; a time limit and a row limit. The check is in
Appendix B. A refused or failed query comes back with what was wrong and the valid names nearest to
it, so the next try is not a guess. A query that timed out is not run again as it was: the bot
narrows it (shorter period, fewer columns, aggregate first) or says it is too big and why.

**Where a query runs.** The bank source is queried read-only. Results, attached CSV or Excel files
and joins across sources live in a local DuckDB, one per notebook. A query runs either on the source
or locally; code says which, from the tables it names. A query cannot mix the two: fetch first, then
join locally. `profile` and the checks work the same on both. The details panel says when a figure
came from a file, which one and who attached it.

**Playing to its strength: the analyst writes code.** A model writes code better and faster than it
reasons in its head, so the work is pushed into code wherever it can be:

- Anything beyond a plain query is done in `code.run`, not in the model's head: a trend, an outlier
  test, a reconciliation of two sources row by row, a forecast, a chart.
- It checks itself in code. For a figure that matters it gets the number a second, independent way
  and lets code compare the two. For a rule ("fee is 0.5%, minimum 2") it writes what each row should
  be, and code counts the rows that differ.
- Code output is a result, so the rule about figures still holds: the reply refers to it, and code
  fills in the value.
- Hidden columns never enter `code.run` as values; only what a query is allowed to return does.

**Noticing that a result looks off.** An experienced analyst stops when a number does not smell
right, even if the query ran cleanly. Code runs these on every result and puts what it finds in
front of the model, which decides whether it matters:

| Sign | Example |
|---|---|
| Out of line with its own history | Today's count is more than 3 standard deviations from the earlier periods in the result, like weekday against like weekday when there are enough. With fewer than 7 earlier points code says "not enough history", never "normal". Starting values |
| Something new | A status, type or code value that the notes do not list, or that was not there last time |
| Suddenly nothing | A group that always has rows has none |

History is the earlier periods in the same result, or earlier runs of the same kept query
(`kept_result`, section 7).

The reply mentions one only when it changes how the answer should be read, in plain words ("status
'ON_HOLD' is new this week and is counted here; say if it should not be").

### 6.2 UI tester

| Tool | What it does |
|---|---|
| `search`, `read` | Find and open what is attached or made in this notebook: the map, kept tests, findings, documents, past runs, memory |
| `remember`, `forget` | Store or retire a memory: kind, scope, the person's words, what it concerns. With scope subject and a table, column or screen named, it writes the note for that thing. A note the bot writes is active at once and low trust (section 5) |
| `observe` | The current page as a text outline, each element with a handle. Can return the whole page, one part of it, or only the lines matching some text (for very large pages). Frames inside the page are included. Starts with the health line (below) |
| `act` | Open a screen or address, go back, go forward, reload, scroll; click, double-click, right-click, hover, click at a point that `look` gave (canvas, unlabelled controls); fill, type, tick or untick, select, upload a file, drag and drop; press a key; answer a pop-up dialog (accept, dismiss, type into it); open, switch or close a tab; switch role; wait for something. Returns the health line (below), what changed on the page, any new tab or downloaded file, and the Playwright line that ran, so a script can be written later from the steps that actually worked |
| `verify` | Check a condition on the page: visible or not there, text, value, enabled or disabled, ticked, an attribute, the address, count, sorted, total, a downloaded file (name, type, opens, row count). Returns pass or fail with what was expected and what was found |
| `inspect` | What the page did behind the scenes: console messages, the list of network requests, one request in detail (what was sent and what came back), cookies and stored values; step timings (load, slow requests); an accessibility scan of the current screen (axe-core) |
| `replay` | Run a recorded path again with no model calls, to reproduce a problem or to compare with before. Returns only the differences from the path's recorded outcomes, each with the health line. Kept tests and suites are run with `script.run`. Needs a go-ahead like any run (parked, section 0) |
| `finding.draft` | Write up a problem and give its `cause`, one of the five below. For `application`, code reproduces it from a clean start first and returns "reproduced n of m". For the other four, code marks the failed results `blocked` with that cause and no defect is recorded |
| `schedule` | (section 11) Put a kept test or a suite on a timetable, list timetables, or remove one |
| `look` | Show the model the screenshot of the current page, or two screenshots side by side, for questions about how it looks: layout, overlap, cut-off text, something missing. Asked where a thing is, it gives the point on the page. Code also reports which regions changed since the last recorded screenshot |
| `script.run` | Run a real browser script (Playwright): code passed in, for a throwaway, or a kept test (a suite or a tag, section 11). A script runs with no model calls, the same way every time. The run returns one result per case, and a failing case does not stop the others. For each failure it returns the health line, the step that failed, what was expected and found, the page as text at that moment, a screenshot, console errors and failed requests (from the Playwright trace), and the first place the run differed from the last passing run of the same script. One case can be re-run stopped at the failure with the page left open, so the bot can look by hand |
| `keep` | The same tool as the analyst's: keep a script as a kept test, a helper or a document (a suite is section 11), with kind, title, body, parameters, tags |
| `plan` | Set or change the plan for the run |

**The browser.** There is one browser session per notebook, owned by our code, using the Playwright
library. `act` and `observe` are our own wrappers, modelled on the tools of Playwright's MCP server
(Appendix C is the comparison), so the health line, the map and saved sign-ins can hook in. A script
the bot runs by hand runs in the same session; in suites and pipelines it runs in a fresh one.
Anything rarer goes through `script.run`, which has the whole of Playwright: faking a server response, going offline, changing
the window size or colour scheme, saving a PDF, recording a trace or video, running JavaScript in
the page.

**Playing to its strength: the tester writes code.** Clicking through one step at a time is how it
explores and how it investigates a surprise. Once it knows what to test, it writes the test as a
script:

- A kept test is a script a person can read, review and run in their own pipeline. It is not a
  recording only this tool can play. It imports a small helper package that ships with it: waits,
  sign-in, interruptions, edge values, and finding an element by its recorded alternatives, which
  sit in a file next to the script. With that package it runs in a person's own pipeline.
- Twenty values around a limit, or the same check as three roles, is one script with a table of
  cases, run in seconds, not sixty model steps.
- A script is written from the steps that actually ran by hand, using the Playwright line each `act`
  returned, not from memory of what the page looked like.
- When a script fails, the bot looks at the failure detail and the page and decides which of five
  things is wrong: the **application** (a real defect), the **script** (a wrong step or a wrong
  expectation), the **environment** (application down, slow, wrong build), the **sign-in** (expired
  or the wrong role), or the **test data** (the record it relied on is gone or changed). Only the
  first is recorded as `fail`. The others are `blocked` with the cause, so a broken script or a down
  environment never shows up as a defect in the application. The bot records its decision in one
  place: the `cause` argument of `finding.draft`. A failure from a scheduled or pipeline run, which
  no model has looked at, is `not_judged`; code pre-fills the cause when the health line makes it
  obvious (a sign-in page, an error page on every screen). Reports say "not judged", not defect. A
  script the bot repairs is shown as a change for approval, not changed silently.
- The go-ahead covers the script: it lists the controls the script presses and how many times.
- How it looks is no longer out of reach: `look` lets the model see the page, and code flags what
  changed since last time so it knows where to look.

**Scripts are kept and extended, not rewritten.** As the application and the number of tests grow:

| Kind | What happens to it |
|---|---|
| Throwaway | Written to poke at something or answer a one-off. The code is passed straight to `script.run`. Used once, logged, not kept |
| Kept test | Worth checking again. Saved with `keep`, filed under the screen or feature it tests, and reused |

- One kept script per thing tested, not one per request. Its cases are a table inside it; adding a
  case is adding a row.
- Before writing, the bot searches for a script on that screen. If one exists it re-runs or extends it.
- Shared steps (sign in, switch role, get to a screen) are small helpers written once and used by
  every script.
- A script that breaks because the page changed is repaired where it broke, and the change is shown.
  It is rewritten only when the screen has changed so much that the old one no longer makes sense.
- Each kept script carries a title, what it covers and when it last passed. One that has not run or
  passed for a long time is set to `recheck` and offered for retiring.
- The same holds for the analyst: a kept query takes parameters and is re-run, not rewritten.

**What code does on every page step:** waits for the page to settle, records console errors and
failed requests, takes a screenshot, and updates the map (screens, elements, what leads where).
Pages a script visits feed the map the same way. When a map is attached and a screen differs from
it, the step result says what changed.

**The health line.** Nobody has to tell the bot a page is broken. Every page step result starts with
one line that code works out: the address, the page title, the status of the last page load (empty
when the step loaded no page), and a verdict. `observe`, each failed case from `script.run` and each
difference from `replay` carry it too. Code goes down the table and gives the first verdict that
applies, and a second one when two apply (single sign-on gives `left the application, sign-in page`).

| Verdict, in order | How code decides |
|---|---|
| `dialog open` | A pop-up dialog is waiting for an answer |
| `left the application` | The address is outside the application's start addresses |
| `sign-in page` | The address or the page matches the sign-in screen recorded for the application, when the step did not ask for it |
| `not allowed` | Status 401 or 403, or the application's own "no access" screen |
| `error page` | Any other status of 400 or above, or the page matches a known error screen (recorded the first time one is seen) |
| `blank` | The page has no visible text or controls after it settled |
| `still loading` | The page did not settle in the time allowed; a spinner or pending requests remain |
| `nothing changed` | Only after an action meant to change something (click, submit, select, press a key; not fill, hover or scroll): same address, same page outline including field values, no request sent |
| `ok` | None of the above |

The line also carries the count of new console errors and failed requests since the last step. An
unexpected verdict is not a test failure by itself: it is a fact the bot must deal with before going
on (sign in again, wait, report the application as down, or record a defect). What counts as the
sign-in screen and the error screen starts from simple rules (a password field; the words "error",
"not found", "unavailable" in the title or main heading) and is corrected by notes like anything else.

**The map** is what lets the tester not start from scratch: it is built as a by-product of every
session and read in small parts by handle. Screen identity and the outline format are in
Appendix A.

**Noticing that something feels wrong.** A good tester reports things no requirement mentions: it
works, but a user would be confused or misled. The bot does this on every job, without being asked,
as a second pass after the checks that were asked for. As everywhere, code finds the signs and the
model judges them.

| What a person would feel | How it is found |
|---|---|
| "It said it worked, but it did not" | After every action, code reads back the result: saved value, new row in the list, changed status. A message that does not match what happened is flagged |
| "This screen is not like the others" | Code compares screens built the same way (same kind of list, same kind of form). The odd one out is flagged: a missing field, a filter that returns different counts, a different button name |
| "Where am I now?" | Links and Back that lead nowhere, to an error page, or back to the form just left. Dead ends with no way on |
| "What am I supposed to do?" | Error messages that do not say what was wrong or what to do. Required fields not marked. A limit shown as one number and enforced as another |
| "That was slow" or "it flickered" | Response times against the usual for that application. Console errors and failed requests even when the page looks fine |
| "This looks broken" | `look` at the screenshot: overlap, cut-off text, something off the edge, an empty area where content should be. Code flags what changed since the last build so it knows where to look |
| "It took what I typed without complaint" | Odd inputs accepted silently: `1e3`, `+100`, a thousand separator, spaces only, very long text |
| "That is not what it was yesterday" | Differences from the last time the screen was seen that nobody announced |

- **Reported as its own kind.** These are listed apart from defects, as "feels wrong", each with what
  was seen, why a user would mind, and how sure the bot is. They are never mixed into pass and fail.
- **A person decides.** Each can be confirmed (it becomes a finding) or dismissed as intended.
- **A dismissal is remembered.** "That is how it is meant to work" is stored as told, filed under the
  screen, so the same thing is not raised again there. If it later changes, it is raised again.
- **Kept short.** The reply names the few that matter most; the rest are in the details.

The trial runs showed this working unprompted: "Saved" with nothing saved, the one list out of
twenty-five whose filter was wrong, a Back link that returned to the form, an amount field that
accepted `1e3`.

**Expected results.** Every check has an expected result and where it came from: a requirement
(an attached document or ticket), a person, or the bot's own guess. A guessed business rule is reported as "not confirmed", never as a pass. Common-sense expectations
(the page loads, no errors, a saved value reads back, the screen matches the map) can pass. Each `verify` call says where its
expected result came from; code writes a `kept_result` for it.

**Hard rules**

- Only applications on the allowed list of test environments.
- **The guard.** Without a go-ahead, code holds back every request from the page that is not a
  read. If one is attempted, that step is held and the bot asks. This catches a "Proceed" button,
  the Enter key and a field that saves when you leave it. With a go-ahead, code lets such a request
  through only when the step acted on a named control, and counts it against the limit. Any other
  one is still held.
- **Reads that do not look like reads.** Many screens search with a request that looks like a
  change. Per application, an authorised person may list requests that are reads; these pass. The first tour of an
  application ends with a proposed list, for one approval. A link
  whose address or name suggests a change is held like any other.
- **The early warning.** A control whose name suggests a change (delete, submit, approve, send, pay,
  save, release, post) is treated as dangerous before it is pressed, so the bot can ask up front and
  not halfway through. Applying a filter or closing a dialog is not on the list; the guard covers
  those if they turn out to change something.
- **The go-ahead.** The bot says which controls it will use and an upper limit on how many times.
  That covers the run and later runs in the same notebook on the same controls, until the limit is
  used up or a week passes (a starting value), including reproducing a problem and cleaning up. If the person's own request tells the bot to save or submit ("check a payment can be saved"), that message is the go-ahead for those controls: code matches the control names, applies a default limit (20, a starting value), and the bot says in its first update what it will press. Delete, approve, pay, send, release and post still need the explicit go-ahead. An authorised person may
  give a standing go-ahead for named controls on one test application; it is listed and can be withdrawn.
  A go-ahead request carries its controls (screen and control) and its limit as fields. The person
  gives it on that request: a button, or a plain yes that code matches. Code writes the `go_ahead`
  row. Any other reply goes to the model as a message; the model cannot record or widen a go-ahead.
- A dangerous element must match by role and name on the same screen as in the go-ahead. If it
  was renamed, or two match, that step is held and the bot asks.
- Exploring never follows a link or button that looks dangerous.
- If a problem does not reproduce, it is reported as an oddity, not a defect. If the steps cannot
  be replayed as recorded (a name that must be unique, an approval that can happen once), the bot
  reproduces with fresh data. A problem seen once, with evidence, that cannot be run again is
  reported as "seen once", with the reason.
- "Held" or "parked" means that item only. The bot carries on with the rest of the job.

**Which environment, which build.** Every run records the application's start address and, where the
application shows one, its build or version (read from the page footer, an about screen, or a
version address, noted once per application). Results are stored against that build. A kept test
that passed on one build and fails on the next is reported as "changed since build X". If the build
cannot be read, results say so instead of guessing.

**Signing in.** A person signs in once per role in a browser the tool opens; code saves the signed-in
state (cookies, local storage and IndexedDB; session storage is not kept by Playwright, so an
application that signs in through it needs its own step), and keeps each role's session alive
during a run where the application allows. When the plan names a role, or at the role's first use,
code opens the start page as that role and reads the health line; a role that lands on the sign-in
page is reported before work with that role starts. If a session expires midway, code restores the saved state once and
retries the step; if that fails, the bot parks the items that need that role, carries on, and asks.
Sign-in by certificate or Windows sign-in may not be captured by saved state at all; that has to be
tried on a real application.

## 7. What is stored

Eighteen tables. One of them, `schedule`, and the things marked "section 11" are not in the core.

```sql
subject(id, kind,                       -- source | application
        name, settings jsonb)           -- start addresses, sign-in screen, known error screens, how to read
                                        -- the build, interruptions list, load status table, its own playbook note
notebook(id, project_id, bot, subject_id, title, created_by, created_at)
notebook_context(notebook_id, kind,     -- subject | notebook | document | part (map, notes, kept, findings)
                 ref, attached_by, attached_at, removed_at)
run(id, notebook_id, status,            -- running | waiting | done | stopped
    stop_reason,       -- budget | blocked | waited | stopped_by_person | error
    request, reply, plan, size, handover, model_version,
    started_by,        -- a person | schedule | pipeline
    started_at, ended_at)
run_step(id, run_id, n, tool, args, summary, note, result_handle, warnings, at)
-- kept, memory, screen, path, dict_table and run each also carry: summary text, embedding vector
kept(id, kind,                          -- query | answer | test (a script) | helper | document | finding
                                        -- section 11: metric | check | suite
     subject_id, title, body jsonb, parameters jsonb, version, replaces_id,
     state,                             -- draft | kept | recheck (what it was based on changed or was
                                        -- corrected, or it has not run for long) | retired
                                        -- section 11: known_broken
     uses jsonb,                        -- tables, columns and kept items it is built on; filled by code
     based_on jsonb,                    -- columns and types, date range, row count or screen outline when written
     tags text[], owner, kept_by, kept_at, search tsvector)
kept_result(id, kept_id, run_id, at,    -- the run history of any kept item, for both bots
            value,                      -- analyst: each scheduled or re-run value of a kept query, metric or check
            build, role, result,        -- tester: pass | fail | blocked | not_confirmed | not_judged
            kind,                       -- defect | oddity (also "seen once") | feels_wrong | accessibility
            cause,                      -- application | script | environment | sign_in | test_data
            flaky bool, repaired bool,  -- section 11
            evidence)
schedule(id, kept_id, notebook_id, cron, parameters jsonb, notify text[], created_by, last_run_at, active)  -- section 11
feedback(id, run_id, by, thumb, comment, at)
memory(id, kind,                        -- told | corrected | noticed
       scope, scope_id,                 -- notebook | person | team | subject | project
       text, quote, said_by, said_at, last_used_at, about text[],  -- tables, columns, screens it concerns
       based_on jsonb, event_date,      -- event_date: for a dated event (section 11)
       replaces_id, active, search tsvector)
go_ahead(id, run_id,                    -- empty for a standing go-ahead
         subject_id, controls text[], count, standing bool, given_by, given_at, expires_at, withdrawn_at)
export_log(id, run_id, result_handle, format, rows, by, at)

-- Data analyst
dict_table(subject_id, name, one_row_is, key_columns text[], joins jsonb, row_count, loaded_at,
           db_says jsonb,               -- comments, declared keys, view text
           based_on jsonb, owner, notes,
           comes_from, control_kept_id) -- section 11
dict_column(subject_id, table_name, column_name, type, meaning, other_names text[],
            sample_values,   -- all values with counts when few
            unit, safe bool)
named_result(notebook_id, name, sql, ran_on,   -- source | local
             columns jsonb, rows, data_as_of, file)

-- UI tester
screen(id, subject_id, url_template, outline, elements jsonb, leads_to jsonb, last_seen)
path(id, subject_id, title, role, steps jsonb, outcomes jsonb, created_by_run)
signin(role, subject_id, state_file, expires_at)
```

Search is Postgres full-text plus a vector match (the pgvector extension) over kept work, memory, table and column notes, screens, path titles,
and the request and final reply of runs, plus a match on the tables, columns or screens a thing
concerns. `search` returns up to ten one-line hits: kind, handle, title, which context it came from.
A handle is `kind:id` (for example `screen:17`, `kept:204`, `run:88`); `read` takes any handle. Search is limited by code to the notebook's attached contexts and its own work. Hits are ordered by the one rule in section 3.2.

A result's handle is the name given in `sql.run`, prefixed with the notebook id when it comes from
an attached notebook. `read` on a kept test shows its last results. Code writes a `path` for every tester run. Allowed tables
and allowed test environments are configuration, not tables. What is particular to one subject,
the list of requests that count as reads included, is in `subject.settings`.

**One writer at a time.** Concurrency is blocked, not managed.

- A notebook has one run at a time. A new request while one is running is steering for that run.
- A subject (one source or one application) has one run at a time across all notebooks. Code takes a
  Postgres advisory lock on the `subject_id` when a run starts and frees it when the run ends or
  waits for a person. A second run on the same subject queues, and its notebook says "waiting for
  the run in notebook X". Scheduled and pipeline runs queue the same way.
- So a map, a set of table notes and a signed-in session never have two writers, and nothing needs
  merging. People can read and edit notes in the panels at any time; an edit is one row.

**Writes that cannot half-happen.** A step is one transaction: the `run_step` row, any map or note
change it caused, and the result row go in together. A file is written first and the row that points
to it second, so a row never points at nothing; files with no row are swept up later. A run that
dies is found by its stale lock and marked `stopped, error`; it can be resumed from its last step.
The notebook's local DuckDB file can be rebuilt by re-running the queries in `named_result`.

**Indexes.**

| On | Index | For |
|---|---|---|
| `kept`, `memory`, `dict_table`, `dict_column`, `screen`, `path`, `run` | Full-text (GIN) on `search` | Search by words |
| The same tables | Vector (pgvector HNSW) on `embedding` | Search by meaning |
| `memory.about`, `kept.tags` | GIN on the array | "Everything about this table or screen" |
| `kept.uses` | GIN on the JSON | "What is built on this" |
| `memory` | (`scope`, `scope_id`) where `active` | The notes that apply to this person, team, subject |
| `run_step` | (`run_id`, `n`), unique | Reading a run in order |
| `run` | (`notebook_id`, `started_at`) | The last ten runs |
| `kept_result` | (`kept_id`, `at`) | History of a figure or a test |
| `notebook_context` | (`notebook_id`) where not removed | What is attached |
| `dict_table`, `dict_column` | Primary key (`subject_id`, `name`) and (`subject_id`, `table_name`, `column_name`) | Straight lookup |
| `screen` | (`subject_id`, `url_template`) | "Have I seen this page" on every step |
| `kept`, `screen`, `path`, `dict_*` | `subject_id` | Everything search does is filtered by attached subject first |

**Embeddings.** Used for one thing: search by meaning, so "failed payments" finds a note titled
"rejected instructions". Code embeds the title and summary of a thing when it is saved, and the
search words when the bot searches. Results from words and from meaning are merged. If the embedding
model is down, search by words still works. Table data and page contents are not embedded.

**What the host notebook must provide** (to be confirmed against the real host): messages and their
storage; people and teams; a side panel we can fill, for details and notes; buttons on a reply for
keep, thumb, stop and go-ahead; notifications; file attachment. This build adds the rest.

Large things (results, screenshots, traces) are files; a row holds the path and a summary. Evidence
behind anything shown to a person is kept; for how long is a policy decision.

## 8. Playbooks

A playbook is advice the model reads, not a procedure it is forced through. There are four to start,
in `PLAYBOOKS.md`:

| Bot | Playbook | For |
|---|---|---|
| Analyst | How I work | Any request |
| Analyst | Getting to know a new source | When asked to get to know a source |
| Tester | How I work | Any request |
| Tester | Getting to know a new application | When asked to get to know an application |

A playbook is plain text and can be edited without code. The playbook is what the model reads;
where it and this document differ, fix the playbook. More are added only when real requests
show the general one is not enough.

## 9. Sensitive data

- A column is hidden from the model until a person marks it safe. A hidden column can be joined on,
  counted and counted distinct, and a hidden amount can be summed, but it cannot be shown, filtered
  on or grouped by. A sum over a hidden
  column is returned only for groups of at least 10 rows (a starting value). A hidden column can be
  joined only to a column of another table, not to values written in the query or to an earlier
  result, unless that column came straight from a table column. A new column starts hidden. A source is offered to ordinary users only after its first session,
  where an authorised person has approved the safe-column list in one go, so a first real question
  is not stopped by hidden columns. `profile` gives its type,
  empty share and distinct count, but no values. The first session on a source proposes which columns to
  mark safe, for one decision.
- Masking covers result rows, error messages, the conversation, memory and exports.
- Queries run with the permissions of the person who asked. Search returns only what that person may see.
  A result made under one person's permissions is used in another person's run only if that person
  may read the same tables; otherwise it is run again as them.
- For the tester, test environments are assumed to hold made-up data. If that is not true, page
  outlines and screenshots must be masked before the model sees them.

## 10. Build order and how we will know

0. **Collect the thirty requests** per bot (below), so each later step can be tried against them.
1. **The loop:** notebooks, starting new or with context attached, runs and steps, the step package, pause and resume, hand-over, the details panel.
2. **A simple store and search:** `keep`, `remember`, `search` and `read` over notes, kept items and documents, by keyword and by what a thing concerns. Enough for the next steps to save and find.
3. **Analyst, end to end:** `plan`, table notes, `profile`, `sql.run` on the source and locally, with checks and the hard rules, `compare`, `code.run` with `query()`, `export`, numbers inserted by code, replies.
4. **Tester, end to end, on one real test application:** signing in, the browser session, `observe`, `act` with the health line, `verify`, `look`, `script.run`, `finding.draft` with reproduction (code records a `path` for every run and can run it again), the map as a by-product. The guard and go-ahead are parked (section 0) and come later.
5. **Memory:** told, corrected, noticed; "Noted:" in replies; list, edit, forget.
6. **Kept work and full search:** titles and summaries at save time, search by words and by meaning, notes pushed with tool results, `kept.run`, `replay`.
7. **Measure.**
8. **The rest of the job** (section 11), in the order the measurements ask for. Each item uses the
   tools and tables above, so none needs a redesign.

**Measuring.** Collect about thirty real requests per bot from people who do the work. For each,
record: was the reply right, was it what the person meant, how many times the bot stopped to ask,
how long it took, and how many minutes of the person's time it used. Run them again after every
change. Include requests that test listening (loose wording, a mid-task redirect) and learning (the
same question a week after a correction).

## 11. The rest of the job

Sections 1 to 10 are the core. This section covers everything else a good analyst or tester does.
The rule is the same throughout: where the work can be a script or a stored query that code runs,
it is, and the model is called only to decide, judge or explain. Build these after the core, in the
order the measurements ask for.

### 11.1 Data analyst

| What | How it is done |
|---|---|
| Named metrics, one definition each | A kept query of kind `metric`: a name, one sentence saying what it means, parameters (dates, grouping, filters), an owner. Only a person creates or changes one; two with the same name in a subject are refused. Search finds it by name and other names. When a request names it, the bot runs it with `kept.run` and says it used the named definition. If the bank already has a semantic layer (dbt, Cube), its metrics are imported as these |
| Named filters ("active customers", "retail only") | A told note on the subject with the exact condition. Code offers it when the words appear in a request |
| Check without running; size before running | `sql.run` with `check_only`. Code asks the database for its estimate before any query on a large table and warns the bot when it is big, so the bot narrows first |
| Type mistakes | The read-only check (Appendix B) also reports a sum over text, or a date compared with a string, as a warning on the query |
| Where a figure comes from | When a query is kept, code reads the tables and columns it uses (sqlglot) and stores them in `kept.uses`. The details panel of an answer shows "comes from" |
| What uses a table or column | `read` on a table or column lists the kept queries, metrics and checks that use it |
| Where a table itself comes from | `dict_table.comes_from`, filled from the bank's catalogue where there is one, or told by a person. If nobody knows, the note says so |
| Correcting something others built on | When a kept query, metric or note is corrected, code finds everything built on it through `uses`, sets each to `recheck`, and tells the people who kept them. The bot offers to re-run them |
| Tie-out to a control total | A table note can name a control: a kept query or a control table that gives the official total. Code runs it next to any total over that table and attaches the difference to the result |
| Stored expectations | A kept query of kind `check`: it must return no rows, or a value within a range. It belongs to a table. Code runs the cheap ones whenever the table is used and all of them on a timetable; a failing check is a warning on every result from that table |
| Health of the load | Where the pipeline has a status table, `subject.settings` names it and code reads it on use: "last load failed" or "load still running" goes on the result |
| Tracked figures and timetables | `schedule` on a kept query or metric. Code runs it with no model call and stores each value in `kept_result`. A person can read the series in the notebook |
| Monitoring and alerts | The same timetable plus the history sign (3 standard deviations, compared with the same weekday). When a result trips it, code starts a run (`started_by = schedule`) so the bot looks one level deeper and writes a short note to the people in `notify` |
| Events | Dated notes on a subject (`memory.event_date`): a release, a holiday, a migration, a rule change. Code attaches the events near any date where a figure moved |
| Owners | `owner` on a table note and on kept items. When the bot is stuck on meaning, it says who to ask |
| Learning from how people already query | Where access to the database's query log is given, code reads the most common joins and writes them as noticed join notes with counts |
| One question across two sources | Each source is fetched as a named result and joined in the local DuckDB (a local `sql.run`, or `code.run`). The reply says the figures were joined outside the source and on what key |
| Refreshed pages | A kept answer with a chart on a timetable is a page that refreshes. Building a dashboard tool is not the aim; the bank's reporting tool stays |
| Is it getting better | A thumb on each reply (`feedback`). "Same result" means: same columns, same rows ignoring order, numbers equal to four significant digits. The thirty requests are re-run by code with this rule |
| A playbook for one subject | A subject can carry its own short "how we do this here" note in `subject.settings`, added to the playbook when that subject is attached |

### 11.2 UI tester

Most of this is the bot writing the right kind of Playwright script. Playwright already has the
feature in each case.

| What | How it is done |
|---|---|
| Suites, tags, order | A kept item of kind `suite`: a list of kept tests with tags and an order (set-up first). Made with `keep`. `script.run` takes a suite or a tag |
| Regression on every build | The suite is run against the new build; the reply is only what changed since the last build: newly failing, newly passing, still failing |
| Coverage | Worked out by code from the map: screens and controls that some kept test touches against all that are known. `read` on the application shows the "not covered" list |
| Cases to try | A helper, available inside scripts and `code.run` (no new tool), generates the edge values for a field from its type and limits (below, at and above a limit; empty; too long; wrong type; special characters; dates around month and year ends) and pairs of options that cover every two-way combination. The bot picks; the cases go in the script's table |
| A written test plan | For a larger job the plan is kept as a document: areas, cases, expected results, what is out of scope. A person can edit it before the bot starts |
| Test data set-up and clean-up | Every script has a before and an after. It creates what it needs under a prefix code generates for the run, and removes it at the end, through the screens or through the application's API where there is one. Each run records what it left behind. One clean-up script per application removes anything carrying the tool's prefix |
| Calling the API or the database inside a test | Playwright's request calls, in the script: for set-up, and to check that what the screen shows is what the API returns. Where a database connection is given, the helper package has a read-only query to check what a save really wrote |
| Two people at once (maker and checker) | One script, two browser sessions with different roles |
| Scripts that survive small page changes | When a step first runs, code records several ways to find its element (role and name, label, text, test id) in the file next to the script. When a script cannot find one, code tries the others and accepts only an exact single match. The run carries on, the result is marked `repaired`, and the script change is shown for approval. The stored description changes only after a run passes. A renamed control ("Confirm" became "Approve") is judged by the bot from the failure and proposed the same way. Pipeline runs can switch repair off |
| Things in the way | Per application, a short list of interruptions (cookie banner, time-out warning) and how to close each, kept as a shared helper every script calls |
| Flaky tests | A test that fails and passes on an immediate re-run with nothing changed is marked `flaky`. Flaky tests are listed apart; three in a row and it is flagged for repair |
| Known broken | A kept test can be marked `known_broken` with a note. It still runs, is reported apart, and is flagged the first time it passes |
| How it looks, against a baseline | Playwright's screenshot comparison in the script: fixed browser and window size, masks over parts that always change (dates, ids), a small tolerance. A person approves the baseline per screen. Differences go to `look` for the bot to judge |
| Canvas and unlabelled controls | `look` gives the point where the thing is; `act` clicks at that point; the script records the point and the picture |
| Accessibility | `inspect` runs an axe-core scan on each screen. A script walks the screen by keyboard only: every control reachable, order sensible, focus visible, nothing traps the keyboard. `look` checks contrast and text that is only a picture. Reported as accessibility findings, apart from defects |
| Phone and tablet sizes | Any script can be run at named device sizes with touch (Playwright devices). `look` checks the layout at each |
| Slowness | Code records load time and slow requests on every step. A screen much slower than its own history is an oddity. Many users at once is load testing and needs its own tool (11.4) |
| Basic access checks | A script tries every address in the map as each role and signed out, and reports any that open when they should not. Text typed into fields is checked not to come back as live markup. Real security testing is a specialist's job (11.4) |
| One-time codes, certificates, Windows sign-in | Code holds the authenticator secret and produces the code at sign-in. Client certificate, basic or Windows sign-in and proxy are browser settings code applies per application. The bot sees the names of secrets, never the values |
| Flows that send email or a text | A test mailbox or number the tool can read, where the bank provides one. Without it the bot stops at "message sent" and says so |
| Reports | A suite run produces a JUnit file and an HTML report. Pass rate over time comes from `kept_result`. A failure nobody has judged is shown as "not judged", not as a defect |
| Timetables and pipelines | `schedule` on a suite. A pipeline can start a suite run for a build through one address (`started_by = pipeline`). Failures go to the people in `notify` |
| Running many at once | Playwright workers. Each worker has its own data prefix so tests do not collide |
| Reaching the developers | `finding.draft` writes the finding in the tracker's format. Where a connection to the tracker is given, a person files it with one click. On the next build code re-runs the finding's script and adds "fixed" or "still there" |

### 11.3 Timetables

One mechanism for both bots. A `schedule` row names a kept item, when to run it, the parameters, and
who to tell. Code runs it with no model call. The model is started only when a result needs judging:
a sign tripped, or a test newly failed (`not_judged` until then). A scheduled run sees the contexts
of the notebook where the schedule was made (`schedule.notebook_id`).

### 11.4 Outside this tool

| Thing | Why |
|---|---|
| Load testing, penetration testing | Specialist tools and people; the bot can hand them its map and scripts |
| Desktop, Citrix and terminal screens | Web only. Playwright drives a browser, nothing else |
| Solving captchas | Not for internal test systems |
| Recording a person's clicks as a test; tests written in plain English | A kept test is a readable script the bot writes |
| Changing data, running pipeline jobs, database tuning advice | The analyst reads; it does not operate |
| Training a model on the bank's data | Memory and notes do that job |

## 12. Open decisions and what is not verified

| Decision | Who |
|---|---|
| Who may mark a column safe, give a go-ahead for dangerous actions, change a shared memory, and list which requests count as reads | Owner |
| Whether test environments hold only made-up data | Owners of those environments |
| How long evidence is kept | Records policy |
| Whether a person's own preferences follow them into a new notebook by default, or only when attached | Owner |
| Whether sums over hidden columns are allowed at all | Data protection owner |
| Whether date columns and low-count code columns (status, type, channel) can be used before a column list is approved | Data protection owner |
| Which embedding model is used for search by meaning (embeddings are agreed; the model has to be one the bank allows) | Owner |
| Whether a request that itself says "save" or "submit" counts as the go-ahead for those controls (the design says yes) | Owner |
| Whether the bots may run code they write (a locked-down Python sandbox for the analyst, browser scripts for the tester), and whether the model may be shown screenshots | Owner and security |
| Whether holding back change requests while exploring is acceptable for the applications under test | Owners of those applications |

- Nothing is built. Two trial runs were done with AI agents playing the bots from the playbook on
  made-up databases and websites (fifteen runs, one per case). They found the planted problems,
  reused attached notes and kept scripts, and reported a release's changes correctly. That is a
  feel for the approach, not a measurement.
- The reviews behind this were done by AI agents; no working analyst or tester has read it.
- The example exchanges in section 2 are the target, not observed behaviour.
- Whether a model listens and learns this well with this little structure is the main unknown. The
  thirty requests are how to find out.

## Appendix A. The map: when two pages are the same screen, and what the bot is shown

**Same screen.** Two pages are the same screen when both hold:

1. **Same address pattern.** Numbers, UUIDs and long hex strings in the address become `:id`. The
   query string is dropped, except keys listed for that application.
2. **Outlines at least 90% alike** (a starting value). Before comparing, changing text is replaced
   by patterns and repeated list rows are collapsed to one. Likeness is the share of lines that match.

A screen has **changed** when its likeness to the stored outline falls below the same mark, or an
element a kept script expects is missing. The role is recorded per element, so a screen is not
stored once per role.

**What the bot is shown, in three sizes**

The outline of the map, one line per screen. When it is too long it is grouped by area.

```
app: payments-portal  build: 2026.12.3  screens: 38  roles: maker, checker
screen:12 /payments       "Payments"        -> screen:13 screen:14
screen:13 /payments/new   "New payment"     -> screen:12 screen:14
screen:14 /payments/:id   "Payment detail"  -> screen:12
```

One screen:

```
screen:13 /payments/new "New payment" (seen build 2026.12.3, role maker)
  textbox "Beneficiary"  required
  textbox "Amount"       required
  combobox "Currency"    options: EUR, USD, GBP
  button "Submit"        -> screen:14   changes data
```

One route, worked out by code as the shortest path over `screen.leads_to`:

```
route screen:12 -> screen:14 as maker (3 steps, last passed 2026-12-09)
1 click button "New payment"                 screen:12 -> screen:13
2 fill  "Beneficiary", "Amount"
3 click button "Submit"                      screen:13 -> screen:14   changes data
```

Each screen stores the last build it was seen in. A screen never seen before is reported as not
tested, not hidden behind passing tests.

## Appendix B. The read-only check

Every query the analyst writes passes this before it runs, with sqlglot. It is a list of what is
allowed; a list of what is forbidden leaks.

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
            on_qualify=check_table_allowed)   # raises on an unknown column
```

The check is the same wherever the query runs. On the bank source, `dictionary_schema` holds the
source's tables and the connection is read-only as well. On the notebook's local DuckDB it holds the
earlier results and attached files. A query that names tables from both is refused with "fetch
first, then join locally". The `query()` helper in `code.run` goes through this same check. The
snippet has not been run.

## Appendix C. Coverage against Playwright's MCP tools

`act` and `observe` are our own wrappers on the Playwright library (section 6.2). This table is the
comparison: nothing the MCP server offers is left uncovered. Tool names are from the version read
for `FOUNDATION.md`; they may change between releases.

| Playwright MCP tool | Covered by |
|---|---|
| `browser_snapshot`, `browser_find` | `observe` (whole page, a part, or matching lines) |
| `browser_navigate`, `browser_navigate_back`, reload | `act` |
| `browser_click`, `browser_hover`, `browser_drag`, `browser_drop` | `act` |
| `browser_type`, `browser_fill_form`, `browser_select_option`, tick and untick | `act` |
| `browser_press_key` | `act` |
| `browser_file_upload` | `act` |
| `browser_handle_dialog` | `act` |
| `browser_tabs` | `act` |
| `browser_wait_for` | `act`; code also waits for the page to settle after every step |
| `browser_take_screenshot` | Taken by code on every step; `look` shows one to the model |
| `browser_console_messages`, `browser_network_requests`, `browser_network_request` | Recorded by code on every step; `inspect` shows them |
| Cookies, local and session storage; `browser_storage_state` | `inspect` to read; sign-in state is saved and restored by code |
| `browser_verify_element_visible`, `_text_visible`, `_list_visible`, `_value` | `verify` |
| `browser_generate_locator` | The Playwright line each `act` returns, and the recorded alternatives next to a script |
| Downloads (Playwright download event) | `act` returns the downloaded file; `verify` checks its name, type and contents |
| `browser_evaluate`, `browser_run_code_unsafe` | `script.run` |
| `browser_route` and friends, `browser_network_state_set` (fake responses, offline) | `script.run` |
| `browser_resize`, `browser_emulate_media` | `script.run` at named device sizes (section 11.2) |
| `browser_pdf_save` | `script.run` |
| Tracing and video | Code keeps a trace as evidence for every run; video through `script.run` |
| Mouse by coordinates (`browser_mouse_*_xy`) | `act` clicks at a point that `look` gave, for a canvas or a control the outline cannot reach; other mouse moves through `script.run` |
| Recorder, highlight, annotate, resume | Not used; they are for a person at the keyboard |

Not in Playwright's MCP server and added by this design: `search`, `read`, `remember`, `forget`,
`plan`, `keep`, `look` across builds, `replay`, `finding.draft`, the health line, the map, the guard and
go-ahead.

