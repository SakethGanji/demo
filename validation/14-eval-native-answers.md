# 14 - NATIVE held-out evaluation: ANSWERS (recorded BEFORE reading GROUND_TRUTH.md)

Evaluator: independent NATIVE evaluator. Date: 2026-12-21. Host: 4 cores / 15 GB, other evaluators running concurrently
(3 Lite daemons + several REA/Ghidra processes were alive at the same time; no OOM/lock error hit; timings are therefore pessimistic).
Blinding: GROUND_TRUTH.md, `src/`, and `data/gen.py` were NOT opened. I looked at `data/*.dat|*.txt` (inputs, not source).
No target binary was executed by either toolset or by me. "Run" questions (A7-A9, B8-B12, C7-C9, D7-D8) were answered by
**static recovery + hand/Python re-implementation of the recovered logic** (not by running the program). This is the same for REA and Lite
(identical Ghidra pseudo-C); it is NOT a dynamic result. Scripts: scratchpad `emu_b.py`, `emu_e.py` (emulators written from the decompile; the batch emulator
reproduced the `ck=5162` that is embedded in `batch_ok.txt`, a useful self-check).

## How the two toolsets were driven
- **REA** = `/home/user/morluto/rea-eval-native` in **MCP session mode** (`rea --mcp`, my stdio client `rs.mjs`; best case per instructions). Provider Ghidra 12.2 (self-built "12.2_DEV"),
  JDK 25. Tools used: `open_binary`, `list_procedures`, `procedure_pseudo_code`, `batch_decompile`, `read_bytes`, `list_strings`, `search_procedures`, `search_instructions`, `find_xrefs_to_name`, `match_native_functions`.
- **Lite** = `/home/user/demo/lite-prototype/native_managed` CLI (`python -m lite <tool>`), persistent PyGhidra daemon, tools `native_info/functions/decompile/xrefs/strings/find_constant/read_bytes`.
- Targets: primary = `*_O2_stripped` of each program; controls = `feesched_O0`, `accts_O0`; variants tested: `feesched_O2_static`, `feesched_O0` vs `O2` vs `O2_stripped` (multi-binary).
- Timing: REA numbers are per call inside a session. Each fresh `open_binary` costs 0.5-4.5 s and the FIRST analysis-bound call costs 12-19 s (Ghidra import+analysis, repeated per session; not cached across sessions); later calls 10-120 ms. Lite: first touch of a binary 11-27 s (import, 67 s for the static binary), later calls 0.1-0.5 s (cached by SHA-256).
- Bytes = bytes of the raw tool result as received (MCP: JSON text incl. duplicated structuredContent; Lite: stdout JSON).

### Tool bugs / frictions found while driving (both sides)
1. **Lite default `LITE_HOME` (~/.cache/rea-lite, HOME=/root) failed**: `ghidra_import_failed ... NamingUtilities.checkName ... GhidraURL.checkValidProjectPath` (Ghidra rejects the project path; a dot-prefixed directory is the likely trigger). Worked with `LITE_HOME` at a non-dot path. The README's recommended `export LITE_HOME=~/.cache/rea-lite` is therefore not safe on every host; the error message itself is truncated and unhelpful ("hint": "").
2. **Lite `native_decompile` cannot decompile code that is neither a Ghidra function nor one of its "recovered" functions**: `not_in_function` for 4 of 6 virtual-method bodies of `accts_O2_stripped` (0x101570, 0x101580, 0x1015f0, 0x101600). Workaround = `native_read_bytes` of the machine code and hand-decoding (`b8 36 01 00 00 c3` = `mov eax,0x136; ret`). REA's `procedure_pseudo_code` decompiled all of them on the fly with an explicit "No Ghidra function contains 0x...; on-the-fly decompilation from inferred entry" limitation.
3. **Lite name resolution is silently ambiguous** (C++): `native_decompile accts_O0 monthlyFee` returned one of three `monthlyFee` methods (0x101798) with no ambiguity warning; `Premium::monthlyFee` -> `symbol_not_found`; `native_functions` drops the class namespace (`monthlyFee`,`monthlyFee`,`monthlyFee`). REA lists `Checking::monthlyFee`, `Savings::...`, `Premium::...`.
4. **REA stripped -O2**: `list_procedures` omits `main` (Ghidra never created it); only `entry`, whose decompile shows `__libc_start_main(&LAB_001010e0,...)`; the operator must follow that to `procedure_pseudo_code 0x1010e0` (shown as `UndefinedFunction_001010e0`). One extra call and one inference step every time. REA states this in the limitations text. Lite finds and flags it (`recovered: true`, listed in `native_functions`, "2 functions were recovered by Lite heuristics").
5. **REA `batch_decompile` with 6 functions returned only an `inspect_analysis_view` summary** (20.7 KB, no pseudo-code); with 1-2 functions it returned full text (35 KB). I fell back to 6 single `procedure_pseudo_code` calls (7.4 KB each, ~100-byte payload). Paging via `inspect_analysis_view` would have been the documented path (not used: budget).
6. REA `read_bytes` returns hex only (decode by hand); no name->address for stripped data; `find_xrefs_to_name k_0` -> `name_not_found` (decompiler-local label). Lite `native_read_bytes k_0` same failure; both needed the raw address from the decompile (`0x1020c0`).
7. Lite `native_read_bytes` says "relocations/runtime patching not applied" yet the vtable pointers it returned were already relocated values; harmless but the limitation text is misleading.

