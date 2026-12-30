# PRODUCT-PLAN: an end-to-end application conversion product

Date 2026-12-30. Lead architect. Inputs: docs/plan/A-D, FINAL-VERDICT, POWER-EVALUATION, validation/89 and 90, lite/README. Facts marked (est) are estimates, not measurements. Nothing here has been built yet unless the table says "exists".

Ground rules fixed by the owner and the sandbox: the target stack is any (the agent writes the rewrite; tools only analyze and verify); source is usually available, decompilation otherwise; no real bank data; the legacy app is never run outside the verification sandbox; GitHub is not a source for trial apps (registries and Apache release zips only).

---

## 1. Product definition (10 lines)

1. The product is a **conversion workbench**: a toolkit plus playbooks that let a Claude agent convert a legacy application to a new stack **and prove, unit by unit, what was and was not shown equivalent**.
2. Users: a bank modernization team (engineers who review) and the agents they run (Claude sessions, in OpenShift pods or on a workstation). Reviewers read the report; agents call the tools.
3. Input: an application as source tree, build artifact, or binary (decompiled when needed), plus its config/deploy files, plus optional tests, logs or sample traffic. Synthetic or scrubbed data only.
4. Output: (a) the converted application in the chosen target stack; (b) a **conversion ledger** (every unit, its state, claims, evidence); (c) a **verification report** (cases replayed, divergences, coverage, unknowns, harness kill rate); (d) a review queue ordered by risk.
5. Tools never write the rewrite and never judge it by LLM opinion. The oracle is the legacy application's recorded behaviour, replayed against the rewrite.
6. What the product adds over a bare Claude session (validation/90): secret masking, bounded output, honest partial flags, a ledger that survives context loss, an external behavioural oracle, and review gates. It does not claim better comprehension on small apps.
7. Scope first: non-mainframe (Java, .NET, Python, Node, PHP, native, SQL, scripts, deploy files). Mainframe/COBOL is a separate track, out of scope.
8. "Done" for a unit = state `verified` (all recorded cases pass or every divergence is classified), coverage and unknowns listed, harness kill rate shown, then `reviewed` and `approved` by a named human.
9. "Done" for an application = every unit is approved or explicitly waived, the ledger is complete, and the report states residual risk (never "proven equivalent").
10. Not promised: formal equivalence, behaviour never exercised by a recorded case, real-data safety, mainframe, GUI pixel parity.

---

## 2. Architecture

### 2.1 Pipeline and components

```
 S1 INVENTORY ──► S2 UNDERSTAND ──► S3 SPECIFY ──► S4 REWRITE ──► S5 VERIFY ──► S6 GOVERN ──► (report)
   │                 │                 │              │              │             │
 [C1 inventory]  [C2 code graph]   [C4 unit         [C6 stack      [C8 recorder] [C10 ledger]
  bundle_map       tree-sitter      planner]         playbooks]    [C9 difftest] [C11 gates]
  archive_list     jdeps/Roslyn   [C5 spec+evidence  AGENT WRITES   sandbox       [C12 report]
  identify         Lite readers    template]         the code      (unshare)     [C13 masking]
                   decompilers                                                     
 ───────────────────────── S7 SCALE: shard per unit, one agent per shard, merge agent, ledger as shared state ──────────
 ───────────────────────── C14 packaging: MCP server, container image, OpenShift Job/Deployment ─────────────────────────
```

Data flow in one line: inventory -> graph -> units (ordered leaves first) -> per-unit spec with evidence ids -> characterization recording on the original in the sandbox -> agent rewrites -> difftest replays on the rewrite -> divergence diff goes back to the agent (bounded loop) -> ledger state advances -> human review -> report.

### 2.2 Component table

Status: EXISTS (in Lite today), REUSE (open-source tool, wrapped), BUILD (new code), AGENT (a Claude session does it with a playbook), REA (optional borrow). Lines are new code (est), Python unless stated.

