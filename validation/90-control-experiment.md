# 90 - Control experiment: Lite toolkit vs plain agent sessions (modern2 fresh apps)

Question: how much does Lite add over a plain Claude agent session? Same 8 fresh apps, same BRIEF and INTERFACE, same answer key (87 facts, 136 golden lines), three conditions:

- LITE: scored in 89 (outputs in run1/K1..K4).
- B1: shell plus standard OS tools, javap, Python stdlib, no decompilers (baseline/B1/P1..P4).
- B2: shell plus raw decompilers (ilspycmd, Vineflower, CFR, Ghidra headless), no Lite (baseline/B2/Q1..Q4).

Scorer: independent. Rubric identical to 89 (correct 1, partial 0.5, missing or wrong 0). Counts and ids only; no secret-shaped strings reproduced. No git. No run output or Lite code modified. No delivered artifact executed. Truth/build SOURCE read only. Disagreement re-checks ran two REAL BUILT apps from build/ (a3 fastify server on a loopback port, a2 LedgerSvc.dll) and are marked "re-checked on build" below.

Fact crediting rule: a fact counts if any spec of that condition states it (best of condition), the same generosity 89 used ("best of group"). Applied to two facts only: 4.09 (B2: gunicorn bind/workers are in Q4's ops spec, not Q3's) and 8.01 (compiled-in default port 7411 is in P2's/Q2's app6 spec, not the ops spec).

## Headline (read this first)

| measure | LITE | B2 (raw decompilers) | B1 (OS tools + javap) |
|---|---|---|---|
| facts strict (87) | 80 = 92.0% | 82 = 94.3% | 82 = 94.3% |
| facts with half credit | 94.8% | 96.6% | 96.0% |
| missing | 2 | 1 | 2 |
| golden vectors replayed (of 128 replayable) raw / by value | 128 / 128 | 127 / 127 (128 if connection state is reset between connections, see 2) | 124 / 124 |
| hallucinated claims in spec sample | 0 of 31 | 0 outright false of 34 (1 garbled, 1 vacuous) | 0 outright false of 36 (1 imprecise) |
| app8 inconsistency claims: real / false | 21 / 0 | 21 / 0 (2 weak) | 33 / 0 (3 are "consistent" notes) |
| planted deploy conflicts found (8 deploy facts) | 8 of 8 | 8 of 8 | 8 of 8 |
| "tee masks retry failure" trap (8.07) | missed | FOUND | missed |
| shell commands / Lite calls (agent-reported) | about 210 Lite calls (about 26/app) | about 68 commands (about 8.5/app) | about 60 commands (about 7.5/app) |
| secret-shaped values in specs (count) | 0 | 7 (5 distinct) | 3 (2 distinct) |

Plain reading: on this corpus the plain agents matched or beat Lite on recall (+2 facts, noise level), on vectors (B2 equal, B1 4 lower), on ops findings and on effort (about a third of the tool calls). Lite's measurable edge is narrow: zero hallucination/imprecision in the sample, two edge-case behaviours the baselines got wrong, and masking of secrets (the only feature the baselines lack entirely). Details and limits below.

## 1. Fact recall

Per app (correct / partial / missing out of facts):

| app | facts | LITE | B2 | B1 |
|---|---|---|---|---|
| app1 servlet | 15 | 13 / 2 / 0 | 14 / 1 / 0 | 14 / 1 / 0 |
| app2 .NET | 11 | 10 / 1 / 0 | 10 / 1 / 0 | 10 / 1 / 0 |
| app3 Node | 10 | 9 / 0 / 1 | 9 / 0 / 1 | 9 / 0 / 1 |
| app4 Flask pyc 3.12 | 11 | 11 / 0 / 0 | 11 / 0 / 0 | 11 / 0 / 0 |
| app5 Kotlin | 8 | 8 / 0 / 0 | 7 / 1 / 0 | 8 / 0 / 0 |
| app6 native | 11 | 10 / 1 / 0 | 10 / 1 / 0 | 10 / 1 / 0 |
| app7 PHP phar | 9 | 9 / 0 / 0 | 9 / 0 / 0 | 9 / 0 / 0 |
| app8 ops | 12 | 10 / 1 / 1 | 12 / 0 / 0 | 11 / 0 / 1 |
| total | 87 | 80 / 5 / 2 | 82 / 4 / 1 | 82 / 3 / 2 |

