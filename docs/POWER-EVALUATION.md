# Lite vs REA: capability and power evaluation

Date 2026-12-29. Independent audit; no code changed, no analyses run (counts and report reading only). Companion data: `docs/parity-matrix-final.tsv` (293 REA rows plus Lite-only rows). Every figure cites a validation report or a count command; "(unverified)" marks what I could not confirm from the repo. "validation/NN" = `validation/NN-*.md`.

Bottom line: the evidence supports "Lite equals or beats REA on the static comprehension slice a non-mainframe bank conversion uses (native PE/ELF facts, .NET, Java EE, installers, config/SQL/scripts)". It does not support "just as powerful as the original" in general: Lite has no behavioural verification, process capture, evidence ledger, live capture or debugger, and every measurement is on synthetic or public corpora, with the defects found by the comparison itself then fixed by the Lite team.

## 1. Where REA's 905K lines go

Counting method (all under `/home/user/morluto/rea`):
- Production = `src/**/*.ts|tsx`, excluding `*.test.*`, `*.spec.*`, `*.fixture*`, `*.d.ts`: `find src -type f \( -name '*.ts' -o -name '*.tsx' \) ! -name '*.d.ts' | grep -vE '\.(test|spec)\.|\.fixture' | xargs cat | wc -l` gives **904,940** (this reproduces the "about 905,000" figure; no generated code of note: only `src/generatedPackageMetadata.ts` and `src/domain/managed/wpfBamlKnownTypes.ts` match generated markers; `grep -rlE '@generated|AUTO-GENERATED'`).
- Not production, excluded: colocated tests 752,386 lines, fixtures 28,347, `tests/` 891,178, `docs/` 405,815 (Markdown), `scripts/` 139,588 (build/CI tooling), `website/` 2,930. Out-of-`src` runtime code: `bridge/` 24,309 (Java/Python Ghidra, IDA, Hopper bridges), `native/` 5,822, `third_party/` vendored (not counted).
- Density: 864,206 non-blank lines (95.5%), 2,347 comment-only lines; 30.2 MB, 33 bytes per line. Lite: 59 bytes per line (758 KB over 12,751 Python lines), 195 of its lines exceed 160 characters vs 3,245 of REA's.

Classification is by directory (`src/<dir>` and, for `domain/application/native/artifacts/browser/process`, by feature subdirectory); 28,828 loose top-level files in `src/domain` and `src/application` were classified by file-name keyword (regex; error band about 10%, unverified). Script: counts per directory are reproducible with the `find ... | xargs cat | wc -l` pattern above.