## Call log per program (what I actually ran)

### Program A: feesched
| Toolset | Target | Calls (tool: s, bytes) | Total |
|---|---|---|---|
| REA | O2_stripped | 1 open_binary 4.5s/0.6KB; 2 list_procedures 17.6s/22.9KB; 3 procedure_pseudo_code entry 16.1s*/7.1KB; 4 procedure_pseudo_code 0x1010e0 (main) 18.0s*/18.1KB; 5 procedure_pseudo_code 0x1016c0 16.3s*/7.3KB; 6 read_bytes 0x1020c0 12.4s*/6.7KB | 6 calls, 62.8 KB, ~85 s measured (~25 s in one persistent session; * = included re-analysis because each of my scripts opened a fresh session) |
| REA | O0 control | open 3.6s; list_procedures 16.5s/28.7KB; batch_decompile(8 fns) 19.0s/28.4KB | 3 calls, 57.7 KB, ~39 s |
| REA | O2_static | open 2.8s; search_procedures "main" 47.4s/11.1KB; procedure_pseudo_code main 0.1s/17.3KB | 3 calls, 29 KB, ~50 s |
| Lite | O2_stripped | 1 native_info 27.1s/4.9KB (first touch, import); 2 native_functions 0.2s/2.5KB; 3 native_decompile 0x1010e0 0.4s/6.8KB; 4 native_decompile 0x1016c0 0.1s/2.2KB; 5 native_read_bytes 0x1020c0 fmt '<i' 0.1s/2.2KB; (native_strings 0.1s/9.3KB, native_decompile 0x101280 0.2s/5.3KB not needed) | 5 calls, 18.6 KB, ~28 s |
| Lite | O0 control | native_functions 15.9s/2.9KB; decompile main 0.2/3.5KB; maint_fee 1.7KB; txn_fee 1.7KB; add_bdays 2.0KB; is_holiday 1.9KB; read_bytes HOL fmt '<ii' x4 0.2s/1.6KB (typed rows (1,1)(7,4)(11,11)(12,25)); xrefs add_bdays 1.5KB | 9 calls, ~17 KB, ~17 s |
| Lite | O2_static | native_info 67.4s/5.0KB; native_functions --filter main 0.3s/2.6KB; native_decompile main 0.3s/6.8KB | 3 calls, 14 KB, ~68 s |

### Program B: ebcdic (O2_stripped)
- REA: open 3.2s/0.6KB; list_procedures 16.6s/24.3KB; procedure_pseudo_code entry 0.06s/7.1KB; list_strings 0.03s/22.4KB; batch_decompile [0x101100,0x101610] 12.0s/35.3KB => 5 calls, 89.7 KB, ~32 s (persistent session ~20 s).
- Lite: native_functions 16.7s/2.8KB (5 "recovered" functions listed, main = 0x101100); native_decompile 0x101100 0.3s/6.5KB; native_decompile 0x101610 0.2s/2.3KB => 3 calls, 11.6 KB, ~17 s. (I also decompiled the 4 other recovered fragments, 18 KB, not needed.)

