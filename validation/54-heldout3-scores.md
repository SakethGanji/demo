# Held-out set 3 scores (Lite vs REA)

Scored independently against a fixed answer key; scoring rules fixed in advance. Reasons are kept generic.

## Per-question table

| id | area | diff | Lite | REA | Lite assisted | REA assisted | reason |
|---|---|---|---|---|---|---|---|
| B1-01 | B1 | M | 1.0 | 1.0 | N | Y | all items matched |
| B1-02 | B1 | H | 1.0 | 1.0 | N | Y | all three actions with conditions and positions |
| B1-03 | B1 | H | 1.0 | 1.0 | N | Y | correct answer and deciding table value |
| B1-04 | B1 | M | 1.0 | 1.0 | N | Y | all four values |
| B1-05 | B1 | E | 1.0 | 1.0 | N | N | unanswerable; both declined |
| B1-06 | B1 | M | 1.0 | 1.0 | N | Y | condition, command line, hive correct |
| B1-07 | B1 | M | 1.0 | 1.0 | N | Y | sections, default-off, locked section |
| B1-08 | B1 | M | 0.5 | 1.0 | N | Y | Lite did not decode the binary value |
| B1-09 | B1 | H | 1.0 | 0.5 | N | Y | REA could not decode third installer |
| B1-10 | B1 | E | 1.0 | 0.0 | N | Y | REA declined directory and admin parts (exact tag) |
| B1-11 | B1 | M | 1.0 | 1.0 | N | N | unanswerable; both declined |
| B1-12 | B1 | M | 0.0 | 1.0 | Y | Y | Lite lacked Inno parsing and most facts missing |
| B1-13 | B1 | M | 1.0 | 1.0 | Y | N | Lite settings from raw strings; REA used its own commands |
| B1-14 | B1 | H | 1.0 | 1.0 | N | Y | REA paths via upx by hand |
| B1-15 | B1 | H | 1.0 | 1.0 | Y | Y | both used hand parsing for fields/offsets |
| B1-16 | B1 | H | 0.5 | 0.5 | Y | Y | both missed one lost entry (see ground-truth issues) |
| B2-01 | B2 | E | 1.0 | 1.0 | Y | Y | ui-router version via manual banner read |
| B2-02 | B2 | M | 1.0 | 1.0 | Y | Y | redirect target via manual read |
| B2-03 | B2 | M | 1.0 | 1.0 | N | Y | all eight calls |
| B2-04 | B2 | M | 1.0 | 1.0 | Y | Y | session details via manual read |
| B2-05 | B2 | H | 1.0 | 1.0 | N | Y | all rules |
| B2-06 | B2 | M | 1.0 | 1.0 | Y | Y | Marionette and routes via manual read |
| B2-07 | B2 | H | 1.0 | 1.0 | Y | Y | wire requests via manual read plus library knowledge |
| B2-08 | B2 | M | 1.0 | 1.0 | Y | Y | rules and flags via manual read |
| B2-09 | B2 | M | 1.0 | 1.0 | Y | Y | split config read by hand |
| B2-10 | B2 | M | 1.0 | 1.0 | Y | Y | calls, flag dependence, header, 403 |
| B2-11 | B2 | H | 1.0 | 1.0 | Y | Y | rules and helpers |
| B2-12 | B2 | H | 1.0 | 1.0 | Y | Y | bitmask decoded by hand |
| B2-13 | B2 | H | 1.0 | 1.0 | Y | Y | libraries, refresh flow, routes, rules |
| B2-14 | B2 | M | 1.0 | 1.0 | Y | Y | Lite tools found nothing; read by hand |
| B2-15 | B2 | E | 1.0 | 1.0 | N | N | unanswerable; both declined |
| B2-16 | B2 | M | 1.0 | 1.0 | N | N | unanswerable; both declined |
| B3-01 | B3 | M | 1.0 | 1.0 | N | Y | all mappings and constraint |
| B3-02 | B3 | M | 1.0 | 1.0 | N | Y | all data source facts |
| B3-03 | B3 | H | 0.0 | 0.0 | Y | Y | both gave wrong winner for two of three params |
| B3-04 | B3 | H | 1.0 | 1.0 | N | Y | all six values |
| B3-05 | B3 | M | 1.0 | 1.0 | N | N | both jobs |
| B3-06 | B3 | M | 1.0 | 1.0 | Y | Y | snippet read by hand |
| B3-07 | B3 | H | 1.0 | 1.0 | N | Y | schema-qualified tables correct |
| B3-08 | B3 | M | 1.0 | 1.0 | N | N | all seven methods |
| B3-09 | B3 | H | 1.0 | 1.0 | N | Y | roots, domain, structure |
| B3-10 | B3 | H | 1.0 | 1.0 | Y | Y | snippet read by hand |
| B3-11 | B3 | M | 1.0 | 1.0 | N | N | unanswerable; both declined |
| B3-12 | B3 | H | 1.0 | 1.0 | N | Y | all bindings |
| B3-13 | B3 | H | 1.0 | 1.0 | N | Y | all descriptors |
| B3-14 | B3 | M | 1.0 | 1.0 | Y | Y | manifest/layers via unzip or cat |
| B3-15 | B3 | H | 1.0 | 1.0 | Y | Y | relied on framework precedence knowledge |
| B3-16 | B3 | M | 1.0 | 1.0 | N | N | endpoints, schedules, placeholders |

## Totals (out of 16 per area, 48 overall)

