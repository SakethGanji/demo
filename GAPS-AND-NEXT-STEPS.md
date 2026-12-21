# What we know, what is missing, decisions, and plan

Status date: 2026-12-20 (revision 2). Subject: a bank-owned, fully understood version of
REA (github.com/morluto/rea, MIT) for modernizing legacy applications.

Evidence base:
- `deep-dive/01..07-*.md`: seven code-reading reports (no code was run).
- `validation/02-managed.md`: REA run on real .NET and Java samples.
- `validation/04-claim-audit.md`: independent re-check of 15 load-bearing claims.
- `validation/01-native.md`, `validation/03-web-js.md` and `deep-dive/08-test-baseline.md`:
  native (Ghidra), web/JS and test-baseline results, now included.

> **Update 2026-12-21:** the head-to-head evaluation is complete. See `VERDICT.md` for the decision (run REA and a small owned tool side by side; do not replace REA) and `validation/` for all evidence. Where this document and `VERDICT.md` differ, `VERDICT.md` is current.

## 0. What the user asked for (revision 2)

- Full control and **full understanding of all the code**. Using REA as a black box is not
  acceptable because the bank cannot see what code exists.
- "Parity" means every feature that really matters for **converting legacy apps**. If all
  293 tools turn out to be useful, keep all 293; otherwise drop the ones that are not.
- Anything is on the table, including a full copy of REA, as long as the team can come to
  understand it.
- Model hosting: undecided. Signed evidence: not needed; understanding what is there is.
- The open decisions were delegated to Claude. They are made in section 3.

## 1. What we know (verified)

| Fact | Source |
|---|---|
| REA is ~905K production lines and ~1.6M lines of tests; **293 MCP tools**, 235 CLI commands, 104 artifact formats | deep-dive 01, audit |
| REA has no analysis engine of its own; it wraps Ghidra, IDA, Hopper, Kuna, GDB, Rizin, Frida | deep-dive 04 |
| REA does **not** decompile .NET to C#; it parses metadata and IL by hand. Java decompilation goes to an external Vineflower you configure | deep-dive 05, validation 02, audit |
| On real samples REA's managed tools were correct but token-heavy (8.4 MB of output for a 308 KB assembly against a 32 KB budget; 32-37 KB per type vs 2.3 KB of C# from ilspycmd) | validation 02 |
| REA's .NET member comparison found exactly the two changed methods but missed a constant-string change and reported where, not what, changed | validation 02 |
| Evidence is content-hashed (tamper-evident); no signatures or timestamps | deep-dive 02, audit |
| **REA makes no model calls.** No model SDK in `package.json`, no model API endpoints in `src/` or `scripts/`. It is an MCP server that any agent can drive | grep, 2026-12-20 |
| No GPL/AGPL is bundled; `openpgp` (LGPL-3.0+) and `frida` (LGPL-2.0 + exception) are avoidable; the Windows addon statically links MinGW/GCC runtimes (GPLv3 + runtime exception) | deep-dive 07, audit |
| Pruning mobile and desktop is mechanical but wide (Android ~386 files plus edits; Apple core is shared by Ghidra/IDA/PE code and cannot be removed whole) | deep-dive 06, audit |
| Roughly 25% of production code is irrelevant to a Windows/Linux/.NET/Java/web bank; ~30% is directly relevant; the rest is plumbing that could be smaller | deep-dive synthesis |
| Layering is clean: REA's own boundary check passes on all 5,867 files; domain imports nothing outward | deep-dive 01, 02 |
| **Test baseline (run on Node 22.23.5, Linux).** build, typecheck, knip, architecture and boundary guards pass; composition+conformance+evaluation 2,028/2,028 pass; domain+services+adapters 40,721 of 40,799 pass (2 failed, 76 skipped; failures look like Node 22 vs the pinned Node 24); Python tests 72 OK; 11 failures in 5 boundary files not fully explained; acceptance (449 files) and full boundary/process-global lanes not completed. Default suites use fakes, so they pass without Ghidra/IDA/Java/Frida; real engines are covered only by ~150 `verify:*` scripts and 24 `real-*` CI workflows (status not checked) | deep-dive 08 |
| **Native (ELF) validation: all 10 questions answered correctly** on 12 binaries (3 C programs x -O0/-O2 x stripped/unstripped), including the rate tiers, penalty, divisor and magic constant on stripped -O2 builds. The answers came from Ghidra's decompiler; REA added no analysis of its own. REA's demonstrated extras: headless interface, limitation metadata (it reported a partial callers list where Ghidra had missed `main`), `search-instructions --scalar` (magic constant to function in one call), cheap in-session calls (5-80 ms after a ~10 s first call). Weaknesses: CLI re-imports the binary every call (11-18 s); very verbose output (102-byte answer in a 7 KB response; 50 KB dossier for an 8-block function); nothing decodes data tables into typed rows. PyGhidra did open/analyze/list/decompile/xrefs in 11 lines and 9 s with identical decompile output. PE not tested (no mingw-w64); the official Ghidra release was blocked by the proxy (403), so Ghidra 12.2 was built from the public tag | validation 01 |
| **The test suite is not a parity oracle for a rewrite.** 4,515 test files / 1.54M lines, all vitest + TypeScript. Only 594 files (13%, ~1,760 cases) spawn the real CLI/MCP process; just 221 files (~590 cases, 2.3% of test lines) do so with little or no import of `src/`. 3,368 files (75%, ~87% of cases) are white-box. Better language-neutral oracles: the 293-tool `mcp-catalog.json` with schemas, 111 golden CLI captures in `tests/fixtures/cli-parity`, and 71 Python tests | deep-dive 08 |
| On web front ends REA was marginal to mixed: grep + prettier + an LLM answered more business-logic questions (endpoints, rules, rate tiers, secrets). REA found 4/5 and 5/7 endpoints (missed template-literal URLs), 1 of 2 secrets, no rules or tiers, no HTTP methods; its secret scan silently skips files over ~256 KB; analysis evidence is 17-40 MB and takes 30 s for a 400 KB bundle. Worked well: Electron/ASAR analysis, OpenAPI inspection, Wakaru-based recovery, HAR decoding | validation 03 |

