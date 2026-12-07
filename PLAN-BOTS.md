# Plan: Bots that learn

> **Consolidated in `PLAN-MASTER.md`.** That file is the single plan; where it and this file disagree, it wins.

A bot is a named colleague in a project. You hand it work; it does the work, shows it as outputs, and gets better at
that kind of work each time. What it learns ends up as memory, then as written procedures, then as workflows that run
without a model.

This plan is based on reading the code of two open-source projects cloned into `reference/` (not committed):
Hermes Agent (Nous Research, MIT) and OpenClaw (OpenClaw Foundation, MIT). Sections 2 and 9 say what we take from
each, with file paths.

The machinery (processes, queue, workers, safety, scaling) is in `PLAN-BOTS-BACKEND.md`.

Contents: 1 Goal · 2 What the reference projects do · 3 Concepts · 4 How learning works · 5 UI · 6 Backend ·
7 Open source we use · 8 Phases · 9 Reference map · 10 Open questions


## 1. Goal

Target features, in the order a user meets them:

1. **Roster.** A project has bots (UI tester, Data analyst, Process analyst, or your own). The roster shows what each
   is doing and what it is waiting on.
2. **Hand over work.** One sentence starts a work. The work is the tabbed outputs screen we already have.
3. **It asks once.** A question answered once is remembered for the project and not asked again.
4. **It shows what it knew and what it learned.** Every work starts with what the bot used from memory and ends with
   a short "Learned this time" list a person can keep or discard.
5. **Skills.** A procedure the bot worked out is saved as a skill and reused next time instead of worked out again.
6. **Workflows.** A skill that has proved itself is turned into a workflow or check that runs on a schedule with no
   model in the loop.
7. **Ask.** A question box over everything the project knows, answered with sources and without running anything.
8. **Control.** Consequential actions wait for a person. Everything a bot learned can be read, edited, undone.

What we are not building: a general chat assistant, a personal assistant for one user's inbox, or a bot with a full
desktop. Our bots work on a project's systems (its site, data, code, docs) and deliver typed outputs.


## 1a. Operating model: the platform team owns the bots

This runs inside a bank. Teams do not create bots or workflows. The platform team defines them; teams use them in
their projects and teach them.

| Layer | Owned by | A project user can |
|---|---|---|
| **Bot definition**: instructions, tool set, use cases with their outputs, hard limits | Platform team, versioned in a catalogue | Read it |
| **Access**: which approved connections and logins a bot may use in this project | Project owner | Owner only |
| **Project brief**: what the project is, its systems, its terms, what must not be touched | Learned by the bot, confirmed by people | Confirm, correct |
| **Knowledge and skills** learned here | Proposed by the bot, kept by a person; rules and skills need a second approver | Keep, discard, edit, undo |
| **Work**: what is asked of the bot, within its use cases | Anyone on the project | Yes |

What follows from this:

- **One definition, many projects.** A bot is the same everywhere; what differs per project is what it has learned
  there. Nothing learned in one project reaches another unless the platform team promotes it into the definition.
- **Audit by construction.** Every action is one of the definition's listed tool calls, recorded with who asked, in
  which project, with what arguments and result. An auditor reviews one definition, not many user-made agents.
- **First work in any project: "Get to know this project."** The bot reads what it has access to (schema, pages,
  repository layout, documents), asks a short set of questions, and writes the project brief and a glossary of the
  project's terms. People confirm it. The brief is loaded into every later work and kept up to date by the review.
- **Capability requests.** When a bot is blocked because a tool, connection or output type does not exist, it records
  what it needed, in which work, and why. People can add requests too. The platform team sees one queue across all
  projects, ranked by how often each thing was needed. "Turn into a workflow" is such a request, not a button that
  creates a workflow.
- **Idle time.** With nothing to do, a bot re-checks entries that may be out of date and reads parts of the project
  it has not seen, read-only, so it does not only learn when asked.
- **Tested before trusted.** A changed skill is replayed against past works that used it; it is adopted only if the
  results still match.

Built so far reflects this in the screens: there is no "New bot" for project users and a bot's definition is
read-only. Not built yet: the catalogue with versions, tool sets and use cases on a definition, the project brief,
the capability request queue, the second approver, idle exploration and replay tests. The engine still accepts
`POST /projects/{p}/bots`; it will be limited to the platform team once roles exist.



### Use cases are a fixed catalogue (built)

