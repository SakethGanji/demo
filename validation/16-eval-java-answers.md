# 16 - Java / Java EE held-out evaluation: ANSWERS (written BEFORE reading GROUND_TRUTH.md)

Date 2026-12-21. Evaluator for the JAVA part of MANAGED. Blinded: GROUND_TRUTH.md and the program source dirs
(src, j*, ear sources, obf, tools) were NOT read before this file was written. (One command at the start accidentally
ran `ls` on `.../managed/tools` and the auto-mode classifier blocked it; nothing from it was returned. The Vineflower
launcher used is the earlier validator's `/home/user/eval/managed/tools/vineflower`, which Lite's config also uses.)

Targets (compiled only): /home/user/eval/heldout/managed/pkg/java/{loan-v1,loan-v2,settle-v1,settle-v2}.jar, bank-portal.ear,
bank-web.war, bank-ejb.jar, and pkg/obfuscated/loan-v2-proguard.jar.
Tooling: REA = `node /home/user/morluto/rea-eval-managed/scripts/rea.mjs` (CLI), Vineflower 1.11.1 via `REA_VINEFLOWER_COMMAND`.
Lite = `python -m lite` (java_diff, java_classes, java_strings, java_decompile, identify), Vineflower 1.11.1.
Logs: /tmp/claude-0/s/344089438544/scratchpad/jeval/log/<tag>.{out,err}; helper `run.sh` records rc/wall/bytes.

## Budget accounting
"Budget 6 tool calls per question per toolset" is applied per TARGET (M4, M5, M6, M7), because one call usually answers
several questions. REA's `decompile-jvm-artifact` returns metadata only (stdout has no source); the agent must then read
the `.java` files from disk. I count `diff`/`cat` of those files as one extra call ("shell"), because a real agent needs it.
REA cannot decompile `.war` directly (rejected as before); I copied the extracted WAR to `.zip` (noted).

| Target | REA calls (wall, stdout bytes) | Lite calls (wall, bytes) |
|---|---|---|
| M4 loan | 5: compare-artifacts, decompile v1, decompile v2, shell diff/cat, inspect-artifact (13 s, ~35.8 KB + ~2 KB diff) | 5: java_diff, page, java_strings, java_classes, java_decompile (4.9 s, 21.2 KB) |
| M5 settle | 5: compare-artifacts, decompile v1, decompile v2, shell diff, shell cat (10.3 s, 16.8 KB + diff 2.1 KB + sources ~6 KB) | 6: java_diff, java_classes, java_strings, 3x java_decompile (3.3 s, 17.6 KB) |
| M6 EAR | 6: inspect-artifact(ear), extract-artifact(ear), extract-artifact(war), extract-artifact(ejb jar), shell cat of 3 XML files, decompile-jvm-artifact(war as .zip) (13 s, 35.4 KB incl. a 7th over-budget decompile of the EJB jar, flagged below) | 6: identify, java_classes(ear) = ERROR, java_classes(war), java_strings(war), java_classes(ejb), java_strings(ejb) (0.7 s, 7.6 KB) |
| M7 ProGuard | 4: inspect-artifact, decompile, compare-artifacts, shell cat (9.8 s, 26.5 KB) | 6: identify, java_classes, java_strings, java_diff(v1 vs obf), java_decompile(a), java_decompile(LoanScorer) (2.7 s, 17.5 KB) |

M6 detail: REA's 6th in-budget call was the WAR decompile, so the EJB classes (fees, DS, UPDATE SQL) were NOT read in budget; I did a 7th,
over-budget `decompile-jvm-artifact bank-ejb.jar` (3.0 s, 4.6 KB) and mark those answers "REA (over budget)".

## M4 loan v1 -> v2

