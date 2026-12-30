# difftest + ledger: how an agent uses them in a conversion

Both are registry tools (CLI `python -m lite <tool> --op ...`, MCP, same names). Python: `/home/user/tools/pyg-venv/bin/python` (stdlib only for difftest). Rules: the ORIGINAL is executed only by difftest inside its sandbox; the agent never runs it directly. Keep the app and the rewrite OUTSIDE `/tmp` (the sandbox mounts a fresh tmpfs over `/tmp`).

## 0. Prove the sandbox first (fails closed)
```
python -m lite difftest --op selfcheck        # canary: host loopback + external IPs unreachable, root read-only, pid 1, own loopback up
```
Flags that work on this machine: `unshare -r -n -m -p --fork --mount-proc`, then `_boot.py` brings `lo` up (ioctl; there is no `ip`), remounts every mount read-only, mounts tmpfs on `/tmp`, applies rlimits, scrubs the environment, execs. If the canary fails nothing runs.

## 1. Config (one JSON per app; rewrite side says how to call the module)
```json
{"name":"app1","adapter":"http","root":"/abs/app/dir",
 "orig":{"argv":["java","-jar","jetty-runner.jar","--port","18081","wirehub.war"],"cwd":".","port":18081,"env":{},"ready_s":60},
 "rewrite":{"call":"request"},
 "normalise":["crlf","trim_ws"],            // see lite/difftest/normalize.py: crlf nfc uuid ts json_order collapse_ws trim_ws float_tol:1e-9 regex:PAT=>REPL
 "compare":["status","body"],               // default per adapter: http status+body, cli exit+stdout, bytes resp_hex
 "limits":{"cpu_s":300,"fsize_mb":2048,"mem_mb":null,"wall_s":600}}
```
`adapter` http | cli | bytes. Rewrite `call`: `request` (request(method,target,body,headers)->(status,text), reset()), `run` (run(argv[strip:],stdin,cwd)->(exit,stdout); `strip` = launcher tokens such as `java -jar x.jar` = 3), `php_request`, `stream_conf` / `handle_stream` / `run_hex` (bytes).

## 2. Cases
```
python -m lite difftest --op harvest --golden GOLDEN/app1.md --corpus /abs/corpus --app app1_servlet --generate 8 --cases cases/app1.json
```
Golden files are expanded by the real shell with shims in place of curl/java/dotnet/php (nothing executes). `--generate N` adds boundary variants (numbers +-1/+-0.01/x10/0/-1/huge/non-numeric, dates +-1 day/leap/invalid, empty/300-char strings) per seed. Hand-written case files: `{"cases":[{"id","adapter":"cli","argv":[...],"cwd":".","stdin":""}, {"adapter":"http","method","target","headers","body"}, {"adapter":"bytes","send_hex":"..."}]}`.

## 3. Record the original, replay the rewrite
```
python -m lite difftest --op record --config cfg/app1.json --cases cases/app1.json --out work/ --audit work/audit.jsonl
python -m lite difftest --op replay --config cfg/app1.json --oracle work/oracle-app1-<id>.json --rewrite /abs/rewrite/main.py --out work/
python -m lite difftest --op run    --config ... --cases ... --rewrite ... --out work/     # both
```
Record runs the original TWICE in fresh sandboxes: a case whose two outputs differ after normalisation is UNRESOLVED (`flaky_original`); a crashed/timed-out/signal-killed original is UNRESOLVED too. Oracles are content-addressed (`oracle-<app>-<sha16>.json`); replay is cheap and repeatable. Output: `report-<app>.json` / `.md`, headline "N of M recorded behaviours reproduced (... not a proof of equivalence)".

Verdicts: EXACT, NORMALISED_EQUAL (lists the rules that were needed), DIVERGENT (class: `stdout_numeric_value`, `status_mismatch`, `rewrite_exception`, ...), UNRESOLVED. Repair loop: read the DIVERGENT diffs, fix the rewrite, replay; after 3 failed attempts escalate. Any new normaliser rule must be justified in the ledger as a claim (it hides a difference).