A bot is not handed free text. `apps/workflow-engine/src/services/bots/catalogue.py` lists what each bot may be asked
to do: the steps it runs, what it needs from the project (a connection), whether it can propose a change, and the
outputs it gives. The roster and the New work screen show that list; `POST /api/bots/{id}/start` starts one. A use case
with no steps yet is listed as unavailable with the reason. To add or change one, the platform team edits the file.
How learning stays bounded over years is in PLAN-BOTS-BACKEND.md section 13.


## 2. What the reference projects do

Both are single-user agents that live in a folder of files on one person's machine. They converge on the same
mechanisms, which is the strongest signal about what works.

| Mechanism | Hermes Agent | OpenClaw |
|---|---|---|
| Always-loaded core memory | `MEMORY.md` 2,200 chars, `USER.md` 1,375 chars, frozen per session | `MEMORY.md`, `USER.md` (4,000 chars), 20,000 per file, 60,000 total |
| Episodic record | Every session in SQLite with full-text search; `session_search` tool, no model involved | Daily notes `memory/YYYY-MM-DD.md`, chunked (400 tokens), hybrid search (0.7 vector, 0.3 text, 30-day decay) |
| When learning happens | A background review after 10 turns / 10 tool iterations, as a fork with a restricted tool list | A nightly "dreaming" sweep; a skill review after 10 iterations and 30 s idle |
| What gets promoted | Decided by the review prompt: facts to memory, procedures to skills | Only notes recalled at least 3 times, by 3 distinct user queries, scoring 0.75 or more |
| How a rewrite is kept safe | Batch operations checked against the final state; unattended deletes are staged, not applied | The model returns operations, never text; the host validates, limits loss to 25%, keeps the pre-image |
| Skills | `SKILL.md` + files; create / patch; index in the prompt, body on demand; ledger with rollback | Same format; 10 versions, undo, drafts mode, unused skills archived after 30 days |
| Skill hygiene | A curator: stale after 14 days, archived after 30, never deleted; lock and pin | A daily "diet" for skills over 12 KB |
| Trust | Threat patterns scanned on write and again on load | A provenance class on every chunk (owner, agent, untrusted, system); untrusted is never promoted |
| What does not learn | Scheduled runs and delegated children skip the review | Cron, heartbeat and sub-agent sessions yield no candidates |
| Routines | A job starts a fresh session; final reply is the deliverable; `[SILENT]` suppresses it | Jobs with a session target, delivery mode and run receipts; `NO_REPLY` for a quiet check |
| Approvals | Hard floors, then patterns, then an optional model reviewer, then a person (once / session / always / deny) | Modes deny / allowlist / ask / auto; a durable registry, first answer wins |
| Browser | Persistent profile per bot; password fills the model never sees | Dedicated profile keeps logins; "Take control" for 2FA |
| Several agents | Profiles are separate folders, isolated on purpose; a kanban board hands tasks between them | One workspace per agent; bindings route messages; operator approval to create an agent |

Where both stop, and where we start:

- **One user, one trust domain.** OpenClaw's own docs say ownership "is not a security boundary". There is no team,
  no shared knowledge, no per-person permission.
- **Files as the source of truth.** Locks, hashes and folders stand in for a database.
- **Skills stay prose.** The model re-reads and re-interprets the procedure on every run. Neither project can turn
  a skill into something deterministic.
- **No outcome per skill.** Hermes counts uses and patches but not success or failure, so it cannot say a skill is
  reliable.
- **Output is chat.** Results arrive as a message, not as something a team can open, version and build on.


## 3. Concepts

```
Project ──┬── Bots ──┬── core notes (small, always loaded)
          │          ├── skills (procedures)
          │          ├── routines (schedules)
          │          └── access (connections, logins, what needs approval)
          ├── Knowledge (facts about the subject, shared by every bot and person)
          ├── Works (a task handed to a bot; phases, outputs, questions)
          └── Record (every run, step, output version, answer; searchable)
```

