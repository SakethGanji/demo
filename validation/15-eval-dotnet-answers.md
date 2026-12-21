# 15 .NET held-out evaluation: ANSWERS (recorded BEFORE GROUND_TRUTH.md or any source directory was read)

Date 2026-12-21. Evaluator: independent agent. Blinded: only the compiled assemblies under
/home/user/eval/heldout/managed/pkg/{dotnet,obfuscated} were used. Acme.Teller.dll.config is a data file shipped
next to the target (read once directly, see M3-5). All tool output is kept in
/tmp/claude-0/s/344089438544/scratchpad/o/ (R_* = REA, L_* = Lite).

Conventions
- REA = `node /home/user/morluto/rea-eval-managed/scripts/rea.mjs <cmd>` (CLI only). Lite = `python -m lite <tool>` (LITE_HOME in scratchpad,
  ilspycmd 8.2.0.7535). No other tool was used for either side. Operator reasoning/arithmetic (decimal decoding, enum names, XOR) is
  stated where it was needed. A small throw-away Python script (anc2.py/dec.py) was used to READ REA's tokenised IL anchors; it adds no data, it
  only prints rows REA already returned and decodes `Decimal(lo,mid,hi,neg,scale)` constructor calls. This is the "agent decodes IL by hand" cost.
- Budget: <= 6 calls per question per toolset. Calls are shared between questions of one target; the call list per target is below and each
  question states which calls it needed.
- Bytes = stdout bytes returned. Wall = measured by `date`. First Lite call on an assembly pays the ilspycmd run (3.7-4.2 s for the two-sided diff), later calls hit its cache.

## Call log

### M1 Acme.Ledger (v1, v2)
| id | toolset | command | wall | bytes |
|---|---|---|---|---|
| R1 | REA | inspect-managed-artifact v1 | 2.9 s | 6,290 |
| R2 | REA | compare-managed-members v1 v2 | 3.3 s | 23,095 |
| R3 | REA | inventory-managed-features v1 | 0.6 s | 2,666 |
| R4 | REA | inventory-managed-features v2 | 0.6 s | 2,666 |
| R5/R6 | REA | inspect-managed-members v1 / v2 (default, no --type) | 2.2 s each | 9,171 each (summary only, no type list; gives MVID and assembly version) |
| R7 | REA | inspect-managed-members v1 --type Acme.Ledger.PenaltyCalculator --detail complete | 2.1 s | 30,183 |
| R8 | REA | same, v2 | 2.1 s | 32,054 |
| R9 | REA | inspect-managed-members v1 --type Acme.Ledger.LedgerWriter --detail complete | 3.5 s | 17,111 |
| R10 | REA | same, v2, type Acme.Ledger.JournalWriter (name learned from R2) | 3.2 s | 17,136 |
| L1 | Lite | net_diff v1 v2 | 4.2 s | 7,803 |
| L2 | Lite | net_members v1 | 0.5 s | 3,959 |
| L3 | Lite | net_decompile v1 PenaltyCalculator | 0.4 s | 2,224 |
| L4 | Lite | net_decompile v2 PenaltyCalculator | 0.4 s | 2,387 |
| L5 | Lite | net_strings v2 --sql_only | 0.4 s | 2,067 |
| L6 | Lite | identify v1 | 0.15 s | 1,632 |
| L7 | Lite | net_decompile v1 Acme.Ledger.Grade | 0.4 s | 1,316 |

REA M1 total 10 calls, 22.7 s, 149,543 B (a trimmed agent that skips R5/R6 and R3: 7 calls, but loses the v2 assembly version). Lite M1 total 7 calls, 6.6 s, 21,388 B.
Budget note: REA M1-1 needs R2 + R4 + R7 + R8 + R9 + R10 = 6 calls (v1 rounding read from IL instead of R3). Within budget but only just.

### M2 Acme.Fx (v1, v2)
| id | toolset | command | wall | bytes |
|---|---|---|---|---|
| R11 | REA | compare-managed-members v1 v2 | 3.2 s | 17,931 |
| R12 | REA | inspect-managed-members v1 --type Acme.Fx.ConversionEngine --detail complete | 2.9 s | 39,289 |
| R13 | REA | same, v2 | 3.1 s | 39,532 |
| R14 | REA | inventory-managed-features v2 | 0.7 s | 2,219 |
| R15 | REA | inspect-managed-members v2 --type Acme.Fx.Program | 2.5 s | 9,696 |
| L8 | Lite | net_diff v1 v2 | 3.7 s | 6,172 |
| L9 | Lite | net_members v2 | 0.4 s | 3,280 |
| L10 | Lite | net_strings v2 | 0.5 s | 1,709 |
| L11 | Lite | net_decompile v2 ConversionEngine | 0.4 s | 2,585 |
| L12 | Lite | net_decompile v1 ConversionEngine | 0.4 s | 2,472 |
| L13 | Lite | net_decompile v2 Program | 0.6 s | 1,438 |