| # | Area | Lines | % of 905K | Bank-relevant? | Basis |
|---|---|---|---|---|---|
| 1 | Core runtime, CLI, MCP server, contracts, config, multi-client setup/update (Claude, Gemini, Qwen, Goose etc.) | 136,089 | 15.0 | partly (est. 45K) | `src/cli` 25.6K, `server` 13.6K, `contracts` 20.8K, `composition`, `config`, `resources` 8.4K plus ~25K of client-setup files; framework directories alone: 88,019 |
| 2 | Evidence ledger, unknowns, bundles, reconstruction verification | 17,137 | 1.9 | yes (all) | `application/investigation` 2.5K; reconstruction* files 5.9K; evidence 5.7K |
| 3 | Native analysis (Ghidra-facing services, ELF/PE/DWARF/hardening parsers, decompile export) | 101,153 | 11.2 | yes (est. 70K) | `native/elf` 10.5K, `native/pe` 5.2K, `application/binary*` 12.5K, `domain/native` 24.9K |
| 4 | Provider adapters: Ghidra, Hopper, IDA, Cutter, Rizin, JEB, Kuna | 51,857 | 5.7 | Ghidra only: 24,447 | `src/ghidra` 24.4K; others 37.3K |
| 5 | Apple (Mach-O, bundles, pkg, plist, Hopper) | 40,381 | 4.5 | no | `domain/apple` 18K, `hopper` 9.7K, `artifacts/apple` 3.6K |
| 6 | Android (adb, APK, apktool, signing, Flutter, Harmony) | 27,436 | 3.0 | no | `adb` 6.4K, `android` 6.2K |
| 7 | Dynamic: process capture, gdb, Frida, pwntools, pcap/tshark, signal decoding | 46,560 | 5.1 | partly (est. 37K: process capture 31.5K, pcap 5.6K) | `process` 18.4K + `domain/process` 4.5K; `gdb` 2.7K; `frida` 3K |
| 8 | Game engines, GPU assets, LabVIEW, ML model files | 20,694 | 2.3 | no | `il2cpp` 5.4K, `gpu` 4.9K, `model` 4.7K |
| 9 | Managed: .NET, Java/JVM, NuGet, Python bytecode | 31,831 | 3.5 | yes (26.9K excl. Python) | `dotnet` 6.7K, `domain/managed` 14.2K |
| 10 | Web / JavaScript / Electron / live browser / WASM / V8 | 170,947 | 18.9 | partly (est. 60K of which static JS analysis 99K, live browser 40.6K) | `domain/javascript` 72.3K, `application/javascript` 17.9K, `browser` 40.6K |
| 11 | Firmware, UEFI, ROM headers, EVM, Erlang, Rust, Go | 57,084 | 6.3 | no | `domain/firmware` 29.2K, `uefi` 6.5K, `firmware` 4.8K |
| 12 | Agent-environment capture and "analysis views" (app state, write simulation) | 61,466 | 6.8 | marginal (est. 15K with area 13) | `domain/analysisView` 49.9K, `application/environment` 9.8K |
| 13 | Desktop-application build, export, capture | 43,789 | 4.8 | marginal | `desktop` 8.4K, `domain/desktop` 23.9K, `application/desktop` 11.5K |
| 14 | Artifact/archive formats, inventory, release exposure, sqlite, tar, deb, OCI | 66,521 | 7.4 | partly (est. 30K) | `artifacts` 28.5K, `domain/formatMetadata`, `compression` |
| 15 | YARA | 3,167 | 0.4 | yes | `yara` 2.8K |
| - | Unclassified loose files (ROM headers, SWF, uImage, client settings, updaters) | 28,828 | 3.2 | mostly no | keyword remainder |
| | **Total production** | **904,940** | 100 | | |

Relevant core for a non-mainframe bank (Windows thick clients, .NET, Java EE, installers, web front ends, config, batch):

| Slice | Est. lines | Reasoning |
|---|---|---|
| Framework a comparable product needs (MCP/CLI, schemas, budgets) | 45,000 | half of area 1; client-config writers for 10+ AI clients, doctor, updater are not needed |
| Evidence/verification | 17,000 | all of area 2 if audit trail is required |
| Native (PE, ELF, Ghidra export, hardening, DWARF) | 70,000 | 70% of area 3; Mach-O/MIPS/DOS parts excluded |
| Ghidra adapter | 24,400 | `src/ghidra` |
| Managed (.NET, Java) | 26,900 | area 9 less Python |
| Web/JS static analysis plus some live capture | 60,000 | 25% of JS semantic code (bundles, endpoints, secrets) plus half of live browser; widest uncertainty |
| Process/pcap capture | 37,000 | behavioural verification |
| Artifacts, archives, release exposure | 30,000 | half of area 14 |
| Environment/desktop/YARA/sqlite | 21,000 | marginal |
| **Relevant core** | **about 330,000 (range 250,000 to 420,000)** | about 36% of 905K |
| Not relevant (Apple, Android, firmware, games, other adapters, exotic formats, client setup) | about 575,000 | about 64% |

