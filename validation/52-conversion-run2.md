# 52 - Conversion run 2 scoring (mock bank B)

Method: three agent groups (X: native/.NET/installer/config; Y: Java/PL-SQL/schema; Z: scripts/schedulers/web/system) wrote specs from the delivered artifacts using Lite only. Scored against the hidden fact list (107 facts) and 20 planted cross-component traps. Detail with truth text is kept outside the repo.

## Recall (FOUND=1, PARTIAL=0.5, MISSING/WRONG=0)
Overall: 94 found, 11 partial, 1 missing, 1 wrong -> 99.5/107 = 93.0%.

| group | facts | found | partial | missing/wrong | recall |
|---|---|---|---|---|---|
| C settle | 39 | 37 | 2 | 0 | 97.4% |
| Java | 18 | 17 | 1 | 0 | 97.2% |
| .NET | 14 | 12 | 2 | 0 | 92.9% |
| PL/SQL | 12 | 9 | 2 | 1 | 83.3% |
| Scripts | 8 | 8 | 0 | 0 | 100% |
| Schedulers | 7 | 6 | 1 | 0 | 92.9% |
| Web | 5 | 4 | 1 | 0 | 90.0% |
| Installer/config | 4 | 1 | 2 | 1 | 50.0% |
| System (traps) | 20 | 16 | 4 | 0 | 90.0% |
By spec group: X 93.0%, Y 91.7%, Z 95.0%.

Fact ids not fully found: partial 20, 34, 55, 58, 70, 74, 82, 94, 99, 105, 106; missing 83 (not recoverable from artifacts); wrong 107. No fact was marked "could not determine" by an agent.

## Hallucinations (contradicted or unsupported claims)
| component | count | reason |
|---|---|---|
| native settle | 0 | none |
| .NET fee/fx/soap | 0 | unknowns were labelled |
| installer + config | 1 | one claim about which scripts read an environment file is unsupported |
| Java | 0 | none |
| PL/SQL + schema | 0 | none |
| scripts | 0 | none |
| schedulers | 0 | none |
| web | 0 | none |
| system view | 1 | one logging-config statement contradicts the delivered code |
Max per component: 1 (bar <= 2).

## Evidence spot check
Seed 42, 20 claims drawn at random from the 62 spec lines that cite a resolvable Lite evidence id (`shuf --random-source=<(yes 42)`). Result 20/20: id exists and content supports the claim (bar >= 18). All 81 distinct ids cited in the specs resolve to evidence files. Caveat: many ids are on section header or evidence-summary lines that cover a block.
Share of facts recovered from Lite output vs manual reads: about 75% Lite, 23% manual (estimate; 53 of 515 non-empty spec lines are tagged manual). Manual reads were needed for these artifact types: Perl, PowerShell, Quartz job XML, WAR resource files (bean XML, rules XML, properties), JS config/app objects, PL/SQL procedural bodies, SQL seed rows, extra scheduler attributes.

## Traps (by trap number)
Flagged yes: 1, 2, 3, 4, 5, 7, 8, 10, 11, 12, 13, 14, 16, 17, 19, 20 (16).
Partial: 6, 9, 15, 18 (4). Not flagged: none.

## Lite defects, ranked (tool and problem only)
1. script_outline: no Perl or PowerShell parser; files skipped silently with no warning (blocked structured recovery of all script rules).
2. java_descriptors / config_read / unpack: resource files inside a WAR unreadable or misclassified (bean XML, rules XML, properties, context fields).
3. sched_jobs: Quartz job XML returned empty unnamed jobs.
4. sql_outline / sql_rules: no procedural bodies, no seed-row extraction, dialect misdetected, some functions not flagged.
5. config_read / web_constants / web_secrets / web_endpoints: JS config object literals and request-header setup not read; split secrets missed.
6. native_decompile (mcsettle): fused main with duplicate fragment files, no disassembly, no struct-table dereference, unsimplified bit idioms.
7. msi_table / identify: one call per table, no summary, cabinet and summary info unavailable, format shown as unknown.
8. config_read: last key dropped; wrong `timeout` classification.
9. java_decompile: nested class returns outer; no all-classes mode; source only in JSON field.
10. bundle_map and cross-artifact checks: single path only, noisy symbols, no shared-constant or file-name-pattern comparison.
11. Cosmetic: non-JSON trailer line, mixed evidence id lengths, verbose limitation text, vendor noise in web tools.
12. net_* : no decimal-scale evaluation, no config-key to consumer link.

Artifact types with no usable Lite tool: Perl, PowerShell, Quartz job XML (tool returns empty), bean/WAR resource XML and properties, JS config object literals, PL/SQL procedural bodies and SQL seed rows, MSI cabinet. Agents compensated with plain file reads marked manual, own validators and Python reimplementations, hand decoding of native tables, and explicit could-not-determine lists.

No overall pass/fail is stated here.