| Thing | What it is | Exists today as |
|---|---|---|
| **Project** | The subject: a site, a database, a codebase, its docs | `projects` |
| **Bot** | Name, role, instructions, core notes, skills, routines, access | New. Seeded from notebook templates (today's benches) |
| **Work** | One task handed to a bot | `notebooks` + the workspace layer (phases, outputs, versions, threads, events) |
| **Knowledge** | Facts about the subject, each with a source | New table `memory_entries`, modelled on `project_knowledge` (full-text search) |
| **Skill** | A procedure: when to use, steps, pitfalls, how to verify | New. Can link to a notebook |
| **Workflow / check** | A skill made deterministic | Notebook "Keep" already produces a check, a test suite or a workflow |
| **Routine** | A schedule or event that starts a work or a workflow | `module_schedules` and the engine's scheduler, to be generalised |
| **Record** | What happened | `notebook_runs`, `notebook_cell_results`, `workspace_output_versions`, `workspace_threads`, `workspace_events` |

Two decisions behind this table:

- **Memory has two homes.** Facts about the subject ("`/account` needs the test user", "missing rate = closed
  conversations with no resolution code") belong to the project, so every bot and person benefits. How a bot works
  (its skills and a few notes about preferences) belongs to the bot. Hermes makes the same split inside one agent:
  memory is "who the user is and the environment", skills are "how to do this class of task".
- **A work is still the unit of output.** Bots do not replace the Work screen. A bot is who does a work and where
  what it learned is kept.


## 4. How learning works

### 4.1 The ladder

| Step | What it is | Who moves it up | Cost to use |
|---|---|---|---|
| 1 Observation | Something seen or answered during a work, in the record | Automatic | Has to be found by search |
| 2 Knowledge entry | A confirmed fact with source and last-checked date | The review pass proposes; low-risk kinds are kept automatically, the rest need a person | Read into the prompt when relevant |
| 3 Skill | A written procedure the bot follows | The review pass proposes; a person approves the first version | The model follows it instead of working it out |
| 4 Workflow or check | The same procedure as steps, run by the engine | A person, with "Turn into a workflow" once the skill has succeeded several times | No model at all |

Each step up is cheaper to run and more predictable. Step 4 is the one the reference projects do not have and the
reason this scales: a bot's knowledge ends up as running workflows, not as a longer prompt.

### 4.2 What goes into a work (read path)

At the start of a work the bot's context is assembled once and frozen for that phase (Hermes freezes its snapshot
for the same reason: a stable prompt is cheaper and easier to reason about).

1. Bot instructions and core notes, under a fixed size limit (start at 2,000 characters for core notes).
2. The index of the bot's skills: name and one-line description only. The body is fetched when a skill is used.
3. Knowledge entries that match the request, by full-text search over `memory_entries`, under a token budget
   (as `project_knowledge.retrieve` already does for the builders).
4. Tools to look further: search knowledge, search past work, open a skill.

Every entry and skill that was read is written down as a use (section 6.3). That gives the "Knew already" line in
the UI and the evidence for promotion.

### 4.3 What comes out of a work (write path)

The bot does not write memory while working. A **review pass** runs when a phase finishes (and not for scheduled
runs or sub-tasks, as in both reference projects). It gets the phase's record and may only propose:

- knowledge entries (add, replace, mark out of date),
- a skill (new, or a patch to one that was used and turned out to be missing a step),
- nothing. Most reviews should change little (OpenClaw's prompt: "Most reviews change nothing. Make at most one
  change"; Hermes prefers patching an existing skill over creating a new one).

Rules for proposals, taken from the reference projects:

- **Operations, not prose.** The reviewer returns a list of operations against named entries. The server applies
  them, rejects any that do not match the current text exactly, and refuses a change that would drop more than a
  quarter of what was there.
- **Grounded only.** Each proposal names the step, output or answer it came from. No source, no entry.
- **Do not capture** environment failures, unresolved dead ends, or anything that only held for this one run.
- **Trust.** Every proposal carries where it came from: a person's answer, a system the project owns (its database,
  its repository), or outside content (a web page, a third-party response). Outside content can be quoted in an
  output but is never promoted to knowledge or a skill without a person.
- **Scanned.** Text bound for a prompt is checked for instruction-like content on write and again on read.

Signals that need no model at all, and so ship first:

- An answered question becomes a `decision` entry ("Which login for `/account`?" → "Test user"), linked to the
  thread.
- A correction (a note that led to a changed output) becomes a candidate rule.
- "Keep" on an output writes it as an entry of the matching kind (pages → site map, check → metric definition).

### 4.4 Not doing the same thing twice

Each entry learned from a specific thing stores a fingerprint of it: page content hash, file path and commit, table
schema hash, document section hash. Before a work re-reads something, it compares fingerprints.

- Same fingerprint: use the entry, do not re-read. The UI shows "known since 3 Dec".
- Different: re-read only that item, propose a replacement, show "changed".
- Not checked for a long time: the entry shows its age; a bot may re-check it when it next touches that area.

### 4.5 Knowing a skill is reliable

Every use of a skill records how the phase ended (finished, failed, corrected by a person). A skill shows "used 12
times, 11 finished, last patched 3 weeks ago". This is the number neither reference project has, and it is what
makes "Turn into a workflow" a safe suggestion: offer it after, say, five clean uses in a row.

Unused bot-written skills go stale after 14 days and are archived after 30, never deleted; a person can pin or lock
one (Hermes's curator).


### 4.6 What published evidence says to guard against

From three 2026 research papers and practitioner write-ups (sources at the end of this section). Reddit itself
could not be read from this environment; the practitioner points are second-hand and weaker than the papers.

| Finding | Source | What we do about it |
|---|---|---|
| An agent that learned a procedure and then meets a silently changed system does worse than one with no memory: 23% success against 63%, and it reports the task as done almost every time. | Experience Rot (arXiv 2611.20922) | A skill stores a fingerprint of what it was learned against (tool version, page, schema). If that changed, the skill is suspended, not followed. Every write is read back before a step counts as done. A skill's "How to verify" is a step that runs, not a paragraph. |
| A remembered rule is treated as settled: it was re-checked in about 1 in 5 cases, and about three quarters of decisions followed the out-of-date rule. | Stale Constraints (arXiv 2608.25553) | Rules and decisions carry a re-confirm date by kind. When a bot has limited checks to spend, rules that gate an action are checked first. An entry past its date is shown as "needs re-confirming" and is not used to justify a write. |
| A fact marked invalid but still stored is retrieved and acted on in 43% of cases. Telling the model to ignore it barely helps (37%). Filtering it out in the store brings it to 0. | Revoked but Still Authoritative (arXiv 2609.08258) | Forgotten, discarded, undone and out-of-date entries are excluded in the query on every read path: context assembly, search, Ask. Never by prompt. A test covers each path. |
| Long always-loaded notes get ignored (a constraint deep in a 600-line file was silently dropped). | Practitioner account | Core notes stay small and limited; everything else is fetched when relevant. |
| Notes that record what was decided but not why are of little use later. | Practitioner account | A decision entry stores the reason and the option that was rejected, taken from the question's choices. |
| Plain readable text with keyword search is the most recommended base; similarity search returns plausible but wrong context and is hard to correct. | Several practitioner accounts | Postgres full-text first, as planned. Similarity search only if measured need. |
| Shared skill libraries carry risk: one audit reported 341 malicious entries among 2,857 community skills. | Reported audit, via a comparison article | No importing of outside skills. Skills come only from the project's own approved work or the platform team's catalogue. |
| Memory needs a never-store list. | Vendor guidance, OWASP agentic risks | Credentials, personal data and account numbers are blocked at the write path by pattern, before a proposal is created. |
| No public first-hand evidence that these systems reliably improve over weeks. | Absence across all sources | We measure it ourselves (section 8), and the test set includes changed and revoked sources, not only cases where memory is right. |

Sources: arxiv.org/abs/2611.20922, arxiv.org/abs/2608.25553, arxiv.org/abs/2609.08258,
beam.ai/agentic-insights/when-ai-agent-memory-becomes-a-liability,
dev.to/martinlepage26bit/i-tried-4-approaches-to-ai-agent-memory-heres-what-actually-worked-2a22,
dev.to/lars_winstand/14-people-on-ropenclaw-argued-about-memory-and-somehow-they-were-all-right-3ona,
hundredtabs.com/blog/hermes-agent-vs-openclaw.


## 5. UI

The glass design and the Work screen stay. Three places are added and the Work screen gains two small parts.

### 5.1 Project home: the roster

```
┌ Bots ──────────────────────────────────────────────────────────────────────────┐
│ ● UI tester        Working   Look over the store · 4 of 14 pages    1 question │
│ ● Data analyst     Idle      Last: Missing resolution codes · Monday check on  │
│ ● Process analyst   Needs you What does billing really do? · 3 questions        │
├ Needs you (4) ─────────────────────────────────────────────────────────────────┤
│ /account needs a login. Which account?            UI tester · for you          │
│ Which is intended: 200 or 500?                    Process analyst · for bea     │
├ Ask this project ──────────────────────────────────────────────────────────────┤
│ [ What happens when a card fails?                                        Ask ] │
└────────────────────────────────────────────────────────────────────────────────┘
```

- One row per bot: status dot, state, current or last work, what it is waiting on. No "New bot": the platform
  team adds bots.
- The project inbox (already built) sits under it.
- "Hand over work" on a row is the existing New work composer with the bot preselected.

### 5.2 Bot page

Tabs, each a list in the existing `nb-well` style:

| Tab | Shows | Actions |
|---|---|---|
| **Work** | Its works, grouped as today (needs you, running, done) | New work, open |
| **Knows** | Core notes, plus the project knowledge this bot added or uses most | Edit, forget, see source |
| **Skills** | Name, description, uses, success, last changed, state (draft, active, stale, locked) | Open, edit, history and undo, lock, turn into a workflow |
| **Routines** | Schedule, what it runs, last result, next run | Pause, run now, edit |
| **Access** | Connections and logins it may use; which actions need approval | Grant, revoke, set approval rule |
| **Definition** | Name, role, instructions, model, as set by the platform team | Read only; pause or resume in this project |

A skill opens as a document with four parts (When to use, Steps, Pitfalls, How to verify), a version list with
diffs (the `gl-diff` component), and its use history.

### 5.3 Project knowledge

One page for the project, grouped by subject: Site, Data, Code, Documentation, Decisions.

- Each entry: title, the fact, source (work and step, or person), who confirmed it, last checked, state (current,
  changed, out of date, proposed).
- Filter by subject, bot, state. Search box uses the same search as Ask.
- "Proposed" entries from review passes are listed first with Keep / Discard.

### 5.4 Work screen additions

- **Top strip:** "Used 9 things it knew · read 2 new pages · 1 changed". Opens the list.
- **On items:** a small "known since 3 Dec" or "new" mark (pages, claims).
- **On a question:** "Remember this for the project" ticked by default.
- **End of a phase, in the right panel:** "Learned this time" with one line per proposal and Keep / Discard / Edit.
  Kept items show Undo, as OpenClaw's chat does.
- **Who is doing it:** the bot's name and avatar in the header where "you started it" is today.

### 5.5 Ask

A box on the roster and in the command bar. The answer is a short text with numbered sources (entries, outputs,
past works) and one of three endings: answered, partly known (shows what is missing), or not known with "Start a
work to find out" prefilled for the right bot. Nothing runs and nothing is written.

### 5.6 Things to keep simple

- No separate "agents" and "sessions" vocabulary. The words are bot, work, skill, routine, knowledge.
- No memory the user cannot read. Everything a bot knows is on a page with a source and an undo.
- Proposals are short. A review that proposes ten things is a bug in the review prompt.


## 6. Backend

All new tables are in the `"workflow-app"` schema, added by plain SQL migrations like the existing ones, with
SQLModel classes beside them. No table is replaced.

### 6.1 Bots

```
bots
  id, project_id, slug, name, role, avatar
  instructions        text          -- what a person wrote
  core_notes          text          -- small, bot-written, size-limited
  template_slug       text null     -- the bench it was created from
  model, budget       jsonb
  state               active | paused | retired
  created_by, created_at, updated_at

bot_access
  bot_id, kind (connection | secret | login), ref_id
  approval            never | ask | always_ask
```

- `notebooks.bot_id` (nullable) says who does a work. Existing works keep working with no bot.
- The four notebook templates become the first bots when a project is created or first opens the roster.
- Bot status on the roster is derived from its works, not stored.

### 6.2 Knowledge

A new table, `memory_entries`, beside `project_knowledge` rather than inside it. `project_knowledge` is the
builders' store: its code-derived rows are rebuilt and pruned on every re-index, and its rows are unique by
`(project, kind, key)`. Bot knowledge has a different life (proposed, kept, changed, forgotten, with a source and an
undo), so it gets its own table with the same full-text approach (a stored `tsvector` and a GIN index). Search reads
both.

```
memory_entries
  id, project_id
  subject             site | data | code | docs | decision | other
  kind                fact | rule | page | metric | login_hint | decision
  title, text
  origin              person | project_system | outside | bot
  state               proposed | current | changed | out_of_date | forgotten
  bot_id              text null     -- who proposed it
  from_work_id, from_output_id, from_thread_id
  fingerprint         text null     -- hash of what it was learned from
  checked_at          timestamptz
  confirmed_by        text null
  version             int
  tsv                 tsvector, stored

memory_entry_versions               -- every change, for history and undo
  entry_id, n, title, body, text, state, by, by_kind, created_at
```

Service (`services/knowledge/`): `propose`, `keep`, `discard`, `edit`, `forget`, `undo`, `mark_checked`,
`retrieve(query, subject, budget)`, `apply_operations(ops)` with the validation rules of section 4.3.

### 6.3 Uses (the evidence)

```
knowledge_uses
  id, project_id, bot_id, work_id, phase_id
  ref_kind            entry | skill
  ref_id, ref_version
  how                 loaded | searched | followed
  outcome             null | finished | failed | corrected
  created_at
```

This one table gives: the "Used 9 things it knew" strip, per-skill success, staleness, and promotion evidence.

### 6.4 Skills

```
skills
  id, project_id, bot_id, slug, name, description   -- description ≤ 1,024 chars
  body                text          -- When to use / Steps / Pitfalls / How to verify
  files               jsonb         -- small supporting files
  notebook_id         text null     -- a runnable version, if it has one
  kept_as             jsonb null    -- the workflow or check it became
  state               draft | active | stale | archived
  locked, pinned      bool
  created_by_kind     person | bot
  head_version        int

skill_versions
  skill_id, n, body, files, change, by, by_kind, created_at
```

- Patches are `old_text → new_text` against the head version and fail if `old_text` does not match once.
- A bot-written skill starts as `draft`. Approving it is the same act as keeping a proposal.
- A nightly job applies the stale and archive rules to bot-written skills that are not pinned, locked or used by a
  routine.

### 6.5 The review pass

```
learn_proposals
  id, project_id, bot_id, work_id, phase_id
  target              knowledge | skill | core_notes
  op                  jsonb         -- the operation, in the applied format
  source              jsonb         -- step, output version or thread it is grounded in
  origin              person | project_system | outside
  state               proposed | kept | discarded | undone
  applied_ref         jsonb null    -- entry or skill version it produced
  decided_by, decided_at, created_at
```

- A phase reaching done queues a review job (the engine's existing background task path; not a thread inside the
  request).
- Rule-based proposals (answers, corrections, kept outputs) are written with no model.
- The model review runs only when an AI provider is configured. It gets the phase record and the entries and skills
  that were used, and returns operations as JSON. The server validates and stores them as proposals.
- Auto-keep policy per project: which kinds are kept without a person (default: page summaries and schema facts
  from project systems; never rules, logins or anything from outside content).

### 6.6 Search over the record

One search function over three sources, all Postgres full-text to start:

- `memory_entries.tsv`, and `project_knowledge.tsv` (exists),
- output versions: a stored `tsvector` on `workspace_output_versions` built from the content's text,
- answered threads and phase requests.

Returned as ranked hits with a snippet and a link. Add `pg_trgm` for names and paths. Add `pgvector` later only if
full-text recall is measurably poor (section 7).

### 6.7 Agent loop

A bot working on a phase is a loop with a fixed, small set of tools that call services that already exist:

| Tool | Does | Backed by |
|---|---|---|
| `add_step`, `run_step` | Add and run a notebook cell (query, http, browser, data, rule, change) | Notebook runner |
| `write_output`, `update_item` | Create or update an output; `update_item` changes one item without a new version | Workspace service (item update is new) |
| `ask` | Put a question on an output or item | Workspace threads |
| `search_knowledge`, `search_work` | Look things up | 6.2, 6.6 |
| `open_skill` | Read a skill's body | 6.4 |
| `finish_phase` | Summarise and stop | Workspace phases |

- It never writes knowledge or skills directly; only the review pass proposes.
- A change to a real system is a `change` cell and stops at Apply / Discard, as today.
- The loop runs as a background job with a heartbeat, a step limit and a budget, and stops when a question is open
  that blocks it.
- Scheduled runs use the same loop with questions disabled and the review pass off; the final output is the
  deliverable, and a run with nothing to report says so and sends nothing.

### 6.8 Routines

Generalise the scheduler to more than code modules:

```
routines
  id, project_id, bot_id
  target_kind         workflow | check | notebook | work_request
  target_ref, request text null
  cron, every_seconds, event jsonb null
  deliver             jsonb         -- inbox | email | webhook | none
  enabled, next_run_at, running_since, last_run_at, last_status, last_error

routine_runs
  routine_id, started_at, finished_at, status, work_id null, execution_id null, summary
```

A kept check (the Monday check) creates a routine owned by the bot that built it. Advance `next_run_at` before
running so a crash cannot double-fire (both reference schedulers do this).

### 6.9 Approvals and trust

- **Approval** stays what it is: a pending change waits in a thread; first answer wins; the answer is recorded.
  Add per-bot rules in `bot_access.approval` and a project default.
- **Hard limits** that no rule can lift: destructive statements without a where clause, writes to a connection
  marked read-only, anything outside the bot's access list.
- **Origin** travels with data: an output built from outside content is marked, and proposals from it need a person.
- **Audit:** `workspace_events` already records who did what. Add proposal decisions and access changes.
- **Identity:** every new route calls the existing `authorize(request, action, resource)` seam, with actions
  `bot.manage`, `knowledge.write`, `skill.approve`, `routine.manage`, so permissions land in one place when login
  exists.

### 6.10 Browser and logins

The notebook already has a browser step with a live frame and takeover. Add a stored browser state per project
connection (cookies and local storage, encrypted with the existing credential key), so a login done once by a
person through takeover is reused by every bot with access to that connection. Password fills go through the
credential service and are never shown to the model.

### 6.11 Routes

```
GET/POST   /projects/{p}/bots                 GET/PATCH /bots/{id}
GET        /bots/{id}/works | skills | routines | uses
PUT        /bots/{id}/access
GET/POST   /projects/{p}/memory               PATCH /memory/{id}
POST       /memory/{id}/keep | discard | forget | undo | checked
GET        /memory/{id}/versions
GET/POST   /projects/{p}/skills               GET/PATCH /skills/{id}
POST       /skills/{id}/patch | approve | lock | pin | keep-as
GET        /skills/{id}/versions
GET        /notebooks/{id}/learned            POST /learn-proposals/{id}/keep | discard | undo
GET        /projects/{p}/search?q=            POST /projects/{p}/ask
GET/POST   /projects/{p}/routines             PATCH /routines/{id}   POST /routines/{id}/run
```

`GET /notebooks/{id}/workspace` gains `bot`, `used` (counts and list) and `learned` (proposals).


## 7. Open source we use

| Need | Choice | Why |
|---|---|---|
| Memory store | Our own tables in Postgres | We need projects, people, sources and undo on every row. Mem0, Letta and Graphiti each bring their own store and their own idea of a user; fitting a team model onto them costs more than the tables above. |
| Text search | Postgres full-text + `pg_trgm` | Already in use for `project_knowledge`. No new service. |
| Meaning-based search | `pgvector`, later, optional | Same database. Add when a test set shows full-text missing things. OpenClaw's defaults (0.7 / 0.3 weights, 400-token chunks, 30-day decay) are a starting point. |
| Agent loop | Our own, on the `anthropic` / `openai` SDKs already in `requirements.txt` | The loop is small; the value is in our tools and outputs. A framework would sit between us and the notebook runner. |
| Review prompts and rules | Adapted from Hermes `agent/background_review.py` and OpenClaw `extensions/memory-core` | MIT. Port the text and constants, keep the attribution in a `THIRD_PARTY_NOTICES` entry. |
| Instruction-injection patterns | Port of Hermes `approval/threat_patterns.py` | Nearly standalone, MIT, saves writing our own list. |
| Skill format | The public `SKILL.md` layout (name, description, body, files) | Lets us import existing skills and export ours. |
| Browser | Playwright, as today | Already drives the browser step. |
| Code indexing | `tree-sitter`, already a dependency | For the Process analyst's reading of a repository. |
| Scheduling | `croniter` and the engine's scheduler, as today | Already in use for module schedules. |
| Job queue | The engine's existing background runner first; `arq` or `procrastinate` (Postgres-backed) if we need retries and concurrency limits | Avoid a new service until it is needed. |

We do not run Hermes or OpenClaw as a component. Both are built around one user's folder; neither has a module that
can be imported cleanly (confirmed by reading their imports).


## 8. Phases

Each phase ships something a person can use. Phases 1 to 4 need no AI provider.

| # | Phase | What ships | Depends on |
|---|---|---|---|
| 1 | **Bots and roster** | `bots` table and routes; benches become bots; roster page; works belong to a bot; bot page with Work and Settings tabs | — |
| 2 | **Knowledge that grows from answers** | `memory_entries`, versions, uses; answered questions and kept outputs become entries; Knowledge page; "Remember this"; "Used / Learned" on the Work screen from rule-based proposals | 1 |
| 3 | **Skills** | `skills`, versions, patch, approve, lock; Skills tab and skill page with history; "Save as a skill" from a work; link a skill to a notebook; "Turn into a workflow" through existing Keep | 1 |
| 4 | **Routines and search** | `routines` and runs; kept checks owned by a bot and actually scheduled; Routines tab; search over knowledge, outputs and answers | 1, 2 |
| 5 | **Agent loop** | Tools of 6.7; item-level output updates; a bot does a work end to end for the Data analyst (its steps already run for real); budgets and stop | AI provider key |
| 6 | **Review pass** | Model-written proposals with the validation rules; auto-keep policy; skill patches from use; outcome per skill use | 5 |
| 7 | **Ask** | Answer with sources over search; "Start a work to find out" | 4, AI provider key |
| 8 | **Not twice** | Fingerprints for pages, files, schemas; skip and re-read logic; stored browser state per connection; UI tester and Process analyst end to end | 5, 6 |
| 9 | **Control** | Per-bot approval rules, hard limits, audit view, stale and archive job, permissions through `authorize` | 3, 6 |

Tests for each phase follow the existing split: unit tests for pure functions (operation validation, promotion
rules, fingerprint comparison), integration tests against Postgres for services and routes, and a Playwright drive
of the screen.

Success measures to track from phase 2 on:

- Questions asked per work, for the same kind of work over time (should fall).
- Share of a work's inputs that came from memory (should rise).
- Steps and model cost per work of the same kind (should fall).
- Skills with five clean uses that became workflows.
- Proposals kept versus discarded (a low keep rate means the review is too eager).


## 9. Reference map

Where to look in `reference/` when building each part.

| Our part | Hermes Agent | OpenClaw |
|---|---|---|
| Core notes, limits, frozen snapshot | `tools/memory_tool.py`, `tools/memory_tool_store.py` | `src/agents/embedded-agent-helpers/bootstrap.ts`, `src/agents/workspace-bootstrap-policy.ts` |
| When to write memory vs a skill (prompt text) | `agent/prompt_builder.py` (`build_memory_guidance`, `SKILLS_GUIDANCE`) | `docs/reference/templates/AGENTS.md` |
| Review pass | `agent/background_review.py` (prompts at 446-655, tool whitelist at 1192) | `extensions/skill-workshop` (`experience-review-prompt.ts`, `experience-review-scheduler.ts`) |
| Promotion by evidence | — | `extensions/memory-core/src/short-term-promotion.ts`, `src/memory-host-sdk/dreaming.ts` |
| Safe rewrite of memory | `tools/memory_tool_store.py` (batch against final state) | `extensions/memory-core/src/dreaming-consolidation.ts` (`validateConsolidationPlan`) |
| Trust and origin | `approval/threat_patterns.py`, `tools/skills_guard.py` | `docs/concepts/memory-provenance.md`, `src/state/openclaw-agent-schema.sql` (provenance tables) |
| Skills: format, patch, ledger | `tools/skill_manager_tool.py`, `tools/skill_ledger.py`, `tools/skills_tool.py` | `extensions/skill-workshop`, `docs/tools/skills.md` |
| Skill hygiene | `agent/curator.py`, `tools/skill_usage.py` | skill-workshop archive and "diet" |
| Staged approval of writes | `approval/write_approval.py` | skill-workshop propose mode |
| Search over past work | `tools/session_search_tool.py`, `persistence/sqlite/_schema_ddl.py` | `src/agents/memory-search.ts`, `extensions/memory-core/src/memory-tool-contract.ts` |
| Routines | `cron/jobs.py`, `cron/scheduler.py`, `cron/scheduler_prompt.py` | `packages/gateway-protocol/src/schema/cron.ts`, `cron_run_receipts` |
| Approval of actions | `approval/gate.py`, `approval/floors.py`, `approval/smart.py` | `docs/gateway/` approvals, exec security modes |
| Handing tasks between bots | `hermes_cli/kanban_db.py`, `bots/relay.py` | `docs/plugins/workboard.md`, `docs/concepts/multi-agent.md` |
| Browser logins | `browser/desktop_profile.py`, browser vault | dedicated profile and "Take control" |
| UI ideas | — | `ui/src/app-route-paths.ts`, `ui/src/pages/agents/` (panels Overview, Files, Tools, Skills, Channels, Cron, Memory) |


## 10. Open questions

1. **One definition, many projects** is settled (section 1a). Open: how a definition is versioned and rolled out,
   and whether a project can stay on an older version.
2. **Who may keep a proposal?** Anyone in the project to start; rules and logins could need the project owner once
   roles exist.
3. **Bots handing work to each other** (UI tester asks Data analyst to check a number). Left out of the first nine
   phases; the roster and inbox are designed so a hand-off is just a work with a bot as the requester.
4. **Channels** (Slack, email) for questions and results. The inbox comes first; routine delivery already has a
   `deliver` field for the rest.
5. **Model choice per bot** and what the default is; needs a provider key to test.
6. **Renaming.** "Bench" disappears from the UI in phase 1 in favour of "bot"; templates remain as what a new bot
   starts from.