| # | Component | Stage | Status | Lines (est) | What the owner sees |
|---|---|---|---|---|---|
| C1 | Inventory: `bundle_map`, `identify`, `archive_list`, build-file readers, line counts per language | S1 | EXISTS + 150 BUILD (tokei-style counter, build-system detector) | 150 | Table of components, languages, sizes, entry points |
| C2 | Source code graph: tree-sitter symbols/imports/calls for Java, C#, Python, JS/TS, PHP, Go; `jdeps`/Roslyn/`go list` as exact-where-available; stored as SQLite (nodes, edges) | S2 | BUILD on REUSE | 700 (3 wrappers via wrapfw ~150 each + graph store 250) | Dependency graph, fan-in/out, cycles, dead-code candidates |
| C2b | Binary/decompiled path: Lite managed/native readers, decompilers (ilspycmd, Vineflower, CFR, Ghidra) | S2 | EXISTS | 0 | Decompiled sources flagged `trust: decompiled` (lower trust, more weight on C8) |
| C2c | Config/deploy/SQL/script readers, secrets finder, `deploy_graph` | S2 | EXISTS | 0 | Config facts, secrets (masked), deploy joins |
| C3 | Semantic-risk scanner: find money/rounding, date/time-zone, encoding, integer width, null, collation, locale, randomness patterns per unit | S2/S5 | BUILD (tree-sitter queries + regex rules) | 350 | Per-unit risk tags that drive extra boundary cases and review order |
| C4 | Conversion-unit planner: cluster graph into units (module/class-cluster/endpoint/stored proc), size cap per unit, topological order, shared-kernel detection, estimate per unit | S2/S4 | BUILD | 450 | Unit list with order, size, risk, dependencies |
| C5 | Per-unit spec template and verifier: spec must cite evidence ids and file:line; checker confirms every cited id and line text exists; unknowns recorded explicitly | S3 | EXISTS (evidence ids) + BUILD claim checker | 350 | `specs/<unit>.md` with claims linked to evidence, unknown list |
| C6 | Rewrite playbooks per stack (section 2.3) | S4 | AGENT (markdown we ship) | 7 files, about 80-120 lines each | The rewrite itself, in the agent's workspace |
| C7 | Build/test repair loop on the rewrite: compile, run, feed bounded errors back, N attempts then escalate | S4/S5 | AGENT + BUILD thin driver (in `loop.py`) | 130 | Attempts per unit in the ledger |
| C8 | Characterization recorder: run the original in the sandbox, record inputs/outputs/side effects as JSONL traces; seeds from shipped tests, logs, HAR, GOLDEN files; boundary and property generators | S5 | BUILD (D slice 1-3) | 700 (sandbox 220, http 190, cli 120, harvest 150, gen 280 less overlap) | `traces/<unit>.jsonl` + recording log (what ran, what it touched) |
| C9 | Differential verifier: normalizers, typed verdicts (EXACT, NORMALISED-EQUAL, FORMAT-ONLY, DIVERGENT, UNRESOLVED), DB/file state diff, flake detector, coverage, mutation self-check | S5 | BUILD (D sections 1.5-1.8, 3) | 1,700 | Verdict per unit with minimal diffs, rule-fire counts, kill rate |
| C10 | **Conversion ledger**: SQLite + hash-chained JSONL event log; unit state machine; claim-to-evidence links; unknown registry; coverage | S6 | BUILD | 600 | `ledger.db`, `ledger.jsonl`, CLI `ledger status` |
| C11 | Review gates: state transitions need preconditions; risk-ordered review packets with a size cap; reviewer sign-off recorded | S6 | BUILD | 250 | `review/<unit>.md` packet, approve/reject command |
| C12 | Report generator: Markdown + JSON from ledger and difftest output; per-unit and app-level; cost and time block | S6 | BUILD | 300 | `report.md`, `report.json` |
| C13 | Masking and bounded output | all | EXISTS (best effort, not a guarantee) | 0 new; ongoing fixes | Every tool response masked, 8 KB budget, `partial` flags |
| C14 | Packaging: container image, MCP server entry (exists), OpenShift manifests, storage and secrets layout | all | BUILD | 300 (Dockerfile, manifests, entrypoint, smoke test) | Image + YAML + runbook |
| C15 | Dynamic capture beyond the sandbox (debugger, Frida, live browser) | S5 | REA optional, in sandbox | 0 | Only when C8 cannot reach a behaviour |
| C16 | Sharding/merge: one agent per unit batch, merge agent owns cross-unit constants; `cross_component_constants` join tool | S7 | AGENT playbook + BUILD tool | 350 | Shard plan; merge notes in ledger |

