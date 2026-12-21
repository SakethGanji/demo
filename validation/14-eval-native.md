# 14 - NATIVE held-out evaluation: REA vs Lite (scored)

Evaluator: independent NATIVE evaluator, 2026-12-21. Rubric and verdict rules: `DECISION-CRITERIA.md`. Targets/questions: NATIVE section of `heldout-eval-set.md` (44 questions, x86-64 ELF, 4 programs, 18 binaries). Answers were written to `14-eval-native-answers.md` BEFORE `GROUND_TRUTH.md` was opened (blinded protocol followed; `src/` and `data/gen.py` never opened). Hostile inputs: skipped (other evaluator). No git run, no `/home/user/morluto/*` original modified, no target executed (run-questions answered by static recovery + re-implementing the recovered logic; Python emulators, not the binaries).

## 0. Headline
- **Correctness: REA 44/44, Lite 44/44** by the ground-truth scoring notes (both with 3 caveats: A3 needs the -O0 control build; B5 and D4 contain minor imprecision, same on both sides). The tie is structural: both toolsets hand back the identical Ghidra 12.2 decompiler text (byte-identical on feesched/ebcdic/batchsm/accts O2_stripped mains), so differences are in recovery, table reading, naming and cost.
- **Cost (primary path as actually run, 4 programs, 44 questions):** REA 34 calls / ~484 KB (~120k tokens) / ~240 s measured (~115-130 s in one persistent session); Lite 33 calls / ~88 KB (~22k tokens) / ~97 s. Per correct answer: REA 0.77 calls, 11.0 KB; Lite 0.75 calls, 2.0 KB (**5.5x fewer bytes**).
- **Lite gaps found (both cheap to fix):** (1) cannot decompile code that is not a Ghidra function and not one of its "recovered" functions (`not_in_function` on 4 of 6 C++ virtual-method stubs; worked around by decoding raw machine code bytes by hand); (2) silently ambiguous C++ names (`monthlyFee` x3, no class namespace, `Premium::monthlyFee` not found); (3) default `LITE_HOME=~/.cache/rea-lite` fails on this host (`ghidra_import_failed`, Ghidra rejects the project path).
- **REA gaps found:** stripped -O2 `main` is not in `list_procedures` (operator must follow `entry` -> `__libc_start_main(&LAB_...)` -> decompile by address: +1 call and an inference step per program); `read_bytes` hex only; 6-function `batch_decompile` returned a summary view only; every fresh session re-analyses (12-19 s, 50-110 s for static binaries); 7.4 KB envelope for a 100-byte answer.
- **VERDICT: HYBRID** (details in section 7): Lite for the day-to-day query loop, REA kept for arbitrary-address decompile, C++ qualified names, batch/bulk decompile, byte/instruction search, function matching and the non-Ghidra providers, until Lite's two "needed" gaps are fixed and re-measured.

## 1. Method and conditions
- REA: `rea-eval-native` (rea 7.1.0), MCP session mode (my stdio client), Ghidra 12.2 (self-built 12.2_DEV), JDK 25. Lite: `lite-prototype/native_managed`, PyGhidra 3.2.0 daemon, own `LITE_HOME` under the scratchpad (default home path failed, see section 6).
- Primary build per program = `*_O2_stripped`; controls: `feesched_O0`, `accts_O0`; also `feesched_O2_static`, `accts_O2_static`, `ebcdic_O0_stripped` (spot checks), and the O0/O2/O2_stripped trio of feesched for the multi-binary test.
- Budget rule (<= 6 calls per question per toolset): calls are shared across the questions of a program (a decompile answers many questions); per-question cold-start path costs below are derived from the measured call log. Where a question needed more than 6 calls it is flagged.
- Concurrency: three other evaluators ran Ghidra/Lite at the same time; no memory/lock errors occurred; times are pessimistic. One harness artifact: my MCP client's default 60 s request timeout cut the first analysis-bound call on `accts_O2_static` (REA kept going; the second call returned after 53 s; total analysis ~110 s). Not an REA fault.

