# Lite: final verdict

Date 2026-12-29. Evidence: validation/50-81, docs/EVIDENCE-SUMMARY.md, KNOWN-LIMITS.md, SECURITY-DESIGN.md, SIZE-AUDIT.md, POWER-EVALUATION.md. Nothing here is a certification. All evidence is synthetic or public open-source material; no real bank application was tested.

## In one paragraph

Lite is a working, owned toolkit (79 tools, about 13.9K lines of Python and Node) that agents use to analyze delivered legacy applications. On two synthetic bank systems, fresh agents using only Lite recovered about 92-93% of planted facts and produced Python rewrites that pass all golden vectors by value. It ties REA on a fresh held-out question set and beats it on several measured families. It is **not** "just as powerful as REA" in general: REA is ahead on behavioural verification, evidence ledger, disassembly and certificates, and scale. It is good enough for a **controlled pilot on approved non-production applications**. It is **not** safe on real customer data, because secret masking is best effort and every tool output reaches the model host.

## What was measured

| Question | Result | Report |
|---|---|---|
| Gate 0 (held-out set 3, 48 questions) | Secondary: Lite 45, REA 45. Tool-only: Lite 26.5, REA 9. Both answered all 5 unanswerables correctly. | 54 |
| Conversion mock A | Golden vectors 163/163 (re-checked), recall 92.6% | 77 |
| Conversion mock B, run 2 | Recall 93.0%. Vectors 148/178 raw, 178/178 by value. 172 fully verified; 6 PL/SQL settle vectors only partly checkable. | 52, 77 |
| Conversion mock B, run 3 (final code) | Recall 92.1% (92 found, 13 partial, 2 missing, 0 wrong of 107). Vectors 148/178 raw, 178/178 by value, same 6 caveat. 0 contradicted claims in 30 sampled; 70 of 71 cited evidence ids exist. Traps: 13 flagged, 6 partial, 1 missed, none silently resolved. No hard-rule breach found. 107 Lite calls (run 2: about 132). | 80 |
| Side-by-side with REA (6 slices, about 700 files) | Parsers and string/PE/.NET/installer families at or above REA on those corpora; real bugs found and fixed (silent caps, Latin-1, XML double decode, TOML/YAML, masking) | 60-73 |
| Prompt injection (16 artifacts, 10 channels, 3 victim agents) | 0 canaries triggered. Real gap found (Perl scalar password) and closed by `script_secrets`. Shows exposure, not safety (n=3, one model). | 74 |
| Masking, final code | Standard mode leaked 2 spans (slice 5) and 32 (slice 6) of 90 / 193; strict mode 0 and 1. `script_secrets` found 44 of 50 script secrets, 0 leaked. Ordinary strings masked: 0.35% (standard). Ordinary config values masked: 14.0% standard, 20.5% strict. Optimistic: policy was designed with knowledge of these files. | 76, 78, 79 |
| Regression suite, final code | 29 suites pass, 0 fail, 1 skipped (`dnfile` not installed). | this report |

Run 3 changed little against run 2 because most of the difference is noise between agent runs. The drop in trap handling (13 flagged against 16) came from nobody owning a cross-component merge, not from a tool defect.

## Is 13.9K lines as powerful as 905K? (validation/81, POWER-EVALUATION.md)

No, not in general. For static comprehension of legacy artifacts, parity or better is measured on synthetic and public corpora. Elsewhere REA is ahead.

- REA has 904,940 production lines; 153 of its 293 tools (52%) are irrelevant to a bank (Apple, Android, firmware, games). The bank-relevant core is about **330K lines** (range 250-420K). Your expectation of "a few hundred thousand" matches that core, not a replacement's size. Lite is about 4% of that core (2.9% by bytes).
- Of the 148 REA tools not dropped as irrelevant: 72 have a Lite equivalent, 1 is partly covered, 67 are not built. 32 of the 35 high-relevance tools are covered.
- Both tools lack Inno Setup/InstallShield decoding, symbolic execution and obfuscation handling.
- Line count is not like for like. Most of REA is breadth we dropped on purpose, but Lite is also narrower, and the "ahead" measurements are on corpora built by the same team.

