# DIFFTEST adjudication: native, installers, archives, mutation (repo-safe summary)


Repo-safe version: contains artifact ids and tool outputs only; no corpus file contents or secrets. Full working notes are kept locally.

Scope: categories elf (45), pe (51), installer (13), archive (3) plus all 30 mutation variants. Oracle: binutils/pefile/7z/msiinfo (see ORACLE-README). Source data: local difftest result directory (not committed). Only reproductions run: `lite pe_info` on one mutated PE; pefile/readelf/objdump/nm/msiinfo/c++filt on corpus files (no corpus file executed).
Classes: LITE-WRONG, REA-WRONG, BOTH-WRONG, CONVENTION (both right, different representation), HARNESS-BUG (normalizer/mapping/oracle-join error), UNRESOLVED.

## 1. Conflicts (88 in scope; the 106 java basename conflicts belong to another adjudicator)

| # | Family / artifacts | n | Class | Evidence |
|---|---|---|---|---|
| C1 | sections, elf-11/12/13/14/30 (`.debug_*`) | 38 | CONVENTION | Oracle size = sh_size; those sections have SHF_COMPRESSED (readelf flag `C`), so sh_size is the compressed size (elf-11 `.debug_info` 0x727=1831). REA runs `objdump -h`, which reports the decompressed size (3171). Lite = sh_size. Both right. |
| C2 | sections, 38 PE (`.data`, UPX `.rsrc/UPX1/UPX2`) | 38 | CONVENTION (REA loses VirtualSize, low) | `objdump -h` prints min(VirtualSize, SizeOfRawData) for PE images (pe-7zr `.data` vsize 47856, raw 1536, objdump 0x600). Lite and oracle give VirtualSize. REA's number is a different field, not wrong, but REA cannot tell the in-memory size of the zero-tail. |
| C3 | sections, pe-age, pe-age-keygen `.zdebug_*` | 4 (counted in C2 set) | CONVENTION | Same decompressed-size effect for MinGW `.zdebug` sections; objdump also resolves COFF long names (`/4` -> `.zdebug_abbrev`). |
| C4 | functions, pe-gup, pe-keepasslibc64, pe-tidy-dll | 8 | HARNESS-BUG | Lite normalizer used `it["name"]` (unqualified) although Lite emits a `qualified` field; REA uses the qualified Ghidra name. Lite therefore has 2-7 same-named functions (e.g. 4 `do_widen`), REA 1, and the `#N` de-dup suffix pairs different addresses. Both tools see the same Ghidra functions; the disagreement is naming only. |

No conflict in scope is LITE-WRONG or REA-WRONG. Recall/precision for sections is recomputed in section 2.

## 1b. Sampled LITE-ONLY / REA-ONLY (143 sampled rows in scope), aggregated by root cause

