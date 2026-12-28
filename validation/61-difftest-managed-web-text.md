# 61: Difftest adjudication, managed code / web / text (REA vs Lite)

Scope: dotnet (28), java (36), web (17), text (44) corpus artifacts. Independent adjudication of the side-by-side comparison against third-party oracle tools (dnfile, javap, sqlglot, stdlib). Artifact ids only; no corpus contents. Full detail (private): `/home/user/eval/difftest/adjudication/managed-web-text.md`.

## Verdict
- .NET: Lite types 0.31 / methods 0.29 is mostly a REAL defect, not a harness mapping bug. `net_members` is a decompiled-source outline (ilspycmd plus heuristic scanner) truncated at 5000 items without any partial flag; `net_assembly` reads metadata but returns only counts (they match the oracle exactly). REA reads metadata tables and is 1.00/1.00.
- Java: Lite methods 0.32 is real for the 10 capped artifacts (same silent cap), plus Kotlin jars and one obfuscated jar. Uncapped, decompiled artifacts reach about 0.92 member recall.
- Cap claim in `lite_cap_audit.json` CONFIRMED for all 15 artifacts (10 Java, 5 .NET): summary reports the true total, evidence and `page.total` hold 5000, `partial=false`, `unknown=[]`, no limitation text. Reproduced live on dn-iced, dn-keepass-exe, java-kotlin-stdlib; verified from raw evidence on java-log4j-core, java-byte-buddy, java-hsqldb, java-guava, java-h2, java-quartz.
- All 106 conflicts in scope are HARNESS-BUG (ordinal `#N` key on duplicate basenames; Lite equals oracle in 106/106). No REA-WRONG, BOTH-WRONG or UNRESOLVED in scope.

## Corrected recall / precision (HARNESS-BUG and CONVENTION removed; real defects kept)
| Family | REA R/P | Lite R/P |
|---|---|---|
| dotnet_types | 1.00 / 1.00 | 0.56 / 0.96 (uncapped 0.94) |
| dotnet_methods | 1.00 / 1.00 | 0.61 / 0.95 (uncapped 0.94) |
| dotnet_assembly_refs | 0.89 / 1.00 | 1.00 / 1.00 |
| java classes | 1.00 / 1.00 | 1.00 / 1.00 |
| java methods | n/a | 0.31 all, about 0.92 uncapped; P 0.997 |
| java archive entries | 0.49 / 1.00 | 0.49 / 1.00 (top level 1.00 both; neither expands nested jars) |
| text config_kv | none | 1.00 / 1.00 |
| text_defs | none | 0.48 / 1.00 (SQL 0.90, PowerShell 1.00, shell 0, Perl 0) |
| text/web strings | about 0.96 / about 1.0 | none |

Method: names normalised (generic arity, nested separator, accessors matched through properties, compiler-generated and implicit constructors excluded, anonymous Java classes excluded, duplicate oracle regex keys collapsed, REA `WEB-INF.classes.` prefix stripped, secret masking and oracle-sampled strings not counted as errors).

## Root causes, ranked by severity for a bank conversion
1. HIGH: silent 5000-item cap in `net_members` and `java_members` (15 artifacts). Fix: remove or page the cap and set `partial=true` with a limitation.
2. HIGH: `script_outline` extracts no shell function definitions (0/333 oracle functions in 7 scripts). Fix: add a function scanner to `trackb_shell.py`.
3. HIGH: `sql_outline` returns 0 objects with `partial=false` on txt-quartz-mysql-sql. Cause: `#` is not treated as a comment in `trackb_common.blank()`, so an apostrophe inside a `#` comment opens a string that runs to EOF. Fix: treat `#` as a MySQL line comment and flag unterminated strings.
4. MEDIUM: Perl `script_outline` hangs (300 s timeout) on txt-cloc-perl (840 KB, 20152 lines) and txt-exiftool-perl (354 KB, 8191 lines). Cause: exit-doc regex in `trackb_perlps.py` line 104 backtracks superlinearly over the long whitespace runs left after POD/heredoc blanking (50 blank lines 2 s, 100 lines 8 s, 200 lines over 25 s). Fix: use `[ \t]*` instead of `\s*` and bound the match.
5. MEDIUM: Kotlin jars: vineflower writes `.kt`, Lite scans only `.java` (java-kotlin-stdlib 42 of 885 types; java-okhttp `decompile_empty`). Fix: also scan `.kt` or fall back to the cfr engine.
6. MEDIUM: no metadata-based .NET type/method lister; compiler-generated types, accessors and implicit constructors absent from `net_members`. Fix: add a metadata lister.
7. MEDIUM: MySQL `DELIMITER` triggers missed (txt-sakila-schema 3/3); Java MANIFEST, properties and annotation inventory not exposed; no nested archive listing (neither tool).
8. LOW: `record struct` parsed as a type named `struct` (dn-automapper-ns20 and two others), operators named by return type, web_libs mislabels (web-reactdom-prod, web-swagger-ui-bundle; misses web-d3-min, web-lodash-min), `identify` returns unknown for web/text.

## Harness / convention items (not tool errors)
- `archive_entries[basename]` ordinal keys (106 conflicts, java-spring-core, java-bcprov-jdk18on, java-tobago-example-demo and 4 others).
- REA normaliser keeps `WEB-INF.classes.` on 206 class names (6 WARs): REA classes corrected to 1.00.
- Oracle `text_defs` emits a second regex-parser key per SQL object, inflating the denominator (840 vs 710).
- `dotnet_*` naming: generic arity and nested separators; Lite `target_framework` fact emitted with null value (descriptors precision about 0.5 for both tools).
- Oracle gaps where Lite is right: WAR annotations, EAR nested-module classes (56), 16 SQL objects the oracle did not list.

## Lite-only value (REA has strings only for text/web)
config_read (properties/ini exact, XML/nginx about 95% value coverage), SQL outline, PowerShell functions, web library detection (13/17 primary libraries correct), Java web.xml/application.xml descriptors (about 100% on 7 web archives), nested EAR class listing.
