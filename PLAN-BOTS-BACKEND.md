# Bots: backend infrastructure

> **Consolidated in `PLAN-MASTER.md`.** That file is the single plan; where it and this file disagree, it wins.

How the system in `PLAN-BOTS.md` runs: which processes exist, what each owns, how a work moves through them, and
how it grows from one machine to many. `PLAN-BOTS.md` section 6 has the tables and routes; this document is about
the machinery around them.

Contents: 1 Principles · 2 What exists today · 3 The picture · 4 Components · 5 Life of a work · 6 Life of a
routine · 7 Data · 8 Safety · 9 Failure and recovery · 10 Scaling · 11 What to watch · 12 Build order


## 1. Principles

1. **Postgres is the only source of truth.** Bots, works, outputs, knowledge, skills, jobs and events are rows.
   A process can die at any point and another can pick the work up from the rows. No bot keeps state in memory or in
   files, which is the main difference from Hermes Agent and OpenClaw.
2. **The bot has no machine of its own.** A bot is a row plus what it has learned. When it works, it borrows a
   worker, a browser and a sandbox for the length of a step. Logins and files that must survive are stored against
   the project's connection, not inside a machine. This is what lets fifty bots cost nothing while idle.
3. **Everything a bot does goes through one gate.** A bot never talks to a database, a site or a repository
   directly. It calls a tool; the tool gateway checks access, records the call, and runs it.
4. **Learning is a separate job.** The worker that does the work never writes knowledge or skills. A review job
   proposes; the server validates; a person or a policy keeps.
5. **Add a service only when a number says so.** Start with the engine, Postgres and the browser service that
   already exist. Section 10 says which measurement triggers each split.


## 2. What exists today

| Piece | Where | What it already does |
|---|---|---|
| Engine | `apps/workflow-engine` (FastAPI) | Routes, workflow runner, notebook runner, workspace layer |
| Postgres | schema `"workflow-app"` | All state; `LISTEN/NOTIFY` event bus for live updates (`engine/pg_event_bus.py`) |
| Scheduler | `engine/cron_scheduler.py`, `services/module_schedules.py` | Fires schedules from rows |
| Recovery | `engine/stale_reaper.py`, `engine/task_resumer.py` | Finds runs whose worker died; resumes waiting tasks |
| Sandbox | `src/sandbox` (bubblewrap) | Runs user code with no access to the host |
| Broker | `src/broker` (policy, tokens) | Lets sandboxed code call nodes under a policy |
| Browser service | `apps/jobs-service` (Node, Playwright) | Browser runs, goal-driven exploration, live frame, pause and takeover, secret masking |
| Model access | `engine/llm_provider.py` | One call for Gemini, OpenAI, Anthropic and compatible proxies |
| Secrets | `credential_service`, `secret_service` | Encrypted at rest with the engine key |
| Project knowledge | `project_knowledge` | Facts for the builders, full-text indexed |

So the new machinery is small: a job table, a bot worker loop, a tool gateway, a review job, and stored browser
state. Everything else is reuse.


## 3. The picture

```
                         ┌───────────────────────────── Studio (browser) ─────────────────────────────┐
                         │  Roster · Bot · Work · Knowledge · Ask          live updates over SSE       │
                         └───────────────▲───────────────────────────────────────────▲────────────────┘
                                         │ HTTP                                      │ events
┌────────────────────────────────────────┴───────────────────────────────────────────┴────────────────┐
│ API  (engine, stateless)                                                                             │
│  routes: bots · works · knowledge · skills · routines · search · ask        authorize() on every call│
└───────┬──────────────────────────────┬──────────────────────────────┬───────────────────────────────┘
        │ rows                         │ enqueue                      │ NOTIFY
┌───────▼──────────────────────────────▼──────────────────────────────▼───────────────────────────────┐
│ Postgres                                                                                             │
│  bots · notebooks/outputs/threads · memory_entries · skills · uses · proposals · routines            │
│  bot_jobs (queue) · tool_calls (ledger) · events · credentials · browser_state                       │
└───────▲──────────────────────────────▲──────────────────────────────▲───────────────────────────────┘
        │ claim (SKIP LOCKED)          │ claim                        │ due rows
┌───────┴────────────┐   ┌─────────────┴───────────┐   ┌──────────────┴──────────┐
│ Bot workers        │   │ Review workers          │   │ Scheduler               │
│  agent loop        │   │  propose knowledge and  │   │  routines → jobs        │
│  one phase per job │   │  skill changes          │   │  nightly upkeep         │
└───────┬────────────┘   └─────────────┬───────────┘   └─────────────────────────┘
        │ tool calls                   │ model calls
┌───────▼──────────────────────────────▼──────────────────────────────────────────────────────────────┐
│ Tool gateway   access check · approval · ledger · origin marking · secret injection                  │
└───┬──────────────┬───────────────┬───────────────┬───────────────┬──────────────────────────────────┘
    │              │               │               │               │
┌───▼─────┐  ┌─────▼──────┐  ┌─────▼──────┐  ┌─────▼──────┐  ┌─────▼───────┐
│ Notebook│  │ Browser    │  │ Sandbox    │  │ Model      │  │ Connections │
│ runner  │  │ service    │  │ (code)     │  │ gateway    │  │ SQL, Mongo, │
│ (steps) │  │ Playwright │  │ bubblewrap │  │ budgets    │  │ HTTP, git   │
└─────────┘  └────────────┘  └────────────┘  └────────────┘  └─────────────┘
```


