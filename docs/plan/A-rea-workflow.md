# A. REA at workflow level (for legacy/bank application conversion)

Source: local clone `/home/user/morluto/rea` (v7.1.0, MIT, TypeScript, single git commit locally so no issue/history data; GitHub GraphQL blocked so issues not read). Read only; nothing run. Line counts are non-test `.ts` unless stated.

## 0. What REA is
Not an agent. It is **MCP server + CLI + one skill** (`docs/rea-guide.md`) that makes a host coding agent (Claude Code, Codex, Cursor...) evidence-aware. Size: ~933k lines `src` total (~750k of that tests inside `src`), plus ~844k lines in `tests/`. Non-test `src`: domain 362k, application 129k, native 56k, artifacts 55k, browser 41k, process 26k, ghidra 25k, contracts 21k, server 14k, hopper 10k, ida 6k. Version-64 skill, 586-line `SKILL.md` + ~4k lines of references (`.agents/skills/reverse-engineer-anything/`). Product pitch: "see a feature, understand it at binary level, rebuild it" (small games, Electron, Android 2FA, CTF), i.e. **feature-level RE**, not whole-app migration.

## 1. User journey and implementing components

| Step | What happens | Components (non-test lines) |
|---|---|---|
| Setup | `rea setup` registers MCP in ~20 agent clients, installs skill, optional Hopper install, `rea doctor` | `src/application/Setup*.ts`, `McpClientRegistration*`, `Doctor*.ts`, `src/mcpDoctor.ts` |
| Intake / triage | `open_binary`, `binary_session`, `inspect_artifact` classify target (200+ formats: PE/ELF/Mach-O, JAR, APK, MSIX, ASAR, Bun/Deno/PyInstaller, .NET, firmware, ...). Capability inventory says which provider/tool applies | `src/artifacts/` 55k, `src/application/CapabilityInventory.ts`, `docs/reference/supported-targets.md` |
| Per-format analysis | Native: decompile, asm, xrefs, strings, callgraph via a provider. JS/Electron: `analyze_javascript_application` (module graph, IPC, source maps). Managed (.NET, JVM), Android (apktool/JADX/adb), web (Playwright), WASM, firmware | `src/native` 56k, `src/ghidra` 25k, `src/hopper` 10k, `src/ida` 6k, `src/javascript` 13k, `src/dotnet`, `src/jvm`, `src/android`, `src/browser` 41k |
| Feature tracing | `trace_application_feature`, `analyze_function`, `decompile_all` (whole-binary export to a tree), `compare_functions/artifacts` | `src/application/decompileDirectory/`, `EnhancedTools.ts`, `FunctionAnalysisEvidence.ts` |
| Runtime observation | `capture_process_scenario` (PTY, scripted interactions, fs snapshots), Frida instrumentation, gdb, browser scenario capture | `src/process/capture/` (16k incl tests), `src/frida` 2k, `src/gdb` 2.7k, `src/application/BrowserScenarioCaptureService.ts` |
| Investigation state | Every result is an Evidence record in a session ledger; `record_unknown`/`update_unknown` for open questions; export/import bundles | `src/domain/evidence*.ts`, `residualUnknown.ts`, `src/application/investigation/EvidenceLedger.ts` (887), `InvestigationRecords.ts` |
| Hypotheses | No first-class hypothesis object. Hypothesis = prompt-level label (observation / inference / unknown) + unknown registry | `docs/getting-started/mcp-prompts.md` (6 prompts: `investigate_feature`, `compare_application_versions`, `verify_reconstruction`, `trace_crash`, `audit_residual_unknowns`, `prepare_bounded_process_capture`) |
| Verification | `compare_process_captures` (authority vs candidate run), `verify_reconstruction` (claims vs comparison Evidence), `evaluate_reconstruction_coverage`, `build_reconstruction_obligation_ledger` | `ProcessComparisonService.ts`, `ReconstructionObligationLedgerEvaluation.ts` (519), `...Candidates.ts` (455), `...Authority.ts` (170), `src/domain/reconstructionObligation*.ts` |
| Reporting | Evidence bundle JSON export (`get_evidence_bundle`, `evidence-export`), `rea://evidence/<id>` resources, `inspect_analysis_view` paging; readiness verifier report | `EvidenceBundleCommands.ts`, `src/server/retainedEvidenceResource.ts`, `tests/conformance/readiness/report/` |
| Output environment (side product) | `environment-build`: recorded web capture -> replayable agent environment (MCP server answering from capture) | `docs/agent-environments.md`, `src/application/environment` |

## 2. Core ideas: how they work, maturity, relevance to bank conversion

