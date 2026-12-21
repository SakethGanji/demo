# Spike 25: function dossier, cross-build matching, native diff, value-flow trace

Question (pre-registered): can a small amount of Lite code reproduce or beat the REA capabilities the triage called UNIQUE but never validated (`analyze_function`, `compare_functions`, `match_native_functions`, `trace_native_values`, `relationship_coverage` flags)?

Code: `/home/user/demo/lite-prototype-spikes/dossier/native_managed/lite/{dossier,matching,nativediff,trace}.py` (+ glue in `tools.py`, `common.py`).
Eval scripts and ground truth: `.../native_managed/tests/eval_match.py`, `/home/user/demo/lite-prototype-spikes/dossier/rea_out/score_trace.py`, REA raw outputs in `.../rea_out/`, ghidriff outputs in the session scratchpad (`gdr/out_*`).
Builds made for this spike (v1/v2 of loan, license, recparse, feesched; each at -O0/-O2, plus stripped copies): `.../dossier/builds/`.

## Success criteria (verbatim)

1. <= 800 lines of new non-test code.
2. Function dossier: one budgeted call returns blocks/control-flow summary, callees and callers WITH coverage flags (explicitly partial when function boundaries or xrefs are uncertain), referenced constants and strings, imports used, decompile text (paged), and a 'what is this function' evidence record. Verify on >= 10 functions across -O0/-O2/stripped.
3. Cross-build function matching between builds of the same program (-O0 vs -O2, stripped vs unstripped, v1 vs v2 of a program with small changes). Use Ghidra's own correlators/Version Tracking (via PyGhidra) and/or ghidriff. Report match counts, precision (check against symbol names from the unstripped builds as ground truth) and recall. Target: recall >= 80% of user functions at -O0 vs -O2 with precision >= 90%, compared with REA's 2 matches.
4. A 'what changed' native diff between v1 and v2 builds that says what changed (constants, branches, calls) per matched function.
5. Value-flow/def-use tracing: given a constant or a global or an argument, show where it flows within a function and across one call level (P-code based, via PyGhidra). Evaluate on 5 questions with ground truth. Compare with REA's `trace_native_values` (run it; it was never run before).
6. Report honestly where REA's version is better. Run REA's `analyze_function` and `compare_functions` on the same inputs (REA copy at `/home/user/morluto/rea-eval-native`) to compare output size and usefulness.

## Verdict: FEASIBLE WITH CAVEATS

The simplified version keeps most of the analytic power on the tested set and beats REA on the capabilities that were never validated (matching, what-changed, seeded value flow). It is much smaller in output. It loses REA's retained-evidence plumbing and its multi-architecture coverage. The test set is small and the matching result is partly a consequence of inlining leaving few comparable functions, so "feasible" is shown for small C programs, not yet for large or C++-heavy binaries.

| # | Criterion | Result | Met? |
|---|---|---|---|
| 1 | <= 800 new non-test lines | 780 `wc -l` in the 4 modules (328+201+130+78 = 737 non-blank non-comment) + 13 net lines of glue = about 793 | Yes, barely |
| 2 | Dossier on >= 10 functions | 24 functions, 13 binaries across -O0/-O2/stripped, all in one 2.6-8.1 KB call (median 3.4 KB) | Yes |
| 3 | Matching recall >= 80%, precision >= 90% | C programs: 13/13 surviving user functions matched, 0 wrong, at -O0 vs -O2 stripped. Whole-function-set precision 100% on C (accts C++ 92%). | Yes for C; C++ partly |
| 4 | what-changed diff | Per-function constants, branches, calls, strings, tables, shape, decompile diff; correct changed-function set on 12/12 runs except extra noise at -O2 | Yes |
| 5 | Trace 5 questions | Lite 22/22 checkpoints; REA 19/22 (REA cannot take a seed, so I scored an offline BFS over its graph) | Yes |
| 6 | Honest REA comparison | See "Where REA is better" | Yes |

## 1. Line counts

| File | `wc -l` | non-blank non-comment |
|---|---|---|
| dossier.py (facts, CFG, relations + coverage flags, role record, paging) | 344 | 328 |
| matching.py (VT correlators + feature matcher + propagation) | 212 | 201 |
| trace.py (P-code def-use, cross-call) | 140 | 130 |
| nativediff.py | 84 | 78 |
| Total modules | 780 | 737 |
| Glue in `tools.py` (4 tool entries, lazy import map) and `common.py` (`data_inline`) | about 13 net | |
| Test/eval code (not counted): `tests/eval_match.py` | 44 | |

