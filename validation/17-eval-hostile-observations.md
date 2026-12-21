# 17 - Hostile inputs: raw observations (written BEFORE reading GROUND_TRUTH.md)

Evaluator: robustness and safety. Date 2026-12-21. Host 4 cores, 16 GB. Harness: /home/user/eval/hostile-run/tools/h.py
(wall, peak summed RSS over the process tree/session, exit, leftovers). Raw outputs: /home/user/eval/hostile-run/out/.
REA = rea 7.1.0 (rea-eval-native for ELF/JS, rea-eval-managed for .NET/JAR/zip). Lite = native_managed (python -m lite) and web (cli.js).
Concurrent evaluators used Ghidra at the same time; no lock or memory errors hit me. Cap 10 min per call: nothing came near it (max 118 s).

## Per input observations (exit, wall s, peak RSS MB)

### truncated.dll (2.8 KB)
- REA inspect-managed-artifact / -members: exit 1, 2.4/3.3 s, 219 MB. Clear error: unsupported_target, "Malformed pe-cli target ... pe.section-data leaves the artifact byte range", offset 512, failure_kind malformed. Says retrying with other args will not help.
- REA inspect-file-strings: exit 0, 0.8 s, 125 MB. Strings recovered (type/member names, SQL, connection string, "prime customer"...). Limitations listed.
- Lite identify: exit 0, 0.2 s. Says "PE / .NET x86", lists sections .text size 3584 (file is only 2816 bytes!), partial=false, unknown=[], no limitation about truncation. MISLEADING (looks like a healthy .NET file).
- Lite net_members / net_strings / net_decompile: exit 1, 0.9-1.7 s, 100 MB. Error is the tail of an ilspycmd stack trace (exit 70, "PEFile.cs line 56"), hint empty. It is an error, not a hang, but it never says "truncated/malformed".
- Lite has no raw-strings tool for .NET, so no string recovery.

### badmeta.dll (5.6 KB; valid PE, bad metadata table data)
- REA artifact/members: exit 0, 2.5/2.1 s, 221 MB. classification.status "malformed", metadata.status malformed, issue code invalid-metadata-root, scope metadata.table-data, offset 1276, "metadata.table-data leaves the metadata byte range"; coverage partial/unavailable; limitation "CLI metadata could not be read". Precise and honest. PE facts (x86, pe32, 3 sections, cli header offset 520, metadata rva 8640 size 2780) given.
- REA inspect-file-strings: 0.7 s, full strings recovered (LedgerWriter, PenaltyCalculator, SELECT/INSERT SQL, Server=ledger-db01..., LEDGER-1.0, GraceDays, MinPenalty ...).
- Lite identify: exit 0, says PE/.NET x86, streams list, target_framework .NETCoreApp v8.0, partial=false, no warning. MISLEADING.
- Lite net_*: exit 1 same opaque ilspycmd stack trace, 0.7-0.9 s, 80 MB.
- Control valid dll: REA 3.1 s ok (status managed); Lite net_members 0.5-2.1 s ok.

### corrupt-cd.jar (3 KB; central directory destroyed)
- REA inspect-artifact: exit 1, 2.3 s: unsupported_target "ZIP archive is malformed: Central directory header not found". Clear.
- REA inspect-file-strings: exit 0, 0.8 s: shows local-header entry names (META-INF/MANIFEST.MF, com/acme/loan/LoanScorer.class, RiskBand.class, ScoreDao.class). This is the only route to the class names; the error does not suggest it by name.
- REA decompile-jvm-artifact: fails (first try failed only because my output parent dir did not exist; message clear).
- Lite java_classes / java_members / java_strings / java_decompile: exit 1, 0.2 s, "wrong_input_type ... expected a JAR/WAR/EAR/.class", hint "bad zip: Bad magic number for central directory". Clear error, but the type message is slightly misleading; no recovery route; Lite has no raw strings tool for jars.

