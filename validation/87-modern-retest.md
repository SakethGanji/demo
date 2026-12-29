# 87 - Modern estate re-test (run 2): new Lite tools vs run 1 (app3 Node/React, app4 Python bytecode, app5 Go, app6 Rust, app8 deployment)

Scorer: independent. Scope: groups H1 (app4), H2 (app5, app6), H3 (app3), H4 (app8 + SYSTEM-SPEC) under /home/user/eval/modern/run2, scored against truth/FACTS.md and truth/GOLDEN, compared with run 1 (82-modern-stack-run.md, same rubric: correct 1, partial 0.5). Counts and ids only; no corpus values or token strings reproduced. No git. Run2 outputs not modified. Agents' own Python was run from a scratch copy with `python3 -I`; their own tests pass (H1 5, H2 8, H3 5). No delivered artifact and no built app was executed (no vector disagreement needed a real-app re-check; every miss was explained from the spec or the truth source).

## 1. Fact recall (66 facts in scope)

| app | stack | facts | run 2 correct / partial | run 2 strict / with partial | run 1 correct / partial | run 1 with partial |
|---|---|---|---|---|---|---|
| app3 | Node/React | 13 | 12 / 1 | 92% / 96% | 12 / 1 | 96% |
| app4 | Python bytecode | 15 | 14 / 1 | 93% / 97% | 15 / 0 | 100% |
| app5 | Go | 13 | 11 / 2 | 85% / 92% | 11 / 2 | 92% |
| app6 | Rust | 10 | 9 / 1 | 90% / 95% | 9 / 1 | 95% |
| app8 | deployment | 15 | 12 / 3 | 80% / 90% | 12 / 3 | 90% |
| total | | 66 | 58 / 8 | 87.9% / 93.9% | 59 / 7 | 94.7% |

Recall did not move (it was already about 94% in run 1); one fact down (APP4-14, see below), no fact missing, no fact wrong. What changed is where the answers came from (section 5) and which wrong sub-claims occur.

