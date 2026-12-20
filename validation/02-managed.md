# Validation 02: REA on managed runtimes (.NET and Java)

Validator: 1 of 4. Date: 2026-12-20. Everything below was actually run unless marked NOT RUN.

## 1. Setup (what it took)

| Item | Result |
|---|---|
| Copy | `cp -r /home/user/morluto/rea /home/user/morluto/rea-eval-managed` (original untouched) |
| Build | `npm ci` (18 s, 698 pkgs) then `npm run build` (45 s, turbo compile + skill metadata). Node 22.23.5. No proxy/TLS problems. |
| CLI | `node scripts/rea.mjs <command>`; 235 CLI commands, 293 MCP tools per `rea doctor` |
| .NET SDK | `apt-get install dotnet-sdk-8.0` worked (Ubuntu archive; proxy OK). Built real assemblies with `dotnet build -c Release` |
| JDK | OpenJDK 21 already installed (javac 21.0.13) |
| ilspycmd | `dotnet tool install ilspycmd` latest failed ("settings file format version higher than supported" with SDK 8). Pinned `--version 8.2.0.7535` worked, needs `DOTNET_ROLL_FORWARD=Major` (wants runtime 6). |
| CFR 0.152 | maven central download: first attempt HTTP 429, retry OK |
| Vineflower 1.11.1 | maven central: first attempt 429, retry OK |
| Blocked hosts | none. github.com returned 400 to a bare curl (not needed). dot.net 301 (not needed). |

Important setup fact: REA does NOT bundle or install Vineflower, ilspycmd, or any decompiler. `inspect-jvm-decompiler` fails with `capability_unavailable` until you write a launcher script and set `REA_VINEFLOWER_COMMAND`. For Ghidra-backed generic `decompile` of the .NET dll: `provider_unavailable` (Ghidra not installed here; NOT RUN, and it is a native-code decompiler anyway).

## 2. Targets and ground truth (/home/user/eval/managed/)

- Java v1 and v2 (`out/bank-v{1,2}.jar`, `.war`; source in `java-src/`): `InterestCalculator` (3 tiers, BigDecimal, rounding, overdraft fee 35.00 +15.00 above 500), `RecordParser` (fixed-width schema widths 10,2,12,8,4; reversal codes RV/XX), `AccountServlet` (3 SQL strings + Oracle JDBC URL). v1 to v2 change, exactly: tier-2 rate 0.0275 to 0.0300, rounding HALF_EVEN to HALF_UP, plus a `VERSION` string v1 to v2.
- .NET v1 and v2 (`cs/out-v{1,2}/Acme.Bank.dll`, net8.0, real csc output, source in `cs/`): `InterestCalculator` (same logic, `Math.Round(..., MidpointRounding.ToEven)` vs `AwayFromZero`), `AccountRepository` (2 SQL strings, a reversal variant, a connection string), `TxnType` enum. Same 3-item change.
- Real third-party assembly with public source: Humanizer.Core 2.14.1 from nuget.org (`tools/humanizer.nupkg`, `nuget/lib/netstandard2.0/Humanizer.dll`, 308 KB). Used for scale testing only; no ground-truth questions.
- Ground truth file: `/home/user/eval/managed/GROUND_TRUTH.md`. Raw outputs: `/home/user/eval/managed/results/`.
- Caveat: these are tiny samples. No obfuscation, no big frameworks, no Windows Forms/WCF/ASP.NET, no .NET Framework 4.x assembly (only net8.0 and netstandard2.0).

## 3. Commands (exact; `R=node /home/user/morluto/rea-eval-managed/scripts/rea.mjs`, `M=/home/user/eval/managed`)