Biggest REA-ahead gaps for banks: (1) behavioural verification (process capture and compare, reconstruction verification); (2) evidence ledger and signed bundles; (3) disassembly and the Authenticode chain, plus Windows host and scale.

**Costed plan** (3,750-6,800 lines, taking Lite to about 17-21K): thin differential harness (1,500-2,500), Inno/InstallShield wrappers, disassembly/certificate/diff/pcap wrappers, minimal evidence ledger, Windows host and scale hardening, live web capture only if needed. Each step validated with the same difftest method. Use REA as an optional external tool for debugger, Frida and live browser capture.

## Recommendation by scenario

**(a) Pilot on approved non-production apps, inside the bank boundary, model hosted inside the boundary: GO, with conditions.**
- `LITE_ALLOWED_ROOTS` set; `mask_policy=strict` for anything sensitive; `cache_purge` at engagement end; one `LITE_HOME` per engagement on an access-controlled disk.
- Agent host with no shell, network or email during analysis; read-only access to the artifacts and one work directory (validation/74).
- Linux analysis host. Human review of every spec and every rewrite. Golden tests built by hand: Lite has no verification tool yet.
- Treat results as about 90% recall, not complete.

**(b) External (public cloud) model hosting: NOT RECOMMENDED** unless the output channel is reviewed. Masking leaks on fresh files (standard mode 32 of 193 spans on slice 6) and is not a guarantee.

**(c) Production use on real customer data: NO.** No masking guarantee, no injection guarantee, no real bank app tested, no audit log, no signed evidence.

## What I need from you

1. Estate inventory: technologies and rough counts (COBOL/mainframe, Java EE, .NET, native, Oracle/T-SQL, scripts, installers). Mainframe is out of scope today.
2. Two or three pilot applications approved for analysis, with delivered artifacts only.
3. Analysis host OS (Lite supports Linux only) and where the model runs.
4. Conversion target language (runs assumed Python 3).
5. Whether to fund the costed plan above, and whether REA stays as an optional external tool.

## Top Lite defects from run 3 (validation/80)

Autosys job tool drops most attributes; web tools return vendor noise and miss app constants; bean/threshold precedence conflicts undetected; stripped-binary native decompile fragmented; `config_read` mislabels keys as timeout; no cross-component constant/consumer tool; script outlines lack control flow.


## Modern stacks (validation/82, 83-87)

Eight modern apps plus two public ones (Spring Boot, ASP.NET Core 8, Node/React, Python FastAPI as bytecode, Go and Rust stripped binaries, a Java event consumer, and a full deployment layer: Docker, Kubernetes/OpenShift, Helm, CI, Ansible, Terraform). 121 planted facts, 122 golden vectors captured from the real built apps.

| | First pass (Lite after round 12) | After the gap-closing build (about +3,400 lines) |
|---|---|---|
| Fact recall (strict / with partial) | 87.6 / 93.8% (all 10 apps) | 87.9 / 93.9% on the five weak apps (flat; first pass 94.7%) |
| Golden vectors, by value | 115 of 118 replayable | 67 of 68 on the five weak apps (same total as before) |
| Python bytecode | NOT COVERED | PARTIAL (`py_disasm`; branch logic still needed manual `dis`) |
| Go stripped | PARTIAL | COVERED, borderline and heavy on calls |
| Rust stripped | PARTIAL | PARTIAL (inlined closures still read from disassembly) |
| Node/React minified | PARTIAL | PARTIAL |
| Deployment files | PARTIAL | COVERED for the files; PARTIAL for joins against artifacts |
| Facts needing non-Lite sources | 29 of 66 | about 5 outright plus 5 partly |
| Deploy inconsistencies | 37 of 40 real | 38 of 42 real or valid; 39.5 of 43 planted found |