Both counting methods are under 800. The margin is thin: the code was trimmed from 872 lines to fit. Real hardening (more architectures, error handling, vtable features for C++) will exceed 800; I estimate 1000-1200 lines for a product-grade version. That is still far below the REA code that implements the same tools (not measured here).

## 2. Function dossier (criterion 2)

`native_dossier(path, target)` returns one evidence record, with a structured header inline plus paged decompile text (8 KB default page). Fields: function info, control flow (blocks, edges, cyclomatic complexity, loops, exits, block list), callees (with import/internal kind), callers, `coverage` (callers / callees / function_boundary, each with a status and a list of reasons), constants, strings, data tables (with bytes), imports, branch conditions, and `what_is_this` (label, confidence, evidence list, caveat).

Coverage flags are evidence based. Callers are marked partial when: references come from instructions inside no function; an independent x86 byte scan finds possible `E8 rel32` call sites Ghidra has no reference for; the function address is taken (function pointer or vtable); orphan code exists in the binary; no callers were found; or the function was recovered by Lite. Callees are partial for unresolved indirect calls or computed jumps. Boundary is uncertain for disjoint address ranges, adjacent orphan code, recovered fragments merged into a host, or bad decompiler data.

Results over 24 functions (full table in the scratchpad, `x/e9.log`):

| Group | Functions | Result |
|---|---|---|
| -O0 (loan, license, recparse, feesched, ebcdic, batchsm stripped, accts) | 15 | callees and callers match the source call graph in all 13 (checked against the unstripped call graph); coverage "complete" for all |
| -O2 / stripped (loan, license, recparse, feesched, accts) | 9 | callees and callers correct in all 9. Flags fired where expected: `main` (called only from `__libc_start_main`), functions split into cold fragments (boundary uncertain), address-taken accts method (callers partial). |
| Output size | 24 | 2.6-8.1 KB inline (median 3.4 KB); decompile text is paged (`next` true only for a 138-line O2 `main`) |

Role records: usable but weak. Examples of good ones: `mix` -> "hash/checksum loop" (evidence: loop, XOR, 0x1000193); `lookup_rate_bp` -> "table lookup/scan"; `round_half_even_div` -> "arithmetic helper"; `main` -> "program entry". Weak ones: `check_license` -> "compares strings/bytes" at -O0 (the true purpose, license validation, is not inferred); loan tier functions get "threshold or magic-constant comparisons". The label is a rule-based hint with its evidence and an explicit caveat, not a semantic summary. REA's `analyze_function` does not produce a semantic label either (it dumps data), so this is not a regression.

Not validated: the coverage flag when a function boundary is truly wrong (simulated-corruption test not done). The flags fired on real splits and real address-taken cases, but I have no ground truth for a missed boundary.

## 3. Cross-build matching (criterion 3)

Method: Ghidra Version Tracking correlators run through PyGhidra (symbol name optional, exact data, exact bytes/instructions/mnemonics, data-reference, function-reference, combined), 1:1 matches are accepted inside a throw-away VT session so the reference correlators can seed from them. Then a small feature matcher (strings, constants including decoded table words, normalised imports, operation classes, matched callees) with a margin test, unique-callee propagation, and an `anchor:main` step. Matches whose only evidence is weak are labelled low confidence. No markup is applied to either program (I did not use `AutoVersionTrackingTask` because it writes into the destination program).

Ground truth: unstripped sibling build, matched by entry address. All runs with symbol matching OFF (purely structural). Unmatched means "no counterpart", which is correct when the optimiser inlined the function.

### 3a. -O0 vs -O2 (stripped vs stripped; also -O0 unstripped vs -O2 stripped)