Cross-check from the tool side: of REA's 293 tools, 145 were triaged DROP (validation/07a, 07b) and 8 more have no meaning outside REA (docs/parity-matrix-final.tsv): 153 (52%) are not applicable to a bank estate. Only 35 tools rate "high" relevance, 54 "medium", 64 "low", 140 "none".

So the owner's "few hundred thousand lines" expectation matches REA's own relevant core (about 330K). It describes REA restricted to the bank's needs, not what a purpose-built replacement of the same depth would need (section 6).

## 2. Capability matrix

Full table: `docs/parity-matrix-final.tsv` (293 REA rows plus 12 Lite-only groups; columns: REA tool, family, triage verdict, Lite equivalent, final status, evidence level, citation, bank relevance, reason, status in validation/30). Updated from validation/30 for rounds 3-12: `elf_info`, `strings_scan`, `net_metadata`, `archive_list`, `script_secrets`, `config_read`, `archive_resources`, `msi_dump`, `native_decompile_all/batch`, rename/define-type write tools.

Counts over the 293 rows:

| Status | Rows | Of which "high" relevance |
|---|---|---|
| NOT-APPLICABLE (dropped or REA plumbing) | 153 | 0 |
| NOT-BUILT in Lite | 67 | 3 (capture_process_scenario, compare_process_captures, verify_reconstruction) |
| PARITY-BY-DESIGN-UNMEASURED | 43 | 6 |
| PARITY-MEASURED | 20 | 18 |
| LITE-AHEAD | 9 | 8 |
| REA-AHEAD (measured or by feature) | 1 | 0 (inspect_pe_certificates, medium) |

| Evidence level | Rows |
|---|---|
| MEASURED-H2H (difftest, same input to both plus independent oracle: validation/60-72) | 19 |
| MEASURED-HELDOUT (held-out question sets, validation/32, 54) | 10 |
| OWN-TESTS-ONLY (Lite spikes or tests, REA not run on the same set) | 30 |
| UNTESTED | 14 |
| NOT-BUILT | 67 |
| NOT-APPLICABLE | 153 |

Of the 148 non-dropped REA tools: 72 (49%) have a Lite equivalent, 67 (45%) do not, 1 is only partly covered (certificates), 8 are REA-internal. Of the 35 high-relevance tools, 32 (91%) are covered. Of the 54 medium-relevance tools, 24 are covered and 29 are not built. Roughly 28 of Lite's 79 tools have no REA counterpart at all (config, SQL, scripts, scheduler, MSI tables, descriptors, Office/Access, capa/FLOSS; unverified count), so tool counts understate Lite and flatter REA on breadth.

Evidence-level caveat: "PARITY-MEASURED" for the Ghidra-based native tools rests on held-out question sets where both tools ran the same engine (validation/32 A1 and A4), not on per-tool difftests; per-function numbers are in the TSV citation column.

## 3. What REA can do that Lite cannot, ranked by value for bank conversion

REA does NOT have symbolic execution, obfuscation handling, InstallShield/Inno decoding or emulation (grep over `src`: 0 hits for installshield/innosetup/nsis outside Ghidra tests and release-exposure tests; "symbolic" matches are JavaScript symbolic bindings; `grep -rliE "installshield|innosetup|nsis" src --include=*.ts`). Those are gaps in both tools (table 3b).

3a. REA-ahead or REA-only:

