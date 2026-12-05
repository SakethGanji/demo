# Bots that learn: adversarial review

Four independent reviewers were asked to break the approach in PLAN-BOTS.md and PLAN-BOTS-BACKEND.md, each from one
angle: wrong knowledge, replacing UI testers, variations and versions, and proof that it improves. This is the
combined result. All four reached the same verdict: **sound only with specific changes**. None said stop.

## 1. What holds up

- Platform-owned roles and a fixed catalogue of use cases.
- Typed outputs that are versioned and updated in place.
- Knowledge as rows with versions, recorded uses, and proposals that people approve.
- Approval before any change to a real system.

## 2. What does not hold up

| # | Problem | Why it matters |
|---|---|---|
| 1 | Nothing proves it gets better. The planned measures count activity ("used an entry", "fewer questions"), not correctness. | Fewer questions can mean the bot is guessing from old notes. A bank will not accept trend counters. |
| 2 | Wrong knowledge cannot be recalled. One click makes an answer a current decision; if it is wrong there is no list of what was built on it. | Ten later works and a schedule can sit on one wrong fact. |
| 3 | Staleness is only detected when a schema or page changes. A business rule that changes silently is never caught. In code the fingerprint is a hash of the entry's own text, so it detects nothing. | The most common real failure is not covered. |
| 4 | Search and Ask return proposed and out-of-date entries. The plan says they must not. | Unapproved and withdrawn facts reach people today. |
| 5 | No organising unit. Every run is a new work named after its use case. | In a year the workspace is a flat pile of identically named works. |
| 6 | No parameters or variants. A different threshold or table means asking the platform team. | Teams will wait in a queue or keep shadow copies. |
| 7 | No version on a use case, and no record of what a run used (definition, parameters, knowledge versions, model). | A past output cannot be explained or reproduced. |
| 8 | A rerun silently overwrites a person's correction. | People stop correcting. |
| 9 | The UI tester has no source of truth for "expected". It writes tests from what it sees, so a bug becomes the expected result. Re-running tests needs a model each time. | It is an inventory and smoke check, not a tester. |
| 10 | Knowledge has no environment, team or role scope. | A UAT fact is used on a production run. |
| 11 | Who approved is free text in the request, and one person can approve alone. | The audit trail is forgeable. |

## 3. The changes

### 3.1 One workplace that grows: the subject

The organising model becomes **Project → Subject → Variant → Runs → Outputs**.

- A **subject** is the long-lived thing the work is about: one site, one dataset, one process, one repository, in one
  environment. Knowledge, skills, kept tests and schedules belong to a subject.
- A **variant** is a use case with chosen parameter values, saved under a name ("Missing codes, WhatsApp only, 25%").
  The platform team declares which parameters exist and their allowed range; the project picks values.
- A **run** updates the variant's outputs in place and adds a version. The work is the live state of one variant on
  one subject, not a new row per request.
- Every run stores a **manifest** that is never deleted: use case version, parameters, role definition version, model,
  the knowledge and skill versions it was given, connection and environment.

### 3.2 Wrong data and corrections

- Each entry records its **basis**: observed (read directly from the system), inferred (the bot's reading of meaning)
  or stated (a person said so). Only observed facts may be kept without a person. Inferred ones show as "assumed" in
  outputs until a named owner confirms them.
- Each entry has a **scope** (environment, team), an owner role, a review date, and a link to the entry it replaces.
  A new decision on the same subject and scope must replace or dispute the old one; disputed entries are not used.
- Uses are recorded per output, and derived items (summaries, skills, workflows) link to what they came from. So
  correcting or withdrawing an entry opens an **impact list**: every output, skill and schedule built on it is flagged
  and its owner told.
- A person's correction to an output is stored as an **override on that item** and re-applied after every rerun. If
  the new result differs, the person is shown both and chooses. Each override becomes a proposal to learn.
- One shared rule for every read path: only current entries are used. A test per path.
- Rules, skills and decisions need a second approver. Identity comes from sign-in, not from the request.

### 3.3 Versions

- Each use case has a version and a change note. Works and schedules show "new version available, here is what
  changed"; moving to it is a recorded act. The platform team can retire a version by date.
- Skills and entries record the version they were learned under. A major change suspends a skill until it is replayed.
- A model change is treated the same way: nothing rolls out until the known-answer set passes.

### 3.4 UI testing

- A test case is a first-class record with where its **expected result** came from: a requirement, a person's
  decision, or observed. Observed tests are labelled as such and do not count toward sign-off until a person confirms.
- A kept test is a **frozen script** run with no model. The model is called only when a test fails, to triage and to
  propose a repair that a person approves.
- All kept tests run every time. Page fingerprints decide only whether to re-describe a page.
- Environment and user role are part of every test and entry. Tests that change data run only where the data is
  disposable and a reset step is declared.
- Every scheduled run produces a signed result, including "ran, all passed" and "could not log in".
- Realistic share of a UI tester's work: 10 to 15% in year one (read-only regression, inventory, evidence, first
  triage); 30 to 40% by year three with the changes above. Deciding what correct means, exploratory testing, test data
  design, money-moving flows and release sign-off stay with people.

### 3.5 Proof that it works

A five-week pilot, Data analyst only, on a frozen copy of one database:

- 30 tasks with answers written by a human analyst: 10 repeats, 10 new questions on the same tables, 10 traps (a
  renamed column, a withdrawn decision, a changed definition).
- Three arms: no memory; learning memory; a human-kept wiki with plain search.
- Continue only if learning memory beats no memory by 15 points on repeats and 5 on new questions, is not more than
  5 points worse on traps, uses zero withdrawn entries, and beats the wiki arm by 10 points or matches it for under a
  third of the human effort.
- Stop if it does not beat the wiki arm, or is more than 10 points worse than no memory on traps, or approvers catch
  fewer than half of deliberately wrong proposals.

The same known-answer set then runs on every change to knowledge, skills, a definition or the model.

## 4. Order of work

1. Fix now (cheap, and the plan already promises it): only current entries on every read path; identity from sign-in.
2. Decide the schema before more is built: subject, variant and parameters, use case version, run manifest, entry
   basis and scope. Works created without these cannot be repaired later.
3. Run the pilot with a minimal agent loop. Do not build the review pass, consolidation, skills-to-workflow or chains
   first.
4. Build the rest only if the pilot passes.