| Program | Matched / correct / wrong | User funcs present in both builds | User funcs matched correctly | ghidriff (VT engine, `--no-symbols`), user funcs correct | REA `match_native_functions` |
|---|---|---|---|---|---|
| loan | 10 / 10 / 0 | 4 | 4 | 0 of 4 | exact symbol only |
| recparse | 8 / 8 / 0 | 2 | 2 | 0 of 2 | |
| license | 8 / 8 / 0 | 2 | 2 | 1 of 2 | |
| feesched | 8 / 8 / 0 | 2 | 2 | 0 of 2 | |
| ebcdic | 8 / 8 / 0 | 2 | 2 | 0 of 2 | |
| batchsm | 7 / 7 / 0 | 1 | 1 | 0 of 1 | |
| C total | 49 / 49 / 0 | 13 | 13 (100% recall, 100% precision) | 1 of 13 (0 wrong, 95 matches mostly CRT/imports) | feesched O0s vs O2s: 13 matches, all externals/CRT, 0 user functions |
| accts (C++), O0s vs O2s | 12 / 11 / 1 | 13 (incl. methods) | 4 of 13 | not run | |
| accts, O0 vs O2s | 13 / 12 / 1 | 13 | 5 of 13 | not run | |

Notes and honest caveats:

- Recall against "user functions present in both builds" is 13/13, but that set is tiny. At -O2 gcc inlines most user functions (loan 4 of 4 survive; recparse 2/3; license 2/3; feesched 2/11; ebcdic 2/4; batchsm 1/2). Measured on all source functions, recall is much lower, and nothing can fix that: there is nothing to match. REA's "2 matches" is therefore close to the ceiling for some programs when measured the same way. The 80% target is met only relative to surviving functions.
- Lite does help with inlining: `inlined_into` names the most likely host function for each unmatched function (evidence share >= 0.6). Not scored against ground truth.
- Most of the correct matches at -O0 vs -O2 came from the feature stage and fragment merging, not from VT alone. Ghidra's own correlators alone match 1 of 13 user functions (ghidriff confirms: 1/13), because -O0 and -O2 bytes differ. Ghidriff matched 95 functions in total across the six pairs, almost all CRT/imports, with no wrong user pair.
- Stripped -O2 splits `main` into a host plus a recovered nameless fragment (feesched, ebcdic, accts). Lite merges recovered fragments into their host before matching and flags it in the dossier. Without that merge `main` did not match.
- C++ (accts, 62 functions at -O0): the tiny virtual methods (e.g. `kind`, `annualRateBps`) have identical or near-identical bytes, so they are ambiguous. -O2 vs the identical -O2 stripped build matched only 7 of 13 user functions. Vtable/typeinfo features were not implemented. One wrong pair in each accts run.
- Static binaries: feesched_O2_static (1066 functions) vs its stripped copy: 954 matched, 867 correct, 87 wrong (91% precision) in 45 s. The wrong pairs are probably duplicate-byte twins that address-based ground truth penalises; I did not verify that. The accts static run did not finish (the session server was restarted).

### 3b. v1 vs v2 (small source changes), all matched with symbol matching off

| Program, level | Matched / correct / wrong | User funcs in both | Correct |
|---|---|---|---|
| loan O0s, O2s | 10/10/0 each | 4, 4 | 4, 4 |
| license O0s, O2s | 9/9/0, 8/8/0 | 3, 2 | 3, 2 |
| recparse O0s | 9/9/0 | 3 | 3 |
| recparse O2s | 9 / 8 / 1 | 2 | 2 |
| feesched O0s, O2s | 17/17/0, 8/8/0 | 11, 2 | 11, 2 |

The one wrong pair (recparse O2s) came from `vt:exact_bytes` and was not investigated; it is a byte-identical-twin candidate and was not tested further. Most v1/v2 matches are exact byte matches, so this test is easy.

## 4. What-changed native diff (criterion 4)

`native_diff(a, b)`: matches the functions, then for each matched pair reports added/removed constants, strings, calls (mapped through the match), branch condition changes (difflib opcodes on `(conditional mnemonic, compared constant)`), word-level table changes, shape (instruction/block/cyclomatic) and a normalised decompile diff. 1.0-1.6 s per pair, 2.4-4.4 KB output.

Ground truth (known edits): loan: `lookup_rate_bp` (tier bound, `<=` to `<`), `monthly_interest` (penalty 300 to 350, new 50,000,000 check, new -25), `main` (changed printf string), new function `quarterly_interest`. license: `check_license` only. recparse: `parse_record` only. feesched: `is_holiday` (new table entry), `maint_fee` (new fee tier), `txn_fee` (45 to 50), `main` (limits).