## 2. What changed in our thinking

1. **The goal is understanding and control, not a rewrite for its own sake.** That makes
   "own a complete copy and understand it" a first-class option, not a fallback.
2. **REA itself becomes the reference implementation.** If we hold a pinned full copy, we
   can compare any module we later replace against REA's output (differential testing).
   That is a stronger parity test than anything we could write from scratch.
3. **The power is in the engines and in a few cross-cutting features,** not in line
   count. On managed code, `ilspycmd`/CFR/Vineflower + `diff` beat REA's own tools on
   answer quality per token. Rewrite or replace only where the evidence says REA is weak.
4. **Keep, because they are worth the code:** evidence with limitations and confidence;
   result budgeting and paging; the small default tool catalog (hot-cold: 5 tools / 9 KB
   vs 517 KB); safe process supervision; read-only default; cross-build comparison (fix its
   "says where, not what" weakness).

## 3. Decisions (made by Claude on the user's delegation; revisit if any is wrong)

| # | Question | Decision | Reason |
|---|---|---|---|
| 1 | Prune, rebuild, or depend on REA as-is? | **Vendor a full pinned copy, understand it, then own it incrementally** ("understand, then strangle"): replace or delete module by module, using the original as the oracle. | Meets the "understand all the code" requirement, delivers a working tool on day 1, and avoids a multi-year big-bang rewrite. |
| 2 | Language | **Keep TypeScript** for the vendored core. New small adapters (PyGhidra wrapper, decompiler wrappers) may be Python or TypeScript, chosen per adapter. | Revises my earlier Python recommendation. That assumed a from-scratch build. With a vendored core, rewriting it in Python would throw away the 1.6M-line test suite and the oracle for no gain. |
| 3 | Scope of targets | **Build a foundation that can cover most bank legacy, and start with everything that is not mainframe** (user, 2026-12-21). Wave 1: Java/JVM and Java EE, .NET (including VB.NET and ASP), native Windows and Unix binaries (C/C++, Delphi, VB6, PowerBuilder), web front ends, database logic (PL/SQL, T-SQL), integration and file formats (MQ, ISO 8583, SWIFT, fixed-width), batch scripts. **Deferred:** COBOL, PL/I, RPG, JCL/CICS/DB2 on z/OS and IBM i, green-screen capture. They can be added later as providers on the same foundation. | Matches the user's scope. The foundation is designed so a new category is a new provider, not a new product. |
| 4 | What "parity" means | Outcome-based: the same questions answered correctly, with evidence, on the same targets. Every one of the 293 tools gets triaged; any that is legitimately useful for conversion stays. Default for mobile, desktop capture, firmware, console ROM, and the env-state simulator: **drop unless a real need appears**. | Matches the user's definition. |
| 5 | Model hosting | **Not a project decision.** REA makes no model calls. Whichever approved agent drives the MCP server handles hosting; the bank's security team approves that separately. | Verified: no model SDK or endpoints in REA. |
| 6 | Signed evidence | **Not needed. Drop it.** Keep content-hash evidence and add per-module documentation of what each tool does. | User requirement. |
| 7 | NOCA / runtime capture | **Out of phase 1.** Revisit after static analysis is solid. | Young (v0.0.1) and a different problem. |
| 8 | Ownership | A small team plus AI agents. Documentation and the comprehension layer (section 4) are what make that sustainable. | Follows from decision 1. |
| 9 | Real targets and inventory | **Two inputs needed from the user:** (a) an inventory of the legacy estate (technology, rough size, business criticality, whether source is available); (b) 3-5 approved, non-production pilot apps, at least one per category in the first priority tier, with someone who knows their behavior. Until then, use open-source and synthetic samples. | Cannot be decided for them. |

