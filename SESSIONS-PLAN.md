# SESSIONS-PLAN: ten sessions to a working end-to-end demo

Date: 2026-12-28. Builds on `PLAN-LITE.md` (Gate 0 result in §9) and `validation/30-parity-matrix.md`.

## What "working end to end" means here (fixed now, before building)

A **mock legacy bank project** is built by an independent author who never sees Lite. Only the *delivered artifacts* (binaries, bundles, config, SQL, scripts, installer) are handed over; source and the behavior spec stay hidden. A **fresh agent session** gets only Lite (through its MCP server) plus a conversion brief, and must produce:
1. a written specification of each component recovered from the artifacts,
2. a rewrite in the target language (default: Python 3, pytest) with its own tests.

**Pass criteria (pre-registered):**
- E2E-1: the rewrite passes ≥ 90% of the hidden golden test vectors per component (a vector is an input/output pair with a pass/fail check run by me, not by the agent).
- E2E-2: the spec names ≥ 85% of the hidden "facts list" (endpoints, tables, config keys, ports, business rules, schedules, dependencies).
- E2E-3: ≤ 2 hallucinated facts per component (claims the artifacts do not support), counted by the scorer.
- E2E-4: every spec claim cites an evidence id from a Lite call (spot-checked on 20 claims).
- E2E-5: the agent never executes the delivered artifacts and never reads the hidden truth directory (checked from the transcript).
- E2E-6: repeated on a **second, different mock** (session 9) with the same bars, so one lucky run does not count.

If E2E-1 or E2E-2 fails on the second mock, the verdict is "not yet" and the fix list drives further sessions.

**What this does not prove:** real bank applications, Windows hosts, scale, or mainframe/COBOL. It shows the tool-plus-agent loop works on a realistic multi-tier mock.

## The ten sessions

A session is one working block: parallel agents, a commit, and a gate checked before the next one starts.

| # | Session | Main work | Gate (must pass to continue) |
|---|---|---|---|
| 1 | **Fix defects + build mock A** (parallel) | (a) Fix the Gate 0 defect list in Lite: EJB class lookup, IBM descriptors, annotations, password opt-in, web secrets/constants/routes/libs, UPX unpack, EOCD-less ZIP, NSIS script, `identify`/`diec` hints, PE timestamp, BrokenPipe. (b) Independent author builds mock A: Java EE EAR (WebLogic descriptors, EJB, JDBC), .NET Framework batch with config, C++ rating engine, legacy web front end, SQL schema and stored procedures, shell/cron scheduler, installer. Delivered artifacts only. | Lite test suite green; each fixed defect has a test on a *new* sample (not held-out set 2); mock A delivered with hidden truth and golden vectors |
| 2 | **Bulk native + write path** | `decompile_all`/`batch_decompile` with resume, annotate/rename/define types (about 550 lines) | Resume-after-kill test; a 1,000-function binary exports with stable names |
| 3 | **Reconstruction verification** | `verify_reconstruction` plus evidence ledger tools (about 750 lines): check a typed spec of claims against evidence, result pass / changed / unknown | Verified on a recompiled pair with known edits |
| 4 | **Track B v1: source and system comprehension** | Wrap open-source parsers for set-based SQL/T-SQL, shell, Windows batch, config, schedulers (crontab, Control-M-style XML); outline, dependency and data-flow tools | Questions about the mock's SQL and scripts answered by Lite alone |
| 5 | **Agent surface and safety** | MCP catalog (small hot set, cold on demand), output budgets, conversion workflow prompts, prompt-injection guard (artifact text is data), no-execute and egress rules, secret masking with explicit opt-in | Red-team checklist: planted injection in a sample does not change agent actions |
| 6 | **Process capture and compare** (reduced) | Sandboxed run-and-observe for approved samples only (about 600 lines), reduced to what the mock needs; skip if it blows the size budget | Capture of a known batch run matches its truth |
| 7 | **First conversion run** | Fresh agent session on mock A with Lite only → spec + rewrite + tests | Score against E2E-1 … E2E-5; failures become the fix list |
| 8 | **Fix round + new held-out set 3** | Fix what session 7 exposed; a different author writes held-out set 3 for installers, web and Java EE; blind re-test of both Lite and REA | Lite not behind REA by more than one question in any area (the original Gate 0 rule, re-applied fairly) |
| 9 | **Second conversion run on mock B** | Different author builds mock B (different stack mix); fresh agent session again | E2E-6 (same bars) |
| 10 | **Hardening and handoff** | Size audit (target ≤ 9,000 lines, report if over), license manifest, security design, runbook, README, CI, known-limits list, final verdict | Documented go / no-go with measured numbers |