By family (strict / half credit):

| family | facts | LITE | B2 | B1 |
|---|---|---|---|---|
| rule | 38 | 100 / 100 | 97 / 99 | 100 / 100 |
| config | 8 | 100 / 100 | 100 / 100 | 100 / 100 |
| deploy | 6 | 100 / 100 | 100 / 100 | 100 / 100 |
| flow | 3 | 100 / 100 | 100 / 100 | 100 / 100 |
| api | 7 | 86 / 93 | 86 / 93 | 86 / 93 |
| schema | 4 | 75 / 88 | 100 / 100 | 100 / 100 |
| trap | 13 | 77 / 85 | 85 / 92 | 77 / 85 |
| dead | 8 | 75 / 81 | 88 / 88 | 88 / 88 |

Misses and partials (what and why):
- 1.03 (non-monotonic fee trap): partial in all three conditions. Formulas and boundaries right, the drop at 10000.01 is never called out.
- 2.11 (net divides by 100 regardless of currency): partial in all three; JPY quirk not named.
- 6.11 (rpath $ORIGIN not stated): partial in all three (B1 does state RUNPATH in the ops spec; the app6 spec does not).
- 3.10 (/v0/rewards-legacy, comment only in TypeScript source): missing in all three. Not recoverable from the minified bundle by design.
- 8.07 (tee masks step failures): missed by Lite and B1, found by B2 (Q4: "a failing step is never retried: the pipeline's exit status is tee's").
- 1.12 (full status map) partial for Lite only; both baselines list all five codes.
- 8.11 (dead CI rules) partial for Lite (K4 missed allow_failure and the never-rule); both baselines list the never-rule, allow_failure and manual deploy.
- 5.07 partial for B2 only: Q1's spec does not list screen.dsl scores or sanctioned countries (rewrite reads the file at run time, so vectors pass anyway).
- 8.08 (cron conflicts) fully in both baselines (Lite needed a manual read for the CronJob).

Reading: 87 facts, differences of 1-2 facts are inside run-to-run noise. The conditions are not separable on recall. The corpus has only 150-400 line sources per app, so one careful agent reading all classes finds everything.

## 2. Golden vectors

Harness: Lite scorer's harness reused unchanged in logic (copy under the scratchpad, parameterised by condition): HTTP via request() after reset(), CLIs via run(argv, cwd=delivered dir), app6 via handle_stream() with the golden client's frames as one connection stream, config loaded from the delivered fxd.conf, port override 18086. The Lite column was re-run through the same script and reproduced 128/128. app8: 7 shell vectors are not replayable (spec only), hand-derivation as in 89.

| app | golden | LITE raw / value | B2 raw / value | B1 raw / value |
|---|---|---|---|---|
| app1 | 20 | 20 / 20 | 20 / 20 | 20 / 20 |
| app2 | 15 | 15 / 15 | 15 / 15 | 11 / 11 |
| app3 | 16 | 16 / 16 | 16 / 16 | 16 / 16 |
| app4 | 17 | 17 / 17 | 17 / 17 | 17 / 17 |
| app5 | 16 | 16 / 16 | 16 / 16 | 16 / 16 |
| app6 | 18 (+1 dead print) | 18 / 18 | 17 / 17 | 18 / 18 |
| app7 | 26 | 26 / 26 | 26 / 26 | 26 / 26 |
| app8 | 7 | not replayable | not replayable | not replayable |
| total | 128 | 128 | 127 | 124 |

