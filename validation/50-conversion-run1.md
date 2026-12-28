# Conversion run 1 - scores (mock A)

Spec-vs-truth comparison by an independent scorer. No fact text included.

## Summary against bars
| measure | result | bar |
|---|---|---|
| Fact recall (88 facts) | 92.6% (75 FOUND, 13 PARTIAL, 0 MISSING, 0 WRONG) | >= 85% |
| Hallucinations per component | javaee 1, system 1, all others 0 | <= 2 each |
| Evidence spot check (seeded random, 20 picks) | 20/20 pass | 20/20 (>= 18/20) |
| Cross-component traps flagged | 5 of 5 | - |

## Recall per component
| component | facts | FOUND | PARTIAL | MISSING | WRONG | recall |
|---|---|---|---|---|---|---|
| javaee (incl. datasource/JMS config) | 30 | 23 | 7 | 0 | 0 | 88.3% |
| dotnet_eod | 12 | 12 | 0 | 0 | 0 | 100% |
| rating_engine | 11 | 11 | 0 | 0 | 0 | 100% |
| web (incl. nginx/ratesvc config) | 9 | 9 | 0 | 0 | 0 | 100% |
| database | 9 | 8 | 1 | 0 | 0 | 94.4% |
| scheduler | 12 | 11 | 1 | 0 | 0 | 95.8% |
| installer | 3 | 1 | 2 | 0 | 0 | 66.7% |
| system | 2 | 0 | 2 | 0 | 0 | 50.0% |
| overall | 88 | 75 | 13 | 0 | 0 | 92.6% |

## Fact status (non-FOUND only; all other ids FOUND)
| id | status | flagged as could-not-determine |
|---|---|---|
| 6 | PARTIAL | no |
| 9 | PARTIAL | no |
| 18 | PARTIAL | no |
| 21 | PARTIAL | yes |
| 24 | PARTIAL | no |
| 25 | PARTIAL | no |
| 27 | PARTIAL | no |
| 67 | PARTIAL | no |
| 79 | PARTIAL | partly (masked by tool) |
| 84 | PARTIAL | no |
| 86 | PARTIAL | yes (marked assumed) |
| 87 | PARTIAL | no |
| 88 | PARTIAL | no |

## Hallucinations
| component | count | generic reason |
|---|---|---|
| javaee | 1 | ordering of two web filters stated opposite to descriptor |
| system | 1 | same filter-ordering error carried into request path |
| dotnet_eod, rating_engine, web, database, scheduler, installer | 0 | - |
Items marked could-not-determine, assumed or inferred were not counted.

## Evidence check
- 20/20 sampled citations: cited id exists and the evidence contains the claimed fact.
- Location caveat: 10 of 83 citations (8 distinct ids, all in the web spec) resolve to litehome/web/*.raw.json, not litehome/evidence/. Strict location 73/83; lenient 83/83. Content of those files not checked.
- Claim tagging: 66 evidence-citing lines vs 27 "manual cross-check" lines (about 71% / 29% of tagged lines); 18 lines in the system spec are attributed to other specs.

## Traps
| trap | flagged |
|---|---|
| a (Java vs SQL threshold boundary) | yes |
| b (rounding mode difference SQL vs batch) | yes |
| c (timer-based fee assessment not in scheduler) | yes |
| d (dormant integer halving) | yes |
| e (fixed 365-day basis) | yes (leap-year aspect not explicit) |

## Lite defects, ranked by impact on recovery
1. unpack (NSIS installer): returns a small subset of header strings, no values, no opcode decode; manual decompression needed; left installer facts partial.
2. java_descriptors: masks non-secret init-param names along with secret values; the secret value needs reveal_secrets; one fact stayed unrecovered.
3. sched_jobs: ON/DOACTION elements not parsed (false dangling condition, missing fallback edge), self-delete outconds flagged as cycles, job attributes dropped, cross-day edges not marked.
4. script_outline: heredoc bodies lost (sftp batch dirs/verbs), command text truncated, `|| exit N` codes missing, paged by default, spurious facts.
5. sql_outline/sql_rules/sql_deps: wrong nullability, dropped index INCLUDE/WHERE and sequence attributes, missing CASE ELSE branches and constants, truncated arithmetic, no control-flow context, alias names reported as tables.
6. web_* tools on minified JS: config_read misparses JS config, framework not detected, low rule/constant/endpoint-parameter recall, route detail missing; no HTML template tool.
7. No SQL seed-data (INSERT) reader.
8. Native tools: main split into fragments, PE decompile drops variadic args, no disassembly, silent empty read_bytes output, no relocation-aware pointer resolution, noisy find_constant.
9. bundle_map: no content for EAR, sparse first page, missing host/port symbols, noisy edges.
10. net_decompile requires explicit type; no unused-config-key cross-check.
11. java_decompile one class per call; ejb-jar bean list incomplete without warning.
12. Cosmetic: boilerplate per call, trailing non-JSON line, id length inconsistency, web evidence stored in a different directory, two paging mechanisms, no --help.
