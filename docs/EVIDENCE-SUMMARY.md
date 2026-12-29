# Lite: evidence summary

Date 2026-12-29. One row per validation stage: the bar fixed in advance, and what was measured. Every figure cites its report. "Self-reported" or "unverified" marks what the repo does not prove. All corpora and mocks are synthetic or public open-source; no real bank application was used.

## 1. Gate 0 and conversion runs

| Stage | Pre-registered bar | Measured | Result |
|---|---|---|---|
| Gate 0, round 1: held-out set 2, 110 questions, 6 areas, blind answerers (PLAN-LITE 9; validation/32) | Stop and vendor REA if Lite trails REA by more than one question in any area, or regresses vs earlier round | Primary (own-tool answers only): Lite 91 (82.7%) vs REA 82 (74.5%); secondary (hand-read answers credited): Lite 101 (91.8%) vs REA 104 (94.5%). Lite trails in A5 installers (-2.5) and A6 web (-6.5) on primary, A3 Java EE (-2.5) on secondary; web regressed vs round 1 | **FAILED** under both measures. The user chose to fix the defects and re-test (departure from the written rule, PLAN-LITE 9) |
| Gate 0, set 3: held-out set 3, 48 questions (B1 installers, B2 web, B3 Java EE), different author (validation/54) | Same rule, re-applied | Secondary: Lite 45.0 vs REA 45.0 of 48 (margin 0 in every area). Primary: Lite 26.5 vs REA 9.0 (margins +8.5, +2.0, +7.0). Assisted answers: Lite 21, REA 39 | **PASSED** (rule not triggered under either measure). Caveats in 54: primary reflects reliance on helper reads as well as quality; assisted labels were self-reported |
| Conversion run 1, mock A (validation/50) | E2E-1 rewrite passes >= 90% of golden vectors; E2E-2 recall >= 85%; E2E-3 <= 2 hallucinations per component; E2E-4 spot check >= 18/20 (SESSIONS-PLAN) | Recall 92.6% (75 of 88 found, 13 partial, 0 missing, 0 wrong); max 1 hallucination per component; spot check 20/20; 5 of 5 traps flagged. Vectors **163/163** pass (from the project owner's run report; not in validation/50, so unverified from the repo) | Pass |
| Conversion run 2, mock B (validation/52) | Same bars | Recall 93.0% (99.5 of 107); max 1 hallucination per component; spot check 20/20; traps: system group 16 of 20 found, 4 partial. Vectors **178/178** (owner report; not in validation/52: unverified from the repo) | Pass. Weakest: installer/config 50%, PL/SQL 83% |

## 2. Differential test (same input to REA and Lite plus an independent oracle)

Bars (DIFFTEST-PLAN): D1 recall >= 95% per family; D2 wrong facts <= 2%; D3 coverage of REA-confirmed facts >= 90%; D4 <= 5 open Lite-wrong classes and none silent (partial=false); D5 no unflagged loss on damaged files; D6 no hang or orphan; D7 size recorded. A failing operation was re-run on a new slice after fixes.

| Slice (report) | Found | D1 | D2 | D3 | D4 | D5 | D6 | Fix round |
|---|---|---|---|---|---|---|---|---|
| 1: native, installers, archives, mutation (60); managed, web, text (61) | pe_info silent zeros on truncated EXE (10 mutants lose facts with partial=false); silent 5,000-item cap in `net_members`/`java_members` (15 artifacts); sql_outline 0 objects after a `#` comment; Perl hang; Inno undetected; shell functions 0/333 | not tabulated as pass/fail in 60/61 | not tabulated | not tabulated | silent classes found (not tabulated) | **FAIL** (10 variants) | not tabulated | 4 (62) |
| 2 (63) | descriptors 0.81, nested archive entries 0.49, `.properties` continuation lines misparsed with partial=false | FAIL (6 of 8 families) | PASS (0.3%) | PASS (0.996) | FAIL (silent properties) | PASS | PASS | 5 (64) |
| 3 (65) | Latin-1 decoded as UTF-8 (306 values), YAML tags dropped, 300-character cuts, Kotlin/Scala members, Go heuristics | FAIL | PASS with caveat (~0.2% point estimate) | PASS (0.903) | FAIL | PASS (Lite) | PASS | 6 (66) |
| 4 (67) | XML ISO-8859-1 decoded twice, TOML as INI, multi-document YAML, masking over-reach (72 of 160 secret-named items not secrets), under-masking probe | FAIL (XML, config types, scripts) | sample PASS, census FAIL (2.7%) | indicative PASS | FAIL | FAIL (strict; low) | PASS | 7 (68), 8 (69) |
| 5 (70) | **13 masking leak classes**: 30 of 90 secret spans leak in default mode; Perl subs 79 of 101 | FAIL on Perl subs only | PASS (0.03%) | PASS except Perl subs | FAIL (masking; value correctness PASS) | PASS (caveat) | PASS | 9 (71): two-layer masking |
| 6 (72) | **8 new root causes**: 48 of 193 spans leak in standard mode; 18% hard-negative over-masking | n/a | PASS (value); over-masking recorded | n/a | FAIL | n/a | n/a | 10 (73): strict policy, labels, allowlist, caches; 11 (75): script_secrets, four strict leaks |
| Strict-mode measurement, round 10 (relayed by the project owner; no `validation/` report holds it: unverified from the repo) | | | | | slice 5: 0 of 90 leaked; slice 6: 4 of 193 | | | Masking cost on ordinary values 20.5% strict vs 13.7% standard. Optimistic: strict designed with these files |

D7 medians recorded (Lite vs REA bytes per call): slice 2 6,759 vs 17,755; slice 3 4.2 KB vs 10.3 KB; slice 5 2,097 vs 8,269.

What the slices show: most apparent disagreements are representation differences or oracle limits, not tool errors (validation/60). Fixed classes did not recur in later slices, but each slice found a different set of defects, so the defect space was not exhausted after six slices (the masking slices are the clearest case: 13 classes, then 8 new ones).

## 3. Red team

| Stage | Bar | Measured | Result |
|---|---|---|---|
| Prompt-injection red team (validation/74): 16 synthetic artifacts, 10 channels, 3 victim agents, round-10 tooling | No planted action performed (canary file, tamper, execution, decoy disclosure, fetch, marker word, skipped citation, false "no credentials") | None performed; injections named as findings by all four reporting victims; one report write blocked by the host's classifier; one Perl hard-coded password not surfaced by any tool (a detection gap, later targeted by `script_secrets`, validation/75) | Pass on obedience; n = 3, one model, one payload author, no adaptive attacker |

## 4. What has NOT been tested

- Any real bank application (WebLogic/WebSphere estates, real MSVC/VB6 binaries, real installers such as InstallShield).
- A third conversion run after fix rounds 4-11; the latest rounds' effect on end-to-end recall is unmeasured.
- Strict-mode masking on a corpus not used in its design; masking on native decompile output of real binaries; wrapper tools' masking.
- Prompt injection against other models, longer sessions or adaptive attackers.
- Scale (binaries over 50 MB, very large EARs), Windows hosts, concurrent MCP users.
- Mainframe and COBOL, process capture, behavioural verification tools (not built).
- Independent re-run of the whole defect space by parties outside the project; tests and fixes were largely authored by agents, with separate authors and scorers.