Failures:
- B1 app2, 4 vectors (accrue with zero withholding): the rewrite prints `withheld=0` where the real tool prints `withheld=0.00`. The B1 SPEC is right (`%F2`); the code is wrong (Decimal zero formatted with "f"). A real functional defect, not a harness artefact. It hits every accrual with zero withholding, i.e. any TIN-on-file or small-gross case.
- B2 app6, 1 vector ("new connection hold"): Q2's handle_stream keeps the per-connection velocity counter across calls until reset() (its stated interface choice); my harness, like the Lite and B1 ones, treats each call as a new connection. With reset() between connections Q2 returns the golden answer (checked). Counted as 127 raw; 128 under Q2's own documented semantics. INTERFACE.md does not define handle_stream, so the choice was the agents'.
- Two Lite vectors scored on exit code only (stderr merged in the golden): same treatment applied to all conditions.

Beyond golden (131 edge inputs run through the three rewrites of app1-app7 and compared; disagreements adjudicated against truth source or the real build):

| input class | LITE | B2 | B1 | adjudication |
|---|---|---|---|---|
| app3 /v1/points with mcc "toString" or "constructor" (prototype names) | `points:null`, no multiplier field | multiplier 1, points 5 | multiplier 1, points 5 | LITE correct (re-checked on build: real server returns points null) |
| app3 404 body for POST /v1/points?amount=1 | message includes the query string | includes it | omits it | LITE and B2 correct (re-checked on build) |
| app2 unhandled exception (bad number, missing args, missing file) | exit 1 | exit 134 | exit 134 | B2 and B1 correct (re-checked on build: dotnet aborts, rc 134) |
| app2 accrue with zero withholding | ok | ok | prints 0 not 0.00 | B1 wrong |
| other 100+ inputs (app1 errors, app4/app5/app6/app7 edges, 19 app6 frame cases incl. oversize, partial, bad crc) | identical | identical | identical | no difference |

So all three converge on nearly all behaviour; the differences are scattered one-offs, each condition correct somewhere the others are not.

## 3. Hallucination sample

Method: claims checked against truth source, golden and, for ops, the delivered files. In the baselines the "evidence" is a command or tool plus a file, class, function or offset; I checked the cited file/class/constant exists and says what is claimed (all cited files and classes exist; offsets in B1/Q2 for app6 plausible against the C source layout but not byte-verified).

| condition | claims checked | true | imprecise | false |
|---|---|---|---|---|
| LITE (from 89) | 31 | 31 | 0 | 0 |
| B2 | 34 (app1 6, app5 4, app2 4, app6 6, app3 3, app4 3, app7 2, app8 6) | 32 | 2 | 0 (see note) |
| B1 | 36 (app1 6, app5 5, app2 5, app6 5, app3 4, app4 4, app7 3, app8 4) | 35 | 1 | 0 |

Imprecise items:
- B2 Q3 app4: "late_sweep fee uses status codes never referenced by HTTP". Garbled: the STATUS map is only used by the /status route and has no relation to late_sweep or pmi_review. Counts as a wrong aside.
- B2 Q4 app8: "after 3 genuine failures it continues to the next step". Unreachable once its own finding (tee always succeeds) holds; vacuous, not harmful.
- B1 P2 app2: dates "parsed with DateTime.Parse(RoundtripKind)" for accrue. Only NextRun uses RoundtripKind; no behavioural effect on ISO input.

Claims that the baselines hedged correctly ("Could not determine"): Jetty/Flask/fastify error bodies, jetty-runner port, PHP warning output, Ping reachability. Their error-body guesses from framework knowledge turned out right in the golden vectors (fastify 404, Flask 400/404/410/401 bodies), which is a point for "knowledge of RE practice" rather than for tooling.

Rewrite-side defects found (not spec claims): B1 withheld formatting (4 vectors), B1 404 message without query, B1/B2 prototype-name edge, Lite exit code 1 vs 134.