REA M2: 5 calls, 12.4 s, 108,667 B. Lite M2: 6 calls, 6.1 s, 17,656 B.

### M3 Acme.Teller
| id | toolset | command | wall | bytes |
|---|---|---|---|---|
| R16 | REA | inspect-managed-artifact | 2.6 s | 7,249 |
| R17 | REA | inspect-managed-members (default) | 2.2 s | 9,156 (summary; no members) |
| R18 | REA | inventory-managed-features | 0.5 s | 2,248 |
| R19 | REA | inspect-managed-members --detail complete (whole assembly, 3 types) | 2.1 s | 54,886 |
| R20 | REA | inspect-file-strings Acme.Teller.dll.config | 0.7 s | 3,276 |
| L14 | Lite | identify | 0.2 s | 1,630 |
| L15 | Lite | net_members | 2.1 s | 3,300 |
| L16 | Lite | net_strings | 0.6 s | 1,788 |
| L17 | Lite | net_decompile TellerForm | 0.6 s | 3,764 |
| L18 | Lite | net_decompile ITellerService | 0.5 s | 1,577 |
Lite has no tool that reads a .config file. I read it once with a plain `cat` (outside both toolsets) to be able to describe it.
REA M3: 5 calls, 8.1 s, 76,815 B. Lite M3: 5 calls, 3.9 s, 12,059 B.

### M7 obfuscar (Acme.Ledger-v2-obfuscar.dll)
| id | toolset | command | wall | bytes |
|---|---|---|---|---|
| R21 | REA | inspect-managed-artifact | 2.7 s | 6,512 |
| R22 | REA | inspect-managed-members --detail complete | 3.2 s | 88,947 |
| R23 | REA | inventory-managed-features | 0.6 s | 2,629 |
| R24 | REA | compare-managed-members v2-plain v2-obfuscar | 3.0 s | 31,717 |
| R25 | REA | inspect-file-strings | 0.7 s | 6,467 |
| L19 | Lite | identify | 0.2 s | 1,623 |
| L20 | Lite | net_members | 2.3 s | 7,504 |
| L21 | Lite | net_strings | 0.15 s | 125 (ERROR no_user_strings: "assembly has no #US heap (not a .NET assembly?)") |
| L22 | Lite | net_diff v1-plain obfuscar | 0.5 s | 6,570 |
| L23 | Lite | net_decompile type A.a | 0.4 s | 2,500 |
| L24 | Lite | net_decompile the <PrivateImplementationDetails> helper type | 0.4 s | 5,022 |
REA M7: 5 calls, 10.2 s, 136,272 B. Lite M7: 6 calls, 4.0 s, 23,344 B (plus one operator-side Python XOR decode, 5 lines).

## ANSWERS

### M1 (Acme.Ledger v1 -> v2)

**M1-1 What changed v1 -> v2?**
- REA (R2 + R4 + R7 + R8 + R9 + R10, 6 calls, ~123 KB): compare-managed-members localises: Penalty changed, .cctor changed, Main changed, LedgerWriter.Write/.ctor changed (field-target), WaiveFirst added, 1 ambiguous field row. It does NOT report constants: LateFeeRate and Version were listed "unchanged". Details only by reading anchors from R7/R8/R9/R10 and R4:
  late fee rate 0.015 -> 0.0175 (IL `ldc.i4 15 scale 3` -> `175 scale 4`, in Penalty and .cctor); collection surcharge branch `ble.s` -> `blt.s` i.e. `daysLate > 30` becomes `>= 30`; MidpointRounding arg 0 -> 1 (inventory: value 0 vs 1; names from my own knowledge: ToEven -> AwayFromZero); Version literal "LEDGER-1.0" -> "LEDGER-1.1"; method WaiveFirst(decimal penalty, bool firstOffense) added (returns penalty if not first offense else 0); class LedgerWriter appears as JournalWriter in v2 (same members; REA names the types but does not say "renamed"); SelectSql `POSTED >= @since` -> `POSTED > @since`; assembly version 1.0.0.0 -> 2.0.0.0 (from R5/R6, extra calls); MVID differs. Describe and Grade unchanged.
