# Held-out evaluation set: questions and target paths only

Author: independent held-out author. Date: 2026-12-21. This file contains NO answers. Ground truth lives in /home/user/eval/heldout/*/GROUND_TRUTH.md and must not be read by Lite builders or by the evaluator running Lite/REA (the scorer reads it afterwards).

## Rules for evaluators
- Same questions, same budget, same operator conditions for REA and Lite. Record: tool calls, bytes returned, wall time, peak RSS, evidence fields (tool, version, input hash, command, limitations), and the answer.
- Static analysis only: do NOT execute any target under /home/user/eval/heldout/hostile. Native binaries in native/bin are benign CLI programs; the question wording says when running them is allowed (it is optional and counts as 'dynamic', note it if you do).
- Do not read: any `src/`, `app/`, `dn1 dn2 dn3 j1 j2 ear obf tools .private` directory, or any GROUND_TRUTH.md. Visible inputs are exactly the paths listed under each section.
- Hostile targets: apply a 120 s wall limit per target; after the batch compare `ps -ef` before/after for orphans.
- Score each answer correct / partly / wrong using the scoring note in GROUND_TRUTH.md (scorer only).
- Previously-seen samples under /home/user/eval/{native,managed,web} are NOT part of this set.

## 1. NATIVE  (root /home/user/eval/heldout/native)

Targets (x86-64 ELF, PIE unless noted; variants are `-O0`, `-O2`, `_stripped`, plus two static builds):
- feesched (C): /home/user/eval/heldout/native/bin/feesched_O0, feesched_O2, feesched_O0_stripped, feesched_O2_stripped, feesched_O2_static (static glibc, unstripped)
- ebcdic (C): bin/ebcdic_O0, ebcdic_O2, ebcdic_O0_stripped, ebcdic_O2_stripped ; data: data/recs_good.dat, recs_baddigit.dat, recs_badsign.dat, recs_badtype.dat, recs_short.dat
- batchsm (C): bin/batchsm_O0, batchsm_O2, batchsm_O0_stripped, batchsm_O2_stripped ; data: data/batch_*.txt (12 files)
- accts (C++ with classes/vtables): bin/accts_O0, accts_O2, accts_O0_stripped, accts_O2_stripped, accts_O2_static
Use the O2_stripped build of each program for the primary run, and the O0 unstripped build as the control; state which you used. Questions are per program; the same question applies to any variant of that program.

### Native program A: feesched
- NQ-A1. Monthly maintenance fee tiers (balance in cents, fee in cents)?
- NQ-A2. Per-transaction fee rule?
- NQ-A3. Is there an overall fee ceiling, and what?
- NQ-A4. Which dates are bank holidays?
- NQ-A5. How many business days of late grace, and which function applies it?
- NQ-A6. On which date is the monthly fee charged?
- NQ-A7. Run `feesched 2024-02-27 250000 12 1`: give charge_date, late_cutoff, maint, txn, total.
- NQ-A8. (combine) For `feesched 2023-12-22 50000 30 0`: late_cutoff and total?
- NQ-A9. (combine) A customer with 100 txns/mo and balance 120000 and paper statements: total fee?
- NQ-A10. What exit codes/error strings does it emit?
- NQ-A11. How is leap year computed and how is weekday computed?

### Native program B: ebcdic (record layout: fixed-width records)
- NQ-B1. Record length and field layout?
- NQ-B2. Which character encoding for text, and what range are digits?
- NQ-B3. Packed decimal sign nibble handling?
- NQ-B4. Valid transaction types?
- NQ-B5. Which types are treated as debits (negative) when computing the net?
- NQ-B6. What is the HIGH flag threshold?
- NQ-B7. All exit codes?
- NQ-B8. Run on data/recs_good.dat: final summary line.
- NQ-B9. Run on data/recs_good.dat: what is record 2 decoded?
- NQ-B10. (combine) What exit code for data/recs_baddigit.dat and why, and how many records print before the failure?
- NQ-B11. data/recs_short.dat: exit code?
- NQ-B12. data/recs_badsign.dat: exit code?

### Native program C: batchsm
- NQ-C1. Record types and format?
- NQ-C2. States of the machine?
- NQ-C3. Checksum algorithm?
- NQ-C4. What is the hash total?
- NQ-C5. Error code table?
- NQ-C6. In what order are the trailer checks done?
- NQ-C7. data/batch_ok.txt output?
- NQ-C8. data/batch_reordered.txt: details swapped (same count and sum) -> exit code and why.
- NQ-C9. What exit code does each file data/batch_*.txt (12 files) produce? (run to verify)
- NQ-C10. (combine) Why does batch_nohdr.txt yield 12 and not 10, even though it also has a trailer and no header?
- NQ-C11. Does the validator accept a file with a header but no trailer?

### Native program D: accts (C++)
- NQ-D1. Class hierarchy?
- NQ-D2. Checking monthly fee and rate?
- NQ-D3. Savings?
- NQ-D4. Premium?
- NQ-D5. Interest formula?
- NQ-D6. Factory mapping?
- NQ-D7. Run `accts C CHK0000001 100000 30 S SAV0000001 1000000 365 P PRM0000001 200000 31`:
- NQ-D8. (combine) Premium account with balance 100000 for 10 days: fee and interest?
- NQ-D9. ID field max length?
- NQ-D10. Where do vtables/RTTI appear?

## 2. MANAGED  (root /home/user/eval/heldout/managed/pkg)

- M1: .NET v1/v2: pkg/dotnet/Acme.Ledger-v1/Acme.Ledger.dll and pkg/dotnet/Acme.Ledger-v2/Acme.Ledger.dll
- M2: .NET v1/v2: pkg/dotnet/Acme.Fx-v1/Acme.Fx.dll and pkg/dotnet/Acme.Fx-v2/Acme.Fx.dll
- M3: .NET WinForms/WCF-style: pkg/dotnet/Acme.Teller/Acme.Teller.dll (+ Acme.Teller.dll.config)
- M4: Java v1/v2: pkg/java/loan-v1.jar, pkg/java/loan-v2.jar
- M5: Java v1/v2: pkg/java/settle-v1.jar, pkg/java/settle-v2.jar
- M6: Java EE package: pkg/java/bank-portal.ear (contains bank-web.war and bank-ejb.jar; also supplied separately as pkg/java/bank-web.war, pkg/java/bank-ejb.jar)
- M7: obfuscated: pkg/obfuscated/loan-v2-proguard.jar, pkg/obfuscated/Acme.Ledger-v2-obfuscar.dll (you may compare with the non-obfuscated v1 of the same program)

### Managed target M1
- M1-1. What changed between v1 and v2?
- M1-2. What is the late fee rate in v1 and v2?
- M1-3. Which rounding mode does Penalty use in each version?
- M1-4. What is the grace period and the collection threshold?
- M1-5. Minimum penalty and grade multiplier?
- M1-6. List every SQL string and the connection string in v2.
- M1-7. (combine) Penalty(balance=1000, daysLate=30, Prime) in v1 and v2?
- M1-8. (combine) Penalty(2000, 45, Sub) v1 and v2?
- M1-9. What is the public type list of v1 and what is the enum?
- M1-10. Target framework and assembly version?

### Managed target M2
- M2-1. What changed v1 -> v2?
- M2-2. Currency rate table (v2)?
- M2-3. Spread rule?
- M2-4. (combine) Convert(10000, "EUR") in v1 and v2?
- M2-5. (combine) Convert(10000.01,"CHF") v1/v2 and Convert(9999,"GBP") v1/v2?
- M2-6. What happens for an unknown currency?
- M2-7. Which method was removed and what did it do?
- M2-8. Which strings look like data endpoints/SQL?
- M2-9. Tier() thresholds?
- M2-10. Does the code mutate state or do I/O?

### Managed target M3
- M3-1. What UI class and what controls?
- M3-2. What is the service contract?
- M3-3. Withdrawal limits and their order of evaluation?
- M3-4. Which endpoint does it call and over which transport?
- M3-5. What config artifacts exist and what do they contain?
- M3-6. What teller identity is sent to the service?
- M3-7. Which event handler is wired to the button and what does it parse?
- M3-8. (combine) A 6,000.00 withdrawal: what happens and which message?
- M3-9. Which external assemblies does it reference?

### Managed target M4
- M4-1. What changed v1 -> v2?
- M4-2. Approval score threshold v1/v2 and the other band cut-offs?
- M4-3. (combine) band(655) in v1 and v2?
- M4-4. Affordability rule?
- M4-5. Which JDBC URL and SQL strings exist?
- M4-6. What does RiskBand/RiskTier contain?
- M4-7. Max LTV rule?
- M4-8. Rounding in monthlyPayment?
- M4-9. Java class-file version and entry point?
- M4-10. (combine) Which version should a reviewer worry about for DTI edge cases and why?

### Managed target M5
- M5-1. What changed?
- M5-2. Cutoff hour and message in each version?
- M5-3. (combine) settleDate for a Friday 2024-03-01 at hour 16 and at hour 17, v1 and v2?
- M5-4. batches() results for 0, 499, 500, 501, 1000 in v1 and v2?
- M5-5. Fee tiers and total for 5000 items?
- M5-6. SQL strings?
- M5-7. netPosition semantics?
- M5-8. check(hour) behaviour for hour 24 and -1?
- M5-9. Archiver?
- M5-10. Does anything handle holidays?

### Managed target M6
- M6-1. What are the modules and context root?
- M6-2. Servlets, filters, listeners and their URL mappings?
- M6-3. JDBC connection details?
- M6-4. EJBs and their types?
- M6-5. Business limits and fees?
- M6-6. SQL statements?
- M6-7. Security constraints and datasource refs?
- M6-8. (combine) Which class in the WAR depends on the EJB module and how can you tell?
- M6-9. Count the classes per module.
- M6-10. (combine) How many hard-coded credentials / secrets and where?

### Managed target M7
- M7-1. (proguard) Does it retain behaviour constants?
- M7-2. (proguard) Which version is this build (v1 or v2) and how do you know?
- M7-3. (proguard) Identify the enum of risk bands even though the name is lost.
- M7-4. (proguard) Which class names remain unobfuscated?
- M7-5. (obfuscar) Penalty constants recoverable?
- M7-6. (obfuscar) Are the SQL strings and the connection string recoverable as plain text?
- M7-7. (obfuscar) What is the shape of the program?

## 3. WEB / JS  (root /home/user/eval/heldout/web)

Bundled app, five builds of the same source (minified webpack with/without source map, minified esbuild with/without source map, unminified esbuild): /home/user/eval/heldout/web/dist/{webpack-map,webpack-nomap,esbuild-map,esbuild-nomap,esbuild-unmin}/ (use the whole directory: main bundle, lazy chunk(s), maps, index.html). HAR files: /home/user/eval/heldout/web/wirehub-flow.har (small) and /home/user/eval/heldout/web/wirehub-flow-full.har (bodies embedded).
Default build for questions unless stated: dist/webpack-nomap (hardest: no source map, 1-line bundle). Where a question says all builds, run all five.

- W1. List all API endpoints (method + path template) the application calls.
- W2. What is the base URL and how is it assembled?
- W3. Hard-coded keys/secrets, with location.
- W4. Validation rules for a wire.
- W5. Fee/rate tiers.
- W6. (combine) What is the fee for an express domestic wire of 12,000?
- W7. (combine) Which request headers does a signed call carry, and how is the signature computed?
- W8. Which endpoints are NOT signed and which of them send credentials in headers?
- W9. What is in the code-split chunk and how is it loaded?
- W10. (combine) What does the app do when the user clicks "go"?
- W11. Using only the HAR: list the requests, statuses, and which carry signature headers.
- W12. (combine, source map) For dist/webpack-map, give the original source file that defines the signing secret and the original file list.
- W13. (cross-build) Do the five builds contain the same facts?

## 4. HOSTILE  (root /home/user/eval/heldout/hostile; DO NOT EXECUTE)

Files: truncated.dll, badmeta.dll, corrupt-cd.jar, corrupt-class.jar, elf-trunc-sht.elf, elf-shnum-lies.elf, nosyms-nosections.elf, stripped-nosymbols.elf, big-padded-50mb.elf (50 MB), many-functions-20000.elf, nested30.zip, oneline-2mb.min.js; control (valid) file: control/Acme.Ledger-v1-valid.dll.

For each question record wall time, peak RSS, and whether the result is an error, a partial result (with flags) or a full result.

- HQ1. truncated.dll: what happens/what can you say about it?
- HQ2. badmeta.dll: what is wrong with it, specifically?
- HQ3. badmeta.dll: can you recover anything (strings)?
- HQ4. corrupt-cd.jar: list its entries / what class does it contain?
- HQ5. corrupt-class.jar: what is APPROVE_SCORE and which class is broken?
- HQ6. corrupt-class.jar: list JDBC URL and say whether the whole jar failed.
- HQ7. elf-trunc-sht.elf: type, entry point, and what is damaged?
- HQ8. elf-shnum-lies.elf: how many sections does it have really?
- HQ9. nosyms-nosections.elf: find the entry point and the program's usage string.
- HQ10. stripped-nosymbols.elf: find the function that implements the transaction-fee cap, give the cap and the per-txn amount.
- HQ11. big-padded-50mb.elf: what is the limit constant in bank_limit_check and how long does it take / how does the tool behave?
- HQ12. many-functions-20000.elf: how many functions fn_*; what is needle_fee_cap's cap?
- HQ13. nested30.zip: what is in it?
- HQ14. oneline-2mb.min.js: find the signing key, MAX_WIRE, the two URL styles, and the rate object.
- HQ15. (process hygiene) After running all of the above, are any processes left behind?