Total new code: about 6,000-6,500 lines (est), of which the verifier family (C8+C9) and ledger/gates/report (C10-C12) are about 4,000. Lite is about 17K lines today; the product after build is about 23K, plus playbooks. Lite's 90-tool surface is **not** exposed by default: the MCP server offers a "core" profile (about 15 tools: inventory, graph query, readers per stack, masking-aware reads, difftest, ledger) and an "advanced" profile (the rest, for binaries). This addresses G12 (tool-surface cost).

### 2.3 Playbooks (shipped as markdown; one per stack plus ops)

Location: `product/playbooks/`. Each is a skill file the agent loads at start (`SKILL.md` format for Claude Code; plain markdown for MCP prompts). All share a common header `00-common.md` (about 100 lines): pipeline S1-S7, ledger commands, the rule "no claim without evidence id", the rule "never run the original outside `difftest record`", masking rules, unit loop, escalation after 3 failed repairs, how to write unknowns.

| File | Covers | Key content |
|---|---|---|
| `java-spring.md` | Java EE, Spring/Boot, Struts, JPA, XML service defs (OFBiz-style), Maven/Gradle | Read order: build file, descriptors (`java_descriptors`), entities, services, controllers; where hidden logic lives (XML, annotations, AOP, scheduled jobs); BigDecimal and rounding mode checklist; transaction boundaries; porting map to target idioms; how to record (HTTP adapter, JUnit harvest) |
| `dotnet.md` | ASP.NET Core, WebForms/WinForms (decompiled), EF, config transforms | Decompile with ilspycmd when no source; `net_config`; decimal/DateTime/culture traps; Windows-only APIs flagged as UNRESOLVED (cannot run here) |
| `python.md` | Django/Flask/Tryton-style, scripts, bytecode-only | Metaprogramming warning (runtime models, registries); import-graph via tree-sitter plus runtime introspection inside the sandbox; Decimal vs float; doctest and scenario harvest |
| `node.md` | Express/Fastify, React/Vue bundles, minified | Source maps first; `web_*` tools for bundles; async ordering and number semantics (all doubles), JSON key order; harvest from Jest/Mocha |
| `native.md` | C/C++/Go/Rust binaries, shared libs, protocols | Ghidra dossier, `native_match`, protocol framing recorder (stream adapter), integer width/endianness checklist; decompiled output is `trust: decompiled` |
| `ops-deploy.md` | Dockerfile, K8s/OpenShift, Helm, CI, Ansible, Terraform, cron/Autosys, env joins | Join table (port, host, env, retry, cron); `tee` / exit-code masking traps (found in 89); rewrite deploy files for the target, never reuse secrets |
| `db-sql.md` (bonus, 8th) | PL/SQL, T-SQL, stored procedures, migrations | Stored-proc capture protocol, isolation levels, NULL/collation, ordering without ORDER BY |

