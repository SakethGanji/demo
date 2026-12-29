# PLAN-LITE: closing the gaps in a small owned tool

Date: 2026-12-21. Branch `claude/affectionate-lamport-y82krh`.
Evidence: `validation/20`–`25` (six feasibility spikes), `validation/05`–`17` (head-to-head evaluations), `VERDICT.md`.

## 1. The answer

**Is it truly feasible to close the gaps? Yes for most of them, and measured. No for a few, which are listed in §4. Nothing is proven at production grade yet.**

Each of the six gaps that the head-to-head evaluation found in the small tool ("Lite") was attacked by a spike with pre-registered success criteria. All six came back **FEASIBLE WITH CAVEATS**. None failed outright, and none passed cleanly. Four spikes met their line caps (one, dossier, barely at about 793 of 800), descriptors missed its cap by 13%, and web had no cap. The spikes show that each gap can be closed in a small amount of code. They do not show that the closed gaps hold up on a bank's real applications.

**Recommendation (changed from `VERDICT.md`): Lite-first.**
- Grow the small owned tool into the product. Total size is about 6,300 lines, against about 905,000 production lines in REA.
- Keep REA pinned and external, as a reference and cross-check, and as an optional engine for areas Lite does not cover.
- Vendor REA's platform only if the Phase 0 gate fails (§6).

Why this changed: the evaluation showed REA's 293 tools produce 5–6× more output for the same answers. The spikes showed that the capabilities REA has and Lite lacked (process cleanup, descriptors, dossier, matching, diff, tracing) cost 200–800 lines each. They also showed Lite can beat REA on four points: PE metadata (47/48 vs 38/48 questions), cross-build matching, value-level diff and SIGKILL cleanup. The "we'd lose its power" risk is smaller than I judged earlier. The unproven risk is that the spikes are easier than real work (§3).

## 2. Gap register (measured)

| # | Gap found in evaluation | Spike | Result | Lines added | Cap |
|---|---|---|---|---|---|
| G1 | Orphaned processes, no limits, no safe cancellation | 20 | 27 scenarios, 0 orphans, cleanup ≤5.05 s; REA leaks a 1.1 GB JVM on SIGKILL. Memory limit is sampled, overshoots 30–55% | 642 | 800 |
| G2 | No reader for web.xml, ejb-jar, application.xml, .NET config, versions/references; EAR mislabeled | 21 | 13 real WAR/EARs, 10 NuGet assemblies, 42 hostile XML cases, 13/13 dnfile cross-check | 793 | 700 (**missed by 13%**) |
| G3 | Web/JS endpoint recovery weak (both tools) | 23 | Round 2: 74% endpoint recall, **below the 85% bar**. Real bundles: swagger-ui 0/2, gentelella 0/5. `partial` flag now truthful | 375 dense / 851 reformatted | — |
| G4 | No installer/archive extraction; no capa, FLOSS, diff or YARA tools | 24 | Framework 204 lines, safe extraction 174, wrappers 16–35 each. MSI, NSIS, RPM, 7z, OLE, CAB extract. capa, FLOSS, ghidriff, YARA, jdeps, diec ran on real samples | ~380 + ~25 per wrapper | 250 |
| G5 | Decompile fails off function starts; C++ names; cache path; PE; stripped `main` | 22 | Criteria 1–8 met. PE 47/48 vs REA 38/48. Stripped `main` found on 5/5 ELFs (was 1/5). Ambiguous names now error and list candidates | 487 | 600 |
| G6 | No function dossier, cross-build matching, native diff or value tracing | 25 | Dossier correct 24/24 at 2.6–8.1 KB (REA 68–133 KB). Match 13/13 vs ghidriff 1/13. Diff 12/12 with values. Trace 22/22 | ~793 | 800 |

Estimated total: Lite base (~2,300) + G1–G6 (~3,500–4,000) ≈ **6,000–6,500 lines**, plus about 25 lines for each additional wrapped tool.

## 3. Why these numbers are not yet proof

State this plainly to anyone who reads the table above.

1. **The authors graded themselves.** In G1, G5 and G6 the same agent wrote the code, the test programs and the ground truth. The G5 agent found and fixed errors in its own ground truth (report 22, section 4). In G3 the same agent made the samples and the fixes, and real bundles did far worse than the samples (see G3).
2. **Samples are small and synthetic.** Most programs are a few hundred lines we compiled ourselves. G6 matching at -O2 compares only a handful of functions because the rest were inlined. A 1,066-function static binary matched at 91% precision, with 87 wrong pairs not investigated.
3. **Linux only.** G1 has no Windows or macOS build. Lite as written is POSIX-only (Unix socket, `fcntl`).
4. **Ghidra is a self-built unsigned 12.2 development build.** The official release download was blocked. All native and PE numbers must be re-run on a hash-verified release.
5. **No real MSVC or VB6 binary.** PE tests used MinGW, clang, UPX, .NET and two real Delphi programs. The PE `main` heuristic was exercised only on the MinGW runtime.
6. **No real bank application.** Nothing has touched one.
7. **Several results depend on the load of this host** (timings were measured under heavy shared load).

