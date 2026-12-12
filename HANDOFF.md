# Two bots: UI tester and Data analyst

This document is the whole context for the work. Read it top to bottom. It describes two specialist bots,
the tools each has, how each works, how each stores what it learns, and how people give them context to
work from.

## Read this first

- **Scope: features, not screens.** The work is the two bots and what sits under them. There is no
  screen redesign. The bots are reached through whatever chat or agent screen the target repository
  already has; add only what a feature cannot work without (section 4.6).
- **One bot at a time, in a notebook.** A person works in a notebook. A notebook belongs to one bot.
  The person attaches context to the notebook and the bot picks it up. There is no job that runs both
  bots; one bot's work reaches the other only by being attached as context (section 3).
- **Two bots now:** the UI tester and the Data analyst. A Process analyst and a Log investigator were
  designed and are parked (section 11.4). Do not plan them.
- **This was designed in another repository.** The target repository forked from it long ago and the two
  have since gone separate ways. They cannot be connected, so these files are everything.
- **The target has work of its own that the designers never saw,** including data processing on DuckDB
  and its own custom agents. This document is a design to take the best of and fit to the target, not a
  specification to impose.
- **Nothing here is built or tested.** The upstream source paths and numbers come from reading
  open-source code without running it. Table shapes are proposals.

### Instructions for the agent doing this work

**Your job is to plan, not to build.** The output is one file, `CONVERSION-PLAN.md`, in the target
repository. Do not change code. Building starts only if the person asks for it after reading the plan.

| Step | Do | Read |
|---|---|---|
| 1 | Understand what is being built and the rules | Sections 1 to 6 |
| 2 | Understand each bot in full | Sections 7 and 8 |
| 3 | Understand how they combine, run on a schedule, and grow | Sections 9 to 12 |
| 4 | Study the target repository, above all its DuckDB data processing and its custom agents, and write the plan | Section 13 |
| 5 | Show the plan to the person and stop | |

Five rules:

1. **Take the best of both.** For every job, compare what the target has with what this design proposes
   and plan the better one, or a merge. Neither wins by default.
2. **One way of doing each job.** Whatever is not chosen is removed. No adapters between parallel
   systems, no feature switches, no dual writes.
3. **No backward compatibility and no dead code.** Whatever is superseded is deleted in the same piece of
   work: source, tables, routes, tests, configuration.
4. **Keep it simple and keep the architecture clean** (section 13.4). Cover the whole design in the plan,
   each part in the plainest form that is correct. Do not add what this document does not ask for.
5. **Record every choice** with a one-line reason.

### The files

| File | Read |
|---|---|
| `HANDOFF.md` | In full. About 17,000 tokens |
| `OVERVIEW.md` | Plain-language summary, open decisions, and where each topic is documented |
| `RECIPES.md` | The written procedures each bot follows: six per bot plus a general one |
| `VALIDATE-DATA-ANALYST.md`, `VALIDATE-UI-TESTER.md` | Independent reviews of the design: ten requests walked through each, scores, ranked fixes |
| `ROLE-DATA-ANALYST.md`, `ROLE-UI-TESTER.md` | The whole job a skilled person does in each role, checked activity by activity against the design. `DESIGN.md` section 0 is built from these |
| `PERSON-DATA-ANALYST.md`, `PERSON-UI-TESTER.md` | Earlier, narrower profiles (issue tracking; regression). Kept for the day-in-the-work scenes and habits |
| `DESIGN.md` | **The current design. Section 0 is what to build** and wins over this file where they differ: two general roles, parts, tools, recipes, work lists, how the model is fed, storage and retrieval. Sections 1 to 3 compare with Genie, Cortex Analyst, WrenAI, Momentic, Datadog and Playwright |
| `FOUNDATION.md` | Read second. Per open-source tool: how it implements each mechanism, and whether we use, copy or rebuild it; build order per bot |
| `research/ui-tester-tools.md` | Only when planning the UI tester in detail: section 2 (how Playwright and others work, with source paths) and "To replicate" at the end |
| `research/data-analyst-tools.md` | Same, for the Data analyst |
| `research/established-tools-overview.md` | Optional background with links, including monitoring tools and agent platforms |
| `later/` | **Out of scope.** Screen mockups, screen source and Process analyst research from the wider design. Do not plan from these |

---

## 1. What is being built

Two bots inside a bank project. Each has one role, a fixed set of tools, and its own stored knowledge
that grows as it is used.

| Bot | Works on | Typical requests |
|---|---|---|
| **UI tester** | A web application | Walk and document a flow · propose and keep tests · run kept tests · say what changed since a build · reproduce a reported problem |
| **Data analyst** | A dataset: tables in a database, in DuckDB, or an uploaded file | Answer a question · explain a changed number · save and version a query · a weekly figure with an alert · document a dataset |

A person uses one bot at a time. What one bot has stored can be attached as context for the other
(section 9).

### 1.1 Three layers

| Layer | Who makes it | Fixed or adaptive |
|---|---|---|
| **Role** | Platform team | Fixed: the tools, the shapes of stored data, the guards |
| **Context and knowledge** | People add it; the bot proposes more as it works; a person keeps it | Adaptive: this is how a bot learns what a project is about |
| **Recipes** | Platform team ships some; a project saves its own | Adaptive: a named way of doing a recurring job. A recipe steers; it does not permit |

- A request inside the role is attempted whether or not a recipe matches.
- A request outside the role is declined, with a pointer to the bot that can do it, if one exists.
- A new question, a new recurring job, a new project or new context needs nothing from the platform
  team. A new tool, a new shape of stored data or a new bot does.
- One bot definition serves every project. What differs per project is its context and what it has
  learned. Nothing learned in one project reaches another unless the platform team promotes it.

### 1.2 What a bot works on: subjects

A subject is the long-lived thing the work is about: one web application or one dataset, in one
environment (test or production). Tests, saved queries, knowledge and schedules belong to a subject. A
request has one main subject and may name extra ones (for example an uploaded file beside a dataset).

The stored knowledge belongs to the kind of system, not to the bot. If a second bot later works on web
applications, it shares the UI tester's map.

### 1.3 What it will not do

1. Act on production: release payments, key in data, raise tickets.
2. Give judgements such as "compliant" or "top risks". It gives counts, differences and evidence.
3. Read anything not given to it as context or registered in the project.
4. Run both bots in one job. A notebook has one bot.
5. Answer with no data or definition behind it. It asks or declines.
6. Free-form writing, advice or open research.

### 1.4 Capability target

About 80% of what a bank team uses day to day from AI test tools and AI data tools. Build on engines, do
not rebuild them: Playwright drives the browser; the bank's databases and DuckDB run the SQL; the target's
scheduler schedules.

---

## 2. Rules every bot follows

| Rule | Meaning |
|---|---|
| Every statement has a source | Computed (a result cell), quoted (a matched span of text), observed (a page check) or chosen (one value from a fixed list, evidence beside it). There is no free-text claim |
| The model never computes | Numbers, comparisons and differences are produced by the platform. Free text may only reference values, for example `{run:12.total}`. Any other digit is rejected, except dates and ids copied from the request |
| Output is drawn, not written | A result is fields filled from sources; wording comes from templates. Raw model text is never shown as a finding |
| Draft until kept | Whatever a bot writes is a draft. A person keeps it. Kept things re-run without the model |
| Three classes of tool | Read; write to our own store (always a draft); act on another system. An acting tool only creates a proposal; a person approves and the platform carries it out once |
| Bounded results | Every tool result has a first page, a total, a "cut off" flag and a handle to the rest |
| One checkpoint | Every tool call passes through one place that checks the tool belongs to the role, applies caps, budgets and masking, and logs the step |
| Only current entries are read | Discarded, disputed and out-of-date entries are excluded in the query itself on every read path, never by an instruction to the model |
| Sensitive data is masked | Columns marked sensitive are masked before any row reaches the model. Secrets are typed by the platform by name and removed from all evidence |

---

## 3. Context: what you can give a bot

A person gives a bot pieces of context, and the bot works from them. This is the main way a bot is
pointed at a job without anyone writing code. The shapes below are a proposal; fit them to what the
target already has.

### 3.1 Kinds of context