| Rank | Capability (REA tools) | Why it matters | Would a bank conversion hit it? | Effort for Lite (lines) and basis | Recommendation |
|---|---|---|---|---|---|
| 1 | Behavioural verification: `capture_process_scenario`, `compare_process_captures`, `verify_reconstruction`, obligation/coverage ledger | Only an automated check that the rewrite behaves like the legacy app closes the loop; today golden vectors are built by hand (docs/FINAL-VERDICT; docs/KNOWN-LIMITS #10) | Certain: every converted batch job or calculation | 1,500-2,500. Basis: REA capture 7.7K, reconstruction 5.9K, comparison files; Lite's native modules run at about 3-8% of REA lines for measured-equal output (e.g. `pe.py` 332 vs REA `native/pe` 5.2K) | Build a thin differential harness (not a port): run legacy and rewrite on the same inputs in a sandbox, typed diff with tolerances. Use REA's capture as optional external until built |
| 2 | Evidence ledger, signed/atomic bundles, unknown registry (10 tools) | Audit trail and hand-off between analysts; regulators ask "what did you see" | Likely for an audited bank | 400-1,200. Basis: REA `application/investigation` 2.5K plus evidence files 5.7K; Lite already has per-call evidence ids and `partial_reasons` | Build minimal (hash-chained JSONL, export/import, unknowns); skip the revision-conflict machinery |
| 3 | Disassembly: `procedure_assembly`, `read_function_instructions`, `inspect_native_instruction`, mnemonic/byte search | Needed when the decompiler fails on hand-assembly, VB6 stubs, thunks | Yes for old native clients | 100-250. Basis: Ghidra listing via pyghidra; `native.py` is 757 lines for 11 operations | Build |
| 4 | Authenticode certificate chain (`inspect_pe_certificates`) | Provenance of third-party DLLs; tamper evidence | Sometimes | 150-400 (ASN.1 parse) or 60-100 as `osslsigncode` wrapper | Build as wrapper |
| 5 | Live browser capture and web execution (6 tools, REA `browser` 40.6K) | Records what a legacy web UI does at runtime | Only for JS-heavy front ends; server-rendered JSP/ASP is static | 500-900 (Playwright wrapper). REA's own versions are mostly unvalidated (validation/03) | Use REA optionally; skip unless estate needs it |
| 6 | Packet capture (`inspect_pcap_capture`) | Wire protocol of legacy client/server | Sometimes | 100-200 (tshark wrapper, wrapfw pattern) | Build as wrapper if asked |
| 7 | Artifact diff/cluster (`compare_artifacts`, `cluster_artifacts`), `inspect_desktop_application` | Release-tree comparison, installed directory triage | Yes for version diff | 100-300 (`diff -r` plus hashes via wrapfw) | Build as wrapper |
| 8 | Debugger/instrumentation: gdb (4), Frida (9), Rizin debug (4) | Dynamic characterisation | Rarely (Windows clients; prod injection not acceptable) | 600-1,500 for debugger sessions; Lite has supervision `sup.py` 394 lines | Use REA externally in a sandbox; skip |
| 9 | Windows analysis host, scale (REA `src/windows`; Lite is Linux x86-64 only: docs/KNOWN-LIMITS #14; Lite calls median 0.29 s vs 0.07 s and 8 timeouts vs 4 at 300 s: validation/63) | Bank analysts and legacy binaries live on Windows; big binaries | Likely | 600-1,200 (Job Objects supervision) | Build only if analysis must run on Windows; static analysis runs fine on a Linux host |
| 10 | `.NET` BAML (`inspect_baml`), protobuf descriptors, managed/native boundary join | WPF UI structure | WPF estates | 300-600 | Skip until an estate needs it |
| 11 | Apple, Android, adb, firmware, UEFI, games, GPU, LabVIEW, EVM, Rust/Go, desktop build computers (153 rows) | none for a non-mainframe bank | No | n/a | Skip |

3b. Neither tool does it, but a bank will hit it:

| Gap | Evidence | Lines (basis) | Recommendation |
|---|---|---|---|
| Inno Setup file list | validation/62: detection only; slice 1: 0 of 568 entries; held-out 3 B1-12 scored 0 vs REA 1.0 (validation/54) | 150-300 (`innoextract` wrapper) | Build |
| InstallShield | parser written blind, never tested (docs/KNOWN-LIMITS #7); REA 0 hits | 150-400 (`unshield` wrapper) | Build and test on a vendor-built sample |
| COBOL/mainframe | docs/KNOWN-LIMITS #6 | not costed here | out of scope; separate track |
| Python/VBScript/Ruby/php scripts, PL/SQL ASTs | docs/KNOWN-LIMITS #6, #12 (regex-level) | 800-2,000 | Build parsers selectively |
| Symbolic execution, obfuscation handling, emulation | none in REA; Lite has `floss` (bounded emulation), `capa`, `diec` wrappers | n/a | Skip |

## 4. Where Lite is better or equal (measured)

| Area | Measurement | Source |
|---|---|---|
| Strings of any file | recall 0.999 vs REA 0.984 (slice 2); ELF .9986 vs .991 (slice 1); median output 2,097 vs 8,269 bytes per call (slice 5) | validation/63, 60, 70 |
| PE header and version facts | corrected recall .948 / precision .989 vs REA .21 / 1.0 (slice 1); 1.00 vs .22 (slice 2). REA exposes digests only | validation/60, 63 |
| Sections and entry | Lite 1.00/1.00 vs REA .935/1.00; REA fails arm64 PE (0 of 6 sections) | validation/63, 60 |
| ELF header, dynamic NEEDED, exports, imports | after round 4 `elf_info`: sections/entry/imports/exports 1.00 (slice 2); before it Lite had no operation (validation/60: REA 5,567/5,567 exports); descriptors .8075 strict (.988 excl. disclosed skips) vs REA 1.00 on ELF and .NET only | validation/62, 63 |
| .NET metadata after round 4 | types/methods 1.00/1.00 vs REA 1.00/1.00 (slice 2); before: Lite .56/.61 (silent 5,000-item cap); assembly refs 1.00 vs .89 | validation/61, 63 |
| Installers (MSI, NSIS, 7z-SFX) | entries 1,253/1,253 vs REA 0/1,368 (REA: root bytes only, MSI unsupported); MSI operations .96 | validation/60, 63 |
| Archives, depth 0 / nested | depth 0 .997 vs .963; all depths both about .49; with `depth=4` Lite lists 91,153 of 91,155 | validation/63, 65 |
| Config, descriptors, SQL, scripts, scheduler | REA has strings only (structure recall 0). Lite: XML .993, TOML/YAML/INI/.env 1.000, properties .991 (slice 5); text definitions .945 (SQL .90); web.xml/application.xml about 100% on 7 archives | validation/70, 63, 61 |
| Honesty flags | `partial_reasons` since round 4; slice 3: Lite 0 true silent loss under mutation vs REA 1 (10 bundle facts lost) | validation/62, 65 |
| Masking | REA has none: its raw strings expose 184 of 193 secret spans (95%). Lite standard leaks 32/193 (slice 6), strict 1/193 after round 12 but in-sample and optimistic | validation/72, 79 |
| Output size | median 6,759 vs 17,755 bytes (slice 2); p90 10,475 vs 2,195,331 | validation/63 |
| Held-out Q&A | set 2: Lite 91/110 vs REA 82 (primary), 101 vs 104 (secondary); set 3: 45.0 vs 45.0 of 48 (secondary), 26.5 vs 9.0 (primary) | validation/32, 54 |
| Conversion runs | recall 92.6% and 93.0%, 20/20 spot checks each; REA not run (end-to-end) | validation/50, 52 |

Where REA measured ahead: held-out 2 primary A5 installers (Lite 58.3% vs REA 72.2%) and A6 web (63.9% vs 100%); .NET managed strings .947 vs 1.00 (one decompiler crash, slice 2); ELF descriptors .8075 vs 1.00; Perl subs .782 before round 9 fix; Go/C++ matching; latency (0.07 s vs 0.29 s median) and large-binary timeouts (8 vs 4).

## 5. Verdict by capability family

| Family | Verdict | Basis |
|---|---|---|
| Native decompile, xrefs, functions, call graph | PARITY-MEASURED (same Ghidra engine) | validation/32 A1 15.5/16 vs 16/16, A4 20/21 vs 19/21 (primary); validation/60 function address recall .992 vs .991. Call graph untested (validation/14) |
| Native facts without Ghidra (PE/ELF headers, sections, imports, strings) | LITE-AHEAD | validation/60, 63 |
| Native editing (rename, comment, types) and bulk export | PARITY-BY-DESIGN-UNMEASURED | validation/41; REA edits lost without checkpoint dir |
| Cross-build matching and diff (native, .NET, Java) | PARITY-BY-DESIGN-UNMEASURED | validation/25: 13/13 and 12/12 self-graded; REA not run on the set |
| .NET | PARITY-MEASURED | validation/63; held-out A2 16/17 vs 16/17 secondary, 16 vs 8 primary |
| Java / Java EE | PARITY-MEASURED (classes, descriptors LITE-AHEAD) | validation/63, 61; A3 17.5 vs 20 secondary |
| Installers: MSI, NSIS, SFX | LITE-AHEAD | validation/60 |
| Installers: Inno, InstallShield | NOT-BUILT (both tools) | docs/KNOWN-LIMITS #7 |
| Config, descriptors, SQL, scripts, scheduler | LITE-AHEAD (REA none), regex-level depth | validation/63, 70; docs/KNOWN-LIMITS #12 |
| Web / JS static | REA-AHEAD on breadth (REA 99K lines of JS semantics, mostly unvalidated); measured near tie | validation/32 A6 secondary 97.2% vs 100%; validation/54 B2 tie; endpoint recall about 0 on real bundles in both (docs/KNOWN-LIMITS #11) |
| Live web/Electron capture, browser | NOT-BUILT | validation/30 |
| Process capture, behavioural compare, reconstruction verification | NOT-BUILT | validation/30; docs/FINAL-VERDICT |
| Evidence ledger and unknowns | NOT-BUILT (per-call evidence only) | validation/30 |
| Debugger, Frida, emulation, symbolic | NOT-BUILT; not in REA either for symbolic | table 3a |
| YARA | PARITY-BY-DESIGN-UNMEASURED; capa, FLOSS LITE-ONLY | validation/24 |
| Certificates/signing | REA-AHEAD | `pe_info` reports presence only |
| Secret masking, hostile-input defence | LITE-AHEAD vs none, but best effort | validation/72, 74, 79 |
| Mobile, Apple, firmware, games, desktop builds | NOT-BUILT, deliberately | 153 N/A rows |
| Platform and scale (Windows host, big binaries, latency) | REA-AHEAD | docs/KNOWN-LIMITS #4, #14 |

Overall statement the evidence supports: for the static comprehension of a non-mainframe bank estate, Lite is at measured parity with REA or ahead on most families, and ahead where REA has no tool (config, SQL, scripts, installers). It is not at parity on the dynamic and verification half of REA (process capture, reconstruction verification, ledger, live capture, debugger), on web/JS depth, on certificate parsing, or on platform and scale. It cannot be called "just as powerful" without qualification. It can be called "sufficient for static specification extraction on approved pilot applications", which is what docs/FINAL-VERDICT already says.

Evidence needed to claim full parity on the bank-relevant slice:
1. One real, approved bank application (or a vendor-grade sample set including real MSVC/VB6/Delphi binaries, WebLogic/WebSphere EARs, InstallShield and Inno installers) scored by a party who did not write the tools.
2. A third conversion run after rounds 4-12 (none since round 3: docs/EVIDENCE-SUMMARY sec 4), with REA run end to end on the same mock for a same-task comparison (REA was never run end to end).
3. Per-tool difftests for the 30 OWN-TESTS-ONLY and 14 UNTESTED rows (native_diff, native_match, native_trace, dossier, callgraph, write path) with REA run on the same inputs.
4. Strict-mode masking on an unseen corpus and on real decompile output.
5. Behavioural verification built and difftested (below).

Costed plan to close the gaps that matter (line counts are Lite lines including tests; time in fix-round equivalents of about 400 lines each: rounds 4-11 added 3,083 lines in 8 rounds; calendar time per round is unverified):

| Step | Item | Lines | Rounds | Validate with the same difftest method |
|---|---|---|---|---|
| 1 | Differential harness: sandboxed run capture (exit code, stdout, files written), typed compare with tolerance, claim verifier | 1,500-2,500 | 4-6 | 10 paired programs with 20 seeded behaviour deltas (rounding, dates, encodings, file layouts) plus 10 identical pairs; bars: all seeded deltas found, 0 false "same", at most 2% spurious deltas; run REA `capture_process_scenario`/`compare_process_captures` on the same scenarios as comparison |
| 2 | Inno and InstallShield decode (wrappers) | 300-700 | 1-2 | Installers built from known scripts (answer key = build script, 20 each); entry recall at least 0.95 vs `innoextract`/`unshield` listings; compare REA (expected 0) |
| 3 | Disassembly, Authenticode chain, artifact diff, pcap wrappers | 450-1,100 | 1-3 | 100 PEs vs objdump/osslsigncode oracles; 2 release trees vs `diff -r`; capture vs `capinfos` |
| 4 | Minimal evidence ledger (hash chain, export/import, unknowns) | 400-1,200 | 1-3 | tamper tests (flip a byte: must be detected 100%), round-trip across hosts |
| 5 | Windows host support, scale hardening | 600-1,200 | 2-3 | same binaries on both hosts; 50 MB+ binary, call timeout rate vs REA |
| 6 | Live web capture (Playwright wrapper) | 500-900 | 2 | only if the estate has SPAs; compare against HAR oracle of a scripted scenario |
| | **Total** | **about 3,750-6,800** | | Lite would end at about 17-21K lines, still about 2% of REA |

## 6. What the line count does and does not mean

- 13,872 Lite lines (12,729 Python + 1,143 Node, validation docs/SIZE-AUDIT) against 904,940 REA production lines is 1.5% by lines and 2.9% by bytes (0.88 MB vs 30.2 MB), because Lite's lines are 1.8 times wider (59 vs 33 bytes per line; 667 Lite lines exceed 160 characters).
- It is not like-for-like. 52% of REA's tools (153 of 293) serve platforms a bank estate does not have; the bank-relevant REA slice is about 330K lines (range 250-420K), so Lite is about 4% of the relevant core. About 45% of REA's relevant tools have no Lite equivalent (67 of 148).
- REA spends 15% on its own framework (multi-client setup, contracts, schemas) and carries 0.83 test lines per production line (752K colocated tests) against Lite's 0.34 (4,322 test lines in `tests/*.py`; Lite also has fixture directories not counted). Lite's smaller size partly reflects less test surface and lighter contracts.
- Both lean on external engines: Ghidra for native, ilspycmd, Vineflower, 7-Zip, msiinfo, Wakaru. Lite's 13K is glue, format parsers, honesty flags and masking on top of millions of lines of engines. That is a real design saving, not magic; it also inherits the engines' limits (Go heuristics, Kotlin synthetics: validation/65).
- Narrower, not equal: Lite is not a superset of REA (docs/SIZE-AUDIT sec 3). It wins by choosing the slice (config/SQL/installers) REA ignores and by implementing the slice it shares with honesty flags. The risks that Lite is simply narrower and that the benchmark flatters it are real: the comparison corpora and held-out sets were built by the same project; each slice found new defect classes (masking: 13, then 8), so the defect space was not exhausted (validation/72); fixes were made after seeing the oracle results; nothing was tested on a real bank application; strict-mode masking was tuned in-sample.
- Defensible one-line claim: "Lite delivers measured parity or better on the static analysis a bank conversion needs, at about 4% of REA's relevant code, and does not yet do behavioural verification, which is the half of the job that decides whether a rewrite is correct."