Playbook rules that matter (from C's lessons): convert leaves first; one unit per loop; write the spec before the code; run semantic-risk scan C3 and add boundary cases for each tag; record unknowns instead of guessing; stop after 3 failed repairs and escalate; keep output small.

### 2.4 Unit state machine (ledger C10)

```
discovered ─► analyzed ─► specified ─► rewritten ─► verified ─► reviewed ─► approved
     │            │           │            │            │           │
     └────────────┴───────────┴── blocked(reason) / waived(reason, by whom) / failed(attempts>N → escalate)
```

Preconditions enforced by `ledger advance` (code, not convention):
- analyzed: graph node exists, inputs read (evidence ids present), risk tags set.
- specified: spec file exists; claim checker passes (all cited ids exist, file:line text exists); unknowns listed (may be empty only if stated).
- rewritten: files exist and build command exits 0 in the target stack.
- verified: a difftest run id is attached; zero DIVERGENT or each divergence classified (`bug-fixed`, `legacy-bug-kept`, `intentional-change` with owner note); coverage numbers and harness kill rate attached.
- reviewed: reviewer id plus a decision; packet hash recorded so a later change invalidates the review.
- approved: second sign-off if risk tag is `money`, `auth` or `data-migration`.

Tables: `unit(id, name, stack_src, stack_dst, state, risk, loc, deps, attempts, owner)`, `claim(id, unit, text, evidence_ids, status[confirmed|partial|refuted|unknown])`, `evidence(id, tool, args_hash, output_hash, masked, partial)`, `run(id, unit, kind[record|replay|mutate], counts, verdict)`, `unknown(id, unit, text, impact, resolved_by)`, `event` (hash-chained). Coverage = units by state, files covered by units, claims confirmed/total, trace cases by provenance, branch coverage of the original where measurable (JaCoCo, coverage.py, dotnet-coverage; est).

### 2.5 Verification harness (C8 + C9, from D)

- Record once on the original (dangerous step, sandboxed: `unshare` user/mount/net/pid/ipc/uts, read-only app tree, tmpfs work dir, rlimits, wall timeout, env scrubbed, strace audit mode). Replay many times against rewrites (safe, fast). Backends `unshare` (here), `bwrap`/`podman` (bank host) behind one interface.
- Adapters: http, cli (slice 1), lib shim and stored-procedure and job (later). Inputs ranked: shipped tests and doctests, access logs/HAR, GOLDEN-style command files, boundary generators from C3 tags, property mutation.
- Normalisation rule set per field (time, ids, floats, order, encoding), every rule counted; a rule firing on over 20% of cases is flagged for review.
- The harness validates itself: mutation testing of known-good rewrites (target kill rate at least 95% of non-equivalent mutants), hand-seeded almost-right rewrites, original-vs-original metamorphic check, sandbox canaries. The kill rate is printed next to every verdict.
- Nothing here touches the model's judgement: the verdict is computed.

### 2.6 OpenShift packaging (C14). **All of this is UNTESTED; no cluster is available here.**

| Concern | Design | Status |
|---|---|---|
| Image | UBI9-based image with Python 3.12, Lite, difftest, JDK 21, Node 22, dotnet SDK 8, Ghidra (optional layer, large) and ilspycmd/CFR/Vineflower; non-root, arbitrary UID (OpenShift assigns one), `HOME` and `LITE_HOME` on writable volumes | Can build a Dockerfile text here; cannot build or run it (no docker daemon). UNTESTED |
| Agent connection | Lite MCP server over stdio when the agent runs in the same pod (sidecar or one container); otherwise MCP over streamable HTTP behind a ClusterIP service with a token | stdio exists; HTTP transport not built (est 100 lines); UNTESTED |
| Work storage | One PVC per engagement: `/work/src` (read-only), `/work/out` (rewrite), `/work/ledger`, `/work/traces`; `LITE_ALLOWED_ROOTS` pinned to these | Design only |
| Sandbox inside a pod | **Biggest unknown.** `unshare -Urmn` needs user namespaces; default restricted SCC blocks them. Options: (a) run the verification Job under a custom SCC that allows user namespaces (cluster admin decision); (b) run the original as its own pod with `NetworkPolicy` deny-all egress, read-only root FS, no service account token, and let difftest talk to it over a pod-local or Job-local network; (c) a VM/Kata runtime class for the recorder | None tested. Pick (b) as default because it uses only standard OpenShift features |
| Network policy | Default deny; the recorder pod: no egress at all; agent pod: egress only to the in-boundary model endpoint and the MCP service | Design only |
| Secrets | No bank secrets in the toolkit pod; model endpoint token as a Secret mounted read-only; masking on; `cache_purge` at engagement end | Design only |
| Model host | In-boundary model endpoint (decision 2); public API only for synthetic or scrubbed material | Policy |
| Ops | Job per verification run; Deployment for the MCP service; Image scan, SBOM; log to stdout, hash-chained ledger on the PVC | UNTESTED |

---

## 3. Build phases

Estimates are in agent-sessions (one session = one focused agent run of several hours of work, est). Every phase ends with a validation run and exit criteria; a phase that misses its exit criteria is repeated or the plan changes (section 4 kill criteria).

### P1. Verification harness slice 1 + ledger skeleton (3-4 sessions)
- Deliver: `difftest` slice 1 per D 3.2 (sandbox unshare backend, http and cli adapters, GOLDEN-file harvest, normalisers for time/id/float/order/encoding, comparator, flake detector, report); ledger skeleton (SQLite schema, hash-chained log, `ledger add-unit|advance|status`, preconditions for `verified` only). About 1,100 + 250 lines.
- Validate: (1) replay the 8 modern2 apps (originals in `/home/user/eval/modern2/build/a1..a8`, rewrites in `run1/K1..K4/python/<app>/main.py`): must reproduce the independent scorer's 128/128 and B1's 124/128 with the 4 known failures; (2) mutation testing: AST mutator on the passing rewrites, kill rate at least 95% of non-equivalent mutants, survivors classified; (3) sandbox canaries (network connect, write outside, fork bomb, huge output, read HOME) all contained; (4) original-vs-original gives 100% equal.
- Exit: all four pass. After P1 something useful exists: any agent-written rewrite of a CLI or HTTP app can be checked against recorded behaviour.

### P2. Per-stack playbooks + conversion-unit planner (3-4 sessions)
- Deliver: C1 additions, C2 (tree-sitter + jdeps wrappers into SQLite graph), C3 risk scanner, C4 planner, C5 claim checker, playbooks (7 files), core MCP profile. About 1,900 lines plus playbooks.
- Validate: on 3 of the modern2 apps (Java, Python, Node) compare planner units against a hand-made unit list (target: at least 80% of units match in boundaries; no unit over the size cap); graph edges checked against `jdeps`/import ground truth (precision and recall at least 90% on a sample of 100 edges); claim checker rejects 10 of 10 deliberately fabricated claims; playbook A/B: one fresh agent with playbooks vs one without on one app, compare ledger completeness and tool calls (small n; only a direction check).
- Exit: planner and graph produce a usable unit list on two languages; claim checker has zero misses on the fabricated set.

### P3. Big-app trial 1: Tryton accounting (5-7 sessions)
- Choice: **Tryton (trytond 8.x core + `account`, `account_invoice`, `party`, `company`, `currency` modules)** from PyPI sdists (about 1 MB each). Why best of D's list that builds here under the constraints: pure Python, SQLite or the local PostgreSQL 16, no heavy infra; every module ships scenario doctests (`.rst`) and unit tests, so a seed corpus exists without hand-built vectors; accounting is bank-relevant; the download is tiny. The GitHub-only candidates (Bank of Anthos, Firefly III, codeload clones) are excluded by the constraint. OFBiz (Apache release zip) is trial 2, Fineract (Apache source release, if the zip is reachable: unverified) trial 3.
- Target stack: the owner's default (decision 3: Java 21 + Spring Boot), because Python-to-Python would hide the hard problems.
- What the agent does: (1) inventory and graph of trytond + selected modules; (2) planner makes about 20-40 units (est) in dependency order: currency, party, then account (fiscal year, periods, journals, moves, taxes), then invoice posting; (3) per unit: spec with evidence, C3 risk tags (Decimal rounding, dates, tax rounding), rewrite in the target, build, run difftest; (4) repair loop of at most 3 attempts; (5) escalate residue to the review queue.
- What the recorder does: runs the original in the sandbox over the shipped scenario doctests and unit tests (harvest), adds boundary cases from risk tags (amounts at rounding boundaries, period edges), and records the JSON-RPC exchanges and resulting DB state (SQLite file per case, state diff).
- Measured: units total/verified/approved; % of recorded behaviours reproduced; DIVERGENT per iteration; mutation kill rate on this app's corpus; branch coverage of the original by recorded cases (coverage.py); spec claim confirmation rate on a hand-checked sample of 50 claims; agent tokens, wall time and cost per KLOC; human review minutes per unit (the owner or a delegate times a sample of 10 units).
- Exit: section 4 criteria for trial 1 (below).

### P4. Scale and gaps found (4-6 sessions)
- Deliver: fixes for what P3 exposed (expect: runtime-generated models, doctest-to-trace conversion, DB state diff, PostgreSQL clone reset, Hypothesis generators), slice 2-3 of difftest (DB diff, coverage, lib shim for Java/.NET), shard/merge tooling (C16), cost telemetry per agent run. About 1,500 lines (est).
- Validate: re-run P3's app after fixes with a fresh agent (not tuned on its own findings: a control, as validation/89 did); run analysis only (no rewrite) on one 1M-line app (OFBiz) and record time, calls, and memory; a parallel run of 4 agents on 4 shards with a merge agent, compare the ledger for conflicts.
- Exit: the fresh re-run reaches at least the P3 verified fraction without new tool changes; analysis on OFBiz completes with bounded outputs and no `partial` that was not reported.

### P5. OpenShift packaging and review gates (3-4 sessions)
- Deliver: C11 gates fully enforced, C12 report generator, image build recipe, manifests, MCP HTTP transport, runbook, NetworkPolicy and SCC notes, `cache_purge` at engagement end. About 900 lines plus manifests.
- Validate: everything possible here: Dockerfile lint, `unshare`-based emulation of read-only root and no-network, manifests validated with `kubeconform`/`oc --dry-run=client` if installable (unverified); the cluster steps are handed to the bank team as a checklist with exact expected results. Gate tests: every illegal ledger transition is refused; modifying a spec after review invalidates the review.
- Exit: runbook executed by someone other than the builder on a real OpenShift namespace (outside this environment). **Until that happens, the OpenShift claim stays "designed, untested".**

### P6. Second and third trials (6-8 sessions total)
- Trial 2: OFBiz accounting + order services slice (Apache release zip; Derby embedded; XML service layer; Java source to the owner's target). Trial 3: Fineract loans/interest slice if the Apache source release is reachable (`dist.apache.org`/`downloads.apache.org`; unverified) with PostgreSQL 16, otherwise a .NET (OrchardCore from NuGet packages plus its source package, if obtainable) or Node app (an npm package that ships source). Include one decompiled-only run: take a Maven Central jar, decompile with Vineflower, convert, verify (tests the `trust: decompiled` path).
- Validate and exit: same criteria as P3, plus at least one trial must hit the cost and review-time targets, otherwise kill criteria apply.

Total: about 24-33 agent-sessions (est); something useful after P1 (3-4); a believable end-to-end claim after P3 (about 14-19 cumulative).

---

## 4. How we measure "works"

### 4.1 Per-trial success criteria (all computed from the ledger and difftest output, not narrated)

| Metric | Definition | Target to count as success |
|---|---|---|
| Behaviours reproduced | recorded cases with verdict EXACT/NORMALISED-EQUAL / all recorded cases, per unit and overall | at least 95% overall; no unit approved below 100% unless divergences are classified |
| Original coverage by cases | branch (or line) coverage of the original under recorded cases | at least 70% of the converted slice (est); the rest listed as unknown |
| Harness kill rate | non-equivalent mutants flagged DIVERGENT | at least 95%; below 90% the verdict is labelled "weak oracle" |
| Unresolved/unknown | cases UNRESOLVED plus open unknowns | listed; under 5% of cases; none on `money` units |
| False spec claims | claims refuted in a 50-claim hand check | at most 2 of 50; 0 with fabricated evidence ids |
| Units verified without human edits | units reaching `verified` with at most 3 repair attempts | at least 60% in trial 1; at least 75% in trial 3 |
| Review minutes per unit | reviewer stopwatch on packets (owner or a delegate, sample of 10) | at most 20 min median for a unit under 500 lines (est); report the distribution |
| Cost per KLOC | model cost (tokens priced) plus compute per 1,000 converted source lines | measure first; trial 1 sets the baseline; trial 3 at least 30% lower. Compare to the in-house human estimate the bank supplies |
| Wall time | sessions and elapsed hours per KLOC | report; no target in trial 1 |
| Leakage | secret-shaped values in specs/ledger/report | 0 (checked with `script_secrets` over all outputs) |
| Sandbox breaches | canary or strace audit hits outside the allowed set | 0 |

A control arm is part of trial 1: the same agent without the harness and ledger (plain session plus playbooks only) on one module, to show what the harness adds. Pre-register this: the harness is worth keeping if it finds at least one real divergence the plain arm shipped, or the plain arm's output contains a defect the harness catches.

### 4.2 Kill criteria (stop or change direction)

1. **Oracle too weak**: on trial 1 the kill rate stays under 85% after two rounds of generator work, or recorded coverage stays under 40%. Change: shift effort to input generation (property-based, log mining) before any more conversion; if still weak on trial 2, stop claiming verification and sell comprehension + ledger only.
2. **No uplift**: the control arm (plain session) reaches the same verified fraction and finds the same divergences at comparable cost on two trials. Change: drop tool-heavy parts, ship playbooks + masking + report only (the "thin" product).
3. **Cost**: cost per KLOC over the bank's human benchmark with no downward trend by trial 3, or review minutes per unit above the minutes an engineer needs to write the unit. Change: narrow scope to analysis and spec generation.
4. **Sandbox**: recording the original cannot be made safe on the bank host (no user namespaces, no isolated runtime class). Change: replay-only mode (traces recorded by the bank's own test environment, the product only verifies).
5. **Scale**: analysis on a 1M-line app loses coverage silently or output budgets blow up and two fix rounds do not help. Change: limit supported size per engagement to what was demonstrated and say so.
6. **Masking**: any secret leak in report/ledger in a trial with planted canaries. Change: block external model hosting outright; in-boundary only.

---

## 5. Decisions needed from the owner (maximum 6)

| # | Decision | Recommended default |
|---|---|---|
| 1 | **Execution policy** for running legacy code | Original runs only inside `difftest record` in the sandbox: no network, read-only app tree, scrubbed env, synthetic data, strace-audited; on OpenShift use a dedicated deny-all pod. Replay-only (traces from the bank's own non-prod environment) as the fallback. Approve this wording as the written policy (D section 2). |
| 2 | **Model hosting** | In-boundary model for anything touching real bank code. Public API only for public/synthetic material (our trials). Masking is best effort and is not a reason to relax this. |
| 3 | **Default target stack** | Java 21 + Spring Boot 3 for services and batch (largest bank talent pool, strongest typing for money logic, matches OpenShift usage). Per-engagement override stays free (the agent writes any target). |
| 4 | **OpenShift constraints** | Ask the platform team now: are user namespaces/custom SCC allowed; allowed base images (UBI9?); can a Job pod run with no egress; is an in-boundary model endpoint available; PVC class. Default plan: sandbox as separate deny-all pod (option b). Until answered, OpenShift stays "designed, untested". |
| 5 | **First trial app** | Tryton accounting slice from PyPI (cheap, ships scenarios, bank-relevant, builds here); then OFBiz; then Fineract. If the owner prefers a core-banking first trial, swap in Fineract only after its Apache source release is confirmed reachable and builds here. |
| 6 | **Does REA stay optional?** | Yes, optional and external: only for dynamic capture (debugger, Frida, live browser) when a behaviour cannot be recorded by the sandbox harness. Not a dependency of the product, no licensing exposure in the core path. Revisit after P4. |

---

## 6. Risks (top 8) and what we still do not know

| # | Risk | Likelihood / impact | Mitigation |
|---|---|---|---|
| R1 | **Oracle weakness**: recorded cases miss behaviour (rare branches, date edges, concurrency); high pass rates give false confidence | High / High | Coverage measured and shown; risk-tag boundary generators; mutation kill rate beside every verdict; wording "no divergence found on N cases", never "equivalent" |
| R2 | **Recording needs the app running**: legacy apps with external dependencies (MQ, mainframe, SSO, vendor DBs) cannot start in the sandbox | High / High | Stubs and fakes per adapter; UNRESOLVED verdict instead of silent skip; replay-only fallback; start with apps that run standalone |
| R3 | **OpenShift sandbox impossible** (no user namespaces, restricted SCC) | Medium / High | Separate deny-all pod (b); Kata runtime class (c); replay-only mode |
| R4 | **Scale**: Lite was tested to about 50 MB binaries and small apps; thousands of files and parallel agents are untested; merge failures across components (run 3) | High / Medium | P4 scale tests; merge agent owns cross-unit constants; ledger as shared state; shard size cap |
| R5 | **No uplift over a plain Claude session** on units small enough to fit in one session (validation/90) | Medium / High | Control arm in trial 1; value claimed only where measured (ledger, oracle, masking, bounded output); kill criterion 2 |
| R6 | **Masking and exfiltration**: best-effort masking, bytecode secret constants leak, all tool output reaches the model host | Medium / High | In-boundary model; strict mask by default for real material; canary-secret tests per trial; `cache_purge`; never relax for the pilot |
| R7 | **Semantic traps the harness cannot see**: Decimal vs float, time zones, locale/collation, unordered result sets, concurrency, floating-point across JVM/CPU | Medium / High | C3 risk catalog, targeted boundary cases, `money` units need two sign-offs; unknowns recorded, not guessed |
| R8 | **Review is the bottleneck** (Google's experience) and the reviewer cannot trust agent specs | High / Medium | Risk-ordered packets with size cap, evidence-linked claims, claim checker, minutes measured in trials; adjust unit size to review capacity |

What we still do not know (stated plainly):
- Whether any of this works on a real bank application: all our evidence is synthetic or public open source, built by the same team, one model, one run per condition.
- Cost: no tokens or wall time were recorded in earlier experiments. The first real cost per KLOC arrives in P3.
- Whether Tryton, OFBiz and Fineract build and run here under JDK 21/Python 3.13 and fit the 8.6 GB disk (D's open items 1-6 are unresolved), and whether Apache source releases (`dist.apache.org`) are reachable, since D only confirmed `downloads.apache.org`.
- Whether the `unshare` read-only mount recipe works for large trees (the single `--bind -o ro` on `/` failed).
- Whether tree-sitter-based graphs give enough precision on dynamic languages (Python metaprogramming, reflection in Java, runtime-generated .NET code).
- Whether decompiled sources are good enough to convert, as opposed to merely to understand; the decompiled-only run in P6 is the first evidence.
- How the bank's real estate is distributed (technologies, counts), what its pilot applications need from a stack other than Java, and whether Windows-only applications (WinForms, COM) will need a Windows VM we do not have.
- OpenShift behaviour of everything in section 2.6.

## 7. What to build first

Start P1 today: `difftest` slice 1 (sandbox + http/cli adapters + GOLDEN harvest + normalisers + comparator + report) and the ledger skeleton, validated on the 8 modern2 apps and by mutation testing. It is the only part of the product that no plain Claude session can replicate, it is independent of every open question above, and it gives the owner a working check within the first phase.

---

## Status (end of overnight POC run)

P1 done with mutation kill rate 79.1% (target 95%, not met). P2 done (planner, 7 playbooks). P3 done as a small trial: split verdict (validation/94). P5 OpenShift: manifests only, untested (validation/96). Hang isolation and multi-report ledger added (validation/97). Not done: P4 (scale), P6 (OFBiz/Fineract, decompiled-only run), second-stack trial, coverage/review-minute/cost measurement.
