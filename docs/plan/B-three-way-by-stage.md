# B. Three-way comparison by conversion stage: REA, Lite, plain Claude Code session

Date 2026-12-30. Analyst read: lite/README.md, docs/POWER-EVALUATION.md, FINAL-VERDICT.md, REA-ANALYSIS.md, KNOWN-LIMITS.md, validation/90, 89, 87, 82, 80 (skim), lite/lite/tools.py (registry, 79 tools). No code run, no new measurements. Nothing here uses secrets.

Definitions. **REA** = the ~905K-line TypeScript analysis MCP server (bank-relevant core about 330K). **Lite** = our ~14-17K-line toolkit, 79 tools, one MCP server. **Claude** = a Claude Code agent with shell, code access and raw decompilers (ilspycmd, Vineflower, CFR, Ghidra headless, javap, objdump), no wrapper. This is arm B2 of validation/90 (B1 = shell only).

Tags: **[M]** measured in this repo, **[R]** reasoned (no measurement). "REA never run end to end on a conversion task" (POWER-EVALUATION sec 5): every REA rating for S2-S7 on conversion is [R] or from tool-level difftests only.

## 0. Key facts that shape every rating

1. The only head-to-head of Lite vs plain Claude (validation/90, 8 small apps, 87 facts, 128 vectors) is a near tie: facts strict Lite 92.0%, B2 94.3%, B1 94.3%; vectors 128 / 127 / 124; false claims 0 in all; Lite used about 210 tool calls vs about 68 (B2) and about 60 (B1). Lite's only clear edge: secret masking (0 secret-shaped values in specs vs 7 B2 / 3 B1). [M, n=1 run per arm, apps of 150-400 lines, same team built the corpus]
2. Lite vs REA is measured only at tool level on synthetic/public corpora (validation/60-73) plus held-out Q&A (tie: 45 vs 45 of 48 secondary). Lite ahead on config/SQL/scripts/installers/PE/ELF facts, masking, output size; REA ahead on behavioural verification, evidence ledger, disassembly, certificates, platform/latency. [M]
3. Nobody has been tested on a real bank application, on more than ~10 apps, or on more than ~1,000 source lines per app. Scale (S7) is unmeasured for all three.
4. Lite's own conversion runs (validation/50, 52, 80, 82, 87, 89) score recall 92-94% and golden vectors 100% by value, with golden tests built by hand and agents' own tests checking only their own reading. Verification was never automated. [M]

## 1. Source-available vs compiled-only scenarios

The owner expects to usually have code access plus decompiling. The stages behave very differently:

| Scenario | S1 inventory | S2 understand | S3 specify | S4 rewrite | S5 verify | What the toolkit contributes |
|---|---|---|---|---|---|---|
| **A. Source + build/deploy files available** (most likely) | `find`, `cloc`, build files, dependency manifests; trivially done by Claude | Code reading. An LLM with grep reads 150-400-line apps perfectly (B1 94.3% facts with only `unzip`/`javap`) [M]. Joins across config/deploy/cron are the hard part (ops layer 12 facts: all three conditions found 8 of 8 planted conflicts, but by hand-joining) [M] | Same as Claude; evidence = file:line, cheaper and more exact than from decompiled output | Same | Run the real legacy build as the oracle: golden master capture is possible *from source and a running instance*, not only from artifacts | Little for S1-S4 on source. Lite's config/SQL/script/deploy parsers add structure and honest `partial` flags; masking protects secrets in config. Decompilers are not needed. |
| **B. Compiled artifacts only** (no source) | `identify`, `archive_list`, `pe_info`/`elf_info`/`net_metadata`, `strings_scan` (Lite), REA equivalents, or `file`/`readelf`/`unzip` (Claude) | Decompile (Ghidra/ILSpy/Vineflower/CFR) then read; decompile quality is the same engine in all three. Lite and REA bound output; Claude must page by itself [R] | Needs evidence-to-address citations; Lite has `native_dossier`, `native_trace`; REA has evidence ledger | Same as A | Only way to get an oracle is to run the artifact (sandbox) | Lite/REA save discovery effort on odd formats (MSI/NSIS entries: Lite 1,253/1,253, REA 0/1,368 [M]); no tool improves decompiler accuracy. Stripped Go/Rust/C++: all three weak (Go 123 of 126 heuristic functions wrong [M]) |
| **C. Mixed (source for some components, artifacts for 3rd-party, config and deploy for all)** (realistic) | Reconcile manifest against deployed artifacts: the "which version is really running" join | Spec facts that live only in deploy layer (ports, cron, env overrides) | Spec must cite both source and deployed values | | | The join (code vs config vs deploy) is where all three fell short (Lite `deploy_graph` found 3 of 21 ops claims; rest by hand [M]) |