| Root cause | Class | Rows (sampled / population) | Evidence |
|---|---|---|---|
| NSIS/7z-SFX/MSI entry lists absent in REA | REA-WRONG (capability: no enumeration; honest) | sampled 11 / 1360 | REA `inspect_artifact` inventories root bytes only ("child container entries were not examined"); MSI returns `unsupported binary format`. Lite entries match 7z/msiinfo 100% by basename. |
| MSI paths `Files/7-Zip/x` vs oracle `/x` | HARNESS-BUG (oracle) | 453 facts | msiinfo Directory table gives `Files/7-Zip/Lang`; oracle's join lost the directory (`/7zFM.exe`). Lite correct. Basename compare: 453/453 hit. |
| Inno Setup entries are PE section names | LITE-WRONG | 107 extra, 568 missing (greenshot, winmerge; audacity/innosetup uncovered) | `safe_list` (7z listing) returns `.text .itext .data .bss ...` as "archive entries", `identify.installer` = null, partial=false. |
| ELF `NEEDED` extras/missing, `SONAME` as NEEDED, caps | LITE-WRONG | 35 missing, ~30 extra (45 elf) | `needed_libs_hint` is a string scan: static binaries (elf-27/28/29/31/32) report libc.so.6/libpthread; elf-09/16/17/18/nuget-libsodium report the file's own SONAME as a dependency; elf-22/19 list dlopen names (libcoreclr, liblog); elf-08 lists 12 of 26 real DT_NEEDED with partial=false (alphabetical cut); no RPATH/RUNPATH/SONAME. |
| ELF `RUNPATH/NEEDED` REA-only | REA right (Lite missing) | 5 sampled | readelf -d confirms. |
| REA `SONAME:None` | HARNESS-BUG | 8 facts | REA deps returns `soname:{name:...}` (dict); normalizer stringified the dict wrongly, producing key `SONAME:None`. REA is right (8/8 present in raw). |
| ELF `.bss` etc. REA-only | LITE-WRONG | 45 .bss + 18 .tbss/.noptrbss/.relro_padding (63 total) | Lite `identify.sections` omits every SHT_NOBITS section (e.g. elf-11 lacks `.bss`). |
| ELF `.symtab/.strtab/.shstrtab`, `.rela.*` Lite-only | REA-WRONG (incomplete; low) | 45 `.shstrtab`, 9 `.symtab/.strtab`, 18 `.rela.*` on elf-37/38 | `objdump -h` hides non-ALLOC and reloc sections; REA exposes no other section source. |
| PE COFF long names (`/4`, `/97`) Lite-only; REA `.zdebug_ranges`, `.debug_gdb_scripts` | CONVENTION | 6 sampled | Oracle/Lite keep raw `/N` names; objdump resolves via the string table (arguably better). |
| pe-nuget-libsodium-arm64 sections/entry Lite-only | REA-WRONG (medium) | 6 sections + 1 entry | REA's objdump: `file format not recognized` (x86 binutils), op status ok with empty stdout and exit_code 1; no fallback parser. |
| ELF entry, exports, imports, strings REA-only | Lite capability gap, oracle right | 45 entry / 5567 exports / 5282 imports / ~181k strings | Oracle (readelf/nm/strings) agrees with REA 100%/100%/100%/99.1%. Lite has no non-Ghidra ELF header/dynsym/strings op. |
| `FUN_xxxx` Lite-only functions | UNRESOLVED | 410 on elf-04 | Lite lists "410 functions recovered by Lite heuristics" (disclosed, partial=true). Real: `main` 0x88c0 matches `lea` at the entry stub. Prologue check on all 410: 171 begin with endbr64; the rest are unverified (cold/part fragments possible). |
| Lite short vs REA qualified names (imports_ghidra, functions) | CONVENTION / HARNESS-BUG (same as C4) | ~1250 imports_ghidra, ~700 PE functions | `QFontEngine::minRightBearing` (REA) vs `minRightBearing` (Lite); oracle is mangled. After c++filt + basename both tools hit 92.7% (96.9% of non-OBJECT imports); misses are STT_OBJECT imports (Ghidra lists functions only) and `operator new/delete`. |
| PE `.text/.ctors` oracle "functions" | HARNESS-BUG (oracle) | 329 facts (pe-mingw-libgcc 207, -winpthread 122) | nm lists COFF section symbols as text symbols; they are not functions. |
| Same-name functions at different address, elf-14 +110, psutil +12, etc. | UNRESOLVED | ~1500 | Ghidra names function clones (.isra/.part/.constprop, or DWARF origin) with the origin name; both tools identical. Not a tool difference. |
| GCC suffixes lost (`.part.0`, `.cold`, `.constprop`) | CONVENTION (Ghidra) | ~60 | Address-level recall removes this (below). |
| PE ordinal-only imports (`oleaut32!#9`) | HARNESS-BUG (oracle) | 125 facts, 14 PE | Oracle names them via pefile ordlookup (e.g. makensis OLEAUT32 ordinal 161 -> LoadTypeLib) although the file has only ordinals (objdump: `161 <none>`). Both tools print `#161`. Both right. |
| pe_header `subsystem_name` windows-gui vs gui | CONVENTION | 51 | |
| pe_header `oracle encoding artifact` | HARNESS-BUG (oracle) | ~10 | pefile decoded UTF-8 as latin-1; Lite's value is correct. |
| pe_header version strings with empty values | LITE-WRONG | 5 facts, pe-pypi-pywintypes (4), pe-nuget-sni32 (1) | pefile: values are empty; Lite returns the next field's header bytes as the value, partial=false. |
| REA pe_header absent (timestamp, subsystem, is_dll, version strings) | REA gap | 225+51x3 facts | REA `inspect_pe_resources` exposes digests only; no op mapped. |
| strings_ghidra Lite extras | CONVENTION | 24/58 sampled | Strings from decompressed `.debug_*` sections (Ghidra maps decompressed DWARF; oracle strings scan the compressed file) and strings containing newlines (oracle splits at \n) and UTF-16. Run-splitting Lite strings at non-printables lifts recall .82 -> .87 (ELF), .74 -> .82 (PE). |
| REA `gh_strs` only for 10 elf / 5 pe | HARNESS-BUG | 35 elf + 46 pe artifacts with no strings_ghidra | `list_strings` was called without `detail:"complete"`; over a 32768-byte budget REA returned a summary + delivery pointer ("Nothing was truncated... next pages"). The harness did not page. REA strings_ghidra recall (0.11/0.08) is meaningless. |
| REA strings misses | CONVENTION (mostly) | PE 3209 / 138782, ELF 764 / 86722 | 1832+573 are short code-noise runs (no 4-letter word) that REA filters; 1129+17 are runs split at UTF-8 bytes (oracle is 7-bit); 248+174 are Go/Rust concatenated strings. |
| REA arch `bits` missing | HARNESS-BUG (7 installers) / REA gap (2 relocatable .o) | 9 | id.architecture is present for installers but not converted to bits; for elf-37/38 REA id/deps return unsupported target. |
| REA functions subset of Lite | UNRESOLVED | ~410 elf-04 | REA documents "main in a stripped ELF is absent (label, not function)". Lite adds heuristic recovery and says so. |

