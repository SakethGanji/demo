# 89 - Fresh-app evaluation (modern2): Lite never tuned on this corpus

Scorer: independent. Inputs: answer key (87 facts, golden vectors from the real artifacts, 136 lines), four conversion groups (K1 app1 servlet + app5 Kotlin; K2 app2 .NET + app6 native C daemon; K3 app3 Node/Vue + app4 Flask/celery pyc 3.12 + app7 PHP phar; K4 app8 ops + SYSTEM-SPEC) under /home/user/eval/modern2/run1, using final Lite (py_disasm with control-flow view, go/rust packs, deploy pack, values-only masking). Rubric as in 82/87: correct 1, partial 0.5, missing/wrong 0. Counts and ids only; no secret-shaped strings reproduced. No git. Run1 outputs not modified (the bytecode caches my harness created under run1/*/python were deleted again). Method for vectors: harness (scratchpad, `python3 -I`, loads each rewrite by path) translating golden commands to request()/run()/handle_stream(). No delivered artifact and no truth/build artifact was executed; I read truth/build SOURCE only (a1, a2, a3, a4, a5, a6, a7) to verify claims.

## 1. Fact recall (87 facts; spec plus rewrite, best of group)

| app | stack | facts | correct | partial | missing | strict | with half credit |
|---|---|---|---|---|---|---|---|
| app1 | Jakarta servlet WAR | 15 | 13 | 2 | 0 | 87% | 93% |
| app2 | .NET 8 worker + tool | 11 | 10 | 1 | 0 | 91% | 95% |
| app3 | Fastify bundle + Vue | 10 | 9 | 0 | 1 | 90% | 90% |
| app4 | Flask/celery pyc 3.12 | 11 | 11 | 0 | 0 | 100% | 100% |
| app5 | Kotlin + DSL | 8 | 8 | 0 | 0 | 100% | 100% |
| app6 | C daemon + .so | 11 | 10 | 1 | 0 | 91% | 95% |
| app7 | PHP phar | 9 | 9 | 0 | 0 | 100% | 100% |
| app8 | ops layer | 12 | 10 | 1 | 1 | 83% | 88% |
| total | | 87 | **80** | **5** | **2** | **92.0%** | **94.8%** (97.7% if a partial counts 1) |

By family (1.14 counted as dead):

| family | facts | correct | partial | missing | strict | half |
|---|---|---|---|---|---|---|
| rule | 38 | 38 | 0 | 0 | 100% | 100% |
| config | 8 | 8 | 0 | 0 | 100% | 100% |
| deploy | 6 | 6 | 0 | 0 | 100% | 100% |
| flow | 3 | 3 | 0 | 0 | 100% | 100% |
| api | 7 | 6 | 1 | 0 | 86% | 93% |
| schema | 4 | 3 | 1 | 0 | 75% | 88% |
| trap | 13 | 10 | 2 | 1 | 77% | 85% |
| dead | 8 | 6 | 1 | 1 | 75% | 81% |

Partial / missing, with reason:
- 1.03 (non-monotonic fee trap): both formulas and the boundaries are right, but the spec never says the fee drops at 10000.01 (behaviour correct in rewrite, trap not flagged). 1.12: only the three seeded statuses (SETTLED, HOLD_17, REJECTED_AML) listed, not the full P/S/R/X/H map.
- 2.11 (net divides by 100 for every currency, JPY): rule stated as "cents/100", JPY quirk not called out.
- 6.11: zb_crc16, zb_mask, zb_version found; rpath $ORIGIN not stated. 6.09 credited (op 5 -> error 02) although the "legacy 8583 bridge" name is unknowable from the stripped binary.
- 8.11: legacy-deploy `echo skipped` and manual deploy-prod found; allow_failure on test-all and the `when: never` rule not called out.
- MISSING 3.10: the /v0/rewards-legacy comment lives in TypeScript source only; the minified bundle has no trace (not recoverable by design; the rewrite 404s it by default). MISSING 8.07: `| tee` masks step failures (no pipefail) and the retry loop breaks on tee success; K4 recorded only `set -eu`.
- 8.06 credited because the 10-day holiday list (no 11-11) is given; K4 did not flag that it differs from the apps' own lists (borderline).

Per-fact table (Y correct, P partial, N missing; M = needed a non-Lite source, see section 5):
- app1: 1.01-1.02 Y, 1.03 P, 1.04-1.11 Y, 1.12 P, 1.13-1.15 Y.
- app2: 2.01-2.10 Y, 2.11 P.
- app3: 3.01-3.09 Y, 3.10 N.
- app4: 4.01-4.11 Y (4.03, 4.05, 4.07 partly M).
- app5: 5.01-5.08 Y (5.01, 5.07 partly M: screen.dsl real lines).
- app6: 6.01-6.10 Y, 6.11 P.
- app7: 7.01-7.09 Y, all M.
- app8: 8.01-8.06 Y (8.08 partly M), 8.07 N, 8.08-8.10 Y, 8.11 P, 8.12 Y.

## 2. Golden vectors

Harness classes: HTTP services through request() (reset() first, file order); CLIs through run(argv, '', cwd=delivered dir, so rules/data files resolve); app6 through handle_stream(): the golden client's frames sent as ONE connection stream (so the per-connection hold counter behaves as in the golden), config loaded from the delivered fxd.conf, port override 18086 applied as -p does; new-connection and bad-magic vectors on fresh streams. Raw = text equal ignoring trailing newline; by value = JSON structural equality or text equal.

| app | golden lines | replayed | raw | by value | not replayable |
|---|---|---|---|---|---|
| app1 | 20 | 20 | 20 | 20 | 0 |
| app2 | 15 | 15 | 15 | 15 | 0 |
| app3 | 16 | 16 | 16 | 16 | 0 |
| app4 | 17 | 17 | 17 | 17 | 0 |
| app5 | 16 | 16 | 16 | 16 | 0 |
| app6 | 19 | 18 | 18 | 18 | 1 (the "Q pair4 None" line is a dead print in the client, not a call) |
| app7 | 26 | 26 | 26 | 26 | 0 |
| app8 | 7 | 0 | - | - | 7: shell/YAML commands against eod_batch.sh, no code interface (spec only) |
| total | 136 | **128** | **128 (100%)** | **128** | 8 |

Two vectors were scored on exit code only because the golden merges stderr into the text and run() returns stdout: app2 `legacy-batch` (rc 4, message on stderr) and app5 `simulate` (exception, rc nonzero). The 7 app8 vectors were hand-checked against SPEC-app8 and the delivered script text: all 7 outputs are derivable from the spec (weekend/holiday skip, 11-11 not in list, step order, recon drop, rc 64). Beyond golden, I probed 17 error paths against the real sources (status codes 400/401/403/404/410/422/500 for app1, app3, app4): all matched.

Fail reasons: none failed. Classes: rule wrong 0, format 0, unknown-by-design 0 (the two stderr cases are harness-interface limits), harness 2 (the stderr cases). No real-artifact re-run was needed (no disagreement).

Remark: the rewrites carry two secret-shaped placeholders (app3 admin token, app4 servicer key) because behaviour requires them; this is expected and not counted as a masking breach.

## 3. Hallucination sample (31 claims checked against truth source, golden and the cited evidence)

| group | claims checked | true | false |
|---|---|---|---|
| K1 | 8: error 500 body on SQL failure; validate order IBAN -> per-txn -> sanction and sanction applies under bypass; cap applied before channel adjust; legacy servlet math; retry NumberFormatException; kotlin usage/unknown exit codes (0 / 2); norm() and FX default 1; ctr cash-only > 10000 | 8 | 0 |
| K2 | 8: LedgerSvc usage exit 2; EUR 30E/360 formula with day cap; penalty half-even; next-run weekend skip; bind 127.0.0.1 and listen(8) serial accept; defaults 7411/32/40; velocity compare and velmax literal 2; type 3 any length | 8 | 0 |
| K3 | 8: /v1 status codes 400/403; Fastify 404 body; listen host 127.0.0.1; prototype-name mcc NaN edge (hedged); Flask 400 on missing arg, 500 on bad date; gunicorn timeout 45; escrow dead-store; PHP method ignored, legacy-score 404 | 8 | 0 |
| K4 | 7: terraform region/engine/class/storage/retention/skip_final_snapshot; k8s replicas and limits; Route targetPort 8081 vs compose 8081:8080; EOD holiday list, backoff, exit 64; `/opt/ba..` literal path in site.yml (real in the file); cli.pyc has no `sweep` subcommand (CronJob would do nothing; real: cli.py handles only `beat`); SERVICER_KEY defined nowhere | 7 | 0 |

Evidence ids: 84 distinct ids across all specs; every one resolves to a file in its group's litehome (one is a web work-dir id that exists). Spot checks of 13 ids against content (tool and key tokens present: FeeServlet tier constant, SANCTION_PREFIX, delays, zb_crc16, WH_RATE, zb_version, PMI, service_selector_no_match, legacy-deploy, bankest, skip_final_snapshot, secret fingerprint, GRACE): 13 of 13 match. Hallucination rate 0 of 31; no invented rule, constant, endpoint or evidence id. Imprecisions (not false): SYSTEM-SPEC calls the fxd velocity limit "unknown" while SPEC-app6 (K2) has it as a hard-coded 2; K3 states Flask error pages as inferred (flagged MEDIUM). Many claims are hedged under "Could not determine", which is why the false count is zero rather than a few edge errors as in 87.

## 4. app8_ops claimed inconsistencies vs planted

SPEC-app8 lists 21 items (I1-I20 plus I19b). check.py returns 17 entries, not 18: I12, I14, I16, I20 are in the spec but not in check.py (both sides cited for each of the 17; test only asserts >= 15). So check.py is hand-curated, a subset of the spec.

| class | count | items |
|---|---|---|
| real, planted | 9 | I3 cardapi tags, I4 wirehub tags (3.2.0/3.2.1), I5 health path, I6 fxd port (tf, compose 7411 vs k8s/ansible/helm/conf 7410, code 7411), I7 escrow port, I8 grace 15 vs 10 and fee cap 250 vs 295, I9 fxd.conf.j2 vs conf vs helm (128/64/32, t2 24/25, velocity 5/2, banner 2.1.2/2.1.3), I10 schedules (eod 23:15 vs 22:45; late sweep 02:30 disabled / 17 3 suspended / 03:30 / compiled 03:17), I13 env not read, PMI 0.80 vs 0.78 |
| real, unplanted (valid extras) | 12 | I1 Service fxd selects no pod, I2 Route to undefined Service and targetPort = compose host port, I11 ansible cron path `/opt/ba../bin` plus late_sweep.sh never copied, I12 namespace mismatch, I14 beat compiled in, CronJob runs a non-existent `sweep` subcommand, I15 SERVICER_KEY undefined, I16 no escrowd health route, I17 cardapi loopback bind and API_BASE unread, I18 wirehub env unread (H2 in memory), I19 fxd loopback and /etc mount vs relative conf path, I19b conf keys ignored, I20 no ops coverage for app2/5/7 |
| false | 0 | - |

Real 21 of 21 (100%); false 0 (87: 90% real, 4 false of 42; 82: 92.5%). Planted deploy-type conflicts found: 8 of 8 deploy-family facts (8.01-8.05, 8.08, 8.10, 8.12) = 100% (87: 92%). Missed planted: 8.07 (tee trap), 8.11 partly (dead CI rules). Other planted item 8.09 (secrets, SSH 22 open, skip_final_snapshot) all present in the spec (masked values with fingerprints).

Important: deploy_graph itself auto-produced only 3 conflicts (I1, I2, I3), of which only 1 is a planted conflict; K4 states this in its feedback. All other 18 items came from reading ci_read/helm_read/hcl_read/config_read output and joining it by hand, plus py_disasm/strings_scan/native/java results for the service-side join. In the tuned corpus deploy_graph produced 19 conflicts, 19 real (87): that result was fitted to the old planted set. K4's 62 calls included 4 deploy_graph, ~14 reader calls, and the rest cross-artifact lookups.

## 5. Lite-gap analysis (facts whose source was non-Lite)

| app | wholly manual | partly manual | detail |
|---|---|---|---|
| app7 | 9 of 9 | - | no Lite tool reads PHAR or PHP (identify unknown, archive_list "not a zip", unpack nothing, script_outline unreadable, bundle_map unresolved); strings_scan showed only the stub and two entry names. K3 wrote its own phar parser + zlib (source was php_strip_whitespace text, recoverable by design) |
| app4 | 0 | 3 (4.03, 4.05, 4.07) | py_disasm flow view under python3.12 gave constants, calls, branches; exact operand order of the amortisation and escrow formulas and the name-to-value pairing of the constants came from `dis` by hand |
| app8 | 0 | 1 (8.08) | k8s CronJob schedule/suspend/command not exposed by ci_read; read by hand. Extras I11 and I17 used plain reads (marked) |
| app5 | 0 | 2 (5.01, 5.07) | config_read mangled the quoted DSL lines; real lines by cat |
| app3 | 0 | 0 | app code located by grepping the Lite-unpacked pretty file (Lite output, counted as Lite-assisted); web_secrets reported 0 and missed the hard-coded token |
| app1, app2, app6 | 0 | 0 | only cross-checks (data files head for app2) |
| total | 9 (10%) | 6 (7%) | 15 of 87 touched (17%); all wholly manual facts are PHP |

Previous corpus: 44% of facts touched non-Lite in run 1, 8-15% in the run-2 tools (87); this run lands at 10% wholly manual (7% partly), but concentrated in one stack Lite never covered.

What Lite still lacked (precise):
- PHAR/PHP: no phar reader, no php outline. NOT covered at all.
- py_disasm on 3.12 pycs: the default runtime is 3.13, which yields names and constants only (partial_reason opcode_analysis_unavailable); K3 got the flow view by invoking `/usr/bin/python3.12 -m lite py_disasm`, K4 did not and lost routes, env reads, constant-to-name binding (rated I13/I14 medium-low). Recommendation: py_disasm should read the pyc magic and re-exec under the matching interpreter when one is on PATH (cheap, covers every minor version installed on the box) and state the required interpreter in the partial reason; a version-independent opcode table for 3.8-3.13 is the expensive alternative and not needed for the estates seen. Still missing even when matched: infix expression view (operator order), dead stores.
- CronJob: schedule, suspend, command and Route targetPort not shown by ci_read/deploy_graph; Ansible cron job strings shown as `/opt/ba../bin/...` with no marker whether Lite truncated or the file holds that literal (it does).
- Kotlin decompile: vineflower returned not_found for MainKt although java_classes lists it and lost lambdas (watch-regex loop); CFR via a positional `engine` argument worked. Needs automatic fallback.
- Others recurrent: config_read on a custom DSL guesses "properties" and eats quotes; web_* on a server bundle (web_rules 0, web_constants 0, web_routes noise from ajv, web_secrets missed a literal token header compare); no detection of config keys that are loaded but never read (found by agent reading all classes); native_decompile of the connection handler needed manual protocol reasoning (128-bit divide unrecognised, every call flagged partial/heuristic); CLI ergonomics (`--help` rejected, `brief=true` rejected, positional vs flag) cost about 15 failed calls over the four groups; every output prints a 1-2 KB envelope.

## 6. Lite calls per app (agent-reported; K1 calls.log has 34 lines)

| group / app | calls | credited facts | calls per fact |
|---|---|---|---|
| K1 (app1 + app5) | about 33 (app1 about 14, app5 about 19, ~5 failed) | 22 | 1.5 |
| K2 app2 | about 15 | 10.5 | 1.4 |
| K2 app6 | about 40 (8 failed misuse) | 10.5 | 3.8 |
| K3 app3 | about 17 (5 bundle_map, 3 failed) | 9 | 1.9 |
| K3 app4 | about 29 (26 py_disasm) | 11 | 2.6 |
| K3 app7 | about 8 (all produced only the stub) | 9 (via manual parser) | n/a |
| K4 app8 + system | about 62 | 10.5 | 5.9 |
| total | about 205-210 | 82.5 | about 2.5 (87: about 3.0 for 66 facts) |

## 7. Per-stack verdict

| stack | verdict | evidence |
|---|---|---|
| Servlet/JVM (app1) | COVERED | java_decompile gives clean source, java_descriptors routes, archive_resources properties and SQL seed; 13 correct/2 partial of 15, 20/20 vectors, 0 non-Lite facts; only gap: unused config keys found by reading |
| Kotlin (app5) | COVERED (workaround) | 8/8 facts, 16/16 vectors; vineflower failed on MainKt and lost lambdas, CFR worked via a positional engine argument; config_read mangled the DSL; no non-Lite analysis except cat of the DSL line |
| .NET worker (app2) | COVERED | net_members/net_decompile (ILSpy) exact; 10/11, 15/15 vectors; 0 manual; config-vs-code mismatches found by the agent (no cross-check tool) |
| Native C daemon + shared lib (app6) | COVERED (effort-heavy) | native_decompile + native_read_bytes + elf_info gave frame, CRC params, rate table, spread, hold limits, backdoor, in 18/18 byte-exact vectors with 0 non-Lite facts; but 40 calls, ~8 misuse failures, protocol shape derived by reasoning, every call flagged partial/heuristic, 128-bit divide unreadable |
| Node/Vue/Fastify (app3) | PARTIAL | unchanged from 87: web_unpack (prettier) is the only useful tool; app code found by grepping 32k lines; web_rules/constants/routes/secrets empty or noise, token missed; results still 9/10 and 16/16 because the agent read the unpacked file |
| Flask/celery pyc 3.12 (app4) | PARTIAL | 11/11 facts and 17/17 vectors, but only after running Lite under python3.12 (default 3.13 runtime: names and constants only); operand order of formulas and constant pairing by manual dis; improved from 87 (flow view works) |
| PHP phar (app7) | NOT-COVERED | zero tool support; all 9 facts via own parser (rule-recoverable only because the phar was whitespace-stripped source, gz entries) |
| Ops layer (app8) | PARTIAL | readers (hcl, helm, ci, script, config) accurate with file:line; all 8 planted conflicts and 12 extras found but by hand-joining; deploy_graph found 3 of 21 itself; tee trap and dead CI flags missed; CronJob fields manual |

## 8. Masking check

- Names visible: yes. Env var and key names (GUNICORN_BIND, SERVICER_KEY, FEE_CAP, CUTOFF_TIME, DB_PASSWORD, header names) are readable in all specs; no incident of a needed name being masked (the one in 87 is fixed).
- Ordinary values masked wrongly: none that cost a fact. K3 reports false-positive masks on JS bundle_map items (regex and array keys) and some small py_disasm constants; recovered through the flow view. Ports, tags, rates, schedules, paths all visible.
- Secret-shaped values in specs: 0 (three ops secrets appear only as masked fingerprints, one 8-hex fingerprint prefix cited). In rewrites: 2 fake placeholders (needed for behaviour; not counted).
- Leaks in Lite output (new): bare pyc string constants are NOT masked by py_disasm or strings_scan: the servicer key placeholder appears unmasked in 4 evidence files in K3 and 3 in K4; the web_unpack output file in K3's litehome (pretty.js) holds the admin token unmasked. config-class tools (config_read, hcl_read, ci_read, script_secrets) did mask with stable fingerprints. So values-only masking is consistent for configs, not for code constants.

## 9. Hard-rule check

| group | executed artifact | forbidden dirs | git | non-Lite use | verdict |
|---|---|---|---|---|---|
| K1 | none (rewrites import-only; tests have no subprocess) | no reference to truth/build/validation in any deliverable | none | cat of screen.dsl line, marked | clean |
| K2 | none | none | none | head of two data files, marked | clean |
| K3 | none | none | none | own phar parser + zlib, `dis`/marshal on delivered pyc, grep of Lite pretty file, all marked manual; `python3.12 -m lite` is Lite itself | clean (reading only, marshal does not run module code); scripts not preserved |
| K4 | none | none | none | cat of deploy files and grep of pretty file for env/listen, marked | clean |

No breach found. Shell histories are not available; the verdict rests on deliverables, Lite evidence and logs (greps for truth, build, validation and morluto returned nothing in any output). My own conduct: no delivered or built artifact executed; sources under truth/build read only.

## 10. Honest comparison with the tuned-on corpus

| measure | tuned corpus (82 / 87) | fresh apps (this run) |
|---|---|---|
| facts | 121 / 66 in scope | 87 |
| recall strict / with half credit | 87.6% / 93.8% (87: 87.9% / 93.9%) | 92.0% / 94.8% |
| golden vectors raw / by value | 115 of 118 | 128 of 128 (100%) |
| deploy claims real | 90% (4 false of 42) | 100% (0 false of 21) |
| planted deploy conflicts found | 92% | 100% for the 8 deploy facts; trap 8.07 missed |
| facts touched by non-Lite sources | 8-15% (run 2), 44% (run 1) | 17% (10% wholly, all PHP) |
| deploy_graph own conflicts | 19 real of 19 | 3 (1 planted) |
| hallucinated claims | 12.5% (4 of 32) | 0 of 31 |

The numbers did not drop; they are slightly higher. They must not be read as proof of generalisation without these corrections: (a) this corpus is easier in volume: sources are 150-400 lines each (below the 300-1500 target for several apps), 87 facts, no Spring Boot/EF/Quarkus/real gRPC/Laravel, phar is plain stripped source, no terraform/helm binary validation; (b) it is harder in three places: a 3.12 pyc under a 3.13 runtime, a binary protocol with a shared library and a stripped C daemon, and a stack (PHP) with no tooling; (c) rule recall is 100% here (38 of 38) and dead/trap families carry all the misses, as before; (d) the deploy pack's headline result (19 of 19) did NOT transfer: the tuned deploy_graph found 1 planted conflict automatically; the 100% planted recall came from the agent joining reader outputs, which is partly because all planted deploy conflicts were simple value disagreements visible once the files are read; (e) the best generalisation evidence is the .NET, native and Kotlin results (never exposed to Lite's tuning, 0 non-Lite facts, all vectors byte-exact), and the Flask 3.12 result once the right interpreter is used; (f) hallucination 0 is partly the effect of spec style (heavy "Could not determine", hedged edges).

## Next fixes (estimates)

| # | fix | closes | lines |
|---|---|---|---|
| 1 | phar_read (stub, manifest, per-entry inflate gz/bz2/none, signature) + php_outline (functions, constants, routes via switch/case or router, regexes, header reads) | PHP NOT-COVERED, 9 manual facts | 220 |
| 2 | py_disasm: re-exec under the interpreter matching the pyc magic, partial reason names it; then an infix expression view per function | 3.12 verdict PARTIAL, 3 partly manual facts, K4 loss of opcode data | 50 + 180 |
| 3 | deploy pack: cross-file diff of the same logical key (port, tag, health path, grace/cap, schedule) across compose/helm/k8s/ansible/tf; CronJob schedule/suspend/command and Route targetPort in ci_read; dead-job flags (when never, allow_failure); shell lint for pipe-to-tee without pipefail; artifact-side join using Lite extractors | deploy_graph recall (1 of 9 planted auto), missed 8.07 and 8.11, 8.08 manual | 250 |
| 4 | java_decompile: automatic CFR fallback on not_found or empty class, `engine=` accepted as key | Kotlin workaround | 25 |
| 5 | Masking: secret-shaped bare string constants in py_disasm/strings_scan (fingerprint) and in files written to work dirs (web_unpack) | 7 evidence files plus 1 work file with unmasked placeholder | 60 |
| 6 | Node server bundles: route/handler and env/listen extractor (`app.get`, `process.env.X`, `listen({host,port})`), web_secrets for literal header-compare tokens, app-code slicer | Node PARTIAL | 150 |
| 7 | config_read: raw-lines mode for unknown/DSL text; unused-key detector (config keys vs code literals) | 5.01/5.07 partly manual, 1.05/2.02/5.03 found by hand | 70 |
| 8 | native: one-shot listen/bind/default-config extractor, drop false partial/heuristic flag on user functions, 128-bit divide recognition | app6 call count and noise | 120 |
| 9 | CLI: one shared argument parser (`--help`, `key=value` and `--flag`, brief and compact items-only output everywhere) | about 15 failed calls across groups | 60 |

Total about 1,000 lines. Priority: 1, 3, 2 (the three that decide verdicts), then 5 (security hygiene), 4, 7, 6, 8, 9.
