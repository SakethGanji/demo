# 05 - Lite prototype for NATIVE + MANAGED (.NET, Java): build and self-test

Builder: Lite native/managed lane. Date: 2026-12-21. Code: `/home/user/demo/lite-prototype/native_managed/` (README there).
Tuned ONLY against the seen samples (`/home/user/eval/native`, `/home/user/eval/managed`). `/home/user/eval/heldout` was not read.
All numbers below were measured in this session; REA numbers are copied from `01-native.md` / `02-managed.md`.
Important: Lite's pass/fail checks are mine, written against ground truth after seeing the REA results; the held-out set is the real test.

## 1. Design
- **Engines (not reimplemented):** Ghidra 12.2 self-build via PyGhidra 3.2.0 (native), ilspycmd 8.2.0.7535 (.NET), Vineflower 1.11.1 or CFR 0.152 (Java, `engine=` param).
- **Persistent native session.** `lite.daemon` (pyghidra venv, one per `LITE_HOME` via flock) holds the JVM and up to 3 open programs, unix socket 0600, idle exit 30 min.
  First touch of a file: `lite.native_import` runs as a **supervised child** (own process group, 900 s timeout, 6 GB RSS poll, killpg) doing import + auto-analysis + function recovery and writes a Ghidra project to `LITE_HOME/ghidra/<sha256>/`. A marker file is written last, so a killed import leaves nothing usable. The daemon then opens the project (about 1 s) and answers in memory.