## 2. Corrected recall / precision (scope)

Method: oracle facts are the denominator. A fact classified HARNESS-BUG (oracle or normalizer) or CONVENTION is removed from numerator and denominator when the tool's value is a right answer in another representation (or counted as match when it is the same fact). Everything else (including tool gaps) stays as a miss. Sampling-based statements are noted. Precision is only meaningful where the oracle is complete for the family; elsewhere stated n/a.

| Family (category) | Tool | Strict recall / prec (harness) | Corrected recall / prec | Notes |
|---|---|---|---|---|
| file_type (all) | REA, Lite | 1.00 / 1.00 | 1.00 / 1.00 | 106 artifacts |
| arch (elf, pe) | REA | .978 elf, 1.0 pe / 1.0 | 88/90 elf (2 relocatable .o unsupported), 102/102 pe / 1.0 | |
| arch (elf, pe) | Lite | 1.0 / 1.0 | 1.0 / 1.0 | |
| sections elf | REA | .898 / .968 | .928 / 1.0 | misses: 45 `.shstrtab`, 18 `.symtab`, 18 `.strtab`, 12 `.rela*` (93 of 1287; the other 38 treated as CONVENTION) |
| sections elf | Lite | .951 / 1.0 | .951 / 1.0 | misses all NOBITS |
| sections pe | REA | .747 / .747 | 1.00 / 1.00 on 50 pe; .984 overall (arm64 PE 0/6) | |
| sections pe | Lite | 1.0 / 1.0 | 1.0 / 1.0 | |
| entry elf | REA / Lite | 1.0 / unsupported | 45/45 / 0 coverage | |
| entry pe | REA / Lite | 50/51 / 51/51 | same | arm64 PE REA fails |
| imports elf | REA / Lite | 5282/5282 / unsupported (non-Ghidra) | same | |
| imports pe | REA, Lite | .984 / .984 | 7813/7813 = 1.0 / 1.0 | 125 ordinal facts excluded |
| exports elf | REA / Lite | 5567/5567 / unsupported | same | |
| exports pe | REA, Lite | 16925/16925 | same | |
| descriptors elf | REA | .950 / .950 | 160/160 = 1.0 / 1.0 | 8 SONAME harness bug |
| descriptors elf | Lite | .781 / .801 | .781 / .801 | all misses real (LITE-WRONG) |
| functions elf (symtab oracle, 11 art) | REA / Lite | .747 / .748, prec .64 | address-level 764/771 = .991 / 765/771 = .992 | precision n/a (Ghidra adds clones/thunks) |
| functions pe (mingw, 2 art, section symbols removed) | REA / Lite | .603 / .603 | 540/547 = .987 / .987 | |
| imports_ghidra elf (23 art) | REA, Lite | .605 / .65-.68 | .927 (all) / .969 (non-OBJECT), prec .990 | identical |
| strings elf | REA / Lite | .991 / .9986, none | .991 (incl. noise) ~.998 excluding 573 noise+174 long | Lite: no op |
| strings pe | REA / Lite | .977 / .997, none | .977, ~.987 excluding noise | |
| strings_ghidra (24 elf, 16 pe) | Lite | .82 / .42 | .87 recall elf, .82 pe (run-split); precision not measurable | REA not measured (harness bug) |
| pe_header | REA | .210 / 1.0 | .210 / 1.0 | tool gap |
| pe_header | Lite | .823 / .859 | .948 / .989 | 5 garbage values, ~20 omitted empty keys |
| archive_entries zip (3) | REA, Lite | 1.0 | 1.0 | |
| archive_entries installer (11 covered) | REA | 0/1368 on 5 (MSI error x6) | 0 | no enumeration |
| archive_entries installer | Lite | .439 / .617 | NSIS+SFX+MSI 1253/1253 = 1.0; Inno 0/568; overall .688 / .966 | |

