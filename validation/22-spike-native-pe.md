# 22 - SPIKE: can Lite's native gaps be closed with small code, including real PE support?

Builder: native-PE spike agent. Date: 2026-12-21. Code: `/home/user/demo/lite-prototype-spikes/native/native_managed/` (copy of `lite-prototype`; the original and `/home/user/morluto/*` were not modified, git was not run).
Test material, ground truth, harness and raw results: `/home/user/demo/lite-prototype-spikes/native/pe/` (`GROUND_TRUTH.md` written from source BEFORE any Lite/REA run on PE code questions, `spec.py` = pre-registered checks, `evalpe_lite.py`, `evalpe_rea.py`, `out/*.json`, `out/rea_raw/*`, `src/`, `bin/`, `elf/`).
No target was executed (static analysis only). Machine was shared with other agents (load average 10-14), so wall-clock numbers are pessimistic for both tools.

## 0. Verdict: FEASIBLE WITH CAVEATS
Every gap named in the question was closed with 487 new lines (452 non-blank non-comment; limit 600), including a PE reader Lite did not have. On 48 PE questions over 18 PE files Lite answered 47 (the one miss is a ground-truth flaw, section 4) and REA 38; Lite used 117 KB / 63 calls, REA 704 KB / 81 calls (REA's CLI re-imports Ghidra on every call; its structure parsers are fast). The caveats are about what was NOT proven: no real MSVC-built or VB6 binary, no Windows host, stripped-`main` recovery for the MSVC CRT is a guess that was never exercised, and Lite as built is POSIX-only (unix-socket daemon, `fcntl`). Details in section 7.

## 1. Pre-registered success criteria (copied verbatim)
(1) <= 600 lines of new non-test code; (2) decompile at ANY address: if no function exists there, create one (with a clear limitation note that the boundary was inferred), decompile, and report honestly; (3) C++ qualified-name resolution using Ghidra's demangler/namespace info with an explicit ambiguity error listing candidates; (4) fix the dot-directory cache path bug at its root; (5) PE: build >= 3 PE test programs of realistic legacy style (install mingw-w64 via apt or another legitimate source; if truly unavailable, obtain small real PE binaries from open-source packages on NuGet/PyPI/Maven and say so), at -O0/-O2, stripped/unstripped where PE allows, 32-bit and 64-bit, one MSVC-style CRT-free or console app if possible, one Delphi/VB6-like if you can obtain a real sample (do not fabricate); then run Lite's native tools (functions, decompile, xrefs, strings, constants, imports/exports, resources/version info, section table) on them and score answers against ground truth you wrote BEFORE running tools; (6) PE specifics: imports/exports table, resources and version info, .NET PE detection (route to managed tools), packed/compressed detection hint, Authenticode presence flag; (7) compare against REA on the same PE files (REA copy at /home/user/morluto/rea-eval-native; REA calls Windows Ghidra support experimental: verify what really happens); (8) a quick portability test of stripped-main/entry recovery on at least one non-glibc target (e.g. a musl-static or MinGW PE binary) and an ARM or 32-bit x86 ELF if a cross-compiler is available.

## 2. Criterion scorecard
| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | <= 600 new non-test lines | MET: 487 added lines, 452 non-blank non-comment (`native.py` +210, new `pe.py` 250, `common.py` +18, `identify.py` +5, `tools.py` +4). Lite total 2,253 lines (was 1,796). Harness/specs (`evalpe_*.py`, `spec.py`) are test code and not counted. | `difflib` count over `lite/*.py` against the original |
| 2 | Decompile at any address | MET. Original: `not_in_function` for 5/5 probed addresses of `accts_O2_stripped` (0x101570/80, 0x1015f0, 0x101600, 0x101610). Spike: 5/5 decompiled, e.g. 0x1015f0 -> `return 0x136;` (310 bps, matches the earlier hand-decoded `mov eax,0x136; ret`); result summary says `[function boundary INFERRED]` and the limitation text says the start/end are inferred from code flow, not symbols or unwind data; later results in that session also list the created functions. Data addresses are refused (`not_code`: non-executable block `.rodata`; unmapped memory). Created functions are session-only (never saved). Limit: x86 decodes almost any bytes, so a bad address inside executable memory can yield a plausible-looking junk function; the limitation text says so. | `pe/vslot.py`, run on `/home/user/eval/heldout/native/bin/accts_O2_stripped` (a binary only; no source or answers were read). Original: `0x101570 ERROR not_in_function` (same for the other 4). Spike: `0x101570 return 5;`, `0x101580 return &DAT_00102004;`, `0x1015f0 return 0x136;`, `0x101600 return &DAT_0010200c;`, `0x101610 return;`; `0x102004` -> `not_code (.rodata)`, `0x300000` -> `not_code (unmapped)` |
| 3 | C++ qualified names + ambiguity error | MET on `accts64_O0.exe` (g++/MinGW, Itanium names): `monthlyFee` -> `ambiguous_name` listing `Account::monthlyFee`, `Checking::monthlyFee`, `Savings::monthlyFee`, `Premium::monthlyFee` with address and signature; `Premium::monthlyFee` and `Checking::monthlyFee` resolve and decompile to 1100/100000/25 and 150000/800; `Foo::monthlyFee` -> clean `symbol_not_found`. `native_functions` now shows a `qualified` field and filters on it. REA: `monthlyFee` -> error "Unknown Ghidra procedure name" (no candidate list); qualified names work. MSVC-mangled names were NOT tested (the MSVC-ABI test binary is stripped of symbols). | A1-A4 below |
| 4 | Dot-directory cache bug at its root | MET. Root cause (read from Ghidra source, then reproduced): `GhidraURL.checkValidProjectPath` runs `NamingUtilities.checkName` on EVERY element of the project path and rejects any element starting with `.` or with characters outside `A-Za-z0-9.-=@ _()[]~`; JPype also resolves symlinks before Ghidra sees the path, so a symlink alias does not help (tried, failed). Fix: Ghidra projects live in a physically clean directory: `LITE_HOME/ghidra` when every element passes, else `~/lite-ghidra-cache/<hash of LITE_HOME>`, else `/tmp/lite-ghidra-<uid>-<hash>` (mode 0700). Verified with the unset default `LITE_HOME=~/.cache/rea-lite`: import and `native_info` succeed (before: `ghidra_import_failed`, reproduced on the unmodified path first). Cost: with a dotted home the cache is split over two directories. | `ghidra_root()` in `common.py` |
| 5 | >= 3 realistic PE programs, scored against pre-written GT | MET: see section 3 (11 mingw/clang programs + 2 real third-party PEs + UPX + signed variants; 18 PE files). | |
| 6 | PE specifics | MET for imports, exports (incl. ordinal-only), resources/version/string table/RCDATA, .NET routing, UPX hint, Authenticode presence, section table, hardening flags, PDB path, TLS, overlay; see section 5. | |
| 7 | REA comparison | DONE: section 5. REA does analyse PE through Ghidra on this Linux host; its Windows host support is documented "experimental" and could NOT be tested (no Windows machine). | |
| 8 | Portability of main recovery | MET: 5/5 stripped static or PIE ELFs recovered `main` (baseline: 1/5), see section 6. Also the MinGW PE CRT variant (3/3, section 3). | |

## 3. PE test material and ground truth
All built here (`pe/src`, `pe/bin`); GT facts were derived from the source or from independent tools (`objdump -h/-p` for section tables, exports, imports, DLL flags) and written to `pe/GROUND_TRUTH.md` before any PE code question was run.
| File | How built | Style tested |
|---|---|---|
| `fees32_O0.exe`, `fees32_O2_stripped.exe`, `fees64_O2_stripped.exe` | i686/x86_64-w64-mingw32-gcc, -O0 or -O2 -s, `windres` resources | 1998 console fee scheduler: tier table, registry read, license constant, version info, RCDATA, string table, usage/exit codes |
| `teller32_O0.exe`, `teller64_O2_stripped.exe` | `-mwindows` | Win32 GUI: WinMain + WndProc, button IDs, overdraft rule, djb2 PIN hash |
| `ratelib32.dll`, `ratelib64.dll` | `-shared`, `.def`, `--kill-at`, -O2 -s | stdcall DLL, 3 named exports + 1 ordinal-only (7), rate table, version info |
| `crtfree64_O2_stripped.exe` | mingw `-nostdlib -e start`, kernel32 only | CRT-free console app |
| `crtfree_clang_msvc64.exe` | clang `--target=x86_64-pc-windows-msvc` + `lld-link /nodefaultlib` | MSVC-ABI linker output, no Rich header, no CRT. NOT a real MSVC CRT binary |
| `accts64_O0.exe`, `accts64_O2_stripped.exe` | x86_64-w64-mingw32-g++ | C++ virtual dispatch (Itanium names) |
| `accts_msvc64.exe`, `accts_msvc32.exe` | clang msvc target, no RTTI/CRT | MSVC-ABI vftables, no symbols |
| `fees32_upx.exe` | `upx` 4.x on fees32_O2_stripped | real UPX-packed PE |
| `fees64_signed.exe` | `osslsigncode` with a throwaway self-signed cert | real Authenticode table (not trusted, only structure) |
| `Humanizer_dotnet.dll` | from the local Humanizer nupkg | .NET PE |
| `ISCC.exe`, `Compil32.exe` (Inno Setup 6.2.2) | NuGet `Tools.InnoSetup` 6.2.2, copied from the package, not modified | REAL third-party Delphi PEs (strings: "Embarcadero Delphi for Win32 compiler version 33.0"); ISCC.exe carries an Authenticode table (Compil32.exe not checked) |
VB6: NOT obtained (the only NuGet "VB6" hit is a .NET sample DLL); nothing fabricated. No real MSVC-CRT binary: no MSVC available.

### 3.1 Per-question results, Lite spike vs REA (same checks from `spec.py`; cell = verdict calls/bytes/seconds)
Checks are substring checks on tool output (decimal or hex rendering accepted), so they measure "was the fact delivered", not elegance. REA = 7.1.0 CLI one-shot (each Ghidra call re-imports). Structure questions are REA's PE parsers (fast); code questions are Ghidra in both.
| Q | File | Lite | REA |
|---|---|---|---|
| S1_sections_fees32 | fees32_O2_stripped.exe | PASS 1c/2.3KB/0s | PASS 1c/3.2KB/1s |
| S1_sections_teller64 | teller64_O2_stripped.exe | PASS 1c/2.3KB/0s | PASS 1c/3.2KB/1s |
| S1_sections_ratelib32 | ratelib32.dll | PASS 1c/2.4KB/0s | PASS 1c/3.2KB/2s |
| S1_sections_clang | crtfree_clang_msvc64.exe | PASS 1c/1.4KB/0s | PASS 1c/2.8KB/1s |
| S2_imports_fees32 | fees32_O2_stripped.exe | PASS 1c/2.2KB/0s | PASS 1c/6.5KB/1s |
| S2_imports_teller64 | teller64_O2_stripped.exe | PASS 1c/2.1KB/0s | PASS 1c/6.1KB/1s |
| S2_imports_crtfree | crtfree64_O2_stripped.exe | PASS 1c/1.3KB/0s | PASS 1c/2.9KB/1s |
| S2_imports_clang | crtfree_clang_msvc64.exe | PASS 1c/1.3KB/0s | PASS 1c/2.9KB/1s |
| S2_imports_iscc | ISCC.exe | PASS 1c/4.3KB/0s | PASS 1c/13.6KB/1s |
| S3_exports_ratelib32 | ratelib32.dll | PASS 1c/1.5KB/0s | PASS 1c/2.3KB/1s |
| S3_exports_ratelib64 | ratelib64.dll | PASS 1c/1.5KB/0s | PASS 1c/2.3KB/1s |
| S4_version_fees32 | fees32_O2_stripped.exe | PASS 1c/1.6KB/0s | FAIL 1c/5.9KB/1s |
| S4_version_ratelib | ratelib32.dll | PASS 1c/1.5KB/0s | FAIL 1c/3.7KB/1s |
| S4_version_iscc | ISCC.exe | PASS 1c/1.9KB/0s | FAIL 1c/32.0KB/1s |
| S5_resources_fees32 | fees32_O2_stripped.exe | PASS 2c/2.8KB/0s | FAIL 1c/5.9KB/1s |
| S6_authenticode_signed | fees64_signed.exe | PASS 1c/2.5KB/0s | PASS 1c/3.9KB/1s |
| S6_authenticode_unsigned | fees64_O2_stripped.exe | PASS 1c/2.4KB/0s | PASS 1c/2.0KB/1s |
| S7_packed_upx | fees32_upx.exe | PASS 1c/1.7KB/0s | FAIL 2c/8.5KB/1s |
| S7_packed_negative | fees32_O2_stripped.exe | PASS 1c/2.3KB/0s | PASS 2c/8.9KB/1s |
| S8_dotnet | Humanizer_dotnet.dll | PASS 2c/1.9KB/4s | PASS 2c/273.2KB/676s |
| S9_delphi | ISCC.exe | PASS 1c/1.8KB/0s | FAIL 1c/5.4KB/162s |
| C1_tiers_fees32_O0 | fees32_O0.exe | PASS 2c/2.9KB/22s | PASS 2c/10.2KB/60s |
| C1_tiers_fees32_O2 | fees32_O2_stripped.exe | PASS 3c/5.9KB/18s | PASS 4c/20.7KB/126s |
| C1_tiers_fees64_O2 | fees64_O2_stripped.exe | PASS 2c/3.9KB/22s | PASS 4c/22.7KB/116s |
| C2_license_fees32_O0 | fees32_O0.exe | PASS 1c/1.5KB/0s | PASS 1c/5.8KB/34s |
| C2_license_fees32_O2 | fees32_O2_stripped.exe | PASS 1c/1.8KB/0s | PASS 1c/5.8KB/27s |
| C2_license_fees64_O2 | fees64_O2_stripped.exe | PASS 1c/1.7KB/0s | PASS 1c/6.5KB/29s |
| C3_main_fees32_O0 | fees32_O0.exe | PASS 1c/2.6KB/0s | PASS 2c/7.8KB/55s |
| C3_main_fees32_O2 | fees32_O2_stripped.exe | PASS 1c/3.4KB/0s | FAIL 7c/38.2KB/246s |
| C3_main_fees64_O2 | fees64_O2_stripped.exe | PASS 1c/2.9KB/0s | FAIL 7c/43.0KB/166s |
| C4_calcfee_fees32_O2 | fees32_O2_stripped.exe | PASS 2c/4.0KB/0s | PASS 2c/10.6KB/74s |
| C4_calcfee_fees64_O2 | fees64_O2_stripped.exe | PASS 2c/3.9KB/0s | PASS 2c/11.8KB/66s |
| T1_wndproc_O0 | teller32_O0.exe | PASS 2c/4.0KB/16s | PASS 2c/12.0KB/52s |
| T1_wndproc_O2 | teller64_O2_stripped.exe | PASS 2c/4.7KB/17s | PASS 2c/13.6KB/57s |
| T2_overdraft_O0 | teller32_O0.exe | PASS 1c/1.3KB/0s | PASS 2c/9.3KB/59s |
| T3_strings_O2 | teller64_O2_stripped.exe | PASS 1c/2.3KB/0s | PASS 1c/4.9KB/26s |
| R1_table_ratelib32 | ratelib32.dll | PASS 2c/3.0KB/14s | PASS 2c/9.9KB/52s |
| R2_export_decompile | ratelib32.dll | PASS 1c/1.8KB/0s | PASS 1c/4.6KB/23s |
| R3_ordinal7 | ratelib32.dll | PASS 2c/3.1KB/0s | PASS 2c/6.7KB/23s |
| R4_libversion | ratelib64.dll | PASS 1c/1.7KB/16s | PASS 1c/4.8KB/22s |
| K1_crtfree_entry | crtfree64_O2_stripped.exe | PASS 1c/2.0KB/11s | PASS 1c/6.2KB/21s |
| K2_crtfree_clang | crtfree_clang_msvc64.exe | FAIL 1c/3.2KB/11s | FAIL 1c/5.5KB/24s |
| A1_ambiguous | accts64_O0.exe | PASS 1c/0.6KB/24s | FAIL 1c/2.9KB/45s |
| A2_premium | accts64_O0.exe | PASS 1c/1.6KB/0s | PASS 1c/5.0KB/44s |
| A3_checking | accts64_O0.exe | PASS 1c/1.6KB/0s | PASS 1c/5.1KB/42s |
| A4_notfound | accts64_O0.exe | PASS 1c/0.2KB/0s | PASS 1c/2.4KB/42s |
| A5_stripped_vslot | accts64_O2_stripped.exe | PASS 2c/3.6KB/18s | PASS 2c/11.6KB/70s |
| A6_msvc64 | accts_msvc64.exe | PASS 3c/5.2KB/11s | PASS 3c/17.9KB/77s |

Totals: Lite 47/48, 63 calls, 117 KB. REA 38/48, 81 calls, 704 KB (273 KB of it for one `analyze` on a .NET DLL, 676 s).

### 3.2 Reading the table
- REA's PE inspectors (imports, exports, certificates, overlay, hardening) are as good as Lite's and fast; Lite's advantage there is byte count only. REA does NOT decode resource payloads (its own limitation text: "payloads other than RT_GROUP_ICON remain opaque"): version strings, string table and RCDATA were not delivered (S4/S5 FAIL, 4 questions). It also says "does not identify packers" (UPX0/UPX1 appear only as raw section names) and its `analyze` did not call the Delphi exe Delphi.
- Stripped PE `main`: REA `decompile main` fails on stripped MinGW images; a 7-call chase from `entry` through the CRT did not reach the usage string (C3 O2: 2 FAIL). The unstripped 32-bit one needs `_main` (COFF underscore); with it REA passes. The ORIGINAL Lite failed all three C3 (see 3.3).
- Ambiguous C++ name: Lite lists the 4 candidates; REA errors with "Unknown ... procedure name" (no candidates).
- REA's table reads (C1/R1) return hex only; the harness decoded it with `struct` (credit given, flagged `manual`).

### 3.3 What the ORIGINAL (unmodified) Lite did on the same PE questions (subset run, `LITE_CODE` override)
4/15 passed: every PE-structure question failed (no `pe_info`), `main` could not be found in any of the 3 fees builds (32-bit: symbol is `_main`; stripped: no main), `monthlyFee` returned no ambiguity information, `Premium::monthlyFee` not found. What already worked: Ghidra imported all PEs, decompile by address, find-constant, strings, xrefs, `.NET -> not_native` routing (S8), vtable stubs on MinGW -O2 (Ghidra had made functions for them; the arbitrary-address gap only reproduced on the ELF `accts_O2_stripped`).

## 4. Ground-truth problems found and how they were handled (honest log)
1. K1/K2 (CRT-free checksum): I did not predict constant folding. First run: both FAIL because gcc -O2 folded the whole checksum. Fixed the SOURCE (`volatile` input) and rebuilt (the expectations are unchanged), recorded in `GROUND_TRUTH.md` r1. After the rebuild: gcc version PASS for both tools (decompiler prints the seed as `-0x4111`, accepted as an alternative of 0xBEEF).
2. K2 (clang build) stays FAIL for BOTH tools by the pre-registered check: clang folded the seed term into the comparison constant (`== 0x686c`, and 0x686c = checksum with seed 0, verified numerically: 0x686c + 0xEF = 0x695B). Decompiler output is faithful; the GT assumed the constants would survive. Counted as a miss; I did not move the goalposts.
3. C1 tiers: boundaries appear as N+1 (`< 0x186a1`) and bps values as hex; checks were widened to accept N+1 and hex (applied to both tools; done after seeing Lite's first outputs, so it is post hoc).
4. Real tool gap found by the run: 32-bit COFF names `main` as `_main` and stdcall as `_name@N`; `native_decompile main` failed. Fixed in `resolve()` (tries `_name`, `_name@*`).
5. Harness bugs on the REA side (hex key `bytes_hex`, wrong match regex, a `trace` parse) were found and fixed, then those REA questions re-run (C1, T1, R1, A6, S7, C3-O0); the first-run REA failures were harness faults, not REA faults. Lite had its own harness bug (C1 recipe prefix test).
6. Structure questions are partly self-graded (I wrote the PE parser and the checks); the section/export/import GT comes from `objdump`/source, version strings from the `.rc` source, so the expectations are independent of the parser, but a shared blind spot is possible.

## 5. PE specifics, REA vs Lite (what really happens)
| Item | Lite spike | REA 7.1.0 |
|---|---|---|
| Section table | `pe_info section=sections` (flags rwx, entropy, sizes) | `inspect-pe-overlay` lists sections; no entropy |
| Imports | per DLL, ordinals, delay-load | `inspect-pe-imports` (same facts, 2-3x bytes) |
| Exports | names + ordinals, ordinal-only entry 7 present, forwarders | `inspect-native-exports` same |
| Version info / string table / RCDATA | decoded (fixed version + 8 strings, ids, previews) | NOT decoded (opaque payload, hash+range only) |
| Authenticode | presence, size, type, first CN; NOT verified (flagged in limitations) | `inspect-pe-certificates`: richer (issuer, serial, DER hashes), also not verified |
| .NET PE | `identify` runtime `.NET` + hint; `native_*` refuse with `not_native` and point to `net_*` | `analyze` recognises managed (676 s, 273 KB output under load) |
| Packed | UPX identified (section names + marker + heuristics: few imports, writable high-entropy entry section); native results carry a limitation "Ghidra analysed the unpacker stub"; no unpacking | no packer identification ("does not identify packers") |
| Delphi / VB / MFC | hint by markers (`Embarcadero Delphi`, `CODE/DATA/BSS`, MSVBVM, MFC) | not identified (`analyze` ISCC.exe 162 s) |
| Hardening flags (ASLR/DEP/HiEntVA/CFG) | `hardening` list in `pe_info` | `inspect-binary-hardening` (detailed rows) |
| Ghidra on PE (x86, x86-64) | works through PyGhidra | works through headless Ghidra on this Linux host |
| Windows host | NOT tested; daemon uses unix sockets and `fcntl`: POSIX only as written | docs: "experimental Windows x64"; NOT testable here (no Windows). On Linux, REA analyses PE normally; its PE parsers are pure TypeScript so should be host independent |

## 6. Portability of stripped-main / entry recovery
New `infer_main`: (A) in the entry function and callees (depth 2), the first CALL or tail JMP preceded by a code pointer in the first argument register (RDI/X0/R0) or the last PUSH, with refs, pointers stored in referenced data (literal pools, GOT slots) and immediates; (B) PE: in a startup function that is not the entry itself, the last internal call before `exit`/`ExitProcess` (GUI subsystem -> named `WinMain`). Jump-stub `main` is resolved to its thunk target; on ARM Thumb it sets TMode and detaches a mis-attached code chunk. Everything is recorded in `recovered_functions` with a `how` string.
| Binary (port.c, -O2 -s) | Original Lite: main found | Spike: main found | main decompile has FNV constants and magic |
|---|---|---|---|
| glibc x86-64 dynamic PIE | yes | yes | yes |
| musl x86-64 static | no | yes (tail JMP + immediate) | yes |
| i686 glibc static | no | yes (via jump stub -> target) | yes |
| ARM32 glibc static (Thumb, GOT load) | no | yes (detached-chunk repair) | yes (FNV and 0x5bd674d5 = magic before the final multiply); usage string not inline (PIC data) |
| AArch64 glibc static | no | yes (adrp+add ref, stub -> target) | yes |
| MinGW PE: fees32_O0/O2_stripped, fees64_O2_stripped | no for all 3 (`_main`, stripped) | yes 3/3 (O0 by `_main`; stripped by exit-call rule) | yes (usage string and exit codes 64/65) |
| teller64_O2_stripped (GUI) | n/a | WinMain not asserted by a question; WndProc found via strings | |
Not tested: MSVC CRT (`mainCRTStartup` -> `__scrt_common_main_seh` -> `main`), Borland/Delphi startup, `wmain`/`wWinMain`, DLL entry, PowerPC/MIPS, ARM Thumb-2 PE, big-endian.

## 7. What remains unproven / risks
1. No real MSVC-linked or VB6 binary; the "MSVC-style" samples are clang+lld CRT-free. The PE `main` rule (B) was only exercised on the MinGW CRT.
2. Real bank legacy (MFC/OWL/Delphi apps, COM, large 1-50 MB binaries, installers, packed protectors beyond UPX): untested. Delphi was only tested at the structure/hint level, not decompilation (RTTI/VCL names).
3. Windows execution host: REA's "experimental" Windows support not verified; Lite as written is POSIX-only.
4. `main` inference is heuristic: a wrong guess would name a wrong function `main` (recorded with `how`, but not flagged as low confidence). The "created function at arbitrary address" feature can produce a junk function if the address is mid-instruction-stream (misaligned is refused only when inside a known instruction).
5. Packed binaries: only detection; no unpack path. A UPX file's Ghidra results are about the stub (limitation line added).
6. Resource decoding is a parser I wrote; RT_STRING, VERSION and RCDATA only (no dialogs, menus, accelerators, icon groups, bitmaps; no multi-language selection beyond flattening).
7. Timing: all wall-clock numbers were measured under load average 10-14 (other agents); Lite cold import 10-45 s per new binary, warm calls < 1 s; REA one-shot 20-250 s per Ghidra call. A fair REA time comparison would use its MCP session (not done); byte counts are not affected.
8. Scoring is substring-based and partly self-authored; sample sizes are 48 questions on ~18 files, written by one person.
9. The earlier `selftest.py native` suite still passes 11/11 on the spike (no regression on the ELF samples).

## 8. What changed in the code (index)
- `lite/pe.py` (new, 250 lines): `PE` reader class, `parse()`, `pe_info` tool (CLI + MCP appear automatically through `tools.spec`).
- `lite/native.py` (+210): `infer_main`, `Session.resolve` (qualified names, ambiguity, COFF decoration), `Session.function_at_any` (+ `read`), `native_decompile` note and summary, `qualified` in `native_functions`, packed and created-function limitations.
- `lite/common.py` (+18): `ghidra_root()` (clean project path) and `cache_dir` hook. `lite/identify.py` (+5): merges `pe.parse` hints (packed, subsystem, Authenticode presence, hardening). `lite/tools.py` (+4): registers `pe_info` and updates tool docs.

## 9. Reproduce
`export LITE_HOME=...; PY=/home/user/tools/pyg-venv/bin/python; cd pe; $PY evalpe_lite.py` (writes `out/lite_results*.json`), `python3 evalpe_rea.py [ids]` (REA CLI; slow), ELF portability: binaries in `pe/elf`. Stop the daemon (`python -m lite daemon-stop`) after editing code; a running daemon keeps the old code.