## 4. Ledger (states: discovered > analyzed > specified > rewritten > verified > reviewed > approved)
```
L="python -m lite ledger --path work/ledger.db"
$L --op add_unit --unit fee_calc --risk money
$L --op claim --unit fee_calc --text "fee is 1% above 1000" --evidence <evidence id>#<finding>
$L --op unknown --unit fee_calc --text "rounding of 0.005 unknown"
$L --op advance --unit fee_calc --to analyzed        # then specified, rewritten
$L --op attach_report --unit fee_calc --report work/report-app1.json
$L --op advance --unit fee_calc --to verified --threshold 0.95 [--classified_ok true]   # refused unless reproduced/total >= threshold and no unclassified DIVERGENT/UNRESOLVED
$L --op advance --unit fee_calc --to reviewed --reviewer alice
$L --op advance --unit fee_calc --to approved --reviewer bob      # money/auth/data-migration units need a second, different signer; open unknowns block
$L --op status                                       # counts per state, open unknowns, chain_ok
```
Every change is a hash-chained event (`verify_chain` detects edits/deletions). Refused operations return `REFUSED: reason` and change nothing.

## 5. What a clean report does not mean
Only recorded/generated inputs were run; stderr, headers, timing, DB/file side effects and concurrency are not compared; time is not frozen. Read `not_covered` in every report. The harness's own strength is measured by mutation testing (validation/91).

## 6. External-program rewrite (`jsonl_cmd` adapter: original and rewrite are commands speaking JSONL)
Use when the rewrite is not a Python module (e.g. `java -jar app.jar`) and the original (or its wrapper) reads one JSON request per line on stdin and writes one JSON response per line, same order. Worked example: trial 1 (Tryton accounting slice -> Java 21).
```json
{"name":"trial1","adapter":"jsonl_cmd","root":"/home/user/eval/trial1",
 "orig":   {"argv":["/home/user/eval/trial1/orig/venv/bin/python","-I","/home/user/eval/trial1/orig/driver.py"]},
 "rewrite":{"argv":["java","-jar","/abs/path/app.jar"], "per_case":false, "env":{}},
 "overlay":["/home/user/eval/trial1/orig/db"],       // app state that must be writable (SQLite): copied to a private tmpfs over the same path, host copy untouched
 "normalise":["json_order"],                          // Java will not print keys in the original's order; add "dec_numeric" for numeric-equal decimal strings ("100.0"=="100.00"), or "float_tol:1e-9"
 "case_timeout":60, "limits":{"cpu_s":600,"wall_s":900}}
```
Decimal policy: default is EXACT STRING (`"100.00"` != `"100.0"`; for money this is usually what you want: the scale is part of the behaviour). `dec_numeric` forgives scale differences and is listed in every verdict that needed it.
Keep the jar, the venv and the DB OUTSIDE `/tmp`. The sandbox mounts everything read-only (the venv and jar are readable, not writable), no network, tmpfs `/tmp`, rlimits from `limits`. For `java`, do not set `mem_mb` (RLIMIT_AS breaks the JVM).
Cases: a `.jsonl` file, one `{"id","request","expected"?}` per line (trial 1: `cases/cases.jsonl`). `expected` is only cross-checked against the fresh recording (`oracle.meta.expected_crosscheck`); the oracle is always the original run live (twice).
```
python -m lite difftest --op record --config work/cfg.json --cases /home/user/eval/trial1/cases/cases.jsonl --out work/o      # original -> oracle-trial1-<id>.json
python -m lite difftest --op replay --config work/cfg.json --oracle work/o/oracle-trial1-<id>.json --rewrite none --out work/o  # rewrite command -> report-trial1.json/.md
```
(`--rewrite` is only used for module rewrites; pass `none`.) Batch mode runs ONE process for all cases (JVM start paid once); `per_case:true` starts one process per request. A crash, early exit, extra output line or per-line timeout (`case_timeout`) becomes DIVERGENT for the affected cases with the reason (classes `rewrite_exception` / `rewrite_timeout`); an original that crashes or differs between its two runs is UNRESOLVED.
Ledger link (the report file is the evidence; counts are read from it and hashed):
```
L="python -m lite ledger --path work/ledger.db"
$L --op attach_report --unit pterm --report work/o/report-trial1.json
$L --op advance --unit pterm --to verified --threshold 1.0       # refused without an attached report, below the threshold, or with unclassified DIVERGENT/UNRESOLVED
```