Uncertainty: strings corrected values use heuristics on the miss list, not a re-run; imports_ghidra and function address recall reuse the same oracle with demangle/basename matching (c++filt), so residual ~3% of Ghidra imports are OBJECT-type symbols.

## 3. Mutation set

Harness verdict logic (mutation_report.py): a family is "silent" if facts are lost relative to the unmutated source and no op feeding that family has status != ok or partial=true. It ignores `unknown`, `limitations` text and sibling-op errors, and does not compare changed values.

### Lite: 11 claimed SILENT-LOSS, re-verified from raw outputs

| # | Variant | Lost fact (vs source) | Lite field that should have flagged it | Verified | Disclosure elsewhere |
|---|---|---|---|---|---|
| 1 | pe-python312-dll__trunc50 | 1699 exports, 361 imports (19 DLLs), version_info, 2 resources; summary says "0 imported DLLs, 0 exports, 0 resources" | `pe_info.partial` / `unknown` (import, export, resource dirs map beyond EOF: RVAs 0x4e4190/0x4f0f60/0x68e000 -> file offsets 5.1-6.8 MB, size 3.46 MB) | YES, reproduced with `lite pe_info` | none: TRUE silent loss |
| 2 | elf-03__trunc50 | 29 sections (and stripped flag, hardening) | `identify.partial` / `unknown:["sections"]` | YES (sections key absent, partial=false) | `limitations`: "ELF section headers truncated or malformed; section/stripped info unavailable" |
| 3 | elf-14__trunc90 | 38 sections | same | YES | same limitation text |
| 4 | elf-pypi-cffi-x86_64__trunc90 | 26 sections | same | YES | same limitation text |
| 5 | java-guava__trunc90 | 49 classes (2018->1969), 2029 archive entries from safe_list, members | `java_classes.partial`; `safe_list.partial` | YES | java_classes limitation "RECOVERED... 1 entry truncated"; safe_list "listing failed or empty ... refusing"; java_descriptors partial=true; java_members error |
| 6 | java-r8-obfuscated__trunc50 | 5280 classes (6516->1236), 6528 entries | same | YES | same pattern |
| 7 | inst-wireguard-msi__trunc90 | 2 file entries | `safe_list.partial` | YES | msi_dump exit 1 (internal_error), safe_list limitation "listing failed or empty ... refusing" |
| 8 | inst-npp-nsis__flip_header8 | 248 entries from safe_list | `safe_list.partial` | YES for safe_list; `unpack` still decodes 1281 of 1289 NSIS records, so the facts are largely recoverable | limitation text |
| 9 | inst-7zip-sfx__trunc50 | 107 entries | `safe_list.partial` | YES | limitation text |
| 10 | inst-winmerge-inno__pad4k | 21 "entries" | n/a | NOT a real loss: source baseline entries are PE section names (see L3); variant returns empty with limitation text | limitation text |
| 11 | pe-rg-msvc64__flip_header8 | whole PE (sections, imports, arch, ...) | already flagged | NOT silent: `identify.unknown:["format"]`, limitations "unrecognised format", `pe_info` exit 1 `not_pe` | HARNESS-BUG (verdict ignores `unknown` and sibling error) |

