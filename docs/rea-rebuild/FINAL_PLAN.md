# Final plan — Process Register and legacy transition kit

Status: plan for decision. Nothing here has been built or tested. Sizes are estimates and are
marked as such. "Process Register" is a placeholder name.

This plan replaces the earlier build guides as the thing to act on. Those guides stay in this
folder as reference; section 12 says which parts are reused.

---

## 1. The idea in one paragraph

After the P1 caused by a hardcoded employee identifier, the business wants to know what
automated processes exist today and which are outdated. We build a **register**: a complete,
automatically refreshed list of every workflow, scheduled job, integration and rule, each with
what it does, whether it still runs, who owns it, what it relies on, and whether any of that has
gone stale. If that documentation proves **reliable**, the same register becomes the
specification for moving a legacy application to a new platform, and we add a small kit that
tracks and checks the move.

Reliability of the documentation is the hinge. Stage 3 exists to measure it. If it fails, the
register is still useful for risk, but the transition kit should not be built on it.

---

## 2. What makes this worth building beyond an AI coding agent

An agent in a terminal can find and fix a hardcoded value in one repository when asked. It
cannot:

| Need | Why an agent alone falls short | What we build |
| --- | --- | --- |
| Completeness | Agents sample and skip; an inventory must be exhaustive and repeatable | Deterministic collectors |
| Memory | A session ends; trends and history need storage | The register (a database with history) |
| Facts from systems of record | No standing access to leaver data, run history, expiry dates | Resolvers and usage feeds |
| Acting on events | Nothing runs unless someone starts it | Triggers |

Everything else is done by the agents or by tools the bank already has. That boundary is
deliberate: see section 5.

---

## 3. Stage 0 — the one-week test (do this before anything else)

**Work:** scan all source repositories and one platform export for personal identifiers and
email addresses; join the hits against the leaver and transfer list; have the agent classify
each hit as *controls behaviour* (routing, approval, ownership, credentials, scheduling) or
*harmless* (comment, test data, log text).

**No new software.** A script, the agent, a spreadsheet.

**Decision:**

| Result | Action |
| --- | --- |
| Many live, behaviour-controlling hits, across more than one platform | Go to stage 1 |
| A handful, all in source repositories | Fix them with the agent, add a merge check, stop |
| Cannot get the leaver list or a platform export approved | Stop and resolve access first; nothing later works without it |

Record the counts. They are the business case.

---

## 4. What the register holds

| Record | Meaning | Key fields |
| --- | --- | --- |
| **Source** | A place logic lives | platform, location, collector version, last collected, coverage |
| **Item** | One workflow, job, integration or rule | source, stable key, type, name, logic hash, first seen, last seen |
| **Reference** | Something an item points at | item, kind, value (or masked value), exact location, controls-behaviour flag |
| **Target** | The thing pointed at | kind, identifier, status from the system of record, checked at |
| **Link** | One item uses another | from item, to item, kind |
| **Run summary** | Usage | item, period, run count, last run, failures |
| **Owner** | Accountability | item, business owner, technical owner, source of that fact |
| **Description** | What the item does, in plain language | item, logic hash, sentences each with a pointer to the logic, generated at |
| **Confirmation** | An owner's answer | item, description version, still needed, still correct, by whom, when |
| **Finding** | A risk raised | item, rule, severity, status, ticket |

Rules that apply to every record:

- Every fact carries where it came from and when.
- Every collection states its **coverage**: complete, partial (with what was missed) or
  unknown. Partial coverage is shown wherever the data is shown.
- Credentials are never stored: only the location and the kind.
- Personal identifiers are personal data. Access to the register is restricted and logged;
  retention follows the bank's policy. **Decision needed** from privacy and security.
- History is kept; nothing is overwritten.

---

## 5. What is built, reused, and left out

| Piece | Decision | Reason |
| --- | --- | --- |
| Collectors, one per platform | **Build** | The exhaustive part; nothing else provides it |
| Detectors (rules kept as data) | **Build** | New kinds of risk become new rules, not new code |
| Resolvers (check against systems of record) | **Build** | The join is the product |
| Register database with history | **Build** | Memory |
| Triggers and merge check | **Build** | Prevention |
| Plain-language descriptions | **Agent** | A prompt plus stored output; the *checking* of it is built (section 8) |
| Triage and proposed fixes | **Agent** | What agents are good at |
| Owner confirmation | **Reuse** existing ticketing or attestation tool | Do not build a workflow product |
| Dashboards | **Reuse** existing reporting on the register | Same |
| Tools for the agent | **Small** | Query the register, fetch logic, record a conclusion |
| Transition kit | **Later**, stage 5 | Only when a real migration is scheduled |