| Kind | Example | Stored as | How the bot uses it |
|---|---|---|---|
| **A system** | A database connection, a DuckDB dataset, a site address with its environment | A source on the project; a subject is built on it | Its tools act on it |
| **A file** | A CSV, a spreadsheet, a PDF handbook, a requirements document | The original in the file store. Tabular files are loaded as a table (DuckDB suits this). Text files are split into sections by heading, each with its position | The Data analyst queries a table file as an extra subject. Either bot can search and quote a text file |
| **A note or instruction** | "Refunds over 500 need approval." "Always exclude test accounts." | A knowledge entry with a trigger description | Retrieved into the prompt when the request matches the trigger |
| **A definition** | What "failed call" means; what code 7 means | A metric definition or a column dictionary entry (section 8.3) | Found through the catalogue; the platform enforces it |
| **An example** | A question with its correct SQL; a walk through a flow recorded by a person | A verified example (8.3); a flow (7.4) | The starting point for similar requests; replayed without the model |
| **How to get in** | How to sign in as a clerk or a supervisor; how to create a test account | A sign-in recipe or test data recipe (7.4), stored encrypted | The platform runs it. The model never sees or writes a sign-in |
| **A bot's own store, or a part of it** | The site map of an application; one path walked through it; the documented schema of a dataset; a past result | Not copied. A reference to the store or a part of it, at a version (section 3.5) | The bot is given a compact view and can open any part by handle. Either bot can receive the other's store this way |
| **A kept thing, for this notebook** | "Work on this saved query" or "this test" | A handle on the notebook | Put in the first prompt; narrows which recipes fit |
| **A link between things** | "Refund amount" is column `refund_amount` and the field "Amount" on the refund screen | A business-thing entry listing each place the thing appears | Lets one bot's result be used by the other (section 9) |

### 3.2 What every piece of context carries

| Field | Meaning |
|---|---|
| Scope | This notebook, this subject, or the whole project |
| Basis | **Stated** (a person said so), **observed** (read from the system; the evidence is a run id or a file hash), or **assumed** (the bot inferred it; shown as assumed until a person confirms). An assumed entry cannot feed a scheduled check |
| Trigger | A short description of when it applies, used for retrieval |
| Who and when | Who added it, when, and for which environment |
| Version | A replaced entry is kept with the dates it was valid, not overwritten |
| Review date and owner | Optional. A lapsed review date suspends the checks that depend on the entry |

Rules:

- A person can add context at any time, before or while working in a notebook.
- A bot can propose context as it works (a column meaning, a new screen, a rule it found in a file). It is
  a draft until a person keeps it.
- A new entry on the same matter must replace or dispute the old one. Disputed entries are not used.
- Credentials, personal data and account numbers are blocked from being saved as notes.
- Replacing a file flags everything that was built on the old one.
- When a statement is quoted from a text file, the platform checks that the quote matches the stored
  text exactly (after normalising spaces and case) and that any value stated appears inside the quote.

### 3.3 How context reaches the model

1. Context is not all loaded. Before the first step, the platform searches the request against the
   project's context and puts the hits in the prompt, each as a short line with a handle.
2. The outline of the subject (what is kept, what is known) comes with "shown X of Y" on anything cut off.
3. During the run the bot can search for more and read an item in full.
4. Anything attached to the notebook is always included.

### 3.4 Tools for context (shared by both bots)

| Tool | Does | Class |
|---|---|---|
| `context.search` | Finds notes, files, definitions, examples and links matching a query. Top 10 with "10 of N" | Read |
| `context.read` | One item in full; for a text file, the chosen sections with their positions; for an attached store, the part named by its handle, within a size budget | Read |
| `context.propose` | Drafts a new note, definition, link or correction, with its evidence and basis | Draft |

### 3.5 Attaching a bot's store as context

Each bot keeps what it learns in a store shaped for its kind of work: the UI tester a map of the
application and the paths walked through it, the Data analyst a model of the dataset. Those stores are
themselves context. A person can attach a whole store or one part of it to a notebook, whether the store
belongs to that notebook's bot or to the other one.

**What can be attached.**

| Bot | Part | What the model is given |
|---|---|---|
| UI tester | The site map | Screens and states as a tree with counts, "shown X of Y" |
| UI tester | A path walked through the site | The ordered steps: state, action, resulting state, with the element used at each step |
| UI tester | A flow or a test | The named path, what must be true before it starts, its checks |
| UI tester | One screen or state | Its elements with roles and names, who can see them, what leads in and out |
| UI tester | A run | Per step: passed or failed, what healed, evidence ids |
| Data analyst | The dataset model | Tables with one line each, metric names, how much is documented |
| Data analyst | A table | Columns with meaning, codes, join paths |
| Data analyst | A metric or a saved query | Its definition, version, what depends on it |
| Data analyst | A result | Row total, first rows, column totals, data date; the rest by handle |

**What every store must provide so it can be attached.** This is the contract a store meets; it is what
makes the stores efficient to hand to a model.

| Requirement | Meaning |
|---|---|
| Addressable parts | Every part has a stable handle: a screen, a state, a path, a table, a column, a run |
| A compact view with a size budget | A renderer that fits the part into a stated number of tokens and says what it left out |
| Open by handle | The bot can ask for any part in more detail, one level at a time |
| A version or "as of" | An attachment is pinned to a version, or follows the latest. The view says which, and flags when the store has moved on |
| Stored once | An attachment is a reference. Nothing is copied into the notebook |
| A sameness rule | The store can tell whether two things are the same thing (the same screen, the same metric), so parts are not duplicated |

**How a walked path is stored.** A path is stored as an ordered list of transition ids, not as copies of
pages. Screens, states and elements are stored once in the map and shared by every path that crosses
them. Each step keeps only what was particular to that walk: the value typed, which locator worked, the
snapshot file and how the page settled. A flow is a path a person has named and kept. So a hundred walks
through the same ten screens cost a hundred short lists, not a hundred copies of ten pages.

**Using the other bot's store.** When a part of one bot's store is attached for the other bot, it
arrives read-only in the same compact view. The links between things (section 3.1) say how the two
relate: the "Amount" field on the refund screen is the column `refund_amount`. Without such a link the
receiving bot can read the part but must ask before treating two things as the same.

### 3.6 Notebooks and version control

"Notebook" is the name used here for the unit a person works in. Map it onto whatever the target already
has (a notebook, a chat, a session); do not add a second concept beside it.

- **One notebook, one bot.** The bot is chosen when the notebook is created and does not change. To use
  the other bot, the person opens another notebook.
- **A notebook holds:** its bot, its main subject, its attached context, its requests and runs, and the
  drafts those runs produced.
- **Attaching.** The person picks from: project context (notes, files, definitions, links), parts of this
  bot's stores, and parts of the other bot's stores. Each attachment is a reference with a mode: pinned
  to a version, or following the latest.

**Everything that can be attached is under version control.**

| What | How it is versioned |
|---|---|
| Notes, definitions, links, files | Each change is a new version; the old one stays with the dates it was valid |
| A bot's stores (site map, paths, tests, metrics, column meanings, saved queries) | Kept things with numbered versions; a draft is a version not yet kept; keeping moves the live pointer and undo moves it back |
| A notebook's attachments | A log of what was attached, replaced or removed, by whom and when |
| A run | Records the exact versions of every attachment it was given, so any past answer can be explained |

Rules that follow:

- A pinned attachment never changes under the person. When the thing it points at gets a newer version,
  the notebook shows "v3 available" and what changed; moving to it is one recorded act.
- A following attachment always reads the latest kept version. The run still records which version that was.
- Two versions of any attachable thing can be compared, and an earlier one restored.
- "What did this notebook know on a given date" is answerable from the log.
- Removing an attachment does not delete the thing; it only stops this notebook reading it.

```sql
notebook(id, project_id, bot, subject_id, title, created_by, created_at)
notebook_attachment(id, notebook_id, kind,        -- note | file | definition | link | store_part | kept_thing
        target_id, part_handle,                   -- what is attached, and which part of it
        mode,                                     -- pinned | following
        pinned_version, added_by, added_at, removed_by, removed_at)
```

---

## 4. How a request runs

### 4.1 The flow

1. A person types a request in a notebook. The notebook already fixes the bot, the subject and the
   attached context.