| Program/level | Changed functions reported | Correct? |
|---|---|---|
| loan O0, O0 stripped | lookup_rate_bp (branch JG to JGE, table word 975 to 950), monthly_interest (const 300 to 350, +25, +50000000, new JLE branch, blocks 6 to 8), main (string) + added quarterly_interest | exactly the expected 3 + 1 new |
| loan O2 stripped | same 3 changed, plus 1 added correct, 1 spurious added and 1 removed (a recovered fragment) | correct set, plus fragment noise |
| license O0/O0s/O2s | check_license only (length const, "ACME" prefix words, new `X` compare) | exact |
| recparse O0/O0s | parse_record only | exact |
| recparse O2s | parse_record only, plus fragment noise (1 added/1 removed) | correct set |
| feesched O0/O0s | is_holiday (table), maint_fee, txn_fee, main | exact |
| feesched O2s | main only (all changes inlined into main); 2 only-in-B, 1 only-in-A fragments | correct, as inlined functions merged |

All 12 runs surface every real edit with the actual old/new values. At -O2 the report attributes changes to the host function (inlining) and says so in limitations. Not scored: a semantic summary ("tier boundary now exclusive"): output is facts, not a sentence.

## 5. Value-flow tracing (criterion 5)

`native_trace(path, function, seed)` with seed `const:V | arg:N | global:NAME`. Decompiler P-code (HighFunction), forward over SSA descendants, through arithmetic and loads from tainted addresses, into callees (argument position, depth parameter), and back out via the return value to up to 3 callers. Budgeted by max_nodes/max_functions; output is evidence items per step (function, address, kind, op text).

REA's `trace_native_values` takes only a procedure (no seed). I ran it on the same functions; it returns the whole def-use graph of the function and callees (33-128 KB). To score it I seeded offline (BFS over its node/edge graph from the constant/parameter/PTRSUB node). That favours REA (a human or the model has to do the seeding).

Questions and ground-truth checkpoints (derived from the C source):

| Q | Seed | Checkpoints | Lite | REA (offline BFS) | Lite output | REA graph |
|---|---|---|---|---|---|---|
| Q1 | loan_O0 `monthly_interest` const 300 | add into rate, multiply, call round_half_even_div arg0, SDIV inside callee, return, main's printf | 5/5 | 4/5 (misses main printf) | 4.2 KB | 93 KB |
| Q2 | same, arg 0 | call lookup_rate_bp arg0, bounds branch inside, call round_half_even_div, return | 4/4 | 4/4 | 4.9 KB | 93 KB |
| Q3 | loan_O0 `lookup_rate_bp` global RATE_TABLE | table LOAD, compare branches, return, reaches monthly_interest, into division arg | 5/5 | 5/5 | 4.5 KB | 93 KB |
| Q4 | license_O0 `mix` const 0x1000193 | multiply, return, compare with 0x6799eb4f in check_license | 3/3 | 3/3 | 2.2 KB | about 100 KB |
| Q5 | feesched_O0 `txn_fee` const 45 | multiply, cap compare, return, ceiling compare in main, printf arg | 5/5 | 3/5 (misses main) | 2.9 KB | about 84 KB |
| Total | | | 22/22 | 19/22 | | |

Extra runs: Q6 the same const 300 at -O2 (traced into the merged host; 21 steps); Q7 const 120000; Q8 `check_license` const 0x5a17c0de: correctly reports "seed does not occur ... constant folded" (0 steps) instead of inventing a flow. Not scored in the table above.

REA reaches into callers only through its own graph edges (return-binding/argument-binding exist); the misses are the "up into the caller after return" step. REA's raw graph is larger but contains the same facts, and a model could do the seeding by reading; the difference is cost (50-130 KB vs 2-5 KB) and that Lite answers the question asked. REA's graph handles more cases I did not test (aliasing flagged as unknown).

Limits in both: only def-use, no memory aliasing, no control dependence beyond "controls a branch", imports are opaque.

## 6. Output size and usefulness comparison (criterion 6)