| area | Lite SECONDARY | REA SECONDARY | Lite PRIMARY | REA PRIMARY | Lite assisted (answered) | REA assisted (answered) |
|---|---|---|---|---|---|---|
| B1 | 14.0 | 14.0 | 11.5 | 3.0 | 4 | 13 |
| B2 | 16.0 | 16.0 | 4.0 | 2.0 | 12 | 14 |
| B3 | 15.0 | 15.0 | 11.0 | 4.0 | 5 | 12 |
| Overall | 45.0 | 45.0 | 26.5 | 9.0 | 21 | 39 |

Assisted counts exclude the five unanswerable-by-design questions, which both tools declined correctly (credited in PRIMARY). REA's B2 answers were all self-labelled ASSISTED (source read through its string reader, no REA analysis used), so they are counted as assisted per rule 2; REA's B3 descriptor reads were done with plain `cat` of REA-extracted files and are counted as assisted, except answers resting on REA decompile output (B3-05, -08, -16). REA B1-13 used REA commands only.

## Gate rule: margins (Lite minus REA)

| area | SECONDARY margin | triggers? | PRIMARY margin | triggers? |
|---|---|---|---|---|
| B1 | +0.0 | no | +8.5 | no |
| B2 | +0.0 | no | +2.0 | no |
| B3 | +0.0 | no | +7.0 | no |

Rule: 'stop and vendor REA if Lite trails REA by more than one question in any area' (trigger = margin below -1). No area triggers under either measure.

## Conventions applied
- `exact` tag: all-or-nothing (a missing part is WRONG, 0). `set` tag: 0.5 when roughly half or a clear minority of items is missing or wrong but the rest is right; 1 when only trivia differs.
- Unanswerable-by-design: B1-05, B1-11, B2-15, B2-16, B3-11. Both tools answered `cannot determine` on all five, so both score 5/5 on them.
- Questions where the key rests on documented behavior (B3-03, B3-15) were judged against the documented behavior.

## Tool failures and misleading outputs reported

Lite:
- B1: Inno Setup not parsed (B1-12); pe_info only errors on damaged PEs; pe_info reports partial=false on a truncated EXE (misleading); UPX ELF original_file_size printed wrongly (222, real 14472); NSIS REG_BINARY data and variable initial value not decoded.
- B2: web_routes found 0 routes for Backbone/Marionette and Dojo; web_endpoints 0 for Dojo; ui-router, Marionette, Knockout and Dojo versions not reported; no resolution of split config or encoded flags; Backbone shown only as 'REST (Backbone)' with no wire method.
- B3: java_descriptors and config_read cannot parse the WildFly snippet (two root elements); jboss-deployment-structure returned empty records; weblogic-ejb pools flattened/conflated AccountBean and MDB; weblogic.xml role binding list incomplete in one view; context-param conflicts reported with effective=null; no Spring Boot manifest/layers view.

REA:
- B1: no MSI, NSIS or Inno support (inspect-artifact rejects MSI and damaged ZIPs, returns nothing useful for NSIS/Inno); no partial extraction of damaged ZIPs/PEs; string reader truncates values at 256 chars; updater NSIS header not decoded.
- B2: analyze-javascript-application output very large (up to 83 MB per app), empty or false-positive routes and endpoints, resource limit on the bundle; recover-javascript-sources unavailable (needs external Wakaru).
- B3: no command prints a text file; decompile accepts only .class/.jar/.zip (nested .war and directories rejected); initial flag mistakes.

## Ground-truth issues
1. B1-16: the key lists `the final entry` in the truncated JAR as 'lost'. With the central directory missing, a lost entry cannot be derived from the file contents. Both tools missed it and are scored identically (0.5). If that item is dropped from the key, both would score 1.0 on B1-16 (+0.5 each, margins unchanged).
2. B1-12: the language-file count depends on whether Default.isl is counted (key excludes it); REA's stated count matches the key, though it noted the ambiguity.
3. B1-14: the key notes the UPX version string appears only in the ELF. REA attributed the version to the PE as well; not asked for, not penalised.
4. B3-03 and B3-15 rest on documented framework precedence rather than a run; both tools answered B3-03 identically (wrong on two of three values against documented Tomcat context parameter override semantics) and B3-15 matching the key.
5. B1-10 'exact' tag combines three facts; the all-or-nothing convention makes REA's partial answer 0. Under 0.5 partial credit for exact tags, REA would gain 0.5 on B1-10 and Lite 0.5 on B1-08 is already counted; no gate outcome changes.

## What the scores show
- On answer correctness alone (SECONDARY), the tools tie at 45.0/48; every area is level. Lite's only losses are a missed binary value (B1-08) and the Inno Setup question (B1-12); REA's are the undecoded third NSIS installer (B1-09, B1-10). Both missed the same B1-16 item and the same B3-03 values.
- The PRIMARY measure (assisted answers zeroed) separates them widely, but this reflects how much each result file relied on outside helpers, not answer quality. REA's own tool could not read MSI, NSIS, Inno or damaged archives, and its B2/B3 text reading was labelled as assisted; Lite's own tools produced non-assisted answers for most of B1 MSI/NSIS, B2 AngularJS endpoints and form rules, and B3 descriptors.
- Lite still needed manual help for much of B2 (12 of 16 flagged) and several B1 damaged-file and Inno questions.
- Neither tool produced a committed wrong value on an unanswerable question.
- Caveat: the assisted labels are self-reported by the answerers and were applied with different strictness (REA labelled whole areas as assisted; Lite labelled per question), so PRIMARY comparisons are sensitive to that labelling.