## 4. What is not closed

| Item | State | Consequence |
|---|---|---|
| Windows and macOS supervision | Design note only | Blocks use on Windows analysis hosts |
| WebLogic / WebSphere descriptors | No real files tested | Common in bank Java EE estates; G2 remains unproven there |
| Web recall on real bundles | 74% on samples, ~0 on two real bundles | Web analysis stays weak; REA is weak too (1.5/13 vs 5.0/13) |
| C++ matching | 4–5 of 13 on `accts` | Needs more work or REA fallback |
| Non-x86 matching and coverage check | Not tested | x86 byte scan only |
| InstallShield | Parser written blind, no sample | Unproven |
| capa with the official rule set | Ran with 3 self-written rules | Result not representative |
| Large binaries (>50 MB), -O3, LTO | Not tested | Scaling unknown |
| Memory limits | Sampled, no kernel-hard limit (no cgroup memory controller here) | Overshoot up to 55% |
| Known leak S11 | Child that clears its environment, owner and guard both SIGKILLed | Rare; document it or close it |
| **Track B (source and system comprehension)** | **Not built, and REA has none either** | The larger part of "legacy conversion" (SQL, stored procedures, schedulers, MQ, integration specs) is a separate build. Wave-1 research found open-source coverage for set-based SQL, T-SQL, shell, Perl, PowerShell, VBA and copybooks, and none for Oracle/DB2 procedural logic, Informatica/DataStage, ACE, Crystal or VBScript |
| Mobile, firmware, desktop-specific analysis | Deliberately dropped | Out of wave-1 scope |
| Security design | Red team: no blocker, several serious items | See Phase 0 |

## 5. Build order

Order is by risk reduction, not by size.

**Phase 0 – Make the evidence trustworthy (gate).**
1. Re-establish Ghidra from a hash-verified official release; re-run the native and PE tests.
2. Merge the six spikes into one Lite codebase. Move their tests into the repo and run them in CI.
3. Fix the open Lite defects in `VERDICT.md`.
4. Write **held-out set #2** by an agent that did not write any of the code: include PE (MSVC if a sample can be obtained), .NET Framework 4.x, a real-looking EAR with WebLogic/WebSphere descriptors, a larger C++ binary, and the packed and stripped cases. Have a different agent answer blind, scored like the first round.
5. Security design: sandbox for the analyzed sample, egress rules, prompt-injection handling (sample text goes into model context), legal intake for vendor EULAs and licenses (ghidriff is GPL-3.0; run it as a subprocess).

*Gate:* Lite must match or beat REA on correctness in every area, and no area may regress against the first round, on a set it was not built against. See §6.

**Phase 1 – Robustness and platform.** Harden supervision (close S11, cgroup memory where available), build the Windows Job Object version, add Windows and macOS CI if the bank needs them. Register the wrappers in the MCP server.

**Phase 2 – Close the weak analysis areas.** C++ matching, non-x86 coverage, WebLogic/WebSphere descriptors, web recall on real bundles, InstallShield, capa with official rules.

**Phase 3 – Track B.** Start with the open-source-covered formats (set-based SQL and T-SQL, shell, PowerShell, VBA, copybooks, SWIFT, FIX), then custom work for MQ, TIBCO, Mule, SSIS, schedulers, SSRS. This phase is what makes the tool useful for conversion beyond reverse engineering. COBOL, PL/I and RPG come later as providers on the same foundation.

**Phase 4 – Pilot.** Three to five approved non-production apps with a knowledgeable person who can say whether the output is right.

## 6. Decision gates and kill criteria

Defined now, so the result cannot be argued afterwards.

- **Gate 0 (end of Phase 0):** if Lite loses to REA on correctness in any area of held-out set #2 by more than one question in that area, or any result regresses against round 1, **stop and vendor REA's platform** (the original plan in `GAPS-AND-NEXT-STEPS.md`). If it passes, continue.
- **Size check:** if the merged Lite exceeds 9,000 lines before Phase 2, stop and review why. The point of this route is understandability.
- **Platform check:** if Windows supervision cannot be done within about 400 lines, drop Windows analysis hosts or run Windows analysis through REA.
- **Pilot check (Phase 4):** if the reviewer finds output wrong on a real app in ways the tests did not catch, the test set is not representative; fix the test set before more building.