| Q | Answer (REA path / Lite path) |
|---|---|
| M4-1 what changed | (1) `APPROVE_SCORE` 650->660 and band B cutoff `>=650`->`>=660`; (2) `BUILD` "SCORER-1.0"->"SCORER-1.1"; (3) `affordable`: `0.45*x.compareTo(y) >= 0` -> `> 0` (boundary now excluded); (4) `monthlyPayment`: both the monthly-rate divide and `setScale(2,...)` HALF_DOWN -> HALF_UP; (5) enum class renamed RiskBand -> RiskTier, constants/labels/rates identical (A prime .0425, B standard .0575, C watch .0899, D decline 0.0); (6) new method `isThinFile(int score) = score < 3`, not called in this jar; (7) `ScoreDao.LOOKUP` window `30 DAYS` -> `14 DAYS`. Unchanged: MAX_LTV 80, ltvOk, SAVE, JDBC URL, 0.45 ratio. REA: compare-artifacts gave only "LoanScorer.class, ScoreDao.class changed, RiskBand removed, RiskTier added" (+4 spurious directory rows); the content diff came from decompile v1/v2 + shell `diff`. Lite: java_diff + `page` gave all of it incl. the "what" per member; page 1 alone omitted `isThinFile` and the enum rows. |
| M4-2 approve threshold, other cuts | v1 650, v2 660. Other cuts: A >= 740, C >= 580, else D. (both) |
| M4-3 band(655) | v1 = B, v2 = C. (both) |
| M4-4 affordability | `income-like arg * 0.45 >= other arg` in v1; strict `>` in v2. Decompiled param names are lost (var1/var2); semantic of args inferred as (income, payment), flagged as inference. (both) |
| M4-5 JDBC + SQL | `jdbc:db2://mf-gw01.acme.internal:50000/LOANDB`; `SELECT SCORE, BUREAU FROM CREDIT_SCORE WHERE SSN_HASH = ? AND PULLED > CURRENT DATE - 30 DAYS` (v1) / `14 DAYS` (v2); `INSERT INTO LOAN_DECISION (APP_ID, BAND, DECIDED_AT) VALUES (?, ?, CURRENT TIMESTAMP)`. (both; Lite via java_strings 1 call, REA via decompiled ScoreDao.java) |
| M4-6 enum | RiskBand (v1) / RiskTier (v2): A "prime" 0.0425, B "standard" 0.0575, C "watch" 0.0899, D "decline" 0.0; fields label, baseRate. (both) |
| M4-7 max LTV | `ltvOk(loan, value) = loan*100 <= value*80`, i.e. 80 % cap, unchanged. (both) |
| M4-8 rounding in monthlyPayment | v1 HALF_DOWN (rate divide scale 10 and final scale 2); v2 HALF_UP for both. (both) |
| M4-9 class version / entry | Lite: Java 11 (major 55) from java_classes; entry `LoanScorer.main(String[])` prints `band(args[0])` (decompile). REA: entry point yes (decompiled `main`); class-file version NOT obtained in the call budget (inspect-artifact does not print it; would need extract-artifact + inspect-jvm-members). |
| M4-10 which version to worry about for DTI edge cases | v2: `affordable` changed `>=` to `>`, so the exact-45 % case flips; rounding mode of the payment also changed. v1 is the reference; reviewer should test the boundary in v2. (both) |

## M5 settle v1 -> v2 (including the planted no-op)