Verified count for Lite:
- Strictly "partial=false while facts lost" (the D5 wording): 9 (rows 1-9; row 10 loses only bogus facts but also has partial=false; counting it gives 10). Row 11 is not a defect.
- Truly undisclosed in any field or text: 1 (row 1). Disclosed only in `limitations` free text or in a sibling op, never in `partial`/`unknown`: 8 (rows 2-9, with 10 as ninth if counted).
D5 ("Lite never reports partial=false when facts are lost") FAILS: 10 variants (rows 1-10) with row 1 the severe one, which is the same failure the plan says occurred before ("truncated EXE with 0 imports").
Also neutral cases: Lite and REA both print a header-flipped value (pe-pypi-yaml__flip_header8 image_base 0x790180da0000, entry, export address) as fact; undetectable, identical in both tools.

### REA: claimed 0 silent-loss
Verified: yes. In all 8 PARTIAL-HONEST and 4 CLEAN-ERROR variants, each lost family coincides with a failing/partial feeding op (e.g. pe-python312-dll__trunc50: imports, exports, resources return `unsupported_target`; elf-03__trunc50: id/deps/exports errors, objdump exit 1; dn-keepass-exe__pad4k: managed_members coverage `partial` with resource-limit issue, also present on the unmutated source, so the 9787 "lost" methods are a harness retry asymmetry, not mutation damage). Caveat: REA marks failures as operation errors, not as partial results, and for ARM64 PE (baseline, not mutation) objdump failure is status ok with exit 1 and empty stdout; that case is flagged only inside normalized_result.exit_code.

## 4. Root causes with reproducers, severity, fix

Lite (LITE-WRONG or missing capability). Corpus path = corpus/MANIFEST.json path of the artifact id; mutated files under mutated/<id>/.

| ID | Root cause | Reproducer | Severity (bank conversion) | Suggested fix |
|---|---|---|---|---|
| L1 | pe_info reports 0 imports/exports/resources when data directories lie beyond EOF; no partial/unknown; summary states zeros as fact | `PY -m lite pe_info mutated/pe-python312-dll__trunc50/python312.dll` | HIGH (silent loss of the API surface, the exact D5 failure) | When any data-directory RVA is unmappable or beyond EOF, set partial=true, add `unknown:[imports,exports,resources]` and print "unreadable" instead of "0". |
| L2 | Damage disclosed only in `limitations` free text; `partial=false`, `unknown=[]` (ELF sections on truncated ELF; `safe_list` "listing failed or empty ... refusing"; java_classes "RECOVERED") | `lite identify mutated/elf-03__trunc50/*`; `lite safe_list mutated/inst-7zip-sfx__trunc50/*`; `lite java_classes mutated/java-guava__trunc90/*` | MEDIUM (a consumer reading structured fields sees an empty successful result) | Derive `partial=true` and `unknown` from any limitation of kinds "truncated", "RECOVERED", "failed or empty". |
| L3 | Inno Setup undetected; `safe_list` returns PE section names as archive entries, partial=false; identify.installer=null | `lite safe_list installer/inst-winmerge-inno/*` and `inst-greenshot-inno` | MEDIUM-HIGH (wrong file inventory; 568 real entries missing, 107 bogus) | Detect Inno signature (`Inno Setup Setup Data` magic), report format and "entries not enumerated" (or run innoextract -l); never present PE sections as archive members. |
| L4 | `needed_libs_hint` is a string scan: false positives for static binaries, SONAME/dlopen names as dependencies, silent 12-entry cap, no RPATH/RUNPATH/SONAME | `lite identify elf/elf-28/*` (static, 3 false), `elf-09` (SONAME as needed), `elf-08` (12 of 26) | MEDIUM | Read DT_NEEDED/DT_SONAME/DT_RUNPATH from the dynamic section; keep strings only under a separate `dlopen_hint` with cap disclosed. |
| L5 | ELF entry, exports, imports and strings need Ghidra (40-140 s) or are absent; no `elf_info` | `lite identify` data has no entry/exports; strings only via `native_strings` | MEDIUM (oracle and REA right: 5567 exports, 45 entries, 5282 imports) | Add a header-only `elf_info` mirroring `pe_info` (entry, dynsym imports/exports with bind/type, DT_*), and a Ghidra-free strings op. `floss` exists as an op but was not exercised by the harness: UNRESOLVED whether it covers this. |
| L6 | pe_info version_info parser returns next-field header bytes for empty-string values | `lite pe_info pe/pe-pypi-pywintypes/*` (CompanyName, FileDescription, LegalCopyright, LegalTrademarks), `pe-nuget-sni32` (ProductName) | LOW-MEDIUM (garbage metadata, silent) | Honour wValueLength=0 / treat zero-length values as empty strings and advance by wLength. |
| L7 | identify.sections omit SHT_NOBITS (.bss, .tbss, .noptrbss, .relro_padding); no address/offset/flags for ELF sections | `lite identify elf/elf-11/*` | LOW | List all section headers incl. NOBITS with type/flags. |
| L8 | Lite function recovery adds heuristic functions (410 on elf-04); correctness unverified (171/410 start with endbr64) | `lite native_functions elf/elf-04/pg_dump` | LOW (disclosed) | Mark recovered functions with a `source:"heuristic"` field in items. |
| L9 | Function names use unqualified `name` in harness; Lite offers `qualified` | n/a | HARNESS | Normalizer should use `qualified`. |

