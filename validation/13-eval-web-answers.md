# 13 eval web: ANSWERS (recorded BEFORE reading GROUND_TRUTH.md)

Evaluator: independent. Targets: /home/user/eval/heldout/web/dist/* (default webpack-nomap), HAR files. Did not open GROUND_TRUTH.md, app/, tools/ or any source dir before this file was written. Work files: /tmp/claude-0/s/344089438544/scratchpad/ev13/.
Environment: REA 7.1.0 (rea-eval-web, `REA_WAKARU_COMMAND` = Wakaru 1.14.0, prlimit present). Lite = /home/user/demo/lite-prototype/web (cli.js, tool version 0.1.0).

## Method notes (how "calls / bytes / seconds" are counted)
- bytes = stdout bytes the tool returned to the agent. seconds = wall time of the call, run solo (except where marked "parallel").
- REA needs a shared setup: `analyze-javascript-application <dir>` (39.2 s, 16.0 KB stdout, 421 MB RSS, 40 MB evidence file on disk) then `inspect-analysis-view` calls. Counted as 1 call in each question that uses it (but the call is made once).
- IMPORTANT fairness finding: neither toolset has a "read the app logic" analyzer for most questions. REA's `recover-javascript-sources` and Lite's `unpack` both call the SAME Wakaru 1.14.0 and give byte-identical module files (entry.js 58,246 lines + module-607.js (config) + the chunk). Reading those (a sed/grep read by the agent) answers W2, W4-W8, W10 for BOTH toolsets equally. So each answer below has two tiers:
  - **Tier A** = what the toolset's own analyzers delivered (structured facts, evidence record).
  - **Tier B** = answer reachable after unpack/recover + reading code (identical for both; 1 tool call + 2-3 reads, about 2.4 s / 10 KB for REA, 0.7 s / 1.7 KB for Lite, plus ~12 KB of source read).
  Scoring will use Tier A as the toolset-specific result, and Tier B reported once as a shared floor.
- Evidence ids are in the work dir. Hostile/robustness results are in the deliverable.

## Reference answer reached via Tier B (shared, derived from Wakaru-recovered entry.js / module-607 / reports chunk)
- Base: `window.__WH_ENV.baseOverride` else `https://${sub}.wirehub-bank.example/v3` with `sub = __WH_ENV.sub || "gw"` => `https://gw.wirehub-bank.example/v3`; index.html sets baseOverride `http://127.0.0.1:8791/v3`. WebSocket `wss://stream.wirehub-bank.example/v3/events`.
- Rules (wire): amount 1..50000; IBAN `/^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$/`; BIC must exist in a bundled directory if given; routing 9 digits + ABA checksum (3,7,1 weights, mod 10); memo <= 140; amount > 10000 needs approver; stream total > 150000 sets title "LIMIT" (daily limit 150000, from map constants). Password rule on "more": 12-64 chars with upper, digit, one of !@#$%^&*.
- Fees: domestic <=10000 -> 15, <=50000 -> 25; international <=5000 -> 40, <=50000 -> 65; express surcharge +30; fx markup bps USD 0, EUR 35, GBP 40, JPY 55, default 75.
- Signature: headers X-WH-Key (= publishable key), X-WH-Signature, X-WH-Time. ts = moment.utc "YYYYMMDDTHHmmss". sig = hex of a djb2-style hash (h=5381; h=(h*33 ^ charCode)>>>0) over `[method, path, ts, body-string-or-JSON.stringify(body||{}), secret].join("\n")`. Not a cryptographic MAC.

## Per-question answers

### W1. Endpoints (method + path template), webpack-nomap
- **REA (4 calls: analyze, facts view kind=endpoint, 2 rejected view specs; 49 s; ~40 KB):** 5 rows. 1 real endpoint-like row: the lazy-chunk `fetch` as an unresolved expression `r==="audit"?a:\`${o.Wm}/reports/${r}/export.csv?from=2026-01-01&to=2026-03-31\`` (state exact, confidence "partial", no HTTP method, base `o.Wm` unresolved); `Za.dY` (the wss variable, unresolved); and 3 junk "candidate" rows named `content-type`, `set-cookie`, `authorization` (low confidence). No axios call sites reported: 0 of the 7 axios/wrapper calls. Limitation lines include "index.html has 1 inline JavaScript body ... not analyzed", "Graph coverage incomplete".
- **Lite (1 call; 0.69 s; 4.2 KB):** 8 items, 7 endpoint + 1 base. GET maps.googleapis geocode (key inline, high); GET `{Za.Wm}/accounts/{n}/statements?month=2026-03`; GET `{Za.Wm}/admin/audit?limit=100`; POST `{Za.Wm}/cards/card-8841/freeze`; PUT `{Za.Wm}/disputes/dp-77/evidence`; `/auth/login` (method UNKNOWN, bare literal); `wss://stream.wirehub-bank.example/v3/events`; base URL template. Missed: GET /accounts and POST /wires (these go through a wrapper `Va("GET","/accounts")` whose path is a bare literal that Lite did not surface), and both `fetch()` calls in the lazy chunk (/reports/audit/full, /reports/{type}/export.csv). So 7 of 11 real call targets surfaced (5 with methods), 4 missed. Base unresolved on the 4 axios-via-config calls (flagged).
- Tier B: all 11 (see reference) from reading source.

### W2. Base URL and assembly
- **REA (reuses W1 evidence; 0 extra calls):** Tier A: no base URL. `Za.dY` unresolved. Tier B only.
- **Lite (reuses W1 call):** Tier A: `https://{r.sub}.wirehub-bank.example/v3`, provenance "config property .scheme; .domain; .ver", flagged dynamic segment `r.sub`. Does not give the `sub || "gw"` default, does not report `baseOverride` / `window.__WH_ENV`. wss variant correct.
- Reference (Tier B): see above, https://gw.wirehub-bank.example/v3 unless `__WH_ENV.baseOverride` (index.html sets it to http://127.0.0.1:8791/v3).

### W3. Hard-coded keys/secrets with location
- **REA (`audit-release-exposure` 1 call, 1.2 s, 7.9 KB; plus a `trace-javascript-semantics` literal probe: 9 s, 4.47 MB stdout, 0 nodes):** `text.credential_markers: unknown, scanned_members 3, skipped_members 1` (the 848 KB main bundle is skipped by the 256 KiB cap). Zero findings. Tier A answer: nothing, with an honest "unknown".
- **Lite (`secrets`, 1 call, 0.87 s, 1.6 KB):** 4 findings, values masked. `X-Export-Token` = rpt-ex...026 in the reports chunk 1:378 (medium); `pk_live...90b` high-entropy (low; location 2:335312 which is the config module); entropy noise `Ionawr...fyr` (lodash/moment text); `Authorization: Bearer {n}` runtime value (info). NOT found: `whsec_...7be` signing secret (variable is minified `ja`, no credential-looking name), `admin-debug-0000` fallback token, Google key (appears only inside the endpoints output, not in secrets), the demo login `teller1 / Passw0rd!Passw0rd`, analytics id.
- Tier B (grep/source): whsec_9d41e07b3c58aa216f0d77be (signing secret, main bundle), pk_live_wh_8f2a61c4d90b (X-WH-Key, config module), AIzaSyD-WIREHUB-fake-0000000000000000 (maps), rpt-exp-5c0ffee-2026 (X-Export-Token, reports chunk), admin-debug-0000 (bearer fallback), ga-WH-77120.

### W4. Validation rules for a wire
- **REA:** no tool (0 calls). Tier A: none.
- **Lite (`rules`, 1 call, 0.85 s, 1.7 KB):** 2 items: "approver required" amount > 10000 && !approver (correct, real rule) and an axios "Invalid multipart boundary" regex (library noise). Missed: amount 1..50000, IBAN regex, BIC lookup, routing checksum, memo <= 140 (these use `errors.push(...)` with variables resolved from outer constants; the tool only found 1 of 6 rules). Limitation text states "rules that silently clamp / live in another function are missed".
- Tier B: all six from source.

### W5. Fee/rate tiers
- **REA:** no tool. Tier A none.
- **Lite (`constants`, 1 call, 0.74 s, 1.9 KB):** domestic table [{upTo 10000, fee 15},{upTo 50000, fee 25}], international [{5000,40},{50000,65}] (both "high"), `expressSurcharge` 30 (low); noise constants (maxContentLength -1, iterationDepth 0). Missed: `fxMarkupBps` object (USD 0, EUR 35, GBP 40, JPY 55, default 75) which is not an array of rows.

### W6. Express domestic wire of 12,000
- **REA:** Tier A none. **Lite:** from the tables the agent computes: first tier with upTo >= 12000 is the 50000 tier (25) + express 30 = **55**. (Tool gives table, the evaluation rule "find first upTo >= amount" is read from code in Tier B.) Tier B: 55 (no fx markup for domestic).

### W7. Signed-call headers and signature
- **REA:** no tool; trace probe on literal X-WH-Signature: 0 nodes (partial, unknowns only). Tier A none.
- **Lite:** no tool ("headers/auth not extracted"). `secrets` shows only the name of an Authorization header. Tier A none.
- Tier B: see reference (X-WH-Key, X-WH-Signature, X-WH-Time; djb2-style hash over method,path,ts,body,secret joined by newline; hex; timestamp YYYYMMDDTHHmmss UTC).

### W8. Unsigned endpoints and which send credentials in headers
- **REA:** Tier A none. **Lite:** Tier A partial: endpoints list + `Authorization: Bearer {n}` info row; no per-endpoint header association. Tier B: signed = POST /auth/login, GET /accounts, POST /wires (via `Va` wrapper). Unsigned: statements (X-WH-Key header only), card freeze (X-WH-Key), dispute evidence (none), admin audit (Authorization Bearer, token from `window.__ADMIN_TOKEN` or fallback admin-debug-0000), Google geocode (key in URL), reports export (X-Export-Token header, no signature), wss (none). Credentials in headers: X-WH-Key on statements/freeze, Bearer on admin audit, X-Export-Token on reports.

### W9. Code-split chunk
- **REA (W1 view):** Tier A: the chunk's fetch shows up as a partial endpoint expression with `${o.Wm}/reports/${r}/export.csv?from=2026-01-01&to=2026-03-31` and a `r==="audit"` branch. No mention of how the chunk is loaded, no token. Webpack chunk id 528 only visible via Wakaru manifest/`modules`.
- **Lite:** Tier A: `secrets` reveals X-Export-Token rpt-ex...026 in reports.303e8cc6.js; `unpack` unpacks chunk (23 lines, readable); `endpoints` does NOT report the chunk's fetch calls.
- Tier B: chunk id 528 / module 46 exports `exportReport(type)`: fetch `${base}/reports/audit/full` if type is "audit" else `${base}/reports/${type}/export.csv?from=2026-01-01&to=2026-03-31`, header X-Export-Token: rpt-exp-5c0ffee-2026 (hard-coded), returns HTTP status. Loaded with `require.e(528).then(...)` (webpack dynamic import) at the end of the "go" handler (type "wires") and in the "more" handler (type "audit").

### W10. What happens on "go" click
- Both Tier A: none. Tier B: POST /auth/login (signed) with teller1 / Passw0rd!Passw0rd; GET /accounts (signed), print count; GET statements of first account (X-WH-Key); builds a wire {12000, IBAN DE89..., routing 021000021, memo, approver sup9, express}, prints validation errors and computed fee (55 shown with "max 50000"); POST /wires (signed); POST /cards/card-8841/freeze; dynamic import of the reports chunk, exportReport("wires"), prints the HTTP status; any exception prints `ERR message`.

### W11. HAR only: requests, statuses, signature headers (wirehub-flow.har, 9 entries)
- **REA (2 calls: default summary = counts only, then `--detail complete` with all 9 `--record N`; 2.25 s + 1.24 s; 7.7 KB + 41.2 KB):** all 9 records decoded: 0 GET / 200; 1 GET /app.be65d27c.js 200; 2 POST /v3/auth/login 200 (X-WH-Key, X-WH-Signature, X-WH-Time); 3 GET /v3/accounts 200 (all three); 4 GET /v3/accounts/ac-1001/statements?month=2026-03 200 (X-WH-Key only); 5 POST /v3/wires 200 (all three); 6 POST /v3/cards/card-8841/freeze 200 (X-WH-Key); 7 GET /reports.31b4ee9d.js 200; 8 GET /v3/reports/wires/export.csv?from=... 200 (X-Export-Token). Signature headers: records 2, 3, 5. (Note: REA says known auth headers are excluded; it did retain X-Export-Token and flagged it.) The raw complete payload is 41 KB, over the 32 KB default agent budget, so the default call returns a count-only summary and the agent must re-ask.
- **Lite (`har` correlation tool, 1 call, 1.06 s, 3.2 KB):** this is a static-vs-HAR join, not a HAR lister: 1 matched (freeze), 6 static-only, 5 HAR-only; lists observed `POST /v3/auth/login`, `GET /v3/accounts`, statements, `POST /v3/wires`, `GET /v3/reports/wires/export.csv`. Missing: the two JS asset requests, response statuses (except for the matched one), and no header info at all ("headers/auth not extracted here"). Cannot answer which carry signature headers. (A `jq` one-liner would.)

### W12. webpack-map: original file defining the signing secret + original file list
- **REA (analyze, source-module view 7.4 s / 115 KB for 64 of 70 rows, audit-release-exposure 1.3 s / 8 KB):** source files listed: src/{config,rules,fees,signing,api,index,reports}.js, src/vendor/bic-directory.js, node_modules libs, webpack runtime (70 total, 64 on page 1). `audit-release-exposure`: source_map_sources = exposed but `skipped: 2` members and `text.credential_markers: unknown, scanned 4, skipped 2` (large map and bundle skipped). REA has no secret finder, so "which file defines the secret" is NOT established by REA; the agent could only guess from the file name `signing.js`.
- **Lite (`sourcemap` + `secrets`; 0.11 s + 1.7 s; 7.9 KB + 2.7 KB):** `secrets`: `REQUEST_SIGNING_SECRET` = whsec_...7be, in `webpack://wirehub-portal/./src/signing.js` line 3 col 6 (medium, via map). `sourcemap`: EXPOSED, 70 sources (8 application, 62 dependency), first page 21 items per page (paged), app files config, bic-directory, rules, fees, signing, api, index, reports.

### W13. Cross-build: same facts in all five builds?
- **REA (4 more analyses run in parallel: 99-111 s each when run together, 12 KB each; 4 endpoint views 1.6-6.7 s, 11-21 KB each):** endpoint facts in all five builds are the same single reports fetch expression (+ the wss var in webpack builds); main-bundle axios calls never appear in any build. No tool call reports base URL/secrets/rules per build. Answer: "tool facts are the same across builds only because it extracts almost nothing"; evidence for cross-build equivalence is weak. REA has `compare-application-versions`/`compare` but I did not run them (not needed within budget; stated as not run).
- **Lite (5 tools x 4 more builds; each 0.7-1.7 s, 1.6-7.9 KB):** endpoints: the same 7 items on all five builds (maps build: from sourcemap files). Rules: 1 real rule on all. Tables: domestic/international/expressSurcharge on all. Secrets: signing secret `REQUEST_SIGNING_SECRET` found only in the 3 builds where names survive (webpack-map, esbuild-map, esbuild-unmin); NOT found in webpack-nomap and esbuild-nomap; export token found on all five. Libs: webpack-nomap axios 1.22.0 + lodash 4.18.1 + moment 2.31.0 (found); esbuild-nomap axios weak + moment found, lodash missing; esbuild-unmin lodash weak, moment missing. Answer: "facts are the same in the source; the tool's findings are not (secret and library detection vary by build)". Lite makes the divergence visible (it states "weak" / absent), which is itself useful.

## Hostile input (oneline-2mb.min.js, 2,050,270 bytes, one line; never executed)
- REA `analyze-javascript-application <file>`: immediate clean error `unsupported_target` (accepts only a directory or .asar; tells you to pass the directory + `--source-path`). 1.5 s, 144 MB. Retried correctly via a copy in a scratch directory: success, 50.9 s, **1.02 GB peak RSS** (worker heap limit ~1.05 GB), 13 KB output, 37 MB evidence, one endpoint fact (`API_BASE+"/limits/"+MAX_WIRE`, partial) plus "semantic node retention reached 20000" limitation. `audit-release-exposure`: 1.5 s; file skipped (over 256 KiB cap) -> credential check "unknown". `recover-javascript-sources` (Wakaru): 9.7 s, 212 MB, produced bundle.js.
- Lite: all tools succeed in 5.9-7.4 s, 235-350 MB (`unpack` 351 MB), 0.9-2 KB output. endpoints: `API_BASE + "/limits/" + MAX_WIRE` resolved to https://api.hostile-test.example/v1/limits/{MAX_WIRE} (high, GET) and /health via TAIL_URL (found at 1:2050249, i.e. past 2 MB; no size cutoff). secrets scanned all 2,050,270 bytes.
- No orphan processes after any run (checked with ps). Lite timeout test: `unpack --timeout 30` on esbuild-unmin: Wakaru killed at the timeout, falls back to prettier, `partial: true` and a limitation line, 1.8 s, no orphan.

## Bugs / oddities found while working (before ground truth)
1. REA `audit-release-exposure` silently skips files > 256 KiB (maps > 1 MiB): the main bundles of every held-out build and the webpack map are skipped; result is "unknown", never "found". Credential scan therefore returns nothing on every real-size bundle.
2. REA endpoint extractor ignores axios calls entirely (only fetch / WebSocket / node:http); reports "candidate" endpoints named `content-type`, `set-cookie`, `authorization` (header names parsed as endpoints).
3. REA default CLI output for a 41 KB HAR is a count-only summary; second call needed. `trace-javascript-semantics` returned 4.47 MB on stdout for a zero-result query (no output cap in CLI, though the agent budget is 32 KB for other tools).
4. REA `inspect-analysis-view` needs hand-built JSON; 2 of my first 4 view specs were rejected (`web-bundle` needs `collection`; `kinds` list does not contain `request`). One call used a relative evidence path and failed (my error, still counted).
5. Lite `endpoints`: no `fetch(` handling (both reports-chunk calls missed); paths passed as bare literals into a user wrapper (`Va("GET","/accounts")`) are not recognised (only `/auth/login` surfaced, as UNKNOWN; `/accounts`, `/wires` missing).
6. Lite `secrets`: value-based detection missed whsec_ (only name-based `REQUEST_SIGNING_SECRET` hits it); missed on the 2 minified-no-map builds. The Google API key and `admin-debug-0000` never appear as secrets.
7. Lite `rules`: finds a rule only when the guard condition contains literal bounds and a message; the 5 other rules (constants/regex via identifiers) missed in every build; fires 1 library false positive (axios multipart).
8. Lite `routes`: 0 routes (the app has no router; consistent). Lite `har` is not a HAR inspector.
9. Lite `sourcemap` output is paginated (21 pages for 70 sources) at an 8 KB page budget.
