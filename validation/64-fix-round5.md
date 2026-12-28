# 64 - Lite fix round 5

Scope: the nine defects of the slice-2 differential test (validation/63). Repo-safe: no corpus file was copied; fixtures are generated into `lite/tests/fix5_fixtures/`.
Tests: `lite/tests/test_fix5.py` (fast, wired into `run_all.py` as `fix5_regression`; `--native` part wired as slow `fix5_native`).
Size: about 735 net added lines (455 library: `javaprops.py` 88 new, `trackb_config` +73, `managed` +95, `native` +58, `archive` +56, `elfinfo` +24, `outline` +20, `identify` +16, `daemon` +12, `cli` +9, other +4; 275 tests; 5 README/registry). Over the ~600 budget, under the 900 stop line.

## Defects

### 1. config_read `.properties` (wrong values, bogus keys, partial=false)
Root cause: `_ini` handled only "backslash + indented next line" and kept the backslash; `\` alone ended the value.
Change: new `lite/javaprops.py` implements `java.util.Properties.load` from the spec (odd/even trailing backslashes, next-line leading-whitespace strip, `#`/`!` comments that never continue, `=` `:` space/tab/FF separators, escaped separators in keys, `\t \n \r \f \uXXXX`, surrogate pairs, CR/LF/CRLF, kept trailing whitespace). Shared by `config_read` and `archive_resources` (which had its own looser copy). Unsure parses give `partial_reasons` (malformed `\u`, lone surrogate, dangling continuation, mostly keyless file). INI/fallback reader: backslash continuation, configparser indented continuation, path-like trailing backslash kept with a reason, ambiguous indented key=value reason. `.env`: multi-line quoted values, escapes, inline comments, backslash join (flagged), unterminated quote (flagged), unparsed lines (flagged). YAML: duplicate keys and alias reuse flagged; values cut at 300 chars are now counted in `partial_reasons` (was silent).
Verification beyond hand-written cases: a differential run against the real JDK 21 `java.util.Properties` on 4,800 random inputs (8 seeds x 600; atoms: separators, escapes, continuations, comments, CR/LF/CRLF) found 4 JDK quirks that the spec text does not state, all now matched: a continuation that has accumulated nothing starts a fresh line (so a following `#`/`!` is a comment); a lone backslash as the last character of a file loads an empty key unless the file ends in CRLF. 400 of those inputs run in the test suite when `javac` exists.
Tests: 33 spec cases, line numbers, 3 reason cases, derby-style reproducer (`odbc=SELECT \` / `\` / ...) now one key with partial=false, INI/.env/YAML cases, JDK differential.

### 2. Nested archive listing
New tool `archive_list` (registry 77 tools): zip/jar/war/ear/aar/apk/nupkg/whl... opened in memory, recursive to `depth` (default 3, max 8), path `outer.ear!/inner.war!/WEB-INF/lib/x.jar!/pkg/A.class`, `filter=`, cursor paging via the evidence pager. Guards: `max_entries`, `max_total_mb` declared size, per-member 128 MB, 500x ratio (zip bomb), 768 MB read budget; each cut gives a named `partial_reasons` entry (`depth_limit`, `entry_limit`, `size_guard`, `nested_unreadable`, `unsupported_nested` for tar/7z/cab) and per-archive `opened=false`. `safe_extract list_only` now marks `nested_archive=true` and says nested archives are not opened (partial). Tests: depth 0/1/3, filter, entry cap, 3000-entry paging, size guard, bomb-like nested archive, non-zip error, safe_extract marks.

### 3. Heuristic "recovered" functions
`native_info.data.functions` is now symbol-backed + Ghidra-analysed (+ inferred main) + thunks; `functions_including_heuristic` and `functions_by_source` show the rest. Each `native_functions` item has `source` (symbol | ghidra_analysed | inferred_main | heuristic_recovered) and `confidence` (high | medium | low); the summary counts heuristic ones separately. Root-cause fix at import: for unstripped ELF the `.symtab` FUNC extents are read and an orphan-code start strictly inside a known function is rejected (recorded as `how=rejected`). `dossier.fragments` hardened against the new records.
Tests (`--native`, real Ghidra on a gcc binary): split present, headline excludes heuristic, items labelled, symtab ranges read.
Not verified end-to-end: no Go binary was analysed here (the 123/126 case); the symtab rejection is the mechanism that addresses it, covered at unit level only. Stripped Go binaries (no `.symtab`) still get low-confidence orphan promotions, now excluded from the headline.

### 4. java_members
Root causes found on core-ktx: (a) Kotlin `package`/`import` lines have no `;`, so the first declaration of every `.kt` output swallowed them and was named after its first annotation (`RequiresApi`, `SourceDebugExtension`): fixed in `outline.py` (and a lost first member per file is recovered); (b) top-level functions had type = package: now attributed to the file-facade class (`pkg.FooKt`, flagged `kotlin_file_facade`); (c) `companion object {` was not a type: now `Outer.Companion`; (d) members absent from the outline (anonymous/inner classes, constructors, Kotlin properties) are completed from the class-file tables (`source=classfile`, matched by type+name+parameter count), for every filter and input kind. Omitted on purpose and counted in `data.omitted` plus a limitation: synthetic, bridge, `lambda$`/`$`-prefixed, `<clinit>`. The 300 s `LITE_JAVA_TIMEOUT` bound and its partial reason are unchanged.
Measured recall against the class-file tables (non-synthetic members whose type and name are listed): core-ktx 0.91, okio 0.99, log4j-api 1.00 (the remainder is anonymous-class naming in my checker, not missing members). The adjudicator's 0.85 was measured differently; I cannot reproduce his exact number.
Tests: javac-built jar (inner, anonymous, lambda, bridge): inner/anonymous present, no `lambda$`/`<clinit>`, omissions stated, cls filter; Kotlin outline and facade attribution unit tests.

### 5. net_strings crash
Cause (all 26 corpus2 assemblies run): `net_strings` ran `ilspycmd` although the `#US` heap is read directly; ilspycmd exits 70 on `dn2-npgsql-net10` (a net10 assembly). Fix: plain `net_strings` no longer touches the decompiler (25 -> 26 of 26 succeed); `sql_only` keeps strings and drops only `found_in`, with `net_strings.decompiler_failed` in `partial_reasons`. `#US` parsing reports truncated/damaged heaps as reasons instead of raising. `dispatch` failure now carries `tool`, `partial`, `partial_reasons`; the CLI turns bad arguments into a structured error. Tests: decompiler monkeypatched to fail, truncated assembly, synthetic `Fix5Str.dll`.

### 6. Per-call timeout
`LITE_CALL_TIMEOUT` (seconds, default 600) now bounds every Ghidra-backed call (was 1500). On expiry the worker is killed and the client gets `{"error": {"code": "call_timeout", ...}, "partial": true, "partial_reasons": [...]}`. Test (`--native`): `__jvm_hang__` with limit 6 s returns call_timeout, `clean=True` cleanup 0.33 s, and a scan of `/proc/*/environ` finds no process left for that LITE_HOME after `daemon-stop`.
Not done: the adjudicator's other wish, keeping analysis alive after a timeout (job id/poll). A killed import restarts from scratch on the next call; raise the limit for large binaries.

### 7. .NET `machine`
`decode_machine` (identify.py) strips OS markers (0x7B79 Linux, 0x4644 macOS, 0xADC4 FreeBSD, 0x1993 NetBSD, 0x1992 illumos): 0xFD1D -> `x86-64`, `machine_os=Linux`, `machine_raw=0xfd1d`, `machine_note`. Used by `identify` and `pe_info`; 0x1C4 ARM, 0xAA64 AArch64, ARM Thumb, RISC-V64, LoongArch64 named. Tested by patching a generated assembly.

### 8. elf_info damage
`declared_segments 35840` came from `e_phnum` with `e_phoff = 0` on an ET_REL file (the table read was skipped, so no reason). Added header sanity: count without offset, wrong entry sizes, tables beyond the file, bad `e_shstrndx`, ET_REL with segments, and `elf.content.truncated` when any section/segment extends past EOF (so a truncation that spares the header tables is still visible). `counts.header_plausible` added. Tests: flipped `e_phnum`, impossible count, intact file stays partial=false, cuts at 90/60/30 %, segments past EOF.
Truncation visibility for the other tools was not re-audited this round.

### 9. archive_resources
`include_all=true` reads i18n bundles, Maven metadata and node_modules. Skips are counted per class in the index item (`skipped.{i18n_bundle,maven_metadata,node_modules,library_jar_resource}.count/first`) and as `archive_resources.skipped.*` partial reasons (so the flag now says what was left out). Properties parse issues are reported as reasons too.

## Results
Fast suite (`tests/run_all.py --fast`): 0 failures (registry 21, fix2 61, fix3 34, fix4 37, fix5 79, s4_trackb 92, others unchanged; dnfile crosscheck skipped, module absent). `fix5_regression` 79 checks; `fix5_native` (slow, not in --fast) 10 checks pass.

## Not fixed / open
- Go-binary rejection checked only at unit level (see 3).
- `ilspycmd` still fails on `dn2-npgsql-net10` for `net_members`/`net_decompile` (decompiler limit; those tools return the structured `ilspycmd_failed`).
- No job-id/poll mode for long Ghidra calls (see 6).
- java_descriptors element gaps (L6 second half) and making permanent limits non-partial were not in this round's list.
- Properties files are decoded as UTF-8 by `read_text`; java reads ISO-8859-1 unless the app says otherwise (non-ASCII bytes can differ).
