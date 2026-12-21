# 15 .NET evaluation: REA vs Lite on held-out managed targets

Date 2026-12-21. Evaluator: independent agent, blinded protocol. Answers were written to
`/home/user/demo/validation/15-eval-dotnet-answers.md` (call logs, every answer, evidence, limits) BEFORE
`GROUND_TRUTH.md` or any source directory was opened. Scores below were assigned afterwards against GROUND_TRUTH.md.
Scope: the .NET questions only: M1 Acme.Ledger v1/v2 (10 q), M2 Acme.Fx v1/v2 (10 q), M3 Acme.Teller (9 q), M7 obfuscar items M7-5/M7-6 (2 q) = 31 questions per toolset.
Raw outputs: `/tmp/claude-0/s/344089438544/scratchpad/o/` (R_* REA, L_* Lite).

## 1. Totals (headline)

| Metric | REA | Lite |
|---|---|---|
| Correct / partly / wrong (of 31) | **28 / 3 / 0** | **27 / 3 / 1** |
| Tool calls used (all questions) | 25 (3 of them near-useless: 2 default summaries, 1 optional) | 24 |
| Bytes returned | 471,000 (about 157k tokens at REA's 3 B/token) | 74,400 (about 25k tokens) |
| Wall time (tool time only) | 53 s | 21 s (first-touch ilspycmd 3.7-4.2 s per diff, then cached) |
| Bytes per correct answer | about 16.8 KB | about 2.8 KB (6x less) |
| Seconds per correct answer | 1.9 | 0.8 |
| Budget (<=6 calls/question) | respected; M1-1 needed exactly 6 | respected |
| Target executed | never | never |

All planted changes found by both: Ledger 7/7, Fx 6/6, no false positives claimed by either. There is NO no-op trap in the .NET set (the "t -= 0" trap is Java M5), so the false-positive trap was not exercised here.

## 2. Per-question scores

C = correct, P = partly, W = wrong. "calls" = calls needed for that question (shared calls counted for each question).

| Q | REA | calls / bytes | Lite | calls / bytes | Notes |
|---|---|---|---|---|---|
| M1-1 diff (7 changes) | C | 6 / ~123 KB | C | 1 / 7.8 KB | REA compare says WHERE only (Penalty, .cctor, Main, Write/.ctor changed, WaiveFirst added) and reports LateFeeRate, Version as unchanged; values came from hand-decoding anchors of 4 dumps. Lite lists every changed value (constants, `>`->`>=`, ToEven->AwayFromZero, strings). Rename shown by Lite as removed+added (tool states it; I inferred rename), by REA as same-member class under new name |
| M1-2 late fee rate | C | 2 / 62 KB | C | 2 / 4.6 KB | REA: `Decimal(175,0,0,0,4)` decoded by me |
| M1-3 rounding | C | 2 / 5 KB | C | 2 / 4.6 KB | REA gives enum value 0/1; the name needs outside knowledge |
| M1-4 grace / collection | C | 1 / 30 KB | C | 1 / 2.2 KB | REA constant tables not decoded (blob index only); values taken from IL |
| M1-5 min penalty / multiplier | C | 1 / 30 KB | C | 1 / 2.2 KB | |
| M1-6 SQL + conn string v2 | C | 1 / 17 KB | C | 1 / 2.1 KB | both exact; Lite masks credentials, flags them |
| M1-7 Penalty(1000,30,Prime) | C | 2 / 62 KB | C | 2 / 4.6 KB | 15.00 / 42.50 both |
| M1-8 Penalty(2000,45,Sub) | C | 2 / 62 KB | C | 2 / 4.6 KB | 105.00 / 116.25 both |
| M1-9 type list + enum | C | 2 / 26 KB | C | 2 / 5.3 KB | REA has no type listing in its default call; names came from compare output |
| M1-10 framework + assembly version | C | 2 / 15 KB | **P** | 1 / 1.6 KB | Lite gives framework only; no assembly version anywhere. REA gives 1.0.0.0 / 2.0.0.0 and MVID |
| M2-1 diff (6 changes) | C | 3 / 96 KB | C | 1 / 6.2 KB | REA compare reported SpreadBps and all field constants "unchanged"; its Convert change was visible only via IL constants 25/12 -> 30/15 and `op_GreaterThanOrEqual` -> `op_GreaterThan` |
| M2-2 rate table | C | 1 / 39 KB | C | 1 / 3.3 KB | |
| M2-3 spread rule | **P** | 2 / 79 KB | **P** | 3 / 7 KB | My write-up gave the right bps (12/25 v1, 15/30 v2) but wrongly called SpreadBps "unused"; truth: large trades = SpreadBps/2 by integer division. Neither tool states the halving; it is compiled in |
| M2-4 Convert(10000,EUR) | C | 2 / 79 KB | C | 2 / 5 KB | 9203.9420 / 9187.3550 |
| M2-5 CHF/GBP cases | C | 2 / 79 KB | C | 2 / 5 KB | 8629.6406 / 8627.0486; 7869.4880 / 7885.4814 |
| M2-6 unknown currency | C | 1 / 39 KB | C | 1 / 2.6 KB | ArgumentException |
| M2-7 removed method | C | 2 / 18+39 KB | C | 1 / 6.2 KB | Floor(v*100)/100 |
| M2-8 endpoint/SQL strings | C | 1 / 39 KB | C | 1 / 1.7 KB | |
| M2-9 Tier thresholds | C | 1 / 39 KB | C | 1 / 2.6 KB | |
| M2-10 mutation / I/O | C | 2 / 49 KB | C | 2 / 4 KB | REA call edges; Lite C# |
| M3-1 UI class + controls | C | 1 / 55 KB | C | 2 / 7 KB | |
| M3-2 service contract | **P** | 1 / 55 KB | C | 1 / 1.6 KB | REA lists attributes but not the `Namespace=` argument (decoded_fixed_string null) |
| M3-3 limits and order | C | 1 / 55 KB | C | 1 / 3.8 KB | |
| M3-4 endpoint + transport | C | 1 / 55 KB | C | 1 / 3.8 KB | |
| M3-5 config artifacts | C | 1 / 3.3 KB | **W** | n/a | REA `inspect-file-strings` on the .config returned both elements verbatim. Lite has no tool for non-assembly files |
| M3-6 teller identity | C | 1 / 55 KB | C | 1 / 3.8 KB | Environment.UserName |
| M3-7 handler + parse | C | 1 / 55 KB | C | 1 / 3.8 KB | |
| M3-8 6,000 withdrawal | C | 1 / 55 KB | C | 1 / 3.8 KB | "Over daily limit" |
| M3-9 external assemblies | C | 1 / 7 KB | **P** | 2 / 5 KB | Lite: namespaces from `using` only; no AssemblyRef list |
| M7-5 obfuscar constants | C | 2 / 91 KB | C | 2 / 10 KB | constants are plain IL/C# operands |
| M7-6 obfuscar strings | **P** | 4 / 136 KB | C | 3 / 8 KB | REA honestly says hidden (GT: "partly high"), cannot reach the encrypted bytes. Lite's decompile of the helper prints the byte[] and the XOR loop; I decoded with 5 lines of Python and recovered all 7 strings incl. both SQL and the connection string. Lite's own `net_strings` failed with a misleading error |

Scoring remarks. (a) M1-7/8, M2-4/5 are arithmetic on recovered logic done by me for both sides, so they only test whether the tool exposed the logic correctly. (b) The single operator (me) is a strong model and decoded REA's tokenised IL with a helper script that merely reprints REA rows; a weaker agent would likely miss several REA answers that needed `Decimal(lo,mid,hi,neg,scale)` decoding and call-token indirection. REA correctness here is therefore conditional on that IL-decoding labour; Lite's answers came out of C# text.

## 3. Rubric table

| # | Dimension | REA | Lite | Edge |
|---|---|---|---|---|
| 1 | Correctness (held-out) | 28C/3P/0W | 27C/3P/1W; its W (config file) and two P (assembly version, reference list) are metadata gaps; it beat REA on M3-2 and M7-6 | roughly even; REA +1 |
| 2 | Efficiency | 25 calls, 471 KB, 53 s | 24 calls, 74 KB, 21 s | Lite, about 6x fewer bytes. REA default `inspect-managed-members` returns a 9 KB summary with no members/types; per-type complete dumps are 30-40 KB for 5 KB assemblies (whole Teller 55 KB, obfuscar 89 KB). At scale REA's own earlier validation hit 8.4 MB on Humanizer |
| 3 | Evidence quality | evidence_id, provider, MVID, per-method il_sha256/normalized_il_sha256, build-local-token warnings, confidence/authority tags, explicit limitations. No decompiler text | tool, engine+version (ilspycmd 8.2.0.7535), input sha256, exact command, params, limitations, partial/unknown flags, raw_output path | Both meet the bar listed in DECISION-CRITERIA. REA is stricter on identity (MVID, IL digests). Lite's `net_members` says "heuristic outline scanner" and printed a garbled signature for an obfuscated `data(...)` blob member; decompiler output is inference, as Lite states |
| 4 | Robustness | On the obfuscated dll: correct, complete, no errors; compare against v2-plain returned 4 changed/19 added/7 removed/3 unknown (names lost, as expected) | Obfuscated: decompiled fine; `net_strings` error is wrong ("not a .NET assembly?"); `net_diff` 37 differences by name (useless, expected). Earlier 05 report: truncated/random inputs give clean errors | REA slightly cleaner on this input; Lite relies on ilspycmd which on control-flow obfuscation (not tested) would degrade |
| 5 | Unique capabilities | see section 4 | | |
| 6 | Safety | static only, short CLI processes, no orphans | static only; ilspycmd children finished, no orphans. 3 `lite.daemon` (Ghidra) processes were already running at check time; the .NET tools do not start it, so they belong to the parallel native evaluation and were left alone | even |

## 4. Unique-capability ledger (.NET): what REA has that Lite lacks

| Capability | Needed for bank .NET legacy apps? | Demonstrated here? | Notes |
|---|---|---|---|
| Identity-locked facts: MVID, per-method il_sha256 / normalized IL hash, token-to-build binding | MVID: not needed (file SHA-256 already pins the build; Lite has it). Per-method IL hash: useful, not required; Lite's diff is a superset on change localisation | Yes (R1, R2, R7) | Also gives a decompiler-independent view that cannot be "talked out of" by ilspy mis-rendering |
| Assembly reference list, assembly version, custom attributes (`inspect-managed-artifact`) | Needed (M1-10, M3-9, dependency inventory for legacy estates) | Yes; Lite failed M1-10 partly and M3-9 partly | Cheap to add to Lite (metadata read), not yet done |
| Generic file strings on non-assembly files (.config) | Needed (M3-5; WCF/app configs and connection strings are central to legacy .NET) | Yes; Lite W | Trivial for Lite to add (config/xml reader), not yet done |
| `verify_managed_native_boundaries` / `inspect-managed-native-boundaries` (P/Invoke vs native evidence) | Likely needed for mixed .NET + native bank apps | NOT demonstrated: no P/Invoke in any held-out target; never run | Lite can read `[DllImport]` from decompiled C# and then use native tools, but the cross-check is unverified |
| `inventory_managed_features` (enum args, GUIDs) | Not needed | Yes (R3, R14, R23) | Gave `MidpointRounding value 1` with `member: null`; Lite's C# already prints `MidpointRounding.AwayFromZero` |
| `import_managed_reconstruction` | Not needed once a decompiler is in the loop (it exists to attach ilspy C# to REA identities) | NOT run | |
| BAML (WPF) / protobuf descriptor recovery | WPF: conditional (some legacy desktop UIs); protobuf: not needed for wave 1 | NOT demonstrated (no WPF/protobuf targets; Teller is WinForms-style) | Lite has no WPF/BAML tool; ilspycmd project output may include XAML resources, unverified |
| IL-level compare independent of any decompiler (`compare-managed-members`) | Useful as a second engine: localises changes when the decompiler fails (heavy obfuscation, ilspy crashes) | Yes, but it missed all constant/Version changes and flagged a knock-on `Main` as changed | Not a substitute for Lite's diff |

## 5. REA findings (tool problems and surprises)

1. `compare-managed-members` says where, not what, and is blind to constants: `LateFeeRate`, `Version`, `SpreadBps`, all field Constant rows reported "unchanged". Convert in Ledger/Fx marked `local-signature-unknown`; one ambiguous field group unresolved; Main flagged "changed" only because it references the renamed type.
2. Field constants are not decoded (constant table gives a blob index; DecimalConstantAttribute and ServiceContract arguments are `decoded_fixed_string: null`). Decimals have to be rebuilt from `newobj Decimal(lo,mid,hi,sign,scale)` and call targets resolved through a separate edge table.
3. Default `inspect-managed-members` returns a summary with no member or type list; type names must be harvested from other commands. `--detail complete` for a whole 2-3 type assembly costs 55-89 KB.
4. Cannot reach FieldRVA data, so obfuscar-encrypted strings are unreachable even though the XOR key logic is visible in the .cctor IL.
5. Strength: `inspect-file-strings` on the .config and `inspect-managed-artifact` (references, versions) answered questions Lite's tools cannot.

## 6. Lite findings (tool problems and surprises)

1. No assembly version, no reference list, no non-assembly file reader. `identify` reports "x86" for an il-only AnyCPU dll.
2. `net_strings` on the obfuscated assembly: error "assembly has no #US heap (not a .NET assembly?)" is misleading (it IS .NET, strings were removed).
3. `net_diff` pairs members by (type,name,params): a class rename is remove+add of every member (declared limitation); `what` fields show the new side's context only; SQL change `>=`->`>` was only visible by pairing the two removed/added fields.
4. `net_members` does not list enum members (one extra `net_decompile` call needed) and is a heuristic scanner (garbled signature for the encrypted data blob).
5. Strength: one `net_diff` call answered the whole "what changed" question set in 6-8 KB, including the added/removed methods with bodies.

## 7. VERDICT for .NET: HYBRID

Per DECISION-CRITERIA the REPLACE rule fails on two counts, neither of them about analysis power:
- Rule 1 (Lite correctness >= REA): Lite lost M3-5 outright and M1-10/M3-9 partly (REA +1 correct overall). The gaps are small metadata/config features, fixable cheaply, but not yet fixed or re-measured.
- Rule 5 (no needed capability left uncovered): assembly reference/version listing, config-file reading, and (conditionally) managed/native boundary verification are needed and uncovered. The last one is not demonstrated in either direction.
Rules 2, 3, 4 pass for Lite (6x cheaper, evidence bar met, not worse on robustness or safety in what was tested).

Per tool:
- Lite wins, use Lite (replace REA's equivalents): `net_diff` (replaces `compare-managed-members` as the answer to "what changed"), `net_decompile`, `net_members`, `net_strings` (SQL/connection strings with owning member, credential flag).
- Keep REA (until Lite gets equivalents): `inspect-managed-artifact` (version, MVID, references, attributes), `inspect-file-strings` for config files, `inspect-managed-native-boundaries` / `verify-managed-native-boundaries` for P/Invoke, `inspect-baml` if WPF appears, and `compare-managed-members` plus `inspect-managed-members --type` kept as a decompiler-independent IL cross-check and as the fallback when ilspycmd fails or the code is control-flow obfuscated. Do not use REA's `inspect-managed-members` as the first-line reader: its default is empty and its output is 6-15x larger than the C#.
- Drop candidates: `inventory-managed-features`, `import-managed-reconstruction` (no needed capability, redundant once C# is available). Do not drop until a prune spike confirms the build; this evaluation did not run one.
- Small work to move toward REPLACE: add assembly version + AssemblyRef list + custom attribute args to Lite (metadata read), add a text/xml config reader, add a "decode obvious XOR string helper" or at least a raw FieldRVA dump, make `net_strings` report "strings hidden/encrypted" instead of the false error, then re-measure M1-10, M3-5, M3-9, M7-6.

## 8. Reasoning and evidence limits

- Single operator for both toolsets. Lite was run first on every target, REA second, so REA discovery costs (type names, constants to look for) are understated; type names were taken from REA's own compare output, which is legitimate, but an uninformed agent would pay more.
- Sample is tiny (5-6 KB assemblies, 2 to 5 types each). REA's per-type dump sizes scale with member count (earlier validation: 8.4 MB for a 308 KB real assembly). Lite at scale was not tested in this run (ilspycmd project-wide output is cached, so cost depends on paging); that is a gap in favour of neither side.
- No .NET Framework 4.x assembly (all net8.0). WinForms/WCF target is a net8.0 library built against reference assemblies, not a real WinExe, no designer resources, no real .resx.
- Obfuscation: only Obfuscar (rename + string hiding) on one variant, v2 only. No control-flow obfuscation, packers, virtualisation, ConfuserEx/Dotfuscator. ilspycmd is known to degrade on control-flow obfuscation; REA's IL view would not. That risk favours keeping REA as a fallback and is untested here.
- The two toolsets share my own reasoning for arithmetic questions (M1-7/8, M2-4/5); those do not discriminate between tools.
- Not run: `import-managed-reconstruction`, `verify-managed-native-boundaries`, `inspect-baml`, `recover-protobuf-descriptors`, `project-managed-application-graph`, MCP-mode retained-evidence paging, any prune or provider spike.
- Java M4-M6 and ProGuard M7 items belong to the other evaluator.