2. **Routing** only picks a recipe, if one fits: the subject and any attached kept thing narrow the
   choice; a word search over recipe aliases and example requests gives 3 to 5 candidates; a small
   model picks one or asks. No matching recipe is fine: the request runs on the role's general guidance.
3. If the request needs something only the other bot can do, the bot says so and names what to attach
   or which notebook to open. It does not call the other bot.
4. A run is created and queued. A worker picks it up and runs the loop.
5. The run ends with a typed outcome. Anything written is a draft the person can keep.

Work starts in three ways: a person asks, a schedule fires, or an event arrives (a file lands, a kept
thing goes stale). All three create the same kind of run.

### 4.2 The loop

```
claim run
build prompt
repeat until finish, budget spent, or cancel:
    model proposes one tool call
    checkpoint: tool in role? arguments valid? budget left?
    write step (started)
    run tool        -> full result to the file store, bounded summary to the model
    write step (finished, tokens, result handle)
    publish event
finish(parts[]) -> outcome, drafts, proposals
```

- Budgets (steps, minutes, tokens) come from the recipe or the role default: 15 steps for a question, 60
  for a site walk. Checked on every step.
- A rejected digit gets one retry with the reason, then the run ends as partial.
- The same failed action repeated is detected over the last 20 actions. The final turn is reserved for
  `finish`.
- A run that stops at its budget ends as "partial, continue", with a resume token.
- No run state lives in worker memory. After a crash the run is rebuilt from its steps; a finished tool is
  never run twice, and an acting tool carries a key so it runs once.
- Waiting for a person is a stored state. Approval resumes the run as a new step.

### 4.3 What the model is given, in order

1. The role: its guidance, rules and tool descriptions. Stable, so it can be cached.
2. The recipe, if one matched.
3. The outline of the subject and the retrieved context (section 3.3).
4. Recent steps. Only the latest result in full; older steps shrink to one line; results stay as handles.

A 40-step site walk that resends its history costs hundreds of thousands of input tokens, so handles and
shrinking are not optional.

### 4.4 Ending a run: `finish(parts[])`

| Part | Meaning |
|---|---|
| `answer` | A result with its source, data date and the definition used |
| `explain` | A definition or a quoted passage; no run needed |
| `open` | Open an existing kept thing |
| `track` | A finding to follow |
| `build` | A draft: query, test, flow, table, check |
| `run` | A kept thing was run; here is the result |
| `clarify` | A question back, with options |
| `refuse` | What was looked for and not found, or why it is outside the role |
| `partial` | Stopped early; what was covered; continue |

After any run, the possible next steps are computed from what was produced and what accepts it. No model
decides this.

### 4.5 What is recorded

For every run, and never deleted: who or what started it, the role and recipe version, the model, the
versions of the context it was given, connection and environment, each tool call with inputs and a result
summary, the source of each statement, what a person kept or approved, and what was declined. When a bot
is blocked because a tool or connection does not exist, it records what it needed; those go to one queue
for the platform team.

### 4.6 The interface (no screen redesign)

Reuse the target's existing chat or agent screen. The backend needs these calls, whatever they are named:

| Call | Purpose |
|---|---|
| Create a notebook; attach, replace, pin or remove context | Section 3.6 |
| Send a request in a notebook | Text in; a matched recipe, or options, out |
| Start a run; cancel; continue | Continue covers both a partial run and an answer to a question |
| Stream or poll a run | Step started, step finished, waiting for a person, outcome |
| Keep or discard a draft | Moves the live version |
| Approve or reject a proposal | An action, a link between things |
| Add, list, replace, dispute context | Section 3 |
| List kept things, runs, checks | For whatever list views the target has |

The existing screen needs only to show: the outcome parts, a way to keep or discard, a way to approve,
and a way to attach context. Anything beyond that is out of scope.

---

## 5. Shared storage

### 5.1 One envelope for every kept thing

| Table | Holds |
|---|---|
| `objects` | id, type, project, subject, owner, pointer to the live version, health (ok, needs review, stale) |
| `object_versions` | Never edited after writing: number, parent version, state (draft, kept, discarded), payload, fingerprint, the run that created it, the recipe version |
| `links` | From a version to an object, pinned to a version or following the live one, with the part used (column, element, file section), a type, and the far end's fingerprint so a change makes the link "suspect" |

What this gives every type without extra code: a draft is a version in state draft; keeping moves the live
pointer and undo moves it back; "what depends on this" is one query; "v3 available" means the pinned
version is not the live one.

- **Needs review:** a source the thing reads has changed.
- **Stale:** something it was built from has a newer version.

### 5.2 Other shared tables

| Table | Holds |
|---|---|
| `subjects` | Project, kind (web application, dataset), the sources it is built on, environment |
| `context_items` | The notes, files, links and other context of section 3, with scope, basis, trigger, owner, validity dates |
| `notebook`, `notebook_attachment` | Section 3.6. A notebook is also the thread that carries earlier results forward |
| `runs` | Notebook, role, recipe version, trigger (person, schedule, event), status, budget, progress, outcome parts, the manifest of section 4.5 |
| `run_steps` | One row per model call or tool call: tool, arguments, result summary, result handle, tokens, error. Append-only, written before the tool runs |
| `proposals` | Actions and links awaiting a person |
| `recipes`, `recipe_versions` | Shipped with a role, or saved by a project with its own settings |
| `checks`, `check_results` | Scheduled checks (section 10) |

Each bot adds its own tables for bulky, searchable internals (sections 7.4 and 8.3). Definitions and
examples from section 3 live in those tables, not in `context_items`.

### 5.3 Files and lifetimes

Full tool results, screenshots, traces and original files go to a file store; the database holds a
summary and a path. Query results may live in DuckDB instead.

| Kind | Kept for |
|---|---|
| Drafts | 30 days |
| Notebooks | Until deleted by a person |
| Run steps | 90 days |
| One-off result rows | 7 days |
| Result rows of kept queries | 30 days |
| Trend points, alert snapshots, anything kept | Until discarded |

- A run is evidence, not a kept thing. When a person keeps a run, a `result` object is created that
  points at it and the run is exempt from deletion.
- Two people on one subject: two drafts from the same parent are allowed; the second keep shows the
  difference and asks.
- Every row carries a project id. Everything carries a version stamp: payload shape, fingerprint method,
  recipe, tool.

---

## 6. Shared tools

| Tool | Does | Class |
|---|---|---|
| `finish(parts[])` | Ends the run (section 4.4) | — |
| `context.search`, `context.read`, `context.propose` | Section 3.4 | Read, read, draft |
| `finding.report` | A finding with expected, actual, steps and evidence | Draft |
| `sample.draw` | Picks items from a result with a recorded seed, optionally by group | Read |
| `table.*` | Generic tables. Reads capped at 50 rows. The model adds rows only by copying a result or with text a person typed | Draft |

---

## 7. UI tester

### 7.1 The four parts

| Part | For the UI tester |
|---|---|
| What the model sees | An accessibility snapshot of the page with element handles |
| What is stored and grows | The application map: screens, states, element fingerprints, transitions, flows |
| What runs without the model | Playwright replay of stored steps |
| The scheduled check | A kept test with retries and alert rules |

### 7.2 What the model sees of a page

- Built from Playwright's own snapshot for AI (`page.ariaSnapshot({mode:'ai'})`); the handle is resolved
  back to an element with `page.getByRef()`. Neither needs writing.
- Up to 80 elements as `{handle, role, name, value, enabled, states}`, with "shown X of Y". Tables arrive
  as header, five rows and a count.
- Three ways to narrow: scope to a container, limit depth, find by text.
- A handle is valid for one observation only. An older handle is rejected.
- No picture is sent to the model. One is stored as evidence.
- The bot never clicks from memory. The map says where to go and what to expect; the live page is read
  before every action.

### 7.3 Tools