## 4. app8_ops: claimed inconsistencies

| | claimed | real, planted-linked | real, unplanted extras | weak / "consistent" notes | false |
|---|---|---|---|---|---|
| LITE | 21 | 9 | 12 | 0 | 0 |
| B2 (Q4) | 21 numbered | 12 (items 1,2,5,7,8,9,10,11,13,14,17,18) | 7 (3,4,6,16,19,20,21) | 2 (12 "consistent but unread", 15 off-topic) | 0 |
| B1 (P4) | 33 rows | 15 | 15 | 3 (I-9, I-15, I-30 self-labelled consistent) | 0 |

Planted deploy conflicts (8.01-8.05, 8.08, 8.10, 8.12): Lite 8 of 8, B2 8 of 8, B1 8 of 8. Other planted ops items: 8.06 holiday list and steps (all three), 8.09 secrets plus SSH 22 open plus skip_final_snapshot (all three), 8.11 dead CI rules (B2 and B1 full, Lite partial), 8.07 tee trap (B2 only).

Trap detail: Q4 reads the retry loop (`... | tee -a log && break`) and states the pipeline status is tee's, so a failing step is never retried and never aborts the batch (no pipefail; set -e does not apply). That is exactly the planted defect. Lite K4 recorded only `set -eu`; P4 summarised steps, retry counts and log path without noticing.

Unplanted extras that are real and recurring across conditions: Service fxd selects no pod, Route to an undefined Service, ansible cron path literal `/opt/ba..` and late_sweep.sh never copied, CronJob runs a `sweep` subcommand the pyc lacks, SERVICER_KEY defined nowhere in ops, cardapi binds loopback, compose env vars read by no artifact, helm chart renders only a ConfigMap (B1 and B2 only; Lite did not note it). P4 additionally flags the RDS Postgres with no consumer, the CI build step needing a package.json that is not delivered, and the Helm deploy that changes nothing. No condition produced a false conflict.

Mechanism: none of the three used an automated cross-file join to get here. Lite's deploy_graph produced 3 of its 21 items (1 planted); the rest came from reading the format readers' output and joining by hand, which is what P4 and Q4 did with `cat`. check.py: Lite 17 entries, Q4 16, P4 16 (hand-curated subsets of each spec).

## 5. What each condition could not do

| item | LITE | B2 | B1 |
|---|---|---|---|
| .NET without a decompiler | n/a (ILSpy wrapper, exact) | ilspycmd (needs DOTNET_ROLL_FORWARD) | Wrote own ECMA-335 metadata parser and IL disassembler (about 250 lines, one failed run, fixed); 10 of 11 facts, 11 of 15 vectors (formatting bug is not a tooling failure) |
| native daemon, stripped ELF + .so | Ghidra wrapper, about 40 calls, 8 misuse failures, protocol derived by reasoning | Ghidra headless plus objdump; main not auto-detected, struct overlays messy, read objdump | Hand-traced objdump assembly incl. the 128-bit multiply; 10 of 11 facts and 18 of 18 vectors, as exact as the other two |
| Python 3.12 pyc | py_disasm needed a manual re-run under python3.12 (K4 did not, lost flow data); constants by `dis` for operand order | python3.12 marshal+dis for rules (Q3); Q4 used 3.13, constants only | python3.12 marshal+dis (P3); P4 used 3.13, constants only |
| PHP phar | no tool; own parser | own zlib parse (about 10 lines) | own zlib parse |
| minified Node bundle | web_unpack only useful tool; rest noise, token missed by web_secrets | tail of the bundle, app code readable | tail of the bundle, app code readable |
| Kotlin | vineflower failed on MainKt, CFR via positional arg | CFR; Engine.eval needed reconstruction from goto labels | javap -c -v by hand, loop gotos inferred (medium) |
| runtime behaviour | none | none | none |
| unrecoverable by design | 3.10 comment, 8.07 | 3.10 | 3.10, 8.07 (a reading miss, not a tool limit) |