Consequence: with source, S1-S4 is mostly an LLM reading problem and a bare Claude session is at parity with the best toolkit on the evidence we have. The remaining differentiators are S5 (verification), S6 (govern) and S7 (scale), plus secrets handling.

## 2. Stage-by-stage comparison

Ratings: STRONG / ADEQUATE / WEAK / NONE. "On source" = scenario A; "compiled" = scenario B.

### S1. Discover and inventory

| | What it does today (evidence) | Rating | Basis |
|---|---|---|---|
| **REA** | Artifact inventory/release exposure/cluster tools (REA `artifacts` 28.5K lines; `inspect_desktop_application`, `cluster_artifacts`, `compare_artifacts`); Ghidra-based native facts; PE/ELF/Mach-O/APK parsers. No config/SQL/script/scheduler structure (structure recall 0; strings only). 153 of 293 tools are irrelevant to a bank. | compiled: STRONG for PE/ELF/binaries, ADEQUATE for archives (depth-0 .963 vs Lite .997; MSI/NSIS entries 0 [M]); on source: ADEQUATE (not designed for source trees) | [M] tool-level (validation/60, 63, 65) |
| **Lite** | `identify`, `bundle_map` (inventory + cross-refs + "which tool next" recommendations per file type), `archive_list` (recursive, depth/size/ratio guards, paged), `pe_info`, `elf_info`, `net_metadata`, `net_assembly`, `java_classes`, `msi_dump`, `strings_scan`, `diec`, `capa`; deployment layer readers. Linux x86-64 only. Unsupported listed: COBOL, PL/I, JCL, Python/VBScript/Ruby/PHP scripts listed `unsupported`; Inno/InstallShield not decoded. | compiled: STRONG for PE/ELF/.NET/Java/MSI/NSIS/SFX (measured at or above REA); on source: ADEQUATE (outline per file type, no language-level dependency graph or LOC/size inventory) | [M] strings .999 vs .984; entries 1,253/1,253; inventory recommendations only exercised on synthetic bundles |
| **Claude** | `find`/`cloc`/`file`/`unzip`/`7z`/`readelf`/`ldd`/package manifests; installs tools on the fly. Cost: each exotic format is a discovery session (MSI, NSIS). On 8 apps, all facts about structure/entry points/config found (config 100%, deploy 100%). | on source: STRONG (trivial); compiled: ADEQUATE (flexible but ad hoc; silent truncation risk with unbounded listings) | [M] for small apps (validation/90); [R] for large archives (no test with tens of thousands of entries) |

### S2. Understand (comprehension, call graphs, data flows, business rules, config/deploy joins)