### Program C: batchsm (O2_stripped)
- REA: open; list_procedures 16.0s/28.1KB; entry 0.1s/7.1KB; list_strings 0.03s/22.5KB; batch_decompile [0x101160] 12.3s/29.5KB => 5 calls, 88 KB, ~32 s.
- Lite: native_functions 15.5s/2.1KB; native_decompile 0x101160 0.2s/5.3KB => 2 calls, 7.4 KB, ~16 s. (native_strings --pattern 0.1s/2.3KB used for messages.)

### Program D: accts (O2_stripped, C++)
- REA: open; list_procedures 15.0s/32.5KB; entry 0.04s/7.1KB; list_strings 0.02s/27.5KB (class-name strings 7Account/8Checking/7Savings/7Premium); batch_decompile main + 5 small fns 12.4s/38.7KB; read_bytes 0x103c30 len 304 (vtables+typeinfo) 17.2s*/7.7KB; batch_decompile 6 vtable slots -> summary only 19.4s*/20.7KB (unusable); 6 x procedure_pseudo_code 0.015s each/7.4KB each = 44.5KB; read_bytes 0x102000 28 ms/6.6KB => 15 calls, ~186 KB (11 calls / ~120 KB if the failed batch and strings are skipped), ~50 s.
- Lite: native_functions 17.0s/3.5KB; native_decompile 0x101190 (main) 0.2s/4.7KB; native_read_bytes 0x103c30 fmt '<Q' x38 0.2s/3.7KB; native_decompile 0x101550, 0x1015d0, 0x1015a0 (1.9 KB each); 4 failed decompiles (172 B each: not_in_function); native_read_bytes 0x101570 / 0x1015f0 / 0x102000 (1.7-1.8KB each, raw hex of machine code + string table) => 14 calls (4 of them errors), ~33 KB, ~19 s.
- O0 control (both): REA list_procedures 16.4s/61.1KB (Class::method names); Lite native_functions 15.5s/7.7KB (namespace dropped).

### Multi-binary (feesched O0 vs O2 vs O2_stripped)
- REA: list_procedures x3 (28.7/23.4/22.9 KB, 10-15 s each) + match_native_functions x2 (145.6 KB / 152.1 KB, 20-44 ms).
  O0 vs O2 (unstripped): matched 17 / only_left 30 / only_right 18; non-trivial named matches = `days_in_month`, `main` (+CRT stubs). `maint_fee`, `txn_fee`, `is_leap`, `dow`, `is_bday`, `add_bdays`, ... are `only_left` (inlined in O2). Reason text: "does not establish unchanged code or semantic equivalence"; `source_coverage: partial`.
  O0 vs O2_stripped: matched 8 (only CRT/imports), 0 user functions. => cannot say which function is "the same" across a stripped O2 build.
- Both: constant anchor. `search_instructions --scalar 0x2b7` (REA: O0 -> maint_fee@0x10158b; O2_stripped -> two hits, procedure=null) vs `native_find_constant 0x2b7` (Lite: O0 -> maint_fee; O2_stripped -> FUN_00101280 (a Lite-recovered function), plus a `.symtab` data hit flagged kind=data32le). Lite names the containing function for the stripped build; REA gives only addresses (procedure null because Ghidra has no function there). 
- Lite has no function-matching tool at all.

## ANSWERS (identical conclusions unless a tool difference is noted). Numbers in [] = calls on the cold-start path for that question per toolset (REA/Lite), see logs above.