## 2. Per-question results

Columns: score (C = correct, P = partly, W = wrong), then cold-start path cost "calls / KB / s" (s = wall seconds for that path in one session, dominated by the 12-19 s first analysis for REA and the 11-17 s first import for Lite; later calls are 10-400 ms). Costs are path estimates from the measured log (see answers file); `*` = needed the -O0 control build; `+op` = operator/emulator step beyond the tools (same on both sides).

| Q | Truth (short) | REA answer / score | REA calls/KB/s | Lite answer / score | Lite calls/KB/s |
|---|---|---|---|---|---|
| A1 | tiers 1295/695/0 @100000/500000 | same / C | 4 / 49 / 22 | same / C | 2 / 9 / 17 |
| A2 | 8 free, 45/txn, cap 1575 | same / C | 4 / 49 / 22 | same / C | 2 / 9 / 17 |
| A3 | total clamp 4000 (dead at -O2) | 4000 via O0 control; O2_stripped alone says "no ceiling" / C* | 6 / 58 / 40 | same / C* | 4 / 16 / 33 |
| A4 | Jan1, Jul4, Nov11, Dec25, no shift | same + weekends / C | 4 / 49 / 22 | same (O0 table decoded in 1 typed call) / C | 2 / 9 / 17 |
| A5 | 3 bdays, `add_bdays` | 3 bdays; `add_bdays` (O0), "inlined in O2" / C* | 6-7 / 58 / 40 | same / C* | 5 / 17 / 33 |
| A6 | last business day of month | C | 4 / 49 / 22 | C | 2 / 9 / 17 |
| A7 | 2024-02-29, 2024-03-01, 695/180/1175 | C (+op) | 4 / 49 / 22 | C (+op) | 2 / 9 / 17 |
| A8 | cutoff 2023-12-28, total 2285 | C (+op) | 4 / 49 / 22 | C (+op) | 2 / 9 / 17 |
| A9 | 2570 | C | 4 / 49 / 22 | C | 2 / 9 / 17 |
| A10 | 64 usage, 65 "bad date" | C | 4 / 49 / 22 | C | 2 / 9 / 17 |
| A11 | leap rule + Sakamoto table | C (table via hex, 2 extra calls) | 6 / 63 / 35 | C (typed table read) | 5 / 19 / 18 |
| B1 | 34 B; 8/16/5 packed/2/3 | C | 4 / 67 / 20 | C | 3 / 12 / 17 |
| B2 | EBCDIC, F0-F9 digits | C | 4 / 67 / 20 | C | 3 / 12 / 17 |
| B3 | C,F +; D -; else rc4; digit>9 rc3 | C | 4 / 67 / 20 | C | 3 / 12 / 17 |
| B4 | DP WD FE IN | C | 4 / 67 / 20 | C | 3 / 12 / 17 |
| B5 | WD, FE debits | C (minor: I said DP/IN use abs; truth keeps sign nibble) | 4 / 67 / 20 | C (same minor) | 3 / 12 / 17 |
| B6 | abs > 9999999 | C | 4 / 67 / 20 | C | 3 / 12 / 17 |
| B7 | 64 66 3 4 5 6 0 | C | 4 / 67 / 20 | C | 3 / 12 / 17 |
| B8 | `records=5 net=212155.74 high=1` | C (+op) | 4 / 67 / 20 | C (+op) | 3 / 12 / 17 |
| B9 | rec 2 NAKAMURA HIRO 99999.99 IN 220 | C (+op) | 4 / 67 / 20 | C (+op) | 3 / 12 / 17 |
| B10 | exit 3, 2 records printed | C (+op) | 4 / 67 / 20 | C (+op) | 3 / 12 / 17 |
| B11 | exit 5 | C (+op) | 4 / 67 / 20 | C (+op) | 3 / 12 / 17 |
| B12 | exit 3 (0xAB), trap vs 4 | C (3, explained) (+op) | 4 / 67 / 20 | C (+op) | 3 / 12 / 17 |
| C1 | H/D/T formats | C | 4 / 65 / 19 | C | 2 / 7 / 16 |
| C2 | 3 states | C | 4 / 65 / 19 | C | 2 / 7 / 16 |
| C3 | seed 0x5A17, x33 ^ b, 16-bit, D lines only | C | 4 / 65 / 19 | C | 2 / 7 / 16 |
| C4 | sum of amounts | C | 4 / 65 / 19 | C | 2 / 7 / 16 |
| C5 | 11 codes | C (all 11 + 64/66) | 4 / 65 / 19 | C | 2 / 7 / 16 |
| C6 | count, hash, checksum | C | 4 / 65 / 19 | C | 2 / 7 / 16 |
| C7 | `OK count=3 hash=20150 ck=5162` | C (+op; emulator reproduced ck embedded in the file) | 4 / 65 / 19 | C (+op) | 2 / 7 / 16 |
| C8 | 15, order-dependent checksum | C | 4 / 65 / 19 | C | 2 / 7 / 16 |
| C9 | 12 files | 12/12 -> C (+op) | 4 / 65 / 19 | 12/12 -> C (+op) | 2 / 7 / 16 |
| C10 | D in S_START returns 12 first | C | 4 / 65 / 19 | C | 2 / 7 / 16 |
| C11 | no; rc 10 "missing trailer" | C | 4 / 65 / 19 | C | 2 / 7 / 16 |
| D1 | Account <- Checking, Savings; Premium <- Checking | C (typeinfo chain read from hex) | 6 / 110 / 25 | C | 4 / 16 / 17 |
| D2 | 800 if <150000, 5 bps | C | 7 / 120 / 25 | C (rate via hex decode of `mov eax,5`) | 6 / 14 / 17 |
| D3 | 0 fee; 125/275 bps | C | 7 / 120 / 25 | C | 6 / 14 / 17 |
| D4 | Checking/2+1100; 310 bps; PRM | C (values; formula relation not stated) | 7 / 120 / 25 | C (310 via hex decode) | 6 / 14 / 17 |
| D5 | bal*bps*days/(10000*365) | C | 4 / 79 / 23 | C | 2 / 8 / 17 |
| D6 | C/S/P, "bad kind" 65, usage 64 | C | 4 / 79 / 23 | C | 2 / 8 / 17 |
| D7 | 3 lines + totals 1900/28030 | C (+op) | 11 / 150 / 40 | C (+op, 4 hex reads) | 9 / 25 / 19 |
| D8 | 1500 and 84 | C (+op) | 9 / 130 / 30 | C (+op) | 7 / 20 / 18 |
| D9 | 11 chars (strncpy 11 into 12) | C | 4 / 79 / 23 | C | 2 / 8 / 17 |
| D10 | RTTI strings + vtables, Premium <- Checking | C | 6 / 110 / 25 | C | 4 / 16 / 17 |

