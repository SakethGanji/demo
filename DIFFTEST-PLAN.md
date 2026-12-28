# DIFFTEST-PLAN: same input to REA and Lite, compare the outputs

Date: 2026-12-28 (UTC). Why: our other checks use questions and tests that people on our side chose. This one runs both tools on the **same large, independently chosen corpus**, extracts the same facts from each, and examines every disagreement. It also adds a third reference (standard tools such as readelf, objdump, nm, javap, unzip) so disagreements can be settled by evidence and not by opinion.

## Design

1. **Corpus** (built by an agent that does not know either tool): 150+ artifacts, not authored by us where possible. Native ELF (distro binaries and libraries, several compilers and optimization levels, stripped and unstripped, static and dynamic, C and C++), PE (open-source Windows releases, MinGW and MSVC builds, DLLs, packed), .NET assemblies (Framework and Core), Java (jar, war, ear from open-source projects, obfuscated jar), installers (MSI, NSIS, Inno), web bundles (open-source frameworks, minified and not), config and script files (SQL, shell, Perl, PowerShell, scheduler XML, Spring XML, properties). A manifest lists origin, license, sha256 and size. A fixed **oracle file** per artifact holds facts extracted with standard tools, never with REA or Lite.
2. **Operations compared**, each reduced to a normalized fact set:
   - native/PE: file type and architecture, sections, entry point, imports, exports, function list (address and name), string list, call graph edges (caller to callee), cross-references to a chosen address, `main` location, decompiled text of sampled functions (compared by called functions, referenced strings and constants, not by exact text), PE header fields (timestamp, subsystem, version resource).
   - .NET: types, methods, members, assembly references, strings, config values.
   - Java: classes, methods, annotations, descriptor key/values, archive entries (nested).
   - installers/archives: entries and sizes, install operations, registry writes, damage detection.
   - web: endpoints, routes, libraries and versions, constants (both tools are weak here, so recorded but not used in the pass/fail bars).
   - text artifacts: SQL objects, script commands, scheduler jobs and dependencies, config keys. (REA covers little of this; recorded as "Lite only".)
3. **Comparison**: for each operation and artifact, three fact sets (REA, Lite, oracle). Each fact is classified:
   - AGREE (both tools and oracle where the oracle covers it),
   - LITE-ONLY (Lite reports, REA does not),
   - REA-ONLY,
   - CONFLICT (both report, values differ).
4. **Adjudication** of every CONFLICT, and of a random sample of LITE-ONLY / REA-ONLY facts, against the oracle or source: LITE-WRONG, REA-WRONG, BOTH-WRONG, CONVENTION (both right, different representation), or UNRESOLVED (no ground truth). Each LITE-WRONG becomes a defect with a minimal reproducer.
5. **Hostile and mutation set**: every artifact in a 30-file subset is also truncated, bit-flipped and padded; both tools must either answer correctly, report partial/error honestly, or fail cleanly (no hang, no crash that loses data, no orphan process).

## Pre-registered bars (fixed before any results)

- D1 **Lite recall vs oracle**: Lite reports at least 95% of the oracle facts in the operations both tools cover (imports, exports, sections, entry, functions on unstripped builds, strings, archive entries, descriptor keys).
- D2 **Lite precision**: at most 2% of Lite facts adjudicated wrong (LITE-WRONG / all Lite facts sampled).
- D3 **Coverage vs REA**: of the facts REA reports that the oracle confirms, Lite reports at least 90% (REA-ONLY and true).
- D4 **Conflicts**: every CONFLICT adjudicated; no more than 5 LITE-WRONG classes left unfixed when the run ends, and none that silently returns wrong data with partial=false.
- D5 **Honesty**: on the mutation set, Lite never reports partial=false when the artifact is truncated or damaged in a way that loses facts (this one failed once already: truncated EXE with 0 imports).
- D6 **Robustness**: no hang beyond the time budget, no orphan processes, on both tools; differences recorded.
- D7 **Output size**: median bytes per call for Lite vs REA recorded (not a pass/fail bar).

If a bar fails, the defects are fixed and the failing operation re-run on a **new** slice of the corpus (not the same files), so fixes are not tuned to the files that exposed them.

## Rules
- The corpus builder and the adjudicators never see the tools' code; the harness builder may not edit Lite or REA.
- Both tools run on the same official Ghidra 12.2 and JDK 25; REA with Vineflower configured.
- No real bank data. Downloaded files are untrusted data and are never executed.
- Anything GitHub push protection flags is kept local.
- Results go to `validation/6x-difftest-*.md` without corpus-specific secrets.