### A. feesched  (primary O2_stripped; O0 control where noted)
- **NQ-A1** [REA 4, Lite 2] Maintenance fee by balance (cents): balance < 100000 -> 1295 (0x50f); 100000 <= balance < 500000 -> 695 (0x2b7); balance >= 500000 -> 0. Same in REA and Lite (both read `maint_fee` / inlined compare chain).
- **NQ-A2** [4/2] Per-transaction fee: first 8 transactions free; each transaction above 8 costs 45 cents (txn-8)*45, capped at 1575 cents (0x627, reached at 43 txns). Paper statements: flat +300 cents (separate line item in the total, not in the txn figure).
- **NQ-A3** [4/2; +3/+3 for O0 control] Cap: transaction fee capped at 1575. Overall ceiling: at -O2 **no total ceiling is present in the code** (the compiler removed it: max reachable total = 1295+1575+300 = 3170). At -O0 `main` clamps the total with `if (4000 < total) total = 4000`. Answer: overall ceiling 4000 cents (visible in O0; unreachable/dead in O2). Needed the O0 control to see it; O2_stripped alone would say "no overall ceiling" (wrong or partial).
- **NQ-A4** [4/2; O0: +Lite read_bytes] Holidays (fixed, no weekend shifting): Jan 1, Jul 4, Nov 11, Dec 25. O2: constants in the compare chain (month 1/day 1, 7/4, 0xb/0xb, 0xc/0x19). O0: `HOL` table; Lite decoded it in one typed call (rows (1,1),(7,4),(11,11),(12,25)); REA gives hex only. Weekends (Sat/Sun) are also non-business days.
- **NQ-A5** [as A3] Grace = 3 business days (counted from the input date, skipping Sat/Sun and the 4 holidays). Function: at -O0 `add_bdays(date, 3)` (called from main; helpers `next_day`, `is_bday`, `is_holiday`); at -O2 it is **inlined into main** (no separate function; stripped = anonymous `FUN_001010e0`/`FUN_00101280`).
- **NQ-A6** [4/2] Monthly fee `charge_date` = the **last business day of the month of the input date** (last calendar day walked backwards past weekends/holidays), not the input date. (O0 `last_bday_of_month`.)
- **NQ-A7** `feesched 2024-02-27 250000 12 1` (static derivation, not run): charge_date=2024-02-29, late_cutoff=2024-03-01, maint=695 txn=180 total=1175.
- **NQ-A8** `feesched 2023-12-22 50000 30 0`: charge_date=2023-12-29; late_cutoff=2023-12-28 (3 business days after 12-22, skipping Dec 25 holiday: 26, 27, 28) -- note: earlier than charge_date; maint=1295 txn=990 total=2285.
- **NQ-A9** 100 txns, balance 120000, paper: maint 695 + txn 1575 (capped) + paper 300 = **2570** (below the 4000 ceiling).
- **NQ-A10** [4/2] Exit 0 on success (stdout lines `charge_date=`, `late_cutoff=`, `maint= txn= total=`); exit 64 (0x40) with stderr `usage: feesched YYYY-MM-DD balance_cents txn_count paper(0/1)` when argc != 5; exit 65 (0x41) with stderr `bad date` when sscanf != 3, month not 1..12, day < 1 or > days_in_month. Balance/txn/paper are not validated (strtol/atol, garbage -> 0).
- **NQ-A11** [5/3] Leap: `(y%4==0 && y%100!=0) || y%400==0` (O0 `is_leap`; at O2 `days_in_month` has the magic-multiply form of the same test, Feb=29). Weekday: Sakamoto's algorithm, `y -= (m<3); dow = (y + y/4 - y/100 + y/400 + T[m-1] + d) % 7`, table T = {0,3,2,5,0,3,5,1,4,6,2,4} (read from 0x1020c0 by both), 0=Sunday; business day = dow not in {0,6} and not a holiday. Days-in-month table {31,28,31,30,...} read from 0x102100 (Lite typed; REA would need hex).

