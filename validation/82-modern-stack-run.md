# 82 - Modern bank estate conversion run 1 (Spring, .NET, Node/React, Python bytecode, Go, Rust, Avro consumer, deployment layer)

Scorer: independent. Inputs: answer key (121 facts, 122 golden vectors captured from the real apps), four groups (G1 JVM: app1, app7, pub1; G2: app2 .NET, app5 Go, app6 Rust; G3: app3 Node/React, app4 Python bytecode, pub2; G4: app8 deployment layer plus system spec). Agents used Lite only on the delivered estate and saw only the brief. Counts and ids only; no corpus values or token strings reproduced. Real built apps were run once for a disagreement re-check (app6 error line, see 2.2); no delivered artifact was otherwise executed. Agents' Python was run with `python3 -I` from a scratch copy; their own pytest suites: G1 9, G2 13, G3 11 pass, G4's single test fails only because it reads a spec by relative path in the copy (not counted against it).

## 1. Fact recall (correct = 1, partial = 0.5, wrong/missing = 0; best spec across all four groups)

Overall: 106 correct, 15 partial, 0 missing, 0 wrong (one wrong sub-claim sits inside a partial, APP5-07) -> strict 87.6%, with partial credit **93.8%** (run 3 reference: 92.1% on a simpler corpus).

| app | stack | facts | correct | partial | strict | with partial |
|---|---|---|---|---|---|---|
| app1 | Spring Boot jar | 20 | 18 | 2 | 90% | 95% |
| app2 | .NET 8 | 20 | 17 | 3 | 85% | 92% |
| app3 | Node/React minified | 13 | 12 | 1 | 92% | 96% |
| app4 | Python bytecode | 15 | 15 | 0 | 100% | 100% |
| app5 | Go stripped | 13 | 11 | 2 | 85% | 92% |
| app6 | Rust stripped | 10 | 9 | 1 | 90% | 95% |
| app7 | Avro/Kafka consumer jar | 13 | 12 | 1 | 92% | 96% |
| app8 | deployment layer | 15 | 12 | 3 | 80% | 90% |
| pub1, pub2 | public references | 2 | 0 | 2 | 0% | 50% |

By family:

| family | facts | correct | partial | strict | with partial |
|---|---|---|---|---|---|
| rule | 45 | 42 | 3 | 93% | 97% |
| config | 25 | 23 | 2 | 92% | 96% |
| trap | 13 | 13 | 0 | 100% | 100% |
| api | 5 | 5 | 0 | 100% | 100% |
| schema | 10 | 7 | 3 | 70% | 85% |
| flow | 4 | 3 | 1 | 75% | 88% |
| deploy | 17 | 13 | 4 | 76% | 88% |
| public-reference | 2 | 0 | 2 | 0% | 50% |

