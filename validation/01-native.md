# 01 - NATIVE (ELF via Ghidra) validation of REA

Validator: native lane. Date of run: 2026-12-20. Host: Linux x86_64, 4 cores, 15 GB RAM.
Working copy: /home/user/morluto/rea-eval-native (copy of rea, rea-agents 7.1.0; /home/user/morluto/rea untouched).
Samples + raw outputs: /home/user/eval/native/ (GROUND_TRUTH.md, src/, out/, tools/, env.sh).

## Verdict (short)
REA with Ghidra 12.2 works and gave CORRECT answers on 10/10 questions I defined, including stripped -O2 binaries.
The value over raw Ghidra is real but narrower than the 293-tool surface suggests: it is (1) a stable, scriptable
headless interface with no Ghidra scripting, (2) evidence/limitation metadata that caught a real false negative
(missing `main` in a stripped -O2 binary => callers list silently empty; REA flagged `relationship_coverage: partial`),
(3) name->address resolution tools (`find_xrefs_to_name`). The core of every correct answer was Ghidra's decompiler;
REA adds an envelope. Costs: very verbose results (~70x envelope for tiny answers), a one-shot CLI that re-imports the
binary on every call (~11-18 s), and a heavy install. PyGhidra does the same essential operations in 11 lines.
Not tested: PE (no mingw-w64 in the sandbox), Windows, any real-world-size binary, C++/MFC/COBOL-like legacy runtimes.

## Environment setup (what it actually took)
| Step | Command / result | Time |
|---|---|---|
| Copy + install | `cp -r rea rea-eval-native; npm ci` (698 pkgs) | 17 s |
| Build | `npm run build` (turbo, 3 tasks) | 46 s |
| JDK 25 | Adoptium Temurin 25.0.5.1 from `api.adoptium.net/v3/binary/latest/25/ga/linux/x64/jdk/hotspot/normal/eclipse` -> /home/user/tools/jdk | ~1 min |
| Ghidra 12.2 | **Official release zip NOT downloadable**: `github.com/NationalSecurityAgency/ghidra/releases/*` and `.../releases/download/...` return HTTP 403 `{"message":"GitHub access to this repository is not enabled for this session..."}` from the agent proxy; `ghidra-sre.org/*.zip` also 403; `gh api` 403; conda-forge has no ghidra. `add_repo` reported git read access is available, so I **built Ghidra 12.2 from source** (git tag `Ghidra_12.2_build`, `git clone --depth 1`) with Gradle 9.2.1 + JDK 25 -> `buildGhidra -x ip -x createJavadocs` (zip 367 MB, extracted to /home/user/tools/ghidra/ghidra_12.2_DEV). |
| Build workarounds | (a) `repo.maven.apache.org` intermittently returns 429 -> retry loop; (b) `fetchDependencies.gradle` needs github release/raw assets (blocked): took `java-sarif`/`dbgmodel.tlb` from `git clone ghidra-data` tag Ghidra_12.2 (public git read OK), AXMLPrinter2 from storage.googleapis.com, yajsw from sourceforge, python wheels from files.pythonhosted.org (all sha256-verified against the script); (c) **excluded the SymbolicSummaryZ3 extension** (z3 binaries only on blocked github releases) - irrelevant to headless decompile. Total ~1 h wall time of trial and error. No TLS verification was disabled. | ~1 h |
| `rea doctor --provider ghidra` | healthy: ghidra 12.2, JDK 25.0.5.1, native decompiler linux_x86_64 OK (env: `JAVA_HOME`, `GHIDRA_INSTALL_DIR`) | 0.7 s |

Caveat: Ghidra is a "12.2_DEV" self-build (not the signed release). REA's doc notes defect ghidra-9996 for 12.2.0; not hit by my samples.
Practical note for a bank: the install burden is Ghidra+JDK25 (REA does not install them), and REA only talks to Ghidra via headless import.

## Targets (ground truth in /home/user/eval/native/GROUND_TRUTH.md)
Compiled with gcc 13.3: `loan`, `recparse`, `license` x {-O0,-O2} x {unstripped, stripped} (12 ELF x86-64 PIE binaries, ~14-16 KB).
- loan: 4-tier rate table (bp: 1250/975/725/549 by cents ranges), +300 bp late penalty, banker's rounding of `principal*bp/120000`.
- recparse: 80-byte fixed-width record; offsets acct 0, name 10, DOB 40, balance 48 (12 digits), sign byte 60 (+,C credit; -,D debit), status byte 61 in {A,C,F}; error codes -1..-6.
- license: len 14, `-` at [4],[9], prefix "ACME", FNV-1a-32 over non-dash chars, compare `(h ^ 0x5A17C0DE) == 0x3D8E2B91` i.e. h == 0x6799EB4F.
PE sample: NOT built (no x86_64-w64-mingw32-gcc). PE support is untested by me.