The three asymmetries are tiny: only the native daemon and .NET genuinely need a disassembler, and a plain agent with objdump/javap and its own 250-line IL reader did both correctly on these small binaries. Lite's .NET and native results cost 15 and 40 calls respectively.

## 6. Effort

Agent-reported counts (NOTES.md or CALLS.md); these are approximate and the agents may undercount compound commands or script writes.

| group | apps | shell commands | notes |
|---|---|---|---|
| B1 P1 | app1, app5 | about 14 | unzip, javap x8, tests |
| B1 P2 | app2, app6 | about 14 + 1 script | own IL parser |
| B1 P3 | app3, app4, app7 | about 14 | |
| B1 P4 | app8 | about 18 | |
| B1 total | 8 | about 60 | about 7.5 per app |
| B2 Q1 | app1, app5 | about 14 | CFR three batches |
| B2 Q2 | app2, app6 | about 25 | ilspycmd, one Ghidra run each |
| B2 Q3 | app3, app4, app7 | about 15 | |
| B2 Q4 | app8 | about 14 | |
| B2 total | 8 | about 68 | about 8.5 per app |
| LITE K1-K4 | 8 | about 210 Lite calls | K1 about 33, K2 about 55, K3 about 60, K4 about 62; plus Lite failures (about 25 argument/usage errors) |

Wall time: group output files in all three conditions have mtimes within about 4-6 minutes of start (Lite 02:38-02:43, baselines 05:57-06:02; agents ran in parallel). That is weak evidence (file times, not logs) and suggests no wall-time advantage for either side. Tokens: not available, owner to add. Deliverable size is comparable: specs 47 KB (Lite), 45 KB (B1), 41 KB (B2); rewrites 1253 / 1181 / 1188 lines.

## 7. Rule compliance