Budget overruns (> 6 calls): REA A5 (7), D2-D4 (7), D7 (11), D8 (9); Lite D7 (9), D8 (7). All others within budget. (REA D could be 1-2 calls shorter by skipping `list_procedures`/`list_strings`; Lite D7/D8 are long because 4 of 6 virtual methods need raw-byte decoding.)

### Totals
| | REA | Lite |
|---|---|---|
| Correct / partly / wrong (final answers) | 44 / 0 / 0 | 44 / 0 / 0 |
| O2_stripped alone, no control build | 42 C, 1 P (A5 function name), 1 W (A3 "no ceiling") | identical |
| Total tool calls, primary path as run (A 6 + B 5 + C 5 + D 15 / A 5 + B 3 + C 2 + D 14) | 31 (+3 control) = 34 | 24 (+9 control) = 33 |
| Bytes returned | ~427 KB (+58 control) = ~484 KB | ~71 KB (+17 control) = ~88 KB |
| Wall seconds measured | ~200 (+39) = ~240 (separate sessions each re-analysed); ~115-130 in one session | ~80 (+17) = ~97 (includes 5 cold imports 15-27 s; 68 s static) |
| Calls / KB / s per correct answer | 0.77 / 11.0 / 5.4 (2.8 persistent) | 0.75 / 2.0 / 2.2 |
| Est. tokens (4 B/token) | ~120k | ~22k |

