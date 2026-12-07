# Workplace bots: handoff

This one document is the whole context: what is being built, the plan, and what to do. It comes with
three screen files, a folder of mockups and, optionally, three research files.

## Read this first

- The work was designed in one repository (called "the design repository" below, and "the newer
  repository" in places). The **target repository** forked from it long ago and the two have since gone
  separate ways.
- **The target has work of its own that the design repository never had,** including data processing
  built on DuckDB and its own custom agents. The people who wrote this plan have not seen that work.
  So this document is a design to take inspiration from and fit to the target, not a specification to
  impose on it.
- The two are on different machines and networks and cannot be connected. Whoever works in the target has
  no access to the newer code, its history or its running services.
- **These files are everything.** Nothing else will arrive. If something is not here, it has to be decided
  or built in the target.
- **Nothing is implemented.** The screens run on invented demo data. The backend described below has not
  been written anywhere.
- There are no tests and no backend code in this package. It is a design to build from.
- **The result is one design, not two side by side.** Where the target already does a job well, the
  design is adapted to use it. Where the design does the job better, the target's version is removed.
  Nothing is kept working only for compatibility.

### The files

| File | Size | Needed | What it is |
|---|---|---|---|
| `HANDOFF.md` | 100 KB | Yes | This document |
| `screens/SubjectsPage.tsx` | 77 KB | Yes | Every screen as React components. Needs only `react` and `lucide-react` |
| `screens/demo.ts` | 59 KB | Yes | The demo data the screens show, typed |
| `screens/workplace.css` | 140 KB | Yes | Every style the screens use, in one file, scoped so it does not clash with the host application |
| `mockups/NN-name.html` (57 pages) | 20 KB each, 1.2 MB in all | Recommended | One static page per screen state, with a comment at the top saying what it shows. The quickest way to see the design |
| `mockups/mockups.css` | 560 KB | With the pages | The stylesheet every mockup page links to |
| `mockups/index.html` | 10 KB | With the pages | A text list of every page and what it shows. The first 19 define the design |
| `mockups/fonts/` | 116 KB | Optional | Two fonts. Not text; without them the pages use system fonts |
| `research/established-tools-overview.md` | 34 KB | Optional | First-round research with links: how test, data, process, monitoring and agent-platform products work, and what the design took from each |
| `research/ui-tester-tools.md` | 72 KB | Optional | Reference on existing test tools |
| `research/data-analyst-tools.md` | 62 KB | Optional | Reference on existing data tools |
| `research/process-analyst-tools.md` | 53 KB | Optional | Reference on existing process, document and code tools |

**If files have to be pasted across one at a time:** the four marked "Yes" are enough to build from.
Add `mockups.css` and the mockup pages you care about most; each page is one paste and opens in a browser
next to `mockups.css`. There are no pictures in this package; the mockups are HTML only. Pages 64 to 74 show the current layout (new session, plan card, session, workspace).

Mockup page numbers: 01–27 Data analyst and the screens every bot shares, 30–38 UI tester, 40 Process
analyst, 50–54 project-wide places, 60–63 around the project, 64–74 the session-first layout.

The mockup pages and the screen files show the same screens. The pages are frozen snapshots, including
the newer application's top bar; the screen files are the working source.

The plan below already contains the conclusions of the research files. Bring them only if someone will
build a bot and wants the exact behaviour of the tools that were studied.

### Instructions for the agent doing this work

You are working in the target repository. **Your job is to plan, not to build.** The output is one file,
`CONVERSION-PLAN.md`. Do not change any code. Building starts only if the person asks for it after
reading the plan.

| Step | Do | Read |
|---|---|---|
| 1 | Understand what is being built | Sections 1 to 3 of this document |
| 2 | See the screens | `mockups/index.html`, then the mockup pages it lists first. Then `screens/SubjectsPage.tsx` and `screens/demo.ts` |
| 3 | Understand the backend and each bot | Sections 4 to 13 |
| 4 | Study the target repository, above all what it added by itself, and write the conversion plan | Section 14. The output is one file, `CONVERSION-PLAN.md`, in the target repository |
| 5 | Show the conversion plan to the person | |
| 6 | Stop. Build only if and when the person asks, following the agreed plan |

**How much to read.** The package is large; most of it is reference. Read in this order and stop when you
have what you need.

| Read | Size | How |
|---|---|---|
| This document | about 26,000 tokens | In full |
| `mockups/index.html` | about 2,500 tokens | In full. It names every page and what it shows |
| `screens/SubjectsPage.tsx` | about 19,000 tokens | In full. It is the complete, exact source of every screen |
| `screens/demo.ts` | about 15,000 tokens | The type definitions in full; skim the data |
| A mockup page `mockups/NN-name.html` | about 5,000 tokens each, 300,000 for all | Read the first 19 listed in the index, starting with pages 64 to 74. Open any other page only when you need that exact state. In each page, skip to the element with `data-testid="subjects-page"`: everything before it is the surrounding application frame, the same on every page |
| `screens/workplace.css`, `mockups/mockups.css` | 35,000 and 140,000 tokens | Do not read. Search them for a class name when needed |
| `research/*.md` | about 56,000 tokens in all | Not for planning. Only the "To replicate" section near the end of each, and only when a bot is being built |

Five rules hold throughout:

1. **Take the best of both.** For every job, compare what the target already has (its DuckDB data
   processing, its custom agents, anything else) with what this design proposes, and plan the better of
   the two, or a merge. Neither side wins by default. Section 14.4 says what may change and what must hold.
2. **One way of doing each job.** Whatever is not chosen is removed. No adapters between two parallel
   systems, no feature switches, no dual writes.
3. **No backward compatibility and no dead code.** Whatever is superseded is deleted in the same piece
   of work that supersedes it: source, tables, routes, screens, tests, configuration.
4. **Keep it simple, and keep the architecture clean.** Section 14.5.
5. **Record every choice** in `CONVERSION-PLAN.md`, with the reason in one line.

### Things that could mislead

- Tool names shown inside a few screens (for example `browser.open`, `query.search`) are from an earlier
  version. The tool lists in sections 6 to 9 are current.
- There is no home page. A project opens on "New session", with past sessions on the left.
- Every number, name and result on the screens is invented.
- The Project screen says drafts are removed after 7 days. The plan says 30 days for drafts and 7 for
  one-off result rows (5.3). The plan is right.
- File paths in this document are from the newer repository. Treat them as hints.
- Security was set aside on purpose for this stage, and no step has been sized.

**Status of the plan.** Nothing in it has been built or run. Endpoint names (section 3) and module names
are proposals.

---

## 1. What it is

A workplace inside a bank project where specialist bots work on registered systems. Each bot has one role,
its own tools and its own way of storing what it learns. They can be used alone or together on one job.

| Bot | Works on | Typical requests |
|---|---|---|
| **Data analyst** | A dataset (tables in a bank database, or an uploaded file) | Answer a question, explain a changed number, save a weekly figure with an alert |
| **UI tester** | A web application | Walk and document a flow, propose and keep tests, say what changed since a build |
| **Process analyst** | A process described in documents and code | Compare the handbook with the code, find every place a rule appears, map a process |
| *Log investigator (later)* | The bank's log system | Find what went wrong around a given time |

### 1.1 Three layers

| Layer | Who makes it | Fixed or adaptive |
|---|---|---|
| **Role** | Platform team | Fixed: the tools, the shapes of stored data, the guards, the screen parts |
| **Project knowledge** | The bot proposes as it works; a person keeps | Adaptive: the site map, what figures mean, the rules, the list of business things |
| **Recipes** | Platform team ships some; a project saves its own | Adaptive: a named way of doing a recurring job. A recipe steers; it does not permit |

- A request inside the role is attempted whether or not a recipe matches. A recipe makes it more reliable.
- A request outside the role is declined, with a pointer to the bot that can do it, if one exists.
- A new question, a new recurring job or a new project needs nothing from the platform team.
  A new tool, a new shape of stored data, a new kind of system or a new bot does.

### 1.2 Guards that apply to every bot

| Guard | Meaning |
|---|---|
| Every statement has a source | Computed (a result cell), quoted (a matched span of text), observed (a page check) or chosen (one value from a fixed list, evidence beside it). There is no free-text claim |
| The model never computes | Numbers, comparisons and differences are produced by the platform. Free text may only reference values, for example `{run:12.total}`; any other digit is rejected |
| Draft until kept | Whatever a bot writes is a draft. A person keeps it. Kept things re-run without the model (one narrow exception for later bots, section 1.5) |
| Three classes of tool | Read; write to our own store (always a draft); act on another system. An acting tool only creates a proposal. A person approves it and the platform carries it out once |
| Bounded results | Every tool result has a first page, a total, a "cut off" flag and a handle to the rest |
| Cards are drawn, not written | Output is fields filled from sources; wording comes from templates. Raw model text is never shown |
| Only current entries are read | Forgotten, discarded, undone, disputed and out-of-date entries are excluded in the query itself on every read path (building the prompt, search, answers), never by an instruction to the model. A test covers each path |

### 1.3 What it will not do

1. Act on production: release payments, key in data, raise tickets.
2. Give judgements such as "compliant" or "top risks". It gives counts, differences and evidence.
3. Read anything not registered in the project.
4. Start a multi-bot job without a person approving its plan.
5. Answer with no data or definition behind it. It asks or declines.

### 1.4 Capability target

About 80% of what a bank team uses day to day from each kind of specialist product (AI test tools, AI data
tools, process tools), with the bots usable together. We build on engines and do not rebuild them:
Playwright drives the browser, the bank's databases run the SQL, the workflow engine schedules, and the
bank's log and ticket systems keep their own data.

### 1.5 Projects, subjects and bots

**One definition, many projects.** A bot is the same everywhere. What differs per project is what it has
learned there. Nothing learned in one project reaches another unless the platform team promotes it. A
request never spans two projects; a kept thing is shared by copying a kept version into the other project.

**A subject** is the long-lived thing the work is about: one dataset, one web application, one process
(or later one API, ticket queue or log source), in one environment. Knowledge, kept tests, saved queries
and schedules belong to a subject. The shape of a project is:

```
Project -> Subject -> Saved recipe with its settings -> Runs -> Kept outputs
```

- **Registering a subject.** The Project place lists the project's sources in four groups: databases,
  sites, repositories, files ("Add a connection", "Add a site", "Add a folder", "Upload a file"). A
  subject is created on top of one or more sources. The project owner decides which approved connections
  and sign-ins a bot may use. An uploaded file counts as "stated" by whoever uploaded it; replacing a
  file flags everything built on the old one. The fuller registration flow was never designed and needs
  deciding.
- **Environment is part of identity.** A subject, a test, a knowledge entry and a link between business
  things each belong to one environment (test or production).
- **More than one subject in a request.** A request has one main subject and optional extra subjects,
  taken from the list of business things (10.3) or picked by the person. Tools take a subject argument.
  An uploaded file is an extra subject for the Data analyst. Process sources and rules belong to the
  project, not to one subject.

**Subject kind and bot are separate things.** A subject kind (dataset, web application, document set;
later API, ticket queue, uploaded file) owns the connector, the stored knowledge, the change checks and
the screen parts. A bot is a named role with recipes over one or more subject kinds. Two bots working on
the same kind share its stored knowledge. Routing goes to a recipe, not from "kind picks the bot". This
shapes the tables and must be settled before the shared half is built.

**Three levels a bot can reach.**

| Level | The bot | Trust comes from |
|---|---|---|
| 1 | Observes and produces checkable drafts | The platform computing, matching and checking |
| 2 | Also proposes actions on other systems | A person approving each one; the platform doing it once |
| 3 | Also runs kept sorting or extraction with the model | Fixed examples and a share of results reviewed by a person |

The first three bots are level 1. Level 3 is the one exception to "kept things re-run without the model":
it is allowed only for sorting or extracting into fixed fields (for example "which queue does this
complaint belong to"), pinned to a recipe version and re-checked against fixed examples on every change.

**When a bot is blocked** because a tool, connection or output type does not exist, it records what it
needed, in which work, and why. People can add such requests too. The platform team sees one queue across
all projects, ranked by how often each was needed. A refusal offers to file one.

**Still outside, on purpose:** free-form writing and advice, open research, a multi-bot job running
without a person approving its plan, anything on a system not registered, audio, scanned images, native mobile apps, mainframe
screens, external sites. **Designed for but not built first:** a read-only connector to the ticketing
system as a Data analyst source (logs second), one outbound notify channel in workflows, and an API
tester as a fourth bot.

---

## 2. User flow and screens

### 2.1 Layout

There is no home page. Opening a project lands on **New session**, as in Devin or Antigravity.

| Region | Contents |
|---|---|
| Left rail, top | "New session" button |
| Left rail, middle | Past sessions grouped Today, Yesterday, Earlier, each with its state (needs you, running, done, draft) |
| Left rail, bottom | "Kept in this project": Workspace, Findings, Workflows, Apps, Tasks, Project |
| Main area | The new-session screen, an open session, a subject, or one of the kept places |

### 2.2 The flow of one request

1. **New session.** The person types a request. They may pick a subject (the dataset, application or
   process) and one or more bots, or leave both on automatic.
2. **Routing.** The platform works out which bot and recipe fit and shows "Handled as: X · change".
3. **Plan card, when more than one bot is needed.** It lists the steps, which bot does each, on which
   subject, what each step receives and produces, and any business terms that are not yet linked. One
   approval starts it. If the person picked two bots and the job needs a third, the card shows the extra
   step with a "role added" note instead of dropping it.
4. **Run.** The session shows live progress: each tool call, what was read, and for the UI tester the
   page as the bot reads it. The person can cancel.
5. **Outcome card.** One card with typed parts: an answer, an explanation, a draft to keep, a proposal to
   approve, a question back, a refusal, or "partial, continue".
6. **Keep.** Anything the person keeps becomes a versioned object in the project.
7. **Next steps.** The card lists what could be done next with what was produced. The platform computes
   this from the types; no model decides it.
8. **Later.** The session stays in the left rail. Kept things appear in the Workspace and can be loaded
   into a new session ("working on" bar).

### 2.3 The workspace grows

The Workspace is the project's memory made visible: subjects, what each bot has learned about them, what is
kept, what needs attention.

| Over time | What accumulates |
|---|---|
| Week 1 | Subjects registered; a first dataset documented; one flow walked |
| Following weeks | Metric definitions, saved queries, site map states, kept tests, rules and claims, business things linked across systems |
| Ongoing | Scheduled checks, alerts, items flagged "needs review" when a source changes |

The Workspace screen shows subjects, a growth panel (counts by week and recent additions), a "needs you"
list, and links to the places around the project.

### 2.4 Screen components and what backs them

Component names are from `screens/SubjectsPage.tsx`. Demo data is in `screens/demo.ts`. The backend column refers to section 3.

| Component | Shows | Backed by |
|---|---|---|
| `Left` | New-session button, session list, kept places | `GET sessions` |
| `NewSession` | Request box, subject picker, bot picker (or automatic), suggestion chips | `POST route`, then `POST sessions` |
| `PlanCard` | Steps of a multi-bot job, terms known or missing, approve | Result of `POST route`; `POST runs` on approve |
| `SessionView` | One session: request, plan, live run, outcome | `GET sessions/{id}`, run event stream |
| `Ask` | Request bar inside a subject, with the role line and the loaded object | `POST route`, `POST runs` |
| `LiveRun` | Step timeline, page as read, what was learned | Run event stream |
| `SubjectView` | One subject with tabs (below) | `GET subjects/{id}` and per-tab reads |
| `Now`, `Activity`, `Runs` | Current tiles, history, past runs | `GET runs`, `GET objects` |
| `Issues`, `IssueDetail`, `KeepAsCheck` | Tracked issues with versions; turn one into a scheduled check | `GET objects?type=finding`, `POST checks` |
| `Variants`, `VariantForm` | A project's saved recipes and their settings | `GET recipes`, `PUT recipes/{id}` |
| `Knowledge`, `Impact` | Project knowledge items and what depends on each | `GET objects`, `GET objects/{id}/dependents` |
| `Tests` | Kept tests with their basis (requirement, decision, only observed) | `GET objects?type=test` |
| `SiteMap` | Screens, states, what changed | `GET subjects/{id}/site` |
| `Tables`, `TableCard` | Kept tables | Tables routes (present in the newer repository) |
| `WorkspaceView`, `Growth` | Subjects, growth, needs you | `GET workspace` |
| `FindingsView`, `ChecksView`, `PagesView`, `TasksView`, `ProjectView` | Project-wide places | `GET objects` by type, `GET checks`, existing apps and tasks routes |
| `Proof`, `TeamView`, `RolesView`, `BankView` | Around the project: evidence, team, roles, bank view | Read-only summaries |

### 2.5 What each place and tab is for

The flow behind the places: the bots produce findings. When you trust one you keep it as a tracked thing.
When it should run by itself it becomes a check built from a platform template. When a check needs a
person it opens a task. An app (page) shows what you keep. Users never open the workflow canvas; the
workflow editor, the template catalogue and the role catalogue belong in a platform admin area.

| Place or tab | What it is for |
|---|---|
| **Now** (subject) | The subject's current kept figures and states, each tile fed by a saved recipe |
| **Variants** | Saved recipes with chosen settings, named ("Missing codes, WhatsApp only, 25%"). The platform team declares which settings exist and their allowed range; the project picks values. A run updates the variant's outputs in place and adds a version |
| **Knowledge** | What has been learned about the subject. Each entry shows its basis, scope, owner and review date (12.1), and what depends on it |
| **Tests** | Kept tests. Each records where its expected result came from: a requirement, a person's decision, or only observed. Observed tests are labelled and do not count toward sign-off until a person confirms |
| **Runs** | Every run with its manifest (4.7) |
| **Issues** | Tracked things with their version history. Besides issues: a kept test, a time-limited watch, a question with its answer, a note, a saved view. Each has an owner, evidence, a status and a review date |
| **Activity** | A log of what was asked and what each request became. The model does not read this log as memory |
| **Tables**, **Site map**, **Live** | Kept tables; the UI tester's application map; a run in progress |
| **Findings** (project) | Everything the bots have reported, across subjects, not yet kept or dismissed |
| **Workflows** | Scheduled checks and other workflows built from templates, with pinned versions |
| **Apps** | Small pages built from kept tables and workflow results |
| **Tasks** | Things waiting for a person: approvals, reviews, a check that needs attention |
| **Project** | Sources, access, settings, limits |
| **Roles** | The bots' definitions, read-only for project users. There is no "New bot" |
| **Team** | The team's projects with counts |
| **Bank** | Across projects: recipe versions and how many projects are still on an old one, knowledge promoted across projects, the queue of capability requests |
| **Proof** | The known-answer set and how the bots score on it (17.3) |

**Answer cards** are throwaway and expire unless kept. Each ends with the actions that fit: keep as a
note, track as an issue, make this the rule, schedule it. Without a person's confirmation the model may
not run a kept thing, save knowledge, create a schedule or widen its scope. The model never writes to the
screen directly: a card is drawn from structured fields, and its wording comes from templates.

**Templates behind "keep as a check"**, owned by the platform, each with slots to fill: scheduled check
(saved query at a pinned version, connection, schedule, limit); check with alert and approval (plus who
is told, the approver, a follow-up action); release gate (kept test suite and version, environment,
block or not); document-change task (a confirmed difference, the document owner, a due date); tracker
page; test and release page; process difference board.

**Things users asked for that the screens should allow:** add or edit a test by hand, run a subset, open
the trace of a failure, treat thirty failures from one redesign as one cause; merge, split or revert an
issue, attach an example, hand an issue to another team; ask "what did it say on 3 March", see a ruling
with who made it and when, compare the test environment with production.

---

## 3. From the screen to the backend

Proposed interface. All calls are scoped to a project.

| Call | Purpose | Returns |
|---|---|---|
| `POST /projects/{p}/route` | Send the request text, the chosen subject and bots (either may be empty) | A single-bot match (bot, recipe, subject) or a plan (steps, terms, missing links), or 3 to 5 options to choose from |
| `POST /projects/{p}/sessions` | Create a session (a thread) | Session id |
| `POST /sessions/{s}/runs` | Start a run from an approved route or plan step | Run id |
| `GET /runs/{r}/events` | Server-sent stream | Step started, step finished, progress, waiting for a person, outcome |
| `POST /runs/{r}/cancel` | Cancel | Status |
| `POST /runs/{r}/continue` | Resume a partial run, or answer a clarifying question | New run on the same thread |
| `POST /objects/{o}/versions/{v}/keep` or `/discard` | Keep or discard a draft | New live version |
| `POST /proposals/{id}/approve` or `/reject` | Approve an action, a handoff, a link between business things | The recorded result |
| `GET /projects/{p}/sessions`, `/workspace`, `/objects`, `/checks`, `/recipes` | Lists for the left rail and the places | Lists |
| `GET /objects/{o}`, `/objects/{o}/dependents`, `/objects/{o}/diff?from=&to=` | One kept thing, what depends on it, a difference | Object |
| `POST /runs/{r}/feedback` | Thumbs up or down on an answer | — |

What happens after `POST runs`:

1. A row is written to `runs` with status queued. The API returns straight away.
2. A worker claims the run, builds the prompt (section 4.3) and starts the loop.
3. Each step is written to `run_steps` before the tool runs and completed after. Each write is also
   published to the event stream, which is what the session screen draws.
4. The loop ends with `finish(parts[])`. The outcome card is built from those parts. Drafts are written as
   object versions in state draft.

---

## 4. Backend structure

### 4.1 Parts

| Part | What it does | State in the repository the plan was written against |
|---|---|---|
| API | The calls in section 3 | New routes in the engine |
| Router | Picks the bot and recipe, or builds a plan | New |
| Run worker | Claims runs from the queue and executes the loop | New (work runs inside the API process today) |
| Tool gate | The single path every tool call goes through: checks the tool is in the role, applies result caps, budgets, masking, the digit rule, and logs the step | New |
| Role toolkits | The tools of each bot (sections 7 to 9) | New |
| Envelope store | Kept things, their versions and links (section 5) | New |
| Workflow engine | Scheduling, multi-bot jobs, waiting for a person | Existing; gains an "agent job" node |
| Browser service | Holds live browser sessions for the UI tester | Existing jobs service; gains step-by-step sessions |
| File store | Screenshots, traces, full tool results, original documents | New interface; local disk first |
| Model gateway | One place for model calls, token caps and token logging | Existing provider code; gains caps and logging |

The last column describes the newer repository, not the target one. Section 14 says how to check the
target repository.

### 4.2 The run loop

```
claim run
build prompt
repeat until finish, budget spent, or cancel:
    model proposes one tool call
    tool gate: allowed? arguments valid? budget left?
    write run_step (started)
    run tool            -> full result to the file store, bounded summary to the model
    write run_step (finished, tokens, result handle)
    publish event
finish(parts[]) -> outcome card, drafts, proposals
```

- Budgets (steps, minutes, tokens) come from the recipe, or the role default: 15 steps for a question, 60
  for a site walk. They are checked on every step.
- A rejected digit gets one retry with the reason, then the run ends as partial. Dates and ids copied from the
  request are allowed.
- Bot loop limits: the same failed action repeated is detected over the last 20 actions; the final turn is
  reserved for `finish`.
- A run that stops at its budget ends as "partial, continue", with a resume token.
- No run state lives in worker memory. After a crash the run is rebuilt from `run_steps`; a finished tool
  is never run twice, and an acting tool carries a key so it runs once.
- Waiting for a person is a stored state. Approval resumes the run as a new step, so nothing before the
  pause runs twice. Each role has a review policy: always ask, or proceed.

### 4.3 What the model is given

In this order, so the first part can be cached:

1. The role: its guidance, guards and tool descriptions.
2. The recipe, if one matched (short description always; body when used).
3. The project outline for this subject, with "shown X of Y" on everything cut off.
4. Retrieved items: the platform searches the request text against kept things before the first step and
   includes the hits.
5. Recent steps. Only the latest result is in full; older steps shrink to one line; results stay as
   handles. After compaction the recipe is attached again.

### 4.4 Routing

1. The subject, if chosen, limits the roles. If a kept object is loaded, its type filters the recipes.
2. A word search over recipe aliases and test requests gives 3 to 5 candidates.
3. A small model chooses among them, or asks. It may choose no recipe: the request then runs on the role's
   general guidance.
4. If the request matches a multi-bot job, or needs types that only another bot produces, the router
   returns a plan instead.
5. A broad request with no subject ("check refunds are working") is looked up in the list of business
   things to find its process, application and dataset.

Every recipe's test requests are re-run as a routing check whenever a recipe changes.

The router may pick a recipe plus follow-on parts from the same bot, for a request such as "answer this,
and alert me weekly". A multi-bot job is defined like a recipe (aliases, test requests, its steps as
recipe ids, the business things it needs, and the rule for combining results) and sits in the same routing.

### 4.5 Ending a run: `finish(parts[])`

| Part | Meaning |
|---|---|
| `answer` | A result with its source, data date and definition used |
| `explain` | A definition or a quoted passage; no run needed |
| `open` | Open an existing kept thing |
| `track` | A finding or issue to follow |
| `build` | A draft: query, test, flow, process, table, workflow, app |
| `run` | A kept thing was run; here is the result |
| `clarify` | A question back, with options |
| `refuse` | What was looked for and not found, or why it is outside the role |
| `partial` | Stopped early; what was covered; continue |

### 4.6 Three ways work starts

A person asks; a schedule fires; an event arrives (a file lands, a kept thing goes stale). All three create
the same kind of run. Multi-bot jobs do not start by themselves in the first version.

### 4.7 What is recorded for control

For every run: who or what started it, the role and recipe version, each tool call with inputs and a result
summary, the source of each statement on the card, what a person kept or approved, and what was declined.
From that, per recipe: how often it is used, how often its drafts are kept, corrected or discarded, and
which requests it could not serve.

**The run manifest** is stored with every run and never deleted: recipe version, settings, role definition
version, model, the versions of the knowledge it was given, connection and environment, who started it
and who approved it.

---

## 5. Shared storage

### 5.1 One envelope for every kept thing

| Table | Holds |
|---|---|
| `objects` | id, type, project, subject, owner, pointer to the live version, health (ok, needs review, stale) |
| `object_versions` | Never edited after writing: number, parent version, state (draft, kept, discarded), payload, fingerprint, the run that created it, the recipe version |
| `links` | From a version to an object, pinned to a version or following the live one, with the part used (column, element, section), a type, and the far end's fingerprint so a change makes the link "suspect" |

What this gives every type without extra code: a draft is a version in state draft; keeping moves the live
pointer and undo moves it back; "what depends on this" is one query; "v3 available" means the pinned
version is not the live one.

- **Needs review:** a source the thing reads has changed.
- **Stale:** something it was built from has a newer version.

### 5.2 Work

| Table | Holds |
|---|---|
| `subjects` | Project, kind, the sources it is built on, environment |
| `threads` | A session: project, title, parent step if branched |
| `runs` | Thread, role, recipe version, trigger (person, schedule, event), status, budget, progress, the outcome parts |
| `run_steps` | One row per model call or tool call: tool, arguments, result summary, result handle, tokens, error, parent. Append-only |
| `proposals` | Actions, handoffs and links awaiting a person |
| `recipes`, `recipe_versions` | Recipes shipped with a role (loaded from files) and those saved by a project |
| `checks`, `check_results` | Scheduled checks (section 11) |
| `things` | The project's list of business things (section 10.3); stored as objects in the envelope |

Each bot adds side tables for its bulky, searchable internals (sections 7 to 9).

### 5.3 Files and lifetimes

Full tool results, screenshots, traces, recordings and original documents go to the file store. Postgres
holds a summary and a path.

| Kind | Kept for |
|---|---|
| Drafts | 30 days |
| Threads and run steps | 90 days |
| Ad hoc result rows | 7 days |
| Result rows of kept queries | 30 days |
| Trend points, alert snapshots, anything kept, anything in an evidence pack | Until discarded |

Every row carries a project id. Everything carries a version stamp: payload shape, fingerprint method,
recipe, tool. Columns marked sensitive are masked before any row reaches the model.

### 5.4 Rules on kept things

- A run is evidence, not a kept thing. When a person keeps a run, a `result` object is created that
  points at it, and the run is then exempt from deletion. So is anything a multi-bot job refers to.
- Two people on one subject: two drafts from the same parent are allowed. The second keep shows the
  difference and asks. Test sign-ins are booked per run.
- Never store a row per element per run; keep current elements and their changes.
- The outline sent to the model stays the same size whether a subject has ten kept things or a thousand.

---

## 6. Shared tools

| Tool | Does | Class |
|---|---|---|
| `finish(parts[])` | Ends the run | — |
| `thing.search`, `thing.get` | Reads the list of business things: where "refund" appears as a column, a screen field, a handbook term | Read |
| `thing.propose` | Drafts a new entry or a new place for an entry, with evidence | Draft |
| `handoff.input` | Reads the object version handed to this run | Read |
| `handoff.propose` | Checks an object against what another bot accepts, lists what is missing, creates a proposal for a person | Proposal |
| `finding.report` | A finding with expected, actual, steps and evidence | Draft |
| `sample.draw` | Picks items from a result with a recorded seed, optionally by group | Read |
| `table.*` | Generic tables. `table.read` is capped at 50 rows. The model adds rows only through `run.to_table` or with text a person typed | Draft |
| `workflow.*`, `app.*` | Loaded only when the request is to build one | Draft |

### 6.1 Building a workflow or an app from a request

- Path: the bot writes a plan; a person approves it; it is built as a draft and test-run once with sends
  and writes mocked; a person keeps it and switches it on.
- Steps a bot may use: schedule, webhook, form, start; run saved query (pinned version), read table, run
  kept tests (pinned suite); if, switch, loop, wait, merge; add row, update row; send email, approval;
  HTTP request to a connection the project already has. Not allowed: code steps, raw database steps, an
  AI agent step.
- An app reads tables and workflow results. It has no query of its own.
- A revision is a draft copy; the live one keeps running until the copy is kept. A change to a table's
  columns returns a dry run first.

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
| `flow` | A named path and what must be true before it starts |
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

---

## 9. Process analyst

### 9.1 The four parts

| Part | For the Process analyst |
|---|---|
| What the model sees | An outline of sections and code symbols, then the text of what it chooses to read |
| What is stored and grows | Claims, rules, process graphs, trace links, coverage |
| What runs without the model | Platform comparison of rule values; conformance through the Data analyst |
| The scheduled check | A re-check when a source changes |

### 9.2 Tools

| Tool | Parameters | Returns | Class |
|---|---|---|---|
| `source.list` | kind, changed since | Sources with rank (which wins), version, status, changed flag | Read |
| `source.changes` | source, two versions | Sections and code units added, removed, changed, moved, renamed, with word-level edits; everything that cites them and whether each quote is still present | Read |
| `outline` | source, parent, budget | Child headings, tables, lists, files or symbols with size, read or not, "N not shown" | Read |
| `find` | query, ranked or exhaustive, scope | Hits with a total and a cut-off flag; numbers normalised ("five hundred", 50000 cents), aliases applied | Read |
| `read` | ids, size cap | Text with positions and version; a table arrives cell by cell with its headers | Read; marks coverage |
| `code.refs` | symbol or value | Where it is defined, each occurrence with its role (read, write, import, test), where the value comes from (code, config, database, switch, unknown) | Read |
| `claim.add` | up to 20 claims | Each accepted or rejected with a reason and the matched position | Draft |
| `claim.search` | rule, source, text | Claims with quotes | Read |
| `rule.save` | rule | A named rule that claims attach to | Draft |
| `rule.compare` | rules or a scope | Differences written by the platform, including boundary cases; rulings applied; claims with no counterpart | Draft |
| `process.get`, `process.save` | process or graph | The graph. On save: dangling steps, one-exit decisions, steps with no claim, decisions with no "otherwise", steps with no performer | Draft |
| `process.constraints` | process | Order rules derived from the graph: "A before B", "A is always followed by B", "exactly once" | Read |
| `process.check` | process, mapping from step to event value, case id, activity and time columns | Runs through the Data analyst. Cases, conforming count, counts per kind of deviation with an example each, unmapped values, what could not be checked | Handoff |
| `coverage.report` | scope | Read and unread per source; tables and images skipped; rules with one source only | Read |

Reading a source in is a platform job, not a tool. Rulings and source rank are set by a person only.

### 9.3 What is stored

| Store | Fields |
|---|---|
| `sources`, `source_versions` | Kind (document, repository, config), title, rank, owner; per version a hash, when received, parser and its version |
| `sections` | Heading path, level, kind (text, table, list), hash of normalised text, page range, character span, the matching section in the previous version and how it matched |
| `table_cells` | Row, column, spans, text, row and column headers |
| `code_units` | A stable symbol string (repository, path, symbol), kind, lines, body hash, version. A config value is `file#key` |
| `code_occurrences` | Symbol, path, line, role, enclosing symbol |
| `claims` | Source and version, section or symbol, the quote, its character span and which occurrence, match status, the rule fields it supports |
| `rules` | Name, inputs, condition in a form the platform can evaluate, unit, who it applies to, outcome, must or may |
| `rule_values` | One row per rule per source: the condition and outcome that source gives. This is what gets compared |
| `process_graphs` | Nodes (start, end, task, either-or decision, parallel split, wait or timer, sub-process) with performer, claim and deadline; arrows with a condition and an "otherwise" flag; order rules |
| `differences` | Rule, field, value per source, boundary cases, kind (value, operator, unit, missing counterpart), status |
| `rulings` | A person's decision on a difference, with a reason and the versions it holds for |
| `coverage` | Per section and file: read or not, when, why skipped, how many claims |
| `conformance_runs` | Process, mapping, counts, deviations, unmapped values, what was not checked |

Trace links use the shared `links` table with types: derived from, implemented by, checked by, tested by,
evidenced by. They form the chain from a handbook sentence to a rule, to code, to a data check, to a screen
test, to evidence.

**Identity.** A section is its heading path plus a hash of its text. A re-flowed document does not look
like a rewrite; a renamed section is matched by title similarity and flagged for a person. Document
parsers' own ids do not survive a new version, so this identity is ours.

**For a process to be usable by the other bots**, each step also records: what must be true before it,
what can be observed after it, who performs it, the edge values worth testing (499, 500, 501), and which
table and status value show that it happened. A source records from when it applies; a ruling has an end
date. Conformance also covers time limits and lets a person accept a deviation. A trace link keeps a
separate "reviewed" fingerprint, and a suspect link stays suspect until a person clears it.

### 9.4 How it executes

**Reading a document in (fixed job, one model call per section).**
1. Parse with a layout-aware parser so tables keep their headers. Numbered list items are their own unit.
2. Build sections; store text with page and character span; list anything unreadable in coverage.
3. Match each section to the previous version: same, changed, moved or renamed.
4. Model call one: return quotes. Model call two: fill the rule fields for each accepted quote.
5. Platform check per quote: after normalising spaces and case, the quote must match the stored text
   exactly, and the value must appear inside the quote. Anything else is rejected.
6. Attach the claim to an existing rule or propose a new one.

**Reading code in.**
1. Index definitions and references with tree-sitter. The stock queries lack constants for Java and have
   nothing for SQL or COBOL, so they are extended.
2. List every comparison of an amount-like value against a literal or constant.
3. Each hit becomes a claim whose quote is the source line and whose fields come from the parsed
   comparison, not from the model.

**Comparing.**
1. Group values by rule; compare field by field after normalising units.
2. For conditions, generate inputs around every number that appears (one below, the number, one above)
   and evaluate each source's condition. This is what separates "over 500" from "500 or more".
3. Apply rulings. Report claims with no counterpart. Report "one source only" explicitly; never
   "no differences" when one side was not read.

**Checking real cases (with the Data analyst).**
1. Derive from the graph: allowed starts, ends and arrows, and the order rules.
2. The Data analyst orders events per case and counts deviations: skipped step, wrong order, repeat,
   invalid start or end, unknown step, exclusive-choice violation, incomplete parallel block.
3. The result lists what the method cannot decide.

### 9.5 Scope

In: comparing a document with code, two versions of a document, finding every place a rule appears,
drawing a process, checking real cases against it.
Out for now: scans and images, cross-repository chains, run-time values (reported as "unknown"),
discovering a process from event data alone, the full BPMN notation and file format.

### 9.6 What is reused and what is written

| Reused | Licence | Written by us |
|---|---|---|
| Docling: parser and document model | MIT | Section identity across versions |
| tree-sitter grammars and Aider's tag queries | Apache-2.0 (grammars to confirm) | Extensions for constants, SQL, COBOL |
| SCIP symbol format | Apache-2.0 | Comparison patterns for amounts |
| LangExtract quote alignment (exact mode) | Apache-2.0 | Rule evaluation at boundary values |
| diff-match-patch for version differences | Apache-2.0 | Conformance checks as SQL |

---

## 10. Bots working together

### 10.1 Types that can be handed over

Only a kept object version is handed over, with a short summary. The conversation is never passed. The
receiving bot starts fresh. Steps run in order; nothing writes in parallel.

| Type | Made by | Data analyst uses it to | UI tester uses it to | Process analyst uses it to |
|---|---|---|---|---|
| `metric` | Data | (own) | Check a figure on screen | Check against the handbook |
| `saved-query` | Data | (own) | | |
| `result` (a kept run) | Data | Compare, reconcile | Take a sample to check | Use as evidence |
| `finding` | Any | Count affected | Reproduce, make a test | Trace to a rule |
| `screen-flow` | UI | | (own) | Compare with a process |
| `test-suite` | UI | | (own) | |
| `test-result` | UI | See what the tests left behind | Re-run failures | Use as evidence |
| `process` | Process | Evidence each step | Test each step | (own) |
| `rule` | Process | Count violations | Test edge values | (own) |
| `difference` | Process | Count cases | Check on screen | (own) |
| `alert`, `workflow`, `app`, `table` | Any | Shown as dependents; go stale when a source changes | same | same |
| `verdict` | A multi-bot job | Exported, or attached to an evidence pack | same | same |
| `evidence-pack` | A person | A bundle of kept results, runs and screenshots; never deleted; exportable as a file | same | same |

Every type has a schema version, a screen part, a difference view and a list of its parts. Every pair of
bots, in both directions, has at least one carrying type.

A handoff starts in one of three ways: a person presses "Send to" on a kept thing; a bot proposes one;
a multi-bot job reaches its next step. The receiving subject must be in the same project. What the
receiver produces is linked as derived from the exact version handed over; when that source gets a new
version, a new handoff covers only the changed parts. A plain `table` is not accepted as such: a recipe
must name the columns it needs.

### 10.2 When several bots are selected

- The person may pick one bot, several, or automatic.
- If the job needs one bot, it runs as a single run.
- If it needs several, the plan card shows the steps in order with who does what. Bots the person did not
  pick but the job needs are shown as added, not dropped silently.
- Each step is its own run with its own budget. A person approves the plan once and each step still asks
  before it runs.

### 10.3 One list of business things per project

Each entry (refund, account, payment) records where the thing appears: the column, the screen field, the
handbook term, the API field. This is how "refund" means the same thing to every bot. Entries are versioned
objects with links, so a changed column or screen flags the entry like anything else. Bots propose entries
from evidence; a person confirms on a small form. A handoff that lacks a link reports it and opens that form.

### 10.4 Multi-bot jobs run on the workflow engine

"Run an agent job" is a node in the workflow engine. A multi-bot job is a workflow limited to four
node kinds.

| Node | Does |
|---|---|
| Agent job | One bot, one recipe, one input |
| For each | The same job per item (for example 25 sampled accounts); each item is its own run; capped at 50 |
| Join | Waits for several inputs and combines them by a stated rule ("any failed part fails the verdict") |
| Wait for person | Approval before the next step |

A job carries a context that every step reads: environment, build, period, data date. A step that
half-finishes is "partial" with its coverage, and the next step runs on the subset only if a person agrees.

In a "for each" step, an item is a pinned row reference; one confirmation covers the batch; the flow or
query takes the item as a parameter; the collected output is one typed result ("22 passed, 3 failed").
One kept thing may also be sent to two bots at once.

**Any combination within the bots' domains is allowed.** A request can weave together any of the bots'
skills; it does not have to match a job someone defined in advance. The same rule holds here as for a
single bot: a defined job steers, it does not permit.

- When a request needs more than one bot and no defined job matches, the planner composes the steps
  itself. It may only chain steps where the output type of one is a type the next accepts (10.1), and
  where the business things that link the subjects exist (10.3) or can be confirmed on the spot.
- The plan card shows the composed plan exactly as it shows a defined one. A person approves it, edits
  it or rejects it. Nothing runs before that.
- Within a step, the bot is free to use any tool in its role, as always.
- A composed plan that works can be saved as a defined job for the project, the same way a run is saved
  as a recipe. Defined jobs are more reliable and cheaper, because their routing and joins have been tested.
- What stops a combination is only this: no type carries the result from one bot to the next; a needed
  link between business things is missing and the person will not confirm it; or a step needs a tool or
  a kind of system no bot has. The plan card says which.

Jobs defined from the start: process to tests · rule to data check · finding to affected customers · data sample to screen
check · conformance of real cases · release validation across all three with one verdict.

### 10.5 Planned recipes per bot

| Bot | Recipes |
|---|---|
| Data analyst | Document this dataset · Answer a question · Explain a column or code · Compare two periods · Explain a changed number · Save and version a query · Weekly figure with alert · Reconcile to a known total · Pre-fill a tracker · Count violations of a rule · Count customers affected by a finding · Reconcile two datasets · Explain or tidy an existing query |
| UI tester | Map this site (person-led) · Walk and document a flow · Propose tests for a flow · Run kept tests · Validate a release (read-only) · Scheduled smoke check · Reproduce a reported issue · What changed since a build · Maker-checker flow · Flow needing test data · Check a screen against a process · Check sampled accounts on screen · Accessibility check |
| Process analyst | Explain a process · Map a process from documents · Compare handbook with code · Find every place a rule appears · What a handbook update affects · Compare two versions of a document · Turn a process into test steps · Turn a rule into a data check · Trace an anomaly to a rule |

---

## 11. Scheduled checks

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

## 12. Growing: knowledge, recipes, new bots

### 12.1 Project knowledge

Each item has a trigger description, a scope and a version. Items are retrieved by trigger match at the
start of a run and by search during it; they are not all loaded at once. The bot proposes, a person keeps.
A replaced item is kept with the dates it was valid.

Each entry also records:

- **Basis:** observed (read from the system; the evidence is a run id or a document hash), assumed
  (inferred, and shown as assumed until a named owner confirms), or stated (a person said so). An assumed
  entry cannot feed a check or a gate.
- **Scope** (environment, team), **owner**, **review date**, and the entry it replaces.
- A new decision on the same scope must replace or dispute the old one. Disputed entries are not used.
  A lapsed review date suspends the checks that depend on the entry.

### 12.2 A recipe

```
id, version, role, title
description            always loaded, short
body                   loaded when used
aliases[], test_requests[]     also the routing test set
accepts[], produces[]          types
things_required[]              business things that must be linked
tools[]                        optional narrowing of the role's toolkit
budget{steps, minutes, tokens}
forbidden[], needs_from_person[]
outcomes[]                     allowed finish parts
settings_schema                the settings form is generated from this
golden_cases[]
```

When a project keeps asking for the same thing, a person saves the run as a recipe for that project.
Recipes that many projects save are candidates to ship with the role.

A recipe saved by a project with chosen settings is shown as a **variant** (2.5). Each recipe has a
version and a change note. Things built on an older version show "new version available, here is what
changed"; moving to it is a recorded act; the platform team can retire a version by a date.

### 12.3 When more than a recipe is justified

| Add | Only when |
|---|---|
| A tool | A new way to observe, or a computation the model must not do. Never for a new phrasing |
| A store | The thing is reused across requests, compared for change, or linked to by part |
| A type | It comes with a schema, a screen part, a difference view and a parts list |
| A bot | A new kind of system with its own way of observing and its own memory |

### 12.4 Adding a bot

1. Which kinds of system does it work on? An existing kind costs nothing, and two bots on the same kind
   share its memory. A new kind needs a connector, memory with a sameness rule, a change check, search and
   outline, and screen parts.
2. Its recipes.
3. Any new tool, classed as read, draft or act.
4. Any new type.
5. Any multi-bot job it takes part in.

Any change to a role's guidance, tool descriptions or tool set must pass a fixed set of about 20 requests
for that role. Runs in flight stay on the version they started with. The set has a
held-back part, results are judged on outcomes, and new versions roll out gradually. A change of model is
treated the same way.

Every kind of system must supply: a rule for when two things are the same thing; an outline builder with
a size budget; search over its own objects; a runner for kept things that uses no model; a way to say
which parts an object depends on; a way to draw a difference; a fixed set of test requests. An acting
tool must supply its proposal form and its record of the result.

Worked examples of growth:

| Need | What is added | By whom |
|---|---|---|
| "Each month, list dormant accounts with activity" | Nothing. Asked once, then saved as a project recipe | The team |
| "Check this flow for accessibility problems" | One read tool in the UI tester role | Platform team |
| "Answer from the spreadsheet I was sent" | A new kind of system (uploaded file) under the Data analyst | Platform team |
| "Find what went wrong around 14:05" | A new bot, the Log investigator | Platform team |

### 12.5 Worked example: Log investigator (designed, built later)

Reads the bank's log system through a connector. We store no logs. The model sends structured arguments
and the connector writes the query.

| Tool | Returns |
|---|---|
| `log_count_by` | Top 20 groups with counts for a service, filter and time window |
| `log_patterns` | Top 15 message patterns with counts, first and last seen, two masked samples |
| `compare_windows` | What is new, gone or changed in rate against a baseline window |
| `log_sample` | Up to 20 masked lines |
| `trace_lines` | Up to 100 lines for one request id |
| `service_neighbors` | Upstream and downstream services |

It remembers known error signatures, normal volume per service by hour of week, and a service map. Every
query is tied to a hypothesis that ends as supported, refuted or inconclusive. It accepts a finding from
the UI tester and hands a result to the Data analyst. The platform, not the model, owns the budget and
the rule for stopping; "inconclusive" is a valid result. Its finding has fixed fields: time window,
scope, ranked signatures with counts, change against baseline, request ids, hypotheses ruled out.

---

## 13. Infrastructure

### 13.1 What the code lacked in the repository the plan was written against

The target may have closed some of these gaps by itself; check each one (section 14).

| Need | Today | Smallest fix |
|---|---|---|
| Job queue | Work runs inside the API process | The `runs` table, claimed by a worker loop |
| Step-by-step browser session | A job is a whole script | Session endpoints on the jobs service: start, act, read, idle timeout. The largest hidden item |
| Run state that survives a crash | None | `runs` plus `run_steps`, written before each tool runs |
| Cancel and budgets | In-process, hard-coded | A cancel flag and budget fields checked between steps |
| Token accounting | Not stored | Token columns on `run_steps`, tagged by reason (new, triage, repair, re-check) |
| Limit per source database and per site | Schedules fire together | A per-target limit and spread start times |
| Evidence cleanup | Never deleted | Nightly delete by age; video on failure only |

### 13.2 Where load bends

| Load | Limited by | Bends at |
|---|---|---|
| A person waiting (5 to 30 seconds) | Model speed, then the single engine process | Around 50 users |
| Long runs (site walk, document read-in) | Browser memory, tokens | The jobs service runs 2 jobs at once today |
| Scheduled re-runs, no model | Browsers, the bank's source database, evidence storage | First. 1,000 kept tests is about 8 browser-hours a day |

### 13.3 Stages

| Stage | Shape |
|---|---|
| Proof of concept | One machine, a background worker, 2 browsers |
| Pilot | The worker as its own process, 4 to 8 browsers |
| Wider use | A browser pool, object storage, quotas per team |

To avoid a rewrite, three rules hold from the start: no run state in worker memory, a project id on every
row, sessions addressed by id.

### 13.4 Cost, said honestly

The model's share does not simply shrink. Kept things need upkeep that uses the model: working out why a
test failed, repairing a locator, re-reading a changed handbook. Upkeep grows with the number of kept
things times how often their sources change. It is measured from the first day. Measured: cost per request by reason (new, triage, repair,
re-check), how long a kept thing survives, how many "needs review" items are waiting, and how often each
change detector raises a false alarm.

Token rules: handles instead of full results; only the latest result in full; hard caps in the model
gateway; a stable start to the prompt so it can be cached; a smaller model for routing and extraction.
A 40-step site walk that resends its history costs hundreds of thousands of input tokens, so these are
not optional. About 20 tools visible at once is a reviewer's estimate of the limit for accuracy.

---

## 14. What to do in the target repository

### 14.1 The situation

- The target repository forked long ago from the repository this plan was written against. In the parts
  the two share, the target is behind. In other parts it is ahead: it has added data processing on DuckDB
  and its own custom agents, which the plan's authors have not seen.
- The two cannot be connected. This package is the only thing that crosses over.
- So this plan cannot say which files exist in the target, and it was written without knowledge of what
  the target added. Paths named below come from the design repository and are hints.
- The task is to end with one coherent product: this design, fitted to and built on what the target
  already has.

### 14.2 Take stock of the target

Before planning, find what the target already has. For each item write down the files, tables, routes
and screens involved. This becomes part 1 of `CONVERSION-PLAN.md`.

**Things the plan stands on.** If one is missing, use the fallback.

| Look for | In the newer repository | If the target lacks it |
|---|---|---|
| A Python API service on Postgres | `apps/workflow-engine` (FastAPI) | Use whatever API service the target has |
| A workflow engine with nodes, executions and a scheduler | `apps/workflow-engine/src/engine`, `src/nodes` | Run multi-bot jobs as an ordered list of steps inside the run worker, and add a small scheduler table |
| A stream of events to the browser | `routes/streaming.py`, a Postgres event bus | Have the session screen poll `GET /runs/{id}` every second or two |
| A browser automation service using Playwright | `apps/jobs-service` (Node, TypeScript); it ran whole scripts only | A small Node service with session endpoints: start, observe, act, close, idle timeout |
| Model provider code | `engine/llm_provider.py` | One module that makes model calls, enforces token caps and logs tokens |
| Projects, with data connections and uploaded files | Routes for projects, connections, files | A project table and a way to register a dataset, an application and a document set |
| Builders for tables, workflows and small apps | Routes `tables.py`, `workflows.py`, `apps.py` | Leave the `build` outcomes for workflows and apps out until they exist |
| The web front end | `apps/workflow-studio` (React, Vite, lucide icons) | Use the screen files as the specification |

**What the target added by itself.** Study these first and in depth, because they change the plan most:

- **Data processing on DuckDB.** What it loads, where the data lives, how queries are written and run,
  what it stores of results, what limits and safety checks it has.
- **Custom agents.** How an agent is defined, what loop runs it, how tools are registered and called,
  what is logged, how it is given context, what it may write, how a person approves anything.
- Anything else that is not in the list of foundations above.

For each, write down what it does, how well it works today, and which parts of sections 4 to 12 cover
the same ground.

**Other things that overlap with the plan.** Search the target for anything that does these jobs today,
under any name:

- defining or listing bots, assistants, agents or skills;
- chat or conversation with a model, including its message tables;
- model tool definitions and the code that runs tool calls;
- knowledge, facts, notes or a knowledge base attached to a project or bot;
- writing, exploring, running or triaging UI tests;
- asking questions of data, saved queries, notebooks;
- reading uploaded documents or repositories;
- drafts, approvals or proposals made by a model;
- schedules or alerts attached to any of the above;
- a workplace, workspace, home or session screen for any of the above.

Check also for the gaps in section 13.1 (job queue, crash-safe run state, held browser session, token
accounting). They were missing in the design repository; the target may or may not have them.

### 14.3 Give every existing piece a verdict

Each piece found in 14.2 gets exactly one verdict. This is part 2 of `CONVERSION-PLAN.md`.

| Verdict | Meaning | What happens to it |
|---|---|---|
| **Adopted** | The target's own work does this job and stays. The design is changed to use it | Kept as the one implementation. Extended where the design needs more (14.4). The matching part of this plan is dropped or reshaped |
| **Merged** | Both have something the other lacks | One implementation that takes from both; the leftovers of each are deleted |
| **Foundation** | The plan builds on it (API service, workflow engine, browser service, model provider, projects) | Kept and changed freely to fit the plan. Its old interface is not preserved |
| **Converted** | Its logic is still wanted, in a new shape and place | Rewritten into the new part named in the plan; the old home is deleted in the same step |
| **Replaced** | The plan does the same job a different way | Deleted in the step that delivers the replacement |
| **Unrelated** | Nothing in this plan touches it (for example the workflow editor itself) | Left alone. Listed, so the person can confirm |

Adopted and Merged are the expected verdicts for the DuckDB data processing and the custom agents.
Replaced should be the exception for anything the target built after the fork, and needs a stated reason.

How ideas inherited from before the fork map to the new design, where the target still has them. For
anything the target has rebuilt since, use section 14.4 instead of this table:

| If the target has | It becomes | Verdict |
|---|---|---|
| Bot or assistant definitions that users create or edit | Three roles fixed in code (section 1.1); recipes for the adjustable part (12.2) | Replaced |
| Skills, playbooks or prompt templates per bot | Recipes | Converted |
| Chat sessions and message tables | `threads`, `runs`, `run_steps` (5.2) | Replaced |
| Chat or "ask" endpoints | `POST route`, `POST runs`, the run event stream (section 3) | Replaced |
| A loop that calls the model and runs tools | The run loop and tool gate (4.2) | Replaced |
| Tool definitions | The role toolkits (sections 6 to 9), all behind the tool gate | Replaced; reuse the code inside a tool where it does the same thing |
| Knowledge, facts or notes | Project knowledge items in the envelope (5.1, 12.1) and the list of business things (10.3) | Converted |
| Per-feature draft and approval tables | `object_versions` in state draft; `proposals` (5.1, 5.2) | Replaced |
| UI test cases, test runs, explore jobs | UI tester: flows, tests as step lists, runs, the application map (7.4) | Converted |
| Failure triage for tests | The triage step of the UI tester (7.5) | Converted |
| Query execution against a project's data connection | `query.run` behind the validation pipeline (8.5) | Converted |
| Saved queries, datasets, notebooks | `saved_query`, the column dictionary, runs (8.3) | Converted |
| Document upload and storage | Process analyst sources and sections (9.3) | Converted |
| Schedules for tests or queries | The check object (section 11) | Converted |
| A workplace, home or bots screen | The screens in `screens/` (section 2) | Replaced |

When unsure whether a piece is Replaced or Unrelated, ask one question: after the new design is in, would
a user still reach this piece and need it? If no, it is Replaced.

### 14.4 Fitting the design to what the target added

**What may change and what may not.**

| May change freely to fit the target | Must hold whatever is chosen |
|---|---|
| Names of tools, tables, endpoints and modules | Every statement on a result has a source (1.2) |
| Which engine runs a query; where results are stored | The model never produces numbers or comparisons itself; the platform computes them |
| Whether the run loop is new or the target's agent runtime | Drafts until a person keeps them; acting on another system only by an approved proposal |
| The exact set of tools per role, and how many roles there are | Every tool call goes through one checkpoint that bounds results, enforces budgets and logs the step |
| Table shapes, as long as versions, drafts and links exist | Kept work re-runs without the model (with the one exception in 1.5) |
| The order of building | A run survives a restart and can be cancelled |
| | Each role has a fixed toolkit and its own stored knowledge that grows (1.1) |

**The target's custom agents and the run loop of section 4.** Do not build a second agent runtime. Check
the target's runtime against this list and extend it where it falls short:

| The runtime must | Section |
|---|---|
| Record each step before the tool runs, and rebuild a run from that record | 4.2 |
| Enforce a budget of steps, time and tokens per run, and support cancel | 4.2 |
| Pass every tool call through one checkpoint | 4.1 |
| Return bounded tool results with a handle to the rest | 1.2 |
| End a run with typed outcome parts | 4.5 |
| Write only drafts, and turn actions into proposals | 1.2 |
| Carry a thread, so a follow-up sees earlier results | 4.3 |
| Start from a person, a schedule or an event in the same way | 4.6 |

Then decide how the three roles relate to the agents the target already has. The usual answers: a role
becomes one of the target's agents with a fixed toolkit; an existing custom agent becomes a recipe
inside a role; an existing custom agent that fits no role stays as its own role, built the same way
(12.4). If users can define agents freely in the target, the plan must say whether that stays, and if
it does, how such agents are held to the rules in the right-hand column above.

**The target's DuckDB data processing and the Data analyst of section 8.** The Data analyst was planned
to send SQL to the bank's own databases. DuckDB may be a better place for much of that work. Things to
consider, as suggestions from people who have not seen the target's code:

- If the target already loads data into DuckDB, that is likely the engine behind `query.run` and
  `metric.query`. The validation steps in 8.5 still apply; the SQL parser named there supports the
  DuckDB dialect.
- Uploaded files (8.7) are a natural fit: load into DuckDB instead of a temporary table.
- Stored results, and the tools that page, compare and copy them (`run.read`, `run.compare`,
  `run.to_table`), can live in DuckDB instead of Postgres rows.
- Column profiling, freshness and volume checks, learned bands (8.6) and the conformance checks of the
  Process analyst (9.4) are all analytical queries that DuckDB runs well.
- What DuckDB does not give: the meaning of the data. The metric definitions, column dictionary, join
  paths and verified examples (8.3) are still needed, wherever they are stored.
- Decide what is the source of truth when the same data is both in a bank database and in DuckDB, and
  how the answer card states the data date (8.4, step 8).

For any other addition in the target, do the same exercise: which section covers the same ground, which
of the two is kept, what is added to the one kept, what is deleted.

### 14.5 Keep it simple; keep the architecture clean

The plan should cover the whole design in this document. Simple here means each part is planned in the
plainest way that is correct. It does not mean leaving parts out.

**Simplicity.**

- Cover everything in sections 1 to 12 in the plan. You decide the order and how to slice the work.
- If a part turns out to cost far more than it is worth, or cannot be done well in the target, do not
  force it: say so under Decisions, with what was done instead.
- Work in slices that each run end to end, so there is always something working to check.
- Prefer what the target already has over something new that does the same job.
- No abstraction for a case that does not exist yet. Three roles do not need a plug-in system; they need
  three modules with the same shape.
- No new service, queue or store where an existing one will do.
- If two designs are equally good, take the one with fewer parts.
- Do not add things this document does not ask for.

**Clean architecture.**

- One direction of dependency: screens call the API; the API calls the run loop and stores; roles are
  called by the run loop; tools are called only through the checkpoint. Nothing reaches back up.
- One module per role, each with the same four things: its tools, its stores, its runner for kept work,
  its change check. A role never imports another role; they meet only through handed-over objects (10.1).
- The model sits behind one interface. Nothing else in the code talks to a model provider.
- Each tool is one small function with typed input and a bounded typed output. Shared behaviour (caps,
  budgets, logging, masking) lives in the checkpoint, never copied into tools.
- Storage access lives in one layer per store. Routes and tools do not write SQL inline.
- On the front end, one file per screen, data fetched in one place per screen, no demo data left in a
  wired screen.
- Follow the target's existing conventions for naming, layout, errors and tests, so the new code reads
  like the rest of the repository. Where those conventions are poor, say so under Decisions and pick one
  better convention for all the new code.
- Every module added has tests for its behaviour. The go/stop tests in 15.2 are in addition to these.

### 14.6 Removing old code

- A Replaced or Converted piece is removed completely: its source files, routes, database tables,
  front-end screens and navigation entries, its tests, its configuration and its documentation.
- Tables are dropped with a migration. **Existing rows in dropped tables are not carried over** unless the
  person asks; put this in the questions part of the conversion plan so they can object.
- Removal happens in the same step as the replacement, never "later".
- After each step: search the repository for the removed names and clear every leftover reference; the
  application builds and starts; the tests of Foundation and Unrelated pieces still pass.
- Do not keep an old function "in case". Version control is the archive.

### 14.7 Planning the screen changes

Part 4 of `CONVERSION-PLAN.md`. Work screen by screen.

1. List every component in section 2.4 with the mockup pages that show it.
2. For each, write: the old screen it replaces (if any), the route it lives on, and the backend call it
   will use.
3. Plan two passes. **Pass one:** the three files from `screens/` go in on one route, on demo data, and
   every screen they replace is deleted along with its navigation entry. **Pass two:** each component is
   switched from demo data to its backend call as that call is built, in the order of section 15. The
   matching entries in `demo.ts` are deleted as each one is wired; when the file is empty it is deleted.
4. The demo banner on a screen stays until that screen is fully wired.

Notes on the three screen files:

- They need only `react` and `lucide-react`, and were checked running by themselves with no other
  stylesheet.
- `workplace.css` scopes its colours to the outer element (class `sj-root`), so it does not change the
  rest of the application. Fonts are not included.
- At the top of `SubjectsPage.tsx` are three stand-ins (`PROJECT`, `BotAvatar`, `BotFrame`). Replace
  `PROJECT` with the open project and `BotFrame` with the application's page shell.
- The file is one large module because it was a mockup. Split it into one file per screen while wiring.
- Tool names shown inside some screens are out of date; use sections 6 to 9.

### 14.8 Planning the backend changes

Part 5 of `CONVERSION-PLAN.md`. For each slice of work you define, write these seven lines:

| Line | Content |
|---|---|
| Tables | Added (from sections 5 and 7 to 9) and dropped |
| Services | New modules, and which existing code is converted into them |
| Tools | Which tools from sections 6 to 9 arrive in this step |
| Routes | Added (section 3) and removed |
| Screens | Which components move from demo data to real calls |
| Deleted | Every Replaced or Converted piece that goes in this step |
| Proof | Which go/stop tests from section 15.2 are run, and what counts as passing |

The shared half (step 1) is the largest: envelope, runs and steps, worker, tool gate, `finish`, recipes,
routing. If the target's agent runtime is adopted, step 1 becomes "bring that runtime up to the list in
14.4". Either way, by the end of step 1 there is one runtime, and any other chat, tool-running or draft
mechanism is gone, because nothing after it may depend on them.

The build order in section 15.1 is a suggestion that assumed nothing existed. Choose your own order,
starting from what the target already does well. For example, if DuckDB data processing is solid, the Data analyst may come first and
need far less.

### 14.9 The conversion plan file

`CONVERSION-PLAN.md`, at the root of the target repository, with these parts:

1. **What the target has.** The inventory from 14.2.
2. **Verdicts.** One row per existing piece: where it is, verdict, what it becomes, the step that removes it.
3. **Fit with the target's own work.** From 14.4: for the DuckDB data processing, the custom agents and
   any other addition, what is kept, what the design gives up or gains, and what is deleted.
4. **Screen changes.** From 14.7.
5. **Backend changes.** From 14.8, one block per slice. State the module layout and the dependency
   direction once, at the top.
6. **Removal list.** Every file, table, route and screen that will be gone at the end.
7. **Decisions.** Anything this document left open and what was chosen.
8. **Questions for the person.** Including: confirm the Unrelated list; confirm existing rows are not
   carried over; anything in the target that fits no verdict.

Stop after writing it. Changing code is a separate piece of work that the person starts.

### 14.10 Where parts lived in the newer repository, for orientation only

| Plan part | Place in the newer repository |
|---|---|
| Screens | `apps/workflow-studio/src/features/subjects/` |
| API routes (section 3) | `apps/workflow-engine/src/routes/` |
| Tables (section 5) | `apps/workflow-engine/src/db/` with a migration |
| Run worker and loop | `apps/workflow-engine/src/engine/`, beside the workflow runner |
| Tool gate | `apps/workflow-engine/src/engine/` |
| Agent-job, for-each and join nodes | `apps/workflow-engine/src/nodes/` |
| Data analyst and Process analyst toolkits | `apps/workflow-engine/src/services/`, one package each |
| UI tester toolkit | Tool side in the engine; browser side in `apps/jobs-service/src/` |

---

## 15. Build order and tests that decide go or stop

### 15.1 Order

| Step | Build | Proves |
|---|---|---|
| 1 | Shared half: envelope, `runs` and `run_steps`, worker, tool gate with caps and budgets, `finish(parts)`, recipe loader, router, token logging. Alongside: the browser session spike (40 actions on one held session, two roles, kill and replay) | The loop; that the UI tester is buildable |
| 2 | Data analyst on one real dataset, starting with "document this dataset" | One bot end to end |
| 3 | Two more recipes with no code touched | That recipes are enough for new jobs |
| 4 | UI tester on one named flow recorded by a person | Second bot |
| 5 | The list of business things, the agent-job node, and one handoff using a hand-written process | Cross-bot |
| 6 | Process analyst: claims, quote check, platform comparison, coverage | Third bot |
| 7 | Scheduled checks with learned bands; conformance; release validation | The joined-up jobs |

### 15.2 Go or stop tests

| Question | Test | Pass |
|---|---|---|
| Does the model invent numbers? | 30 requests; count digits in free text that trace to no result cell | Zero |
| Does it catch wrong SQL? | Seed a one-to-many join and an undocumented code column | A warning or a question every time |
| Does it duplicate definitions? | One metric asked in 10 wordings | At most 1 new saved query |
| Can it explain a changed number? | Change the data, then the query version | The card names the right cause both times |
| Can screens be told apart? | Hand-label 30 observations | 90% agreement |
| Is an observation usable? | Act on row N of a table, 20 times | 20 of 20 |
| Do recordings replay? | 3 model-free replays with fresh data | 3 of 3 |
| Is change detection quiet? | Same suite twice on an unchanged build, then change one label and remove one button | Empty, then exactly 2 items |
| Are claims read correctly? | Hand-label 30 claims | Measured before comparison is built |
| Does comparison find real gaps? | Plant 10 differences; delete one check from the code | Found against false counted; the deleted one reads "missing" |
| Do runs survive a restart? | Kill the engine mid-run | "Interrupted, continue" |
| Is the source database safe? | Schedule 200 queries in the same minute | Queued, not fired together |

Breadth is not the main risk. Two things decide whether the target is reached: whether kept tests stay
stable as the application changes, and whether generated SQL is right on the bank's real tables.

---

## 16. Licences to clear

| Library | Licence | Consequence |
|---|---|---|
| pm4py | AGPL-3.0 | Design reference or a separate test oracle only, unless legal clears it |
| WrenAI, older pipeline | AGPL-3.0 | Same; its current code is Apache-2.0 |
| Skyvern | AGPL-3.0 | Ideas only |
| Soda Core 4 | Elastic License 2.0 | Check before use |
| Doorstop | LGPL-3.0 | Take the design, not the code |

---

## 17. Open decisions and what is not verified

### 17.1 For people to decide

| Decision | Recommendation |
|---|---|
| Who owns kept things and clears "needs review" | A named steward per subject |
| Who documents the first dataset | An operations expert, with hours agreed first |
| Cost ceiling per request | Measure for two weeks under hard caps, then set it |
| What happens when a go/stop test fails | Narrow that bot's scope once and retest, then stop |
| How long each build step takes | Not sized |

### 17.2 Not verified

- Nothing was built or run. Tool counts, the 80-element cap and the budgets are proposals.
- The research in `research/` was a reading of open-source code without running it, done by research
  agents. This plan uses the build lists at the end of each file; the rest of each file was not
  cross-checked.
- Commercial tools were read from public documentation only; several pages were behind sign-in.
- Whether the Python binding of Playwright exposes the same snapshot options as the JavaScript one.
- Whether sqlglot's lineage is good enough on the bank's dialects.
- Browser memory per session is an estimate.
- "Every statement has a source" has no counterpart in any product surveyed, so only our own go/stop
  tests can validate it.
- Security was set aside for this stage on purpose.

### 17.3 Earlier ideas that later plans neither restated nor dropped

These come from the earliest plan files. Nothing later contradicts them, but nothing confirms them either.
Treat each as a candidate and decide.

| Idea | Content |
|---|---|
| It asks once | An answered question becomes a decision entry with the reason and the rejected option. "Remember this for the project" is ticked by default |
| A correction sticks | A person's correction is an override on that item, re-applied after every re-run. If the new result differs, the person is shown both |
| Never-store list | Credentials, personal data and account numbers are blocked where knowledge is written |
| Outside content | Content from outside the project's own systems cannot become knowledge without a person |
| Limits per subject | Set by the platform team; the screens show 40 facts and 20 tracked items per subject |
| Second approver | A second person approves rules and writes; a kept query that feeds a check is reviewed by a second person and reconciled to a known total |
| Labelled examples per query | Each query version must pass about 20 labelled examples (should count, should not) |
| Queue priority | A person waiting comes before scheduled work, which comes before upkeep |
| Limits when claiming work | Per project, per bot and per connection; a production database gets one query at a time unless raised. Budgets also per bot per day and per project per month |
| Failure handling | Model unavailable: retry with backoff, then a fallback model, then wait with the reason shown. A worker silent for 60 seconds is re-queued. A schedule that fails twice in a row is paused and shows "needs you". After scheduler downtime, due items inside a catch-up window run once and older ones are recorded as skipped |
| Known-answer proof | 30 tasks with analyst-written answers on a frozen copy (10 repeats, 10 new, 10 traps), run with no memory, with this design, and with a plain searchable wiki. Pass: 15 points better on repeats, 5 on new, no more than 5 worse on traps, no withdrawn entry used, and 10 points better than the wiki or equal for under a third of the human effort. The same set then runs on every change to knowledge, a definition or the model |
| Value tests | Ask five team leads for the hours per week lost: stop if nobody can name a number. Five to eight real users for two weeks: stop if refusals and clarifying questions exceed about 30%, or fewer than half return in week two |
| UI tester on production | One review wanted it on non-production only; the capability target includes smoke checks on production with fill and submit removed. Unresolved |