## Two usage modes and their cost
- **CLI one-shot** (`node scripts/rea.mjs <cmd> <binary> ... --json`): every call imports + auto-analyzes the binary again: **11-18 s per call** (4 cores; parallel calls slow each other to ~17 s). `--snapshot` did not speed it (12.8 s vs 14.2 s).
- **MCP session** (`rea --mcp`, my own 40-line stdio client using `@modelcontextprotocol/client`): `open_binary` 0.2-2 s, first analysis-bound call ~9-11 s (auto-analysis), then **5-80 ms per call**. This is the mode an agent would really use. `tools/list` returns **293 tools** (cost in agent context; most irrelevant to native work).

## Results table
Calls = REA tool invocations needed for a *correct* answer (CLI names; MCP equivalent in notes). "Size" = bytes of JSON output.

| # | Question | Target | REA tools used | Correct? | Calls | Size | Notes |
|---|---|---|---|---|---|---|---|
| 1 | Which functions exist / where is business logic? | loan_O0 | `list-procedures` (31 incl. externals) | Yes (lookup_rate_bp, round_half_even_div, monthly_interest, main named) | 1 | 7.5 KB | Names only from symtab. Stripped: just FUN_xxxx, no semantic ranking. |
| 2 | Where is the rate table and what are its values? | loan_O0 | `decompile` (shows `RATE_TABLE`), `function` dossier (gives addr 0x102020 via `referenced_names`), `read-bytes 0x102020 --length 96` | **Yes** after my manual `struct.unpack('<qqiI')`: (0,500000,1250),(500001,2500000,975),(2500001,10000000,725),(10000001,99999999,549) | 3 CLI (or 2 MCP: `find_xrefs_to_name` -> 0x102020, `read_bytes`) | 51 KB dossier + 4 KB | `read-bytes` rejects symbol names (needs hex). `inspect-native-data-type` only says `undefined1[96]`; **no typed table decode** (Ghidra doesn't infer struct array; REA has `define-native-data-types` but I did not use it). Table decoding is manual. |
| 3 | What rounding rule is used? | loan_O0 | `decompile round_half_even_div` | **Yes**: q=a/b; if 2r>b q++; else if 2r==b && q odd q++ => round-half-even | 1 | 4.8 KB | Decompiler output is clean; the interpretation is the reader's. |
| 4 | Late penalty and divisor? | loan_O0 | `decompile monthly_interest` | **Yes**: `+300` if late; `round_half_even_div(bp*principal, 120000)` | 1 | 4.8 KB | |
| 5 | Same logic in **stripped -O2** (table inlined) | loan_O2_stripped | `search "Monthly"` -> string 0x102004; `xrefs 0x102004` -> 0x1010a7; `decompile 0x1010a7`(main) -> `FUN_00101280`; `decompile 0x101280` | **Yes**: thresholds 0x7a121(500001)/0x2625a1(2500001)/0x989681(10000001)/99999999; rates 0x4e2=1250,0x3cf=975,0x2d5=725,0x225=549; +300; /120000; half-even branch (`uVar3==60000`, `uVar2&1`) | 4 (+1 list-procedures) | 4-5 KB each | **Gap**: Ghidra did not create a function for `main` (0x1010a0); `list-procedures` omits it, `resolve_containing_procedure` => not_in_procedure, `trace_call_path` from it errors, `procedure_callers(0x101280)` => `[]`. `decompile`/`procedure_pseudo_code` still works on the raw address and names it `UndefinedFunction_00101080`. REA flagged the caller gap: `relationship_coverage.status: "partial"`, "Ghidra's caller inventory omits sources of 1 call reference(s)". |
| 6 | Record layout / validation codes | recparse_O0 | `decompile parse_record` | **Yes**: len<0x50 => -1; digits checks at 0 (10), 0x28 (8), 0x30 (12) => -2,-3,-4; sign byte 0x3c in {-,D,+,C} else -5; status 0x3d in {A,C,F} else -6; name 10..39 right-trimmed; DOB int at struct+0x2c; balance at +0x30 | 1 | 6.7 KB | Offsets and codes recoverable; no field names (Rec struct not recovered). |
| 7 | Same, stripped -O2 | recparse_O2_stripped | `list-procedures`, `search "bad record"`, `xrefs 0x102007`, `decompile 0x101330` | **Yes** (all offsets/codes), but isdigit inlined as `__ctype_b_loc` table & 8; status check `(b & 0xfd)==0x41 \|\| b==0x46` (=A,C,F) needs reader insight | 4 | 7 KB | Parser fn found by size/guess (biggest non-CRT function); the xrefs to the error string point at main (undefined function again). |
| 8 | What does the license check compare against? | license_O0 | `decompile check_license` + `decompile mix` | **Yes**: len==0xe, [4],[9]=='-', strncmp "ACME", FNV-1a (0x811c9dc5, 0x1000193, skips 0x2d) == **0x6799eb4f** | 2 | 4.9 + 4.7 KB | Decompiler folded `^MAGIC` into the constant; the raw MAGIC 0x5A17C0DE no longer appears (correct in value, loses source structure). |
| 9 | Find the check in stripped -O2 from the success string | license_O2_stripped | `search "License OK"` -> 0x102018, `xrefs` -> 0x1010d9, `list-procedures`, `decompile 0x1011e0`; also `search-instructions --scalar 0x6799eb4f` | **Yes** both ways. The scalar search directly returned `CMP EAX,0x6799eb4f` at 0x101249 in FUN_001011e0 | 2 via scalar search; 4 via string route | 6 KB | `search-instructions --scalar` is the best "magic constant" tool: exact instruction + containing function. (My `search-bytes 414d4345` for "ACME" returned 0 matches: my byte order was wrong, not a tool fault; `search-bytes` of "License OK" worked.) |
| 10 | Call graph / callers / hardening | loan_O0, license_O2_stripped | MCP `procedure_callers`, `trace_call_path main->round_half_even_div`, `inspect-binary-hardening` | Callers correct (`monthly_interest` for lookup_rate_bp). Call path reached the goal but returned 10 nodes incl. PLT/GOT noise (5.7 KB payload). Hardening: PIE, NX, full RELRO correct; stack_protector `unknown` with honest reason on stripped | 1 each | 5-20 KB | `inspect-binary-hardening` needs no Ghidra: 0.6 s. |

Score: 10/10 correct. 3 of 10 needed manual follow-up (struct decode, inferring that FUN_ is the parser, noticing undefined main).

## Tool quality notes
- `function` / `analyze_function` dossier: **complete = 50 KB (~17k tokens) for an 8-basic-block function**; default delivery is a summary that contains only counts (no pseudocode) and points to a retained evidence file paged by `inspect_analysis_view`. Most of the bulk is p-code value-flow (17 KB), outgoing refs (21 KB incl. stack-slot "references") and referenced_names (labels). For answering "what does it do" `decompile` (5 KB) is better. The dossier's useful extras: callers, address of referenced data symbols (RATE_TABLE@0x102020), basic blocks, `limitations`.
- `xrefs` (CLI) returns untyped addresses incl. unwind-table noise (0x1020cc/0x102180 for a function symbol); `procedure-references --direction incoming` is typed but 14.8 KB for 3 refs.
- `read-bytes` takes only hex addresses; `find_xrefs_to_name` (MCP) resolves a symbol to address + xrefs in one 22 ms call - this chain (name -> addr -> read_bytes) is what should be the documented path.
- No tool decodes a data table into typed rows; one must define types (`define-native-data-types`, not tried) or decode hex.
- Result envelope: every call carries evidence_id, analysis_profile, 5-23 limitation strings, provider_selection (lists Hopper/IDA/Kuna as unavailable). MCP results duplicate the object in both `content[0].text` and `structuredContent` (total bytes ~2x). Example: `find_xrefs_to_name` payload is 102 bytes inside a 7,044-byte response; `procedure_callers` 12-byte payload in 7.5 KB.
- Errors are good: structured (`invalid_request`, field path, remediation). `--help` text is long but clear. `--immediate` wrongly guessed by me -> clean PARSE_ERROR.
- `list-procedures` includes externals/PLT/GOT/_DT_INIT; 31 entries for a 100-line program.
- Ghidra auto-analysis misses (`main` in stripped PIE -O2) are Ghidra's, not REA's; REA's contribution is to surface "partial".

## Commands (exact)
```
. /home/user/eval/native/env.sh   # JAVA_HOME=/home/user/tools/jdk GHIDRA_INSTALL_DIR=.../ghidra_12.2_DEV ; rea(){ node .../rea.mjs "$@"; }
rea doctor --provider ghidra --json                                   # 0.7 s healthy
rea analyze loan_O0 --provider ghidra --json                          # 13.4 s, 9 KB
rea list-procedures loan_O0 --json                                    # 12.7 s, 7.5 KB
rea decompile loan_O0 lookup_rate_bp --json                           # 14.4 s, 5.0 KB
rea function loan_O0 lookup_rate_bp --detail complete --json          # 12.5 s, 51 KB (default delivery: summary only)
rea read-bytes loan_O0 0x102020 --length 96 --json                    # 12.3 s
rea search loan_O2_stripped Monthly --json; rea xrefs loan_O2_stripped 0x102004 --json; rea decompile loan_O2_stripped 0x101280 --json
rea search-instructions license_O2_stripped --scalar 0x6799eb4f --json   # 13.8 s
rea inspect-binary-hardening license_O2_stripped --json               # 0.6 s
node tools/mcpsession.mjs tools/s_loan.json out/mcp_loan              # MCP session; per-call ms in out logs
```
Full per-call log: /home/user/eval/native/out/runlog.txt (CLI) and `out/mcp_loan*/` (MCP).

## PyGhidra comparison
Script /home/user/eval/native/tools/pyg.py: **11 lines** (open_program with auto-analysis, count/list functions, decompile one, xrefs to it). `pip install` of the pyghidra wheel from the built Ghidra tree (+ jpype1 from PyPI), run with `GHIDRA_INSTALL_DIR`/`JAVA_HOME`. Result on loan_O0: 23 functions; decompile of `round_half_even_div` byte-identical to REA's; xrefs include the call at 0x1012d3 plus noise (Entry Point EXTERNAL, indirection, data). Wall time 9.3 s (analysis dominates). A GUI-less `analyzeHeadless` + script gives the same. Caveat: a harmless JPype/GLabel property-customization traceback and a deprecation warning for `open_program`.
`objdump -d` (no Ghidra): gives assembly only; `grep 6799eb4f` finds the `cmp` in the stripped license binary instantly but without function naming, string xrefs, decompilation or inlined-table recovery; 249 lines for loan_O2_stripped.

## Is REA's value over plain Ghidra/objdump real?
Real:
1. Zero-script, JSON, stable operations (open, search strings, xrefs, decompile, read-bytes, search by scalar/bytes) and an MCP session where calls cost milliseconds. With PyGhidra you must write/maintain that layer yourself (small for the essentials, larger for paging, error contracts, timeouts, cancellation, process cleanup).
2. Honest coverage/limitation metadata (the partial-callers flag above is the best example), digests and evidence IDs for audit trails - relevant for a bank's reproducibility.
3. Cross-tool glue: `find_xrefs_to_name`, `search-instructions --scalar`, `trace_call_path`, binary hardening/ELF inspectors (no Ghidra required).
Marginal / negative:
1. Every correct answer was ultimately Ghidra decompile output read by an LLM/human; REA adds no semantic recovery (no table/struct typing, no rule extraction, no naming).
2. Output bloat (envelopes, duplicated content, 50 KB dossiers) wastes agent context; 293 tools is a large surface.
3. CLI mode is slow (re-import per call); only MCP/session mode is practical.
4. Installation is heavy and Ghidra/JDK are the user's responsibility (and in this sandbox the official release zip was unreachable).

## Failures / not run (honest list)
- Official Ghidra release download blocked (403, github release assets and ghidra-sre.org); worked around by building from source; Z3 extension excluded.
- No PE/Windows test, no C++/large binary, no `annotate-native-function`/`define-native-data-types` edit tests, no `decompile-all`/`batch_decompile` timing at scale (batch_decompile of 4 functions: 44 ms in-session, 15.7 KB, worked), no IDA/Hopper providers.
- `rb_table` first attempt failed (symbol name given to read-bytes): `invalid_request` - by design.
- One earlier CLI call `search-instructions license_O0 0x6799eb4f` (positional) failed with PARSE_ERROR: my usage error.