## 3. Per-variant breakdown
| Variant | Probed | REA | Lite | Notes |
|---|---|---|---|---|
| -O2 stripped (primary, 4 programs) | all 44 | 42 C / 1 P / 1 W without control; 44 C with | same | O2 inlines everything into main; names gone (A5 function name, A3 4000 not visible at -O2: compiler proved the clamp dead, max total 3170) |
| -O0 unstripped (control, feesched, accts) | A1-A6, A11, D names | C; names + `Class::method` | C; names but class namespace dropped; `monthlyFee` ambiguity silent | A3 (4000) and A5 (`add_bdays`) only answerable from here; Lite typed-reads the `HOL` table in one call |
| -O0 stripped (ebcdic_O0_stripped spot check) | main location only | `entry` -> `FUN_00101415` direct (main IS a Ghidra function) | `native_functions` lists it (1247 B), no recovery needed | -O0 stripped avoids the missing-main problem; only -O2 stripped triggers it |
| static (feesched_O2_static, accts_O2_static) | main decompile / vtable symbols | C: `main` decompile, vtables named `PTR__Premium_004b7ee0`; first call 47 s / ~110 s | C: `main` found by name; import 67-69 s | glibc symbols present (unstripped); stripped-static not built (no truth for it) |
| C++ vtables (accts, O2_stripped) | D1-D10 | all C; decompiles vtable slots that are not Ghidra functions, with explicit boundary caveat | all C but 4 of 6 slot methods undecompilable (needed hand-decoded bytes) | tiny `mov eax,imm; ret` stubs; a non-trivial unrecovered virtual method would not be recoverable that way |
| Not run | ebcdic/batchsm O0, O2 unstripped, O0 stripped; accts_O2_static full answers; PE; Mach-O | | | stated honestly: coverage is sampled, not full cross-product |

## 4. Multi-binary: "which function is the same across builds" (feesched O0 vs O2 vs O2_stripped)
- **REA `match_native_functions`** (inputs: two retained `list_procedures` inventories; 145-152 KB result, 20-44 ms): O0 vs O2 unstripped: 17 matched (all exact-symbol: `days_in_month`, `main`, CRT stubs, imports), 30 only_left, 18 only_right, 0 unresolved; **`maint_fee`, `txn_fee`, `add_bdays`, `last_bday_of_month` etc. are "only_left" (inlined at -O2)**. O0 vs O2_stripped: 8 matched (CRT/imports only), 0 user functions. `source_coverage: partial`, and the tool explicitly says name/byte equality is not behavioural equivalence and absent != removed. It is honest but gives no help for rebuilt or stripped builds (no body-similarity matching in practice: byte fingerprints 0, structural candidates 0 here).
- **Constant-anchor technique (both toolsets)**: REA `search_instructions --scalar 0x2b7` (O0: `maint_fee`; O2_stripped: two addresses, `procedure: null`); Lite `native_find_constant 0x2b7` (O0: `maint_fee`; O2_stripped: `FUN_00101280`, i.e. the containing recovered function, plus a data hit flagged `.symtab`). Both locate "the function holding the same fee constant" across builds; Lite names the container for the stripped case, REA does not.
- Lite has no matching/compare tool. Verdict on this sub-capability: REA's matcher adds little over constant anchoring for this synthetic case; it would matter for same-source rebuilds where symbols survive (patch/diff of two releases), which was not tested beyond this pair.