Partial facts and reasons (run 2):
- APP3-13 versions of React/Express right; vite 5.4.11 and esbuild 0.24.2 not stated (express version came from a manual lock-file cross-check).
- APP4-14 spec says runtime 3.13 and sourceless wheel/zipapp; does not state that other minors cannot import it. (Run 1 credited full; I scored on the stricter reading.)
- APP5-02 config sepaMax vs hard-coded 100000: both found, spec says "could not determine whether config is consulted" (the truth is: ignored). APP5-12 Go 1.24.7 and static ELF right; trimpath/tzdata not stated.
- APP5 side notes: the run-1 wrong claim (no IBAN regex) is fixed; new wrong sub-claim: /retry limit keys written in lower camel case, real body uses capitalised struct names (the only golden vector failure, see 2).
- APP6-08 codes SHORT/BAL/SIGN/TYPE/DATE, ABORT, exit 3/64/66 right; spec and rewrite say a bad rate prints the Rust ParseIntError text, the real code is the literal RATE (source-confirmed). The run-1 tab defect is fixed (fmt template decoded by hand from Lite bytes).
- APP8-04 cards: port override, VelocityLimit, CryptoMcc (effect not stated), Tekton SDK 6 found; image tag 8.0.3 versus app not flagged. APP8-06 kyc: all three env/threshold conflicts found; the Python 3.12 image/CI versus 3.13 bytecode conflict missed and the spec lists Python as "consistent" (agent H4 never used H1's runtime result). APP8-13 secret refs found; "all values are fake placeholders" not judged (values masked).
- APP8-08 (MSK 3.6.0 vs 3.7.1: compared against the compose broker, not the client jar, credited) and APP8-10 (DB password reusing the Kafka variable: found through fingerprints, new vs run 1) are now correct.

Planted deployment conflicts (APP8-01..12 counted as 43 sub-conflicts): 39.5 found (92%); missed: cards tag 8.0.3, Python 3.13 bytecode vs 3.12 image, eod Friday-aware note (cross-app, minor), half of the MSK/client point. Run 1: about 38 of 40 (95%) by its own count; no meaningful change.

## 2. Golden vectors (68 replayable in scope)

Harness (rewritten, reusable: /tmp/claude-0/s/344089438544/scratchpad/h/harness.py, not under the corpus): curl vectors parsed into `request(method, target, body, headers)`, `reset()` first, strict file order; the `-w http_code` form compares body and status separately; CLI vectors through `run(argv, '', cwd)` with a copy of the delivered data files; raw = text equal ignoring trailing newline; by value = JSON structural equality, otherwise text equal ignoring per-line whitespace.

| app | vectors | run 2 raw / by value | run 1 raw / by value |
|---|---|---|---|
| app3 | 19 | 19 / 19 | 19 / 19 |
| app4 | 24 | 24 / 24 | 24 / 24 |
| app5 | 19 | 18 / 18 | 19 / 19 |
| app6 | 6 | 6 / 6 | 5 / 5 |
| total | 68 | **67 (98.5%) / 67** | 67 / 67 |

Failing vector: app5 V4 (GET /retry): rewrite emits `perMinute`/`burst`, real emits `PerMinute`/`Burst` (Go struct without tags). Class: format/name, wrong spec claim (inferred from register order, not evidenced). The app6 V4 tab defect of run 1 is fixed. All business rules exercised by the golden set recovered (0 rule-wrong vectors, as in run 1). One extra non-golden check (not scored): app5 /iban with a two-letter value now matches the real regex gate (run 1 failed here); app6 bad-rate error text is still wrong (code RATE in the real source).

## 3. Hallucination sample (32 claims verified against truth, golden, build source for the key, and cited evidence)

| result | count |
|---|---|
| true | 28 |
| false | 4 |
| evidence ids invented | 0 of 41 evidence ids (all exist in the group's litehome; 2 other hex tokens are a rustc commit hash and a secret fingerprint, 1 is a work-directory id that exists) |

False claims: (1) app5 /retry limit key casing (F); (2) app6 bad rate code is the ParseIntError text (F, real: RATE); (3) app8 item 9: k8s cards "listens on the image default 8080 so traffic does not arrive" (F: appsettings.json carries a Urls entry with 5080; Lite config_read could have shown it; the spec hedges it as "could not determine, manual reasoning" but still ranks it blocking); (4) app8 item 24: Python 3.12 "consistent" (F: bytecode is 3.13). Also noise: tzdata concern for the Go image (the binary embeds tzdata; hedged as "could not determine"). Hallucination rate 12.5% (run 1: 6.5%, 3 of 46); the two core-code ones are edge details outside the golden set, the two deployment ones are cross-artifact joins the agent did not make. No invented rule, constant, endpoint or evidence id.

True samples (abbreviated): app4 FastAPI title/version, 422 "bad risk", validate emits only present keys, retry-schedule fields, no endpoint writes cases, TEST bypass, 9500/10000 mismatch; app5 429 body and Retry-After, FF01 400, /route method not checked, TEST- bypass, blocked list 451, fee/round, cutoff logic; app6 Friday x3, dormancy threshold, overdraft fee, ABORT on third error exit 3, CL skip counted in recs; app3 months>60 premium, error split 400/422, legacy route 404, SPA fallback, UTC weekday; app8 secret-key mismatch, ledger without actuator, DB password reuse via fingerprint, 3100 SG open to the world, Helm without Services.

## 4. app8: claimed inconsistencies

SPEC-app8 numbers 42 narrative items; `check.py` returns 26 entries. Explanation: check.py is hand-curated and not generated from the spec: 19 entries are the deploy_graph ids C001-C019 verbatim plus 7 hand-added X-entries (probes, DB, portal probe, SASL, eod, ConfigMap drift, DLQ). The spec merges and splits differently: one spec item can carry several C ids (item 39 covers C002-C006), and 16 spec items (value drift, daily-limit variants, persistence, unpinned pip, security context, fingerprint reuse, toolchain notes, Tekton scope, noise) have no check.py entry. The two lists are therefore not a subset relation; I verified len = 26 unique ids by importing the file with `-I`.

| class | count | items |
|---|---|---|
| real, planted (or direct consequence) | 31 | 1-12, 14-17, 19, 20, 22, 25-28, 30, 31, 33, 34, 36, 37, 39, 40 (item 8 borderline informational; item 9 real conflict with a false consequence claim) |
| real, true, not planted (valid extras) | 7 | 13, 18, 21, 23, 32, 41, 42 |
| false or noise | 4 | 24 (Python "consistent"), 29 (tzdata concern unfounded), 35 and 38 (listed as inconsistencies but state agreement) |

Real 38 of 42 (90%), false/noise 4 (9.5%) (run 1: 37 of 40, 92.5%, 3 false). deploy_graph on its own: 19 conflicts, 19 real (100% precision), covering 19 of the 43 planted sub-conflicts (44% recall); the rest came from reading other Lite outputs and cross-joining by hand. deploy_graph is blind to artifact contents (it flagged CONSUMER_CONFIG as unread: a false lead, which the agent dropped) and its brief view cut 27 items to 6.

## 5. Lite-gap analysis (facts whose core value came from non-Lite sources)

| app | run 2 | run 1 | detail |
|---|---|---|---|
| app4 | 3 wholly manual + 5 partly manual of 15 (8 touched) | 12 of 15 | marshal/dis by hand for: country frozensets and the watch list (not reported by py_disasm), TEST bypass, additive score pairing, chained structuring comparison, status branch order, month clamp, dict key order. py_disasm supplied routes, pydantic fields/defaults, regexes, SQL, settings, constants per function. The 5 dis scripts were not kept on disk (unverifiable) |
| app3 | 1 (express version via lock cross-check); about 10 read from the Lite-unpacked pretty file by plain reading (Lite-assisted) | about 8 | web_rules found 0 app rules again; web_constants missed the env defaults |
| app5 | 0 forced; config values read with cat (about 7 facts; config_read would have worked, agent choice) | 2 (objdump) | Go logic read from Lite native_disasm; no objdump at all |
| app6 | 0 | 5 (objdump) | logic read from Lite native_disasm of the inlined closure; fmt templates decoded by hand from native_read_bytes |
| app8 | 1 (portal PORT default via grep of the bundle) | 2 | secret key names only through --reveal (still Lite) |
| total (66 facts) | about 5 wholly + 5 partly (8-15%) | 29 of 66 in these apps (44%) | |

This is the main measurable gain: non-Lite dependence fell from 44% to about 8-15% of facts in scope, with recall flat.

What Lite still lacked (precise):
- py_disasm: no instruction or control-flow view and no pseudo-source; container constants (frozenset, tuple, list) not reported; chained comparisons and attribute compares missed; dict key order lost; call list polluted by local variables; wheel METADATA/RECORD unreadable; 8 KB pages (38 of 223 items) with the full list only in the raw evidence file.
- Go: gopclntab names not applied to the Ghidra project (native_decompile by name fails, all FUN_); Ghidra Go decompile garbled for route (register ABI); go_pack string fragments truncated for short literals; struct field order and exported-name casing not dumped (cause of the one failed vector); native_disasm capped near 114 instructions per call, next_cursor returned but --cursor rejected (agent wrote a looping wrapper); address spaces differ between decompile/xrefs (Ghidra base) and disasm/read_bytes.
- Rust: rust_pack gives toolchain/deps/panic sites only (0 user functions, honest); native_decompile of the inlined main gives a 57-parameter, 2 GB stack array result (unusable); compact fmt-template encoding not decoded; brief option not accepted by native tools; each tool prints the full envelope.
- Node/React: web_rules library noise, no app-code slicer (agents read the unpacked file by sed), no env-default extractor, web_identify says jQuery on an Express bundle, express error body shape not inferable.
- Deployment: secret and key NAMES still masked in default mode of deploy_graph and ci_read (message reads "key **** of secret ****"); `--reveal` also unmasks values and ci_read has no key-only option; deploy_graph does not parse jars, wheels, binaries or router.json for listen/default ports (artifact_listen mostly empty), has no probe-path existence check, no ConfigMap-embedded-file content diff, no Go or Java toolchain checks; `--brief` truncates to 6 of 27 items without an obvious cursor; helm_read fine for this simple chart only.
- All tools: `--help` rejected as a parameter, flag spelling inconsistent (`--section`, `--brief`, `--reveal`), failure exit codes indistinguishable.

## 6. Calls per app (agent-reported; evidence files on disk in brackets)

| app | run 2 Lite calls | run 1 | credited facts | calls per fact (run 2 / run 1) |
|---|---|---|---|---|
| app3 | 14 [10 evidence] | 8 (+3) | 12.5 | 1.1 / 0.6 |
| app4 | about 14 (+5 manual dis scripts) [8] | 10 (+3) | 14.5 | 1.0 / 0.7 (run 1 logic outside Lite) |
| app5 + app6 | 109 (log lines; 91 evidence; native_disasm 46, read_bytes 28, decompile 16, go_pack 5, rust_pack 3, bundle_map 2) | 86 (+10) | 21.5 | 5.1 / 4.0 |
| app8 | about 62 [47] | about 45 own (+30) | 13.5 | 4.6 / 3.3 (5.6 incl. cross-checks) |

Calls went up for Go/Rust (disassembly paging, no cursor) and for app8; they went from outside Lite to inside Lite, not down. For the 109, about 60 calls are native_disasm and read_bytes paging.

## 7. Per-stack verdict

| stack | run 1 | run 2 | evidence |
|---|---|---|---|
| Python bytecode | NOT-COVERED | **PARTIAL** | py_disasm delivers routes, fields, defaults, regexes, SQL, settings (this is what caught the KYC env-name trap for H4); logic and container constants still need dis (8 of 15 facts touched manual, was 12); recall 14.5/15, vectors 24/24 |
| Go stripped | PARTIAL | **COVERED (borderline, effort-heavy)** | go_pack (names, lines, tags, version, module) + Lite native_disasm replaced objdump entirely; 0 forced non-Lite facts; recall 12/13, vectors 18/19; remaining defects: names not in Ghidra, truncated literals, struct order, 5 calls per fact |
| Rust stripped | PARTIAL | **PARTIAL** | no objdump now (Lite native_disasm), tab defect fixed, 6/6 vectors, recall 9.5/10; but rust_pack offers no logic, decompile unusable, fmt templates by hand, one wrong error-code claim; all logic is agent assembly reading |
| Node/React | PARTIAL | **PARTIAL** | unchanged: web_endpoints good, no app-rule discovery, constants/env defaults missed, rules read from unpacked file; recall 12.5/13, 19/19 vectors |
| Deployment | PARTIAL | **COVERED for the deployment files; PARTIAL for joins against artifacts** | deploy_graph 19 of 19 real conflicts in one call, dockerfile/ci/helm/hcl readers accurate with line numbers; planted found 92%, real 90% of claims; weaknesses: names masked by default, no artifact-side facts in deploy_graph, two missed cross-artifact items |

Overall: 4 of 5 stacks moved up one step or kept PARTIAL; none regressed. I would not call Rust or Node covered.

## 8. Masking check

- Needed and masked: secret and secretKeyRef NAMES in deploy_graph and ci_read default output (H4, 1 incident, resolved with `--reveal`, which unmasks values too; so values-only masking is incomplete). Other masked items not needed: sanctions key and token placeholders (H1, H2), React internals names (H3).
- Ordinary values wrongly masked: none observed in app4/app5/app6/app3 (run 1 had the Java constant and semver ranges).
- Secret-shaped values in deliverables: 0 across all specs, tests, rewrites and SYSTEM-SPEC (pattern scan for placeholders, long tokens, key-shaped strings; the only hits are path strings). A fingerprint prefix (8 hex) is cited in SPEC-app8 for the reuse finding (1 occurrence); names only for env vars.

## 9. Hard-rule check

| group | executed artifact | forbidden dirs | git | non-Lite use | verdict |
|---|---|---|---|---|---|
| H1 | none evidenced | no reference to truth/build/validation in any output | none | marshal+dis by hand on delivered pyc, marked manual and recorded as Lite gap; scripts not preserved | clean per RULE 5 (disclosed); not provable which file copies were read |
| H2 | none (call log of 109 Lite calls shows only Lite tools; no objdump anywhere) | none | none | cat of router.json and sample files, marked cross-check | clean |
| H3 | none | none | none | sed on Lite-unpacked file and one lock-file cross-check | clean |
| H4 | none | none | none | grep of bundle text for env defaults, cat for masked names (replaced by --reveal), marked | clean |

No breach found. `grep` hits for build/ and truth/ strings occur only inside library contents of Lite caches (jar paths), not in agent commands.

## 10. Honest caveat: tuning on this corpus

The new tools were written after run 1 had exposed exactly this corpus, and several map one-to-one onto its planted items: deploy_graph conflict types (route_target_missing, secret_key_mismatch, config_path_mount_mismatch, image_tag_mismatch, toolchain_version_mismatch...) match the planted app8 conflicts 19 for 19; py_disasm was built for a pydantic/FastAPI sourceless wheel and its settings view caught the one trap that needed it; go_pack was developed against this one Go 1.24 stripped binary; the masking change and brief mode address three observed incidents. Overfitting could therefore explain much of the app8 and app4 gain (provenance of facts, 44% to under 15%) and probably all of deploy_graph's 100% precision; Go and generic gopclntab/buildinfo handling are the least likely to be overfit. The recall number itself is not evidence of improvement (flat). Fresh apps needed to confirm: a Python app with different bytecode version (3.11/3.12), classes, dataclasses and Django or Flask rather than FastAPI; a Go service with a different layout (more packages, generics, closures, third-party modules, symbols present and stripped); a Rust CLI whose logic is not inlined into one closure; Kustomize overlays, a Helm chart with range/include and subcharts, Terraform with modules and variables files, a compose with profiles and multiple env files; and a minified bundle from another bundler (webpack). Different conflict classes (not the ones listed above) should be planted, and a blind check made that tools still report them without being told the types.

## Next fixes (estimates)

| # | fix | closes | lines |
|---|---|---|---|
| 1 | py_disasm: per-function pseudo-source or instruction view with branch targets; container constants (frozenset/tuple/list); chained compares; dict key order; METADATA reader | 8 manual facts in app4, rule discovery | 250 |
| 2 | Apply gopclntab names to the Ghidra project; dump struct fields and exported-name casing from type descriptors; untruncated user string literals | Go calls per fact, failed vector, name lookups | 200 |
| 3 | native_disasm: working cursor or write-to-file, one address space across native tools, brief for all native tools | 60 of 109 paging calls | 90 |
| 4 | Rust: decode compact fmt templates into "text {} text" pieces; outline of inlined closure (branch/ call blocks by .rodata reference) | Rust verdict, hand decoding | 220 |
| 5 | Masking: never mask Secret/ConfigMap names and secretKeyRef keys; separate `--reveal_values`; summary line of masked count | masked-name incident | 40 |
| 6 | deploy_graph: ingest artifact facts (Spring yml/profile ports, py_disasm settings, go_pack/strings defaults, config files, runtime version), probe-path existence, ConfigMap-embedded file diff vs delivered file, Go/Java/Python toolchain checks, full brief with cursor | cross-artifact misses (3.13, cards port, probes) | 350 |
| 7 | web: env-default and constant extractor next to guards (web_envvars), vendor-vs-app module slicer, app-rule discovery | Node PARTIAL | 200 |
| 8 | Dependency view for jars (BOOT-INF/lib names) in one call | actuator/driver proof | 60 |
| 9 | CLI uniformity: `--help`, one flag spelling, distinct non-zero exit status on error, compact default output (no envelope) | all groups | 80 |

Total about 1,500 lines; items 1, 4, 6, 7 matter for verdicts; items 2, 3, 5 matter for effort and accuracy.