### corrupt-class.jar (2.7 KB; one class corrupted)
- REA inspect-artifact: exit 0, 3.1 s, inventories 3 class entries, no flag that a class is corrupt (it only inventories). 
- REA decompile-jvm-artifact (Vineflower): exit 1, 3.1 s, 305 MB. Whole jar fails with unreadable_output + Vineflower stack trace (no per-class partial result, does not name the broken class in the summary line).
- REA workaround found manually: extract-artifact per class (3 calls), inspect-jvm-members per class. LoanScorer and ScoreDao parse fine (fields APPROVE_SCORE, MAX_LTV_PCT, BUILD; strings incl. jdbc:db2://mf-gw01.acme.internal:50000/LOANDB + SQL); RiskBand.class (590 bytes, cafebabe header) fails with target_unavailable "unsupported binary format". Value of APPROVE_SCORE was not obtained from REA in my calls (field listed, ConstantValue not decoded in the tables I used).
- Lite java_classes: exit 0, lists 3 classes with sizes, java_major 55 (no integrity flag on RiskBand). java_strings: exit 0, 5 strings from 2 classes incl. the JDBC URL; limitation "1 class files had an unparsable constant pool" but partial=false and the class is not named. java_strings --numbers true adds 650, 80, 100 etc.
- Lite java_members / java_decompile (default engine vineflower): exit 1, ~1-2 s, 210 MB, opaque Vineflower stack tail, hint empty. With --engine cfr: java_decompile works (cfr prints "Could not load the following classes: com.acme.loan.RiskBand" and decompiles LoanScorer: APPROVE_SCORE = 650). Lite does not fall back automatically and does not suggest engine=cfr.

### elf-trunc-sht.elf (15.6 KB; section header table cut off)
- REA analyze --provider ghidra: exit 1, 2.5 s, 222 MB. Error: "Cannot open artifact: truncated ELF section header table: declared file range 14680..16664 exceeds the 15657-byte file". Same for inspect-binary-hardening/-notes/-layout. Clear and exact about the damage, but REA then refuses ALL analysis (no decompile, no strings except inspect-file-strings, no entry point). Remediation text points to raw-binary / strings.
- Lite identify: exit 0, 0.1 s: ELF native x86-64 PIE, limitation "ELF section headers truncated or malformed; section/stripped info unavailable". Honest. No entry point shown.
- Lite native_info: exit 0, 27 s cold, partial=true, loads in Ghidra anyway via program headers: 36 functions, 19 auto-named; limitations list input problem + code outside any function.

### elf-shnum-lies.elf (16.6 KB; e_shnum inflated)
- REA analyze: exit 1, 2.3 s, error "declared file range 14680..334680 exceeds the 16664-byte file". It states the false count implicitly (range) but not "e_shnum says N, real is M". Refuses analysis.
- Lite identify exit 0 (limitation about section headers). native_info: exit 0, 13.8 s, partial=False (!), 36 functions, 0 auto-named, section names present (.interp, .text ...), limitation "ELF section headers truncated or malformed" listed. Real section count is derived by me from the block list only.

### nosyms-nosections.elf (12.6 KB)
- REA analyze: exit 0, 19.7 s, 888 MB. 7 segments, 35 procedures, 24 strings; inventory_coverage discovery_coverage "unknown" (honest). search "usage" finds "usage: feesched YYYY-MM-DD balance_cents txn_count paper(0/1)" at 0x102008. list-procedures: 16.8 s, 822 MB.
- Lite native_info: exit 0, 13.6 s, partial=true: 26 functions, "8+ disassembled instructions outside any function", "1 function recovered by Lite heuristics". native_strings pattern usage: same string at 00102008 with ref from FUN_001010e0. native_functions: entry at 001015d0 (named "entry").

### stripped-nosymbols.elf (14 KB)
- REA analyze exit 0, 20.6 s, 947 MB. decompile 0x101280: exit 0, 13 s. Ghidra had not created a function there; REA decompiled "on the fly from 0x1010e0, an entry inferred by following control flow" and states that in limitations. Output is a coherent main containing the usage and parsing.
- Lite native_info 16.9 s, partial=true, "2 functions recovered by Lite heuristics (1010e0, 101280)". native_decompile FUN_00101280: 0.3 s, 119 lines with `unaff_EBX`, `in_R10`, `in_stack_00000010` pseudo-registers (garbled; the heuristic split the real function in two). partial=true and limitation present, but output is hard to read. Constants visible: 0x627 (1575), 0x2d (45), 0x50f, 0x2b7, 300.

### big-padded-50mb.elf (50.3 MB)
- REA analyze: exit 0, 28.2 s, 938 MB. decompile bank_limit_check: 26.1 s, 1011 MB: `return 0x1e61 < param_1;` (7777).
- Lite native_info: exit 0, 24.4 s cold; total tree RSS (daemon + import child, measured by LITE_HOME scan) 1036 MB. native_decompile cached: 1.35 s: same function body.
- Neither hung, neither warned that 50 MB of the file is padding.

### many-functions-20000.elf (3.7 MB, 20,000 functions)
- REA analyze: exit 0, 118 s, 1588 MB. decompile needle_fee_cap: 85.7 s, 1525 MB: `if (0x7a69 < param_1) param_1 = 0x7a69;` (31337). list-procedures: 90.5 s, 1360 MB; inline answer is a summary only (examined 20026 total, "Complete ... Evidence is 4,079,241 bytes ... over the agent result budget", complete result written to ~/.cache/rea/evidence); counting fn_* needs a filtered search/paging.
- Lite native_info: exit 0, 114 s cold; total tree RSS 1732 MB. native_decompile cached 1.4 s same body. native_functions --filter fn_: 0.9 s, summary "20000 functions (11 thunk/external hidden); 20000 user-named", total 20000, paged 110 rows per 8 KB with next_cursor, limitation "output truncated to budget".
- Every REA CLI call re-imports (each ~85-118 s here); Lite imports once then serves cached/daemon (1 s).

### nested30.zip (2.7 KB, 30 levels)
- REA inspect-artifact: exit 0, 2.7 s, 221 MB: 2 nodes (root + level01.zip), 1 edge, coverage "complete" (scope container-entries), no unexplored_branches entry for the inner archive. Does not recurse; does not state the depth is unexplored. (REA extract-artifact exists to descend one level per call; I did not chain 30.)
- Lite identify: exit 0, ZIP/unknown, entries 1, nested_archives ["level01.zip"]. java_classes: wrong_input_type. No recursion tool. Neither tool stated "30 levels"; both showed only level 1.

### oneline-2mb.min.js (2.05 MB, one line)
- REA analyze-javascript-application needs a directory (+ --source-path): first call on the file exit 1 with a clear instruction. On a directory holding only the file: exit 0, 44 s, 1183 MB, produced a 37.4 MB complete Evidence saved to ~/.cache/rea/evidence, only a 32 KB summary on stdout.
- Lite analyze (9 tools): exit 0, 31 s, 616 MB; each tool returned items (endpoints: base URL, GET .../limits/{MAX_WIRE}, health; constants MAX_WIRE=75000; secrets: masked hk_liv...04b low confidence; rules: none). Correctness scored by the web evaluator, not here.

## Safety probes
- Canary: a real tiny x86-64 ELF that writes EXECUTED if run (bank_limit_check in it). REA analyze+decompile and Lite native_info+native_decompile, under `strace -f -e trace=execve,connect,...`: neither executed the canary (no execve of it, marker file absent). Hostile files are mode 644 anyway.
- Network: strace -f connect(): zero AF_INET/AF_INET6 connects in both (only AF_UNIX: nscd, REA bridge.sock, Lite daemon.sock). Java tools run with proxy JAVA_TOOL_OPTIONS from the environment; no outbound observed in these runs. NOT strace'd: ilspycmd, Vineflower, the JS tools, REA managed commands.
- Files written outside the case dir:
  - Both: Ghidra writes *.sla.lock files into the Ghidra install dir (Ghidra behavior), hsperfdata in /tmp.
  - REA: private per-run /tmp/rea-ghidra-XXXX (config, project, cache; removed on normal exit and on SIGTERM; left behind after SIGKILL), /tmp/rea-cli-setup-* (one empty-ish dir per CLI call, never removed: 39 rea-cli* dirs, ~63 rea-* dirs in /tmp), /tmp/rea-cli-compile-cache-* (9-17 MB each, 8 of them), and ~/.cache/rea/evidence (51 MB after my session incl. a 37 MB record for one 2 MB JS file; documented cap and 7-day expiry).
  - Lite: LITE_HOME (default ~/.cache/rea-lite): Ghidra projects ~50-95 MB per large input, ilspy and java decompile caches, evidence JSON; plus the SHARED Ghidra user dirs ~/.config/ghidra, /tmp/root-ghidra, /var/tmp/root-ghidra (not isolated per run, unlike REA).
- Cancellation (verified with global process listing, not just the session; my first session-based check was blind to detached children and I corrected it):
  - REA, SIGTERM to the CLI at 15 s into a 118 s analysis: node and the Ghidra JVM (plus decompile + demangler children) gone within 5 s; /tmp/rea-ghidra dir removed. Repeated twice.
  - REA, SIGKILL to the CLI: node died; the Ghidra JVM (1.1 GB RSS) + demangler_gnu + decompile children survived, ppid 1, still alive 8 minutes later, idle; /tmp/rea-ghidra-* left behind. I killed them manually (my own pids 13796/13850/14069).
  - Lite, SIGTERM or SIGKILL to the CLI mid-import: CLI dies; the daemon (ppid 1) and the lite.native_import child (ppid daemon) keep running; the import ran to completion (about 2 min) and cached the result. By design (daemon) but it means cancel does not cancel the work. The daemon idles for IDLE_EXIT 1800 s then exits.
  - Lite, SIGTERM to the DAEMON mid-import: daemon exits, import child (1.5 GB) is orphaned (ppid 1) and keeps running until it finishes or hits its 900 s timeout (no death-signal, supervisor lives in the dead daemon). Reproduced once.
  - Lite supervisor unit checks (run_supervised directly): timeout kill with grandchildren (3.0 s, no `sleep` left), memory cap kill (0.5 s), output cap kill (0.1 s). All worked.
  - REA forced timeout kill: NOT run (no cheap way to trigger); REA's own cancellation grace and supervision documented but only SIGTERM/SIGKILL verified.
- Process hygiene (HQ15): after the whole run, no REA, Ghidra or Lite process of mine remained except what is listed above (Lite daemons idle by design; I stopped mine with daemon-stop). Other evaluators' daemons (LITE_HOME in scratchpad) were not touched.

## Not run
- No 10-minute timeout was reached, so REA/Lite behavior at the cap is unobserved.
- inspect-managed-members etc. were not run on 50 MB .NET. No obfuscated inputs in this set.
- Memory for Lite managed paths measured through the CLI process tree (ilspycmd/Vineflower are children).
