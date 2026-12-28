# Session 2: bulk export + write path (Lite)

New tools (7, registry): native_decompile_all, native_decompile_batch, native_rename, native_set_comment, native_define_type, native_set_signature, native_changes.
Files: lite/lite/bulk.py (229 lines), lite/lite/nativewrite.py (160), tests/s2_bulk_write.py, s2_resume_kill.py, s2_common.py, s2_fixtures/build.py (221 test lines).
Small additive edits to shared files: tools.py (registry names, module map, DOC, REQUIRED, native_changes as LOCAL), test_registry.py (+1 EXPECT row), run_all.py (+2 suites), common.py (text paging fix, see below). Total new code ~390 + ~235 tests/shared (budget 600: ok).

## Behaviour
- Export dir HOME/bulk/<input sha>/src/<address>_<name>.c, index.jsonl (address, name, size, status ok|failed|skipped, sha256, callers, callees, rev). File written atomically (tmp+rename) BEFORE its index line (fsync). Resume = ok entries whose file exists with matching sha256, same name and same ledger revision are skipped; failed ones are retried (retry_failed=true). Torn last index line tolerated. Index compacted to one line per address at the end.
- Runs in the supervised Ghidra worker (daemon -> worker). Verified: SIGKILL of the worker mid-export -> client gets worker_died, rerun resumes (25 done before the kill, 25 resumed, 303 done, 25 files untouched by mtime), no stray processes after daemon-stop.
- Filters: names (regex), ranges ("0xA-0xB,..."), include_library (thunks), user_only (CRT/startup/PLT/init removed by name, section, and "reachable from entry/init arrays but not from main" so it also works on stripped binaries: 322 user functions of 341 on both the unstripped and stripped 320-function fixture). Time budget max_seconds returns a partial result to be continued.
- Result is a small evidence record (counts, directory, index path, first `limit` entries; offset paging). native_decompile_batch returns text of listed functions (from fresh export, else live), paged via next_cursor.
- Writes (rename function/label/global, comment, struct/enum from C, apply type to global, function signature) go to the Lite-managed project copy and are saved there; input file sha256 verified unchanged. Ledger HOME/ledger/<sha>.jsonl (time, tool, address, old, new, input_hash) via native_changes. Addresses outside the program, invalid names, bad C declarations/signatures are refused and not ledgered. Rename/type/comment/signature are visible in later native_decompile, native_dossier and survive worker restart.
- Any write bumps the ledger revision; the next native_decompile_all re-exports everything (old file for a renamed function is removed).

## Tests (added to run_all, both non-slow; need gcc)
- s2_bulk_write: 38 PASS (index schema, 8 KB, resume no-op, stable names/hashes across independent runs, user-only on unstripped and stripped, names/range filters, batch + paging, refusals, rename visible in callee/caller/dossier, struct->`p->x`, enum, comment, ledger content/order/file, original untouched, persistence after restart, orphan check).
- s2_resume_kill: 10 PASS (SIGKILL, resume, mtime untouched, no orphans).
- registry: +7 names added; the suite still reports total 69 vs 62 because the other builder's tools (sql_*, sched_jobs, config_read, ...) are not yet in EXPECT (not mine; no existing assertion weakened).

## Findings / limits
- common.view() text paging measured raw bytes, but bytes_returned counts the JSON-escaped text, so text pages could exceed 8 KB (seen 8426). Fixed with a shrink loop in common.view (only reduces page size).
- pyghidra leaves a "Batch Processing" transaction open; save() fails until it is ended (reused dossier.ready).
- Comments on a function entry use the plate comment (the only kind the decompiler shows there); kind=auto.
- Ghidra types are referenced by plain name (`struct pt *p` is accepted; prefix is stripped). Decompile shows `pt *p`.
- user_only is heuristic: statically linked library code reachable from main stays "user"; not tested on PE/C++ (no MinGW fixture built in these tests).
- native_define_type apply_to creates data only on addresses inside the program; applying types to local variables is not supported.
- Test hook LITE_TEST_BULK_DELAY (only with LITE_TEST) slows the export so the kill test is deterministic.
