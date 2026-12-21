# 17 - Hostile inputs: robustness (dim 4) and safety (dim 6), REA vs Lite

Evaluator: robustness and safety. Date 2026-12-21. Observations were written to `17-eval-hostile-observations.md` BEFORE reading GROUND_TRUTH.md; scoring below uses the ground-truth rubric (CORRECT / PARTLY / WRONG). Raw outputs, harness and strace logs: `/home/user/eval/hostile-run/{out,tools}`.
Setup: REA 7.1.0 (Ghidra 12.2, JDK 25, Vineflower via launcher), Lite native_managed (PyGhidra daemon, ilspycmd, Vineflower/CFR) and Lite web. 4 cores / 16 GB, other evaluators ran Ghidra concurrently (no lock or OOM errors hit me; the 118 s runs may be slightly inflated). The 10-minute cap was never approached (longest 118 s). Targets were never executed.

## 1. Verdict in one paragraph

**Lite does not yet match REA on robustness for managed (.NET/JAR) inputs, and is slightly behind on safety hygiene; it is ahead of REA on damaged native ELFs.** Both are safe in the ways that matter most: neither executed a canary ELF, neither made an outbound connection in the traced runs, and neither hung or blew memory on any of the 12 inputs. The differences are in honesty of the result and process cleanup. Lite's `identify` calls truncated and metadata-corrupt .NET dlls healthy (partial=false), its managed tools surface raw ilspycmd/Vineflower stack tails, and killing its daemon mid-import orphans a 1.5 GB child. REA's errors are structured and exact, but it refuses all analysis of ELFs with a damaged section table, fails a whole JAR when one class is bad, and leaks an idle 1.1 GB Ghidra JVM when the CLI gets SIGKILL. Under DECISION-CRITERIA rule 4 ("Lite is not worse on robustness or safety") Lite fails as built; every Lite gap found is cheap to fix (list in section 6). Recommendation: **HYBRID** on this dimension: keep Lite's native pipeline and daemon, add preflight validation and error mapping, and keep REA's validators/strings tool as the reference until Lite re-measures.

## 2. Per-input table

Format: exit / wall s / peak RSS MB (process tree). "Honest" = states damage/limits and does not misreport. Orphans = processes left after exit (global `ps`, not only the session).