## 5. Rubric table
| # | Dimension | REA | Lite | Edge |
|---|---|---|---|---|
| 1 | Correctness (held-out) | 44/44 (A3 needs O0) | 44/44 (A3 needs O0) | tie; Lite needed manual byte-decode for D (REA decompiled the stubs) |
| 2 | Efficiency | 0.77 calls, 11.0 KB, 5.4 s (2.8 s persistent) per correct answer; 7.4 KB envelope on a 100-byte answer; MCP duplicates payload in `content` and `structuredContent`; 293-tool schema | 0.75 calls, 2.0 KB, 2.2 s; budgeted 8 KB default, paging cursor, results cached by SHA-256 across sessions | Lite (5.5x bytes, ~2x time) |
| 3 | Evidence quality | evidence_id, provider+version (ghidra 12.2, rea 7.1.0), subject sha256, analysis_profile (loader/analyzer/producer hashes), 5-23 limitation strings, `relationship_coverage`, explicit boundary notice for non-function decompile, `source_coverage` for matching. No literal command line. | content-addressed id, engine+version (ghidra+pyghidra), input path+sha256+size, `command` array (launcher + Ghidra API call), params, `limitations`, `partial`, `unknown`, `raw_output` file. Flags: "N instructions outside any function: callers may be PARTIAL", "functions recovered by Lite heuristics", "2 references from unwind tables hidden". Nits: "relocations not applied" text contradicts the relocated pointers returned; `partial:false` on a decompile of a heuristic-recovered main (limitation text still present); `command` is thin | Both meet the five fields; REA richer on analysis profile, Lite on command/partial/unknown. Both say when callers are incomplete. |
| 4 | Robustness | not tested here (hostile evaluator). Observed: static C++ first call 47-110 s (client timeout in my harness at 60 s); no crash | Observed: default LITE_HOME failure (ghidra_import_failed, hint empty); 68 s import on static; `not_in_function` hard stop on unrecovered code; heuristic "recovered" functions include 4 fragment islands of main in ebcdic (noisy but flagged) | REA safer for edge code; Lite needs the two fixes; hostile set not assessed |
| 5 | Unique capabilities | see ledger | see ledger | |
| 6 | Safety | read-only tools used; no execution; MCP sessions exited cleanly, no leftovers | read-only; no execution; one resident daemon (~600 MB RSS) persists until `daemon-stop` (by design; I stopped mine); child decompiler processes belong to the daemon | equal; Lite's resident daemon is an ops item |

## 6. Tool bugs and surprises (all sides)
1. Lite default `LITE_HOME=~/.cache/rea-lite` (HOME=/root): `ghidra_import_failed ... NamingUtilities.checkName ... checkValidProjectPath`, truncated message, empty hint. Using a non-dot path worked. README's recommended export is therefore not host-safe.
2. Lite `native_decompile` -> `not_in_function` for 0x101570/0x101580/0x1015f0/0x101600 (accts virtual methods) while REA decompiled them on the fly. Lite's recovery found 3 of the 7 vtable-slot functions.
3. Lite C++ names: namespace dropped; ambiguous name picked silently; qualified name unsupported.
4. Lite `native_read_bytes` limitation "relocations not applied" contradicts the relocated vtable pointers it returned (misleading, harmless).
5. REA stripped -O2: `list_procedures`/`search_procedures` omit `main`; `procedure_pseudo_code` labels it `UndefinedFunction_...`; caller lists partial (flagged). Always +1 call.
6. REA `batch_decompile` with 6 targets -> `inspect_analysis_view` summary only (no code); with 1-2 targets full text. Behaviour depends on size; no warning in the call itself beyond the view kind.
7. REA `read_bytes` hex only; `find_xrefs_to_name`/Lite `native_read_bytes` both fail on decompiler-local labels such as `k_0`.
8. REA re-analyses per session (not cached): 12-19 s typical, 47-110 s for static binaries; Lite caches by SHA-256 (first touch 11-27 s, 68 s static; later calls 0.1-0.4 s).
9. Ghidra misses (main in stripped -O2, vtable method bodies) are Ghidra's; REA surfaces them in limitations text, Lite additionally patches some via heuristics.
10. Decompiler-level facts both inherit: -O2 removes the dead 4000 clamp (A3), so an analyst using only the shipped O2 binary would answer "no ceiling" -- the evidence of the ceiling exists only in the -O0 build. Neither tool can warn about this; it is an input-selection risk, not a tool risk.
11. No tool decodes a data table by itself: Lite has typed `fmt` reads (needs the address, which came from the decompile); REA hex-only. `trace_feature`-style helpers not needed here.