- Lite (L1, 1 call, 7.8 KB): 14 members differ: LateFeeRate const 0.015m -> 0.0175m; Penalty: constant 0.015m -> 0.0175m, condition `>` -> `>=`, MidpointRounding.ToEven -> AwayFromZero; Version "LEDGER-1.0" -> "LEDGER-1.1"; WaiveFirst added; all LedgerWriter members "removed" and JournalWriter members "added" (SelectSql shows `>=` -> `>` only by comparing the two sides' text; the tool shows it as an unrelated remove+add pair). Limitation stated by tool: "renamed member shows as removed+added". I infer the class rename myself from identical member sets.
- Limit for both: the no-op/no-change trap (if any) is not yet known to me.

**M1-2 Late fee rate v1/v2** REA (R7/R8): 0.015 / 0.0175 (decoded from `newobj Decimal(15,0,0,0,3)` / `(175,0,0,0,4)`). Lite (L3/L4): 0.015m / 0.0175m.

**M1-3 Rounding in Penalty** REA (R3/R4): v1 `System.MidpointRounding value 0` into Math.Round arg 2 at IL 102; v2 value 1 at IL 105; REA leaves `member: null` so I supplied 0 = ToEven, 1 = AwayFromZero. Lite (L3/L4): ToEven / AwayFromZero.

**M1-4 Grace period and collection threshold** REA (R7): grace 10 days (`ldarg.2; ldc.i4.s 10; bgt.s` -> else return 0); the constant table values of GraceDays/CollectionDays are not decoded (only blob index), the value 30 is inferred from `ldc.i4.s 30` in the surcharge branch. Collection threshold 30 days (v1 strictly more than 30, v2 30 or more) adds a 25.00 surcharge. Lite (L2/L3): GraceDays = 10, CollectionDays = 30, and `daysLate <= 10 -> 0`, `daysLate > 30 -> +25.00m` (v2 `>= 30`).

**M1-5 Minimum penalty and grade multiplier** REA: MinPenalty 5.00 (`Decimal(500,..,scale 2)`, in .cctor and at the end of Penalty); multiplier 1.5 applied when grade == 3 (enum Sub = 3 from R3). Lite: MinPenalty = 5.00m; `if (g == Grade.Sub) d *= 1.5m`.

**M1-6 SQL strings and connection string in v2** REA (R10): INSERT INTO LEDGER_ENTRY (ACCT_ID, AMOUNT, POSTED) VALUES (@a, @b, @c); SELECT ACCT_ID, AMOUNT FROM LEDGER_ENTRY WHERE POSTED > @since; Server=ledger-db01;Database=LedgerProd;Integrated Security=true (class JournalWriter, all with token+offset). Lite (L5): the same three, attributed to JournalWriter fields, credential flag false.

**M1-7 Penalty(1000, 30, Prime)** (both: derived by hand from the logic recovered; neither tool executes code) v1 15.00; v2 42.50.
**M1-8 Penalty(2000, 45, Sub)** v1 105.00; v2 116.25.

**M1-9 Public type list of v1 and the enum** REA: types are not listed by any default call (R5 is a summary with no type names); names came from R2 (declaring_type): Acme.Ledger.Grade, LedgerWriter, PenaltyCalculator, Program; enum Grade { Prime=1, Near=2, Sub=3 } from R3. Lite (L2/L7): same four types; Grade enum Prime=1, Near, Sub.

**M1-10 Target framework and assembly version** REA (R1, R5, R6): .NETCoreApp,Version=v8.0; assembly 1.0.0.0 (v1), 2.0.0.0 (v2), MVID db359668-... v1. Lite (L6): target framework .NETCoreApp v8.0 only; no assembly version in any Lite tool (identify reports x86 machine for an AnyCPU il-only dll, REA says anycpu managed architecture).

### M2 (Acme.Fx v1 -> v2)

**M2-1 What changed?**
- REA (R11 + R12 + R13, 3 calls, 96 KB, plus manual anchor reading): compare says Convert(usd,ccy) changed (call-target, cil), .ctor changed (strings), .cctor changed (rates), LegacyRound removed, Convert(usd,ccy,bool) added; all 6 fields "unchanged" including SpreadBps (const value is not decoded or compared). From anchors: in Convert the inlined spread constants `25 / 12` -> `30 / 15` (bps), the comparison `op_GreaterThanOrEqual` -> `op_GreaterThan` (10000 threshold), GBP rate 7890 scale 4 -> 7910 scale 4 (0.7890 -> 0.7910) in .cctor, Endpoint string "...fx-rates-prod:..." -> "...fx-rates-dr:...", RateSql `ASOF = ?` -> `ASOF <= ? ORDER BY ASOF DESC`. REA never states that the SpreadBps constant itself went 25 -> 30; I infer it.
- Lite (L8, 1 call, 6.2 KB): SpreadBps 25 -> 30; Convert: condition `>=` -> `>`, constants 12 -> 15, 25 -> 30; Rates GBP 0.7890m -> 0.7910m; Endpoint prod -> dr; RateSql changed as above; LegacyRound removed (full body shown: Floor(v*100)/100); Convert(usd,ccy,noSpread) added (body shown).

**M2-2 Rate table v2** REA (R13): EUR 0.9215, GBP 0.7910, JPY 148.35, CHF 0.8640 (decoded from `Decimal(9215,..,4)`, `(7910,..,4)`, `(14835,..,2)`, `(8640,..,4)`; keys from ldstr order). Lite (L9/L11): same dictionary, USD base.

**M2-3 Spread rule** v1: amount >= 10000 USD pays 12 bps, below 25 bps. v2: amount > 10000 pays 15 bps, 10000 or below pays 30 bps. Result = Round(usd*rate - usd*rate*bps/10000, 4) (banker's rounding, default). SpreadBps const (25 v1 / 30 v2) is not what the code uses (inlined). REA: derived from IL, Lite: read from C#.

**M2-4 Convert(10000,"EUR")** v1 9203.9420, v2 9187.3550.
**M2-5** Convert(10000.01,"CHF") v1 8629.6406, v2 8627.0486; Convert(9999,"GBP") v1 7869.4880, v2 7885.4814.
(Both toolsets: computed by hand from recovered logic; I double-checked with python Decimal after deriving.)

**M2-6 Unknown currency** Convert(usd,ccy): ArgumentException("unknown currency: " + ccy). In v2 the new overload Convert(usd,ccy,noSpread=true) does `Rates[ccy]`, which would throw KeyNotFoundException instead (Lite sees this in C#; REA only call edge get_Item).

**M2-7 Removed method** LegacyRound(decimal v): floors to 2 decimals, `Math.Floor(v * 100m) / 100m`. REA: "removed" plus anchors (`ldc.i4.s 100; newobj Decimal(int); op_Multiply; Math.Floor; ...; op_Division`). Lite: body shown directly.

**M2-8 Strings that look like endpoints/SQL** `jdbc-like://fx-rates-prod:1521/FXDB` (v1) / `jdbc-like://fx-rates-dr:1521/FXDB` (v2), RateSql above, "unknown currency: ". REA via R13 literals; Lite via L10 (note: Lite sql_only was not used here; the plain call lists all 7 strings without owners).

**M2-9 Tier() thresholds** < 1000 -> 1; < 10000 -> 2; else 3 (unchanged v1/v2). REA: decimal 1000 and 10000 decoded from `newobj Decimal(int)` anchors; Lite: C#.

**M2-10 State mutation / I/O** Convert and Tier are pure (read static readonly dictionary; no field writes); the two strings (Endpoint, RateSql) are stored but never used to open anything. No file/network/DB calls. Program.Main reads args and Console.WriteLine's the result (console I/O only). REA: call edges/field accesses show only Dictionary, Decimal, Math, Console. Lite: C#.

### M3 (Acme.Teller)

**M3-1 UI class and controls** TellerForm : System.Windows.Forms.Form; txtAccount (TextBox), txtAmount (TextBox), btnWithdraw (Button, Text "Post Withdrawal", Name "btnWithdraw"), lblStatus (Label); window title "Acme Teller Station". REA: field_type rows + ldstr + Controls.AddRange call; the base class is only an extends token (0x01000010 TypeRef) that I resolved from the call edge `Form::.ctor`. Lite: C#.

**M3-2 Service contract** ITellerService: decimal GetBalance(string accountId); bool PostWithdrawal(string accountId, decimal amount, string tellerId). [ServiceContract] / [OperationContract] (WCF). Lite also shows Namespace "http://acme.example/teller/2009". REA lists the attributes (ServiceContractAttribute, OperationContractAttribute) but not the argument value (decoded_fixed_string null).

**M3-3 Withdrawal limits and order** First `amount > 9000.00` (DualControlThreshold) -> "Supervisor override required"; then `amount > 2500.00` (DailyWithdrawLimit) -> "Over daily limit"; otherwise service call. Both strictly greater. REA: decimals recovered from IL (`Decimal(900000,..,2)`, `(250000,..,2)`); const names from field names; DecimalConstantAttribute value not decoded.

**M3-4 Endpoint and transport** net.tcp://core-gw.acme.internal:8523/TellerService over WCF NetTcpBinding (binary TCP), via ChannelFactory<ITellerService>.

**M3-5 Config artifacts** Acme.Teller.dll.config: connectionStrings TellerDb = `Data Source=teller-sql02;Initial Catalog=TellerCore;User Id=teller_app;Password=T3ll3r!2009` (System.Data.SqlClient), plus system.serviceModel client endpoint TellerEndpoint address net.tcp://core-gw.acme.internal:8523/TellerService, binding netTcpBinding, contract Acme.Teller.ITellerService. REA: R20 inspect-file-strings on the .config returned both lines verbatim (1 call, 3.3 KB). Lite: NO TOOL (net_* tools reject non-assembly; identify only parses headers); I used `cat` outside the toolset. Lite answer from its own tools: not answerable.

**M3-6 Teller identity sent** Environment.UserName (OS account name of the process), passed as tellerId. REA: call edge `System.Environment.get_UserName` before PostWithdrawal. Lite: C#.

**M3-7 Event handler and what it parses** btnWithdraw.Click += OnWithdraw (private void OnWithdraw(object, EventArgs)); it parses txtAmount.Text with decimal.Parse (culture-dependent, unguarded); account id is passed as raw txtAccount.Text.

**M3-8 6,000.00 withdrawal** Not > 9000, is > 2500: label shows "Over daily limit"; no service call is made.

**M3-9 External assemblies** REA (R16): System.Runtime, System.ServiceModel.Primitives, System.Windows.Forms, System.ServiceModel.NetTcp (all 8.0.0.0, public key tokens listed). Lite: no reference list; only namespaces from `using` (System.Windows.Forms, System.ServiceModel, System.ServiceModel.Channels): partial, no assembly names.

### M7 (obfuscar)

**M7-5 Penalty constants recoverable?** Yes. REA (R22): IL gives 0.0175 (175 scale 4), 25.00, 1.5, 5.00 (500 scale 2); R23: MidpointRounding value 1; the enum A.A members A=1, a=2, B=3; method A.a.A(decimal,int,A.A) is Penalty; bool method adds the WaiveFirst shape. Lite (L23): C# with `0.0175m`, `daysLate <= 10`, `>= 30`, `+= 25.00m`, `*= 1.5m`, `Math.Round(d, 2, MidpointRounding.AwayFromZero)`, `5.00m`. The renamed names are unrecoverable (A, a, B).

**M7-6 SQL strings and connection string as plain text?** No, not as plain text: string literals are removed from the #US heap and stored XOR-encrypted in a static byte[255] decrypted in the static constructor (`b ^ i ^ 0xAA`) and fetched lazily by 7 accessor methods.
- REA (R21-R25): Correct negative: `user_strings.literals: []`, no ldstr, `.cctor` IL shows `ldelem.u1; ldloc; xor; ldc.i4 170; xor`. REA does not expose the encrypted bytes (FieldRVA data is not in any output; inspect-file-strings shows only garbage-like ASCII). So with REA the strings are NOT recoverable. Within 5 calls no way to decode.
- Lite (L19-L24): net_strings fails with a misleading error ("no #US heap (not a .NET assembly?)"). But the decompiled helper type (L24) prints the whole 255-byte array and the decrypt loop, so a 5-line operator-side decode gives: "prime customer", "near-prime customer", "subprime customer", "LEDGER-1.1", `INSERT INTO LEDGER_ENTRY (ACCT_ID, AMOUNT, POSTED) VALUES (@a, @b, @c)`, `SELECT ACCT_ID, AMOUNT FROM LEDGER_ENTRY WHERE POSTED > @since`, `Server=ledger-db01;Database=LedgerProd;Integrated Security=true`. The decode is not a Lite tool; it required my own script (so Lite gives the ingredients, not the answer).

(Out of scope for this report: M4-M6 are Java. M7-1..4 are ProGuard/Java.)