---

## 6. How it works

### 6.1 Collectors

One per place logic lives: source repositories; each workflow or low-code platform (definitions
exported as files or through its administration interface); database configuration and routing
tables; job schedulers; integration configurations.

Each collector is deterministic, read-only, and outputs items with a stable key and a logic
hash, plus a coverage statement. A collector never interprets; it lists.

**The connector is most of the work for each platform, and cannot be sized until the platform
is named.**

### 6.2 Detectors

Rules stored as data, each with an identifier, a pattern or structural match, the reference
kind it produces, and one matching and one non-matching test case. First kinds: person
identifier, email address, username, organisation code, service account, credential location,
host or address, interface version, fixed date, fixed amount or threshold.

The exact format of the bank's employee identifier is supplied by the bank; it is not assumed
here.

### 6.3 Resolvers

| Reference kind | System of record | Statuses |
| --- | --- | --- |
| Person | Identity directory and leaver feed | active, leaving, left, moved, not found |
| Organisation code | Organisation hierarchy | current, retired, not found |
| Service account, credential, certificate | Identity and secrets inventories | valid, expiring, expired, ownerless |
| Host, address, interface version | Service inventory and interface catalogue | live, retiring, retired, unknown |
| Runtime or framework version | Lifecycle data maintained by the bank | supported, ending, ended |

A reference that cannot be resolved is **unknown**, never "fine".

### 6.4 Signals and status

| Signal | Source |
| --- | --- |
| Last run, frequency, trend | Run summaries |
| Last changed; whether its authors are still here | Change history joined to identity |
| Owner present and active | Owner records joined to identity |
| Stale or unknown references | Resolvers |
| Tests and documentation present | Source and platform metadata |
| Owner confirmation age | Confirmations |

Status is derived by published rules, for example:

- **At risk:** a behaviour-controlling reference to someone who has left or is leaving; or no
  active owner; or an expired credential or retired interface.
- **Probably unused:** no runs within a period longer than its expected cycle.
- **Unknown:** coverage is partial or usage data is missing.
- **Healthy:** none of the above and confirmed by its owner within the review period.

A job that runs once a year looks unused for eleven months, so each item type has an expected
cycle, and "probably unused" is a question for the owner, not a verdict.

### 6.5 Triggers

| Event | Action |
| --- | --- |
| Leaver or transfer flagged | List everything that references or is owned by that person; raise tickets **before** the account is disabled |
| Credential or certificate nearing expiry | List dependants; raise tickets |
| System or interface scheduled for retirement | List dependants |
| Change request raised against an item | Attach its references, links, owner and status |
| Code merge | Block new behaviour-controlling personal identifiers |
| Schedule | Re-collect, re-resolve, refresh status |

The first row is the control that would have prevented the P1.

---

## 7. Where the agent fits

- Classifies each reference: does it control behaviour, and what breaks if the target goes
  away.
- Writes the plain-language description of each item.
- Proposes the fix (role, group or configuration lookup) and raises the change.
- Answers questions over the register for engineers and analysts.

The agent reads through a small set of query tools and writes only conclusions back. It does
not change platforms directly. Everything it reads from logic is treated as data, not
instructions.

---

## 8. Making the documentation reliable

This is the part that decides whether the transition kit is possible.

**How a description is produced**

1. The agent reads one item's logic and writes short statements of what it does.
2. Every statement must point to the exact place in the logic that supports it. A statement
   with no pointer is rejected.
3. A second, separate pass checks each statement against the place it points to and marks it
   supported, unsupported or uncertain. Unsupported statements are removed; uncertain ones are
   shown as uncertain.
4. Statements are labelled **observed** (the logic says so) or **inferred** (reasoned).
5. *Why* a rule exists is recorded as unknown unless a linked document or the owner supplies it.
6. The description is tied to the logic hash. When the logic changes, the description is
   marked out of date and regenerated.
7. The owner confirms, corrects or rejects it.

**How reliability is measured (stage 3)**

- People who know the applications review a sample of descriptions against the real logic.
- Count three things: wrong statements, missing behaviour, and statements marked uncertain.
- Agree the acceptable rates with the business **before** looking at results.
- Repeat on each new platform; do not assume accuracy carries over.

**What it will not do**

- Recover intent nobody recorded.
- See behaviour that is not in the logic: manual steps, a person's mailbox rule.
- Guarantee completeness where coverage is partial.

