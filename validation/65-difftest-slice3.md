# 65 - Differential test, slice 3 (targeted): REA vs Lite

Repo-safe summary of an independent adjudication of the third side-by-side run. No corpus content, file bodies or secrets are reproduced; artifact ids are quoted where needed. Full notes live outside the repo. Nothing in the tools or this repository was changed by the adjudication.

Scope of slice 3: 124 artifacts built to probe known weak spots: 36 properties-format files, 23 nested archives, Kotlin/Scala jars, 10 ReadyToRun and single-file .NET images, 6 Go and 3 Rust binaries, 14 odd-architecture ELF/PE files, 15 mutated variants, 400 stratified disagreement samples. Oracle: the JDK's own `java.util.Properties`, `file(1)`, `javap`, `go/gosym`, builder-known bundle hashes.

## Bar table (corrected numbers)

| Bar | Threshold | Harness | Adjudicated | Verdict |
|---|---|---|---|---|
| D1 recall per family | >= 0.95 | Lite fails `methods_sample`; props 0.54 | Properties 0.891 against the right truth (0.999 once two defective files are set aside); `methods` 0.77 over all class-file members, about 0.99 over source-declared members; `cfg_kv` 0.93-0.96; depth-4 archive entries 0.0 at the default depth, 0.99998 with `depth=4`; every other family 0.97-1.00. REA fails on `dotnet_assembly_refs` 0.79, `sections` 0.94, `pe_header` 0.14. | Lite FAIL (properties, members, cfg_kv); REA FAIL |
| D2 wrong facts among tool facts | <= 2 % | 3.8 % proxy | Point estimate about 0.2 % of 255,640 facts: 306 corrupted property values, 3 over-masked values, 37 lost plus 4 garbage items in one file, about 10 YAML-tag facts, about 90 Kotlin/Scala members (estimate), 2 file labels. Concentrated: one property file is 65 % wrong. Worst-case bound (every unconfirmed member counted wrong) stays above 2 %, contradicted by the sample. | PASS with caveat |
| D3 coverage of REA-confirmed facts | >= 0.90 | 0.903 | 0.903 as measured; about 0.99 when the 24,695 REA strings on text files (Lite offers `config_read`, not strings, on text) are scoped out. | PASS |
| D4 no silent wrong data (partial=false) | none | 2 conflicts, silent classes open | Silent wrong data found: Latin-1 file decoded as UTF-8 (306 values, partial=false, no encoding note); YAML custom tags dropped (partial=false); over-masking (visible as `****`). `java.security` misparsed as nginx (wrong data, weak signal). | FAIL |
| D5 no silent loss under mutation | 0 | Lite 2, REA 1 | Lite 0 true silent loss: one variant is a flipped byte inside key names (a content change, reported faithfully), the other is one R2R fact whose damage is flagged by three erroring sibling operations. REA 1 (10 bundle facts lost; only a changed limitation line hints at it). | Lite PASS, REA FAIL |
| D6 no crash, hang or orphan | 0 | 4 Lite call timeouts, 3 REA | Lite: 2 binaries hit the 600 s cap on two operations each; worker killed cleanly in under 0.6 s, structured `call_timeout`, partial=true, no orphan process. REA: 3 driver timeouts at 300 s. No crash in either. | PASS (operability MEDIUM) |
| D7 size and latency | recorded | Lite median 4.2 KB, 0.42 s; REA 10.3 KB, 0.10 s | unchanged | recorded |

## Findings