## 7. Unique-capability ledger (REA has, Lite lacks) with bank-legacy-native relevance
| Capability (REA) | Observed here | Lite status | Needed for wave-1 bank legacy native? | Cost to add to Lite |
|---|---|---|---|---|
| `procedure_pseudo_code` at any address with on-the-fly boundary inference and explicit caveat | Decompiled all 6 vtable-slot stubs and main in stripped -O2 | `not_in_function` error; fixed only for heuristically recovered functions | **NEEDED** (stripped binaries, C++ virtuals, compiler-split code are the legacy norm) | small (DecompInterface on a temporary function / create function at address) |
| C++ qualified names (`Checking::monthlyFee`), unambiguous resolution | O0 accts listing | namespace dropped, silent ambiguity | **NEEDED** for C++/MFC/OWL-style legacy | small (carry parent namespace, ambiguity error) |
| `batch_decompile` / `decompile_all` (bulk) | 1-2 funcs fine, 6 funcs summary-only | one call per function (0.1-0.2 s each, fine here) | needed at scale (thousands of functions); not exercised | small-medium (loop + paging; Lite is fast per call) |
| `search_instructions` (mnemonic/operand/mask/range) and `search_bytes` (masked signatures) | scalar search used | scalar constant only (`native_find_constant`) | useful (EBCDIC/packed tables, magic constants); constant search covers most; byte-pattern search missing | small |
| `analyze_function` dossier (callers, p-code flow, refs, blocks), `inspect_native_api`, `compare_functions` | not used; 50 KB per function in earlier validation; decompile + xrefs sufficed for all 44 questions | none | not needed for question-answering; potentially useful for audit/diff | n/a (drop or keep as REA-side) |
| `match_native_functions` (name/byte match with explicit non-equivalence) | 17 names matched O0-O2, 0 on stripped | none | not needed for single-version understanding; useful for release-to-release diffs when symbols survive | medium; constant-anchor workaround exists |
| `trace_native_values`, `trace_call_path`, `get_call_graph`, `procedure_callers` | not run by me (trace_native_values untested); Lite `native_callgraph`/`native_xrefs` exist and `native_xrefs` was exercised once (add_bdays, flagged 2 hidden refs) | callgraph exists, untested | call graph needed; value-tracing not needed for wave 1 | n/a |
| `relationship_coverage`, `source_coverage`, evidence retention/bundles, tracked unknowns (`list_unknowns`), `compare_bundles` | partial-coverage flags seen on every relevant call | `partial` + limitations per result, evidence JSON on disk; no bundle/unknown tracking | audit trail needed; question tracking is a platform decision (outside this area) | platform |
| IDA / Hopper / Cutter / Kuna providers | listed unavailable; not run | Ghidra only | not needed in wave 1 if Ghidra is the engine; matters only if a licensed IDA is mandated | not applicable |
| Write operations (`annotate_native_function`, `define_native_data_types`, renames) | not run | read-only | not needed for wave 1 analysis; read-only is a safety plus; useful later to persist findings | n/a |
| Non-Ghidra inspectors (hardening, exports, initializers, ELF/PE structure) | `inspect_binary_hardening` earlier validation | `identify` covers format + hardening hints | partly | small |
| Lite-only strengths (not REA) | | typed struct reads (`fmt`), stripped-main/function recovery + flag, `native_find_constant` names container function, compact budgeted output + paging, SHA-256 result cache, content-addressed ids with `command` | needed for legacy tables (rate/EBCDIC/packed) and cost control | already there |

