# 20 - Spike: can a small Python supervision layer give Lite REA-equivalent process safety? (Linux)

Date: 2026-12-21. Code: `/home/user/demo/lite-prototype-spikes/supervision/native_managed/` (copy of the prototype; originals untouched).
New: `lite/sup.py` (supervision core), `lite/daemon.py` (rewritten front daemon), `lite/worker.py` (killable Ghidra worker).
Tests: `tests/supervision_matrix.py` (Lite, 27 rows), `tests/rea_matrix.py` (REA), `tests/owner.py`, results `tests/matrix_results.json`.
Environment: Linux 6.18, 4 cores, Python 3.13, Ghidra 12.2 + JDK 25, ilspycmd 8.2, Vineflower 1.11.1. Run as root; the synthetic and managed rows were re-run as uid 65534 (see section 6).

## 1. Pre-registered question and success criteria (verbatim)

PRE-REGISTERED QUESTION: can a Python supervision layer for Lite, on Linux, reach REA-equivalent safety in a small amount of code? SUCCESS CRITERIA: (1) <= 800 lines of non-test code for the supervision layer; (2) zero orphaned processes across a test matrix of >= 15 scenarios; (3) every scenario cleaned up within 10 s; (4) hard resource limits (memory, wall time, output size) enforced and reported honestly; (5) REA's concrete failure modes are each covered: SIGTERM and SIGKILL of the CLI; SIGTERM and SIGKILL of the daemon mid-import; child that ignores SIGTERM; child that forks grandchildren which reparent; client disconnect mid-call; timeout mid-call; a second Lite instance starting after a crash (orphan reaper); PID reuse (simulate a stale pid file pointing to an unrelated process: the reaper must NOT kill it); zombie; cancellation during final cleanup; partial failures (one child fails while others run); concurrent calls.

## 2. Verdict: FEASIBLE WITH CAVEATS (Linux only)

All five criteria are met on Linux, with one criterion (4) met only with a stated weakness. The design is ~640 lines (550 without blanks and comments), about 40x smaller than REA's 26K, and it closes every gap the hostile evaluation found (daemon SIGTERM/SIGKILL orphan, CLI kill not cancelling, uncancellable Ghidra call) plus REA's own SIGKILL leak. The caveats are real and listed in sections 5 and 6; the biggest are: memory limits are sampled (overshoot), one known escape (a child that wipes its environment AND survives the death of both owner and guard), and everything outside Linux is unproven. It is not equivalent to REA in breadth of edge-case handling (REA has ~25 lifecycle test files for cases like unreadable `/proc` environ and PID-table races that I did not exercise). It is equivalent in the failure modes that were actually observed and pre-registered.

## 3. Design (what the 640 lines do)

