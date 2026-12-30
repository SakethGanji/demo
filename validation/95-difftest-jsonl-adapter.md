# 95 - difftest `jsonl_cmd` adapter (external-program rewrite)

## What was added
- `lite/difftest/driver.py`: adapter `jsonl_cmd`. Original and rewrite are both external commands (`orig.argv`, `rewrite.argv`) run inside the existing unshare sandbox. Cases are fed as JSONL on stdin (batch: one process for all cases; `per_case:true`: one process per request); one response line is read per request with a per-line timeout (`case_timeout`). Crash / early exit / extra output lines / timeout become per-case errors with a reason (rewrite side: DIVERGENT `rewrite_exception` / `rewrite_timeout`; original side: UNRESOLVED).
- `normalize.py`: new rule `dec_numeric` (decimal strings compared numerically; default policy stays exact string). Existing `json_order` (key order) and `float_tol:x` apply to the `resp` field. Every NORMALISED_EQUAL lists the rules it needed.
- `harvest.py`: `.jsonl` case ingest ({id, request, expected?}); `runner.record` cross-checks the fresh original recording against `expected` (`oracle.meta.expected_crosscheck`), the oracle is still the live original.
- `_boot.py` / `sandbox.py` / config key `overlay`: directories copied into a private tmpfs mounted over the same path (the Tryton SQLite DB must be writable; the host copy is never touched).
- `compare.py`: field `resp` for the adapter.
- Tests: `tests/test_difftest_jsonl.py` (generated tiny programs, no Tryton venv; Java case runs only if javac exists), suite `difftest_jsonl` in `tests/run_all.py`. Docs: `docs/DIFFTEST-USAGE.md` section 6 (commands + ledger link).

## Validation on trial 1 (241 cases, original = Tryton venv driver)
Work files (outside repo): `/home/user/eval/trial1/work/{cfg-py.json,cfg-wrong.json,wrong.py,o/}`.
- Record (original twice, sandboxed): 241 cases, `expected_crosscheck` 241 checked / 0 mismatches against `cases.jsonl`. 0 flaky.
- Original used as its own rewrite: **241 of 241 EXACT** (0 divergent, 0 unresolved).
- Seeded wrong rewrite (`wrong.py` wraps the original and perturbs every 7th response: last-digit +1 of the first decimal, bool flipped, error renamed): **34 DIVERGENT, exactly cases 7,14,...,238**, none others; class `resp_numeric_value`.
- Speed: about 6.2-6.6 s per 241-case run inside the sandbox (about 38 cases/s, dominated by Tryton start-up and DB work); record (2 runs) 13 s; replay of the oracle 6.8 s. A JVM batch pays start-up once (sandboxed `java -cp` rewrite verified in the fast test).
- Sandbox flags: `unshare -r -n -m -p --fork --mount-proc`, then `_boot.py`: lo up, all mounts remounted read-only (the venv, driver, jar are readable only), tmpfs `/tmp`, tmpfs overlay over `orig/db` (256 MB), rlimits cpu 600 s / nofile 1024 / no RLIMIT_AS, scrubbed env (TZ=UTC, HOME=/tmp/home). App paths are under `/home/user/eval`, not `/tmp`. Canary: host loopback and external IPs blocked, root write blocked.

## Caveats
- Verdicts say "N of M recorded behaviours reproduced", not equivalence; only the 241 recorded inputs.
- The Java rewrite itself is not part of this task; for the real jar use `rewrite.argv = ["java","-jar","/abs/app.jar"]` and `normalise:["json_order"]` (Java will not emit keys in sorted order). Keep the exact-string decimal policy unless a scale difference is explicitly accepted.
- A rewrite that reads the DB would need its own `overlay`/data; trial 1 rewrites are DB-free by design.
- Batch mode: after a crash/timeout, all later cases are DIVERGENT for that run (the process is gone); use `per_case:true` to isolate a single bad case at the cost of JVM start per case.
