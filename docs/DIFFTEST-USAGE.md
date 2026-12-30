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