## 8. VERDICT for NATIVE: **HYBRID**
Rule check against DECISION-CRITERIA "REPLACE only if ALL hold":
1. Correctness Lite >= REA: **holds** (44/44 each; no question REA answers and Lite does not) but only because I could hand-decode 4 stub methods; a non-trivial unrecovered method would be a loss. Treat as holds-with-a-fixable-gap.
2. Cost per correct answer no worse: **holds** (5.5x fewer bytes, ~2x faster, same calls).
3. Evidence-quality bar in full: **holds** (tool, version, input hash, command, limitations/partial all present; two accuracy nits).
4. Robustness/safety not worse: **not established** (hostile set belongs to another evaluator; Lite has an install-path failure, a resident daemon, and a hard stop on unrecovered code; REA none of those but re-analysis per session).
5. No "needed" capability uncovered: **fails** today: arbitrary-address decompile and C++ qualified/unambiguous names are needed and missing; both are small fixes.

=> not REPLACE today; not KEEP REA wholesale because the failures are cheap and Lite wins on the high-volume query loop. **Per-tool split:**
- **Lite owns (replace REA for):** function inventory with stripped-main recovery, `decompile` by name/address for recovered functions, `xrefs`, `strings` with referrers, `find_constant`, typed `read_bytes`, `identify`; also the evidence/budget/paging/cache layer (this is where the cost advantage comes from).
- **REA keeps (until Lite parity re-measured):** `procedure_pseudo_code` at arbitrary addresses (+ boundary caveats), C++ `Class::method` naming, `batch_decompile`/`decompile_all`, `search_instructions`/`search_bytes`, `match_native_functions` + `compare_functions` (diffing), non-Ghidra providers and write operations (parked, not wave-1), `analyze_function` dossier (optional).
- **Path to REPLACE for native:** fix the two Lite gaps (decompile at any address; namespace-qualified names + ambiguity error), add masked byte search and a batch/bulk decompile wrapper, fix the `LITE_HOME` path failure, re-run the 12 affected questions (D1-D10, A-set on stripped -O2 with no hand decoding) and the hostile set; then the ledger has no needed capability uncovered.
- **Do not drop** REA's retained-evidence/`relationship_coverage` model without the platform area decision; Lite matches the *information* in it (partial flags, limitations) but not the retention/bundle semantics.

## 9. Evidence limits (what this verdict does not show)
- **PE/Windows untested** (no PE targets exist; `mingw` absent); Mach-O/ARM/32-bit/packed not built. Lite's stripped-`main` recovery is validated only on x86-64 glibc/gcc ELF (4 programs); on MSVC/Delphi/Borland CRTs the recovery heuristic is unproven.
- **Synthetic code**: four ~100-line programs (14-23 KB). Nothing like real legacy complexity (global tables of structs, COBOL-style runtimes, MFC, large vtable hierarchies, self-modifying or obfuscated code).
- **Same operator, same decompile text** for both sides: correctness parity is expected and is not independent evidence of tool quality; the discriminating evidence is recovery success (Lite 3/7 vtable slots vs REA 7/7), call/byte counts and the bugs above. Fine-grained answers (A7-A9, B8-B12, C7-C9, D7-D8) rely on my re-implementation of the recovered logic, not execution; the C emulator reproduced the checksum embedded in `batch_ok.txt` and all 44 answers matched ground truth afterwards, which supports (not proves) the method.
- Efficiency figures are path estimates from one run per program with concurrent load; REA numbers include repeated per-session re-analysis from my script structure (persistent figure given separately). Scale behaviour (thousands of functions, 50 MB images) not measured here.
- Not run: REA `trace_native_values`, `compare_functions`, `analyze_function` on held-out targets, write operations, other providers; Lite `native_callgraph`; callers completeness on held-out stripped `main` callers (only the flags in decompile/xrefs results were observed).
- Variant coverage sampled (section 3), not a full cross product.