| Tool | Parameters | Returns | Class |
|---|---|---|---|
| `session.start` | role, environment, second role (optional) | Session, build seen, landing verdict (ok, sign-in page, error), first observation, page header with console errors | Read |
| `page.observe` | scope, depth, find, since last | Matched screen and state, elements, any open dialog or file chooser, snapshot id | Read; the platform updates the map |
| `page.act` | handle, verb (click, fill, press, select, check, hover, upload, drag), value or secret name | What changed, resulting state, which locator worked, whether it healed, how the page settled, downloads | Recorded as a transition |
| `page.fill_form` | fields with values or secret names | Per-field result; one settle at the end | Recorded |
| `page.dialog` | accept, text | Resulting state | Recorded |
| `page.wait` | text, text gone, state, seconds (30 at most) | Met or not | Read |
| `page.check` | kind (visible, text, value, list, address, attribute, download, snapshot template), expected, soft | Pass or fail computed by the platform, actual value, evidence id | Recorded as an assertion |
| `page.logs` | console or network, filter | Rows with "shown X of Y" | Read |
| `nav.goto` | a known state or flow | The platform replays the known route, checking each step; where it stopped | Read |
| `site.outline`, `site.get` | — | The map, with "shown X of Y" | Read |
| `data.setup` | recipe name, generated values | Named values; cleanup registered | Test data |
| `flow.save` | — | A flow built from the logged steps, not retyped | Draft |
| `test.save` | — | A test; its checks come only from `page.check` | Draft |
| `test.run` | tests, environment, role, mode (strict or heal) | Per test: passed, flaky, failed or quarantined; cause category; heals; trace ids. No model | Run |
| `diff.get` | since a date, build or baseline; or two runs | Elements and states added, removed, renamed; tests affected; first step that diverged | Read |
| `visual.check` | state, masks | Pass, difference ratio, image ids. Pixels never go to the model | Read |
| `finding.report` | shared | | Draft |

Rules in the tool layer:

- **Blocked state.** While a dialog or file chooser is open, every other tool returns a fixed error naming
  the tool to call.
- **Settle.** One rule for "the page is ready" after each action: a short pause, then navigation load up to
  10 seconds, then pending requests up to 5 seconds. The result says which ended the wait.
- **Secrets.** The platform types secret values by name. They are removed from every tool result, trace
  and screenshot; password fields are masked before a picture is taken.
- **Sign-in.** A person records the sign-in recipe and test data recipes once. The model never writes a
  sign-in. Up to two sessions per run, for maker and checker.
- **Purpose comes from the recipe, not from new tools.** Production validation is the same toolkit with
  fill and submit removed.
- **Assertions.** Role and name checks, and snapshot templates for the stable part of a screen. Exact
  values only where the value is the point.
- **Evidence.** A real Playwright trace for every failure and every saved flow.
- **The map is written by the platform.** The model has no tool that adds a screen or an element.

### 7.4 What is stored