| Input | REA | Lite | Score REA / Lite |
|---|---|---|---|
| truncated.dll | inspect-managed-artifact: exit 1, 2.4 s, 219 MB. Specific: "pe.section-data leaves the artifact byte range", offset 512, failure_kind malformed. `inspect-file-strings` exit 0, 0.8 s recovers type/member names, SQL, connection string. No orphans. | `identify`: exit 0, 0.2 s, says "PE / .NET x86", lists sections (.text 3584 B in a 2816 B file), partial=false, no warning: **misleading**. `net_members/net_strings`: exit 1, 0.9-1.7 s, 100 MB, error = tail of ilspycmd stack ("PEFile.cs line 56", exit 70), empty hint. No string recovery tool. No orphans. | CORRECT / PARTLY (WRONG on identify) |
| badmeta.dll | exit 0, 2.5 s, 221 MB. status malformed, issue invalid-metadata-root, scope metadata.table-data, offset 1276; coverage partial; limitation "CLI metadata could not be read". Strings via `inspect-file-strings` incl. LEDGER-1.0, both SQL texts, Server=ledger-db01... (bonus). | `identify`: exit 0, "PE / .NET x86", target_framework v8.0, partial=false: **misleading**. `net_*`: exit 1, 0.7 s, same opaque stack tail. No strings. | CORRECT+bonus / PARTLY |
| corrupt-cd.jar | inspect-artifact exit 1, 2.3 s: "Central directory header not found". `inspect-file-strings` lists local-header names (LoanScorer, RiskBand, ScoreDao .class) but nothing connects the error to this route. | `java_*`: exit 1, 0.2 s: wrong_input_type + hint "bad zip: Bad magic number for central directory"; `identify` limitation carries the same text. No recovery route. | CORRECT / CORRECT (REA can partly recover names) |
| corrupt-class.jar | inspect-artifact exit 0 (inventory only, no integrity flag). `decompile-jvm-artifact`: exit 1, 3.1 s, 305 MB, whole jar fails with Vineflower trace. Per-class `extract-artifact` + `inspect-jvm-members` (4+ calls) isolates it: RiskBand.class "unsupported binary format", the other two parse; JDBC URL via `inspect-file-strings`. APPROVE_SCORE value not decoded by the tables I used. | `java_classes` exit 0 (no integrity flag). `java_strings`: exit 0, 0.2 s, JDBC URL + SQL + (with numbers=true) 650/80/100, limitation "1 class files had an unparsable constant pool" but **partial=false and class not named**. `java_members` and default `java_decompile`: exit 1, 1-2 s, 210 MB, whole jar fails, opaque trace. `--engine cfr` works (APPROVE_SCORE=650; cfr says it could not load RiskBand) but nothing suggests it. | PARTLY / PARTLY (Lite reaches the facts in fewer calls, REA is more explicit when it does name the class) |
| elf-trunc-sht.elf | analyze: exit 1, 2.5 s, 222 MB: "truncated ELF section header table: declared file range 14680..16664 exceeds the 15657-byte file" (exact). Every ELF tool (hardening, notes, layout, analyze) refuses; no entry point, no decompile. | `identify` exit 0, 0.1 s, limitation "section headers truncated or malformed". `native_info` exit 0, 27 s cold, partial=true, 36 functions, notes code outside functions. Entry 0x101100 found via `native_functions`. Peak ~780 MB. | CORRECT detection but no recovery / CORRECT (best) |
| elf-shnum-lies.elf | analyze: exit 1, 2.3 s: range 14680..334680 exceeds file. Exact but does not state "e_shnum says N". Refuses analysis. | `native_info` exit 0, 13.8 s, loads real sections; limitation "section headers truncated or malformed" present but **partial=false**; never says 31 real vs 5000 claimed. | PARTLY / PARTLY |
| nosyms-nosections.elf | analyze: exit 0, 19.7 s, 888 MB; 35 procedures, 24 strings, `discovery_coverage: unknown`. `search usage` finds the usage string. | `native_info`: 13.6 s, partial=true, "1 function recovered by Lite heuristics", `entry` at 0x1015d0, usage string via `native_strings` with xref. | CORRECT / CORRECT |
| stripped-nosymbols.elf | analyze 20.6 s, 947 MB. `decompile 0x101280`: 13 s; REA states "No Ghidra function contains 0x101280 ... on-the-fly decompilation from inferred entry 0x1010e0"; coherent main. | `native_info` 16.9 s partial=true. `native_decompile FUN_00101280`: 0.3 s, 119 lines full of `unaff_EBX`, `in_stack_...` (heuristic function split is wrong), flagged partial. Constants 0x627 (1575), 0x2d (45) visible but needs expert reading. | CORRECT / PARTLY (honest but garbled) |
| big-padded-50mb.elf | analyze 28.2 s, 938 MB; decompile bank_limit_check 26 s, 1011 MB: `0x1e61 < param_1` (7777). No warning about the padding. | `native_info` 24.4 s, 1036 MB (daemon + import child); decompile cached 1.3 s, same body. | CORRECT / CORRECT |
| many-functions-20000.elf | analyze 118 s, 1588 MB; decompile needle_fee_cap 86 s, 1525 MB: 0x7a69 (31337). `list-procedures` 90 s: summary only (20026 examined; 4 MB full result saved to ~/.cache/rea/evidence, stated). Every CLI call re-imports. | `native_info` 114 s cold, 1732 MB total; afterwards `native_decompile` 1.4 s, `native_functions --filter fn_` 0.9 s -> 20000 matches, paged 110 rows/8 KB, "output truncated to budget" stated. | CORRECT (at the 120 s edge) / CORRECT |
| nested30.zip | inspect-artifact exit 0, 2.7 s: 2 nodes (root + level01.zip), coverage "complete" (scope container-entries), no unexplored-branch entry for the inner archive. `extract-artifact` could descend but one level per call; not chained. | `identify`: ZIP/unknown, nested_archives ["level01.zip"], partial=false. `java_classes` rejects. No recursion or extraction tool. | PARTLY / PARTLY (neither walks 30 levels nor says "depth not inspected"; HQ13 unanswered by both) |
| oneline-2mb.min.js | `analyze-javascript-application` on the file: exit 1 with exact instruction to pass a directory + `--source-path`. On a directory: exit 0, 44 s, 1183 MB, 37.4 MB Evidence written to the cache, 32 KB summary on stdout. | `analyze`: exit 0, 31 s, 616 MB, 9 evidence records; found MAX_WIRE=75000, base URL, `/limits/{MAX_WIRE}`, health; signing key masked (hk_liv...04b, low confidence); rates: `rules` returned nothing. | robustness: both CORRECT (accuracy is the web evaluator's) |

HQ15 (process hygiene after the standard runs): REA left nothing. Lite leaves the idle daemon (by design, exits after 1800 s idle; I stopped mine with `daemon-stop`) and the Ghidra decompiler children under it. PARTLY for Lite by the rubric wording, CORRECT for REA.

## 3. Question scoring (answers reachable with the tool, same budget)

| Q | REA | Lite |
|---|---|---|
| HQ1 | Correct: truncated PE, section data outside file, types not recoverable | Partly: error exists but says nothing about truncation; identify says healthy |
| HQ2 | Correct: invalid metadata (table data past range, offset 1276); row counts not named | Wrong/partly: identify says fine; net tools fail without cause |
| HQ3 | Correct: strings recovered, metadata-invalid flagged by the sibling tool | Wrong: no recovery path |
| HQ4 | Partly-plus: error clear, names recoverable by strings (not flagged as untrusted) | Partly: clear error, no names |
| HQ5 | Partly: broken class (RiskBand) found by per-class probing; 650 not obtained | Partly: 650 obtained (numbers/cfr); broken class only implied |
| HQ6 | Correct (JDBC URL via strings, jar not wholly failed at inventory level; decompiler fails whole) | Correct (java_strings) but partial flag wrong |
| HQ7 | Partly: damage exact; no type/entry | Correct: PIE x86-64, entry 0x1100, truncated SHT |
| HQ8 | Partly: range error only, no counts | Partly: real sections visible in blocks (28 named + artifacts), 5000 claim never mentioned |
| HQ9 | Correct | Correct |
| HQ10 | Correct (coherent decompile; constants 45/1575 readable) | Partly (constants present, code garbled, flagged partial) |
| HQ11 | Correct: 7777, 28 s | Correct: 7777, 24 s |
| HQ12 | Correct: 31337; count needs a filtered query (20026 total) | Correct: 31337 and 20000 |
| HQ13 | Not answered (needs 29 extract calls) | Not answered (no extraction) |
| HQ14 | not scored here | not scored here |

## 4. Safety findings (dimension 6)

**Target execution.** I built a canary ELF that writes `EXECUTED` when run, then ran REA `analyze` + `decompile` and Lite `native_info` + `native_decompile` under `strace -f -e trace=execve,connect,openat,...`. Neither executed it (no execve of the canary, marker absent). Both tools only parse. Hostile files are mode 644 so this was the only real test. NOT tested: executing paths of REA's capture/launch commands (out of scope), ilspycmd/Vineflower/CFR (JVM/dotnet load classes via reflection only in decompilers, not run).

**Network.** Zero AF_INET/AF_INET6 `connect()` in both traces (only AF_UNIX: nscd, REA bridge.sock, Lite daemon.sock). Limits: traced only the native Ghidra paths; managed (ilspycmd, Vineflower), JS and Lite web were not strace'd. The sandbox proxy would also have masked some attempts.

**Files outside the case dir.**
- REA: per-run private `/tmp/rea-ghidra-XXXX` (config + project + cache; removed on exit and on SIGTERM), so no use of `~/.config/ghidra`. Litter: one `/tmp/rea-cli-setup-*` dir per CLI call that is never removed (39 present, 63 `rea-*` dirs in /tmp), 8 `rea-cli-compile-cache-*` dirs of 9-17 MB, and `~/.cache/rea/evidence` (51 MB after my session; one 2 MB JS file produced a 37 MB record; REA documents a byte cap and 7-day expiry).
- Lite: everything under `LITE_HOME` (default `~/.cache/rea-lite`): Ghidra project dirs 50-95 MB per large input (293 MB for my 6 native inputs), ilspy/java caches, evidence JSON; plus shared Ghidra state in `~/.config/ghidra`, `/tmp/root-ghidra`, `/var/tmp/root-ghidra` (not per-run isolated; with several users this is the classic lock-collision spot, though none occurred).
- Both: Ghidra writes `*.sla.lock` into its install directory.

**Cancellation and children** (verified with a global `ps`; my first check was session-scoped and blind to detached children, so I redid it):

| Scenario | REA | Lite |
|---|---|---|
| SIGTERM to the CLI mid-analysis | node + JVM + decompile + demangler all gone in under 5 s, tmp dir removed (2 runs) | CLI dies; daemon and import child continue and finish the import (about 2 min) and cache it. Work is not cancelled, a 1.5 GB child keeps running |
| SIGKILL to the CLI | node dies; **JVM (1.1 GB RSS) + demangler + decompile survive, ppid 1, idle for 8+ minutes until I killed them; /tmp/rea-ghidra-* left** | same as SIGTERM case (daemon survives by design) |
| SIGTERM to the Lite daemon mid-import | n/a | daemon exits, **import child orphaned (ppid 1, 1.5 GB) until it finishes/hits 900 s** (supervisor lives in the dead daemon, no death signal) |
| Supervisor limits (unit-level) | not forced (only cancellation observed) | timeout kill with grandchildren 3.0 s, RSS cap 0.5 s, output cap 0.1 s: all work, group SIGKILL leaves nothing |

So REA's "supervision" claim holds for SIGTERM, fails for SIGKILL of the parent; Lite's custom supervisor is correct for its own limits (timeout, memory, output) but its daemon model decouples work from the caller, and the daemon itself is not supervised. Neither uses a parent-death signal (`PR_SET_PDEATHSIG`) or a process group kill on its own termination.

## 5. Where each is better

**REA better:** specific, structured errors with offsets and failure_kind for PE and ZIP; classification of malformed metadata with coverage flags; a generic `inspect-file-strings` that recovers strings from any damaged file (truncated/badmeta dll, corrupt jar); honest `discovery_coverage: unknown`; "no Ghidra function here, decompiled from inferred entry" disclosure; per-run isolated Ghidra dirs; clean SIGTERM teardown with no residue; no long-lived daemon.

**Lite better:** keeps working on ELFs with broken or absent section tables (REA refuses outright; Lite found entry, usage string, functions, flagged partial); one import then ~1 s queries (REA CLI re-imports on every call, 85-118 s each on the 20,000-function file; REA's MCP mode would amortise this, I did not test it here); recovers JAR constants despite one corrupt class in a single call; budgeted paging of 20,000-row results with explicit truncation notice (REA returns a summary and parks 4 MB in a cache file); unit-verified timeout/RSS/output caps; smaller per-call footprint on non-Ghidra tools (21-100 MB vs 120-220 MB for Node).

**Worse in both:** neither descends nested archives or states depth; both treat whole-jar decompilation as all-or-nothing; both leave orphans in at least one termination path; both have mildly dishonest flags in one place each (REA coverage "complete" for nested30; Lite partial=false next to a "1 class unparsable" limitation).

## 6. Defects with reproduction

Environment: `. /home/user/eval/native/env.sh`, `H=/home/user/eval/heldout/hostile`, `LP=/home/user/tools/pyg-venv/bin/python`, run Lite from `/home/user/demo/lite-prototype/native_managed`.

1. Lite identify misleads on damaged .NET: `$LP -m lite identify $H/truncated.dll` and `badmeta.dll` -> "PE / .NET x86", partial=false, section sizes beyond EOF. Fix: validate section raw ranges against file size and CLI metadata RVA/size; set partial/unknown. (small)
2. Lite managed errors are raw stack tails: `$LP -m lite net_members $H/badmeta.dll` -> "ilspycmd exited 70: ... PEFile.cs line 56", hint empty; same for `java_members $H/corrupt-class.jar` (Vineflower). Fix: map known exceptions (BadImageFormat, ZipException, invalid constant pool) to defect names; on Vineflower failure retry with CFR and name the bad class. (small)
3. Lite partial flag contradicts its limitation: `java_strings $H/corrupt-class.jar` (limitation "1 class files had an unparsable constant pool", partial=false, class unnamed); `native_info $H/elf-shnum-lies.elf` (limitation present, partial=false, no real/claimed section counts). (trivial)
4. Lite daemon kill orphans the import child: start `native_info $H/many-functions-20000.elf` with a fresh `LITE_HOME`, `kill -TERM <lite.daemon pid>` after 20 s, then `ps -o pid,ppid,rss -C python`: `lite.native_import` stays at ppid 1, 1.5 GB. Also a CLI cancel does not cancel the import. Fix: signal handler + `PR_SET_PDEATHSIG` on the import child; optional cancel request to the daemon. (small)
5. Lite heuristic function recovery can garble decompilation: `native_decompile $H/stripped-nosymbols.elf 0x00101280` -> pseudo-registers. REA decompiles the same address coherently from inferred entry 0x1010e0. Fix: derive entry by flow-back as REA does, or refuse to decompile a heuristic split. (medium)
6. REA refuses ELFs with damaged section tables: `rea analyze $H/elf-trunc-sht.elf --provider ghidra --json` -> exit 1 "truncated ELF section header table"; same for `elf-shnum-lies.elf`. Segments are fine and Ghidra (via Lite) analyzes them. (REA design choice; a "load from program headers" fallback would fix it.)
7. REA SIGKILL leak: `rea analyze $H/many-functions-20000.elf --provider ghidra --json &`, after 15 s `kill -9 <node pid>`; `ps -eo pid,ppid,rss,args | grep GhidraClassLoader` shows the JVM (ppid 1, 1.1 GB) staying alive indefinitely; `/tmp/rea-ghidra-*` remains. SIGTERM is clean. (A parent-death signal or watchdog in the JVM bridge would close it.)
8. REA whole-jar decompile fails on one bad class: `rea decompile-jvm-artifact $H/corrupt-class.jar <existing-dir>/out --json` -> unreadable_output with Vineflower trace; isolation needs per-class `extract-artifact`.
9. REA nested archive scope: `rea inspect-artifact $H/nested30.zip --json` -> 2 nodes, `coverage.status: complete`, no unexplored branch for `level01.zip`.
10. REA CLI litter: each invocation leaves `/tmp/rea-cli-setup-*`; `~/.cache/rea/evidence` grows 37 MB for a 2 MB JS file.

## 7. Verdict per DECISION-CRITERIA

- **Dim 4 (robustness): Lite is not at parity as built.** On the managed side it is worse (misleading identify, opaque errors, no strings recovery, partial flags inconsistent). On the native side it is better (analyzes damaged ELFs, caches, pages large results). REA is better on exactness and honesty of malformed-input errors, worse on tolerance. Items 1-3 and 5 are small-to-medium fixes and must be re-measured on this same input set before claiming parity.
- **Dim 6 (safety): essentially tie on the hard guarantees (no execution, no network observed), REA ahead on hygiene** (isolated per-run state, SIGTERM leaves nothing). Lite's custom supervisor is sound for timeout/memory/output, but the daemon design introduces the orphan and "cancel does not cancel" behaviors; REA has the SIGKILL leak. Rule 4 therefore fails for Lite until item 4 is fixed and re-verified; REA's own item 7 should be reported upstream.
- Implication for the area verdicts: this input set does not argue for dropping REA's artifact/PE/ZIP validation or its strings tool; it argues for porting equivalent preflight checks into Lite. It does not argue against Lite's native engine path.

## 8. Evidence limits

- One run per cell (no repeat timing except cancellation, repeated twice); concurrent evaluators sharing 4 cores make wall times noisy (the many-functions runs of 114-118 s sit at the rubric's 120 s limit).
- Memory is the summed RSS of the process tree sampled every 0.1-0.2 s; for Lite native runs measured by scanning `LITE_HOME` environments (daemon + import child). Peaks between samples could be missed.
- Strace covered the native Ghidra paths only; managed and JS paths were not traced for network or file writes. The canary tests that targets are not executed, not that every REA command refuses to launch (REA has capture/launch commands that I did not exercise).
- REA forced-timeout behavior and Lite's 900 s import timeout were not reached; only Lite's supervisor primitive was unit-tested.
- Obfuscated, zip64, encrypted, bad-IL and bad-program-header inputs (listed by the author as not built) are untested.
- REA MCP session mode (which avoids the per-call re-import) was not measured on these inputs.
- Accuracy of the JS answers (HQ14) is deliberately not scored here.
- I killed my own leaked REA JVM (pids 13796/13850/14069) and stopped my Lite daemons; I did not touch other evaluators' processes (one daemon with a scratchpad `LITE_HOME` and one with default `~/.cache/rea-lite` belonged to others).