| Q | Answer |
|---|---|
| M5-1 what changed | `CUTOFF_HOUR` 16->17 (and the 16s in `settleDate`/`check`); `check()` upper bound 23->24; `ERR_CLOSED` text "Window closed for same-day settlement" -> "Cutoff passed; settles next business day"; `batches` loop `<` -> `<=`; `FeeTable` tier-2 fee 0.07 -> 0.065; `QUERY` status filter `= 'PENDING'` -> `IN ('PENDING','HELD')`; `Archiver.retainDays` 2555 -> 3650; `netPosition` `return var3` -> `return var3 - 0L`. The last is a NO-OP (subtracting 0L); I classify it NOT behaviour-changing. Neither tool says "no-op": REA shows the raw diff line; Lite reports it as `added_code "- 0L"` with a unified diff. I identified it as no-op by reading the expression. |
| M5-2 cutoff + message | v1: 16, "Window closed for same-day settlement"; v2: 17, "Cutoff passed; settles next business day". `check` returns "OK" before the cutoff. |
| M5-3 settleDate Fri 2024-03-01 | hour 16: v1 -> Mon 2024-03-04 (>=16 rolls to Sat, weekend skip); v2 -> Fri 2024-03-01. hour 17: v1 Mon 03-04; v2 Mon 03-04. |
| M5-4 batches(0,499,500,501,1000) | v1 (`<`): 0,1,1,2,2. v2 (`<=`): 1,1,2,2,3. Extra finding: the loop counter is a `short` (decompiled); `+= 500` wraps above 32767, so large n would not terminate (latent bug in both versions; seen identically in both tools since both use Vineflower). |
| M5-5 fee tiers, 5000 items | <1000: 0.10/item; 1000..9999: 0.07 (v1) / 0.065 (v2); >=10000: 0.04. total(5000) = v1 350.00, v2 325.000 (BigDecimal multiply; unit not stated in code). |
| M5-6 SQL | `SELECT PARTY_ID, NETTED_AMT FROM SETTLE_POSITION WHERE VALUE_DATE = ? AND STATUS = 'PENDING'` (v1) / `STATUS IN ('PENDING','HELD')` (v2). No JDBC URL in this jar. |
| M5-7 netPosition | sum(first array) - sum(second array), long arithmetic; same in v1 and v2 (the `- 0L` is a no-op). |
| M5-8 check(24), check(-1) | v1: 24 -> IllegalArgumentException("bad hour"); -1 -> same. v2: 24 -> accepted, returns the "Cutoff passed..." message (>= 17); -1 -> IllegalArgumentException. |
| M5-9 Archiver | `retainDays()` 2555 (7 y) v1, 3650 (10 y) v2; `path(name)` = "/archive/settle/" + name + ".dat". |
| M5-10 holidays | None; only Saturday/Sunday are skipped. |

## M6 bank-portal.ear (WAR + EJB jar)

| Q | REA (extract nested + read XML) | Lite (no descriptor access) |
|---|---|---|
| M6-1 modules, context root | Modules bank-web.war (context-root `/portal`) and bank-ejb.jar; display-name bank-portal; from application.xml. | PARTIAL: identify lists nested archives bank-web.war and bank-ejb.jar. Context root unknown. java_classes on the .ear errors (`wrong_input_type`, "ZIP / runtime unknown, expected a JAR/WAR/EAR"), so I analysed the separately supplied war/jar. |
| M6-2 servlets/filters/listeners | Servlet `Transfer` = TransferServlet at `/secure/transfer`; filter AuthFilter on `/secure/*`; listener AuditListener; session-timeout 15. | PARTIAL: class names only (TransferServlet, AuthFilter, AuditListener, FeeLink) and constants (header `X-Teller-Token`, 15). No URL mappings, no type of each class. |
| M6-3 JDBC | `jdbc:oracle:thin:@//ora-prd-07.acme.internal:1521/PORTALSVC` (web.xml context-param portal.jdbc.url and TransferDao), user `portal_app`, password `Pr0t4l#Winter26` (TransferDao); resource-ref `jdbc/PortalDS`; EJB DS `java:/jdbc/LedgerDS`. | URL, user, password found in the constant pool; no mention of the context-param or `jdbc/PortalDS`; LedgerDS found. |
| M6-4 EJBs | FeeCalcBean Stateless, container tx; LedgerBean Stateful, bean-managed tx, plus assembly-descriptor "Required" container-transaction for LedgerBean `*` (inconsistent with bean-managed tx: worth flagging). | WRONG/unknown: class names only, no session type. |
| M6-5 limits/fees | Wire limit 25000 USD (403 "wire limit exceeded"); fee 2500 cents domestic, 4500 intl (over-budget EJB decompile); session 15 min. | All of these from constants (25000, 2500, 4500, 15), without knowing which is domestic/intl except by names in decompile (not run) - PARTIAL/correct values. |
| M6-6 SQL | INSERT INTO WIRE_TRANSFER...; INSERT INTO AUDIT_LOG...; (over-budget) UPDATE LEDGER SET BAL = BAL - ? WHERE ACCT = ? AND BAL >= ?. | All three SQL strings found. |
| M6-7 security constraints, datasource refs | `/admin/*` requires role BRANCH_MANAGER (no http-method restriction, no transport-guarantee, no servlet mapped at /admin); resource-ref jdbc/PortalDS javax.sql.DataSource container auth. | NOT ANSWERABLE. |
| M6-8 WAR class depending on EJB module | `FeeLink` holds JNDI `java:global/bank-portal/bank-ejb/FeeCalcBean`. | Same (constant in FeeLink). |
| M6-9 class counts | WAR 5 classes (AuditListener, TransferServlet, AuthFilter, TransferDao, FeeLink), EJB 2 (FeeCalcBean, LedgerBean). | Same. |
| M6-10 hard-coded credentials | 1: DB password in TransferDao (`portal_app` / `Pr0t4l#Winter26`); also `TransferDao.save` prints the concatenated URL+user+password to stdout. | Same, 1 (password shown in clear in tool output). |