REA (missing capability or REA-WRONG):

| ID | Root cause | Reproducer | Severity | Fix |
|---|---|---|---|---|
| R1 | No installer enumeration (NSIS, Inno, 7z-SFX); MSI is a hard unsupported_target error | REA `inspect_artifact` on inst-nsis-setup, inst-7zip-msi | HIGH for installer conversion (0/1368) | Add NSIS/MSI/7z listing providers or document `extract_artifact` path and run it in the harness. |
| R2 | ARM64 PE: `objdump` cannot parse; sections and entry lost, op reported ok | `inspect_with_objdump section_headers` on pe-nuget-libsodium-arm64 | MEDIUM | Fall back to a native PE header parser (sections, entry) instead of binutils. |
| R3 | ELF sections via `objdump -h`: missing `.shstrtab/.symtab/.strtab/.rela*`, decompressed debug sizes; PE sizes = min(raw, virtual) | any ELF with debug sections, e.g. elf-11 | LOW | Use readelf -S or a header parser; report sh_size, VirtualSize and raw size separately. |
| R4 | PE header metadata (timestamp, subsystem, is_dll, version strings) not exposed | `inspect_pe_resources` on pe-7zr | LOW-MEDIUM | Add a PE header op or run `objdump -p`. |
| R5 | Relocatable .o (elf-37, elf-38): id/deps unsupported | REA id on elf-37 | LOW | Support ET_REL in id. |
| R6 | Function list excludes labels such as `main` in stripped ELF (documented) | list_procedures elf-04 | LOW (disclosed) | Offer a `include_labels` option. |

Missing capabilities, who is right:
- No non-Ghidra strings op in Lite: oracle (`strings -a -n 6`) and REA `inspect_file_strings` agree (.991/.977 recall); the oracle is right and is the baseline. Lite's `native_strings` is a memory scan in Ghidra (it reads decompressed DWARF), a different semantics.
- No ELF exports/imports/entry op in Lite: oracle (readelf/nm) and REA agree 100%; tool gap.
- Ghidra function recall 0.67: oracle is right about what exists in `.symtab` (address-level recall of both tools is 0.99); the 0.67 is a harness artifact (name suffixes, demangling, qualified names, COFF section symbols counted as functions, `#N` collisions). The oracle's precision denominator is unreliable (it holds only symtab functions, Ghidra legitimately finds more).