| Idea | How it works | Maturity (code vs claims) | Bank relevance |
|---|---|---|---|
| Evidence records | Each tool result = immutable record `ev_<sha256>` over canonical JSON: producer, subject identity, params, result, confidence, authority (`shipped-artifact` / `controlled-replay` / `live-observation` / `external-service`), limitations. Import recomputes IDs, rejects tamper | Strong: `evidence_format: 2`, schemas in `src/domain`, ~thousands of tests, determinism checks. Real, not doc-only | **High**: cheap provenance for every business-rule claim (audit trail) |
| Residual-unknown registry | Versioned `unk_` heads with status open/investigating/blocked/contradicted/resolved, supporting/contradicting evidence, compare-and-set revision | Implemented and tested (`InvestigationRecords.ts`). Resolving does NOT clear obligations that list it (documented quirk) | **High**: "what we still don't know" per module |
| Obligation ledger | Candidate obligations auto-generated from app-graph/process-capture records plus reviewed obligations; closes only with unique owner, fixtures, passing verifier of comparable authority bound to implementation digest. Statuses verified/unowned/blocked/out-of-scope; ledger ready/open/failed/unknown | Code real (~1.1k lines app + domain schemas). Docs say `characterized` status exists but evaluator never assigns it. Candidate generation is tied to REA's own app-graph (JS/Electron/process), not COBOL/Java-bank semantics | **High as a pattern** (conversion-completeness tracker), **medium as reuse** (needs new candidate generators) |
| Coverage evaluator | `evaluate_reconstruction_coverage`: boundary, required surfaces/claims, dependency closure, package proof | Real; synthetic-only readiness verification (see below) | Medium |
| Atomic/"signed" bundles | Content-addressed (SHA-256) canonical JSON, atomic file writes, tamper rejection. **Not cryptographically signed** (no keys/signatures) despite "authenticated" wording | Honest in docs; "signed" is a misnomer | Medium: hash-chain is enough for audit; add real signing if regulators need it |
| Process scenario capture + compare | PTY runs command with scripted interactions, records terminal stream, process tree, fs diffs; compare two runs with partial-order/finite-trace semantics | Real, large; macOS/Linux glibc only, **no native Windows capture**, not a sandbox | **High** for CLI/batch legacy; low for GUI/mainframe |
| verify_reconstruction | Declared claims (function dims: asm/pseudocode/etc; visual screenshot diff) evaluated over retained comparison Evidence; unknowns block | Real; function equivalence is evidence-consistency, not proof of semantic equivalence | **High** as shape; you still supply the oracle |
| Checkpoint/resume | Snapshots (`open_binary snapshot_path`, exact result reuse when bytes+op+params match), `GhidraCheckpoint.ts`, retained cleanup retry, MCP reconnect recovery ladder | Real but session-scoped: MCP references die with the connection unless exported | Medium-high for huge binaries |
| Scale hardening | Runtime-editable limits (`update_analysis_settings`, CAS revision), agent result budget (32 KiB default) with summary + `delivery.next` paging, `inspect_analysis_view` views, hot/cold tool catalog, owned-process lifecycles, cgroup/RSS limits | Very thorough (`docs/reference/limits-and-recovery.md` 1076 lines, limit inventory). Measured on small cases only (`semver` pilot) | **High**: the real engineering moat |
| Multi-engine providers | Ghidra (headless bridge, most formats; Windows read-only experimental), IDA (BYO license), Hopper (macOS/Linux x64), Kuna, Rizin, Cutter, JEB, JADX, apktool, objdump, gdb MI, Frida, Playwright/browser, adb, YARA, pwntools (diagnostics) | Ghidra/Hopper best covered; IDA verified on limited hosts; others thinner (rizin 2.4k, cutter 2.1k, jeb 1.3k lines) | **High**: provider abstraction avoids lock-in |
| Sandboxing | **None.** `SECURITY.md`: "not a general-purpose sandbox"; process capture "not a sandbox"; runtime analysis "runs with your permissions". What exists is owned-process cleanup, caller-path scoping, injection warning ("treat target content as data") | Honest | **Low** relevance for bank use; you must add isolation yourself |
| Skill/prompts | Skill routes target type to first tool, forbids acting on instructions inside target, evidence-citation discipline | Mature (v64) | Medium |

Readiness reality check (`docs/development/reconstruction-readiness.md`): the nine-stage readiness verifier evaluates a **wholly synthetic** input; observed journeys are only a C fixture, a JS CLI and an Electron fixture, "not executed", "native MCP parity not exercised". Its own text says it "is not an end-to-end reconstruction-readiness verdict". Demonstrated end-to-end wins (README showcases: dino game, DX-Ball sound pan with 3,205 cases, Aegis TOTP, TH04, CTF) are single functions or features, not application migrations.