Covered from the start: Spring/JVM, .NET, event consumer with Avro. Caveats: the new tools were tuned on this corpus, so the gain may not hold on fresh apps; hallucination rate rose from 6.5% to 12.5% in the sample (4 of 32); `deploy_graph` still masks secret and key names by default; `py_disasm` has no control-flow view; Lite is now about 17K lines.


## Fresh apps, never tuned on (validation/89)

Eight new apps in different stacks (servlet WAR, .NET worker and ledger tool, Fastify/Vue, Flask/celery as Python 3.12 bytecode, Kotlin with a custom DSL, stripped C daemon with a binary protocol and shared library, PHP phar, and an ops layer). 87 planted facts, about 150 golden vectors captured from the real artifacts. Four fresh agents, Lite only, final code, independent scorer.

| Measure | Result |
|---|---|
| Fact recall | 80 correct, 5 partial, 2 missing of 87: 92.0% strict, 94.8% with half credit. Rule, config, deploy and flow facts 100%; misses are a source comment a minified bundle cannot carry and a shell `| tee` that masks step failures. |
| Golden vectors | 128 of 128 replayed pass, raw and by value. 7 shell vectors of the ops layer cannot be replayed; 2 vectors were scored on exit code only. |
| Ops layer | 21 claims, 21 real, 12 valid extras beyond the 8 planted deploy facts (all found); 1 trap missed. `deploy_graph` alone found only 3 conflicts (1 planted); the rest came from hand-joining reader outputs. |
| False claims | 0 of 31 sampled; all 84 cited evidence ids exist. |
| Non-Lite sources | 9 facts wholly manual (all PHP), plus 6 partly manual. |
| Verdicts | COVERED: servlet/JVM, .NET, Kotlin (CFR as workaround), native C daemon (effort-heavy). PARTIAL: Node/Vue/Fastify, Flask 3.12 bytecode (works only under python3.12), ops layer. NOT COVERED: PHP/phar. |

Read with care: the corpus is simpler than the first modern one (sources 150-400 lines, no Quarkus/Laravel/real gRPC, phar source recoverable by design), and the tuned `deploy_graph` result did not transfer (19 of 19 became 3 conflicts). So "no drop" reflects an easier corpus as much as robustness. New finding: `py_disasm` and `strings_scan` can leak bare secret constants from bytecode, and `web_unpack` output can hold a token; masking still needs work on those paths.


## Control experiment: Lite vs plain Claude agents (validation/90)

Same 8 fresh apps, same brief, interface and answer key. Lite agents (Lite only), B2 (shell plus raw decompilers: ilspycmd, Vineflower, CFR, Ghidra headless, no Lite), B1 (shell, `javap`, Python stdlib, no decompilers).

| | Lite | B2 raw engines | B1 shell only |
|---|---|---|---|
| Facts strict (of 87) | 80 = 92.0% | 82 = 94.3% | 82 = 94.3% |
| Facts with half credit | 94.8% | 96.6% | 96.0% |
| Golden vectors (128 replayable) | 128 | 127 | 124 |
| False claims in sample | 0 of 31 | 0 of 34 | 0 of 36 |
| Ops layer: real / false claims | 21 / 0 | 21 / 0 | 33 / 0 |
| Planted deploy conflicts found | 8 of 8 | 8 of 8 | 8 of 8 |
| `tee` retry trap | missed | found | missed |
| Commands or Lite calls (agent-reported) | about 210 | about 68 | about 60 |
| Secret-shaped values left in specs | 0 | 7 | 3 |

Reading: on these small, clean apps the plain agents matched or beat Lite on recall, vectors and ops findings with about a third of the calls. Lite's one clear advantage is secret masking, which no baseline has. Lite was right on two Node edge cases where both baselines were wrong; the baselines were right on a .NET crash exit code (134) where Lite returned 1. B1's four vector failures came from one real bug in its own rewrite (`withheld=0` instead of `0.00`).

Limits: tiny apps, one run per condition, one model, agents wrote their own tests, corpus built by the same team, Lite agents had to learn a 90-tool surface, wall time about 5 minutes in every condition, no token data, no large-application test. This does not show Lite is useless on a 500K-line system, where bounded output and paging matter more, but it shows the claim "Lite beats a bare Claude session" is not supported by our own evidence on small apps.

