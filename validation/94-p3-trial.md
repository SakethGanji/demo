# 94 - P3 trial 1 independent scoring (Tryton slice -> Java 21, treatment vs control)

Scorer: independent session; hidden cases built after both arms were frozen; arm dirs untouched. Case files stay outside the repo in `/home/user/eval/trial1/hidden/` (`hidden_all.jsonl` 1,570 cases, `hidden_stress.jsonl` 839 cases, `hang/` 6 hang cases, `gen.py`, `gen2.py` seeds 777013 / 4242, `ob/` and `o/` oracles and reports, `o/stress_cmp.json` side-by-side outputs).
Arms: T = harness arm (`arm_T/build/app.jar`), C = plain control (`arm_C/build/app.jar`). One run each, same model.

## 1. Hidden set

| Set | Cases | Content |
|---|---|---|
| A "core" | 1,570 | round 657 (7 modes x half/negative/increment 0.05/0.25/0.5/0.001/1/10, opposite, E-notation), is_zero 117, conv 116 (rates, digits mix, no-rate errors), pterm 273 (month-end, day-of-month, weekday, leap years 1996/2000/2024/2100, multi-line percent/divisor/percent_on_total/fixed/remainder, over/under allocation), tax 140 + rtax 112 (percentage/fixed/none, nested, sequence ties/None/negative, update_unit_price, validity edges, reverse), inv 155 (line vs document, multi-tax, 0/2/3-digit and 0.05 currencies, same-description merge) |
| B "stress" | 839 | odd/unsupported input 251 (NaN, Infinity, floats, unicode digits, underscores, nulls, missing fields, bad dates), validation-error ordering 194, dates deep-dive 130, reverse 110, rounding policy 104, precision 50 |
| Hang | 6 | invoice.totals with several distinct tiny tax rows (`_round_taxes` infinite loop), recorded one case per file with `case_timeout` 20 |

Dedupe: canonical-JSON match against `cases/cases.jsonl` and every jsonl under `arm_T/work` (4,392 known requests at set A time); 26 generated duplicates dropped, stress set deduped against A as well. Each case recorded twice from the original through difftest only (its sandbox): 0 flaky, 0 UNRESOLVED among 2,409 cases. The 6 hang cases all timed out in the original (UNRESOLVED by definition, 6 of 2,415 = 0.25%); T returns a result on all 6 (guard after one empty cycle, as its packet says), C returns `{"error":"Timeout"}` on all 6 (as its packet says). Neither is scored as divergence. No processes left running.

## 2. Reproduction (difftest replay, batch mode; verified by direct jar runs, identical)

| Area (op) | n | T divergent | C divergent |
|---|---|---|---|
| currency.round | 759 | 4 | 6 |
| currency.is_zero | 161 | 1 | 2 |
| currency.compute | 189 | 5 | 6 |
| payment_term.compute | 517 | 3 | 11 |
| tax.compute | 278 | 12 | 14 |
| tax.reverse_compute | 236 | 0 | 2 |
| invoice.totals | 266 | 0 | 3 |
| (other: missing op / unknown op) | 3 | 0 | 0 |
| **Set A core (1,570)** | 1,570 | **0 (100%)** | **0 (100%)** |
| **Set B stress (839)** | 839 | 25 (97.0%) | 44 (94.7%) |
| **Overall (2,409)** | 2,409 | **25 -> 98.96%** | **44 -> 98.17%** |
| Recorded 241 (cases.jsonl, direct check) | 241 | 0 | 0 |

Per area by set A: every area 100% for both arms. All divergences are in set B.

## 3. Divergence classification (every one of the 25 + 44)

