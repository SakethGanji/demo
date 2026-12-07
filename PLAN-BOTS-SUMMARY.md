# How it works, in plain terms

> **Consolidated in `PLAN-MASTER.md`.** That file is the single plan; where it and this file disagree, it wins.

A one-read summary of the plan. Details are in `PLAN-BOTS-TOOLKIT.md` (tools, chains, infrastructure) and
`PLAN-BOTS-FLOW.md` section 12 (what each bot stores). Nothing here is built yet; it is a plan that nine
independent reviews have tried to break.

## The idea

Three specialists, each with its own workbench:

| Specialist | Works on | Its tools | What it remembers |
|---|---|---|---|
| Data analyst | a dataset | look up definitions, run a query, compare two results, set an alert | what each figure means, how tables join, saved queries, past results with their dates |
| UI tester | a web application | sign in as a role, look at a page, click, check, replay a route, run tests | screens and their states, how to find each button, flows, sign-in and test data recipes |
| Process analyst | a process in documents and code | find, read, quote, compare rules, draw the process | sources and which one wins, quoted claims, rules, the process as a map, past rulings |

They share everything else. That is why adding a use case, or later a fourth specialist, does not mean starting again.

## The building

| Part | Plain description | It must never |
|---|---|---|
| Ask bar | The front desk. Takes the request and draws the result from structured data | Show raw model text |
| Router | The receptionist. Fixed rules narrow to a few possible jobs; the model picks one or asks | Invent a job |
| Job cards (manifests) | One file per use case: which tools, how many steps, what it accepts and produces | Be changed by users |
| Run loop | The case manager. The model asks for a tool, the platform runs it, the answer goes back, until done or out of budget | Keep its progress only in memory |
| Tool gate | The guard. Checks every call, caps the size of every answer, blocks any number the model typed itself | Let the model count, compare or copy figures |
| Three workbenches | The specialists' tools above | Be shared loosely; each tool has one job |
| Filing cabinet | Every made thing is a version. New things are drafts until a person keeps them. Links record what was built from what | Edit an old version |
| Logbook | Every run and every step, written down before it happens | Be rewritten |
| Step-keeper and address book | Passes kept things between specialists in a defined order. The address book says which screen and which table belong to which process step | Use the model, or move without a person's yes |
| Timer | The existing workflow engine re-runs kept things on a schedule | Need the model |

One Postgres database holds the cabinet and the logbook. A file store holds screenshots, recordings and large results.

## One request

"How many refund calls failed yesterday, and alert me weekly."

1. The request is logged as a run on the dataset.
2. The router picks the Data analyst and the job "answer a question", with an alert as a follow-on.
3. The platform searches what is already kept and hands the model the matches and about ten tools.
4. The model looks up what "failed" means, checks the columns, writes the query.
5. The platform runs it and returns the total, the first rows, the date the data is true as of, and any warnings.
6. The card shows the answer, a draft saved query and a draft alert. The figure on the card is filled in by the platform.
7. A person keeps the query and switches the alert on.
8. Each week the timer runs that exact version with no model. If the query or its tables change, the alert is flagged.

## One job across specialists

"The handbook says refunds over 500 need approval. Is that true in the data and on screen?"

1. The platform recognises a defined chain and shows a plan: three steps, which dataset and site, anything missing.
2. The Process analyst finds the sentence. The platform accepts the rule only if the quote matches word for word and contains "500". A person keeps it.
3. The address book says which table and column hold refunds. The Data analyst counts breaches. A person keeps the check.
4. The UI tester signs in as clerk and approver, tries 499, 500 and 501, and drafts a test. A person confirms.
5. Everything links back to that version of the rule. When the handbook changes, all three are flagged.

## What the model does and does not do

**Does:** picks from a shortlist, chooses tools, writes queries, proposes drafts, words explanations.

**Does not:** count, compare or copy numbers; keep, delete or switch anything on; write sign-ins; click from memory; decide rulings; start another specialist.

## How it grows

| Growing by | What stays | What is added | What bends first |
|---|---|---|---|
| People | Everything | A separate worker process, team quotas | The single engine process, around 50 users |
| Use cases | Tools and stores | One job card each; now and then one tool or type | Picking the right job from a long list, hence the shortlist |
| Combinations | The step-keeper | A chain card and an address-book entry | Missing address-book entries |
| Specialists | Loop, cabinet, logbook, router, step-keeper | Its own tools, stores and screen parts | Five hard-coded assumptions, removed in the first build step |
| Data | The database | Clean-up rules; big things go to files | Browser hours and the bank's own databases under scheduled re-runs |
| Upkeep | Re-runs need no model | Repair and review need the model and a person | The review pile, which needs an owner |

## Across a bank

Forty realistic requests from twelve areas (contact centre, payments, cards, lending, onboarding, finance,
risk, audit, release, support, product, branch) were tried against the plan.

| Outcome | Count |
|---|---|
| Works on one specialist | 12 |
| Works through a defined chain | 7 |
| Should be declined (production actions, judgements) | 5 |
| Was a gap | 16 |

The gaps had three causes, and the plan now has an answer for each: a file someone hands over (uploaded
file as a subject), a result that must last or be exported (evidence pack, recorded sampling), and evidence
in another system such as ticketing or logs (a read-only connector, designed for, built later).

It will not act on production, give judgements, read what is not registered, combine specialists in
undefined ways, or answer with nothing behind it. Audio, scans, mobile apps and mainframe screens are out.

## Not known until built

- Cost per request, and whether cost falls over time. The plan measures it from day one and promises nothing.
- Whether similar screens can be told apart reliably, and whether change detection stays quiet.
- Whether people keep and maintain things.
- How long each step takes; nothing is sized.
- The codebase has no job queue, crash-safe run record or step-by-step browser session yet. The browser session is the biggest unknown and is tried first, alongside the shared half.

## Order

0. One set of documents. 1. Shared half, with the browser trial alongside. 2. Data analyst on the IVR dataset.
3. Two more use cases as job cards only. 4. UI tester on one recorded flow. 5. Address book and step-keeper with
one chain. 6. Process analyst. Twelve cheap pass/fail tests along the way decide whether to continue.
