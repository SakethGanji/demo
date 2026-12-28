# 63: Difftest slice 2 (new corpus of 217 artifacts), independent adjudication, REA vs Lite

Scope: second slice of the side-by-side comparison (DIFFTEST-PLAN.md), run on a NEW corpus after the slice-1 fixes (17 ELF, 20 PE, 26 .NET, 35 Java, 12 installers, 11 web, 96 text) plus 20 mutants. Reference facts come from standard tools (readelf, objdump, nm, javap, pefile, dnfile, 7z, msiinfo, sqlglot). Adjudicated independently of the harness builder. Artifact ids only; no corpus contents. Private detail: `/home/user/eval/difftest/adjudication/slice2.md`.

## Bar-by-bar (pre-registered bars, corrected numbers)

| Bar | Value | Result | Caveat |
|---|---|---|---|
| D1 Lite recall vs oracle, families both tools cover, >= 0.95 | imports 1.00, exports 1.00, sections 1.00, entry 1.00, functions 0.998, strings 0.999; archive_entries 0.486; descriptors 0.806 | FAIL (6 of 8 families pass) | Archive entries fail on nested archives (both tools 0.47-0.49; depth 0: Lite 0.997, REA 0.963); neither lists nested archive members and no option exists on either side. Descriptors: about 1,960 of the 2,080 missing facts are i18n and Maven properties that `archive_resources` skips on purpose and discloses (0.988 without them; strict 0.8075 after 17 harness mapping misses are credited). Functions oracle covers only 2 artifacts; strings oracle is a stride sample |
| D2 Lite precision, <= 2% wrong | 1 of 300 sampled Lite-only facts wrong (0.3%); population 0.27% | PASS | Worst case 2.4% if all 12.7k unverified heuristic "recovered" functions are wrong; on a Go binary 123 of 126 are wrong, on stripped C/C++ they look plausible (not inside any other function) but are unverifiable |
| D3 Lite coverage of oracle-confirmed REA facts, >= 0.90 | 0.9964 (556,709 of 558,715) | PASS | Lowest families: managed strings 0.947 (one assembly where Lite's decompiler step crashes), file type 0.907 (harness did not map Lite's web classifier; 1.00 corrected) |
| D4 Conflicts adjudicated; <= 5 LITE-WRONG classes open; none silent with partial=false | 10 of 10 conflicts adjudicated (all CONVENTION); 5 open classes; 1 silent | FAIL (silent clause) | `config_read` on `.properties` mishandles continuation lines: wrong values and bogus keys, partial=false (149 bogus keys on one file). Other open classes are flagged or disclosed |
| D5 Honesty on mutants | 0 silent-loss variants, Lite and REA (both re-verified from raw outputs) | PASS | 10 variants per tool lose facts and each has a new partial or error on the feeding operation. One Lite variant has a corrupted header count reported as fact with partial=false (the harness missed it). On a truncated text file Lite's partial flag is identical to the unmutated source (uninformative, undetectable). Function lists were not tested on mutants |
| D6 Robustness | No crash or hang on 40 mutant runs; no orphans (ps clean) | PASS | 8 Lite timeouts vs 4 REA timeouts at 300 s, on the same large binaries. Re-run with no concurrent load: 213 s and 402 s, then cached (0.5 s). Slowness plus a short harness limit, not a hang or leak. Lite's Java member listing has its own 300 s limit with a structured error |
| D7 Output size (recorded) | median 6,759 bytes (Lite) vs 17,755 (REA) per call; p90 10,475 vs 2,195,331; median time 0.29 s vs 0.07 s | n/a | |

## Corrected recall / precision

| Family | REA recall / precision | Lite recall / precision |
|---|---|---|
| file type, architecture | 1.00 / 1.00 | 1.00 / 1.00 (10 R2R .NET images show raw machine 0xFD1D, see below) |
| sections / entry | 0.935 / 1.00 and 1.00 | 1.00 / 1.00 and 1.00 |
| imports, exports | 1.00 / 1.00 | 1.00 / 1.00 |
| functions (2 PE artifacts) | 1.00 | 0.998 |
| strings | 0.984 / 1.00 | 0.999 / 1.00 |
| archive entries, all depths / depth 0 | 0.47 / 0.96, precision 1.00 | 0.49 / 0.997, precision 1.00 |
| Java classes | 1.00 / 1.00 | 1.00 / 1.00 |
| Java methods | not measured | 0.85 / 0.995 |
| .NET types, methods | 1.00 / 1.00 | 1.00 / 1.00 |
| .NET managed strings | 1.00 / 1.00 | 0.947 / 1.00 |
| descriptors | 1.00 (n=212, ELF and .NET only) | 0.8075 strict, 0.988 excluding disclosed skip / 1.00 |
| PE header fields | 0.22 / 1.00 | 1.00 / 1.00 |
| MSI operations, text definitions | none | 0.96, 0.945 / 1.00 |
| config key/values | none | 0.955 / 0.89 |