## 4. How the team will come to understand all the code (the comprehension layer)

This is the core deliverable of the first phase.

1. **Code map.** Per area (core, domain, process, artifacts, native, managed, JS/web,
   browser, mobile/Apple, desktop, firmware/misc): purpose, entry points, size, key files
   with line references, dependencies in and out. Seven first-draft reports exist in
   `deep-dive/`; they are model-written and only partly verified. Verify and correct them
   as people read the code.
2. **Tool triage table (all 293).** For each tool: what it does, the code that backs it,
   inputs and outputs, test coverage, whether it needs an external binary, and a verdict
   (keep / drop / optional) with the evidence for the verdict. Starting data: the table in
   `deep-dive/01`, Appendix A, plus the validation reports.
3. **Dependency graph and layering rules.** Generate it from imports; keep REA's boundary
   check running.
4. **Guided reading order.** Evidence model, then one tool end to end, then process
   supervision, then each provider. About a week of reading to be productive in the core.
5. **Runnable examples.** One worked analysis per stack with expected output, so a reader
   can see each tool working on a known target.
6. **Glossary and design notes** drawn from REA's own `AGENTS.md`, `docs/development/` and
   the contribution scope.
7. **Understanding checks.** A short list of questions per area that a new owner must be
   able to answer before the area is considered understood.

## 5. What is missing (gaps)

| Gap | Why it matters | How to close it |
|---|---|---|
| Native analysis quality unknown (REA on Ghidra) | Core of any bank use | Native validation (running) |
| Web/JS analysis quality unknown | Many legacy front ends | Web validation (running) |
| Whether REA's tests can verify a replacement (black-box vs white-box split) | Decides the cost of "test it" | Test baseline (running) |
| **Nothing has been run on the bank's real apps** | All samples so far are small, synthetic, unobfuscated | Decision 9 |
| MCP mode with a real agent never tested (only CLI) | Token behavior in practice | Evaluation harness with an agent |
| .NET Framework, obfuscated code, large JARs, big native binaries | Typical legacy reality | Add to the evaluation set |
| Windows PE under Ghidra (REA marks Windows support experimental) | Most bank legacy is Windows | Test PE samples; Windows VM if needed |
| IDA integration | Banks often hold licenses | Only if licenses available |
| COBOL / mainframe / batch / stored procedures | Probably a large share of bank legacy; REA does not cover it | Separate source-based track |
| Runtime observation (Frida, traffic, NOCA) as evidence | The static/runtime cross-check | Later phase |
| Third-party licenses not fully verified (empty submodules; `agentenv-framework`; missing license texts for `clean-git-ref`, `minimisted`, `@napi-rs/lzma`, `frida`) | Legal sign-off | Legal review of `THIRD_PARTY_NOTICES.md` and a fresh scan of whatever we ship |
| Wakaru (JS unbundler) submodule is empty in the clone | JS deobfuscation path may not work | Web validation; fetch the pinned submodule |

## 6. Plan

