# Session 1a fixes (Lite)

Ghidra: official 12.2 PUBLIC via the one variable `LITE_GHIDRA_DIR` (defaults in `common.py`, `supervision_matrix.py`, `rea_matrix.py`, README now point at `ghidra-release/ghidra_12.2_PUBLIC`).
All new tests use NEW synthetic fixtures built at run time by `lite/tests/s1_fixtures/build.py` (sources only in the repo; no binaries; no token-shaped strings are stored, the Stripe-style key and analytics ids are assembled at runtime). Nothing under eval/heldout2 was read or used. No git was run.

## Per defect
| # | defect | status | root cause / change |
|---|---|---|---|
| 1 | java_decompile/members/strings(sql) miss an MDB class | FIXED | NOT the archive path. `outline.py` treated the class header `@MessageDriven(name=.., activationConfig={@ActivationConfigProperty(..)})` as an initializer (the `=` in the annotation) and swallowed the whole class, so the type never appeared (`0 types`). `_strip_attrs` now strips annotations with balanced parentheses (incl. `{}` arrays) and unbalanced `(` before `{` means initializer. Tested in EAR>EJB jar, WAR, EAR without EOCD, simple name, inner class, one member, sql_only. |
| 2 | descriptors | FIXED | new `appdesc.py`: ibm-web-ext/bnd (xml+xmi), ibm-application-bnd (xml+xmi), weblogic.xml, weblogic-application.xml, weblogic-ejb-jar.xml -> context root, role->users/groups/principals/special subjects, session cookie, resource/datasource bindings, pool + MDB destination settings, app params/realm. Annotation values read from class files (javax/jakarta: @MessageDriven activationConfig, @Resource name/lookup, @TransactionAttribute, @Schedule ...) as kind=annotations. `reveal_secrets=true` (CLI `--reveal-secrets`) shows masked passwords; default masked; the flag is reset after each call. Limit: XMI role bindings are keyed by the role id (`SecurityRole_1`), not resolved to the role name. |
| 3 | web_* | FIXED | secrets: pk_test pattern, analytics ids (UA/G-/GTM) reported in full (info), values assembled by `'pk_'+'test_'+..` folded then pattern-matched, key-named properties and `X.mapKey = '..'` assignments. constants: new `string_constant` items (key-like masked, analytics ids full). routes: `otherwise` default (Angular/ui-router), Backbone `routes:{}` (root, splat default) and `.route()`. libs: banner regexes fixed (`/** @license AngularJS v..`, `// Backbone.js 1.2.3`), names normalised, evidence tiers: ambiguity only when two different versions have the same best evidence strength; weaker disagreeing constants go to `ignored_weaker_versions`. endpoints: I could NOT reproduce an abort from a plain syntax error (already skipped); I DID reproduce a real abort: a vendor file that parses but nests ~3000 `+` terms overflowed the folder ("Maximum call stack") and killed endpoints/secrets/constants. Such files are now skipped, listed in limitations and `partial=true` (all context tools). |
| 4 | installers/packing | FIXED / PARTIAL | ZIP/JAR/EAR without EOCD: `archive.RecoveredZip` scans local headers (incl. data-descriptor entries, nested, truncated archives flagged); used by identify, java_classes/members/descriptors. New tool `unpack`: UPX via `upx -d` (installed here) with header-only fallback (original size, method, sections) explicitly marked NOT UNPACKED; NSIS: header located and decompressed (deflate, LZMA, solid LZMA; bzip2 coded but untested), strings + file list (7z). PARTIAL: the NSIS `.nsi` script cannot be recovered (compiled to bytecode, 7z 23.01 does not emit it); the tool says so. |
| 5 | smaller | FIXED | identify/pe_info/diec: MinGW no longer "MSVC CRT"; msvcrt.dll hint reworded; compiler named from strings (`GCC 13-win32 (GNU) - MinGW-w64 toolchain`); diec falls back to it when it says Unknown. pe_info: `timestamp`, `timestamp_utc`, subsystem, `entry_rva`; `--section .text` (any section name) returns one section; unknown name -> clear error. CLI: BrokenPipe exits 0 quietly. native_strings: `offset` param, summary/limitations state total and next offset, partial=true when more (no silent truncation). |

## Tests
| | before | after |
|---|---|---|
| `run_all.py --fast` PASS | 143 (registry 15) | 203 (registry 16 + 59 new `s1a_regression`), 0 FAIL |
| slow s1a_native_strings_paging | - | 5 PASS |
| baseline_selftest (slow) / mcp_smoke | 34 / 6 | 34 / 6 (same 1 known M10 failure as before) |
Other slow suites (supervision_matrix, native_pe_eval, dossier, wrappers_real, web_eval) were not rerun (hours); web_regression 22/22 and web_selftest 43/43 pass. `descriptors_crosscheck_net` still SKIPPED (no dnfile).
Registry: 54 -> 55 tools (`unpack`); registry test updated by ADDING a group, nothing weakened.

## Lines
Production code added: about 510 (new `appdesc.py` 132 + `packers.py` 131; edits: archive ~81, identify ~25, descriptors ~24, pe ~18, outline ~15, cli ~14, web constants ~14, secrets ~10, units ~10, libs ~8, routes ~6, native ~6, diec ~5, other ~9). Test/fixture code is separate (~350 lines).

## Left / caveats
- XMI role names unresolved (ids only). NSIS script not recoverable. bzip2 NSIS header path untested. UPX variants with a modified header fall back to header read.
- `web_endpoints` abort from a plain parse error was not reproducible; the deep-nesting abort was fixed instead.
- Slow suites that need the old 12.2_DEV outputs were not rerun.
