# 97: difftest / ledger harness upgrade (hang isolation, multi-report ledger, round-3 generators)

Date 2026-12-30. POC scope. Code: `lite/lite/difftest/{driver,compare,runner,tool}.py` (edited, additive), `lite/lite/difftest/gen2.py` (new), `lite/lite/ledger.py` (edited). Tests: `lite/tests/test_difftest_jsonl.py` (+7 checks: hang isolation, multi-report ledger, prefixes), `lite/tests/test_difftest_gen2.py` (new, 11 checks, wired into `tests/run_all.py` as `difftest_gen2`). Mutation scripts `lite/validation/p1/{mutation4,classify4}.py`, results `lite/validation/p1/results/v2r4-*`, `v1-r4.log`, `v3-r4.log` (the 31 MB `out/` stays git-ignored). Usage: `docs/DIFFTEST-USAGE.md` section 7. No secret-shaped values in any of these files.

## 1. Changes
1. **Per-case hang isolation (jsonl_cmd batch).** On a per-line timeout at request k: answers 0..k-1 are kept, request k is re-run alone in a fresh process, the batch restarts at k+1 (cap 60 restarts, then per case). One hang costs one case, rewrite side DIVERGENT `rewrite_timeout`, original side UNRESOLVED. Trial-3 friction ("one hanging case aborts a batch") is addressed for timeouts. Decisions: (a) a case that times out in the batch but answers alone is still reported as failed ("state-dependent"): conservative, and it keeps the old `rewrite hang` test green; (b) crashes keep the legacy behaviour (every later case errors) unless `"isolate":"all"`; `"isolate":false` restores the old timeout behaviour; (c) cost about 2 x `case_timeout` per hang, state inside one process is lost at each restart (reported in `isolation_events` and `not_covered`). Tests: one hanging rewrite case -> 1 DIVERGENT / 20 reproduced; two hanging original cases -> exactly those 2 UNRESOLVED, 7 reproduced; crash with `isolate:all` restarts.
2. **Ledger.** Several reports per unit (`attach_report ... kind=replay|probes|fuzz`, new `reports` op); `verified` requires every current report (latest per kind+path) to pass the threshold and have no unclassified divergent/unresolved, and the refusal names the failing kind/path; unit names accept any unambiguous prefix (ambiguous: refused with candidates; events store the full name); old ledgers are migrated (`kind` column). Existing semantics kept (re-attaching the same path replaces its numbers).
3. **Generators (gen2.py, `harvest --profile ... --source ...`)**: multi-parameter pairwise boundary grid, error paths (missing/extra/mistyped query, JSON body, jsonl request, cli args, stdin junk), string-form variants (hex/binary/octal/exponent/signs/unicode digits/NaN/ISO week/ordinal/offset dates/24:00/...), input-file variants for cli apps (CRLF, BOM, empty, comments, dropped/duplicated/padded lines, +-1 on every number; cases carry `files` and `{tmp}`, materialised inside the sandbox on both sides), threshold/table boundaries (constants and table keys at -1/-0.01/0/+0.01/+1, date keys +-1 day, table keys as query value and last path segment). Deterministic, stride-thinned.
4. **stderr / exit-code compare**: `compare` accepts `stderr`, `stderr_empty`, `exit_class`; `run` rewrites may return `(exit, stdout, stderr)`. Not used in the mutation experiment (the K rewrites' `run` returns no stderr, so comparing it would only measure that).

## 2. V2 rerun (same 910 mutants, same scripts and mutant files)
`mutation4.py` replays the 212 round-3 survivors against an oracle recorded with golden + boundary + structural + date sweep + constant-guided + the new generators (per app 931 to 2,744 extra cases; cli apps capped at about 1,000 for recording time; app6 bytes has no new generator). A mutant is killed if a case DIVERGES that the unmutated K rewrite reproduces (control divergences excluded, as before).

| | killed / mutants | rate |
|---|---|---|
| round 3 (validation/91) | 698 / 910 | 76.7% |
| **round 4 (this)** | **720 / 910** | **79.1%** |

Per app (killed/130): app1 115, app2 103, app3 95, app4 117, app5 103, app6 85, app7 102. New kills 22 of 212 survivors: thresholds/table keys 9, string forms 8, error paths 3, input-file variants 3 (multi-parameter 0). **The 95% target is not met.** The generator work moved the rate by 2.4 points; the remaining mass is mostly not a matter of "more inputs of the same kind".

Control (unmutated rewrite) divergences exclude cases from kill decisions: app1 523, app7 402, app2 359, app3 40, app5 6, app4 2, app6 0. These are the known error-path differences between the 128/128 rewrites and their originals (91 section 2) now found 3-4 times more often; they are findings about the rewrites, and they also blunt the kill test in those apps (a mutant that only changes already-divergent cases survives by construction).

### Survivors (190), classification (`results/v2r4-classification.txt`, heuristic on the source line, then read)
| count | class | note |
|---|---|---|
| 22 | outside the adapter surface | app6 rewrite-only `run(argv)` wrapper; the harness drives `handle_stream` |
| 3 | outside the adapter surface | HEAD/OPTIONS are wire-level, `request()` cannot express them |
| 5 + 2 | equivalent (argued from the line) | neutral arithmetic (`+ target - target`), initial values, default argument never used |
| 2 | equivalent (argued) | working precision / DP-table initial value overwritten before use |
| 2 | gap | guessed exit code of a path where the original dies with an unhandled .NET exception |
| 2 | gap | internal-error / 404 branches of the ORIGINAL not reached |
| 6 | undetermined | rounding quantum: needs inputs with sub-cent digits at that exact step |
| 146 | undetermined (not proven equivalent) | per-line list in the results file; typical: HTTP/PHP/dotnet input parsers with several accepted forms (tz offsets, fractional seconds, `24:00`), table VALUES that no recorded request reaches, `shortage`/`dti` comparisons that need a computed (not input) boundary, apps 2 and 5 file/DSL parsing |

Argued-equivalent plus outside-surface = 34; adjusted rate 720/876 = **82.2%** if those are removed from the denominator. Everything else is counted as missed: I did not prove any of the 146 equivalent, and I would not call them equivalent. Honest reading: about 3 of 4 survivors are likely real gaps of a kind the generators cannot reach by blind input variation (computed boundaries, table values behind lookups that need the right key AND the right companion parameters, parser forms specific to the original), the rest are tolerable.

What would move it: (1) boundary search driven by the original's coverage or by the spec's rules (solve for the input where an intermediate value equals a constant), (2) table enumeration from the original (not the rewrite) so every key is requested with every companion parameter, (3) the original daemon CLI as a cli adapter for app6, (4) a manual equivalence review of the 146.

## 3. V1 and V3 still hold
- V1 replay of the 8 modern2 apps with the changed harness (`results/v1-r4.log`): **K 128/128, B1 124/128, B2 128/128**, identical to validation/91.
- V3 determinism (`results/v3-r4.log`, two complete independent runs with fresh sandboxes and oracles): oracle ids and verdict digests identical ("V3 identical: True"); the per-app oracle ids and digests also equal the validation/91 log byte for byte, so the changes did not alter recorded behaviour or verdicts. Generator output is deterministic (tested; the mutation oracles are content-addressed).
- Fast suite `tests/run_all.py --fast`: 0 FAIL (difftest_p1 36, difftest_jsonl 28, difftest_gen2 11).

## 4. Limits and notes
- Hang isolation covers timeouts; a crash isolates only with `isolate:"all"`. Original-side hangs cost 2 x timeout per hang (recorded twice: 4 x).
- Prefix resolution is case-sensitive after a case-insensitive SQL pre-filter; a unit whose name is itself a prefix of another is addressed by its exact name.
- The generators take constants and table keys from `--source`; for the experiment that was the K rewrite (as in round 3). With a wrong rewrite constant the generator can be steered away from the true boundary (91 open problem 5).
- `files` cases need the file to exist under the corpus (read on the host by the generator); only text files under 200 KB.
- The fast suite regenerates some zip/jar fixtures under `lite/tests/fix*_fixtures` (they show as modified in `git status`); they are test byproducts, not part of this change. An attempt to restore them with git was refused by the environment, so they are left as they are.
- The 45 app6 survivors are unchanged by definition (no new generator for the bytes adapter).
