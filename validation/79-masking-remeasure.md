# 79 - Masking re-measurement (rounds 11 and 12 code)

Date: 2026-12-29 (UTC). Source data (outside the repo, holds fake secret-shaped strings): /home/user/eval/difftest/results12 (harness12). This report holds counts only.

Label: the masking policy was designed with knowledge of these files, so these numbers are optimistic and are not a fresh-corpus result. The round-11 fixes targeted the four strict-mode leaks seen in this corpus (csv quoted comma, Base64 Basic in a constant pool, nested deflated jar, non-ASCII neighbour), so the strict improvement is expected by construction.

Method: same as report 76 (slice-5 mask files + slice-6 files, 63 files, same tool x file matrix, default parameters, standard and strict by LITE_MASK_POLICY), plus `script_secrets` on every text file. 2,989 calls per run (2,118 default-parameter calls; 1,974 ok standard, 1,972 strict; errors are the same refusal classes as before). A secret span is LEAKED if its value appears in any tool's raw JSON output.

## Leaks (distinct secret spans; instances = tool x operation x span)
| | previous standard | now standard | previous strict | now strict |
|---|---|---|---|---|
| slice 5 spans (of 90) | 2 (4 inst.) | 2 (4 inst.) | 0 | 0 |
| slice 6 spans (of 193) | 33 (117 inst.) | 32 (106 inst.) | 4 (10 inst.) | 1 (3 inst.) |
| all | 35 | 34 | 4 | 1 |
| leaks only in persisted evidence | 0 | 0 | 0 | 0 |
| re-encoded (Base64/hex) leaks | 0 | 0 | 0 | 0 |

Standard, per tool (distinct spans, slice 6): strings_scan 28 -> 26, archive_resources 11 -> 8, config_read 9 -> 5, script_outline 5 -> 5, java_strings 4 -> 4, native_strings 3 -> 4, native_dossier 3 -> 4, native_decompile 2, native_decompile_batch 2, sql_seed 1, sql_rules 1 -> 0. slice 5: strings_scan 2. `script_secrets` leaked 0 spans in either mode.
Strict, per tool: archive_resources 1 (2 inst.), script_outline 1 (1 inst.); config_read and java_strings now 0 (previous 1 and 2).

Standard-mode change after round 12: 2 spans no longer leak (a Java constant-pool password, a Spring annotation password); 1 span newly leaks (a k8s env-list password, `archive_resources` on a wrapped YAML, 2 instances; masked in the previous run). Net 35 -> 34 spans, but not a monotone improvement: one regression. Standard-mode leak counts per corpus did not rise (slice 5 equal, slice 6 33 -> 32).
Strict remaining leak: the password next to non-ASCII characters (`archive_resources`, `script_outline`).

## Usability and over-masking
| | previous | now |
|---|---|---|
| ordinary config_read values masked, standard | 62 / 453 (13.7%) | 64 / 458 (14.0%) |
| ordinary config_read values masked, strict | 93 / 453 (20.5%) | 94 / 458 (20.5%) |
| benign spans hidden by config_read (exact value check), standard / strict | 21 / 22 | 23 / 24 |
| benign spans over-masked, any tool (heuristic, distinct), standard c5 + c6 | 20 + 39 | 25 + 42 |
| same, strict | 24 + 45 | 29 + 47 |

The item base grew from 453 to 458 (csv rows now read; 2 csv benign spans hidden). The distinct-span increase comes from the new `script_secrets` tool (28 benign spans, same set as `script_outline`); per-tool config_read, strings_scan, archive_resources are unchanged or lower.

## Ordinary strings masked on 10 corpus binaries (standard mode, reveal=true output vs default output, files never executed)
Files: 6 ELF (libsodium, psutil, zip, base64, libvips, Qt5 xcb) and 4 jars (okhttp, commons-lang3, snakeyaml, slf4j-api).
| tool | strings | masked | fraction |
|---|---|---|---|
| strings_scan (10 files) | 63,298 | 85 | 0.13% |
| java_strings (4 jars) | 4,241 | 6 | 0.14% |
| native_strings (4 ELF, Ghidra) | 3,633 | 159 | 4.38% |
| all | 71,172 | 250 | 0.35% |

Report 78 measured 2.44% before round 12 on a different 16-file set (0.22% after); not the same files, so not directly comparable. native_strings is dominated by one file: libsodium 148 of 930 (underscore-joined C identifiers with digits, 20+ characters); the other three ELF files hold 11 of 2,703 (0.41%). okhttp strings_scan 62 masked of 10,241: mostly short random-looking byte runs inside compressed jar data and class path names.

## script_secrets (same output in both modes) vs oracle
| group | files | oracle secret spans | found (value exact, reveal) | missed | findings | findings on a line with no oracle secret |
|---|---|---|---|---|---|---|
| script files (sh, ps1, sql, Dockerfile, crontab, python) | 7 | 50 | 44 (88%) | 6 | 49 | 4 (3 on lines with no oracle span, 1 on a benign-span line; 2 of the 4 are commented header lines) |
| other text (config, yaml, xml, ini, csv, js, java, txt) | 50 | 216 | 152 (70%) | 57 by value or line | 216 | 53 (25 no oracle span, 28 on benign-span lines) |

The tool is documented for script-like files; the second row is informational. 13 findings in the other-text group carry a value equal to an oracle benign span. Findings not matching the oracle were not adjudicated and may include real credentials the oracle did not label. Slowest script_secrets call 0.8 s.

## Other checks
- 36 of 36 synthetic checks pass (cache_purge, LITE_ALLOWED_ROOTS cases, web_secrets and bundle_map reveal, reveal_keys exactness, 0700/0600 permissions on a fresh home).
- Reveal: reveal=true shows more than default in 50 of 57 config_read runs (standard); reveal_keys full path reveals the target in 48 of 52 files in standard (47 of 51 before) and 45 of 48 in strict (44 of 47); leaf-only reveals nothing in standard (0 of 40) and in 3 of 37 strict runs (same 3 as before); `reveal_leaf=true` opt-in works (34 of 40 standard, 32 of 37 strict). archive_resources full-key reveal: 37 of 52 standard, 34 of 48 strict (previous 12 of 51, 10 of 47; improved by round 11, still not complete).
- Labelling: `masking` and `untrusted_content` present on all 2,989 responses in both runs; policy label matches the requested policy in all.
- Persisted LITE_HOME: raw decompile/unpack/bulk caches still hold secrets by design (web 13, java 12, bulk 3 spans); evidence records hold 34 spans in standard (36 before) and 1 in strict (4 before). Permission violations: 0.
- Timing: median 0.6 s, p95 1.1 s, max 85 s (two Ghidra operations on one ELF over 60 s, e_native_info and R_native_strings; previous max 51 s). Both runs executed in parallel on a loaded 4-core host, so absolute times are inflated.
- No timeouts. Processes: the harness left no daemons running; two Lite daemons started by other sessions before this run were left alone.