| Phase | Output | Exit criteria |
|---|---|---|
| 0. Finish validation (in progress) | Native, web and test-baseline reports | Tool-value ranking; share of REA tests reusable as a black-box oracle |
| 1. Vendor and baseline | Full pinned copy of REA in the bank's repo; reproducible build; test suite running; third-party mirrors | Build and tests pass in CI; legal has the notices |
| 2. Comprehension layer (section 4) | Code map, 293-tool triage table, dependency graph, reading guide | Each area has an owner who passes its understanding check |
| 3. Evaluation set | ~10 questions per target with expected answers, scoring script | REA scored as the baseline; plain-tools baseline scored too |
| 4. Cut | Drop areas triaged as not needed (mobile, desktop capture, firmware, console ROM, env-state), using REA's own tests as the regression check | Build and remaining tests green; size reduced; each removal documented |
| 5. Strengthen where REA is weak | Managed-code wrappers (ilspycmd, Vineflower/CFR) with token-budgeted output; a "what changed" diff; PyGhidra spike for native; WAR support and Java string/disassembly gaps | Each replacement beats or matches REA on the evaluation set at lower token cost, and differential tests against the original agree |
| 6. Harden | Sandbox, threat model, dependency pinning and scanning, docs | Security and legal sign-off |
| 7. Wave 1 coverage | One provider per wave-1 category not covered by REA (database logic, integration and file formats, batch scripts, framework-aware Java EE and .NET analysis), built as wrappers on the foundation | Each wave-1 category has a provider or a documented decision to use an existing tool, and an evaluation set |
| 8. Later waves | Mainframe and COBOL/PL/I/RPG, green-screen capture, runtime capture / NOCA, IDA, other categories from the inventory | Separate scoping, using the same foundation |

## 7. What the three running agents will decide

| Agent | Decides |
|---|---|
| Native validation (DONE, `validation/01-native.md`) | Result: Ghidra does the analysis; REA's value is the headless session interface, limitation metadata and in-session speed. PyGhidra reproduces the core operations in ~11 lines. Keep REA's session/limitations layer; the 25K-line TS + 11K-line Java Ghidra integration is a candidate for slimming (installation discovery, exotic architectures) after PE is tested |
| Web/JS validation (DONE, `validation/03-web-js.md`) | Result: the JS semantic analysis does not beat grep + prettier + an LLM on business-logic questions. Keep the Electron graph, source-map/Wakaru plumbing, OpenAPI and HAR tools; treat the ~35K-line semantic engine as a candidate to cut. Wakaru is needed (npm `wakaru@1.14.0` works; `REA_WAKARU_COMMAND` must be set) |
| Test baseline (DONE, `deep-dive/08-test-baseline.md`) | Result: tests pass in a clean environment apart from a handful of unexplained failures, but only ~2-13% are usable against a different implementation. A from-scratch rewrite would lose almost all of the test suite. This strongly favors vendoring (decision 1) and replacing modules one at a time with differential tests against the original |

All three have reported. Results are folded in above. Remaining unknowns: PE under Ghidra, real targets, MCP mode with a real agent, and the unexplained boundary-test failures.

## 8. Size and effort (my estimates, not measurements)

| Path | Production lines to own | Notes |
|---|---|---|
| Vendor a full copy | ~905K | Works immediately; understanding it all is the effort |
| Vendor, then cut (phase 4) | ~650K | Removes areas triaged as not needed |
| Vendor, cut, and strengthen (phases 4-5) | ~600K or less | Managed-code parsers may shrink if wrappers replace them |
| Full from-scratch rebuild | ~200-300K for bank-relevant parity; ~600-900K for all 293 tools | Not recommended: much more work than vendoring, and loses the oracle |

Reading and understanding ~650K lines is a team-months task, not a person-week. The code map,
triage table and reading guide exist to make that tractable.

## 9. Risks

- Taking on ~650K+ lines without enough owners. Mitigation: the comprehension layer and
  cutting early.
- Optimizing for tool count instead of answer quality. Mitigation: the evaluation set.
- Samples easier than real legacy code. Mitigation: decision 9.
- Token cost: REA's default managed output is too large for agents. Mitigation: phase 5.
- Ghidra/JDK environment management on bank machines.
- COBOL/mainframe being a large uncovered area.
- Treating model-written reports as ground truth: the audit confirmed or corrected 15
  claims, not all of them.

## 10. Target landscape: bank legacy coverage map

Written from general knowledge of typical bank estates, not from this bank's data and not
verified by the analysts. Replace the "typical" column with real numbers once the user
supplies the inventory. REA coverage comes from the deep-dive and validation reports.