| | What it does today | Rating | Basis |
|---|---|---|---|
| **REA** | Same Ghidra decompile/xrefs/callgraph as Lite; large JS semantic layer (99K lines, mostly unvalidated), analysis views (49.9K lines), managed .NET/Java. Weak at config/SQL/scripts/deploy (none). Fact recall on rules: not measured end to end. | compiled: STRONG on native/.NET/Java (same engines); on source: ADEQUATE; config/deploy joins: NONE | [M] held-out Q&A tie with Lite on native/.NET/Java (validation/32, 54); [R] elsewhere |
| **Lite** | Native: decompile (any address), xrefs, `native_callgraph` (depth<=5), `native_dossier`, `native_trace` (p-code value flow), `native_match/diff`. Managed: decompile/members/diff for .NET/Java. Structure: `config_read` (XML/YAML/TOML/INI/properties/env), `sql_outline/deps/rules`, `script_outline`, `sched_jobs`, `java_descriptors`, `archive_resources`, `deploy_graph`/Docker/Helm/HCL/CI readers; `py_disasm`, `go_pack`, `rust_pack`, `web_*` (14). Rule recall 100% (38/38) on fresh apps; facts 92.0% strict, 94.8% half-credit. Weak: stripped Go/Rust/C++, minified JS endpoints (about 0), PL/SQL procedural (regex-level), cross-component constants and precedence conflicts (run 3: 13 of 20 traps flagged, 6 partial, 1 missed), `deploy_graph` joins (3 of 21 ops claims), PHP/phar (no tool, own parser). | compiled: ADEQUATE-to-STRONG (rule/config/deploy 100% on fresh set; weak on stripped/obfuscated); on source: ADEQUATE (adds structure, no language-level call graph or data flow on source) | [M] validation/89, 87, 82, 80 |
| **Claude** | Reads code natively; with ilspycmd/CFR/Ghidra headless reached 94.3% strict facts (B2), rule 97%, schema 100%, ops 12/12; with only `javap`/python it wrote a 250-line IL reader and hand-traced objdump (B1 94.3%). Found the `| tee` retry trap that Lite missed. Used about a third of Lite's calls. No bounded output or masking. | on source: STRONG; compiled small apps: STRONG; compiled large binaries: WEAK-to-ADEQUATE (context overflow, no paging discipline) | [M] validation/90 (small apps); [R] for large ones |

### S3. Specify (verifiable specs with evidence)