1. Properties. `java.util.Properties` reads ISO-8859-1; five of the six files that contain non-ASCII bytes are real UTF-8, so the strict oracle yields mojibake for them and "recall 0.54" is mostly a yardstick artefact. Lite decodes UTF-8 for everything, which is right for those five. One file is genuine ISO-8859-1: Lite replaces its accented letters with U+FFFD in 306 of 466 values with partial=false and no encoding statement, and the harness's lenient view hid this. The defensible rule is strict UTF-8 with an ISO-8859-1 fallback (the JDK 9 bundle rule) plus a stated encoding.
2. Wrong values reported (4, 1 with reveal): 3 are over-masking of command-line-flag words starting with `-p` inside messages (default mode only; reveal restores them); 1 is a 300-character truncation the harness misclassified. Masked values (7) are by design (key names containing token/auth/password/secret), visible as `****`, exact with reveal.
3. Truncation: 20 values cut at 300 characters, each file marked partial=true with an exact count in `partial_reasons`; the value itself carries no marker.
4. Format sniffing: a file without a known extension (`java.security`) was parsed as nginx; 37 keys lost, 4 garbage items, format visible only per item.
5. Nested archives: default depth 3 is disclosed (partial=true, `depth_limit`, per-item `opened:false`). With `depth=4` Lite lists 91,153 of 91,155 oracle entries. 151 entries the harness called bogus come from a truncated nested archive that Lite recovers by header scan and discloses; all 151 exist in the genuine archive.
6. Vineflower: 8 nested archives return an honest error (6 contain no top-level classes, only nested jars; 2 Spring Boot layouts crash the decompiler), plus 2 timeouts at 300 s. Class lists are unaffected (separate operation); member lists for those 10 artifacts are absent. The "no classes in the input" text is misleading.
7. Kotlin/Scala members: of 880 members missing from Lite in 8 jars, 863 are compiler-synthetic or in anonymous classes; 17 are declared. Four sampled Lite-only members are bogus Kotlin names and three are attributed to the wrong class.
8. Go/Rust heuristics: excluded from the headline count and labelled (low confidence, `recovered:true`, partial=true); the earlier defect is fixed. All 56 Go heuristic items are interior `deferreturn` points, not functions; on a stripped Rust binary about 37 % of heuristic starts are call targets against 94 % for the analysed functions. 17 of 17 sampled Lite-only analysed functions on stripped Rust are real call targets that REA misses.
9. Unsupported architecture (s390x): honest `ghidra_import_failed`, but the message is a stack tail.
10. Conflicts: two file-type labels (an .aar called APK/DEX, a distribution zip called JAR) are Lite errors, low severity.

## Sample classification (400 rows, 391 unique)

Real Lite-only facts verified true 95; oracle-confirmed 65; scope or convention differences 76 (REA strings on text), 9 (REA splits long strings at 256 chars, PE subsystem label spelling), 2 (UTF-8 view); Lite shortfalls 67 (synthetic or anonymous members 66, one descriptor); disclosed depth limit 25; harness ordinal artefacts 38; no bundle reader 10; noise 4; Lite wrong 9 (8 unique).

## Remaining Lite defects

| Defect | Severity for a bank | One-line fix |
|---|---|---|
| Non-UTF-8 text silently replaced with U+FFFD, no encoding stated | HIGH | strict UTF-8, ISO-8859-1 fallback, report encoding and a partial reason when replacement occurred |
| Unknown extension sniffed as the wrong format (java.security as nginx) | MEDIUM-HIGH | density sniff for key=value, explicit `format` parameter |
| YAML custom tags dropped without a flag | MEDIUM | keep the tag text and add a partial reason |
| Multi-line ini values (tox.ini style) split into bogus keys | MEDIUM (flagged partial) | implement continuation lines |
| `java_members` fails on nested-jar-only archives, Boot layouts, 300 s timeouts | MEDIUM (honest error) | fall back to class-file member tables and descend into nested jars |
| Members from the decompiler outline: bogus names, wrong class attribution, synthetics omitted unstated | LOW-MEDIUM | read members from class-file tables |
| Flag-word masking regex hits `-p...` words in messages | LOW | mask only when the key or a following token is secret-like |
| 300-char cut has no per-value marker or override | LOW-MEDIUM | `max_value_chars` and per-item `truncated` |
| .aar and distribution zip mislabelled | LOW | require dex or classes before APK/JAR |
| NUL padding read as a key | LOW | scan the whole buffer for binary |
| Ghidra import failure message is a stack tail | LOW | map to unsupported architecture |
| Go `deferreturn` interior points promoted as heuristic functions | LOW | reject starts inside known functions |

## What this shows and does not show

Shows: on targeted hard cases Lite's disclosure is generally honest (partial flags with exact counts for truncation, depth limits, recovered archives, heuristic functions, timeouts), its facts are mostly correct, and it often exceeds the oracle (corrupt-archive recovery, depth 4, stripped-binary functions). One class of silent wrong data remains (non-UTF-8 text) plus a format misdetection and a few YAML/ini cases. REA has no key/value reader for text configuration and one weak disclosure on a truncated .NET bundle.

Does not show: results for real bank configuration estates (the corpus is public open-source files, 36 properties files, 23 nested archives); anything about files whose consumer encoding is known (the right decoding depends on the application); population error rates (samples are stratified toward oracle disagreements, so the 8 wrong rows are not a rate); correctness of Ghidra-derived content beyond function starts; decompiler fidelity; behaviour at larger scale or under adversarial input; the cause of the mips-be 600 s timeout.

Timeout reproduction: re-running the arm64 Go PE with a 2,400 s cap completed in about 12.5 minutes (4,083 functions against 4,055 in the oracle), so the 600 s timeouts are slowness of the analysis, not a hang. The mips-be timeout was not re-run.