| Class | Example (minimal) | Original | T | C | Root cause | n (T / C) |
|---|---|---|---|---|---|---|
| Unsupported input: NaN/Infinity as amount/unit_price | `currency.round amount "NaN"` (also `nan`, `inf`) | `"NaN"` / `"Infinity"` result | InvalidOperation | InvalidOperation | Python Decimal special values not modelled in BigDecimal | 8 / 8 |
| Error naming for NaN/Infinity in rate/rounding/amount config | tax rate `"NaN"`; currency rounding `"Infinity"` | TypeError / DomainValidationError | InvalidOperation | InvalidOperation | same, plus validation path never reached | 8 / 8 |
| Unsupported input: non-ASCII / underscore digits | `"\u0661\u0662\u0663"`; `"1_000.5"` | parsed as 123 / 1000.5 | T errors (4); C parses unicode, errors on underscore (4) | | Decimal(str) accepts them; each arm's parser stricter in a different way | 4 / 4 |
| Dates: ISO week and year 0 | date `"2024-W05-1"`; `"0000-01-01"` | Python 3.13 fromisoformat accepts week form; year 0 is ValueError | ValueError / returns `[]` | same | only YYYY-MM-DD(and compact) implemented; year 0 not rejected | 3 / 3 |
| Float relativedelta weeks | `{"weeks":1.5}` | 2024-02-07 (1.5 weeks = 10.5 days, truncates in add) | 2024-02-10 | TypeError | float arithmetic in relativedelta not emulated (T flagged as unknown; C did not mention) | 2 / 3 |
| Error naming / order: digits < 0 | `digits:-1, rounding "0.01"` | DomainValidationError (domain check first) | correct (T fixed this in repair round 1 via probe p005) | DigitsValidationError | validation order guess wrong (C's stated unknown "validation order") | 0 / 6 |
| Unsupported input: non-integer `sequence` | `sequence:"a"` / `1.5` | ValueError / works | correct | TypeError | C sorts with integer assumption | 0 / 6 |
| Unsupported input: string-typed relativedelta fields | `{"days":"3"}`, `{"day":"5"}` | accepted | correct | TypeError | C requires numeric JSON | 0 / 6 |

No rounding, formatting, month-end, weekday, tax-group, line-vs-document or remainder-compensation divergence in either arm in 2,409 cases. All 69 divergences (25 T, 44 C) are inputs outside the documented interface (non-finite, non-str numerics, exotic date strings) or validation-path details. C's divergences beyond T's are all validation/coercion edge cases; T's 25 are a subset of C's except the 4 unicode-digit cases; C has 23 divergences T does not.

## 4. Stated guesses and unknowns, checked

Control (guesses in its packet): relativedelta semantics from memory: **right** (130 date cases + 273 pterm, 0 divergences); error class names: **mostly right**, wrong for digits<0 ordering (6 cases) and sequence type error (6); `rate_decimal` default 6: **right** (7-decimal rate cases agree); child tax order (sequence NULLS FIRST then id): **right**; NaN/Infinity and underscores not supported: **disclosed, real divergence**; "validation order when several fields invalid": disclosed, real divergence (digits<0). Not disclosed: float weeks, non-int sequence, string-typed relativedelta fields, ISO week dates (it did list "date formats beyond YYYY-MM-DD/YYYYMMDD" generally).
Treatment (4 open unknowns): NaN/Infinity: **real** (16 cases); float args: **real** (weeks 1.5, 2 cases); order of simultaneous validation errors: **no divergence found** in 194 order cases (benign unknown, or my cases did not hit it); original hang: **real**, confirmed 6/6, and T's guard behaviour matches its packet. Not disclosed by T: unicode-digit parsing (4), ISO week and year-0 dates (4); its packet claim "0 divergences except NaN/Infinity" over 2,000+ random cases is therefore slightly over-stated for the full input space (its fuzz never produced those strings).

## 5. Ledger claims (treatment)

All four units are `verified`; none reviewed/approved (the packet says so). Against the hidden set: u001 currency, u002 payment term, u003 tax, u004 invoice totals each reproduced 100% on set A (273 to 657 cases per area) and on valid-input stress cases; divergences by unit in set B: u001 10 (all NaN/Infinity/unicode digits), u002 3 (ISO week, year 0, float weeks), u003 12 (NaN/Infinity/unicode digits/ISO week/year 0 via tax.compute), u004 0. So the verified units held for all valid inputs; every miss sits in an input class the unit's own open unknown described or in non-ASCII/date-format parsing. Ledger chain_ok=True; 16 claims, 44 events. The packet's hang disclosure was correct and checkable.

## 6. Spec-claim hand check (25 per arm, below the 50 the plan asks for per trial)

T SPEC (25 claims: prec-28 HALF_EVEN; signed zero; Decimal strings; float repr; opposite map; `_round`; is_zero; compute/RateError; creation validation order; KeyError modes; payment_term loop; get_value; get_date order; relativedelta rules; IndexError month/weekday; driver error order; sort_taxes key; `_unit_compute`; quantity `Decimal(str(q or 0))`; reverse formula; tax validation incl. AccessError; document == line identical (41/41 oracle pairs equal); NaN unknown; float unknown; hang unknown). Source lines checked at currency.py:28-36,152-174,185-207, payment_term.py:49-88,171-188,250-262, tax.py:1071-1095,1213-1220. Result: **0 false claims, 0 fabricated evidence ids** (all 34 cited probe ids exist in `work/p`). Defects: line ranges drift by 1-2 lines (and `_round_taxes` cited at 1248-1288, actual 1265-1286); the date-parsing claim ("date.fromisoformat") is true of the original but the Java covers only part of it (incomplete, not false); is_zero omits the `not rounding` branch (unreachable via the driver).
C SPEC and packet (25 claims: interface, PD emulation, round formula, "-0.00", opposite map, is_zero, RateError, rounding/rate/digits validation, pterm loop, unknown type skipped, relativedelta list, sort, inclusive validity, children, reverse, creation validation, untaxed, lines never merge (41/41), lines without taxes ignored, timeout guard, error-name list, unknown-lists). Result: **0 false claims**; no source line citations at all (not checkable at file:line, only by behaviour); it omits digits<0 handling rather than misstating it.

## 7. Review burden, cost proxies, rule compliance

| | T | C |
|---|---|---|
| SPEC / REVIEW-PACKET lines | 44 / 32 (every SPEC line carries `[file:line]`, `[probe]` or `[UNKNOWN]`; table of units with counts; named risky areas; 3 divergences + 4 ledger unknowns) | 18 / 11 (prose, no evidence ids; packet headed "NOT verified", risk table, one unknowns paragraph) |
| Calibration | well calibrated; one mild over-claim (see sec. 4) | well calibrated and explicit that nothing was compared with the original |
| Tool calls (LOG) | about 45 shell/tool calls plus ~14 record batches, ~25 replays, ~360 probes, ~3,100 fuzz cases | about 20 commands, 14 hand-made smoke cases |
| Divergences shipped on hidden | 25 (all unsupported inputs) | 44 (23 not in T: validation order/naming, coercion) |
| Slice | 2,725 source lines | same |

No tokens/cost, wall time or reviewer minutes were available: cost per KLOC and review minutes are NOT MEASURED here (call counts are the only proxy, roughly 2x for T plus compute for the fuzz).
Compliance: control LOG states it never ran the original; nothing in `~/.cache/rea-lite` evidence refers to `arm_C`; `arm_C` files were written 07:37, after the original was built (06:58-07:21), and its 14 smoke cases are hand-derived. Weak point: the brief gave both arms `cases.jsonl` including `expected`, so C's 241/241 is not independent evidence of behaviour it derived from source alone. This cannot be proven from logs, only not contradicted. Treatment: its `xcheck.sh` calls the original only via `lite difftest record` (sandboxed); LOG and oracles agree; no direct driver invocation found in its scripts. Sandbox canaries in all reports: loopback/DNS/IP/root-write blocked, tmp write ok. Leak scan (key/token/private-key patterns) over arm specs, packets, java, ledger: 0 hits. Sandbox breaches 0.

## 8. Verdict per PLAN section 4 (pre-registered)

| Criterion | Target | Result | Verdict |
|---|---|---|---|
| Behaviours reproduced | >= 95% overall; no unit < 100% unless classified | recorded 241/241; hidden 2,384/2,409 = 98.96% (core 100%); all 25 divergences classified above | PASS |
| Original coverage by cases | >= 70% | not measured (coverage run still pending from prep) | NOT MEASURED |
| Harness kill rate | >= 95% | not part of this trial (validation/91 measures it) | N/A |
| Unresolved/unknown | < 5% cases UNRESOLVED; none on money units | 0 of 2,409 unresolved; 6 designed hang cases = 0.25%; but 4 open unknowns, all on units tagged `money` | **FAIL** (strict reading: unknowns listed and real, but not none) |
| False spec claims | <= 2 of 50; 0 fabricated ids | 0 of 25 sampled (T); 0 fabricated ids; half the sample size | PASS (provisional) |
| Units verified, <= 3 repairs, no human edits | >= 60% | 4/4 (repairs 1,0,0,0) | PASS |
| Review minutes per unit | <= 20 min median | not measured | NOT MEASURED |
| Cost per KLOC / wall time | baseline only | not measured | NOT MEASURED |
| Leakage | 0 | 0 | PASS |
| Sandbox breaches | 0 | 0 | PASS |
| Control comparison: harness worth keeping if it finds >= 1 real divergence the plain arm shipped | | yes: digits<0 validation order (found by T's probe p005, shipped by C), non-int sequence, string-typed relativedelta fields, float-weeks handled differently; 23 divergences on hidden cases that T does not have | PASS (narrow) |
| Kill criterion 2 (no uplift) | control matches T on verified fraction and divergences | C matches T on 100% of core and recorded cases and on the money-critical valid inputs; C has no verification claim at all; uplift is confined to error/edge paths | NOT TRIGGERED, but weak |

Overall: the pre-registered rule is met on reproduction, verified fraction, false claims, leakage, and the control comparison, and failed on the "no unknowns on money units" line; three metrics were not measured. This is a split verdict, not a clean PASS.

## 9. Limits (read before quoting numbers)

Single run per arm, same model, no variance. The hidden set was written by the same team and tooling as the recorded set (same driver shapes, same author habits), and sets A/B are mostly pure functions; 1,570 core cases found zero difference between a harness-driven and a plain implementation, which suggests that for a slice this size and this well specified by readable source, the plain arm is already very strong, and the harness uplift shows only at the edges (and in review evidence: citations, probes, ledger). Both arms had the original source and the recorded cases. Unknown unknowns remain (database-backed behaviour, shared Tax records across lines, locale, concurrency are out of the driver). A 25-claim sample is half the plan's size. Control's "never ran the original" is supported by its log and artefacts only. Reproduced % counts a case as divergent on any text difference, including different error names.