If the measured error rate is too high, descriptions stay as an aid for engineers and are not
used as a migration specification.

---

## 9. The transition kit (stage 5)

Built only when a real migration is scheduled and stage 3 has passed.

| Part | What it does |
| --- | --- |
| **Scope cut** | From the register: everything in the application that is probably unused or unowned is proposed for retirement, not migration. Owner decides. |
| **Specification pack** | The confirmed descriptions, references, links and interfaces for the application, exported as the requirements for the new build |
| **Checklist** | One line per item: migrated, retired, or open; who owns it in the new system; who signed it off. Closed only with evidence. |
| **Match check** | The same scripted journeys run against the old and new versions; screens, calls and results compared. Each claim is pass, fail or unknown. There is no overall "equivalent" verdict. |
| **Fix-on-the-way list** | Every hardcoded reference in scope, so the new version uses roles and configuration |

The agent does the conversion work with normal tools. The kit tells it what exists, what to
leave behind, and when it is done.

The checklist and match check are specified in `MODERNISATION_GUIDE.md`, sections 7.7 and 9.

---

## 10. Stages, gates and rough sizes

Sizes are estimates in engineer-weeks for work that has not been designed in detail.

| Stage | Outcome | Rough size | Gate to continue |
| --- | --- | --- | --- |
| 0 | Test scan and counts | 1 | Result table in section 3 |
| 1 | Register, source-repository collector, detectors, identity resolver, findings | 4–6 | Findings match stage 0 by hand-check; no secrets stored |
| 2 | First platform collector, run history, ownership, status rules | Unknown until the platform is named; plan 4–8 | Collector coverage is complete or its gaps are listed; status rules agreed with owners |
| 3 | Descriptions with the checking pass; reliability measured | 2–3 | Error rates within what the business agreed |
| 4 | Triggers wired into offboarding and change approval; merge check | 2–4 | One real leaver and one real change handled end to end |
| 5 | Transition kit, on the first scheduled migration | 6–10 | Stage 3 passed; a migration exists |
| 6 | More platforms and more reference kinds | Per platform | Each new collector meets the stage 2 gate |

Stages 1 to 4 are the product. Stage 5 is optional and conditional. Stage 6 is where most of
the long-term effort goes.

**Stop conditions at any stage:** access to leaver data or run history is refused; an existing
bank tool is found to cover the same join; the register is not being refreshed automatically.

---

## 11. Decisions and access needed

1. Which platform the P1 occurred on, and whether its definitions and run history can be
   exported. This picks the stage 2 collector.
2. Approval to use leaver and transfer data, and the directory, for this purpose.
3. Approval for application logic to be sent to the approved model endpoint.
4. Who owns the register and its rules once it runs. Without an owner in risk or operations it
   will decay.
5. Which existing tools cover parts of this: application inventory, identity governance,
   secret scanning, platform health scanners, process mining. Not checked.
6. Acceptable error rates for descriptions (section 8).
7. Where confirmations and tickets go.

---

## 12. What carries over from the earlier documents

| Earlier document | Reused | Not used |
| --- | --- | --- |
| `BUILD_GUIDE.md` | Evidence and coverage rules (section 5); audit log (6.4); the small tool server skeleton (phase 2), if the agent is given tools rather than direct queries; the secret-handling rule (phase 6) | The binary, archive, .NET and Ghidra phases, unless an application has no source |
| `MODERNISATION_GUIDE.md` | Rules as data (5.4); checklist and match check (7.7, 9) | The framework inventories and style tools |
| `README.md` | The legal ranking of use cases | The rest |

The binary reader in `BUILD_GUIDE.md` becomes relevant in one case only: a legacy application
whose source is lost. Then it is how the agent finds out what the program does, and it feeds
the same register.

---

## 13. Main risks

| Risk | Mitigation |
| --- | --- |
| The register goes stale and loses trust | Scheduled re-collection; show collection date and coverage everywhere |
| Owners confirm without reading | Ask only about at-risk and probably-unused items; attach usage data to the question |
| Too many false alarms in the first run | Agent classifies behaviour-controlling versus harmless before anything is ticketed |
| Platform exports are incomplete | Coverage is stated; partial means unknown |
| Descriptions are wrong in ways nobody notices | Section 8 checking pass and measured sampling |
| It duplicates a tool the bank owns | Decision 5 before stage 1 |
| Connector effort grows with every platform | Order platforms by incident history and criticality; stop when the marginal value drops |