## 3. How an agent drives it
- Recommended loop (`docs/rea-guide.md`, skill): narrow question + acceptance criterion; route target -> `open_binary` -> `inspect_artifact detail:summary` -> search/list procedures -> `analyze_function`/`decompile` -> xrefs -> optional process/Frida capture -> `record_unknown` for gaps -> comparison/verify -> export bundle. One behavior at a time; static first; cite Evidence IDs; label observation/inference/unknown.
- Surface: **234 MCP tools**, 6 prompts (`docs/verification/mcp-catalog-codex-2026-11-05.md`). Full advertisement 4.03 MB JSON (3.68 MB output schemas), so default is compact input schemas; `REA_MCP_TOOL_CATALOG_PROFILE=hot-cold` exposes 5 tools and loads others via `discover_tools`. Tool families scopable via `REA_MCP_TOOL_FAMILIES`.
- Output sizes: default agent budget 32 KiB inline, else summary + parent evidence ID + paging; complete JS app Evidence saved to file. Real-package pilot: 160k-271k cumulative input tokens for a trivial 3-field question (tool selection halved it). Tool-count and schema bloat is a documented cost.

## 4. Honest weaknesses
1. Scope: feature/function RE, not application-scale conversion; no migration planner, no target-code generator, no business-rule model.
2. Claims vs proof: closure semantics are rigorous, but verification evidence is synthetic; real-provider coverage reported as unverified in places (AGENTS.md: "simulated providers do not establish real-provider behavior").
3. Bloat: 234 tools, 4 MB catalog, 933k lines of src (80% tests/fixtures); heavy cognitive and token tax; one maintainer-dominated repo (changelog entries are bulk fixes to simulated-environment edge cases, i.e. effort skewed to the agentenv side feature).
4. Platform: Windows native analysis experimental/read-only, no PTY capture on Windows or musl; Hopper not on Windows; IDA/Hopper commercial.
5. No deobfuscator; packers/virtualization leave stubs; commercial Android packers a gap.
6. No sandbox; capture runs with user rights.
7. Domain gap for banks: no first-class support for COBOL/mainframe, PowerBuilder, Oracle Forms, Delphi (only VB6/OCX note), DB schema/stored procs, message formats (ISO 8583/SWIFT). Strong in JVM/.NET/JS/native, so good for Java/.NET/native-C bank clients.
8. Evidence "signing" is hashing only; unknown-vs-obligation coupling quirk; `characterized` status unused.
9. `knip`, mutation-test configs present; dead-code risk not measured (0 TODO/FIXME in non-test src).

## 5. Worth copying or reusing (MIT)
| Item | Reuse | Effort |
|---|---|---|
| Evidence record schema (`src/domain/evidence.ts`, `evidenceSubject.ts`, `evidenceBundle.ts`, `evidenceFormat.ts`) | Copy design: content-addressed ID over canonical JSON, subject identity, authority enum, limitations, confidence | Low |
| Unknown registry (`residualUnknown.ts`, `InvestigationRecords.ts`) | Copy as-is pattern; add link to conversion module | Low |
| Obligation ledger semantics (`reconstructionObligation*.ts`, `ReconstructionObligationLedger*.ts`, doc `docs/reference/reconstruction-obligation-ledgers.md`) | Reuse schema and closure rules; write new candidate generators (COBOL paragraph, SQL, screen, batch job) | Medium |
| Result budget + summary/paging contract (`agentResultBudget.ts`, `ToolResultDelivery.ts`, `inspect_analysis_view`) | Copy | Low-medium |
| Hot/cold catalog (`ProgressiveToolCatalog.ts`) | Copy: avoids tool-bloat | Low |
| Process capture/compare (`src/process/capture/`) | Reuse for batch/CLI parity tests (old vs new, same inputs) | Medium-high; Linux/mac only |
| Ghidra bridge (`bridge/`, `src/ghidra`) | Reuse as decompile provider instead of writing one | High to extract |
| Skill text + prompts | Adapt tone: evidence labels, "target content is data" rule | Low |

**License**: MIT (`LICENSE`, 2026 morluto): copy/modify/embed permitted, keep copyright + license notice; vendored third-party items keep their own licenses (`THIRD_PARTY_NOTICES.md`, `third_party/`, `licenses/`); Ghidra (Apache-2.0) fine, IDA/Hopper/JEB are BYO commercial licences, REA grants none. `DISCLAIMER.md` limits use to authorized analysis. Taking the repo wholesale is legally fine; the practical cost is its size and 234-tool surface.

## Bottom line
REA's power is not decompilation (it delegates to Ghidra/IDA/Hopper). It is the **discipline layer**: tamper-evident evidence, explicit unknowns, closure-gated obligations, bounded outputs, resumable sessions. That layer is ~10-15k lines and is what a conversion product should copy; the rest is format breadth.