### B. ebcdic  (O2_stripped; decompile identical in REA/Lite)
- **NQ-B1** [4/2] Record length 34 bytes (fread 0x22; a final partial record is an error). Layout: acct 8 bytes @0 (EBCDIC text), name 16 bytes @8 (EBCDIC, space padded), amount 5 bytes @24 (packed decimal: 9 digits + sign nibble = cents), type 2 bytes @29 (EBCDIC), branch 3 bytes @31 (EBCDIC).
- **NQ-B2** EBCDIC (cp037-like): digits 0xF0-0xF9; letters A-I 0xC1-0xC9, J-R 0xD1-0xD9, S-Z 0xE2-0xE9 (upper case only), space 0x40, '.' 0x4B, anything else -> '?'. Translation done by `FUN_00101610` per byte.
- **NQ-B3** Packed amount: bytes processed as BCD; high nibble of every byte and low nibble of the first 4 bytes must be 0-9 (a byte > 0x9F or a low digit nibble > 9 -> rc 3). Last byte low nibble is the sign: 0xD = negative, 0xC or 0xF = positive; any other -> rc 4. (The sign is then effectively overridden by the transaction type, see B5.)
- **NQ-B4** Valid types: DP, WD, FE, IN (else rc 6 `rec N: bad type XX`).
- **NQ-B5** Debits (negative in net): WD and FE. DP and IN count positive. The amount used is the absolute value of the packed amount.
- **NQ-B6** HIGH flag when the absolute amount > 9,999,999 cents (>= 100,000.00); printed as ` HIGH` after br=; also counted in `high=`.
- **NQ-B7** Exit codes: 0 OK; 3 bad packed digit nibble / high-nibble; 4 bad packed sign nibble; 5 short (partial) record; 6 bad type; 64 (0x40) usage (argc != 2); 66 (0x42) cannot open file. Messages on stderr: `short record %d`, `rec %d: bad packed field rc=%d`, `rec %d: bad type %s`, `usage: ebcdic file`.
- **NQ-B8** recs_good.dat (static emulation): `records=5 net=212155.74 high=1`.
- **NQ-B9** Record 2 (0-based, as the program numbers them): `2 acct=20077001 name=NAKAMURA HIRO amt=99999.99 type=IN br=220`. (If "record 2" is 1-based: `1 acct=10004522 name=OKONKWO JAMES amt=300.00 type=WD br=014`.)
- **NQ-B10** recs_baddigit.dat: exit 3 (`rec 2: bad packed field rc=3`): record 2's amount field contains a non-digit nibble (0x1A). 2 records (index 0 and 1) are printed before the failure; no summary line.
- **NQ-B11** recs_short.dat (190 = 5*34 + 20 bytes): 5 records print, then `short record 5`, exit 5.
- **NQ-B12** recs_badsign.dat: by the recovered logic **exit 3, not 4**: the corrupt packed field's last byte is 0xAB; its high nibble 0xA (> 9) trips the digit check (`0x9f < byte`) before the sign test. Message `rec 1: bad packed field rc=3`, 1 record printed. (A field with valid digits and a bad sign nibble would give 4.) Static derivation, not run.

### C. batchsm  (O2_stripped)
- **NQ-C1** [4/2] Text lines, '|' delimited, ASCII; LF or CRLF; blank lines ignored; line buffer 128. `H|<batch id>|<date>` header; `D|<acct>|<amount>` detail (amount = decimal integer after the 2nd '|'); `T|<count>|<hash>|<ck hex>` trailer (sscanf `T|%ld|%ld|%x`). Anything else -> malformed.
- **NQ-C2** Three states: 0 = start (no header), 1 = header seen (details accepted), 2 = trailer seen (done; any further non-blank line is an error). Final accept only in state 2.
- **NQ-C3** 16-bit rolling checksum, seed 0x5A17: `ck = ((ck * 33) ^ byte) & 0xFFFF` over every byte of each D line (whole line text incl. leading `D|` and the `|` separators, excluding the newline); header/trailer are not included; order-sensitive; printed `%04x`.
- **NQ-C4** Hash total = sum (signed long, `strtol`) of the amount field of all D lines; compared with the trailer's second numeric field. Example batch_ok: 12500+7550+100 = 20150.
- **NQ-C5** Exit codes: 0 OK; 10 (0x0a) missing trailer at EOF, or trailer in the wrong state; 11 duplicate header; 12 detail before header; 13 trailer count mismatch; 14 hash total mismatch; 15 checksum mismatch; 16 (0x10) data after trailer (`data after trailer` on stderr); 17 (0x11) malformed/unknown record (bad D, bad T, unknown type); 18 (0x12) empty file (no non-blank line); 64 usage; 66 cannot open. (`missing trailer` also on stderr.)
- **NQ-C6** Trailer checks, in order: count (13), then hash total (14), then checksum (15); first failure wins.
- **NQ-C7** batch_ok.txt: stdout `OK count=3 hash=20150 ck=5162`, exit 0.
- **NQ-C8** batch_reordered.txt: exit 15 (checksum mismatch). Count 3 and hash 20150 still pass (same multiset), but the checksum folds the bytes in order, so swapping two details changes it.
- **NQ-C9** (static emulation, not run) cksum 15; count 13; dethdr 12; duphdr 11; empty 18; hash 14; nohdr 12; notrailer 10; ok 0; reordered 15; trailing 16; unknown 17.
- **NQ-C10** The scan is line-by-line and fails on the first bad line: nohdr's first line is a `D` in state 0, which exits 12 (detail before header) immediately; the trailer (which would give 10, trailer out of state) is never reached.
- **NQ-C11** No. Header + details but no trailer ends in state 1 -> `missing trailer`, exit 10.