## Findings

- The .NET `arch` conflicts (10) are a CONVENTION: the machine field 0xFD1D is AMD64 (0x8664) XOR the Linux marker 0x7B79, used by ReadyToRun images; all 10 have the ReadyToRun header. REA names it x86_64, Lite and the oracle print the raw value. Both faithful; Lite does not decode it.
- Of 600 sampled LITE-ONLY / REA-ONLY facts (all classified, stratified not uniform): 127 REA omissions that Lite has, 144 Lite omissions that REA has (one assembly), 232 CONVENTION (string segmentation, oracle sampling), 85 UNRESOLVED (mostly heuristic functions), 11 HARNESS-BUG, 1 Lite false fact.
- Harness bugs found: web classifier not mapped (11 facts), standalone XML descriptors not mapped (17), 256-character REA string splitting counted as REA-only (2,039), oracle sampling and oracle property parser gaps counted against Lite, REA retry asymmetry and WAR/EAR decompile on mutants, 96 REA text-file errors that are out of REA's scope.
- Timeout reproduction: two of the three binaries that timed out in the main run finish in 213 s and 402 s with no other load. No leftover processes.

## Remaining Lite defects

| Defect | Severity for a bank conversion | One-line fix |
|---|---|---|
| `config_read` continuation lines in `.properties`: values keep the backslash, a lone backslash line turns later lines into keys, partial=false | High | Reuse the parser that `archive_resources` already uses for properties |
| `native_functions` heuristic "recovered" functions are counted in the headline and are false inside functions on a Go binary | Medium (disclosed per item) | Exclude them from the default count and reject starts inside a known function |
| `java_members` is a decompiler outline: Kotlin top-level functions attributed to the package, annotation parsed as a method, anonymous and synthetic members missing (recall 0.85) | Medium (Java), low (Kotlin) | Take members from class-file tables |
| `net_strings` depends on the decompiler and fails on 1 of 26 assemblies (honest error) | Medium | Read the user-string heap directly, as `net_metadata` does |
| `archive_resources` skips i18n and Maven properties with no option, always partial=true; `java_descriptors` lacks a few web.xml / application.xml elements | Medium | Add include options, map the elements, make permanent limits non-partial |
| `safe_extract --list-only` does not mark or mention nested archives it does not expand | Low-medium | Mark nested archives and add a limitation line |
| `elf_info` reports corrupted header counts as facts with partial=false | Low | Range-check against file size |
| Ghidra operations have no per-call timeout parameter; first call takes 3-7 min on 1-3 MB binaries | Medium (operability) | Expose a timeout or job id and keep analysis alive after client timeout |
| .NET ReadyToRun machine value not decoded | Low | Decode the OS XOR marker |

## What this shows and does not show

Shows:
- On the independent second corpus, Lite matches the standard-tool reference at 0.95 or better for imports, exports, sections, entry points, strings and top-level archive entries, and reports 99.6% of the oracle-confirmed facts that REA reports.
- Honest failure on damaged inputs held on 20 mutants for both tools: where facts were lost, each tool raised an error or a new partial flag on the operation that produces them. The slice-1 truncated-EXE defect did not recur.
- One silent wrong-data defect remains (properties continuation lines), found only because the same files were read by both tools and by the oracle.
- Most apparent disagreements between the tools are representation differences or oracle and harness limits, not tool errors. Counting them naively overstates both tools' error rates.

Does not show:
- That the unadjudicated rest of the 1.1 million Lite-only facts is correct: only 600 were sampled (stratified), plus family-level checks. Function lists in stripped binaries have no ground truth.
- Anything about function lists on damaged binaries (Ghidra operations were not run on the mutants), or about data-body corruption (a flipped data byte is undetectable by either tool).
- Nested-archive coverage for either tool, Java method coverage for REA (not mapped), or text-family coverage for REA (none by design).
- Timing under production load: the main run was 4-way concurrent on 4 cores; the reproductions ran 2-way.
- Deep semantic quality of decompiled output or call graphs: this comparison reduces both tools to fact sets.