## 7. Harness upgrade (validation/97): hang isolation, multi-report ledger, round-3 generators, stderr compare
**Hang isolation (`jsonl_cmd`, batch mode).** When one request makes the batch process hang (per-line `case_timeout`), the harness keeps the answers before it, re-runs that request ALONE in a fresh process, and restarts the batch with the remaining requests. One hang therefore costs one case (rewrite side: DIVERGENT `rewrite_timeout`; original side: UNRESOLVED), not the rest of the batch. Cost: about 2 x `case_timeout` per hang. A case that hangs in the batch but answers alone is still reported as failed ("state-dependent"). State carried inside one process is lost at each restart (listed in the report's `not_covered` and `isolation_events`). Config: `"isolate": true` (default, timeouts only) | `"all"` (crashes too; the legacy behaviour for crashes is "every later case errors") | `false` (old behaviour). `per_case:true` still isolates everything at the price of one process per request.

**Ledger: several reports, prefixes.**
```
$L --op attach_report --unit pterm --report work/o/report-trial1.json                  # kind defaults to replay
$L --op attach_report --unit pterm --report work/probes/report-probes.json --kind probes
$L --op attach_report --unit pterm --report work/fuzz/report-fuzz.json --kind fuzz
$L --op reports --unit pterm                                                            # current evidence list
```
`verified` needs EVERY attached report (latest per kind+path; re-attaching a path replaces its numbers, the identical file twice is a no-op) to meet the threshold and have no unclassified DIVERGENT/UNRESOLVED; the refusal names the failing kind and path. Unit names may be any unambiguous prefix (`--unit pterm` for `pterm.payment_term.compute`); an ambiguous prefix is refused and lists the candidates; events always record the full name. Old ledgers are migrated in place (a `kind` column is added).

**Round-3 generators** (`lite/difftest/gen2.py`; CLI: `harvest --profile all|multi,errors,strings,files,thresholds --source <rewrite-or-spec.py>`; Python: `gen2.extra_cases(seeds, profile, consts, keys, root)`):
- `multi`: pairwise boundary grid (0, 1, constants -0.01/0/+0.01) over every pair of numeric parameters set together (http query, cli args).
- `errors`: missing / extra / mistyped fields (query values, JSON body keys, jsonl request objects to depth 3, extra and missing cli arguments, junk stdin).
- `strings`: numeric/date/time/boolean string forms (hex, binary, octal, exponent, signs, unicode digits, NaN/Infinity, ISO week/ordinal/offset dates, 24:00, 23:59:60 ...).
- `files`: input-file parsing for cli apps: for each file named in argv, variants (CRLF, BOM, empty, no final newline, comment lines, dropped/duplicated/padded lines, +-1 on every number, zoned digit). Cases carry `"files": {name: text}` and `{tmp}/name` in argv; the driver writes them to a private temp dir inside the sandbox on both sides.
- `thresholds`: spec/source constants and table keys at -1 / -0.01 / 0 / +0.01 / +1, date keys +-1 day, table keys as query values and as the last path segment.
All deterministic and thinned by stride (never by cutting the tail). Constants and keys should come from the spec of the ORIGINAL; with `--source` pointing at the rewrite the generator is steered by the thing under test (validation/91 open problem 5).

**Comparison options** (config `compare`): besides `status body | exit stdout | resp_hex | resp` there are `stderr` (exact; a `run` rewrite must return a 3-tuple `(exit, stdout, stderr)`, a missing stderr counts as empty), `stderr_empty` (only empty vs non-empty, ignores wording) and `exit_class` (zero vs non-zero). Stderr often holds paths or timings: the flaky-original detector will then mark such cases UNRESOLVED, which is the correct outcome.