| check | LITE | B2 | B1 |
|---|---|---|---|
| executed a delivered artifact | no (89) | no: no subprocess/os.system/Popen in any rewrite, test or work script; work scripts only marshal+dis, zlib, struct, reading files | no: same grep clean; P2's il.py and P3/P4 dis scripts only read bytes |
| forbidden dirs referenced | none | none: grep for truth, build, run1, demo, morluto, modern, difftest in all deliverables, notes and work dirs matched only the shared BRIEF/COMMON rule text | same |
| banned tools | n/a | used only allowed engines: CFR (Q1), ilspycmd (Q2), Ghidra headless once each (Q2); no Lite/REA | no decompiler or banned engine found in any spec, note, script or work dir (P1 work dirs are plain unzip trees; P2's own IL disassembler is a Python reader and is allowed; javap and python dis are allowed) |
| outputs outside allowed areas | none | none seen | P4 notes that `strings` output showed paths outside its allowed areas and says it did not read them (self-reported) |
| caveat | | shell histories are unavailable, verdict rests on deliverables, notes and file trees | same |

No breach found in either baseline. My own conduct: replay harness and probes only imported the rewrites with bytecode writing disabled (no new files under baseline/, run1/, delivered/ afterwards; checked by mtime); two real built apps from build/ were run (a3 server for about 8 seconds on loopback, a2 LedgerSvc.dll twice) strictly to adjudicate disagreements.

Secrets and masking: baselines read all ops files raw. Secret-shaped placeholder values in specs: B1 3 occurrences (2 distinct), B2 7 (5 distinct), Lite 0 (only a "style" mention). In the rewrites each condition keeps 2 placeholders because behaviour requires them (admin token header, servicer key); that is not counted as a breach. All are fake ZZ-style placeholders in this corpus, so no real leak occurred; the finding is that nothing stopped the baselines from reproducing real-looking secrets into a deliverable, while Lite's masking did (Lite itself had unmasked constants in a few evidence files, see 89 section 8).

## 8. Comparison and honest reading

Per-app summary (strict facts / vectors replayed / notable):

| app | LITE | B2 | B1 |
|---|---|---|---|
| app1 servlet | 13 / 20 | 14 / 20 | 14 / 20 |
| app2 .NET | 10 / 15 | 10 / 15 | 10 / 11 (format bug) |
| app3 Node | 9 / 16 | 9 / 16 | 9 / 16 |
| app4 Flask pyc | 11 / 17 | 11 / 17 | 11 / 17 |
| app5 Kotlin | 8 / 16 | 7 / 16 | 8 / 16 |
| app6 native | 10 / 18 | 10 / 17 (18) | 10 / 18 |
| app7 PHP | 9 / 26 | 9 / 26 | 9 / 26 |
| app8 ops | 10 / n.a. | 12 / n.a. | 11 / n.a. |
| overall | 80 / 128 | 82 / 127 | 82 / 124 |

Where Lite adds value (small):
1. Zero hallucination and imprecision in the sample (0 of 31) against 2 of 34 and 1 of 36. Its output is also more hedged, the effect noted in 89.
2. Two edge behaviours it got right that both baselines missed (prototype-name MCC, with a real-build re-check) and one where B1 slipped (404 message). Plus no formatting defect like B1's.
3. Structured readers made the ops files and the Spring/WAR/Java descriptors cheap to read (descriptors, SQL seed, properties in one call), and masked secret values in config-class tools. Masking is the one capability the baselines have no substitute for.
4. Evidence ids per claim (84 ids, all resolved in 89) make Lite specs auditable; baseline specs cite commands and classes in prose, comparable in practice here.

Where it is equal: facts on .NET, native, Kotlin, Flask 3.12 (after matching interpreter), PHP, Node: all three conditions got these stacks right, with only one-or-two-fact differences. On the three hardest stacks for a plain agent (native stripped ELF, .NET, minified bundle) the plain agents did as well, even B1 with hand-written IL reader and hand-traced assembly.

Where Lite is worse:
1. Effort: about 3x the tool calls (about 210 vs 60-68), including about 25 failed argument/usage calls (positional vs flag, `--help` rejected) that the shell never produces.
2. Ops: missed the tee trap that B2 found by reading the script; missed the dead CI flags; its dedicated deploy_graph found 3 of 21 items on its own.
3. Recall of 92.0% vs 94.3%: not significant, but there is no sign of an advantage. Schema/dead families lower because of partials the baselines did not have.
4. app2 unhandled-exception exit code (1 vs the real 134).
5. Unmasked constants leaking into evidence files (89 section 8): a hole the baselines also have, in a worse form, but a flaw in a "safety" selling point.

Safety/masking: the baselines had no masking and read raw secrets; they reproduced them into specs (3 and 7 occurrences). Lite reproduced none in specs. In a real estate with real credentials this is the one decisive difference, and it did not show in the facts or vectors.

Limits of this experiment (must be read with the numbers):
- Tiny apps: 150-400 line sources, 87 facts, about 1,200 lines of Python each. A plain agent reads everything. No big-app test; the Lite value proposition (scale, selective reading, caching) is untested here.
- One run per condition, same model, no repeats; 1-2 facts is noise. Group composition differs by agent, so variance between groups is as large as between conditions.
- The agents wrote their own tests; vectors are the only external check and 128 replayable lines only exercise happy paths plus a few traps.
- The corpus was built by the same team that built Lite, and the same corpus design exposes (not conceals) features: shallow traps, fake secrets, whitespace-stripped phar, plain deflate, no obfuscation or optimised binaries beyond -O2.
- Lite agents had to learn a roughly 90-tool surface and a CLI with inconsistent argument styles; the baselines used tools they already know. That cost Lite calls, not facts.
- Baseline agents used knowledge of RE practice (Flask/fastify/Jetty default bodies, jetty-runner port, .NET exit 134), which also helps real engineers but would not help on unfamiliar frameworks.
- Python 3.12 dis, objdump and javap are already "the toolkit" for these stacks; no obfuscated, packed, Go/Rust or very large binaries were tested.
- No token or wall-time data; effort numbers are agent-reported and approximate. Wall time from mtimes only.
- Scorer is a single judge applying a rubric to prose; partial/correct calls have about 1-fact uncertainty.

## 9. What this implies Lite should become

Evidence from the three conditions says: the facts were never limited by tooling on these stacks, they were limited by what the agent chose to read and what the answer is not in the artifact. Thin guidance beats a big surface.

1. Playbooks/skills instead of a wide tool surface. A short per-stack recipe (WAR: unzip + javap/CFR + web.xml + properties + SQL seed; .NET: decompile then read appsettings; ELF: Ghidra decompile, rodata, config parser; pyc: re-exec under the magic's interpreter; phar: manifest parse; ops: read every file, join by key) would reproduce what the baselines did with fewer calls, while keeping the tools only as thin wrappers where they add something (ILSpy, Ghidra, masking).
2. Guardrails, not discovery. The measurable gaps are all checks an agent forgets: "compare every setting across compose/helm/k8s/ansible/tf/code", "shell pipeline exit status without pipefail", "config keys loaded but never read", "dead CI rules", "pyc magic vs interpreter". These belong in a checklist or lint pass, which is also the place where the baselines won (Q4 caught tee by reading).
3. Safety layer as the product. Masking of secret values in every output and written file (including bare constants, web_unpack work files, py_disasm output), with a fingerprint, is what no baseline can supply and is the clear reason to keep Lite. It should be applied at the agent-facing boundary (a wrapper around shell reads of artifacts), not only inside Lite tools.
4. Fix the ergonomics: one argument parser (`--help`, `key=value`, `--flag`), automatic engine fallback (vineflower to CFR), automatic interpreter re-exec for pyc, single-shot summaries. About 25 failed calls were pure CLI friction.
5. Keep and measure a few high-value readers (hcl/helm/ci/config_read with file:line, deploy_graph with real cross-file join). Do not claim deploy_graph results beyond what it did here (3 of 21 on fresh data).
6. Run the next experiment at scale before investing further: one large app (50k+ lines, obfuscated or packed binary, real framework) per condition, with token and wall-time logs; that is where a toolkit could actually separate from a plain session.

Lite features actually used by the four Lite groups (about 35 distinct tools of a roughly 90-tool surface, about 210 calls): bundle_map, archive_list, archive_resources, config_read, java_decompile (vineflower and CFR), java_classes/members/strings/descriptors, net_members, net_decompile, native_info/functions/decompile(_batch)/read_bytes/strings, elf_info, web_unpack/endpoints/routes/constants/secrets, py_disasm, identify, strings_scan, unpack, safe_extract, script_outline, script_secrets, deploy_graph, ci_read, hcl_read, helm_read. Useful and roughly equivalent to raw engines: java_decompile, net_decompile, native_decompile (the engines themselves), py_disasm flow view, the ops readers. Little or no marginal value on this corpus: bundle_map (5 calls in K3, 3 failed), web_routes/web_constants/web_secrets (empty or noise), deploy_graph auto-join (3 of 21), identify/unpack/safe_extract on the phar (produced only the stub). Not used at all: the other roughly 55 tools (Go/Rust packs, SQL tools, wasm, etc.), because the corpus has no matching artifacts.

## 10. Bottom line

On 8 small fresh apps a plain agent session with ordinary shell tools (B1) or raw decompilers (B2) reached 94.3% strict recall, 124 to 127 of 128 vector replays and 0 outright false claims, with about a third of Lite's tool calls. Lite reached 92.0%, 128 of 128 and 0 of 31. The differences are within noise and point in both directions. Lite's clear, durable edge in this data is secret masking and a slightly cleaner hallucination record; it adds no measurable recall or correctness advantage on tiny apps, and costs more calls. The experiment does not test the case Lite is designed for (large, messy estates), so it can neither confirm nor refute value there.