| Category | Typical bank use | REA coverage | Approach |
|---|---|---|---|
| COBOL with CICS, batch, copybooks, JCL, DB2 (z/OS) | Core banking, payments, ledgers | **None** | Track B. Source usually exists, so the need is comprehension, not decompilation: COBOL/copybook/JCL parsers, call and data-lineage graphs, DB2 table usage, business-rule extraction. Binary-only load modules are a specialist case, scope separately |
| PL/I, RPG and CL (IBM i / AS-400), Natural/Adabas, HLASM | Older core systems, branch and card systems | **None** | Track B, same platform, per-language parsers |
| Java EE (WebSphere, WebLogic, JBoss, EJB, Struts, JSP, Spring) | Online banking back ends, middleware | **Partial.** JAR/class parsing, Vineflower path (validated: works, with gaps) | Track A with decompiler wrappers plus framework-aware analysis: deployment descriptors, JDBC and JMS use, config |
| .NET Framework (WinForms, WCF, ASP.NET, VB.NET), classic ASP/VBScript | Internal tools, branch apps, portals | **Partial.** .NET metadata and IL (validated: correct but token-heavy, no C#) | Track A: wrap ilspycmd, keep REA's compare and evidence layer |
| VB6, Delphi, PowerBuilder, C/C++ thick clients | Teller and back-office apps | **Partial.** PE through Ghidra (ELF validated; PE untested; REA calls Windows support experimental) | Track A: Ghidra plus runtime-specific decompilers; test PE early |
| Unix C/C++, Tuxedo, shell/Perl/Awk batch | Trading, settlement, batch jobs | **Partial.** ELF through Ghidra (validated). Scripts are source | Track A for binaries, Track B for scripts |
| Databases: PL/SQL, T-SQL, Sybase procedures, triggers, schemas | Business logic hidden in the database | **None** | Track B: SQL parsers, dependency and lineage graphs |
| Messaging and integration: MQ, ESB, ETL (Informatica, DataStage, SSIS), fixed-width and EBCDIC files, ISO 8583/20022, SWIFT MT, FIX | Payments and interfaces between systems | **None** (HAR/OpenAPI only) | Track B: layout and protocol decoders, flow maps |
| Web front ends | Portals, internal apps | **Partial.** Validated as marginal; Electron and OpenAPI good | Track A: grep/prettier-class tooling plus REA's Electron, OpenAPI and HAR tools |
| Excel VBA, Access, Crystal/SSRS/Cognos reports | End-user computing, reporting | **None** | Track B or later, depends on inventory |
| 3270/5250 green screens | Mainframe front ends | **None** | Runtime capture track (NOCA-style or terminal emulation), later |

What this implies:
- REA covers roughly four of eleven categories, and only partly. In most banks the largest
  and most critical legacy is probably COBOL/mainframe and database logic, but that is
  an assumption until the inventory says so.
- The reusable part of REA for Track B is the **platform**, not the analyzers: MCP and CLI
  adapters, the evidence and limitation model, session handling, result budgeting and paging,
  process supervision. That is the 60-100K-line core. Vendoring it makes new providers
  cheap to add, which is another reason to vendor and understand it first.
- Source-based comprehension (Track B) has open-source and commercial building blocks to
  evaluate before writing anything: parser generators and grammars for COBOL, PL/I, JCL
  and SQL; GnuCOBOL; commercial mainframe analysis and modernization suites. This list is
  not researched yet. A research spike is the first Track B task.
- Because source often exists for these categories, the key questions change from "what does
  this binary do" to "which program owns this rule, what data does it touch, and what calls
  it", so the evaluation set needs lineage and impact questions, not only decompile questions.

## 11. What 'foundation' means (agreed direction, 2026-12-21)

The foundation is what must exist so that adding a category later is a provider, not a rebuild:

1. **A vendored, pinned, building, tested copy of REA** as the platform and reference
   (decision 1). Core to reuse: MCP/CLI adapters, evidence and limitation model, session
   handling, result budgeting and paging, process supervision.
2. **A documented provider contract:** how a new analyzer registers tools, runs its engine
   under supervision, returns evidence with limitations, and stays within result budgets.
   REA already has a generic pattern for wrapping external command-line tools (objdump,
   Rizin and GDB commands capture stdout and stderr as Evidence); the first spike measures
   how hard it is to add a trivial provider end to end.
3. **A generic external-tool provider:** run any approved CLI analyzer in a sandbox, capture
   output, wrap it as evidence with the tool, version, input hash and limits. This is the
   cheap path to broad coverage (decompilers, SQL and script parsers, protocol decoders).
4. **The evaluation harness** (outcome questions per target, scoring script, REA and
   plain-tool baselines).
5. **The comprehension layer** (section 4) so the team understands what it owns.

Open question for the first spike: how much of REA's contract and schema machinery (21K
lines of contracts, 294 snapshot files) a new provider must go through. If it is heavy, the
foundation needs a simpler registration path.