```
export REA_VINEFLOWER_COMMAND=$M/tools/vineflower   # sh launcher: exec java -jar vineflower-1.11.1.jar "$@"
$R inspect-managed-artifact $M/cs/out-v1/Acme.Bank.dll
$R inspect-managed-members  $M/cs/out-v1/Acme.Bank.dll                    # default, no --type
$R inspect-managed-members  $M/cs/out-v1/Acme.Bank.dll --type Acme.Bank.InterestCalculator --detail complete
$R inspect-managed-members  $M/cs/out-v1/Acme.Bank.dll --type Acme.Bank.AccountRepository --detail complete
$R inventory-managed-features $M/cs/out-v1/Acme.Bank.dll
$R compare-managed-members  $M/cs/out-v1/Acme.Bank.dll $M/cs/out-v2/Acme.Bank.dll
$R inspect-analysis-view $M/q2.json        # retained-evidence page: methods AnnualInterest, fields [name, body]
$R inspect-nuget-nupkg $M/tools/humanizer.nupkg ; $R inspect-managed-members Humanizer.dll   # scale test
$R inspect-artifact $M/out/bank-v1.jar ; $R inspect-artifact $M/out/bank-v1.war
$R compare-artifacts '{"left":{"kind":"path","path":"$M/out/bank-v1.jar"},"right":{"kind":"path","path":"$M/out/bank-v2.jar"}}'
$R decompile-jvm-artifact $M/out/bank-v1.jar $M/results/dec-v1          # also v2, and .war (rejected) and .war copied to .zip (OK)
$R extract-artifact $M/out/bank-v1.jar --jar-class '{"internal_name":"com/acme/bank/InterestCalculator","java_release":8}' --output-root $M/results/extract-v1
$R inspect-jvm-members <extracted .class> --table methods|fields|references|class_constants [--name annualInterest --include-bytecode]
$R inspect-file-strings <jar | extracted .class>
# comparators
DOTNET_ROLL_FORWARD=Major ilspycmd cs/out-v1/Acme.Bank.dll -o results/ilspy-v1     # also -il
java -jar cfr-0.152.jar out/bank-v1.jar --outputdir results/cfr-v1 ; javap -c -p -constants
```

## 4. KEY QUESTION: does REA decompile .NET to C#?

Verified by running: NO. For .NET it returns metadata, per-method CIL "anchors" (offset, opcode, operand kind, operand), call edges, field accesses, user strings and field constants. There is no C# or even textual IL output. `decompile-jvm-artifact` rejects a .dll (`unsupported_target`). Generic `decompile` requires Ghidra/Hopper (native). The docs confirm: ILSpy is an optional external oracle (`REA_ILSPY_CMD_PATH`) used only in the repo's `verify:managed` lane, and `import-managed-reconstruction` exists to attach decompiler-produced C# (that you produced yourself with ilspycmd) to verified member identities. NOT RUN: `import-managed-reconstruction` and `project-managed-application-graph` (schemas are non-trivial; skipped for time).

For Java: REA delegates to Vineflower, only if you install it and set the env var. Works well once configured (below).

## 5. Results table (11 questions)

