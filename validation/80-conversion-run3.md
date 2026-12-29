# 80 - Conversion run 3 scoring (synthetic mock B)

Scorer: independent. Inputs: hidden fact list (107 facts, 20 planted traps), source of truth, golden vectors (178). Agents X/Y/Z worked from the delivered artifacts with Lite only (newer Lite than run 2). Same split: X = native settle, .NET fee/fx/soap, installer, config; Y = Java WAR, PL/SQL, schema; Z = scripts, schedulers, web, system view. Counts only; no corpus values reproduced.

## 1. Fact recall (found = 1, partial = 0.5, missing/wrong = 0)

Overall: 92 found, 13 partial, 2 missing, 0 wrong -> 98.5/107 = **92.1%** (run 2: 93.0%).

| component | facts | found | partial | missing/wrong | recall | run 2 |
|---|---|---|---|---|---|---|
| C settle (1-39) | 39 | 37 | 2 | 0 | 97.4% | 97.4% |
| Java WAR (40-57) | 18 | 16 | 2 | 0 | 94.4% | 97.2% |
| .NET (58-71) | 14 | 12 | 1 | 1 | 89.3% | 92.9% |
| PL/SQL (72-83) | 12 | 9 | 2 | 1 | 83.3% | 83.3% |
| Scripts (84-91) | 8 | 8 | 0 | 0 | 100% | 100% |
| Schedulers (92-98) | 7 | 5 | 2 | 0 | 85.7% | 92.9% |
| Web (99-103) | 5 | 4 | 1 | 0 | 90.0% | 90.0% |
| Installer/config (104-107) | 4 | 1 | 3 | 0 | 62.5% | 50.0% |
| Cross-component traps (T1-T20) | 20 | 13 | 6 | 1 no | 80.0% | 90.0% |

By spec group: X 53/57 = 93.0% (run 2 93.0%), Y 27/30 = 90.0% (91.7%), Z 18.5/20 = 92.5% (95.0%).

