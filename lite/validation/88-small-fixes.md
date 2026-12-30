# 88: three small fixes (py_disasm control-flow view, names never masked, test-runner death)

Date 2026-12-30. Fixtures are generated at run time; no secret-shaped literal is stored.

## 1. `py_disasm function=NAME`: annotated basic-block / branch view

New `lite/pyflow.py` (standalone, no lite imports). For the named function: basic blocks with jump targets and `true/false/body/exhausted` edges; conditions as `compare(left, op, right)` with constants and
module-level collections resolved (`compare(country, in, EU=['DE', 'FR', 'ES'])`); `return` / `raise` with the values they carry; `for x in <iterable>`, loop headers with their back-edges; exception handlers
(`except ValueError`, cleanup handlers) and which blocks they cover; decorator route paths resolved through module constants (`@app.get(PREFIX + "/items/{id}")` -> `GET /api/items/{id}`). `kind=collections`
returns every module-level list/set/dict/tuple/frozenset resolved to values. String values go through the shared masker (names never masked); the old opcode listing is appended under the block view.
CPython 3.13: complete. 3.11/3.12: the matching interpreter runs `pyflow.py` on the pyc data (marshal only), result carries `pyd.flow_best_effort`; without that interpreter: `pyd.flow_unavailable`.
Tests: `tests/test_small_fixes.py` (pyc generated per version at run time: 3.13/3.12/3.11, 8 checks each, plus a masking check and a structured-error check).

## 2. Names are never masked (deploy_graph, dockerfile_read, helm_read, hcl_read, ci_read)

Root cause: the tools put key names into free text (conflict messages, joined key lists such as `db-password,smtp-token`); Layer 2 (strict policy / value-found-secret scrub) treats any such string as a value, and a
weak secret value such as `password` also matched inside names. Fix at the root: `masking.note_name()` registers names for the call; `scrub_output` holds registered names out of every pass (strict, shape,
secret-value scrub) and restores them; names equal to a value found secret in the same call are not protected. `deploy_common.sev()` registers every name-valued result field and `deploy_graph.S()` registers the
names quoted in a conflict. Tests: conflict message naming Secret keys `DB_PASSWORD` / `API_TOKEN` / `db-password` / `smtp-token` in standard and strict mode, a secret value `password` next to key `db-password`,
and name checks for the other four readers; secret values are absent in all of them.

## 3. `tests/run_all.py` dying at `supervision_matrix`

Findings (honest): the suite does not kill the runner. `supervision_matrix` passes 27/27 alone, after `mcp_smoke`, and after `baseline_selftest` + `mcp_smoke` (three controlled runs here, each exit 0, runner
wrapped in a parent that reports its exit status). Every signal the matrix sends is scoped to processes carrying its own unique `LITE_HOME` / `LT_MARK` / `lt-*` comm names (read from the code); the machine had no
OOM (memory cgroup `oom_kill 0`, `failcnt 0`), pids limit not reached (peak 462 of 30294). The earlier deaths (`final3..5.log`: cut off right after `mcp_smoke`, no table, no exit message) are therefore consistent
with an external kill of the launching tool call's process group / cgroup, not with a suite. I did not move the runner out of that cgroup (the sandbox refused changing cgroups).
Mitigation, so the next death is never silent: `run_all.py` logs any SIGTERM/SIGINT/SIGHUP/SIGQUIT with the suite and process context, rewrites `--json` after every suite plus `FILE.state`
(`running | complete | killed by SIGNAL`), and `--resume` keeps suites that already passed in that file. See the full-suite result in the report.

## Full-suite result

`setsid nohup /home/user/tools/pyg-venv/bin/python tests/run_all.py --json /home/user/eval/final/final6.json` (log `/home/user/eval/final/final6.log`): one invocation, about 25 minutes, 36 suites run, all ok, 0 failures
(known baseline rows unchanged: M10 Java in baseline_selftest, K2_crtfree_clang in native_pe_eval), 1 skipped (`descriptors_crosscheck_net`: `dnfile` not installed). `supervision_matrix` 27/27, new `small_fixes` 40 checks.

## Size

Added lines: `lite/pyflow.py` 405 (new), `pydisasm.py` +58, `masking.py` +58, `deploy_common.py` +18, `deploy_graph.py` +3 = 542 source lines; tests `test_small_fixes.py` 150 (new), `run_all.py` +35. Over the ~400 target, mostly pyflow.