| | What it does today | Rating | Basis |
|---|---|---|---|
| **REA** | Evidence ledger, unknown registry, signed/atomic bundles, "obligation/coverage" and reconstruction-verification objects (17K lines, 10 tools): the ability to tie a claim to evidence and to track what is still unknown. | STRONG by design (ledger); unmeasured | [R] (docs/parity-matrix-final.tsv; Lite team never ran REA's ledger end to end) |
| **Lite** | Per-call evidence record with id; 8 KB budget; `partial`/`partial_reasons` on every truncation; agents cite `<evidence id>#<finding_id>`; `native_changes` ledger of writes to the Ghidra project; masking fingerprints. Measured: 0 contradicted claims in 30 sampled (run 3), 0 of 31 (89); 70/71 and 84/84 cited ids exist. No ledger of claims, no unknowns registry, no signed export. | ADEQUATE (good evidence per call, no spec-level ledger or claim verifier) | [M] validation/80, 89 |
| **Claude** | Writes specs with file/function/offset citations on request. Hallucination in sample: 0 false of 34 (B2), 0 of 36 (B1), 1-2 imprecise/garbled. Citations point at commands/files, not stored evidence; not replayable. Reproduced secret-shaped values into specs (7 / 3). | ADEQUATE for content, WEAK for auditability | [M] validation/90 sec 3, 7 |

### S4. Rewrite (generate new code in the target stack)

| | What it does today | Rating | Basis |
|---|---|---|---|
| **REA** | Analysis server; the model writes the code. Reconstruction/"write simulation" objects exist but no demonstrated conversion. | ADEQUATE (agent-driven) [R]; no conversion measured | [R] |
| **Lite** | Analysis server; agent writes the code. Python 3 targets only tested. Mock A 163/163 vectors, mock B 178/178 by value (148 raw), fresh apps 128/128; 4 modern 67/68. | ADEQUATE (as good as the agent; not a product feature) | [M] validation/50, 52, 80, 89 |
| **Claude** | Same agent capability; 127/128 (B2), 124/128 (B1; one real bug `withheld=0` vs `0.00` found only by the golden harness). Target language not restricted. | ADEQUATE; defect rate depends on oracle availability | [M] validation/90 |

All three are equal on S4. The differences are in what the rewrite is checked against (S5).

### S5. Verify behavioural equivalence

| | What it does today | Rating | Basis |
|---|---|---|---|
| **REA** | `capture_process_scenario`, `compare_process_captures`, `verify_reconstruction`, pcap inspection, gdb/Frida/Rizin debug; ~37K lines relevant. Designed to run legacy vs rewrite and compare. Not run on our corpora. | STRONG by design, unproven in our hands | [R]; docs/FINAL-VERDICT: "REA ahead on behavioural verification" |
| **Lite** | NONE. No process capture, no differential harness, no `verify_reconstruction`. Golden vectors were captured from real built apps by the test authors and replayed by an independent scorer script. Lite never executes targets (by contract). | NONE (the one product-defining gap; KNOWN-LIMITS #10) | [M] (absence) + validation/50-89 |
| **Claude** | Can run legacy builds and write differential tests itself (REA-ANALYSIS sec 4); agents in our experiments did not run targets (rule: do not execute), so unmeasured. Edge-case differential (131 extra inputs) found each condition wrong somewhere the others were right (JPY divide, exit code 134 vs 1, prototype names). | ADEQUATE capability, WEAK practice (ad hoc, unrepeatable) | [R]; edge-case probes [M] |

Note: with source available the oracle is the running legacy system; this is where the differential harness pays most (scenario A and C).

### S6. Govern (audit trail, coverage tracking, masking, review gates, reproducibility)

| | What it does today | Rating | Basis |
|---|---|---|---|
| **REA** | Evidence ledger, bundles, unknowns, revision-conflict handling, signed bundles (by design). No secret masking: raw strings expose 184 of 193 secret spans. No prompt-injection defence in our testing. Coverage/progress tracking across thousands of files: not seen (registry, not a project tracker) [R]. | evidence: STRONG [R]; masking: NONE [M]; coverage/progress: WEAK [R] | validation/72, 79 |
| **Lite** | Evidence ids, `partial` flags, masking (standard leaks 32/193 spans, strict 1/193 in-sample; optimistic), `LITE_ALLOWED_ROOTS`, 0700 cache, `cache_purge`, `untrusted_content` label, `script_secrets` (44/50, 0 leaked). Prompt-injection red team 0/16 triggered (n=3). Missing: audit log, signed evidence, claim-to-evidence verifier, per-file progress/coverage, review gates, reproducibility pins (no Python lockfile, no CI), real-data safety ("NO" per FINAL-VERDICT). Pilot GO only on non-production, in-boundary model. | masking/security: ADEQUATE (best of three, not a guarantee); evidence: ADEQUATE; audit/coverage/gates: NONE | [M] validation/72-79, 74; KNOWN-LIMITS #1-3, 13, 18 |
| **Claude** | No masking (all secrets pass raw into context and into specs). No audit trail beyond session transcript; run-to-run command choices differ. Review gates are whatever the operator builds (PRs, CLAUDE.md, permission modes, hooks). | WEAK (masking NONE) | [M] validation/90 sec 7; [R] reproducibility |

### S7. Scale (context, millions of lines, parallel agents, cost)

| | What it does today | Rating | Basis |
|---|---|---|---|
| **REA** | Bounded output by contract? Measured p90 2.2 MB per call (Lite 10 KB). Faster median (0.07 s vs 0.29 s), fewer large-binary timeouts (4 vs 8 at 300 s). No parallel agent orchestration, no sharding support known. | ADEQUATE on speed, WEAK on output discipline | [M] validation/63; [R] for orchestration |
| **Lite** | 8 KB budgeted, paged output (median 6.8 KB); resumable `native_decompile_all`; killable Ghidra worker, caches per SHA-256. But about 26 calls per 300-line app (210 for 8 apps): tool-call cost scales with surface, not size. Ghidra timeouts on >50 MB binaries (2 hit 600 s cap). Multi-agent: 3-4 agents split by component; the one cross-component merge step failed to own traps (run 3: 13 of 16 flagged). Concurrent MCP use unverified (reveal flag race). Largest app tested: hundreds of lines. | WEAK-to-ADEQUATE per call, UNTESTED at scale | [M] validation/63, 80, 90; KNOWN-LIMITS #4 |
| **Claude** | Subagents and background workflows are a native Claude Code feature; context limits managed by the operator (grep, targeted reads, sub-agent per module). Raw decompiler output is unbounded unless the agent redirects to files. Cost: about 8.5 commands per app (B2) vs 26 Lite calls. Token cost: not recorded (owner to add). | ADEQUATE for source reading at scale [R]; compiled large binaries WEAK [R] | [R]; effort counts [M] |

Summary heat map (rating; [M] if measured head-to-head, else [R]):

| Stage | REA | Lite | Claude (B2) |
|---|---|---|---|
| S1 Inventory | STRONG compiled / ADEQUATE source [M tool-level] | STRONG compiled / ADEQUATE source [M] | STRONG source / ADEQUATE compiled [M small] |
| S2 Understand | STRONG native+managed, NONE config/deploy [M/R] | ADEQUATE-STRONG [M] | STRONG small apps [M], WEAK-ADEQUATE large [R] |
| S3 Specify | STRONG ledger [R] | ADEQUATE [M] | ADEQUATE content, WEAK audit [M] |
| S4 Rewrite | ADEQUATE [R] | ADEQUATE [M] | ADEQUATE [M] |
| S5 Verify | STRONG by design [R] | NONE [M] | ADEQUATE capability, WEAK practice [R] |
| S6 Govern | STRONG evidence, NONE masking [R/M] | ADEQUATE masking, NONE audit/coverage [M] | WEAK [M/R] |
| S7 Scale | ADEQUATE speed, WEAK output discipline [M] | WEAK-ADEQUATE, untested [M] | ADEQUATE source, WEAK large binary [R] |

Where Lite adds measurable value over a bare Claude session: masking (S6), bounded output and honest partial flags (S7/S2, [R] for benefit at scale), formats a bare session must rebuild (MSI/NSIS/phar not tool-covered). Where it did not: recall, vectors, hallucination rate on small clean apps (validation/90).

## 3. Gaps and best way to close each

Effort in lines of new Lite-side code (incl. tests) unless "0 = use Claude". Risk: L/M/H. "Reuse" = existing open-source tool; "adopt REA" = call REA as optional external tool.

| # | Stage | Gap | Best closure | Effort (lines) | Risk | Basis for estimate |
|---|---|---|---|---|---|---|
| G1 | S5 | No behavioural verification (biggest gap) | **Build thin differential harness in Lite** (sandboxed run of legacy + rewrite on the same inputs, capture exit code/stdout/files, typed diff with tolerances, claim verifier). Reuse existing: ApprovalTests/characterization-test pattern, `mitmproxy`/GoReplay or `Diffy`-style traffic replay for HTTP, `diff -r`, Testcontainers/Docker for sandbox. Adopt REA capture only as optional external until built. | 1,500-2,500 (POWER-EVALUATION costing); a minimal golden-master recorder + comparer around existing tools: 600-1,000 [R] | M: sandboxing legacy code safely; needs seeded-delta validation (10 pairs, 20 deltas) | [R]; POWER-EVALUATION sec 5 plan step 1 |
| G2 | S6 | No audit ledger, no claim-to-evidence verifier, no signed bundles | **Build minimal in Lite**: hash-chained JSONL of evidence ids, claim list with evidence references, verifier that checks every cited id exists and, for file/line claims, that the text exists; export/import; unknowns list. Skip REA's revision machinery. | 400-1,200 | L | [R]; POWER-EVALUATION sec 3a rank 2 |
| G3 | S6/S7 | No coverage/progress tracking across thousands of files; no review gates | **Build in Lite or use git + SQLite**: manifest of all files (from `bundle_map`/`archive_list`), per-file status (read/specced/rewritten/verified), per-module owner, % coverage report; gates via PRs/CODEOWNERS (reuse git). | 300-600 for manifest + status + report | L | [R] |
| G4 | S7 | Scale untested; many-call cost; cross-component merge failed (run 3 traps) | **Use Claude**: shard by module, sub-agent per shard, a dedicated merge/join agent that owns cross-component constants; Lite supplies a `cross_component_constants` tool. Test on one real 50K+ line app. | 0 for sharding; 300-500 for the consumer/constant join (run 3 top defect) | M: unmeasured; Ghidra timeouts on big binaries | [R]; validation/80 |
| G5 | S2/S1 | On source: no language-level call graph / data flow / dependency graph | **Reuse**: tree-sitter / ctags / scip-java / jdeps / Roslyn / Semgrep / CodeQL; expose through the existing wrapper framework (`wrapfw.py`, 14 wrappers exist) | 100-200 lines per wrapper, typically 3-4 wrappers: 400-800 | L-M | [R]; wrapper cost from wrapfw precedent (POWER-EVALUATION cost of wrappers 100-250) |
| G6 | S2 | Deploy/config joins done by hand (`deploy_graph` found 3 of 21) | **Build in Lite**: generic key-join across code constants, config, env, deploy (port, host, cron, retry). Alternatively **use Claude** with the readers (all three conditions found 8/8 planted conflicts that way) | 300-600 build; or 0 | M: easy to over-fit (tuned `deploy_graph` result did not transfer, 19/19 to 3) | [M] validation/89, 90 |
| G7 | S6 | Secret masking best-effort; model host sees all output; no real-data safety | **Keep Lite masking as product; deploy with in-boundary model**; add per-engagement host with no shell/network (validation/74). Do not oversell. | 0 new code to adopt policy; masking fixes ongoing (each slice found 8-13 new classes) | H for real data | [M] validation/72, 79 |
| G8 | S1/S2 | Inno Setup/InstallShield not decoded; COBOL/mainframe out of scope; Python/VBScript/PHP/PL-SQL ASTs | **Reuse**: `innoextract`, `unshield` wrappers (150-400 each); COBOL: separate track (existing parsers, not in Lite); scripts: build selectively or let Claude read source | 300-700 for installers; 800-2,000 for script ASTs | L / M | [R]; POWER-EVALUATION 3b |
| G9 | S2 | Disassembly, certificate chain, artifact diff, pcap | **Build as wrappers**: Ghidra listing (100-250), osslsigncode (60-400), `diff -r` + hashes (100-300), tshark (100-200) | 450-1,100 | L | POWER-EVALUATION 3a ranks 3,4,6,7 |
| G10 | S3 | Hallucination/false-join control in specs | **Use Claude** with checklist plus the G2 verifier; run-to-run noise means one agent per fact family plus a second-pass checker | 0 beyond G2 | L | [M] 0 false claims in 100 sampled; 4 of 32 wrong sub-claims in 82 |
| G11 | S5/S2 | Dynamic characterization (debugger, Frida) | **Adopt REA** externally in a sandbox (or Claude with gdb/strace); do not build | 0 | M | [R] POWER-EVALUATION rank 8 |
| G12 | all | Tool surface cost: Lite 90 tools, about 26 calls/app vs Claude about 8; REA-ANALYSIS: interface size can raise tokens up to ~60% | **Refactor to thin per-stack playbooks and checklists**; keep masking, bounded output and the verification harness as the product (FINAL-VERDICT "Implication") | 0 net (replace, not add); about 300-600 lines of playbook text | L | [M] validation/90 |

Closure by owner's three options:
- **Use Claude**: S1-S4 on source (G4 sharding, G10 second-pass).
- **Reuse existing tools**: call graphs and indexing on source (G5), installers (G8), pcap/certs/diff (G9), traffic replay and characterization testing (G1).
- **Build in Lite**: G1 harness, G2 ledger/verifier, G3 coverage tracker, G6 joins.
- **Adopt REA part**: dynamic capture (G11), optional capture/compare until G1 exists.

## 4. Recommended order (effort sum about 3,000-5,500 lines of new Lite code, reasoned)

1. **G1 differential harness** (scenario A and C, source available means we can build and run the legacy system as the oracle).
2. **G2 + G3** (ledger/verifier + coverage tracker) so thousands of files are trackable and claims auditable.
3. **G5 source indexers** (tree-sitter/CodeQL wrappers) since the owner expects source access.
4. **G12** collapse the 90-tool surface to stage playbooks.
5. **G4** scale test on one 50K+ line real or public application end to end.
6. G8/G9 wrappers only where the first real estate demands them.

## 5. What this analysis cannot say

- No tokens or wall-clock were recorded for any arm; cost claims are about tool calls only.
- REA was never run on a conversion task; every REA S2-S7 rating beyond tool-level difftests is reasoned.
- All three arms were tested on small, clean, synthetic apps built by our own team, one run each, one model. Differences of 1-2 facts are noise (validation/90 sec 1).
- No scenario with thousands of files, millions of lines, parallel agents or a real bank application has been run for any of the three, so S6 coverage tracking and S7 are rated from design, not data.