Calls = REA CLI calls needed to get a correct answer. Bytes = stdout size (about 3 bytes per token by REA's own estimate). "Alt" = what ilspycmd / CFR / javap needed.

| # | Question | Target | REA tool(s) | Correct? | Calls | Output | Quality / limits | Alt |
|---|---|---|---|---|---|---|---|---|
| 1 | Identify artifact (framework, version, MVID) | .NET | inspect-managed-artifact | Yes (net8.0, 1.0.0.0, MVID, 4 types/8 methods) | 1 | 6 KB | Good, evidence-rich. Reports arch "x86" for AnyCPU dll (PE machine 0x14c); also says anycpu in classification | n/a |
| 2 | Public entry points / API surface | .NET | inspect-managed-members | Yes but costly | 2 (default call is useless) | default 9 KB summary (no members); per type 32-37 KB | Default for a 4-type, 79-row assembly returns a *summary with no member list* (complete = 56 KB > 32 KB budget). Need to know type names first; the summary does not list them. | ilspycmd: whole assembly 2.3 KB C# |
| 3 | What rounding rule? | .NET | inventory-managed-features | Partly. Returns `System.MidpointRounding value 0 passed to System.Math.Round arg 2 at IL 96`; `member: null` for enums defined elsewhere. Agent must know 0 = ToEven | 1 | 2.5 KB | Best managed tool: compact and precise. Limit: only constants pushed directly before call | ilspycmd: `MidpointRounding.ToEven` in 1 line |
| 4 | Tier rates | .NET | inspect-managed-members --type | Yes, but only by decoding `newobj Decimal(lo,mid,hi,sign,scale)`: `ldc.i4 275 ... ldc.i4.4` = 0.0275 | 1 | 32-37 KB (or 7.9 KB for one method via retained view) | Correct data present, but agent must reconstruct decimal literals and resolve call tokens through a separate `call_edges` list; IL operands are tokens only | ilspycmd shows `0.0275m` |
| 5 | What changed v1 to v2 | .NET | compare-managed-members | Mostly. Flags exactly AnnualInterest (cil, opcode-shape) and .cctor (cil) as changed; zero false positives among changed. MISSES the `Version` const "v1" to "v2" (documented: constants are not compared: fields reported 13/13 unchanged). OverdraftFee (actually unchanged) reported `unknown` (local-signature-unknown) | 1 for localization; +2 inspect calls and manual anchor diff to learn values | 25 KB + 2x37 KB | Tells you WHERE, not WHAT. I diffed anchors in Python: found 275 to 300 (x2) and `ldc.i4.0` to `ldc.i4.1` at IL 96. A human/agent must know 1 = AwayFromZero | ilspycmd both + `diff`: 3 lines, shows all 3 changes incl. Version, 2.3 KB each |
| 6 | SQL / connection strings | .NET | inspect-managed-members --type AccountRepository (user_strings) | Yes: all 4 ldstr literals incl. the "-- reversal" variant and conn string | 1 | 17 KB | Exact, with token and offset. Needs the type name. | ilspycmd shows them inline |
| 7 | Full string inventory of whole assembly | .NET | inspect-file-strings (generic) | Yes (UTF-16 #US heap found) | 1 | 6.6 KB | Raw, unattributed to methods | |
| 8 | Real assembly at scale (Humanizer 308 KB) | .NET | inspect-managed-members default | Delivered NOTHING usable: complete evidence 8.47 MB (about 2.8 M tokens) vs 32 KB budget, even the summary was over budget; result is a 1.7 KB "saved to cache, page it" notice | 3+ (default, then `inspect-analysis-view` paging, 8 Truncate methods = 11 KB) | 1.7 KB, then 11 KB pages | Works via `--type` or retained-evidence paging, but only after the agent learns the paging protocol. Names must be exact and case-sensitive; `--type` needs full type names. | ilspycmd dumps a whole project to disk; agent greps files |
| 9 | Java: rounding rule | JAR | decompile-jvm-artifact (Vineflower) | Yes: `setScale(2, RoundingMode.HALF_EVEN)` | 1 | 3.9 KB stdout + .java files on disk (1.3 KB per class) | Readable source, manifest with digests, diagnostics | CFR output equivalent; javap 4.9 KB |
| 10 | Java: what changed v1 to v2 | JAR | compare-artifacts, then decompile both + diff | Yes. compare-artifacts: exactly `InterestCalculator.class` changed (content,size) other 3 classes unchanged; 4 extra "changed" rows for parent dirs and the root. Semantic diff only via decompiled-source diff: exactly the 3 true changes (VERSION, TIER2_RATE, HALF_EVEN to HALF_UP) | 3 (compare + 2 decompiles) + external `diff` | 5.5 KB + 2x3.9 KB | The semantic part is Vineflower, not REA. No Java method-level compare tool exists in REA | CFR gave identical diff |
| 11 | Java: SQL strings / JDBC URL | JAR | (a) decompile-jvm-artifact; (b) extract-artifact then inspect-file-strings | (a) Yes, attributed to named constants. (b) Yes but unattributed: strings with length-prefix junk bytes ("BSELECT..."). `inspect-file-strings` on the JAR itself finds 0 SQL (deflated). `inspect-jvm-members` has NO string-constant table (tables: fields, methods, references, interfaces, class_constants = class refs only; field ConstantValue not shown) | 1 or 2 | 3.9 KB or 3.5 + 4.9 KB | | CFR/javap show them |
| 12 | Java: public entry points / schema of fixed-width parser | JAR | inspect-jvm-members --table methods (per class) / decompile | Yes via decompile (widths 10,2,12,8,4 and RV/XX visible). jvm-members gives method names, descriptors, flags and raw bytecode hex only; no disassembly | 1 per class | 2.4 KB per class | Raw `bytes_hex` bytecode (e.g. `2a140009b8000b...`) is not interpretable without a disassembler; REA has none | javap -c |
| 13 | WAR handling | WAR | inspect-artifact (OK, 22 KB, inventory incl. WEB-INF/classes) ; decompile-jvm-artifact | decompile REJECTS `.war` (`unsupported_target`: "Select a .class, .jar, or .zip"). Copying to `.zip` works and keeps `WEB-INF/classes/...` paths | 2 | 22 KB / 4 KB | Surprising gap for the most common legacy Java deployable (WAR/EAR). No automatic WEB-INF handling, no web.xml servlet mapping extraction observed | |

Timings: every REA call 0.4 to 4 s (node start dominates). Vineflower call 2.5 to 3 s. ilspycmd 1.2 to 1.8 s.

## 6. IL-level output vs C# for the same method (AnnualInterest v1)

REA, one method via retained-evidence view (7.9 KB, 168 lines): 40 instructions as rows, e.g. `1,ldc.i4,constant,"10000"`, `6,newobj,method,0x0a00000d`, `29,call,method,0x0a00000f`, `96,ldc.i4.0,none,null`, `97,call,method,0x0a000011`. Call targets are tokens; names live in a separate `call_edges` table (`Math.Round`, `Decimal..ctor`, `op_LessThan`). No stack-tracking, no operand names inline, no control-flow reconstruction, no loop/if structure, no local names.

ilspycmd 8.2 for the same method (2 lines):
```
decimal num = ((balance < 10000m) ? 0.0150m : ((!(balance < 50000m)) ? 0.0425m : 0.0275m));
return Math.Round(balance * num, 2, MidpointRounding.ToEven);
```
Whole v1 assembly = 2.3 KB C#; REA complete members for ONE type = 32-37 KB. The Java side shows the same gap: REA gives hex bytecode only, Vineflower/CFR give source.

Verdict on IL-only output: usable by a strong LLM for small methods because the data is exact and the digests/tokens give provenance, but (a) 10-15x more tokens than C#, (b) the agent must mentally decode `decimal` constants, enum integers, and token indirection, which is error-prone on real methods, (c) complex methods (loops, try/catch, async state machines, LINQ closures, generics) will be very hard from raw anchors. In practice the agent should run ilspycmd itself. REA contributes the verification layer around that (exact identity, digests, "this C# is inference").

## 7. Failures and surprises (all observed)

1. Default `inspect-managed-members` on any non-trivial assembly returns no members (budget), Humanizer: 8.4 MB complete. A naive agent gets a notice, not an answer.
2. `decompile-jvm-artifact` rejects `.war`.
3. Vineflower not bundled; absent launcher gives `capability_unavailable` (clear message).
4. compare-managed-members ignores constant values (Version string, const literals in fields with Constant rows) and returned `unknown` for an unchanged method with a local signature.
5. `inventory-managed-features` leaves `member: null` for enums from other assemblies (e.g. MidpointRounding): need the integer-to-name mapping from your own knowledge.
6. `inspect-jvm-members` has no string/numeric constant pool table and no bytecode disassembly.
7. No Java-specific semantic diff tool (only byte-level compare-artifacts).
8. `decompile` on .NET falls through to Ghidra/Hopper provider (unavailable here). Wrong tool for CIL; error mentions JDK 25+ requirement for Ghidra, not a managed hint.
9. Output verbosity: even field/method signature rows carry sha256 triples; a 4-type assembly needs 32-37 KB per type.

## 8. NOT RUN / not verified

- import-managed-reconstruction, project-managed-application-graph, verify-managed-native-boundaries (P/Invoke; inspect-managed-native-boundaries ran on a sample with none, 3 KB output, not meaningful).
- Obfuscated assemblies, .NET Framework 4.x, mixed-mode C++/CLI, R2R/NativeAOT, ASP.NET/WebForms/WCF, resources (BAML etc.), signed assemblies.
- Kotlin/Scala/multi-release JARs, nested WAR/EAR with lib/*.jar, large JARs (1000+ classes) and Vineflower failure modes on them.
- MCP-server mode (everything was via CLI; same tools, retained-evidence paging is easier in MCP sessions).
- Ghidra-backed paths (another validator).

## 9. Honest verdict

What REA is actually good at on managed targets: exact, provenance-rich static facts that never execute the target. Identity, MVID/digests, member inventories, call edges, ldstr literals, enum-argument recovery, and a build-to-build member comparison that localised my 3-part change to precisely the 2 changed methods with no false "changed" and no false "removed/added". The Java path (Vineflower + extract + compare-artifacts) gave correct answers on every question once I supplied Vineflower.

What it is not: a decompiler for .NET. Everything an agent needs to answer "what does this method do?" on .NET it has to reverse by hand from tokenised CIL, at 10-15x the token cost of C#, with a default delivery mode that silently returns nothing for realistic assembly sizes. On the "what changed" question it localises but does not explain, and it is blind to constant changes.

Compared with the obvious DIY stack (ilspycmd + CFR/Vineflower + javap + `diff`), which answered every question here in 1-2 calls and 2-5 KB, REA's marginal value on managed code is: (1) uniform JSON/TOON Evidence with digests and limitations (auditability for a bank), (2) the safe no-execution guarantee, (3) method-level localisation for .NET, (4) a single tool surface for agents. Gaps worth rebuilding or adding if a bank copies REA: a built-in C# decompile path (ILSpy wrapper), inline-resolved IL (names instead of tokens, decimal/enum decoding), a type/member listing at sensible default size, WAR/EAR support, Java member-level diff and constant-pool strings, constant-value comparison.

Rebuild implication: the tokenised-IL extractor, evidence/provenance model, and paging are the parts that took real engineering; for a bank use-case (business rules in legacy code) the highest-value, lowest-cost core is "wrap ilspycmd/Vineflower/CFR + deterministic diff + string/SQL extraction + evidence digests", which would be a fraction of REA's code size and gives better answers than REA's own managed tools do today.