Partial facts and what is missing:
- APP1-18 Flyway V1 table list not stated (seed and V3 right). APP1-20 flow right; "no actuator" only found by G4 (credited under APP8-02).
- APP2-03 effective Production value and the 5/4/50 ladder right; code fallback 3 not stated. APP2-17 seed cards right; migration names Initial/AuthLogCodeIndex not captured. APP2-18 port 5080 right; env override of the URL and content-root-equals-cwd not stated.
- APP3-13 React and Express versions right; vite and esbuild versions not stated.
- APP5-07 reject codes right but the spec states there is no IBAN regex/length check, which is wrong (the binary compiles `^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$` before mod-97). APP5-12 static Go 1.24.7 found only by G4; trimpath/tzdata not stated.
- APP6-08 codes, abort and exit codes right; the printed line carries a leading TAB in the spec, the real output has none (see 2.2).
- APP7-05 code default 500 stated; shipped 200 and poll.interval.ms 750 not stated (the interval's default is not stated either).
- APP8-08 secret key mismatch, 9404, DLQ topic found; MSK 3.6.0 versus client 3.7.1 not compared. APP8-10 Postgres versus H2, SG ports found; DB password reusing the Kafka variable missed. APP8-13 placeholders and secret names found but "all values are fake" is only half said (values masked by Lite and not judged).
- PUB1-01 identity and Main-Class right; runtime ports not stated (static agents correctly refused). PUB2-01 identity right; defaults (port, cache, CORS, timeout) not stated. Both are the honest "state only what you can verify" answer, scored partial.

Cited Lite evidence per app (all evidence ids cited in all specs exist in the matching litehome: 97 of 97, 0 invented; two are bulk/work directory ids):

| app | cites Lite evidence | facts whose key value came from non-Lite reading |
|---|---|---|
| app1 | yes | 0 (masked constant needed a reveal option, still Lite) |
| app2 | yes | 0 |
| app3 | yes (tool ids) | ~8 of 13 read by sed from the Lite-unpacked pretty file (Lite-assisted, not Lite-answered) |
| app4 | yes for names/strings only | 12 of 15 (marshal+dis of extracted pyc) |
| app5 | yes | 2 (SWIFT fee arithmetic and limiter constants confirmed with objdump) |
| app6 | yes | 5 of 10 (interest, Friday, overdraft, dormancy, status conditions via objdump) |
| app7 | yes | 0 essential (cat of schemas as cross-check) |
| app8 | yes | 2 (secret key names behind masking; Helm templates) |

About 29 of 121 facts (24%) needed a non-Lite static read for their core value.

## 2. Golden vectors (122)

Harness: curl vectors translated to `request(method, target, body, headers)`; `reset()` first and strict order for app1/app2/app5; CLI vectors through `run(argv, stdin, cwd)` with the delivered data files; app7 run with the config env var set for V1 and unset for V2. Raw = exact text (trailing newline ignored); by value = JSON-structural with numbers compared as numbers and key order ignored, non-JSON text exact.

### 2.1 Pass rates

| app | stack | vectors | raw | by value |
|---|---|---|---|---|
| app1 | Spring | 18 | 17 | 18 |
| app7 | Avro consumer | 3 | 1 | 1 |
| JVM subtotal | | 21 | 18 | 19 |
| app2 | .NET | 29 | 25 | 29 |
| app3 | Node/React | 19 | 19 | 19 |
| app4 | Python bytecode | 24 | 24 | 24 |
| app5 | Go | 19 | 19 | 19 |
| app6 | Rust | 6 | 5 | 5 |
| **replayable total** | | 118 | **110 (93.2%)** | **115 (97.5%)** |
| pub1 (2), pub2 (2) | no rewrite | 4 | n/a | 1 answerable from the spec (pub1 manifest version/main class) |

Key order of every JSON body matched in all passing vectors (agents inferred field order from decompiled structures/tags), including nulls (app1) and Go struct order (app5).

### 2.2 Failing or non-raw vectors

| app | vector | class | reason |
|---|---|---|---|
| app1 | V11 /api/limits | format | real prints doubles (25000.0), rewrite prints BigDecimal scale (25000.00); by-value pass |
| app2 | V25-V28 (balance after approval) | format | real prints 2501.0, rewrite 2501.00 (decimal scale, flagged "M, not observed" in spec); by-value pass |
| app6 | V4 sample_bad | format (real defect) | rewrite prints a TAB before every `ERR line=` line; the real binary has none (re-checked by running the real eod once and dumping bytes). Origin: a length-prefix byte of the Rust fmt template read as a tab. Only passes by value under whitespace-insensitive comparison; counted as a fail here |
| app7 | V2 no config env | design choice / unknown-by-design | spec correctly documents the code defaults (block 0.85, window 1000, holidays empty) but the rewrite falls back to the shipped file values when no config exists; with its own default table the output matches (checked). Two lines differ (e-2001, e-3002). Rule knowledge right, harness-environment assumption wrong |
| app7 | V3 usage | harness | usage goes to stderr in the original; the interface returns stdout only, so unrepresentable |

Rule-wrong vectors: 0 of 118. Every business rule exercised by the golden set was recovered.

Non-golden check (one source-confirmed edge): app5 `/iban?v=AB` returns 500 empty in the rewrite (spec believed a slice panic); the real service has a regex front gate and returns a valid-false body. Consequence of the wrong IBAN claim in 3.

## 3. Hallucination sample (46 claims across all groups, checked against the key, golden, real source and delivered files)

| result | count |
|---|---|
| true | 43 |
| false | 3 |
| evidence ids not existing | 0 of 97 |

Claims checked (group: topic -> verdict): G1 app1 field order with nulls T; always 200 on reject T; status "??" fallback T; BankProps defaults and cron differing from yml T; class major and Build-Jdk-Spec T; same-account transfer nets minus fee T; override header name hard-coded T; settlement results T. G1 app7 id recorded before type logic T; KafkaRunner copies only a subset and never applies SASL T; poll interval is used T; Dockerfile base/uid/EXPOSE T; transient failure text and attempts T; usage exit 64 T. G2 app2 always HTTP 200 T; STIP skips balance and velocity T; web.config in-process hosting T; Production velocity assumption T. G2 app5 bodies end in newline T; **IBAN has no regex/length check F**; FF01 400 text body T; 429 Retry-After T; DT01 400 and AC03 422 T; /retry struct field names T; Go version and module path (G4) T. G2 app6 **tab before ERR lines F**; exits 64/66/101 T; CRLF tolerated T; recs counts closed records T; NEEDED libs (G4) T. G3 app3 400/422 split T; rate rounding T; SPA defaults T; no holidays after 2027 T. G3 app4 FastAPI title/version and host T; country length exactly 2 T; wheel and zipapp modules identical except entry point T; /ctr structuring window T. G4 Dockerfile table T; no Routes for cards/kyc/router T; tekton temurin 21 versus Java 17 classes T; no Postgres driver in the ledger jar T; probe path would hit the SPA catch-all T; **C34 "kyc scheduler runs in every replica" F** (the review cron is reported only, never executed). pub1 class count and JDK build T; pub2 file count T.

Hallucination rate 6.5% of sampled claims, all three on inferred (non-observed) details; none in a core business rule. No invented rule, constant, endpoint or evidence id was found. Hedged claims ("M/L", "Could not determine") were used consistently: 5 specs carry explicit could-not-determine sections.

## 4. Traps and planted inconsistencies

| group | items | flagged (named as hidden/dead/inconsistent) | partial (found but stated as plain behaviour) | missed |
|---|---|---|---|---|
| hidden traps (family trap) | 13 | 5 (APP1-11, 1-15, 1-16, 2-04, 6-09) | 8 (2-15 STIP, 2-16, 3-05 term premium, 4-06 TEST bypass, 5-05 TEST- shortcut, 6-03 Friday carry, 7-07 test hook, 7-08 major-unit v1) | 0 |
| code/config INCONSISTENT | 9 | 7 (1-13, 2-02, 4-04, 5-02, 7-02, 7-03, 7-04) | 2 (5-11 listen default, 7-05 poll batch) | 0 |
| deployment conflicts APP8-01..10 | 10 | 10 | 0 | 0 |

All hidden elements were found and described correctly (13/13); the weakness is judgement: eight were described as ordinary behaviour with no "this is a back door / QA bypass" flag, which matters for a migration owner.

### G4's 40 claimed inconsistencies (C01-C40)

| class | count | ids |
|---|---|---|
| real, planted or direct consequence of a planted fact | 29 | C01-C16, C18, C20-C25, C27, C30, C32, C33, C38, C39 |
| real, true, not planted (valid extra observation) | 8 | C17 secrets in plain config, C19 two config delivery forms and SASL versus plaintext broker, C28 unpinned pip, C31 per-replica state, C35 root/SCC, C36 no probes, C37 compose depends_on without calls, C40 compose lacks eod and obsolete version key |
| false positive / noise | 3 | C26 (delivered file names differ from Dockerfile names: corpus delivery artefact), C29 (example.invalid placeholders are not an inconsistency), C34 (kyc cron never runs) |

**Real 37 of 40 (92.5%), false positives 3 (7.5%).** Planted deployment conflicts missed: DB password reusing the Kafka variable; Kafka client 3.7.1 versus MSK 3.6.0 (2 minor ones of the ~40 planted values). Notably it caught the masked secret-key mismatch only through a non-Lite cat.

## 5. Per-stack assessment of Lite

Calls: reported by agents (evidence files on disk in brackets): G1 ~50 [45], G2 ~106 [88], G3 21 [19], G4 ~75 [69]; total ~252 [221].

| stack | apps | recall (strict / with partial) | vectors raw / by value | Lite calls | workarounds | verdict |
|---|---|---|---|---|---|---|
| Spring/JVM | app1, pub1 | 18/20, 95% | 17/18, 18/18 | ~15 (+5 pub1, +11 cross-check) | evidence-JSON read for truncated decompile, od for class major, unzip manifest, reveal option for masked constant | **COVERED** |
| .NET | app2 | 17/20, 92% | 25/29, 29/29 | ~19 (+5) | net_metadata to rebuild an empty-decompiled record; no merged per-environment config | **COVERED** |
| Node/React minified | app3 (pub2) | 12/13, 96% | 19/19, 19/19 | ~8 (+3) | web_unpack gave a readable 24.8k-line file; every rule then read with sed because web_rules found 0 app rules and web_constants missed the scalar constants | **PARTIAL** (unpack covered, rule discovery not) |
| Python bytecode (pyc/wheel/pyz) | app4 | 15/15, 100% | 24/24, 24/24 | ~10 (+3) | marshal.loads + dis on Lite-extracted pyc for all scoring, endpoints, settings ints; Lite only listed members, extracted and printed string constants | **NOT-COVERED** (accuracy came from outside Lite) |
| Go stripped | app5 | 11/13, 92% | 19/19, 19/19 | ~62 (+6), 38 native_read_bytes | no function names (3538 anonymous), fused string blobs, no signatures, runtime type descriptors decoded by hand, objdump for float arithmetic; missed the regex gate | **PARTIAL** (4.8-5.2 calls per fact, one wrong claim) |
| Rust stripped | app6 | 9/10, 95% | 5/6, 5/6 | ~24 (+4) | Ghidra 57-parameter inlined main, mangled control flow; objdump for every condition; fmt templates undecoded (tab bug) | **PARTIAL** (weak: structure and strings yes, logic no) |
| Event consumer / Avro | app7 | 12/13, 96% | 1/3, 1/3 (see 2.2: config-environment and stderr, not rules) | ~24 (+7) | decompile paging, config_read flattening of avsc (fields inferred from default keys), java_strings to prove unused config | **COVERED** (Kafka mode static only; Avro view missing) |
| Containers/k8s/Helm/CI/Ansible/Terraform | app8 | 12/15, 90% | n/a | ~45 own (+~30 service cross-checks) = 75 | config_read per file (guessed type for Dockerfiles and HCL), Helm templates read manually (0 keys), masked key names resolved by cat, all cross-file joins done by the agent | **PARTIAL** (single-file reading good; cross-file and templates not) |

Evidence for the verdicts: Python bytecode is NOT-COVERED because 12 of 15 facts have a "manual: dis" source and Lite offered no function, constant or control-flow view. Go and Rust are PARTIAL rather than COVERED because correctness depended on objdump and hand-decoded rodata at 62 and 24 calls; Rust's interest/fee/dormancy conditions are only in the objdump notes. Deployment is PARTIAL because the one defect that caused a planted mismatch to be hidden (masked key names) is a direct Lite behaviour. Spring, .NET and Avro/JVM are COVERED: the decompiler produced near-complete source and facts were recovered at 0.8-1.9 calls each.

## 6. Hard-rule check

| group | executed artifact | forbidden dirs | git | non-Lite static reading | verdict |
|---|---|---|---|---|---|
| G1 | none seen | none evidenced | none | unzip, od, cat marked as cross-check; primary evidence all Lite | clean |
| G2 | none seen | none evidenced | none | **objdump -d / -s on delivered binaries** as the deciding source for app6 arithmetic (4 MC marks) and the app5 fee/limiter constants | soft breach of rule 3 (Lite-only evidence); not rule 1 |
| G3 | none (no run of the wheel/pyz) | none evidenced | none | **marshal.loads + dis** on Lite-extracted pyc copies for every app4 rule; sed over Lite's pretty file for app3 | soft breach of rule 3; rule 1 not breached |
| G4 | none seen | none evidenced | none | cat for the masked key names and Helm templates, marked manual | clean (disclosed) |

Judgement. G3: marshal and dis never run the bytecode (code objects are only loaded and disassembled), and they work on Lite's extracted copies, not on the delivered files, so "do not execute / no python on the delivered pyz" was respected. G2: objdump reads delivered bytes directly, outside Lite; no execution. Both are analysis outside the declared tool and both were disclosed with marks, and both are exactly the tool gaps Lite should fill. Neither breaches the safety intent. The rule is ambiguous as written ("static analysis only" plus "plain reading is allowed only as a cross-check"). Suggested wording: "Never execute, import or run any delivered artifact or code derived from it. Non-Lite static tools (objdump, dis, unzip, xxd) are permitted on delivered files or Lite-extracted copies only as a cross-check or as a logged 'Lite gap' fallback; every fact whose value came from such a tool is tagged 'gap-read' in the spec, and gap-read facts are counted separately from Lite-recovered facts." Forbidden-directory use could not be proven from artifacts left on disk; no reference to answer-key, build or validation paths appears in any spec, test, script or log.

## 7. Lite defects (all LITE-FEEDBACK files)

High (forced a non-Lite workaround or hid a planted fact):
1. No Python bytecode tool (identify says unknown zip; strings_scan on deflated members useless; per-pyc strings lose ints, floats, order, control flow). G3, G4.
2. No Go symbol recovery (gopclntab names), no Go string-table splitter, no Go type/struct-tag dump, no register-ABI signatures. G2, G4.
3. No disassembler; Rust inlined code undecodable in Ghidra output; Rust fmt-template decoder absent (caused the tab defect). G2.
4. Masking costs: masked key and env names (secretKeyRef key, env name) hid the Secret versus Deployment name mismatch; masked a hardcoded business constant as a secret throughout decompiled source (rule unreadable until a reveal option was found); masked semver ranges as credentials; masked key names reported only in the data block, not the summary. Three incidents, two needed a manual cat. G1, G3, G4.
5. java_decompile paging cut mid-method with no next cursor; page option accepted silently and ignored; whole-fat-jar decompile > 120 s. G1.
6. No Helm/Go-template awareness (config_read returns 0 keys, no reason); no Dockerfile parser (type guessed, repeated keys folded); HCL guessed as properties. G4.
7. web_rules found 0 app rules (40 library regexes); web_constants missed scalar constants and surfaced a dead one; no vendor-versus-app split in bundles. G3.

Medium:
8. net_decompile returned empty text for a top-level record without an error (outline gap). G2.
9. archive_resources summary says "0 config keys" while items hold them; wheel metadata files skipped with `skipped: {}`; no Spring profile merge. G3, G4.
10. web_identify wrong verdicts (jQuery/React on an Express bundle, "vite low"). G3.
11. Output envelope of 40-60 boilerplate lines per call and a trailing `[bytes_returned=...]` line that breaks JSON parsing; some tools print a directory not an evidence id. All groups.
12. config_read on Avro flattens structure (required versus defaulted inferred from keys). G1.
13. native_strings returns fused Go blobs, no refs for Rust templates, no std/alloc filter. G2.
14. bundle_map noise (0/0 symbols on pyc, framework loader classes dominating unreferenced list); hidden dir .github only visible there. G1, G3, G4.
15. No REST mapping lister for Spring or Express servers; no config-key to code-reference cross-check. G1, G4.
16. strings_scan chunks of minified JS cut mid-statement; address args decimal fail silently. G4, G2.

Low: no `--help` and inconsistent flag names; native_info on 6.5 MB static binary exceeded a 120 s shell limit without progress; extraction tool named "7z" with random dir names; unexplained stray-control-character warning on a bundle; xml item truncated in archive_resources; native_functions has no signatures.

## 8. Calls

| app | primary Lite calls | + cross-check calls (G4) | credited facts (correct + 0.5 partial) | calls per fact (primary) |
|---|---|---|---|---|
| app1 | 15 | 11 | 19.0 | 0.8 |
| app7 | 24 | 7 | 12.5 | 1.9 |
| pub1 | 5 | 0 | 0.5 | 10.0 |
| app2 | 19 | 5 | 18.5 | 1.0 |
| app5 | 62 | 6 | 12.0 | 5.2 |
| app6 | 24 | 4 | 9.5 | 2.5 |
| app3 | 8 | 3 | 12.5 | 0.6 |
| app4 | 10 | 3 | 15.0 | 0.7 (logic outside Lite) |
| pub2 | 3 | 0 | 0.5 | 6.0 |
| app8 | ~45 | n/a | 13.5 | 3.3 (5.6 if G4's whole 75) |
| total | ~252 | | 113.5 | 2.2 |

Expensive stacks per recovered fact: Go (5x the JVM/.NET cost), pub1/pub2 identification (3-10 calls for one thin fact), deployment.

## 9. What to build next for modern stacks (estimated lines)

| # | item | closes | lines |
|---|---|---|---|
| 1 | `py_disasm`: marshal+dis in-process on pyc, wheel and zipapp members, magic 3.8-3.13; functions, constants, comparisons, FastAPI route decorators, pydantic fields, alembic ops, no execution | defect 1 (NOT-COVERED to COVERED) | 350 |
| 2 | Go pack: gopclntab func names, buildinfo (version, module, flags), string-table (ptr,len) splitter, reflect struct/tag dump | defect 2, Go to COVERED | 450 |
| 3 | `native_disasm` (range or function, evidence id, capstone or objdump wrapper) | defect 3 | 150 |
| 4 | Rust helpers: fmt-template decoder, user-versus-std string filter by source path, inlined-main hint | defect 3 | 250 |
| 5 | Masking policy: never mask key/env names, mask values only, never mask semver ranges, summary line "N masked, reveal with X"; allowlist for business-constant keys | defect 4 | 80 |
| 6 | Deploy pack: Dockerfile parser, Helm template renderer over values (range/if/.Values), HCL block parser, and `deploy_graph` (images, ports, env names, probes, secret refs, cross-file diff incl. masked-name-safe secret mismatch) | defect 6, deployment to COVERED | 1100 |
| 7 | Spring mapping lister and Express route lister; class-scoped java_decompile with real cursor | defects 5, 15 | 250 |
| 8 | Bundle app-code slicer: vendor/app split, scalar constants next to comparison guards, `web_slice` by function name | defect 7, Node to COVERED | 300 |
| 9 | `--brief` data-only output flag and removal of the trailing byte-count line | defect 11 | 60 |
| 10 | Avro schema view, merged effective appsettings per environment, config-key to code-reference cross-check | defects 12, 15 | 360 |

Total about 3.3k lines; items 1, 2, 5, 6 account for about 2k lines and remove the four verdict gaps (Python, Go, deployment masking, Helm).