## 7. What I need from you

1. The legacy estate inventory: which languages, runtimes and middleware the bank actually runs. This sets the Phase 3 order and shows whether WebLogic/WebSphere and Windows matter.
2. Three to five approved non-production pilot apps and a person who knows them.
3. Whether analysis hosts will be Linux, Windows or both.
4. Confirm that the Lite-first change in recommendation is acceptable (it reverses `VERDICT.md`'s "run both side by side, don't replace REA").

## 8. Update 2026-12-28: parity matrix and the size decision

Source: `validation/30-parity-matrix.md` (148 non-drop tools; built from code and reports, nothing run).

| Status | Tools |
|---|---|
| Covered, tested (mostly self-graded) | 46 |
| Covered, untested | 13 |
| Open-source wrapper possible | 19 |
| Not covered | 38 |
| Not needed for a bank | 32 |

- Closing every gap adds about 4,750 lines (about 3,530 for the uncovered tools), giving about 11,000 lines in total. That is over the 9,000-line size check in §6.
- The top six gaps plus wrappers (about 2,300 lines) land near 9,000–9,300:
  1. `verify_reconstruction` and ledger tools (~750)
  2. `capture_process_scenario` / `compare_process_captures` (~600)
  3. `decompile_all` / `batch_decompile` (~220)
  4. write path: annotate, set names, define types (~330)
  5. `inspect_desktop_application` and evidence ledger (~420)
- Suggested triage corrections (not yet verified): drop `gdb_*`, `execute_rizin_command`, `inspect_recorded_crash`, `inspect_with_objdump` and about 14 ELF-only or plumbing tools; demote Electron live tools; keep `match_native_functions` as Lite's own code.

**Size decision (default, reversible):** hold to about 9,000 lines. Build the top gaps and wrappers. The long tail (~1,700 lines) is left to REA as an optional external tool. This default was chosen by me; the user had not answered when the full check was started.

**Comprehensive check started 2026-12-28** (steps in order):
1. Ghidra from a hash-verified official release (attempt; blocked earlier by the proxy).
2. Merge the six spike copies into one codebase, `lite/`, with tests; register wrappers.
3. Independent held-out set #2, authored by an agent that has not read Lite's code.
4. Blind evaluation of Lite and REA by separate agents.
5. Gate 0 verdict against §6.

**Research still open**
- Official Ghidra release: a hash-verified download path from inside the sandbox.
- A real MSVC-built binary and a VB6 binary that can legally be used for testing.
- Real WebLogic / WebSphere descriptor files (none tested).
- Licenses: ghidriff GPL-3.0 (subprocess only), diec license unverified, capa-rules and vendor EULAs.
- Windows Job Object design (supervision on Windows).
- The bank's actual estate (see §7); this decides Phase 3.

### Phase 0 step 1 result (2026-12-28): official Ghidra obtained
- Official `ghidra_12.2_PUBLIC_20261016.zip`, downloaded over TLS from the project's GitHub release asset URL (the release web page and API return 403 through the proxy, but asset downloads work, so the earlier "blocked" note was only partly true).
- SHA-256: `2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67` (570 MB; zip integrity test passes; reports `application.version=12.2`, `PUBLIC`).
- Installed at `/home/user/tools/ghidra-release/ghidra_12.2_PUBLIC`; headless import and analysis of a small ARM64 ELF succeeded.
- **Not verified:** the hash against the project's own published checksum, because the release page that lists it is unreachable. A bank would need to compare it against the published value from an unrestricted machine. So this removes the "self-built unsigned" risk but is not a full supply-chain verification.
- Still to do: re-run the native and PE tests on this build and compare with the self-built results.

## 9. Gate 0 result (2026-12-28): FAILED as pre-registered

Source: `validation/32-heldout2-scores.md` (110 questions, 6 areas, blind answerers, separate scorer; official Ghidra 12.2; both tools given Vineflower 1.11.1 after a setup error was caught and the REA Java run redone). Lite = merged `lite/` (54 tools).

| Area | Qs | Lite primary | REA primary | Lite secondary | REA secondary |
|---|---|---|---|---|---|
| A1 native PE | 16 | 15.5 | 16 | 15.5 | 16 |
| A2 .NET Framework | 17 | 16 | 8 | 16 | 16 |
| A3 Java EE | 20 | 17.5 | 8 | 17.5 | 20 |
| A4 C++ native | 21 | 20 | 19 | 20 | 20 |
| A5 packed / installers | 18 | 10.5 | 13 | 14.5 | 14 |
| A6 legacy web | 18 | 11.5 | 18 | 17.5 | 18 |
| **Overall** | 110 | **91 (82.7%)** | **82 (74.5%)** | **101 (91.8%)** | **104 (94.5%)** |

Primary credits only answers produced by the tool's own commands; secondary also credits answers that needed plain `cat`/`od`/`cmp` or hand-parsing (Lite 10 assisted answers, REA 23). Both tools got all 10 unanswerable-by-design questions right.

**Gate rule (written in §6 before the run):** stop and vendor REA if Lite trails REA by more than one question in any area, or any result regresses against round 1.
- Primary: Lite trails in **A5 (−2.5)** and **A6 (−6.5)**. FAIL.
- Secondary: Lite trails in **A3 (−2.5)**. FAIL.
- Regression: web. In round 1 Lite beat REA on web (5.0 vs 1.5 of 13); on this set it trails on the primary measure.
- So the gate fails under either measure.

**Caveats that matter for reading it (they do not change the gate outcome):**
- A3: REA's lead exists only when plain `cat` of descriptor files is credited; REA has no descriptor reader. Lite has one, but it missed the IBM files, masks passwords and ignores annotation values.
- A6: the primary gap is partly a provenance-labeling difference (REA's agent read minified files through its own `inspect-file-strings` windows; Lite's agent fell back to `cat`). On the secondary measure the gap is 0.5. Both tools' web analyzers failed on the vendor bundle.
- A5: Lite's wrappers extract MSI and NSIS where REA cannot, but Lite could not read the NSIS script, could not unpack UPX, and a truncated EAR broke its extractor.
- Java EE, WebLogic/WebSphere, and .NET config samples were built by the test author, not real bank apps.
- Calls and bytes were stated only approximately in result files.

**Lite defects found (fix list):**
- `java_decompile`/`java_members`/`java_strings` fail to find the MDB class `PaymentListenerMDB`.
- `ibm-web-ext.xml` unclassified; `ibm-application-bnd.xml` empty; annotation values not read; passwords masked with no opt-in.
- `web_secrets` and `web_constants` return nothing on a config file with a key and analytics ID; `web_routes` omits the default route; `web_libs` misses Backbone and misreports versions; `web_endpoints` fails to parse vendor bundles.
- No UPX unpack; no recovery of ZIP files without an end-of-central-directory record; NSIS script not readable.
- `identify` gives an "MSVC CRT" hint for a MinGW binary; `diec` reports a vague compiler; `native_strings` truncates; large JSON output from `pe_info`; BrokenPipe on piped CLI output; no PE build timestamp.

**What REA is missing on the same set:** no config or descriptor reader, no managed decompiler command, no MSI/NSIS/UPX support, no PE header fields (subsystem, timestamp, entry point), a JavaScript analyzer that returned nothing on the web bundle, enum values shown only as numbers, stripped `main` not found, and 75–130 s per Ghidra call.

**The decision this leaves (needs the user):**
1. Follow the gate as written: vendor REA's platform (about 905,000 lines to understand) and stop the Lite route.
2. Treat the failures as a defect list: fix the items above, then re-test only the three failing areas on a new question set written by a different author. This departs from the pre-registered rule and is only acceptable if the user explicitly chooses it.

## 10. Gate 0 second result and final status (2026-12-29)

**Second Gate 0 (held-out set 3, 48 questions, different author; validation/54):** the pre-registered rule ("stop and vendor REA if Lite trails REA by more than one question in any area") was **not triggered under either measure**. Secondary: Lite 45.0, REA 45.0 (margin 0 in B1, B2, B3). Primary: Lite 26.5, REA 9.0 (margins +8.5, +2.0, +7.0). Caveat from the same report: the primary gap partly reflects how much each side's answers relied on helper reads, and assisted labels were self-reported. This is the "fix the defects, then re-test on a new set by a different author" path chosen after section 9 failed; it was a departure from the written rule that the user approved.

**Final status (see docs/FINAL-VERDICT.md, docs/EVIDENCE-SUMMARY.md):**
- Conversion runs 1 and 2 passed their bars (recall 92.6% and 93.0%, spot checks 20/20; validation/50, 52).
- Six difftest slices found and fixed defects in rounds 4-11 (validation/60-75); masking leak rates were measured and are not zero (best effort).
- Size: 12,729 Python and 1,143 Node production lines against the 9,000 target (docs/SIZE-AUDIT.md); 79 tools.
- Not built: reconstruction verification, evidence ledger, process capture (32 of the 38 not-covered parity-matrix tools).
- Not tested: any real bank application.