| Store | Fields |
|---|---|
| `screen` | Route pattern, skeleton of the main region (roles and structure only), noise rules for this site |
| `state` | A screen plus what is open (dialog, tab, wizard step) and the kind of data (empty, filled, error) |
| Views per context | Which elements exist for which sign-in role and feature flag |
| `element` | Role, name, label, placeholder, test id, text, landmark path (enclosing region and heading), nearby text, CSS and XPath as last resort, pinned attributes, last build seen |
| `element_locator` | Kind, selector, score, hits, misses, last passing run |
| `transition` | From state, action, to state, conditions; one action may have several results |
| `path`, `path_step` | A walk through the site as an ordered list of transition ids, plus per step only what was particular to that walk (value typed, locator used, snapshot file). Nothing from the map is copied |
| `flow` | A path a person named and kept, and what must be true before it starts |
| `test`, `test_step` | Where the expected result came from (requirement, a person's decision, only observed). Per step: element fingerprint, verb, value reference, assertion, soft or not. The step list is the source of truth; Playwright code is generated from it for running and reading |
| `heal_event` | Run, step, failed locator, used locator, match level, unique or not, who accepted it |
| `auth_state` | Role, environment, stored sign-in state, when captured, expiry; encrypted |
| Sign-in and test data recipes | How to sign in as each role; how to create and clean up data; leased so parallel runs do not collide |
| `baseline`, `baseline_image` | The approved reading of each state; pictures per browser, viewport and masks |
| `quarantine`, flaky list | Tests and regions known to be unstable |
| Files per run | Playwright trace, one accessibility snapshot per step, console log, downloads |

**Same screen or a different one.** A screen is its route pattern plus the skeleton of its main region.
Noise listed for the site (dates, counters, ids) is stripped first. Matching is by similarity with a
threshold. Sign-in and error pages are recognised first and kept out of the comparison.

**Healing.** A fallback locator is used only if it matches exactly one element and the pinned attributes
agree. It is recorded as a heal. Updates to the element model are held as pending during a run and promoted
only if the whole run passes. The model is kept per environment and release branch. A kept test is never
edited silently. In strict mode (release pipelines) a step fails instead of healing.

### 7.5 How it executes

1. **Explore (model).** Start a session, observe, act, observe. The platform journals each action as
   fingerprint, verb, value and generated code, and updates the map.
2. **Plan (model, optional).** A readable plan: suites, tests, steps with what to do and what to expect.
3. **Keep.** `test.save` builds the step list from the journal. A test must replay three times with fresh
   data and no model before it can be kept.
4. **Run (no model).** Per step, locators are tried in score order under the healing rules.
5. **Retry.** Once in a fresh browser context; anything still failing runs again alone.
6. **Triage (model, bounded).** Inputs: the failed trace, the last passing run, the build difference.
   Output is one category: product change, test out of date, flaky, environment, test data. Triage is
   skipped when at least 20 tests and half the run failed (the site is down, not the tests).
7. **Promote.** After a full pass only: element updates, locator counts, new baselines.

### 7.6 Knowing the application changed

| Layer | When | What |
|---|---|---|
| 1 | Every step | Which build; did we land on sign-in or an error page; wait for settle; compare structure with a tolerance |
| 2 | On drift or failure | Compare with the baseline in detail; try the next locator; retry once |
| 3 | On a schedule or before a release | Visit every known state for every role; picture comparison with a fixed browser and masked regions |

### 7.7 Scope

In: same-origin frames, a single popup, upload from fixtures, download as "file arrived", one-time codes
from an authenticator, console and network errors on a finding, a hook a release pipeline can call, API
checks beside screen checks, an accessibility scan (one tool), pass rates over time.
Out: cross-origin frames, canvas and PDF viewers, SMS or push codes, captcha, waits over 30 seconds,
infinite scroll, a browser matrix, native mobile, load testing, free exploration of an unknown site.

A site never seen before is handled by a "map this site" recipe: a person records sign-in and one walk.

### 7.8 What is reused and what is written

| Reused from Playwright (Apache-2.0) | Written by us |
|---|---|
| Snapshot for AI and element references | The stored application map and state identity |
| Tracing and the trace reader | The several-locators fingerprint (adapted from Playwright's internal selector scorer) |
| Stored sign-in state | Healing rules, pending-then-promote, heal log |
| Screenshot comparison with masks | Step list as source of truth, with code generation |
| Snapshot-template assertions | Triage, quarantine, circuit breaker |

Playwright's own healer edits test code and has no stored element model. Stagehand's reviewable cache and
browser-use's replay were removed in their current versions. So the map and healing are our work.

### 7.9 Build notes: how to implement each part

Source paths are inside the Playwright repository unless stated. They were noted from a reading of the
source, not confirmed by running it; check them against the version you install.

**Reading a page.**

| Build | How | Pull from |
|---|---|---|
| Page as text | `page.ariaSnapshot({mode:'ai'})` returns YAML, one line per node: `- role "name" [state] [ref=e12]: text`. Use the JSON form to build the element list | `injected/src/ariaSnapshot.ts`, `isomorphic/ariaSnapshotRenderer.ts` |
| Handles | Playwright reuses a ref across snapshots while role and name are unchanged. Ours is stricter: handle = (observation id, ref), rejected unless the observation is the latest | `computeAriaRef` in the same file |
| Handle to element | `page.getByRef(ref)`, which is `locator('aria-ref=' + ref)` | `client/page.ts` |
| Frames | Child-frame refs carry a prefix (`f1e2`); the snapshot splices each frame under its `iframe` node | `server/page.ts` |

The research says these calls are public in Playwright 1.66. Confirm for the installed version and
language binding before relying on them.

**Settle rule after every action.** Wait 500 ms. If a navigation started, wait for `load` (10 s cap).
Otherwise wait for the document, script, xhr and fetch requests the action started (5 s cap). Then settle
once more. Return which branch ended the wait. Pull from `tools/backend/utils.ts`, `waitForCompletion`.

**Blocked state.** While a dialog or file chooser is open, every tool except the dialog and upload tools
returns a fixed error naming the tool to call. Pull from `tools/backend/tool.ts`, `defineTabTool`.

**The site map as tables.**

```sql
app(id, project_id, name, base_url, environment)

screen(id, app_id, route_pattern,          -- /accounts/:id/refund
       skeleton_yaml,                      -- aria tree of the main region: roles and structure only
       noise_rules jsonb, title, first_seen_build, last_seen_build)

state(id, screen_id,
      open_kind, open_name,                -- dialog | tab | wizard_step | none
      data_kind,                           -- empty | filled | error
      baseline_snapshot_file, baseline_version)

element(id, state_id, role, name, label, placeholder, test_id, text,
        landmark_path,                     -- "main > region 'Refund' > heading 'Amount'"
        nearby_text, frame_path, static_attributes jsonb,
        pinned_attributes jsonb,           -- must match before a heal is accepted
        stable_hash, last_seen_build, status)      -- live | pending | gone

element_locator(element_id, kind,          -- testid | role_name | placeholder | label | alt | text | title | css_id | css | xpath
        selector, score, hits, misses, last_ok_run)

element_context(element_id, signin_role, feature_flag)   -- who sees it

transition(id, from_state, element_id, verb, to_state, condition, times_seen)
           -- one action may have several rows: success, validation error

path(id, app_id, run_id, signin_role, build, started_at,
     transition_ids int[])                 -- a walk: references into the map, nothing copied
path_step(path_id, n, transition_id, value_ref, locator_used, settled_by, snapshot_file)

flow(id, app_id, name, preconditions jsonb, path_id)      -- a path a person named and kept
```

Never store a row per element per run. Keep current elements and a change log.

**Telling screens apart.**

1. Recognise sign-in and error pages first and stop.
2. Reduce the route to a pattern (ids become `:id`).
3. Take the snapshot of the main region and strip names and text, leaving roles and nesting: the skeleton.
4. Replace noise with patterns: UUIDs, sizes, durations and any number of two or more digits. Pull from
   `convertToBestGuessRegex` in `ariaSnapshotRenderer.ts`.
5. Same route pattern and skeleton similarity above a threshold is the same screen. The similarity
   measure was never fixed. Start with overlap of role-path sets and tune the threshold on 30
   hand-labelled pages.

**Locator candidates and scores.** Playwright's selector generator returns only its best selector and is
internal, so copy and adapt its candidate builders to keep every candidate. Lower is better:

| Candidate | Score |
|---|---|
| Test id | 1 |
| Other `data-test*` | 2 |
| Role with name | 100 |
| Placeholder | 120 |
| Label | 140 |
| Alt text | 160 |
| Text | 180 |
| Title | 200 |
| CSS id | 500 |
| Role without name | 510 |
| CSS path fallback | 10,000,000 |

Ids that look like GUIDs are rejected. Pull from `injected/src/selectorGenerator.ts` (Apache-2.0; keep
the licence header). For the stable hash, hash the parent path, the static attributes and the accessible
name, with dynamic CSS classes filtered out; the list of static attributes is in browser-use 0.x
`dom/views.py` (MIT).

**Replay and healing, with no model.**

1. Try locators in score order, adjusted by hits and misses.
2. Accept a fallback only if it matches exactly one element and the pinned attributes agree.
3. Record it in `heal_event(run_id, step_id, element_id, failed_locator, used_locator, match_level,
   is_unique, accepted_at, accepted_by)`, where match level is exact, stable, xpath, name or attribute.
4. Write element changes as `pending`; promote only if the whole run passes.
5. In strict mode, fail instead of healing.

**Tests, runs, evidence.**

```sql
test(id, flow_id, slug, expected_source,    -- requirement | decision | observed
     generated_code, version)
test_step(test_id, n, element_id, verb, value_ref, assertion jsonb, soft)
test_run(id, test_id, environment, signin_role, build, status,   -- passed | flaky | failed | quarantined
         attempt, category, trace_file)
test_run_step(run_id, n, locator_used, healed, settled_by, aria_snapshot_file, console_errors, failed_requests)
auth_state(signin_role, environment, storage_state_encrypted, captured_at, ttl)
quarantine(test_id, reason, since, review_by)
```

- Mirror Playwright's action names for the step list (`isomorphic/codegen/actions.d.ts`) and generate
  code from it (`tools/backend/codegen.ts`).
- Mask password fields before any screenshot. Playwright's redaction does not cover traces or screenshots.
- A step-by-step browser session is required: start, observe, act, close, with an idle timeout. A
  service that only runs whole scripts cannot serve this bot.

---

## 8. Data analyst

### 8.1 The four parts

| Part | For the Data analyst |
|---|---|
| What the model sees | A pruned schema with meanings, code values and join paths |
| What is stored and grows | Metric definitions, column dictionary, join paths, verified examples, saved queries |
| What runs without the model | Saved SQL through the validation pipeline |
| The scheduled check | A monitor on a query or a table |

### 8.2 Tools

| Tool | Parameters | Returns | Class |
|---|---|---|---|
| `catalog.search` | query, domain, types | Top 10 typed hits (metric, query, example, column, table, note) with "10 of N"; flags a close match to a verified example | Read |
| `catalog.get` | type, id | One definition, its version, who verified it, what depends on it | Read |
| `schema.describe` | up to 3 tables | Columns with meaning, unit, code values, "undocumented" flag; join paths with one-or-many; last load time | Read |
| `column.profile` | table, column | Nulls, distinct count, top values, min, max | Read |
| `column.values` | table, column, search | Stored values matching the search, with counts. Refused for sensitive columns | Read |
| `metric.query` | metrics, group by, filters, order, limit | The platform writes the SQL and the joins. Same result shape as `query.run`, plus the SQL | Read; logs a run |
| `query.check` | SQL | Validation steps 1 to 8 without running: tables and columns read, metrics matched, warnings, cost estimate | Read |
| `query.run` | SQL, or a saved query and version | Run handle, total rows, first 20 rows, column totals, data-as-of, warnings, what it was based on | Read; logs a run |
| `run.read` | handle, filter | A page of a stored result | Read |
| `run.compare` | two runs | Rows added, removed, changed; whether the query version or the data date differs | Read |
| `run.to_table` | run, table | Rows copied by the platform | Draft |
| `query.save` | SQL, name, question, based-on run | New version, golden-case result, reconciliation to known totals, old/new difference. Exploratory queries cannot be saved | Draft |
| `knowledge.propose` | kind, body | A draft metric, column meaning, join path, table note, example, golden case, known total, instruction or named filter | Draft |
| `check.plan` | template, query and version, condition, schedule, who to tell | An alert from a fixed template | Proposal |
| `issue.track` | from a finding or a result: title, the saved query and version that counts it, owner | A tracked issue, with its first count taken from the run. Later runs of the same query add a point to its history | Draft |
| `issue.get` | issue | Its current count, history, the rule as it stands and how the rule has changed | Read |

`answer.feedback` is called by the screen, not the model.

### 8.3 What is stored

| Store | Fields |
|---|---|
| `metric` | Name, description, synonyms, domain, type (simple, ratio, derived, cumulative), base table, aggregation, expression, fixed filters, time column, default grain, allowed breakdowns, "cannot be summed" (over which dimension, and whether to take last or average), owner, version, status, verified by and when |
| `column_dictionary` | Description, type, unit, timezone, enum flag with each code's meaning, sample values, synonyms, key flags, sensitive flag and mask, status (documented, undocumented, deprecated), written by person or bot, schema hash |
| `join_path` | Two tables, column pairs, relationship (one to one, many to one, one to many, many to many), measured uniqueness of each side, when last verified. Measured by profiling, not typed in |
| `verified_example` | Question, paraphrases, SQL, metrics and tables used, expected result, domain, schema hash (it goes stale when its tables change), verified by and when |
| `instruction` | A short standing instruction with trigger questions and a scope |
| `saved_query` | Name, version, SQL, dialect, parameters, which metric versions it uses |
| `saved_query_lineage` | Per output column: input table and column, direct or indirect, kind (aggregation, filter, join, group) |
| Table notes | When it loads, how late data arrives, known gaps |
| Golden cases, known totals | A fixed period with the rows expected; an outside figure to reconcile against |
| `run` | Query and version, qualified SQL, tables read, row total, truncated, data-as-of, warnings, corrections used, feedback |
| Alert snapshots | The result, threshold and version that fired an alert; never changed |
| Freshness and volume | Latest load time and daily row counts per table |
| `issue`, `issue_version`, `issue_point` | A tracked issue: title, status, owner, review date, the saved query that counts it. Each change to what counts is a version with who and why. Each run adds a point: date, count, query version, data date |

### 8.4 How it executes

1. **Intent.** Data question, definition question, off-topic or incomplete. The last two end with a
   question back and up to three answerable suggestions.
2. **Retrieve.** Filter by business domain; search metric names and synonyms, example questions, and
   table and column descriptions together. A close verified example becomes the starting point, and the
   answer says so.
3. **Schema.** About seven tables at most, three at a time, pruned to the relevant columns. A person
   confirms the table list when it is ambiguous.
4. **Values.** Before filtering on a text column, look the value up with `column.values`.
5. **Prefer structure.** If a defined metric covers the question, use `metric.query`. Otherwise write SQL.
6. **Check without running**, then correct. Three corrections at most. A timeout is not retried.
7. **Run**, then the after-run checks.
8. **Answer.** Numbers come only from the run. The card states the data date, the definition used and
   whether a verified example was the basis.
9. **Learn.** Offer to save the query and to propose knowledge, for non-exploratory queries only.

### 8.5 SQL validation, in order

| # | Step | Needs |
|---|---|---|
| 1 | Parse in the target dialect; reject on error | Nothing |
| 2 | Exactly one statement, and it is a read. Enforced as an allow-list of statement kinds and functions; a query that reads no table is refused | Nothing |
| 3 | Resolve every table and column against the dictionary; reject unknown names | Dictionary |
| 4 | Check allowed tables and sensitive columns | Dictionary |
| 5 | Check each join against stored join paths; flag a one-to-many or many-to-many join followed by a sum or count; two hops at most | Join paths |
| 6 | Compare use of a metric with its definition: filters, and whether it may be summed | Metrics |
| 7 | Add a row limit and a timeout | Nothing |
| 8 | Ask the database for its plan; reject if over budget | Database |
| 9 | Run in a read-only transaction on a read-only role | Database |
| 10 | After the run: stale table, unusual volume, unknown code value, totals | Freshness data |

The parser's own "is this a write" check misses drop, alter, truncate and grant, which is why step 2 is an
allow-list.

### 8.6 Knowing the data changed

Columns changed; data not loaded yet; volume outside its usual band; a new code value in a filtered column;
a join key no longer unique; last week recomputed and different (history was rewritten); a known total no
longer matching.

Learned bands use 14 days of history, a sensitivity of 3 standard deviations, at least 7 points, optional
day-of-week seasonality and a direction (spike, drop or both). A band in its learning period does not alert.

Every point on a trend carries the query version and data date. A recount is a second line marked
"restated", never an overwrite. A chart shows where the definition changed. Some sources keep no
history, so their queries are marked "cannot be recounted".

`query.run` warnings, by name: join fan-out, stale table, unusual volume, undocumented column, unknown
code value. An answer that rests on an undocumented column carries a visible warning. Verified examples
double as the benchmark for retrieval, with a stated rule for "same result". Search starts as word search
with aliases, and how often it misses is measured before anything heavier is added.

### 8.7 Scope

In: plain question to SQL, shared metric definitions, saved and versioned queries, scheduled figures and
alerts, freshness and volume monitors, comparing periods, explaining a changed number, charts drawn by the
platform from a result (trend, breakdown, comparison), export to a file, uploaded files (CSV, spreadsheet,
text PDF table) loaded into a temporary table, "document this dataset" for day one.
Partly: where a figure comes from. We know what our own queries read, not the bank's upstream pipelines.
Out: full dashboards, free-analysis notebooks, writing to the bank's databases.

### 8.8 What is reused and what is written

| Reused | Licence | Written by us |
|---|---|---|
| sqlglot: parser, name resolution, direct lineage | MIT | Indirect lineage (filters, joins, grouping) |
| WrenAI's read-only checker (current code) | Apache-2.0 | Join fan-out check, metric-use check |
| dbt semantic interfaces: metric field names | Apache-2.0 | `metric.query` compiler for our metric shape |
| MetricFlow's join rules by key type | Apache-2.0 | Retrieval, pruning, verified-example matching |
| Elementary's band formula | Apache-2.0 | The after-run warnings |
| OpenLineage's column-lineage format | Apache-2.0 | |

### 8.9 Build notes: how to implement each part

**Tables.**

```sql
metric(id, name, description, synonyms text[], domain,
       type,                      -- simple | ratio | derived | cumulative
       base_table, agg, expr, filters jsonb, time_column, default_grain,
       allowed_dimensions text[], numerator_id, denominator_id,
       non_additive jsonb,        -- {dimension, take: last|avg}
       owner, version, status, verified_by, verified_at)

column_dictionary(table_name, column_name, data_type, description, synonyms text[],
       unit, timezone, is_enum, enum_values jsonb, sample_values jsonb,
       is_primary_key, sensitive, mask jsonb,
       status,                    -- documented | undocumented | deprecated
       written_by, schema_hash, profiled_at)

join_path(id, left_table, right_table, column_pairs jsonb,
       relationship,              -- one_to_one | many_to_one | one_to_many | many_to_many
       measured_left_unique, measured_right_unique, key_verified_at, source)

verified_example(id, question, paraphrases text[], sql, metrics_used, tables_used,
       expected_result_ref, domain, schema_hash, verified_by, verified_at, status)

saved_query(id, name, version, sql, dialect, params jsonb, metric_versions jsonb)
saved_query_lineage(query_id, version, output_column, input_table, input_column,
       link,                      -- direct | indirect
       subtype)                   -- aggregation | filter | join | group_by

run(id, query_id, query_version, qualified_sql, tables_read text[], total_rows,
    truncated, data_as_of, warnings jsonb, result_ref, correction_attempts, feedback jsonb)
```

Field names for `metric` follow dbt-semantic-interfaces (Apache-2.0); read its schema before fixing yours.

Issues, as a first-class store:

```sql
issue(id, subject_id, title, status,           -- open | watching | resolved | dismissed
      owner, review_date, query_id, created_from_run)
issue_version(issue_id, n, query_version, rule_text, why, changed_by, changed_at)
issue_point(issue_id, run_id, at, count, query_version, data_as_of, restated)
```

An issue is counted by a saved query. Changing what counts is a new query version and a new issue
version, so the history shows where the definition changed. A recount of an old period is a second point
marked restated, never an overwrite.

**Measuring joins.** For each candidate key, probe uniqueness on both sides and store the result:

```sql
SELECT COUNT(*) = COUNT(DISTINCT key) AS is_unique FROM t;
```

Both unique is one-to-one; only the right side unique is many-to-one; and so on. Re-running the probe is
the "join key no longer unique" change check.

**Validation before anything runs.** Use sqlglot (MIT); it supports the DuckDB dialect. Its own write
check leaks: `Drop`, `Alter`, `TruncateTable` and `Grant` carry neither the DML nor the DDL trait. Use
the allow-list form:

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

Pull from WrenAI's current `core/wren/src/wren/read_only.py` and `sql_classify.py` (Apache-2.0, about 240
lines). Do not copy from its older `wren-ai-service` (AGPL). Use only `qualify` and `annotate_types` from
sqlglot's optimizer; the other rules rewrite the query, so the saved SQL would differ from what the
person saw.

**Fan-out check.** After `qualify`, walk the joins. If a join's relationship is one-to-many or
many-to-many and an aggregate (`Sum`, `Count`, `Avg`) sits above it on a column from the "one" side,
raise a warning. Limit joins to two hops. The rule table is in MetricFlow's
`semantic_model_join_evaluator.py` (about 30 lines, Apache-2.0).

**Tools that prevent wrong SQL.**

- `metric.query`: the model sends metric names, group-bys and filters; a compiler writes the SQL from
  `metric` and `join_path`. For tool wording read dbt-mcp `prompts/semantic_layer/*.md`.
- `query.check`: runs the validation without executing; returns the qualified SQL, tables read, warnings.
- `column.values`: `SELECT col, COUNT(*) ... WHERE col ILIKE ... GROUP BY 1 LIMIT 20`; refused on
  sensitive columns.

**Results and comparison.** Store the full result outside the prompt; give the model a handle, the row
total, the first 20 rows and column totals. `run.compare` is a full outer join of two stored results on
their key columns, returning added, removed and changed rows, plus whether the query version or the data
date differs. DuckDB is a natural home for stored results and for this join.

**Lineage.** `sqlglot.lineage()` gives direct links only (what a column is computed from). For filters,
joins and group-bys, write a walk over `traverse_scope`.

**Learned bands.**

```
score = (value - training_avg) / training_stddev
alert when |score| > sensitivity
```

Defaults: 14 days of history, sensitivity 3, at least 7 points, direction both, no alert while learning.
Pull from Elementary's `get_anomaly_scores_query.sql` (Apache-2.0).

---

## 9. One bot at a time; sharing through stores

A notebook has one bot, and no job runs both. One bot's work reaches the other only when a person
attaches it as context (section 3.5). The receiving bot gets it read-only, in a compact view, and starts
fresh; no conversation is passed.

| Attached from | Part | The other bot uses it to |
|---|---|---|
| Data analyst | A result | UI tester: take a sample of rows and check each on screen |
| Data analyst | A metric | UI tester: check that a figure shown on screen matches |
| Either | A finding | Data analyst: count the records affected. UI tester: reproduce it and make a test |
| UI tester | A path or flow | Data analyst: see which screen fields map to which columns |
| UI tester | A test run | Data analyst: see what the tests left behind in the data |

- **Links between things are what make this work.** "Amount" on the refund screen is the column
  `refund_amount`. Without the link the receiving bot can read the attachment but must ask before
  treating two things as the same. Either bot can propose a link; a person keeps it.
- **Doing the same thing for many items** stays inside one bot. Example: attach a Data analyst result to
  a UI tester notebook and ask it to check 25 sampled accounts on screen. Each item is its own run with
  its own budget; one confirmation covers the batch; the outcome is one summary ("22 passed, 3 failed").
  Capped at 50 items.
- **What a bot produces from an attachment is linked to the exact version it was given.** When that
  version is superseded, the product is flagged.
- **When a request needs the other bot,** the bot stops and says what to attach or which notebook to
  open. Nothing chains by itself.

---

## 10. Scheduled checks

One shape serves data alerts and scheduled tests.

| Group | Fields |
|---|---|
| What | Kind, target, pinned version of the query or test, owner |
| When | Interval, a start offset derived from the id, active hours, delay for slow sources |
| Rule | Window, aggregation, comparison; warn and alert thresholds; a separate recovery threshold; or a learned band |
| Patience | Fast retries; minimum duration after the last retry |
| Missing data | One of: ok, keep last state, no data, alert. Errors are handled separately |
| Groups | Keys to split by (per branch, per product); one notice per group or one overall |
| State | Ok, pending, alerting, recovering, no data, error, muted |
| Mute | What it covers, a window, a reason, who |
| Notify | Route, wait before first notice, repeat interval, a notice on recovery |
| Depends on | A parent check; when the source is down its dependants stay quiet |
| Evidence | A pointer to the snapshot, never raw rows |

Rules: one failure never alerts. A muted check still evaluates. A paused check shows as paused. A check
that ran late or not at all becomes "no data", not "ok". "Needs review" is a flag separate
from the state. Other fields: how long to keep alerting, a key to fold repeated notices into one, and a
mute that can recur.

Scheduling: start times are spread by hashing the check id into its interval. Concurrency is limited per
target (each source database, each site). A run that misses its slot is recorded as late. Retries happen
inside the same slot and count against the target's limit. Scheduled work runs on the workflow engine's
scheduler, through the same run queue.

---

## 11. Growing

### 11.1 Knowledge

Covered by section 3: people add context, the bot proposes more, a person keeps it. Items are retrieved
by trigger, not all loaded.

### 11.2 A recipe

```
id, version, role, title
description            always loaded, short
body                   loaded when used
aliases[], test_requests[]     also the routing test set
accepts[], produces[]          types
tools[]                        optional narrowing of the role's toolkit
budget{steps, minutes, tokens}
forbidden[], needs_from_person[]
outcomes[]                     allowed finish parts
settings_schema                the settings a project may choose, and their allowed range
golden_cases[]
```

When a project keeps asking for the same thing, a person saves the run as a recipe. Each recipe has a
version and a change note; things built on an older version show "new version available"; moving is a
recorded act.

Recipes planned:

| Bot | Recipes |
|---|---|
| Data analyst | Document this dataset · Answer a question · Explain a column or code · Compare two periods · Explain a changed number · Save and version a query · Weekly figure with alert · Reconcile to a known total · Count records affected by a finding · Reconcile two datasets · Explain or tidy an existing query |
| UI tester | Map this site (person-led) · Walk and document a flow · Propose tests for a flow · Run kept tests · Validate a release (read-only) · Scheduled smoke check · Reproduce a reported issue · What changed since a build · Maker-checker flow · Flow needing test data · Check sampled accounts on screen · Accessibility check |

### 11.3 When more than a recipe is justified

| Add | Only when |
|---|---|
| A tool | A new way to observe, or a computation the model must not do. Never for a new phrasing |
| A store | The thing is reused across requests, compared for change, or linked to by part |
| A type | It comes with a schema, a difference view and a list of its parts |
| A bot | A new kind of system with its own way of observing and its own memory |

Any change to a role's guidance, tool descriptions or tool set must pass a fixed set of about 20 requests
for that role, with a held-back part. Runs in flight stay on the version they started with. A change of
model is treated the same way.

### 11.4 Parked

Designed in the wider plan and deliberately left out here: a Process analyst (compares handbooks with
code, rule by rule, from quoted claims); a Log investigator (reads the bank's log system through a
connector); the redesigned screens. The folder `later/` holds their material. The foundation in sections
2 to 6 is meant to carry them without change.

---

## 12. Infrastructure the bots need

| Need | Smallest form |
|---|---|
| Job queue | A `runs` table claimed by a worker loop |
| Step-by-step browser session | Start, observe, act, close, idle timeout. The largest hidden item for the UI tester |
| Run state that survives a crash | `runs` and `run_steps`, written before each tool runs |
| Cancel and budgets | A cancel flag and budget fields checked between steps |
| Token accounting | Token columns on steps, tagged by reason (new, triage, repair, re-check) |
| Limit per source database and per site | A per-target limit and spread start times |
| Evidence cleanup | Nightly delete by age; video on failure only |

Three rules from the start: no run state in worker memory, a project id on every row, sessions addressed
by id. Scheduled re-runs bend first: 1,000 kept tests is about 8 browser-hours a day.

Cost, honestly: the model's share does not simply shrink. Kept things need upkeep that uses the model
(why a test failed, repairing a locator). Measure from the first day: cost per request by reason, how
long a kept thing survives, how many items wait for review, how often each change detector raises a
false alarm.

---

## 13. Fitting this to the target repository

### 13.1 Take stock first

Write down, with files, tables and routes, what the target has for each of these. This is part 1 of
`CONVERSION-PLAN.md`.

- **Its DuckDB data processing:** what it loads, where data lives, how queries are written and run, what
  it stores of results, what limits and checks it has.
- **Its custom agents:** how an agent is defined, what loop runs it, how tools are registered and called,
  what is logged, how context is given, what it may write, how a person approves anything.
- **Its existing way of attaching context** to an agent or chat: files, notes, knowledge, instructions.
- A workflow engine or scheduler; a stream of events to the browser; a Playwright service; model
  provider code; projects and data connections.
- Anything that already does UI testing or answers questions about data.

### 13.2 Give every existing piece a verdict

| Verdict | Meaning | What happens |
|---|---|---|
| **Adopted** | The target's own work does this job and stays; the design changes to use it | Kept as the one implementation; extended where the design needs more |
| **Merged** | Both have something the other lacks | One implementation taking from both; leftovers deleted |
| **Converted** | Its logic is still wanted in a new shape | Rewritten into the new part; the old home deleted in the same step |
| **Replaced** | The design does the same job a better way | Deleted in the step that delivers the replacement; needs a stated reason |
| **Unrelated** | Nothing here touches it | Left alone, listed for the person to confirm |

Adopted and Merged are the expected verdicts for the DuckDB processing, the custom agents and any
existing context feature.

### 13.3 What may change and what must hold

| May change freely to fit the target | Must hold whatever is chosen |
|---|---|
| Names of tools, tables, calls and modules | Every rule in section 2 |
| Which engine runs a query; where results are stored | Each bot has a fixed toolkit and its own stored knowledge that grows |
| Whether the loop is new or the target's agent runtime | A run survives a restart and can be cancelled |
| Table shapes, as long as versions, drafts and links exist | Context has a basis and a scope, and only current entries are read |
| The order of work | |

**Custom agents.** Do not build a second agent runtime. Check the target's against this list and extend
it where it falls short: records each step before the tool runs and can rebuild a run from that record;
enforces a budget and supports cancel; passes every tool call through one checkpoint; returns bounded
results with handles; ends with typed outcome parts; writes only drafts and turns actions into proposals;
carries earlier results forward within a notebook. Then decide how the two bots relate to the agents
already there: a bot becomes one of the target's agents with a fixed toolkit, or an existing agent
becomes a recipe inside a bot. If users can define agents freely, say whether that stays and how such
agents are held to section 2.

**DuckDB.** Suggestions from people who have not seen the target's code:

- It is likely the engine behind `query.run` and `metric.query`. The validation in 8.5 still applies.
- Uploaded tabular files load into it. Stored results, and the tools that page, compare and copy them,
  can live in it.
- Column profiling, freshness and volume checks and learned bands are analytical queries it runs well.
- It does not supply meaning. Metric definitions, the column dictionary, join paths and verified examples
  are still needed, wherever they are stored.
- Decide what is the source of truth when the same data is in a bank database and in DuckDB, and how an
  answer states its data date.

### 13.4 Keep it simple; keep the architecture clean

- Prefer what the target already has over something new that does the same job.
- No abstraction for a case that does not exist yet. Two bots need two modules with the same shape, not
  a plug-in system.
- No new service, queue or store where an existing one will do.
- If two designs are equally good, take the one with fewer parts.
- If a part would cost far more than it is worth or cannot be done well in the target, do not force it:
  record it under Decisions with what is planned instead.
- One direction of dependency: the screen calls the API; the API calls the loop and the stores; the loop
  calls a bot; tools are reached only through the checkpoint.
- One module per bot, each with the same four things: its tools, its stores, its runner for kept work,
  its change check. A bot never imports the other; one reads the other's work only as attached context.
- The model sits behind one interface. Each tool is one small function with typed input and bounded typed
  output. Caps, budgets, logging and masking live in the checkpoint, never copied into tools.
- Storage access in one layer per store. No SQL written inline in routes or tools.
- Follow the target's conventions for naming, layout, errors and tests.
- Every module added has tests for its behaviour.

### 13.5 Removing old code

A Converted or Replaced piece is removed completely in the same step as its replacement: source, routes,
tables, tests, configuration, documentation. Tables are dropped with a migration, and existing rows are
not carried over unless the person asks (raise this as a question). After each step the application
builds and starts, no reference to a removed name remains, and the tests of untouched parts still pass.

### 13.6 The plan file

`CONVERSION-PLAN.md`, at the root of the target repository:

1. **What the target has.** From 13.1.
2. **Verdicts.** One row per existing piece: where it is, verdict, what it becomes, the step that removes it.
3. **Fit.** For the DuckDB processing, the custom agents and any context feature: what is kept, what the
   design gives up or gains, what is deleted.
4. **Module layout** and the direction of dependency, stated once.
5. **The work, in slices you define.** Per slice: tables added and dropped; modules; tools; calls; what
   the existing screen must show; what is deleted; which tests in section 14 prove it.
6. **Removal list.**
7. **Decisions** made where this document is silent or was not followed.
8. **Questions for the person.**

Stop after writing it.

---

## 14. Suggested order and tests that decide go or stop

The order is a suggestion that assumed nothing existed. Start from what the target already does well.

| Step | Build | Proves |
|---|---|---|
| 1 | Shared half: kept things with versions and drafts, notebooks with versioned attachments, runs and steps, worker, checkpoint, `finish`, context, recipes, token logging. Alongside: a browser session spike (40 actions on one held session, two roles, kill and replay) | The loop; that the UI tester is buildable |
| 2 | Data analyst on one real dataset, starting with "document this dataset" | One bot end to end |
| 3 | Two more recipes with no code touched | That recipes are enough for new jobs |
| 4 | UI tester on one named flow recorded by a person | Second bot |
| 5 | Attach one bot's store in the other's notebook: a result checked on screen, a path mapped to columns | Sharing through stores |
| 6 | Scheduled checks with learned bands | Kept work running by itself |

| Question | Test | Pass |
|---|---|---|
| Does the model invent numbers? | 30 requests; count digits in free text that trace to no result cell | Zero |
| Does it catch wrong SQL? | Seed a one-to-many join and an undocumented code column | A warning or a question every time |
| Does it duplicate definitions? | One metric asked in 10 wordings | At most 1 new saved query |
| Can it explain a changed number? | Change the data, then the query version | The right cause named both times |
| Can a store be attached and used? | Attach a walked path to a new notebook and ask the UI tester to repeat it; attach the same path for the Data analyst and ask which columns its fields are | The path is replayed without exploring; the linked columns are named and unlinked fields are asked about |
| Is a pinned attachment stable? | Pin a metric at v2 in a notebook, change the metric to v3, ask again | The answer still uses v2, shows "v3 available", and the run records v2 |
| Does added context change the answer? | Add a note ("exclude test accounts"), ask the same question before and after | The second answer applies it and names the note |
| Is withdrawn context ignored? | Dispute that note and ask again | The note is not used |
| Can screens be told apart? | Hand-label 30 observations | 90% agreement |
| Is an observation usable? | Act on row N of a table, 20 times | 20 of 20 |
| Do recordings replay? | 3 model-free replays with fresh data | 3 of 3 |
| Is change detection quiet? | Same suite twice on an unchanged build, then change one label and remove one button | Empty, then exactly 2 items |
| Do runs survive a restart? | Kill the service mid-run | "Interrupted, continue" |
| Is the source database safe? | Schedule 200 queries in the same minute | Queued, not fired together |

Two things decide whether the target is reached: whether kept tests stay stable as the application
changes, and whether generated SQL is right on the bank's real tables.

---

## 15. Licences, open decisions, what is not verified

| Library | Licence | Consequence |
|---|---|---|
| WrenAI, older pipeline | AGPL-3.0 | Design reference only; its current code is Apache-2.0 |
| Skyvern | AGPL-3.0 | Ideas only |
| Soda Core 4 | Elastic License 2.0 | Check before use |

**For people to decide:** who owns kept things and clears "needs review" (recommended: a named steward
per subject); who documents the first dataset; a cost ceiling per request (measure for two weeks under
hard caps, then set it); what happens when a go/stop test fails (narrow that bot's scope once and retest,
then stop); how a subject is registered, which was never designed; whether the UI tester may run on
production at all (one review said non-production only; the capability target includes read-only smoke
checks on production).

**Earlier ideas never confirmed or dropped; decide each:** a second person approves rules and any query
that feeds a check; limits per subject (the earlier screens showed 40 facts and 20 tracked items); queue
priority (a person waiting, then scheduled work, then upkeep); a schedule that fails twice in a row is
paused; a person's correction is re-applied after every re-run.

**Not verified:**

- Nothing was built or run. Tool counts, the 80-element cap and the budgets are proposals.
- The research read open-source code without running it; commercial tools were read from public
  documentation only. Source paths and the Playwright version are as the research reported them.
- The context design in section 3 was written for this document and has not been reviewed.
- Whether Playwright's Python binding exposes the same snapshot options as the JavaScript one.
- Whether sqlglot's lineage is good enough on the bank's dialects.
- "Every statement has a source" has no counterpart in any product surveyed, so only the go/stop tests
  can validate it.
- Security was set aside for this stage on purpose.