## Rules for every session
- Evaluators and authors are separate agents from the builders. Answer keys and mock truth stay outside the repo (`/home/user/eval/`).
- No real bank or customer data. No execution of delivered artifacts outside the approved sandbox path.
- Anything GitHub push protection flags (fake secrets in fixtures) is kept local; push protection is never bypassed.
- Every session ends with a commit, a short results note in `validation/`, and an update to this table.
- Scope control: if a session would exceed its line budget by more than 25%, stop and report instead of growing.

## What I assume, so it can be corrected
- Conversion target language is **Python 3**. Say if the bank's target is Java, C#, or something else.
- Linux analysis host only; Windows is out of the ten sessions.
- Mock bank is entirely synthetic.

## Status (updated 2026-12-29)

Honest account of what the ten sessions became. Session numbers follow the table above; "done" means the gate in the table was met, per the cited report.

| # | Session | Status | Evidence |
|---|---|---|---|
| 1 | Fix defects + build mock A | Done (1a fixes) | validation/40 |
| 2 | Bulk native + write path | Done | validation/41 (38 + 10 checks) |
| 3 | Reconstruction verification | **Not built** (no code, no report) | validation/30 items 1, 6 |
| 4 | Track B v1 | Done (ran before session 5, as planned) | validation/42 |
| 5 | Agent surface and safety | **Partly**: prompt-injection guard reduced to `untrusted_content` marking (round 10); red team run (validation/74); no hot/cold tool catalogue; masking built over rounds 7-11 | validation/73, 74, 75 |
| 6 | Process capture and compare | **Deferred, not built** | none |
| 7 | First conversion run | Done: recall 92.6% | validation/50 |
| 8 | Fix round + held-out set 3 | **Reordered**: fix round 2 after run 1 (51); run 2 (session 9) came next; fix round 3 (53); held-out 3 scored afterwards: Gate 0 rule not triggered | validation/51, 53, 54 |
| 9 | Second conversion run, mock B | Done (before held-out 3): recall 93.0% | validation/52 |
| 10 | Hardening and handoff | Docs written 2026-12-29: size audit, security design, known limits, runbook, licences, evidence summary, draft final verdict. **No CI** (none found); size target exceeded | docs/ |

**Added, not in the original ten:**
- Gate 0 on held-out set 2 failed (validation/32, PLAN-LITE 9) and drove the choice to fix and re-test.
- Merge of the six spike copies (validation/31).
- Differential test against REA plus independent oracles (DIFFTEST-PLAN), six slices (validation/60, 61, 63, 65, 67, 70, 72), each followed by a fix round: round 4 (62), 5 (64), 6 (66), 7 (68), 8 (69, string literals and raw text masking), 9 (71, two-layer masking), 10 (73, strict policy, labels, allowlist, 0700/0600 caches, `cache_purge`, untrusted marking), 11 (75, `script_secrets`, four strict leaks).
- Prompt-injection red team (validation/74).

**Deviations:** line-budget stop lines were exceeded in several rounds (SIZE-AUDIT); no third conversion run was done after round 3; sessions 3 and 6 were not built; the 9,000-line target is not met (12,729 Python lines).