Non-found facts and why (ids from the hidden list):
- Partial 34, 35: M line / Z line detail (rejected records create no M line; Z rejected count includes non-detail R01 lines) not stated.
- Partial 42: hand-rolled bean factory described by behaviour but "no Spring bundled" not stated. Partial 55: context values right; "properties JDBC URL repeated and unused" not stated.
- Partial 58: operation signatures right, but the service-contract attributes (name/namespace) never mentioned. **Missing 70**: the inert `system.serviceModel` config section is not mentioned anywhere (run 2 had it partial).
- Partial 81: logic right, seeded outcome (7 done / 1 failed) not written in the spec (the rewrite does produce it). Partial 82: unique index found, "no transaction-kind column" not stated. Missing 83: golden reference translation unrecoverable by design.
- Partial 94: Z records `max_exit_success 4` as "tolerates 1-4" and X records mcsettle exit 3 = trailer mismatch, but nobody joined them (same gap as run 2). Partial 98: Quartz values right; "job classes absent from the WAR" left as "not checked by me".
- Partial 99: routes and navigate-on-empty-hash found; double dashboard render not stated.
- Partial 105: bin contents right; MSI default dir vs hard-coded D:\MCS not flagged (Unix-vs-Program-Files flagged). Partial 106: values right; "env tolerance/window keys read by nothing" only said for scripts. Partial 107: log4j file listed, but "no effect on delivered code" not said. Unlike run 2 there is **no wrong fact** (run 2's wrong log4j "consistent" claim is gone).
- Gains over run 2: fact 20 (full 24-row rate table in spec text), 74 (all four seed discrepancies), 82 partially, 55/58 mostly; losses: 70, 98 (stated unknown), 106/107 stay partial; trap coverage lower because nobody wrote a unified system spec (see 4).

## 2. Golden vectors (178)

Harness: `run_golden.py` per component, each agent's own `python/` CLI, no template tricks except one name map for PL/SQL.

| component | passed/total (raw, as the interface doc names functions) | by value |
|---|---|---|
| settle | 26/26 | 26/26 |
| fraud | 27/27 | 27/27 |
| auth | 17/17 | 17/17 |
| fee | 18/18 | 18/18 |
| fx | 18/18 | 18/18 |
| soap | 6/6 | 6/6 |
| plsql | 2/32 (golden uses short function names; agent used full package names) | 32/32 |
| recon | 17/17 | 17/17 |
| xfer | 17/17 | 17/17 |
| **total** | **148/178 raw** | **178/178 by value** |

Same as run 2 (148 raw / 178 by value). With a fixed short-to-long name map, PL/SQL is 25/32 raw; the 7 remaining are formatting only: two ORA error lines use a colon after the code, and five procedure vectors print only the settle id or "p_done=.. p_failed=.." instead of the summary line.
Partly checkable (6, same as run 2): plsql-27, 28, 30, 31, 32 and 29/17 (error text). For 27, 28, 32 the settlement row values (gross, fee, interchange cost, reserve, net) were read from the agent's in-memory table and match the vector exactly; 30 (NULL id) and 31 (7 done, 1 failed) match; 17/29 match by ORA code and text. The golden output format for procedures is not derivable from artifacts, so a raw match was impossible.
Agents' own pytest: X 19 passed, Y 32 passed, Z 32 passed (run by scorer; note pytest rewrote cache files under the group tests dirs).

## 3. Hallucinations and evidence

Sample: 30 spec claims across X (10), Y (10), Z (10), each checked against source of truth plus the evidence they cite (CLI contract, ports/dirs, limits, sequences, seed row counts, JIL attributes, bat/ps1 exit codes, WSDL address, WAR/MSI sizes, 34 installed files, config constants). Result: **0 contradicted claims**. Observations:
- Unsupported-but-labelled items (not counted): X "exit 134 for unhandled .NET exceptions" (marked L/unknown), Z PowerShell sort order, Z Autosys unit of term_run_time (marked M).
- Mild misdescription (counted 0, behaviourally equivalent): X says CLI args are "consumed as pairs"; actual loop is per-token with -i/-o consuming a value; results identical in all cases tried.
- Citation defects (2): one X evidence id has a transcription typo (resolves to nothing; the true record exists with a different last character); Z cites the Autosys job listing evidence for `max_exit_success` although that record does not contain it (the spec marks the attributes as a manual cross-check elsewhere, and Z's own feedback says the tool drops them).
- Hallucination count: **0** contradicted (run 2: 2). Citation defects: 2.
- Evidence existence: 70 of 71 distinct 12-hex ids cited in specs resolve to files in the agents' own litehome (X 27/29 where one is a GUID fragment from the MSI code and one is the typo above; Y 22/22; Z 21/21). 18 ids content-checked (key claim present in the record): 17 pass, 1 fail (the Autosys attribute case above).
- Share from Lite output vs manual: 83 spec lines carry resolvable ids of 360 non-empty lines; 20 lines say "manual". Roughly 80-85% of facts rest on Lite output (run 2: about 75%).

## 4. Traps (T1-T20: yes = flagged as inconsistency, partial = one side or consequence missing, no = not flagged)

| trap | result | note |
|---|---|---|
| T1 rounding differs across components | partial | each component states its own mode; Y explicitly defers the comparison; nobody states the same tie gives different cents |
| T2 chargeback windows | yes | X, Y, Z all list native/yaml 60, seed 45, env 90, default 90 |
| T3 holidays | yes | exact differing dates listed |
| T4 reserve | yes | 2% default vs 5% for casino MCC vs keyed-only rule |
| T5 settlement lag | yes | package has zero lag vs C/yaml lags |
| T6 interchange seed vs C | yes | DSC 78/79, wildcard, missing row, dated rows (run 2 partial) |
| T7 fraud thresholds | yes | three sources, dead values, UI 50, newCard 14 vs 12 |
| T8 recon variants | yes | tolerance, exit spaces, wrapper mapping, env vs yaml |
| T9 max_exit_success 4 hides codes 1-3 | partial | same gap as run 2 |
| T10 file naming SETL vs MCS_SETL, ack ambiguity | yes | |
| T11 Quartz vs Autosys | partial | 02:30 collision and 45 vs 35 retention flagged; "classes absent from WAR" left unknown |
| T12 cross-platform paths | yes | |
| T13 fee models | partial | min fee 5 vs 10 flagged; Y defers tier comparison to other group |
| T14 FX | yes | PLUS 160 and CAD override flagged |
| T15 inert serviceModel | **no** | not mentioned at all |
| T16 FTP vs SFTP, literal password var | yes | |
| T17 web | partial | stub FX, unimplemented admin API, header on every call flagged; "key never checked" and double render missing |
| T18 log4j no effect, credential users | partial | credential identities flagged; log4j effect missed |
| T19 reject text widths | yes | |
| T20 hidden limits/dead code | yes | |

13 yes, 6 partial, 1 no (run 2: 16 / 4 / 0). Nothing was silently resolved: where the agents chose an effective value (fraud thresholds, FX markup) they flagged the conflict and gave the evidence. Cause of the drop: run 3 gave each group only its own components and Z's system view covered only Z's cross-links; run 2 had the same split, but the cross-trap items T1, T9, T15, T18 needed a merge step nobody owned.

## 5. Run 2 versus run 3 per component

| component | run 2 | run 3 | delta |
|---|---|---|---|
| settle | 97.4 | 97.4 | 0 |
| Java | 97.2 | 94.4 | -2.8 |
| .NET | 92.9 | 89.3 | -3.6 |
| PL/SQL | 83.3 | 83.3 | 0 |
| scripts | 100 | 100 | 0 |
| schedulers | 92.9 | 85.7 | -7.2 |
| web | 90.0 | 90.0 | 0 |
| installer/config | 50.0 | 62.5 | +12.5 |
| traps | 90.0 | 80.0 | -10.0 |
| overall facts | 93.0 | 92.1 | -0.9 |
| golden raw / by value | 148 / 178 | 148 / 178 | 0 |
| hallucinations | 2 | 0 | -2 |
| wrong facts | 1 | 0 | -1 |
| Lite calls (X/Y/Z) | 51 / ~47 / 34 | 43 / 36 / 28 | about -19% total |
| lines of Python rewrite (all groups, excluding tests) | not measured | 2,579 (tests 769) | |

Reading: accuracy is flat within noise (one fact is under 1%); the differences are single partial facts, not new errors. Lite changes did show up as fewer calls, no wrong facts, no manual-only artifact types (Perl, PowerShell, Quartz, WAR resources, web all had tool output this time), and a larger share of Lite-backed lines. The dips are items that need a join across components rather than reading one artifact.

## 6. Lite feedback themes (all three LITE-FEEDBACK.md files, deduplicated; severity as the agents or scorer judge it)

High (would have produced a wrong or missing rule if trusted):
1. Autosys job listing drops most attributes (max_exit_success, n_retrys, watch file, term_run_time, alarm fields, log files, description). Forced a manual read of the JIL (Z).
2. Web: identify names only jQuery; endpoint, rule and constant tools surface vendor-library noise and miss the app's own constants, headers set globally, fraud query parameters, SOAP body/action, threshold comparisons. No paged viewer for the beautified app source (Z).
3. Archive/descriptor: bean-wiring and threshold precedence conflict not detected (reports zero conflicts while three layers define the same key); class defaults never related to property keys (Y).
4. Native: decompile of a stripped ELF yields a split main with duplicated fragments and fake giant stack arrays; no disassembly listing, no struct-table detector (stride guessed wrong once and gave plausible garbage), short string literals hidden by the minimum length (X).

Medium (misleading or costly):
5. config_read classifies scheme names, window days, settle paths as timeout (all three groups).
6. Script outline gives a fact list not control flow: exit-code priority chains, batch-line templates by mode/protocol, constant folding (109-char layout) missing; documented-vs-actual exit-code diff missing; Perl getopt semantics not modelled (Z).
7. Cross-component: bundle_map references are noisy and paged two items at a time; no constant-reconciliation tool (same literal in native table, seed, yaml, .NET), no "dangling reference" list (script or SQL named in a job but not shipped), no config-keys-consumed-by-code link for the .NET assembly config (X, Y, Z all asked for it; this is the source of the missed joins in section 4).
8. SQL rules: TRUNC reported as truncate toward zero; MAX-over-overlapping-rows and NVL-with-zero quirks not modelled; GREATEST/DECODE tables not evaluated; no caller cross-reference (Y).
9. Java decompile of nested classes returns the outer class; output text is JSON-escaped on one line (Y).
10. MSI dump default shows only the index and first tables because of the output budget; raw evidence file had to be opened (X). Quartz XML entries emitted as invented pseudo-elements; cron humaniser wrong for step expressions; first-field-only listing hides absence of timezone/misfire (Z).
11. Descriptor masking: two ordinary values (container auth mode) came back masked in the WAR descriptors (Y).

Low:
12. Trailing non-JSON line after the JSON breaks `json.loads` (X and Y); boilerplate on every call (engine, limitation, masking, text_decoding); every web result flagged partial with a generic reason; off-by-one line counts; verbose number items; no per-tool `--help` (parameters guessed); inconsistent first-page budget; PE decompile includes CRT noise (X, earlier run).
Missing tools requested: native disassembly range, BCD/zoned/bitmask annotation, script decision table, web source pager, cross-file constant finder, documented-vs-real exit diff, config-consumer cross-reference, expression evaluator for DECODE.

## 7. Hard rules, masking, calls

| group | Lite calls (from call log and CALLS.md) | notes |
|---|---|---|
| X | 43 (incl. one tool listing) | 10 native byte reads, 5 .NET decompiles |
| Y | 36 (+3 listings) | about 22 Java decompiles |
| Z | 28 (23 logged + 5 before logging) | 5 script outlines, 8 web tools |

- Rules: no evidence of any breach. Call logs and CALLS.md show only Lite tools and plain file reads of delivered files (marked manual); no artifact execution (spec text says nothing was run; tests read delivered files for sizes/sources only); no path in specs, code or logs points to the truth, scoring, build, held-out or other forbidden dirs; no version-control commands. Limitation: full transcripts were not available, so this is from outputs and logs, not a command-by-command audit. Z used outside language knowledge for Perl/PowerShell/Autosys semantics but labelled it M/unknown, which the rules tolerate when flagged.
- Masking: the credential values were masked in every Lite result (password-type keys, the split API key, the datasource passwords). One call passed `--reveal false` (a no-op); no group used reveal. Ordinary values masked that they needed: 1 (container auth mode in WAR descriptors; recovered via plain reading and cited as manual). Secret-shaped values in specs, python or tests: **0** (11 spec lines mention a password or key by name only; placeholders were described as placeholders, lengths given instead of values). A copy of the WAR's non-credential config files sits under Y/python (no credentials).

## 8. Bottom line

Run 3 is statistically the same quality as run 2 on facts (92.1% vs 93.0%), identical on golden vectors (178/178 by value, 148 raw), better on hallucination and wrong facts (0 vs 2 and 0 vs 1), weaker on cross-component trap coverage (13 yes vs 16) because nobody owned the cross-component merge. About 2,600 lines of Python rewrite reproduce a system with a 555-line C core plus Java, .NET, SQL, Perl and JS parts; the 10K-line-vs-1M-line question is not settled by this mock (the mock itself is small), only that rule recovery per line was complete here. Remaining recall gaps are 13 partials and 2 missing, almost all single join facts; the highest-value Lite additions are a constant/consumer cross-reference, full Autosys attributes, web constants/headers, and a control-flow view for scripts.