## 4. Components

### 4.1 API

The engine's routes. Stateless: any number of copies behind a load balancer. It never runs a model call or a browser
inside a request; it writes rows and enqueues jobs. Live updates reach the studio over the existing server-sent
events path fed by `LISTEN/NOTIFY`, so the roster and the Work screen stop polling.

### 4.2 Job queue

One table, claimed with `FOR UPDATE SKIP LOCKED`. No separate queue service to run, and a job is created in the same
transaction as the row it is about, so a job can never exist without its work or the other way round.

```
bot_jobs
  id, project_id, bot_id null
  kind          phase | review | routine | reindex | upkeep
  ref           jsonb            -- {notebook_id, phase_id} | {routine_id} | ...
  state         queued | running | waiting | done | failed | cancelled
  priority      int              -- a person waiting > a routine > upkeep
  run_after     timestamptz      -- for retries and delays
  attempts, max_attempts
  claimed_by, heartbeat_at
  budget        jsonb            -- steps, tokens, seconds allowed
  spent         jsonb            -- steps, tokens, seconds used
  error, created_at, started_at, finished_at
  UNIQUE (kind, ref) WHERE state IN ('queued','running','waiting')   -- one live job per phase
```

Limits enforced at claim time: jobs running per project, per bot (one phase at a time, so a bot never works on two
things at once), and per connection (a production database gets one query at a time unless raised).

### 4.3 Bot worker

A loop that claims a `phase` job and runs the agent loop for that phase:

1. **Assemble context** once and freeze it: bot instructions and core notes, the skill index, matching knowledge
   entries under a budget, the request, the state of the work's outputs. Record every entry and skill loaded as a
   `knowledge_uses` row.
2. **Loop:** ask the model for the next tool call, send it through the tool gateway, append the result. After each
   call: write a heartbeat, add to `spent`, check the budget, check for a cancel or a steer note from a person.
3. **Stop** when the model finishes the phase, a blocking question is open (`state = waiting`, the worker is
   released), the budget is spent, or a person stops it.
4. **Hand over:** mark the phase done and enqueue a `review` job in the same transaction.

The loop's conversation is stored step by step (`bot_job_steps`: request, tool call, result reference), so another
worker can continue a job whose worker died, and so the review job has the full record. A long conversation is
compacted by summarising old steps; before that happens, anything not yet written to an output is saved to the
phase's notes (OpenClaw does this for the same reason: a summary must not be the only copy).

A worker is the engine's own code run with a different entry point (`python -m src.worker bots`). On one machine it
is a background task in the engine process, as the scheduler is today.

### 4.4 Tool gateway

The single place a bot's action passes through. For every call:

1. **Is it allowed?** The tool is in the bot's set, and the connection or login is in `bot_access`.
2. **Hard limits** no rule can lift: destructive statements without a condition, writes to a read-only connection,
   a host outside the connection's allowed list.
3. **Does it need a person?** By the bot's approval rule and the kind of action. If yes, it becomes a pending change
   with a question and the job goes to `waiting`. The first answer wins and is recorded.
4. **Run it** through the piece that already does that work (notebook runner, browser service, sandbox, model
   gateway). Secrets are injected here and never appear in the model's context.