- **Managed:** first call runs ilspycmd `-p` (project mode: one .cs file per type) or Vineflower/CFR over the jar (WAR/EAR: `WEB-INF/classes` safely extracted first, zip-bomb and path-traversal checks) into `LITE_HOME/{ilspy,java}/<sha256>/`. Everything after that (list members, decompile a type or one method, SQL extraction, diff) is a file read plus an in-process outliner.
- **Outliner** (`outline.py`): brace-aware scanner for ilspy/Vineflower/CFR output giving members `{type, kind, name, params, line range, text}`. Not a real parser.
- **Diff** (`diff_outlines` / `what_changed`): match members by (type, name, parameter text); per changed member a unified diff **and** a token-level `what` list classified as `constant`, `string`, `condition` (comparison/logic operators), `identifier` (enum/member swaps like `ToEven -> AwayFromZero`), `added_code`, `removed_code`. Decompiler-invented local names (`num2`, `var3`) are canonicalised so renumbering is not reported as change.
- **Evidence record** on every tool result: `id`=sha256(canonical JSON of tool, engine+version, input sha256, exact command(s), params, full result) (reproducible across cold/warm runs), `engine{name,version,[language,compiler]}`, `input{path,sha256,size}`, `command` list, `params`, `limitations[]`, `partial`, `unknown[]`, `raw_output` path of the full result, `page{offset,returned,total}`, `next_cursor`, `bytes_returned`. Budget 8 KB default; `page` tool re-slices from disk.
- **Honesty flags built in:** orphan-code check (disassembled instructions in no function => `partial: true` + limitation on callers/call graph); recovered functions listed (`recovered: true`); stripped detection; input problems (truncated headers) copied into limitations; credentials in connection strings masked (`***`) with `contains_credential`.
- **Function recovery (fixes REA's silent hole).** After analysis: (1) infer `main` from `lea rdi,[X]` before `__libc_start_main` in the entry function (x86-64 only), (2) turn disassembled runs of >= 3 real instructions that no function owns into functions. Reported, never silent.
- **Surfaces:** CLI (`python -m lite <tool> ...`) and MCP stdio server (official `mcp` SDK 2.4.0 installed in the pyghidra venv; low-level `Server` API). 19 tools, tool schema 9.4 KB (REA: 293 tools).

## 2. Tool list (19)
identify, page; native: native_info, native_functions, native_decompile, native_xrefs (to/from, kind filter), native_strings (ASCII/UTF-16 memory scan + referencing functions), native_find_constant (instruction + containing function, plus data hits), native_callgraph (bounded BFS), native_read_bytes (name or address; optional `fmt`/`count` struct decode into typed rows);
.NET: net_members, net_decompile (type or member), net_strings (`#US` heap; `sql_only` = SQL + connection strings with owning members), net_diff;
Java: java_classes, java_members, java_decompile, java_strings (constant pool; `sql_only`), java_diff.
`identify` also gives ELF hardening (PIE/NX/RELRO/canary/fortify), compiler (.comment), packer/obfuscator markers, .NET target framework, Java release, WAR/EAR.

## 3. Size (wc, `lite/` only)
| File | wc -l | non-blank, non-comment |
|---|---|---|
| native.py | 426 | 379 |
| managed.py | 342 | 289 |
| identify.py | 277 | 258 |
| common.py | 223 | 187 |
| outline.py | 208 | 183 |
| daemon.py | 115 | 102 |
| tools.py | 96 | 80 |
| cli.py | 53 | 49 |
| mcp_server.py | 37 | 24 |
| native_import/__init__/__main__ | 11 | 10 |
| **lite total** | **1,788** | **1,561** |
| tests (selftest + mcp_smoke) | 194 | 164 |
Slightly over the 1,500 target (1,561 code lines). For scale: REA is a 293-tool TypeScript monorepo (not counted here).

## 4. Self-test results vs REA (seen samples, all tools run through `dispatch`; native cold = new binary, includes Ghidra import)
### Native (REA: 10/10 correct; CLI 11-18 s every call; MCP 5-80 ms per call after open+9-11 s analysis)
| # | Question | Lite calls | Lite bytes | Lite correct | Lite time cold / warm | REA calls / bytes |
|---|---|---|---|---|---|---|
| N1 | functions in loan_O0 | 1 | 1,753 | YES | 18.1 s (daemon start + import) / 0.95 s (session reopen from cache) | 1 / 7.5 KB |
| N2 | rate table values (typed rows) | 2 | 2,947 | YES, rows decoded by tool `(0,500000,1250)...(10000001,99999999,549)` | 0.2 s | 3 / 55 KB, manual struct decode |
| N3 | rounding rule (half-even) | 1 | 1,575 | YES (pseudo-C; reading it is the reader's job, as with REA) | 0.02 s | 1 / 4.8 KB |
| N4 | late penalty, divisor | 1 | 1,595 | YES | 0.02 s | 1 / 4.8 KB |
| N5 | stripped -O2 loan logic | 3 | 5,376 | YES (all thresholds, rates, 300, 120000) | 10.8 s cold / 0.15 s | 4-5 / 4-5 KB each |
| N6 | recparse_O0 layout, codes | 1 | 3,538 | YES | 12.3 s cold / ~1 s | 1 / 6.7 KB |
| N7 | recparse_O2_stripped | 3 | 6,967 | YES | 10.1 s / ~1 s | 4 / 7 KB |
| N8 | license_O0 compare value | 2 | 3,218 | YES (0x6799eb4f) | 10.9 s / 0.9 s | 2 / 9.6 KB |
| N9 | license_O2_stripped scalar search | 1 | 1,402 | YES (`CMP EAX,0x6799eb4f` @0x101249 in FUN_001011e0) | 12.6 s / 1.1 s | 1 / 6 KB |
| N10 | callers + bounded call graph | 2 | 2,551 | YES (no PLT noise by default) | 0.7 s | 2 / 5-20 KB |
| N11 | callers of stripped -O2 hot function (REA returned `[]` + partial flag) | 1 | 1,355 | YES: caller `main` found (main recovered) | 0.55 s | REA: wrong list, flagged partial |
Totals: 11/11. Bytes per question 1.4-7 KB vs REA 5-55 KB. Warm per-call latency 20-40 ms through CLI and daemon (including Python start-up); 4-25 ms through the MCP server. The cold cost is paid once per file SHA-256 (REA's CLI pays 11-18 s on EVERY call; REA's MCP session matches Lite on warm calls). Cold on this 4-core box with other loads: 10-18 s per new binary.
### Managed (REA .NET: Yes/Partly mix at 2-37 KB per call, no C#; REA Java: correct via external Vineflower, 3 calls for diff, rejects .war)
| # | Question | Lite calls | Bytes | Lite correct | Time cold / warm | REA |
|---|---|---|---|---|---|---|
| M1 | identify .NET (framework, CLR) | 1 | 1,262 | YES (netcoreapp 8.0, runtime v4.0.30319, ILONLY) | 0.0 s | 1 call, 6 KB, x86 vs anycpu inconsistency |
| M2 | API surface | 1 | 3,392 | YES (types + members + signatures) | 2.1 s / 0.8 s | 2 calls, 9 KB useless + 32-37 KB per type |
| M3 | rounding rule | 1 | 1,349 | YES `MidpointRounding.ToEven` | ~0 | PARTLY (enum int 0) |
| M4 | tier rates | 1 | 1,349 | YES `0.0150m/0.0275m/0.0425m` | ~0 | YES but 32-37 KB of tokenised IL |
| M5 | what changed v1->v2 | 1 | 3,500 | YES: `0.0275m -> 0.0300m` (in method and in const), `ToEven -> AwayFromZero`, `Version "v1" -> "v2"` | 2.6 s cold / 0.01 s | MOSTLY: where not what; MISSED Version; 25+74 KB |
| M6 | SQL + connection string | 1 | 2,080 | YES (4 strings, reversal variant, owners named) | 0.01 s | YES, 17 KB, needs type name |
| M7 | all user strings | 1 | 1,500 | YES | 0.0 s | YES 6.6 KB, unattributed |
| M8 | Humanizer 308 KB (REA: delivered nothing usable, 8.5 MB evidence) | 1 | 7,878 | YES: 200 types / 1,612 members listed, paged | 19.2 s cold / 0.6 s warm | FAIL by default, 3+ calls with paging protocol |
| M9 | Java rounding | 1 | 1,584 | YES HALF_EVEN | 4.7 s cold (JVM+decompile) / 0.01 s | YES 3.9 KB |
| M10 | Java what changed | 1 | 3,219 | YES: TIER2_RATE `0.0275 -> 0.0300`, VERSION `v1 -> v2`, `HALF_EVEN -> HALF_UP` | 4.6 s / 0.02 s | 3 calls + external diff, 14 KB |
| M11 | Java SQL / JDBC | 1 | 2,298 | YES (4 strings, attributed to constants and methods) | 0.01 s | 1-2 calls, 3.5-8.4 KB |
| M12 | Java fixed-width parser schema | 1 | 1,897 | YES | 0.01 s | YES (via decompile) |
| M13 | WAR decompile | 1 | 1,673 | YES | 4.3 s cold | REJECTED (.war unsupported) |
| M13b | WAR v1 vs v2 diff | 1 | 3,397 | YES | 4.3 s | not possible directly |
Extra: synthetic Java change (`> 500` to `>= 1000`, `15.00 -> 25.00`) is reported as `condition > -> >=`, `constant 500 -> 1000`, `constant 15.00 -> 25.00` (checked, not part of the seen ground truth).
Totals: 14/14, one call each.

### Robustness / safety (run, `tests/selftest.py robust`)
empty file, 100-byte truncated ELF, 9 KB truncated ELF (Ghidra imports it; limitation recorded), random bytes as .dll / .jar, truncated .dll (ilspycmd exits 70: clear `ilspycmd_failed`), truncated jar, jar given to net_members, jar given to native_info, nonexistent path: all returned a result or a structured error in under 2 s (the 9 KB ELF 11-39 s because it triggers an import). Supervisor: `sleep 300 & sleep 300` with timeout 2 s: killed at 2.1 s, no leftover processes; 3 GB allocation with 500 MB RSS cap: killed at 0.5-1.6 s. Temp files are anonymous (auto-deleted).

## 5. What I could NOT replicate from REA, and why
| REA capability | Status in Lite | Why |
|---|---|---|
| IDA / Hopper providers, 293-tool surface, 235 CLI commands | not built | out of scope; Ghidra only |
| Native write path: `annotate-native-function`, `define-native-data-types`, rename/retype, snapshots | not built | no persistent annotation model; typed table decode is read-only (`fmt`) |
| `batch_decompile`, `decompile-all`, `procedure_pseudo_code` variants, p-code/value-flow dossier (`function --detail complete`) | not built | loop `native_decompile`; dossier judged low value (50 KB for 8 blocks) but it is the only source of basic-block / p-code detail |
| `trace_call_path` (path search), `resolve_containing_procedure` | partly: `native_callgraph` (BFS), `native_xrefs` give function; no shortest-path query | time |
| .NET `import-managed-reconstruction`, `project-managed-application-graph`, P/Invoke boundary tools, `inventory-managed-features` as a distinct tool, IL anchors with MVID/token digests | not built | not run by REA validator either; IL-level view absent (C# only). Lite reports no per-member digests |
| REA's digest triple on every field/method row (sha256 of body) | not built | Lite hashes the whole input and the result, not each member |
| `compare-artifacts` generic (directory trees, any file type) | not built | only .NET and Java member diffs |
| Hardening beyond ELF64 LE (PE hardening: ASLR/DEP/CFG/GS flags, Mach-O) | not built | no PE sample, ELF only |
| PE native analysis | code path exists (Ghidra loads PE) but UNTESTED | no PE sample, no mingw in sandbox |
| Retained-evidence paging protocol shared across tools | replaced by simple cursor into the on-disk JSON | equivalent for these uses |
| Kotlin/Scala/multi-release JAR, nested WEB-INF/lib jars | nested jars listed as a limitation, not expanded | scope |

## 6. Known weaknesses (honest)
1. **Tuned on 12 binaries / 2 tiny apps.** The function-recovery heuristics (main from `__libc_start_main`, orphan runs >= 3 instructions) were derived from loan_O2_stripped; the `main` rule is x86-64 SysV/glibc only. On bigger binaries orphan-run promotion may create junk functions (they are flagged `recovered`, but they are guesses).
2. **Decompiler/regex-level diff quality is unmeasured on real change sets.** Member matching is by name + parameter text: a renamed or re-parameterised member is reported as removed+added (single same-name pairs are paired as `signature_changed`). Decompiler churn on a big refactor will produce large noisy diffs; local-name canonicalisation is a regex list. Token-based `what` classification is a heuristic ("condition" = any comparison/logic token in the changed span).
3. **Outliner is not a parser.** Handles ilspy/Vineflower/CFR formatting on these samples; untested on C# property accessors with bodies, local functions, records, interpolated/raw strings, Java text blocks, Kotlin/Scala output, async state machines, obfuscated names.
4. **Whole-artifact decompile on first use** (Humanizer 308 KB: 19 s; 300 s cap). Large assemblies (10k+ types) or fat JARs are untested; no per-type lazy path.
5. **Ghidra operations cannot be cancelled in-JVM.** Decompile has its own timeout; a wedged JVM call is handled only by a watchdog that exits the daemon after 25 min (the client then gets `daemon_failed`; next call restarts). The daemon JVM itself has `-Xmx3g` but no RSS supervision; only the import child is RSS-polled. No seccomp/namespace/network sandbox around Ghidra, ilspycmd or Vineflower; a parser exploit in those engines runs with our privileges. Paths are not restricted to an allow-list (any readable file can be analysed); the socket is user-only with no auth.
6. **Memory limit is polled RSS (every 0.5 s), not an rlimit/cgroup**: a fast allocator can overshoot before the kill.
7. **Evidence is content-addressed, not signed or tamper-evident**; the tool version for ilspy/Vineflower/CFR comes from `--version`/file name; evidence files are mutable on disk. `unknown[]` is only populated by `identify` (format); other tools express uncertainty via `limitations`/`partial`.
8. **`partial` is conservative and coarse:** any orphan code in the binary sets `partial: true` on every native result (it cannot tell whether orphan code actually affects this query).
9. **Cold cost remains**: Ghidra import is 10-18 s per new binary and the daemon start about 8 s; large binaries will take minutes (analysis timeout 900 s). Sessions beyond 3 open binaries are evicted (reopen about 1 s).
10. **Constant search is an instruction-operand scan** (30 s budget, `partial` if cut) plus a byte pattern search for LE 4/8-byte data; constants synthesised arithmetically or inside split immediates are not found (same limitation REA has with `search-instructions --scalar`).
11. `native_strings` is a raw memory scan: includes non-string byte runs; xref attribution only for string start addresses.
12. MCP server tested only against the SDK client in this sandbox (2.4.0 low-level API, which differs from the 1.x API most docs show).
13. 1,561 code lines, 4% over the 1,500 target; the daemon+Ghidra code needs a JDK 25 and a pyghidra venv, which Lite does not install (same burden as REA).

## 7. Reading for the decision (my view, not a verdict)
On the seen samples Lite matched REA's correctness (native 11/11 vs 10/10, plus it fixed the stripped-`main` caller hole), beat it on bytes and call count everywhere, matched its warm in-session speed, and answered the managed questions REA cannot (C# decompile, constant-level diff, WAR, large assemblies) in one call each. The case that Lite "keeps the power" therefore rests on: Ghidra-as-engine (same as REA), cached sessions, evidence layer. What Lite does NOT show: behaviour on held-out/real binaries, PE, large inputs, obfuscated code, or at multi-user/ops scale; those need the held-out run before any REPLACE verdict (criteria rules 1 and 4).