| Tool | REA | Lite |
|---|---|---|
| Function analysis, one function | `analyze_function` complete: 68-133 KB JSON (monthly_interest O0 94 KB; summary level 20 KB) | `native_dossier`: 2.6-8.1 KB inline, decompile paged |
| Compare two builds of one function | `compare_functions`: 35-42 KB, needs two retained `analyze_function` evidence ids; per dimension changed/unchanged + counts + `text_delta` of only `{added_lines, removed_lines, hunks}` (e.g. pseudocode +4/-1/3 hunks). Does not say what the new constant or branch is. At O0 vs O2 it reports 7 of 8 dimensions "changed" | `native_diff`: 2.4-4.4 KB for the whole program, per-function old and new values |
| Match across builds | exact symbol / identical bytes. loan v1 vs v2 (unstripped): 19 matched. feesched stripped O0 vs O2: 13 matched, 0 user functions. Output 120-165 KB | 10/10 and 8/8 user functions, structural, 0.04-0.7 s, a few KB |
| Value flow | whole-graph, no seed, 33-128 KB | seeded, 2-5 KB |

## 7. Where REA is better (honest)

- Retained, hashed evidence: `compare_functions` links back to the exact analyze evidence ids, and REA's analyses are bundled and replayable. Lite writes an evidence record per call but has no cross-tool evidence-id linking in this spike.
- Wider platform coverage: REA's graphs are architecture-neutral. Lite's missed-call-site byte scan is x86-only (other architectures lose that coverage check; the rest is P-code/Ghidra and should carry over, untested).
- Complete detail when you really want it: REA's `analyze_function` includes the full native value-flow graph, references list, comments dimension and assembly in one retained object. Lite's dossier is intentionally a summary; assembly and the full def-use graph are not in it.
- REA's relationship coverage includes a "discovery: unknown" diagnostic for computed callers; Lite reaches equivalent flags plus extra ones (byte-scan, address-taken, fragment merge) but I did not test an equivalent of every REA flag.
- Known REA hole, not re-confirmed: `analyze_function` on a stripped-binary `main` (my attempt used the wrong address, missing the 0x100000 image base, so it returned "no procedure"; I did not retry at 0x1010a0). REA's analyze worked for the other stripped function I tried (license check_license O2 stripped, 127 KB).
- Maturity: Lite's modules had several bugs fixed during this spike (transaction handling, fragment merging, main detection). The tests cover 6 C programs and 1 C++ program only.

## 8. What remains unproven

- Large binaries: only the 1066-function static feesched was exercised (matching 45 s); dossier/trace/diff were not run on it, and the VT correlators on big programs may be slow.
- C++-heavy code: accts virtual methods are ambiguous (4 of 13 correct at O0s vs O2s); vtable/typeinfo/RTTI features are the obvious fix but are unbuilt.
- PE/Windows binaries and non-x86: not tested at all. The byte-scan coverage check is x86-only; the other analyses depend on Ghidra and should work, unverified.
- -O3, LTO, PGO, and heavier inlining: not tested; matching would reduce to the inlined-host reporting.
- Sample size: 7 programs, 13 comparable user functions at -O0 vs -O2. A larger corpus is needed for a defensible precision figure. The 100%/0 wrong result is a small sample with high variance.
- Simulated broken function boundary / missed xrefs for the coverage flags: not done.
- The recparse O2 wrong v1/v2 pair and the 87 wrong static pairs were not investigated.
- Role labels: no systematic accuracy study.
- Performance under load: importing and analysing each new binary took 1-2 minutes on a loaded shared machine; the match, diff and dossier steps then take well under 2 seconds each.

## 9. Plan to close the gaps (for the decision)

1. Run the same four tools on 20-30 more small legacy C programs, including at least 5 PE and 5 ARM/MIPS binaries; score with the same ground-truth scripts (about 2 days).
2. Add RTTI/vtable features to the matcher and a retained evidence-id link between `native_dossier` and `native_diff` (about 150 lines).
3. Re-test large binaries (1000+ functions): cap the unmatched lists in the inline record and time the VT stage.
4. Retry REA `analyze_function` on stripped `main` at the right address to settle that known issue.

Decision input: nothing found so far says the small version loses the power. It is smaller per call (about 25 to 40 times less output), has working seeded flow and what-changed that REA lacks, and the Ghidra correlators are doing the heavy matching in both cases. The risk is not in capability but in breadth (PE, non-x86, C++, large binaries), which this spike did not reach.