5. **Record it** in `tool_calls`: who, what, arguments with secrets masked, result reference, duration, cost, and
   the origin of the result (the project's own system, or outside content).
6. **Mark origin.** A result that came from outside content marks the rest of the phase, so proposals drawn from it
   need a person.

```
tool_calls
  id, job_id, project_id, bot_id, work_id, phase_id
  tool, args jsonb (masked), result_ref, origin
  status ok | error | denied | waiting_approval
  ms, tokens_in, tokens_out, cost, created_at
```

### 4.5 Review worker

Claims `review` jobs. No tools, one or two model calls.

1. **Rule-based proposals** first, with no model: answers given, corrections made, outputs kept.
2. **Model review:** gets the phase's steps and the entries and skills it used; returns a list of operations as
   JSON (add or replace an entry, patch a skill, mark something out of date) each naming its source step.
3. **Validate** on the server: the source exists, the text it patches matches exactly, nothing loses more than a
   quarter of its content, text bound for a prompt passes the instruction-pattern scan, origin rules hold.
4. **Store** as `learn_proposals`. Kinds on the project's auto-keep list are kept at once; the rest wait for a
   person on the Work screen.
5. **Record outcome** on the phase's `knowledge_uses` rows (finished, failed, corrected), which is what makes a
   skill's reliability a number.

Scheduled runs and sub-tasks do not get a review job.

### 4.6 Scheduler

The existing scheduler loop, reading `routines` as well as module schedules. For each due row: advance
`next_run_at` first, then enqueue a `routine` job. A routine whose target is a workflow or a check runs on the
workflow engine with no model. A routine whose target is a request starts a work for its bot with questions turned
off; a run with nothing to report says so and sends nothing.

Nightly upkeep jobs: mark unused bot-written skills stale and archive them, flag entries not checked for a long
time, recount search statistics, delete old job steps past retention.

### 4.7 Browser service

`apps/jobs-service` as it is, plus stored state. A browser step asks for a context for a connection; the service
loads that connection's saved cookies and local storage (encrypted in Postgres), runs the steps, and saves the state
back if it changed. A login a person completes once through takeover is then available to every bot with access to
that connection, on any machine. Password and one-time-code fills come from the credential service and are masked in
traces, as today.

Each run gets a fresh browser context; nothing else carries over between runs. This is the "own computer" of the
commercial bots reduced to the two things that matter for our work: a browser that stays logged in, and files that
persist (below).

### 4.8 Files

A bot's working files (downloads, exports, screenshots, generated documents) go to the engine's file storage under
the work, and appear as outputs. A repository is cloned read-only into a per-connection cache keyed by commit, shared
by every bot that reads it; the Process analyst's index of that repository is knowledge with the commit as its
fingerprint.

### 4.9 Model gateway

`engine/llm_provider.py` with three additions: a budget check before each call (per job, per bot per day, per
project per month), a usage row after it, and a fallback model when the first is unavailable. Each bot can name its
model; the review job can use a cheaper one. Prompt caching is kept effective by the frozen context of 4.3.

### 4.10 Search

Postgres full-text over entries, skills, output versions and answers, as built in the first slice. One function,
one ranking, used by the bot's `search_knowledge` and `search_work` tools, by the Knowledge page and by Ask. A
`pgvector` column is added later only if a test set of real questions shows full-text missing things.


## 5. Life of a work

"Check how often the resolution code is missing, by week", handed to the Data analyst.

| # | What happens | Where | Rows written |
|---|---|---|---|
| 1 | Person submits the request | API | `notebooks` (with `bot_id`), `workspace_phases`, `bot_jobs` (phase, queued), event |
| 2 | A worker claims the job | Bot worker | `bot_jobs` running, heartbeat |
| 3 | Context is assembled: the bot knows the metric definition and has a skill "Weekly missing-rate by channel" | Bot worker | `knowledge_uses` (loaded) |
| 4 | The bot opens the skill and follows it: adds a query step, runs it | Tool gateway → notebook runner | `notebook_cells`, `notebook_cell_results`, `tool_calls`, `knowledge_uses` (followed) |
| 5 | It writes the chart and the table | Tool gateway → workspace service | `workspace_outputs`, versions, events; the tabs appear live |
| 6 | It is unsure whether bot-closed conversations count and asks | Tool gateway → threads | `workspace_threads`; job `waiting`; the worker is released |
| 7 | The person answers "Count them" with Remember ticked | API | thread answered; `memory_entries` (decision); `learn_proposals` (kept); job back to `queued` |
| 8 | A worker continues from the stored steps, updates the chart, finishes | Bot worker | new output version; phase done; `bot_jobs` (review, queued) |
| 9 | Review: proposes "WhatsApp is the worst channel since 17 Nov" and a patch to the skill ("ask about bot-closed conversations first") | Review worker | `learn_proposals` (proposed); uses marked `finished` |
| 10 | The person keeps the fact, keeps the patch | API | `memory_entries`; `skill_versions` |
| 11 | Next week the same request: no question asked, one step fewer | — | The measures in `PLAN-BOTS.md` section 8 move |
| 12 | After five clean uses the skill page offers "Turn into a workflow"; the person accepts | API → Keep | a check and a `routines` row; from then on no model is involved |


## 6. Life of a routine

| # | What happens | Where |
|---|---|---|
| 1 | Monday 09:00: the row is due; `next_run_at` moves to next Monday; a job is queued | Scheduler |
| 2 | Target is a check: the workflow engine runs the stored query and compares with the threshold | Workflow runner |
| 3 | Under the threshold: a `routine_runs` row with status `quiet`; nothing is sent | — |
| 4 | Over the threshold: status `ok` with a summary; delivered to the inbox (and email or a webhook if set); the work it belongs to gets a new output version | API, delivery |
| 5 | It fails twice in a row: the routine is paused and its bot shows "Needs you" on the roster | Scheduler |


## 7. Data

| Kind | Store | Notes |
|---|---|---|
| Everything in section 6 of the plan | Postgres | Row-level `project_id` on every table; later a `team_id` for row security |
| Queue and ledgers | Postgres (`bot_jobs`, `bot_job_steps`, `tool_calls`, `routine_runs`) | Partition `tool_calls` and `bot_job_steps` by month; retention 90 days by default |
| Large results, screenshots, traces, exports | File storage (local disk today, object storage later) | Rows hold references |
| Secrets and browser state | Postgres, encrypted with the engine key | Decrypted only inside the tool gateway and the browser service |
| Repository caches | Worker disk, keyed by commit | Can be rebuilt; never the only copy of anything |

Nothing is stored in a worker that cannot be rebuilt from Postgres and file storage.


## 8. Safety

- **Access is a list, not a habit.** A bot can only reach the connections and logins on its `bot_access` rows, and
  the tool gateway is the only code that holds credentials.
- **People decide consequential things.** Writes to a real system are pending changes until someone applies them,
  unless the bot's rule for that connection says otherwise.
- **Outside content cannot teach.** Text from a web page or a third-party response can be shown in an output but
  cannot become knowledge or a skill without a person. This is the main defence against a page that contains
  instructions.
- **Scan what goes into a prompt.** Entries, skills and notes are checked for instruction-like text when written
  and again when loaded; a flagged item is left out of the prompt and shown as flagged on its page.
- **Code runs in the sandbox** with no network unless the step declares the hosts it needs.
- **Every action is on the ledger** with who, what and when. The audit view is a filter over `tool_calls`,
  `workspace_events` and proposal decisions.
- **Budgets stop runaways:** steps, tokens and seconds per job; per bot per day; per project per month. A job that
  hits a budget stops with a clear reason and can be continued by a person.
- **Identity:** every route calls `authorize()`. When login exists, roles map to actions (`bot.manage`,
  `knowledge.write`, `skill.approve`, `routine.manage`) in that one place.


## 9. Failure and recovery

| What fails | What happens |
|---|---|
| A worker dies mid-phase | No heartbeat for 60 s: the reaper puts the job back to `queued`; the next worker continues from the stored steps. A tool call that was in flight is checked on the ledger before being repeated; writes are never repeated automatically. |
| The model is unavailable | Retry with backoff, then the fallback model, then the job waits with a reason shown on the Work screen. |
| A browser run hangs | The browser service's own timeout ends it; the step fails with the trace attached; the bot can retry once. |
| A connection is down | The step fails as today; after two failures in a phase the bot stops and asks. |
| The review job fails | The work is unaffected. The job retries; after three attempts it is dropped and the work shows "Nothing learned (review failed)". |
| A bad entry or skill was kept | Undo on the entry or restore a skill version; both are one click and are themselves recorded. |
| The scheduler was down over a due time | On start, routines due within the catch-up window run once; older ones are skipped and recorded as skipped. |


## 10. Scaling

| Stage | Shape | Move on when |
|---|---|---|
| **1 One machine** | Engine with workers and scheduler as background tasks; Postgres; browser service | A phase waits more than a few seconds for a free worker, or the API slows while bots work |
| **2 Split by role** | API ×N, bot workers ×N, review workers ×1-2, scheduler ×1 (with a lock), browser service ×N; same Postgres | Postgres CPU is the limit, or the job table is the hot spot |
| **3 Tune the database** | Read replica for search and the roster; partitioned ledgers; connection pooling; `pgvector` if needed | Browser runs dominate cost or queue time |
| **4 Elastic browsers and sandboxes** | Browser and sandbox pools that grow with the queue; object storage for files | Teams need hard isolation from each other |
| **5 Isolation per team** | Row security by team; separate worker pools and budgets per team; optional separate database | — |

What keeps this cheap: an idle bot uses no compute; a waiting job holds no worker; a skill that became a workflow
uses no model. Cost grows with work done, not with the number of bots.


## 11. What to watch

- **Queue:** time from queued to running, by kind; jobs waiting on a person and for how long.
- **Work:** steps, tool calls, tokens and cost per phase; share of phases that ended by budget.
- **Learning:** proposals per phase; kept versus discarded; questions per work over time for the same bot; share of
  context that came from memory; skills with five clean uses; skills turned into workflows.
- **Safety:** denied tool calls, approvals asked and their answer times, flagged entries.
- **Health:** worker heartbeats, reaper recoveries, model errors and fallbacks, browser run failures.

Each number comes from a table that already has to exist (`bot_jobs`, `tool_calls`, `knowledge_uses`,
`learn_proposals`), so the first dashboard is a set of queries.


## 12. Build order

This is the infrastructure view of phases 5 to 9 in `PLAN-BOTS.md`. Phases 1 to 4 (bots, knowledge, skills,
routines, search) are storage and screens and are being built first.

1. `bot_jobs` with claim, heartbeat, limits and the reaper hook; worker entry point running inside the engine.
2. Tool gateway with access check, ledger and the first tools (steps, outputs, questions, search).
3. Bot worker loop with stored steps, budgets, waiting and continue; the Data analyst end to end.
4. Review worker: rule-based first (already in the storage slice), then the model review with validation.
5. Routines on the scheduler with run records and delivery.
6. Stored browser state per connection; the UI tester end to end.
7. Repository cache and index; the Process analyst end to end.
8. Live updates over server-sent events for the roster and the Work screen.
9. Split workers out of the engine process; budgets per bot and project; the audit view.

## 13. Running for years

A project may use the same bots for years, and a data team will keep asking new things of the same tables. Without
limits, the store grows until the bot is slower, costlier and less right than on day one (see PLAN-BOTS.md 4.6: old
notes that were once true are the main cause of wrong answers). The rules below keep learning bounded. None of them
needs a person to tidy up by hand.

### 13.1 What a bot is allowed to learn

A bot does not learn "anything it sees". Each use case in the catalogue (`services/bots/catalogue.py`) declares the
kinds of thing it may record:

| Use case | May record | Never records |
|---|---|---|
| Stuck payments check | which tables and columns hold payments, the settlement window, decisions people gave ("leave bot-closed wires out") | row values, account numbers, amounts |
| Missing resolution codes | which column means "closed", known gaps (a week the feed was down), thresholds people chose | conversation text, customer ids |
| Walk a site | what each page is for, how to log in, flows that work | passwords, personal data seen on a page |

The review worker drops any proposal outside that list before a person sees it. So learning is flexible inside a use
case and closed outside it, which is the same rule the bots follow for work.

### 13.2 Limits

| Limit | Default | When it is hit |
|---|---|---|
| Core notes (always in the prompt) | 2,000 characters per bot | the bot must replace or shorten a line to add one |
| Entries per subject (one table, one page) | 40 | the consolidation job merges before new ones are kept |
| Active entries per project | 5,000 | oldest unused entries go out of date first |
| Skills per bot | 50 active | a new skill needs an old one archived |
| Proposals per work | 10 | the review pass keeps the 10 with the most evidence |
| Proposals waiting on people | 30 per project | the review pass stops proposing until the queue is worked down |
| Review-pass model spend | a daily budget per project | the pass is skipped and the skip is logged |

The limits live in the bot definition, so the platform team sets them and a project cannot raise them.

### 13.3 How an entry ages

Every entry carries `last_used_at`, `last_confirmed_at` and a fingerprint of what it was learned from (a table's
columns, a page's structure, a file's hash).

1. **Fingerprint changed** (a column was dropped, a page was rebuilt): the entry is marked out of date at once and is
   no longer given to the bot. The next work on that subject re-checks it.
2. **Not used for 180 days**: it moves to `stale`. Search still finds it, the bot does not get it.
3. **Stale for 180 more days**: it moves to `archived`. It stays in the database for audit and leaves the search index.
4. **Decisions from people** do not expire by time. They get a re-confirm date (one year by default) and the person
   who gave the decision, or the project owner, is asked "is this still right?" in the Needs you list.
5. **Forgotten** entries are excluded in the query itself on every read path, so nothing can read one by accident.

### 13.4 Consolidation

A nightly job per project, run as a `bot_jobs` row like any other work:

- finds entries about the same subject that say the same thing and merges them into one, keeping every source link;
- finds entries that contradict each other and opens one question for a person, instead of keeping both;
- rewrites a subject with more than 40 entries into a short summary entry plus the detail entries, so the bot reads
  the summary first and opens detail only when it needs it;
- recomputes each skill's success rate from `knowledge_uses`, and moves a skill that failed 3 times in a row to
  "needs review".

The job proposes; merges of entries that came from a person's decision wait for that person.

### 13.5 What the bot reads at the start of a work

The cost of a work must not grow with the size of the store. At the start the bot is given a fixed budget:

- its definition and core notes (fixed size);
- the project brief (fixed size);
- the top entries for the subjects this use case touches, ranked by text match, how recently they were confirmed and
  how often they helped, cut off at about 2,000 tokens;
- the titles of the skills that match, not their text.

Everything else it fetches with a search tool call when it needs it. So a project with 50 entries and one with 5,000
start a work with the same prompt size.

### 13.6 Storage growth

| Table | Growth | Plan |
|---|---|---|
| `memory_entries`, `skills` | bounded by 13.2 | nothing needed |
| `*_versions` | a few per entry per year | keep all (audit) |
| `knowledge_uses` | one row per entry per work | partition by month; keep 24 months online, then roll up to counts |
| `tool_calls` | hundreds per work | partition by month; 13 months in Postgres, then to object storage as files, per the bank's retention rule |
| `learn_proposals` | up to 10 per work | discarded ones deleted after 90 days; kept ones stay |
| output versions | one per changed output per run | keep the last 20 versions per output plus any version a person kept |

Full-text search in Postgres is enough to about 100,000 active entries per project. The per-project cap is 5,000, so
vector search is an improvement to recall, not something scale forces.

### 13.7 What to watch over years

- active entries per project, and the share that is stale or out of date;
- the share of works that used at least one entry (should rise, then level off);
- the share of used entries that were later corrected (should fall; a rise means the store is rotting);
- proposals kept against proposals discarded (below one in three kept means the bot proposes noise; tighten 13.1);
- prompt size at the start of a work (should be flat over time);
- time people spend on the Needs you list.

### 13.8 Known gap today

A work's outputs and its questions are written when someone opens the work, not when its run ends. Until then the
roster shows the bot as idle. For routines that run unattended this must move to the end of the run (build step with
the bot worker).

## 14. Proof of concept: the agent loop and its tools

> **Superseded in part.** Tool lists, tables, limits and the type list in this section are replaced by
> `PLAN-BOTS-TOOLKIT.md` (tools, manifest, chains, infrastructure) and `PLAN-BOTS-FLOW.md` section 12 (stores).
> The principles here still stand.


How one typed request on a subject is handled, and the exact tools a role has. Nothing in this section is built;
the right-hand column of 14.4 says what already exists in the engine to build on.

### 14.1 One request, step by step

1. `POST /api/subjects/{id}/ask {text}` creates an `ask` row and starts a turn.
2. The engine builds the prompt from four parts: the role playbook (platform-written), the subject brief (14.3),
   the last few asks on this subject, and the tool list for this role.
3. The model replies with tool calls. The engine validates each call against its schema, runs it, records it in
   `tool_calls`, and returns the result. This repeats, capped at 12 calls per turn.
4. The turn must end with exactly one `finish.*` call. That is the outcome card the user sees.
5. Anything the turn created is a draft. `POST /api/drafts/{id}/keep` or `/discard` is a person's action; the
   model has no tool for it.

The model never returns free text to the screen. The card is drawn from the `finish.*` arguments and from the
results the platform computed.

### 14.2 What is stored

| Table | Holds |
|---|---|
| `subjects` | project, kind (dataset, site, process), source connection, environment |
| `saved_queries`, `saved_query_versions` | SQL text, parameters, who, why, schema fingerprint it was written against |
| `query_runs` | query version, parameters, row count, result hash, small result, when |
| `data_tables`, `data_table_rows`, table migrations | already exist: the generic tables, their rows and column changes |
| `memory_entries`, versions | already exist: notes and facts, with basis, owner, review date |
| `kept_tests`, `test_runs` | frozen browser scripts and their results |
| `links` | from-object, to-object, kind (uses, built-from): gives "what depends on this" |
| `drafts` | object kind, object id or proposed change, created by which ask, expires |
| `asks`, `tool_calls` | every request and every call, with arguments and result summary |
| workflows, executions, apps | already exist in the workflow engine |

### 14.3 The subject brief

Loaded on every turn, capped at about 1,500 tokens: source and environment; schema (table and column names and
types); names of the subject's tables, saved queries, workflows and apps; up to 10 facts chosen by recent use.
Everything else is fetched by a tool when needed.

### 14.4 Tools

Effect: R reads only. D creates or changes a draft. P proposes a plan a person must approve before anything is
built. None of the tools can keep, delete, switch on, or write to a source.

Common to every role:

| Tool | Arguments | Returns | Effect | Built on |
|---|---|---|---|---|
| `table.list` | subject | names, columns, row counts | R | data tables |
| `table.read` | table, filter?, search?, limit | rows | R | data tables |
| `table.create` | subject, name, columns[{name, type}] | table id | D | data tables |
| `table.add_rows` | table, rows[] | row ids | D | data tables |
| `table.update_row` | table, row, values | row | D | data tables |
| `table.change_columns` | table, ops[add, rename, retype, hide] | dry-run report: rows affected, dependents | D | table migrate with `dry_run` |
| `note.save` | subject, title, text, about? | note id | D | memory entries |
| `fact.search` | subject, text | facts | R | memory search |
| `fact.propose` | subject, statement, basis, evidence (run id or file) | fact id | D | learn proposals |
| `links.dependents` | object | what uses it | R | new |
| `usecase.list` | role | catalogue use cases and their settings | R | catalogue |
| `usecase.propose` | key, settings | a filled-in start form | P | `POST /bots/{id}/start` |

Data analyst:

| Tool | Arguments | Returns | Effect | Built on |
|---|---|---|---|---|
| `schema.describe` | subject, table? | columns, types, sample values | R | external db |
| `query.search` | subject, text | saved queries | R | new |
| `query.get` | query, version? | SQL, parameters, history | R | new |
| `query.run` | query + version + params, or ad hoc SQL | run id, columns, up to 200 rows | R | `external_db.run_readonly` (SELECT only, row limit, timeout) |
| `query.save` | subject, name, sql, params, meaning | query id, v1 | D | new |
| `query.new_version` | query, sql, why | version; old and new counts side by side | D | new |

UI tester:

| Tool | Arguments | Returns | Effect | Built on |
|---|---|---|---|---|
| `site.pages` | subject | pages known from the last read | R | jobs service |
| `browser.open`, `browser.act`, `browser.read` | url; step; selector | page state, screenshot id | R on the site's test environment | jobs service (Playwright) |
| `test.save` | subject, title, steps, expected, expected source | test id | D | new |
| `test.run` | tests or filter, screen, sign-in | run id, pass/fail per test, traces | R | jobs service |
| `test.explain` | run, test | step where it diverged, evidence | R | jobs service |

Process analyst:

| Tool | Arguments | Returns | Effect | Built on |
|---|---|---|---|---|
| `doc.list`, `doc.read`, `doc.search` | subject; file, section; text | text with page or line references | R | project files |
| `repo.read`, `repo.search` | path; text | code with file and line | R | project files |
| `process.save` | subject, name, steps[{actor, action, source}] | process id | D | new |

A found difference is a row in a table (`table.add_rows`), not its own tool.

Building (every role):

| Tool | Arguments | Returns | Effect | Built on |
|---|---|---|---|---|
| `workflow.nodes` | role | node types this role may use, with parameter schemas | R | node registry, filtered |
| `workflow.list`, `workflow.get` | subject; id | workflows and their steps | R | workflows |
| `workflow.plan` | subject, name, steps[{node, params}], reads[objects] | proposal id, validation result | P | `POST /ai/builder/spec` |
| `workflow.revise` | workflow or proposal, change | new proposal as a draft copy | P | `/ai/proposals/{id}/revise` |
| `app.parts` | | parts the app builder has (tiles, table view, chart, form, button) | R | app kit |
| `app.plan` | subject, name, pages[{part, reads}] | app proposal id | P | `POST /ai/apps` |

Ending a turn (exactly one):

| Tool | Arguments | Card shown |
|---|---|---|
| `finish.open` | object | already kept: here it is |
| `finish.answer` | run ids, one-line summary | result table from the runs; expires in 7 days |
| `finish.run` | use case proposal | confirm and run |
| `finish.track` | draft ids | confirm to keep |
| `finish.build` | workflow or app proposal | plan to approve |
| `finish.clarify` | question, 2 to 4 options | one question back |
| `finish.refuse` | reason, alternative? | cannot do this |

### 14.5 Building a workflow or an app

The engine already has both builders; a role is a new way in to them.

1. `workflow.plan` hands the steps to the existing builder as a spec. The builder validates node types against
   the allow-list and parameters against each node's schema. A node outside the list fails the call.
2. The person sees the plan on the card and approves it (`/ai/proposals/{id}/spec/approve`, a person's call).
3. The builder builds the workflow as a draft and test-runs it once with sends and writes mocked.
4. The person keeps it (`/ai/proposals/{id}/keep`) and switches it on. Undo exists already.
5. The workflow then runs in the workflow engine on its trigger. No model is involved in a run unless a step is
   an AI node, which roles may not add in the proof of concept.

Two new nodes are needed so a workflow can use what a subject keeps: **Run saved query** (query id, pinned
version, parameters) and **Run kept tests** (suite, pinned version). Table read and write nodes exist already.
`workflow.plan` records a `built-from` link to each query, table or test suite it uses, which is how a new query
version shows up as "v3 available" on the workflow.

Allowed nodes: Schedule, Webhook, Form, Start; Run saved query, Read table, Run kept tests; If, Switch, Loop,
Wait, Merge; Add row, Update row; Send email, Approval; HTTP request to a connection the project already has.
Not allowed: Code, Python step, raw Postgres, AI agent.

Apps follow the same path through the app composer (`plan → approve → build → keep`). An app reads tables and
workflow results; it has no query of its own.

### 14.6 Changing things later

- A query: `query.new_version`, shown with old and new counts; dependents are listed, and stay on the old
  version until moved.
- A table: `table.change_columns` returns a dry run first; applying it is a person's action.
- A workflow or app: `workflow.revise` makes a draft copy; the live one keeps running until the copy is kept.
- Every one of these is reversible to the previous version.

### 14.7 Build order

1. `subjects`, `saved_queries`, `query_runs`, `drafts`, `asks`, `tool_calls`, `links`.
2. The loop with the common and Data analyst tools, on the IVR subject.
3. The Run saved query node, then `workflow.plan` through the existing builder.
4. `app.plan` through the existing composer.
5. UI tester tools on the jobs service; then Process analyst.

## 15. UI tester: the browser and the site map

> **Superseded in part.** Tool lists, tables, limits and the type list in this section are replaced by
> `PLAN-BOTS-TOOLKIT.md` (tools, manifest, chains, infrastructure) and `PLAN-BOTS-FLOW.md` section 12 (stores).
> The principles here still stand.


Not built. The jobs service already drives Playwright; this is what is added around it.

### 15.1 What a step is

The tester does not look at pixels. On each step the platform gives it the page as a list of named things
(headings, links, fields, buttons, tables, taken from the accessibility tree) and the tester answers with one
`browser.act` or `browser.read`. The platform performs the action, saves a screenshot and the video segment, and
streams the step to the Live run screen.

### 15.2 The site map

| Table | Holds |
|---|---|
| `site_pages` | subject, path pattern (`/product/:id`), title, structure fingerprint, last read, state |
| `site_elements` | page, name, kind, how it is found (role and name, label, or test id), first and last seen |
| `site_links` | from page, action (click link "Returns"), to page |
| `site_page_versions` | page, fingerprint, what changed, build it was seen on |

Who writes what:

- The platform writes pages, elements and links, from what the browser actually landed on. The model has no
  tool that adds a page or an element.
- The tester adds one thing: `site.describe(page, purpose)`, a sentence on what the page is for, stored as an
  assumed fact until a person confirms it.
- Two addresses are the same page when their path pattern and structure fingerprint match, so `/product/17`
  and `/product/23` are one row.

### 15.3 How it builds up

1. First walk: the tester starts at the start page and follows links to a depth and step limit. Every page it
   lands on is recorded.
2. Every later run, of any kind, compares each page it touches with the map. Same fingerprint: nothing happens.
   Different: a new page version is written, the page is marked changed, and the kept tests that use an element
   on it are listed.
3. A page whose link exists but could not be opened is recorded as not reached, with the reason.
4. Before a run, the tester gets the map's outline in its brief (paths, titles, how to get to each), and looks
   up a page's elements with `site.page` only when it needs them. It does not re-explore what it already knows.

### 15.4 Tools added to 14.4

| Tool | Arguments | Returns | Effect |
|---|---|---|---|
| `site.pages` | subject | outline: path, title, reached by, state | R |
| `site.page` | page | elements, links out, tests using it, last change | R |
| `site.path` | from, to | the shortest known sequence of actions | R |
| `site.describe` | page, purpose | assumed fact | D |

### 15.5 From a walk to kept tests

At the end of a walk the tester calls `test.save` for each test it proposes. A saved test is the recorded
sequence of actions with the elements' stored locators and one expected result. It is a draft until a person
confirms the expected result. Kept tests then run as plain Playwright scripts with no model, and the model is
only called again to explain a failure against the site map's change record.

### 15.6 Limits in the proof of concept

One sign-in per subject; test environments only; forms are submitted only when the use case's settings allow
it; a walk stops at 40 steps or 10 minutes.

## 16. One role's output as another role's input

> **Superseded in part.** Tool lists, tables, limits and the type list in this section are replaced by
> `PLAN-BOTS-TOOLKIT.md` (tools, manifest, chains, infrastructure) and `PLAN-BOTS-FLOW.md` section 12 (stores).
> The principles here still stand.


Not built. The three roles are Data analyst, UI tester and Process analyst (slug still `process-mapper`).

### 16.1 Typed outputs

Every kept thing a role produces has a type. The types are few and fixed:

| Type | Produced by | What it is |
|---|---|---|
| `process` | Process analyst | steps with actor, action, branch, source |
| `difference-list` | Process analyst, Data analyst | rows: what was expected, what was found, evidence |
| `site-flow` | UI tester | an ordered path through the site map |
| `test-suite` | UI tester | kept tests, versioned as a set |
| `test-run` | UI tester | results per test, with what each test did (orders placed, forms sent) |
| `saved-query` | Data analyst | versioned SQL with its meaning |
| `query-result` | Data analyst | rows from one run |
| `table` | any role | a generic table |

### 16.2 The contract

Each use case in the catalogue declares what it accepts and what it produces:

| Use case | Role | Accepts | Produces |
|---|---|---|---|
| Compare the docs with the code | Process analyst | (none) | `process`, `difference-list` |
| Test a process through the site | UI tester | `process` | `site-flow`, `test-suite` |
| Run the kept tests again | UI tester | `test-suite` | `test-run` |
| Check what a test run left in the data | Data analyst | `test-run` | `difference-list` |
| Reproduce a data issue in the site | UI tester | `saved-query` or `query-result` | `site-flow`, `test-suite` |
| Count how often a process step is skipped | Data analyst | `process` | `saved-query`, `query-result` |
| Compare what the site does with the process | Process analyst | `site-flow` | `difference-list` |

A handoff is allowed exactly when the type of the thing being handed over is in the receiving use case's
`accepts`. Adding a combination later means adding one use case with its `accepts`; nothing else is wired.

### 16.3 The handoff

`handoffs`: id, from object and its version, to use case, to subject, settings, status (proposed, confirmed,
running, done), resulting run.

1. A handoff is proposed in one of three ways: a person presses "Send to…" on a kept thing; a role calls
   `handoff.propose(object, use_case, to_subject, settings)` at the end of a turn; or a chain reaches its next
   step.
2. A person confirms it. The receiving role never starts by itself outside a chain the person started.
3. The run starts on the target subject with the handed-over thing loaded into context, the same way a
   workflow is loaded into the Ask bar (section 14). The receiving role reads it through one tool,
   `handoff.input()`, which returns the object in its typed shape. It does not see the other role's tools,
   storage or conversation.
4. What the run produces is linked back as `derived-from` the exact version handed over.

The target subject must be in the same project. The project wall is unchanged.

### 16.4 When the source changes

Because the link records the version, a change upstream is visible downstream with no extra machinery:
the refund process gets a new version, and the test suite derived from it shows "built on process v2, v3
available: 1 step added". Moving to v3 is a new handoff for the changed steps only.

### 16.5 Chains

A chain is a saved sequence of use cases whose types line up, defined in the catalogue (`CHAINS` exists
today with one chain: map the processes, test each in the site, check what landed in the data). The engine
checks `produces` against the next step's `accepts` when the catalogue loads, so a chain that cannot work
is rejected before anyone runs it. Each step still waits for a person unless the chain's settings say the
step may start by itself.

### 16.6 What is deliberately missing

No coordinating agent. Which role receives a handoff is fixed by the use case, and which use cases are
possible is fixed by the types. A model chooses only whether to propose a handoff, and a person confirms it.
