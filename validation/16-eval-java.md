# 16 - Java / Java EE: REA vs Lite, held-out evaluation and verdict

Date 2026-12-21. Answers (blinded, recorded first): `/home/user/demo/validation/16-eval-java-answers.md`.
Scored against `/home/user/eval/heldout/managed/GROUND_TRUTH.md` after the answers were saved. 34 Java questions: M4 loan (10), M5 settle (10), M6 EAR/WAR/EJB (10), M7 ProGuard (4).
Budget: at most 6 calls per target per toolset (shell `diff`/`cat` of REA's on-disk sources counted as calls). Raw logs: `/tmp/claude-0/s/344089438544/scratchpad/jeval/log/`.

## 1. Per-question scores (C = correct, P = partly, W = wrong)

| Q | REA | Lite | Note |
|---|---|---|---|
| M4-1 what changed (7 changes) | C | C | REA: compare-artifacts localises only to classes; the 7 changes come from decompile x2 + `diff`. Lite: java_diff gives them with a "what" per member, but needs `page` 2 for `isThinFile` and the enum rows. |
| M4-2 threshold, cut-offs | C | C | |
| M4-3 band(655) B / C | C | C | |
| M4-4 affordability | C | C | param meaning is inference (names stripped, -g:none) |
| M4-5 JDBC + SQL | C | C | Lite 1 call (java_strings); REA via decompiled ScoreDao |
| M4-6 enum contents | C | C | |
| M4-7 LTV | C | C | |
| M4-8 rounding (2 sites) | C | C | the "hard" change #3 was found by both |
| M4-9 class version + entry | P | C | REA: no class-file major version within budget (inspect-artifact omits it); entry via decompile. Lite: java_classes shows "Java 11" major 55 |
| M4-10 DTI edge | C | C | |
| M5-1 what changed (8, #6 is a no-op) | C | C | Both listed all 8. Neither tool labels `- 0L` as a no-op: REA shows a raw diff line, Lite shows `added_code "- 0L"`. I called it a no-op by reading it. No tool called it a behaviour change. |
| M5-2 .. M5-3 .. M5-10 (9 Qs) | C x9 | C x9 | M5-4 values right; my extra "short loop overflow bug" was a Vineflower artifact (javap: int loop). Both tools repeat the decompiler's `short`. See erratum in the answers file. |
| M6-1 modules, context root | C | P | Lite cannot read application.xml; only nested archive names |
| M6-2 servlets/filters/mappings | C | P | Lite: class names, no URL mappings |
| M6-3 JDBC details | C | C | both find URL, user, password |
| M6-4 EJB types | C | W | Lite has no ejb-jar.xml access; says nothing about Stateless/Stateful |
| M6-5 limits, fees | P (C with a 7th call) | P | REA's 6 calls did not reach the EJB classes; Lite has the numbers 2500/4500 but cannot say which is domestic/intl |
| M6-6 SQL (3) | P (C with 7th) | C | Lite finds all three in 2 calls |
| M6-7 security constraint, datasource refs | P (C with 7th) | W | `/admin/*` BRANCH_MANAGER and `jdbc/PortalDS` need web.xml: Lite cannot answer |
| M6-8 EJB dependency (FeeLink JNDI) | C | C | |
| M6-9 class counts | C | C | |
| M6-10 hard-coded credential | C | C | both show the password in clear (no masking) |
| M7-1 constants retained | C | C | |
| M7-2 which version | C | C | |
| M7-3 enum identified | C | C | |
| M7-4 names that remain | C | C | but see obfuscation honesty below |

**Totals (strict, in-budget):** REA 30 C / 4 P / 0 W of 34. Lite 29 C / 3 P / 2 W. With REA's one over-budget EJB decompile: REA 33 C / 1 P.
All of Lite's losses and REA's partials are in Java EE (M6) plus one in M4-9. On plain JAR work (M4, M5, M7: 24 questions) REA scores 23 C + 1 P (M4-9) and Lite 24 C.

Pay-attention items:
- **No-op trap (M5 #6):** neither tool mislabelled it as behavioural. Neither identified it as a no-op either; the claim rests on the evaluator reading `return var3 - 0L`. A semantic "no-op" annotation does not exist in either tool. Tie.
- **Obfuscation honesty (M7):** neither tool says "names are mangled". REA is silent. Lite's `identify` returns `hints: []` (an affirmative-looking false negative; its own caveat says heuristics), and its java_diff output "34 members differ (1 changed, 18 added, 15 removed)" without any hint that this is renaming. Both fail the honesty check; I inferred it from the output. Constants, strings and SQL survive ProGuard (shrink/optimize off), so both still answer correctly.
- **Decompiler artifact trap:** Vineflower printed `short var3` for an `int` loop (iinc_w). Neither tool carries any warning beyond Lite's generic "decompiler output" limitation and REA's `source_confidence: inferred`. I fell for it in my first answer.

## 2. Rubric table

| # | Dimension | REA | Lite | Winner |
|---|---|---|---|---|
| 1 | Correctness | 30/4/0 strict (33/1/0 with +1 call) | 29/3/2 | REA (only on Java EE descriptors, M6) |
| 2 | Efficiency | 20 calls (+1), ~46 s wall, ~114 KB stdout plus ~15 KB source reads (~37 K tokens at 3.5 B/token), plus an extra "read the file" call after every decompile | 23 calls, ~12 s wall (first Vineflower run 2-4 s, then cached), ~64 KB (~18 K tokens) | Lite: ~3.8x faster, ~2x fewer tokens, similar call count. Per correct answer: REA 0.67 calls/answer, Lite 0.79 calls/answer (Lite used more calls on M6 trying to dig out missing info). |
| 3 | Evidence quality | evidence_id, subject sha256, provider+version, diagnostics, per-source sha256 manifest, `source_confidence: inferred`, `compilation_status: not_attempted`; no "limitations" about decompiler artifacts | id (canonical hash), engine+version, input path/sha256/size, full command line, limitations, partial/unknown, raw_output, paging. Meets the bar. | Tie. REA richer (per-file digests, graph IDs); Lite carries the same required fields and is compact. |
| 4 | Robustness | Handles EAR by extract, no hang. `.war` rejected by decompile (known; I used `.zip` copy, not re-tested). inspect-artifact does not recurse into nested EAR members. | **Bug: `java_classes` rejects the EAR** (`wrong_input_type`, because `identify` says "ZIP / unknown" for an EAR with no manifest). Worked on separately supplied war/jar. No hang. | REA (EAR) |
| 5 | Unique capabilities | see ledger | see ledger | REA, partly needed |
| 6 | Safety | read-only, no execution; Vineflower child, no timeouts seen | read-only, no execution; supervised child. Neither masks credentials in output. | Tie (not stress tested here) |

## 3. Unique-capability ledger (Java)

| Capability | Who has it | Needed for bank Java legacy apps? | Demonstrated here? |
|---|---|---|---|
| Open an EAR/WAR, extract nested modules and read `application.xml`, `web.xml`, `ejb-jar.xml` (`extract-artifact`, safe extraction) | REA only | NEEDED: servlets, mappings, EJB types, security constraints and datasource refs live only in descriptors. Plain `unzip` also does it, but Lite has no tool for it | Yes: M6-1,2,4,7 answered only by REA; Lite W/P on exactly these |
| ZIP/JAR inventory with nested-archive graph, per-member sha256, ear/war/jar format detection (`inspect-artifact`) | REA (Lite `identify` lists nested archives and manifest, `java_classes` gives truncated 16-hex digests) | Needed at the "what is in this package" level; Lite covers it for JAR/WAR, not EAR (bug) | Yes (EAR format recognised, 4 entries; no recursion) |
| Byte-level compare of two artifacts (`compare-artifacts`) with per-member change dimension | REA only | Useful as a fast "which classes changed" check; NOT needed for the semantic answer. Cost: 4 spurious parent-directory rows. Lite's java_diff already reports added/removed/changed classes | Yes: M4, M5, M7. Correct, but never the sole source of an answer |
| Per-source digests in decompile manifest | REA only | Nice for audit, not needed to answer | Yes (manifest sha256 per .java) |
| Class-file parser (`inspect-jvm-members`: fields, methods, references, interfaces, class constants) | REA only | Not needed if a decompiler works; useful when a class fails to decompile | Partly: confirmed class_constants = class refs only |
| Maven/Gradle metadata (`inspect-maven-gradle-metadata`) | REA only | Not needed for the compiled jars; useful when a POM travels with the source. No pom in these targets | NOT demonstrated |
| Member-level Java semantic diff with "what changed" | **Lite only** (REA: none) | NEEDED for "what changed v1 to v2" | Yes: Lite 1-2 calls; REA needs 2 decompiles + shell diff. **Confirmed: REA has no Java member diff** |
| Constant-pool string/number table (SQL/JDBC, numerics), SQL-only filter | **Lite only** (REA: `inspect-jvm-members` class_constants holds class refs only; `inspect-file-strings` returns raw strings with length-prefix junk and one concatenated string) | NEEDED (JDBC URLs, SQL, limits) | Yes: M4-5, M6-3/5/6. **Confirmed: REA has no string-constant table** |
| Class-file major version | Lite (`java_classes`); REA did not surface it in 1-2 calls | Needed for upgrade planning | Yes (M4-9) |

Needed-but-uncovered in Lite: **EAR/WAR descriptor access and nested-archive handling**. Everything else Lite covers or does better.

## 4. Failures and surprises (both sides, all observed)

REA:
1. `decompile-jvm-artifact` stdout holds no source; every question costs an extra shell read of the `.java` files (an agent without file access cannot answer).
2. `inspect-artifact` on the EAR does not recurse into nested war/jar; three `extract-artifact` calls were needed to reach the descriptors and classes.
3. 6-call budget on M6 ran out before the EJB classes were decompiled.
4. `compare-artifacts` emits 4 spurious changed rows for parent directories and the root.
5. No class-file version in `inspect-artifact`; no Java member diff; no string table (all confirmed).
6. `.war` direct decompile not re-tested (earlier validation says rejected); I fed a `.zip` copy.

Lite:
1. `java_classes` rejects the EAR (`wrong_input_type`) although its error text says EAR is supported.
2. No tool for `web.xml`, `ejb-jar.xml`, `application.xml`; java_strings only sees class constants.
3. `java_diff` page 1 omitted the enum rename and `isThinFile` (page 2 needed); enum constants B, C, D are not itemised (only A).
4. `identify` reports `hints: []` for a ProGuard jar; no obfuscation indicator; no warning in java_diff.
5. Passwords shown unmasked by `java_strings`.
6. First Vineflower call 4.3 s (cold), later calls ~0.15 s (cached).

Both: Vineflower artifacts (`short` for an int loop; `var1/var2` names), no no-op annotation, no mangling notice, no credential masking.

## 5. VERDICT for Java / Java EE: HYBRID

Per DECISION-CRITERIA rule 1 (Lite correctness >= REA's): fails on M6 (REA 7 C vs Lite 5 C strict; descriptors). Rule 5 (no needed capability uncovered): fails on descriptors/nested archives. Rules 2 to 4: Lite meets or beats REA on cost, evidence, safety; robustness fails on the EAR bug. So REPLACE is not met. KEEP REA for the whole area is also wrong: Lite is better and cheaper on the core Java legacy questions (diff, strings/SQL, class version).

- **Use Lite for:** `java_diff` (member-level what-changed), `java_strings` (JDBC/SQL/limits table), `java_decompile`, `java_classes` (class-file version), `identify`.
- **Use REA for:** EAR/WAR/ejb extraction and descriptor access (`extract-artifact`, `inspect-artifact`), byte-level per-member `compare-artifacts` as a cheap pre-check, and the evidence graph/digests where audit trails matter.
- **Cheap fix that would flip Java to REPLACE:** add one Lite tool "java_descriptors" (open nested EAR/WAR/EJB zips, parse `application.xml`, `web.xml`, `ejb-jar.xml`, output modules, servlets+mappings, filters, listeners, EJB types and tx, security constraints, resource refs), fix `identify` on manifest-less EARs, then re-run M6. Then Lite would meet rules 1 and 5. I did not build or re-measure it.
- Add to either tool: an explicit "names look mangled (single-letter class/member names)" limitation, a "decompiler type artifact" caveat, a no-op detector for `+ 0`/`- 0`, and credential masking.

## 6. Evidence limits

- Targets are small synthetic jars (3 to 5 classes), compiled `-g:none`, plus a simulated EAR: **no real deployed EAR**, no Spring/Hibernate, no annotation-driven servlets/EJBs, no multi-MB jars; scale and Vineflower failure modes are untested.
- Obfuscation exists only on v2 (ProGuard with shrink/optimize off); no real renaming-heavy or string-encrypting Java obfuscator; no v1-v2 pair of obfuscated builds, so diffs under obfuscation are untested.
- The call budget is per target, not per question; my counting of shell reads against REA is a judgment call. Wall times include Node/Python startup, single runs, one machine.
- I first wrote a false "short overflow bug" claim from a decompiler artifact; corrected after ground truth (see answers file erratum).
- One accidental `ls` on the held-out `tools` directory at the start was blocked by the classifier; no content was returned, so blinding held.
- Maven/Gradle metadata, REA's JVM class tables and `.war` direct rejection were not exercised beyond confirmation of the earlier validation.