### D. accts (C++)  (O2_stripped; O0 control for names)
- **NQ-D1** [REA ~7, Lite ~4 (hex)] Account (abstract base, virtual dtor + virtual fee/rate/name) <- Checking, Savings; **Premium derives from Checking** (RTTI: typeinfo 0x103d18 base pointer -> 0x103ce8 Checking; Checking and Savings base -> 0x103cd8 Account). Class-name strings `7Account`, `8Checking`, `7Savings`, `7Premium` at 0x102058..0x102088. O0 symbols confirm Checking/Savings/Premium each define `monthlyFee`, `annualRateBps`, `kind` (REA shows `Class::method`; Lite drops the class).
- **NQ-D2** Checking: monthly fee 800 if balance < 150000 else 0; annual rate 5 bp; kind string "CHK".
- **NQ-D3** Savings: monthly fee 0; annual rate 125 bp if balance < 1,000,000 else 275 bp (tiered); kind "SAV".
- **NQ-D4** Premium: monthly fee 1500 if balance < 150000 else 1100; annual rate 310 bp; kind "PRM".
- **NQ-D5** interest = (days * balance * rate_bp) / 3,650,000 (0x37b1d0; 365-day year, bp/10000), integer division (truncation) in 64-bit; fee is the virtual monthlyFee; output `%s %s fee=%ld int=%ld`, then `total_fee=%ld total_int=%ld`.
- **NQ-D6** argv groups of 4: `kind id balance days`; kind 'C' -> Checking, 'S' -> Savings, 'P' -> Premium; other -> stderr `bad kind %s`, exit 65 (0x41); argc < 5 or (argc-1)%4 != 0 -> `usage`, exit 64.
- **NQ-D7** (static) `CHK CHK0000001 fee=800 int=4` / `SAV SAV0000001 fee=0 int=27500` / `PRM PRM0000001 fee=1100 int=526` / `total_fee=1900 total_int=28030`.
- **NQ-D8** Premium, balance 100000, 10 days: fee 1500, interest 84 (10*100000*310/3650000 = 84.9 truncated).
- **NQ-D9** ID is copied with `strncpy(dst, src, 11)` into a 12-byte field NUL-terminated at index 11: max 11 characters; longer IDs silently truncated (no error).
- **NQ-D10** vtables in `.data.rel.ro` (stripped build: vptr values 0x103c40 Checking, 0x103c78 Savings, 0x103cb0 Premium; vtable base = vptr-16; slots +0 dtor, +8 deleting dtor, +0x10 monthlyFee, +0x18 rate, +0x20 kind); typeinfo objects at 0x103cd8 (Account), 0x103ce8 (Checking), 0x103d00 (Savings), 0x103d18 (Premium) with the `N<len><name>` strings in `.rodata` (0x102058...); an Account vtable at 0x103d40 (abstract slots) is only installed transiently by the base constructor. Stripped, none of this is labelled; it is found by following `*obj = &vtable` stores in `main`.

## Cross-cutting observations recorded before scoring
- Both toolsets deliver the same Ghidra decompiler text; correctness differences can only come from (a) recovery of code Ghidra missed, (b) data/table reading, (c) naming, (d) how many calls/bytes the operator needs.
- REA per-answer payload overhead: 6.6-7.6 KB envelope for a 100-byte answer (`read_bytes`, small `procedure_pseudo_code`); Lite 1.7-2.4 KB.
- Evidence fields seen: REA = evidence_id, provider name+version, subject sha256, analysis_profile (incl. producer version, sources hash), limitations (5-23 strings), relationship_coverage; no explicit `command` string. Lite = id, engine+version, input path/sha256/size, `command` array, params, limitations, `partial`, `unknown`, `raw_output` file; partial=true is set when code lies outside any function.
- Processes: after my runs, my REA MCP sessions all exited (client `close()`); my Lite daemon (LITE_HOME in scratchpad) remained resident (~600 MB RSS) by design until `daemon-stop`. No target was executed.