Implication: most of Lite's value is masking, bounded output, honest partial flags and guardrails, not the decompilers or the parsers. The next version should be thin per-stack playbooks and checklists, with masking and a verification harness as the product.

## Honest caveats

- **Synthetic evidence.** Mocks, held-out sets and corpora are synthetic or public open source.
- **Size.** About 13.9K lines against the original 9,000-line target (+41% Python, more with Node). Not "lite" by the original number, but about 4% of REA's bank-relevant core.
- **Masking is not a guarantee.** Each difftest slice found new leak forms; round-11/12 fixes were measured on files used to design them. Treat all tool output and `LITE_HOME` as sensitive as the artifacts.
- **Tests mostly agent-written.** Builders, test authors, scorers and adjudicators were separate agents of the same project; no outside party has reviewed Lite.
- **Test runner defect.** `tests/run_all.py` dies when it reaches `supervision_matrix`, apparently because that suite signals processes the runner depends on. Both halves pass when run separately (supervision 27/27 standalone; all other suites by name). The runner still needs a proper fix.
- **Agents' own tests** in the conversion runs check their code against their own reading of the artifacts, not against the originals; golden vectors are the independent check.
- **Not built / deferred:** `verify_reconstruction`, process capture/compare, Windows host, Inno file-list decode, license legal review (Vineflower, CFR, Wakaru, capa-rules; bashlex GPLv3 unused), Ghidra zip checksum comparison.

---

## Product build status (POC level): verification harness, planner, trial 1

Built since the plan (docs/PRODUCT-PLAN.md): `difftest` (sandboxed differential verifier: unshare user/mount/net/pid namespaces, http/cli/bytes/jsonl_cmd adapters, normalisers, flake detection, reports that say "N of M recorded behaviours reproduced", never "equivalent"), `ledger` (unit state machine, hash-chained log, claim-to-evidence, unknowns, several reports per unit), `unit_planner` (8 languages, cycles kept, size cap, risk tags), per-stack playbooks (`lite/playbooks/`), an OpenShift packaging POC (`deploy/openshift/`, **untested**: no container runtime here; MCP is stdio only).

Measured (validation/91, 94, 95, 97):
- Harness replay of the 8 modern2 apps: Lite-run rewrites 128/128, plain-shell baseline 124/128 (the 4 known failures), raw-engines baseline 128/128; verdicts identical across two runs.
- **Mutation kill rate: 79.1% (720/910), target was 95%. NOT MET.** 146 survivors unproven; 34 argued equivalent (adjusted 82.2%). The harness can still pass some wrong rewrites. Generated cases also showed rewrites that scored 128/128 diverge from the originals on error paths in four apps.
- **Trial 1 (Tryton 8.2 accounting slice, 2,725 lines, Java 21 rewrite, 2,409 hidden cases):** treatment (harness+ledger) 98.96% (25 divergent, all on out-of-interface inputs such as NaN/Infinity, Unicode digits, float-typed fields); plain-session control 98.17% (44 divergent). Both 100% on the 1,570 core cases and on the 241 recorded cases. Control needed about 20 commands, treatment about 45. 0 of 25 sampled spec claims false per arm.
- **Verdict rule: split.** PASS on reproduction, verified fraction, false claims, leakage, sandbox. FAIL on "no open unknowns on money units" (4, all real). Not measured: coverage, review minutes, cost per KLOC. The "no uplift" kill criterion nearly applies: on valid inputs the plain session matched the harness arm. The harness's uplift here was error naming (one repair), flagged unknowns that proved real, and an auditable record.

Honest reading: on a small pure-function slice with source available, a plain session with good playbooks is nearly as good. The harness proves its worth as an audit and safety layer and where behaviour is stateful, I/O-heavy or undocumented, which this trial did not test. Unproven: big apps, stateful code, decompiled-only input, OpenShift, real bank code. Limits: one run per arm, same model, same-team hidden set.