```
owner (CLI or front daemon) --Popen on one immortal spawner thread, new session--> GUARD --Popen--> command (+ its descendants)
```
- **Guard** (`python -m lite.sup guard`, ~150 lines): session leader, `PR_SET_CHILD_SUBREAPER` (double-forked and setsid'd orphans come to it), `PR_SET_PDEATHSIG=SIGTERM` toward the owner (owner dies by any signal incl. SIGKILL -> kernel signals the guard -> guard kills its tree). The command has `PDEATHSIG=SIGKILL` toward the guard, so a SIGKILLed guard cannot leave its direct child. Guard enforces wall time, tree RSS (100 ms polling), stdout+stderr bytes, optional output-directory bytes; kernel rlimits (CORE=0, optional FSIZE/CPU/AS) are a backstop. Cancel signals during cleanup are ignored (idempotent). Result (rc, reason, peak RSS, stragglers killed, cleanup seconds, processes it could NOT kill) is written to disk.
- **Identity and kill** (~70 lines): every process carries `LITE_RUNS=<chain of run ids>` (ownership token, nests across worker -> import child). Signals only go through `pidfd_open` + start-time recheck from `/proc/<pid>/stat` (kernel-pinned identity, so a recycled PID cannot be hit), after `SIGSTOP` freeze so nothing forks during cleanup, repeated until a rescan is empty. No process group is ever signalled (so mixed groups are safe by construction).
- **Reaper** (~25 lines): registry record per run (owner pid + owner start time). On daemon start, for each record whose owner is dead (pid gone or start time differs), kill only processes carrying that run's token. It never signals a pid from a file.
- **Owner side** (~100 lines): `Run` (start/wait/cancel, owner-side sweep as fallback if the guard dies or hangs), spawner thread (`PDEATHSIG` fires when the forking *thread* exits; measured below), `allowed_path` policy helper.
- **Killable Ghidra worker** (`daemon.py` 203 + `worker.py` 45): the old daemon body (JVM + open programs) is now a guarded child of a JVM-free front daemon. The front daemon proxies calls, watches the client socket (disconnect = cancel) and a per-call deadline, and answers either by killing the worker (JVM included) and restarting it lazily. Cancelling an uncancellable JVM call therefore costs a restart: measured **13 s** (JVM start + reopening the cached program) versus 0.2 s for a warm call. No in-JVM state is preserved; the on-disk project cache is.

### Line counts (criterion 1)
| file | lines (`wc -l`) | non-blank, non-comment |
|---|---|---|
| `lite/sup.py` | 394 | |
| `lite/daemon.py` (replaces the old 115-line daemon) | 203 | |
| `lite/worker.py` | 45 | |
| **total supervision layer** | **642** | **552** |
| edits to `common.py` (old `run_supervised` replaced by a 12-line wrapper) / `managed.py` | ~55 changed / 4 changed | |
Tests, not counted: `supervision_matrix.py` + `rea_matrix.py` + `owner.py` = 598 lines. Criterion 1 (<= 800): **MET** (642 even counting the front daemon and worker).

## 4. Scenario matrix (Lite, 27 rows; every row run once in the final full run; all real engines unless marked synthetic)

"Orphans" = processes of that scenario still alive (or zombies) after the work should be gone and after the daemon is stopped, found by a per-scenario `LITE_HOME` environment marker or unique process names (never a global ps). "Seconds" = from the kill/trigger to a verified-empty process table (S4a is 5.05 s by design: 5 s SIGTERM grace for a child that ignores SIGTERM).

| # | Scenario | Expected | Observed | Orphans | Seconds | REA (this session) |
|---|---|---|---|---|---|---|
| G1 | SIGTERM to CLI mid-import of many-functions-20000 (1.5 GB import) | import cancelled; daemon survives, serves next call | work gone, daemon alive, next call OK | 0 | 0.49 | R1: SIGTERM clean in 0.8 s (2 procs), no tmp dir left |
| G2 | SIGKILL to CLI mid-import | daemon sees closed socket, cancels | work gone | 0 | 0.48 | R2: **JVM (java) survives, ppid 1, idle; `/tmp/rea-ghidra-*` left** (reproduced twice) |
| G3 | SIGTERM to Lite daemon mid-import | worker, import child, JVM die | all gone | 0 | 0.44 | n/a (no daemon) |
| G4 | SIGKILL to Lite daemon mid-import | pdeathsig chain kills everything | all gone | 0 | 0.11 | n/a |
| G5 | client disconnect (clean socket close) mid-import | cancel + kill worker | gone 0.35 s after close | 0 | 0.35 | n/a (CLI is one-shot) |
| G6 | 12 s call deadline mid-import | structured `call_timeout`, next call works | `call_timeout` at 12.7 s total; next call OK | 0 | 0.01 | no per-call Ghidra deadline in the CLI |
| G7 | uncancellable call inside the JVM (`Thread.sleep` 10 min via test hook) with 5 s deadline | worker killed, restarted | `call_timeout` in 5.5 s; next call (cached program) OK | 0 | 0.02 | n/a |
| G8 | SIGKILL of every Lite process mid-import, then a second instance starts | stale records reaped, new instance works | 6 procs killed, none survived, 2 stale records cleared by the reaper, 2nd instance OK. **Weak row: nothing was left for the reaper to kill with these engines; the reaper itself is proven in S5.** | 0 | 0.5 | R4: second REA run does **not** reap the leaked JVM |
| G9 | negative control: second instance's reaper runs while the first is busy | live instance untouched | 6 procs before and after | 0 | n/a | n/a |
| G10 | 5 concurrent CLI calls on one worker + a 6th killed while queued | all 5 succeed | exit codes all 0 | 0 | 0.62 | R3: 3 concurrent `analyze` all exit 0, no orphans (30-33 s) |
| M1 | SIGKILL to CLI mid ilspycmd decompile (32 s job on ICSharpCode.Decompiler.dll) | dotnet dies | gone | 0 | 0.12 | not run (REA .NET path not exercised) |
| M2 | SIGTERM to CLI mid Vineflower (23 MB Base.jar) | java dies | gone | 0 | 0.13 | R5: **inconclusive**, REA never started Vineflower within 12 s on this jar; SIGTERM/SIGKILL of the node left nothing, but nothing was running |
| M3 | SIGKILL to CLI mid Vineflower | java dies | gone | 0 | 0.12 | R5 inconclusive |
| M4 | Vineflower JVM frozen (SIGSTOP, cannot act on SIGTERM), then cancelled | SIGKILL after grace, verified | `cancel`, cleanup 2.03 s (2 s grace), 0 left | 0 | 2.03 | n/a |
| S1 | (synthetic) child ignores SIGTERM, forks 3 grandchildren (one setsid-escaped, one double-forked) | all killed after grace | 3 stragglers + child killed, 0 left | 0 | 2.06 | REA: group SIGKILL + token scan (per its tests, not re-run) |
| S2 | (synthetic) command exits 0 leaving 3 reparented grandchildren | stragglers killed and reported | rc=0, 3 killed, 0 left | 0 | 0.01 | n/a |
| S3 | (synthetic) child leaves 3 un-reaped zombies, then cancelled | zombies visible, none left | 3 zombies during run, none after | 0 | 0.01 | n/a |
| S4a | repeated SIGTERM/SIGINT to the guard during final cleanup | idempotent | one clean kill, 0 left | 0 | 5.05 | REA tests cancellation at every await |
| S4b | SIGKILL of the guard itself during final cleanup | child dies by pdeathsig, owner sweeps by token, honest report | `killed=guard_died`, note "guard died without a result; owner swept", 0 left | 0 | 1.97 | n/a |
| S5 | second instance after crash; owner+guard SIGKILLed, leaving a true setsid orphan; plus decoys: (u) unrelated process in the SAME process group as a token orphan, with a stale pid-file whose start time mismatches (PID reuse), (v) token carrier whose record owner is alive, (y) token carrier with no record | orphans killed; u, v, y untouched | true orphan existed (1); after reap: a, t dead; **u, v, y alive**; reap 0.13 s | 0 | 0.13 | R4: not reaped at all |
| S6 | hard limits: 1 GB single allocation (limit 300 MB); 8 MB/5 ms drip (limit 400 MB); wall 2 s; stdout 1 MB cap; output-dir 30 MB cap; kernel FSIZE 40 MB | each enforced, kind + peak reported | all killed with the right reason. **Memory overshoot: peaks 391 MB (limit 300) and 472 MB (limit 400); other runs 356/462 and 404/432** | 0 | <= 0.06 | REA: prlimit AS/FSIZE/CPU + cgroup memory exist in source; not forced in the earlier eval |
| S6b | real Ghidra import under a 700 MB cap | killed `memory`, JVM gone | killed at 711 MB after 35 s | 0 | 0.02 | n/a |
| S7 | partial failure: 6 concurrent runs (Vineflower ok, ilspycmd on truncated.dll fails rc=70, timeout, memory hog, ok sleep, ilspycmd ok) | each gets its own verdict | exactly as expected | 0 | 0.01 | n/a |
| S8 | 24 concurrent runs from 24 short-lived threads | 24/24 complete; naive design dies | 24/24 ok. Control: naive `Popen`+`PDEATHSIG` from a short-lived thread was killed | 0 | 0.01 | n/a |
| S9 | path allowlist (resolves symlinks) | only "inside" allowed | inside allowed; outside, symlink escape, `..`, /etc/passwd denied | 0 | n/a | n/a |
| S10 | (synthetic) 400 SIGTERM-ignoring sleepers forked in a loop, 3 s wall limit | all killed (freeze then kill) | 400 killed, 0 left | 0 | 1.10 | n/a |
| S11 | **KNOWN GAP**: child with a cleared environment (no token) when owner AND guard are both SIGKILLed | (honest expectation) leaks | **leaks; the reaper cannot identify it** | not counted | n/a | n/a |

Result: 27 rows (>= 15), all ran; 26 pass, 0 orphans counted in them; S11 is a deliberately documented leak, listed but not counted as a pass. Max cleanup 5.05 s (<= 10 s). All three REA failure modes that were tested were reproduced as in the hostile evaluation: SIGTERM clean, SIGKILL leaks the JVM (2 of 2), a second REA instance does not reap it.

## 5. Criteria check

1. <= 800 lines: **MET** (642 raw, 552 effective).
2. Zero orphans over >= 15 scenarios: **MET** (27 rows, 0 orphans) with the S11 exception documented below; a hostile test author (REA's) would find more.
3. Cleanup <= 10 s: **MET** (max 5.05 s, which is the intentional grace period).
4. Hard limits enforced and reported honestly: **PARTLY MET**. Wall time (timeout 2.1 s for a 2 s limit), output bytes (stdout, output directory) and kernel FSIZE are exact. **Memory is a sampled limit (100 ms), not a kernel limit**: observed overshoot of 30-55 % on fast allocations (peak reported honestly, `killed=memory`). RSS sums double-count shared pages. A kernel-hard limit needs cgroup `memory.max` (not available here, see below) or `RLIMIT_AS` (breaks JVM and .NET, so only usable for helper tools). `-Xmx` on Java children (already in Lite) is the real JVM bound.
5. REA failure modes: all 13 listed are covered by a row (CLI SIGTERM/SIGKILL G1/G2/M1-M3; daemon SIGTERM/SIGKILL G3/G4; ignores SIGTERM S1/M4; grandchildren S1/S2/S10; disconnect G5; timeout G6/G7; second instance + reaper G8/G9/S5; PID reuse S5; zombie S3; cancel during cleanup S4a/S4b; partial failure S7; concurrent G10/S7/S8). Caveat: "PID reuse" is simulated (a stale record with a mismatching start time, and an unrelated process in the same group) as the brief asked. The real race (kernel recycling a PID between two reads) is avoided by construction (pidfd + start-time recheck) but I did not force a real recycle.

## 6. What I do not trust yet (skeptical notes)

- **I wrote both the code and the tests.** The matrix tests the cases I thought of; REA's ~25 ownership test files cover cases I did not (unreadable `/proc/<pid>/environ` under hidepid, partially failing inspection, revalidation loops, descriptor pressure). Equivalence is claimed for the pre-registered list only.
- **Known escape (S11, measured):** a child that clears its environment (`env -i`) AND is not reachable by the guard's tree walk (guard and owner both SIGKILLed) is not identifiable by the reaper. The guard alone does catch env-cleared and setsid'd descendants while it is alive (tree walk via subreaper), so the leak needs a double failure plus a hostile child. Possible closes: a PID namespace per run (`unshare --user --pid --fork --kill-child` works in this sandbox, not integrated or tested under the bank's policy) or cgroup v2 (below).
- **cgroup v2:** the sandbox has a hybrid layout; v2 is mounted at `/sys/fs/cgroup/unified`, `mkdir` works as root, but its `cgroup.controllers` lists only `hugetlb` (memory/pids are bound to v1). So no `memory.max`/`cgroup.kill` here, and the spike does not use cgroups. On a bank Linux with systemd delegation, `memory.max` and `cgroup.kill` would be the right backstop for criterion 4 and the S11 gap; this is unproven.
- **Tested as root.** The synthetic and managed rows (S1-S10, M1, M3) were re-run as uid 65534 and passed; the Ghidra rows were not, because Ghidra's launcher could not start for that user in this sandbox (JDK discovery writes to the install tree, unrelated to supervision). So rows G1-G10 and S6b are root-only.
- **Run counts are small:** each row once in the final run (G rows also once in an earlier partial run, same outcome except G10, which failed first because my test counted the idle worker as an orphan; fixed in the test, not in the code).
- **Costs not measured:** per-run guard overhead (~one extra Python process, a few ms to start, roughly 10-15 MB), `/proc` scanning at scale (hundreds of processes: fine here, ~10 ms scans), behaviour under memory pressure/pids exhaustion.
- **Timing is inflated by noise from other evaluators on the 4 cores**; the sub-second cleanups are not sensitive to that, the import-start waits are.
- **Cancel = restart.** A cancelled or timed-out Ghidra call loses the warm JVM (13 s to come back). It is the honest cost of "Ghidra calls are not cancellable"; a Ghidra `TaskMonitor` cancel could avoid it for some calls but I did not try.
- REA row R5 (Vineflower mid-run) is inconclusive and REA's .NET path was not run; REA's timeout and client-disconnect behaviours are not comparable (one-shot CLI).

## 7. Windows: design note only (not built, not tested)

- Create the child suspended inside a **Job Object** with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` (kernel kills every member when the last handle closes, including when the owner is killed), `JOB_OBJECT_LIMIT_PROCESS_MEMORY`/`JOB_MEMORY` for the memory limit (a hard kernel limit, better than Linux sampling) and `ACTIVE_PROCESS_LIMIT`. Resume after assignment. Nested jobs are allowed on Windows 8+; breakaway must stay disabled.
- Python can do this with `ctypes` calls to `CreateJobObjectW`, `SetInformationJobObject`, `AssignProcessToJobObject`, `CreateProcessW` with `CREATE_SUSPENDED`, no native extension needed (~120 lines). Wall time and output caps stay in the Python supervisor; "guard process" is unnecessary because the job is the guard.
- No PID-reuse problem inside the job (membership is kernel state). Reaper: keep a named job per run and a lock file; after a crash the kill-on-close already fired, so the reaper is mostly record cleanup. Service-style daemon should be started by the owner inside its own job.
- Unproven: handle inheritance leaking the job handle into children, Ghidra's `analyzeHeadless.bat` launching via `cmd.exe` chains, ConPTY, antivirus injecting threads/processes, and Task Manager "End task" semantics.

macOS: no `PR_SET_PDEATHSIG`, no `/proc`, no subreaper; would need a kqueue `NOTE_EXIT` watcher in a tiny helper plus `libproc` for identity. Not designed, not tested; REA itself disables memory limits there.

## 8. Recommendation to the decision

The supervision gap that made Lite fail DECISION-CRITERIA rule 4 can be closed on Linux for about 640 lines, with the engines unchanged and the Ghidra cache design kept. Cost: a JVM-free front daemon plus a killable worker (restart 13 s after a cancel). If the bank needs Windows as a first-class target the Job Object design is plausible but is a separate, unproven build. If the bank needs kernel-hard memory limits, plan on cgroup v2 delegation (or systemd-run scopes) rather than polling.