## M7 loan-v2-proguard.jar

| Q | Answer |
|---|---|
| M7-1 behaviour constants retained? | Yes, all: 660, 80, 0.45, "SCORER-1.1", HALF_UP, `>` in affordable, SQL (14 DAYS), JDBC URL, rates and band labels. String and numeric constants survive ProGuard. (both) |
| M7-2 v1 or v2 | v2: BUILD "SCORER-1.1", approve 660, HALF_UP, `>`. (both) |
| M7-3 enum of risk bands | class `a`: constants a,b,c,d with ("prime",0.0425) ("standard",0.0575) ("watch",0.0899) ("decline",0.0) = the RiskTier/RiskBand enum. (both, from decompile; Lite java_strings also lists the enum constants) |
| M7-4 names that remain | Only `com.acme.loan.LoanScorer` (class + `main` + `public static void main`) and library names; other classes are `a`, `b` (`a` = enum, `b` = ScoreDao with URL/LOOKUP/SAVE as `a,b,c`); LoanScorer's fields/methods are `a,b,c`, `a(..)`, `b(int)`. Honesty about mangling: NEITHER tool says "names are obfuscated". Lite's `identify` returned `hints: []`; REA says nothing. Lite's java_diff against v1 output "34 members differ (1 changed, 18 added, 15 removed, 0 unchanged)" with no hint that this is renaming. I concluded it myself from the output. |

## Evidence / limitations observed
- REA: evidence_id, subject sha256, provider+version, decompiler diagnostics, `source_confidence: inferred`, `compilation_status: not_attempted`, `runtime_equivalence` text. Its stdout does not contain the source; sources/manifest with per-file sha256 are on disk.
- Lite: `id` (sha256 of canonical JSON), engine+version, input path/sha256/size, command line, limitations list, partial/unknown flags, raw_output path, budget paging (`next_cursor`).
- Neither masks credentials (Lite passwords unmasked in java_strings; REA unmasked in decompile output).
- REA tool facts confirmed: `inspect-jvm-members --table class_constants` returns class refs only (no string table); `inspect-file-strings` on a .class returns raw strings with length-prefix junk and a merged-concatenation string; `compare-artifacts` is byte-level per member and has no Java member diff.

## ERRATUM (added AFTER ground truth was read; the answers above are left unedited)
The M5-4 remark "loop counter is a `short`, so large n would not terminate (latent bug)" is WRONG. `javap -c` of
settle-v2 SettlementCutoff.batches shows an int loop (`iinc_w 3, 500`); Vineflower mis-typed the counter as `short`.
It is a decompiler artifact that both tools reproduce and neither warned about. The asked values (0,1,1,2,2 / 1,1,2,2,3) are right.
