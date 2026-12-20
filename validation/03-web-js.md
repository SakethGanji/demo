# Validation 03: JavaScript / web front ends

Validator 3 of 4. Offline inspection only; no live third-party sites touched (local server on 127.0.0.1 only).
Original clone untouched; worked in `/home/user/morluto/rea-eval-web` (copy). Node v22.23.5.

## 1. Build / setup
```
cp -r /home/user/morluto/rea /home/user/morluto/rea-eval-web && cd rea-eval-web
npm ci            # OK, 698 pkgs, 17s, no proxy/TLS issues
npm run build:direct   # OK (tsc + bundle-runtime), ~1 min. Plain `npm run build` goes through turbo; not tried.
node scripts/rea.mjs --help
```
- No network host was blocked. npm registry and GitHub release download worked through the proxy.
- Ghidra not needed for any of the below (doctor reports Ghidra/IDA/JADX unconfigured, irrelevant here).

### Wakaru (empty submodule)
- `third_party/wakaru` is empty, but **REA does not use the submodule at runtime**. It needs `REA_WAKARU_COMMAND` pointing at a prebuilt binary + `/usr/bin/prlimit`.
- Without it: `recover-javascript-sources` fails immediately with `capability_unavailable` and a clear remediation message.
- Fix that worked: `npm install wakaru@1.14.0` then
  `export REA_WAKARU_COMMAND=<dir>/node_modules/@wakaru/cli-linux-x64/wakaru` (sha256 664fa067..., matches docs). The GitHub release tarball URL also returned HTTP 200. After this it works. Linux x64 only.

## 2. Ground-truth targets (`/home/user/eval/web/app/`)
Source: `src/{index,rates,validate,api}.js` (+ `small.js`), deps lodash 4.17.21, axios 1.6.8, moment 2.29.4 (jquery installed but unused).
Ground truth:
- Endpoints (7 in api.js): GET /api/rates, POST /api/loans/quote, POST /api/loans/apply, GET /api/loans/{id}/status (template literal), DELETE /api/loans/{id} (string concat), GET /api/fees/schedule, GET /api/admin/audit-log (Bearer). `index.js` (webpack) only uses 5 of them (rates, quote, apply, status, fees); webpack tree-shook the other two. `small.js` uses all 7.
- Rules: SSN 9 digits; amount 500..250000; term multiple of 6, <=84; income >=12000; DTI <=45%; email regex.
- Rate tiers: 0-10k 8.99%, 10-50k 7.49%, 50-250k 5.49%; origination fee 1.25%; late fee 35.
- Secrets/config: base URL `https://api.legacybank.example.com/v2`; `X-Api-Key` = `sk_live_51Hx...` ; `admin-debug-token-0000` bearer.
- Hash routes #/apply #/status #/admin.

Targets built:
| name | tool | size | notes |
|---|---|---|---|
| dist-wp-nomap / dist-wp-map | webpack 5 prod | 398 KB (+1.4 MB map) | all 3 libs, hash name |
| site-small(+nomap) | esbuild --minify | 31 KB (+150 KB map) | app code + axios only; HTML page |
| dist-es | esbuild | 168 KB (+1.1 MB map) | built, not separately analysed |
| app.asar | asar of electron-style main.js + webpack bundle renderer | 399 KB | ipcMain.handle('loan:export'), ipcMain.on('app:quit'), nodeIntegration:true, contextIsolation:false |
| flow.har / flow2.har | Playwright recordHar against local node server | 433 KB | 7 / 9 requests, X-Api-Key header present |
| openapi.json | hand-written | | 7 operations |
Vite not built (skipped).

## 3. Commands run (all via `node scripts/rea.mjs`)
```
analyze-javascript-application app.asar|<dir> [--semantic-analysis structure-only] --detail summary --evidence_output X.json --json
inspect-analysis-view '{"source":{"kind":"evidence-file","path":X,"evidence_id":ID},"view":{"kind":"javascript-facts","where":{"kinds":["endpoint"]},"property_keys":[],"include_available_property_keys":true}}' --json
   (also views: javascript-routes, web-bundle, endpoint-comparison)
audit-release-exposure <asar|dir|file> --json
recover-javascript-sources <js> <absent outdir> --json     (with REA_WAKARU_COMMAND)
trace-javascript-semantics '{application:{kind:retained-evidence,evidence_id},query:{seed:{kind:literal,value},direction}}' --evidence-bundle X.json
inspect-api-contract openapi.json --json
inspect-web-network-capture flow.har har [--record N] [--detail summary --evidence_output]
compare-static-and-observed-endpoints cmp.json --evidence-bundle merged.json
list-browser-targets / analyze-web-bundle http://127.0.0.1:9222 <target> --fetch-source-maps   (headless chromium --remote-debugging-port=9222)
REA_BROWSER_NO_SANDBOX=true capture-browser-scenario scn.json   (launch /opt/pw-browsers/chromium-1243/.../chrome)
```
Note the awkward workflow: analyze writes a 17-40 MB evidence file; real answers need a second `inspect-analysis-view` call with a hand-built JSON view; I had to read `--schema` output to discover view shapes (docs only partly cover it).

## 4. Results by question
Scoring: C = correct vs ground truth, P = partial, X = wrong/none. Calls = REA invocations needed after the evidence exists (+1 analyze). Output size = size of the answer payload I had to read.

| # | Question | REA tool(s) | Result | Calls | Output | Quality / limitations |
|---|---|---|---|---|---|---|
| 1 | Which endpoints does the app call? (webpack, 5 truth) | analyze-javascript-application + inspect-analysis-view javascript-facts kind=endpoint | **P: 4/5**. Found rates, quote, apply (all "candidate", confidence `low`, inferred) and fees/schedule (exact but "partial": `lt+"/api/fees/schedule"`, base not resolved). **Missed** `/api/loans/${id}/status`. No HTTP methods. | 2 (+30 s analyze) | 20 KB JSON for 4 rows | Honest confidence labels, but low usable precision. |
| 1b | Same, esbuild small (7 truth) | same | **P: 5/7**. Missed template status + `"/api/loans/"+e` DELETE. Admin audit-log found (partial form). | 2 (+8 s) | ~20 KB | Template/concat endpoints are a blind spot. |
| 2 | Base URL / API host | analysis (endpoint partial) / trace literal | **X via analyze** (endpoint value is `Ne+"/api/..."`, base var not resolved). Found only when you seed `trace-javascript-semantics` with the literal string, which requires already knowing it. | n/a | | Wakaru-recovered output (see 6) does show it plainly. |
| 3 | Hard-coded secrets (sk_live, bearer) | audit-release-exposure | **P: 1/2 secrets.** Flags `stripe.live_secret` (pattern match on my `sk_live_` prefix) in app.min.js and the .map, severity high. Did **not** flag `admin-debug-token-0000` or the generic X-Api-Key use. | 1 | 7 KB, 1 s | **Silent skip trap**: members >256 KiB per file (and maps >1 MiB) are skipped and reported as `unknown` (skipped_members=1..2). The 398 KB webpack bundle and 1.4 MB map got NO credential or source-map assessment. Only small bundles work. |
| 4 | Source maps shipped? Do they expose sources? | audit-release-exposure | **C on small build** (`javascript.source_map_sources exposed high`; none on nomap). **Unknown** on webpack build (map 1.4 MB over cap). | 1 | 7 KB | Good finding when it works. |
| 5 | Which libraries are bundled? | javascript-facts kind=source-module (needs source map) | **P**: with map, lists moment (137 modules), axios (34), lodash (1) and app files. **No versions.** Without map: no library identity at all (only 205 anonymous `javascript-module` rows). | 2 | 190 KB rows | Versions need grep of the bundle. |
| 6 | Readable code of the app logic / rate tiers / validation rules | recover-javascript-sources (Wakaru) | **P-good**: esbuild: one 2184-line `bundle.js` (no unpack; app code readable, tiers, regexes, thresholds, URLs, key all visible; template/concat endpoints preserved). webpack5: detected, split into ~140 `module-N.js`, **but app code (rates, validators) landed inside `entry.js` mixed with axios internals** because webpack concatenates modules. Names stay minified (e,t,n). 1-3 s. | 1 | 165 KB json + 280 files | This is the single most useful capability, and it is really Wakaru. REA adds provenance/manifest/sandbox (prlimit) and an explicit "runtime equivalence unknown" label. |
| 7 | What validation rules exist? | none directly | **X**: no REA tool lists validation rules. `trace-javascript-semantics` forward from literal `0.45` or `250000` returned 'partial', 2-3 `influences` edges; backward `found` only the literal itself. Tiers (literal 0.0899 in object literal) returned 0 nodes. | 6 trace calls | 6-14 KB each | Needs the value known beforehand; a lookup, not discovery. Rules were only readable by reading Wakaru output (an LLM/human step). |
| 8 | Hard-coded rate tiers | trace-literal / Wakaru output | **X via analysis**, **C only by reading recovered source** | | | |
| 9 | Electron IPC channels and security settings (asar) | analyze-javascript-application on app.asar + facts kinds ipc-handler, browser-window | **C**: handle `loan:export`, on `app:quit`, nodeIntegration=true, contextIsolation=false (literal values), 1 window, 0 preloads, 138 modules. | 2-3 | 18 KB + 23 KB | The strongest result. Everything labelled static/unproven. 33 s analyze, 39 MB evidence file. |
| 10 | Routes (hash routing #/apply etc.) | route_inventory / javascript-routes view | **X: empty (0 routes).** Hash-based SPA routes not recognized. | 1 | 7 KB | Likely works for path-style router patterns; not tested. |
| 11 | Observed traffic from a recorded flow (HAR) | inspect-web-network-capture har | **C**: 7/7 (flow) records decoded; per record method, URL, headers, post body, status, X-Api-Key value visible. Default output is only a count summary (7 records); you must select `--record N` to read detail (14 KB for 2 records). | 2 | 8-15 KB | Faithful loader/validator. HAR is plain JSON; `jq` gives the same endpoints/methods in one line. |
| 12 | Static vs observed endpoint correlation | compare-static-and-observed-endpoints | **X (no join)**: 9 observed groups (correct methods and `{numeric}` templates, e.g. DELETE /v2/api/loans/{numeric}), but 0 matches; all 5 static endpoints 'unknown' (partial-target / candidate-endpoint). Also **fails with `resource_constraint`** (100 MB fixed projection budget, no override) on the default full-semantic evidence even for a 31 KB bundle. Works only after `--semantic-analysis structure-only` evidence (47 KB) and after I hand-merged two evidence bundles in python (canonical sorting required) because the CLI accepts one `--evidence-bundle`. | 5+ | | Workflow is not usable out of the box. |
| 13 | API contract inspection (OpenAPI) | inspect-api-contract | **C**: 7/7 operations, methods, paths, ids, summary `declared 7, unknown 0`. | 1 | 6.5 KB | Works, but legacy targets rarely ship a spec; it parses what you already have. I did not test spec-vs-code drift (GraphQL operations path not tested). |
| 14 | Live page analysis with browser | list-browser-targets + analyze-web-bundle (CDP) | **P**: works; 1 script captured, 3 endpoint candidates (same 3 as static: quote/apply/rates only, since script not clicked and status/fees partial). 13 s, 4.3 MB evidence. Sourcemaps fetched. | 3 | 6-7 KB | Needs headless Chromium on a debug port you launch. |
| 15 | Scripted UI flow capture | capture-browser-scenario | **C** (needs `REA_BROWSER_NO_SANDBOX=true`; sandbox otherwise aborts Chromium): click executed, request/response events incl. POST /api/loans/quote, `x-api-key` header name captured (values withheld by design), console error 404 favicon. 2 s. | 1 | 6 KB evidence | Good deterministic evidence; network capture is opt-in (`capture.events`), default shows no events. |

### Failures / friction recorded verbatim
- `capability_unavailable` for Wakaru until `REA_WAKARU_COMMAND` set (see section 1).
- `resource_constraint: API-surface retained state ... exceed the projection representation budget. The allowance is 100663296 bytes; this release has no runtime override.` on compare-static-and-observed-endpoints.
- `evidence_integrity_mismatch: sections are not canonical: providers, records` when I naively merged two bundles.
- `capture-browser-scenario`: "The selected browser could not start ... Chromium sandboxing failed" until `REA_BROWSER_NO_SANDBOX=true` (REA's own suggestion).
- audit-release-exposure skipping files over the byte caps (256 KiB text, 1 MiB map) with status `unknown`.
- Views need exact JSON discovered from `--schema`; several of my first attempts returned `invalid_input` with a helpful `expected` list (collection names, `group_by` required, etc.).
- Evidence files: 17 MB for a 31 KB bundle; 39 MB for the 398 KB webpack bundle (semantic graph); 20-33 s analysis. `--semantic-analysis structure-only` drops it to 47 KB / 1 s.

### Not run
Vite build, inspect-electron-fuses (needs a real Electron binary), export-web-scripts, trace-web-source-location, observe-web-*, WebMCP, compare-web-captures, environment-build/serve (HAR to agent environment), GraphQL contracts, compare-source-to-bundle, jquery-based variant. Webpack with `devtool: eval`, code-splitting, multiple chunks and obfuscators (javascript-obfuscator) not tested.

## 5. Baseline comparison (same questions, plain tools)
| Q | grep / jq / prettier / source-map-explorer result |
|---|---|
| Endpoints | `grep -o -E '"/api/[a-z/]*"\|`/api/[^`]*`'` on the minified bundle returned all 5 (webpack) and all 7 (esbuild) including the `${e}/status` template and `"/api/loans/"+e`. **Better recall than REA's 4/5 and 5/7**, 0.1 s, but no method and no confidence. |
| Secrets / base URL | `grep -o -E 'https?://[^"]*legacybank[^"]*\|sk_live_\w+\|admin-debug-token-\w+'` found all 3. (REA audit found 1, skipped the large bundle.) |
| Rate tiers | `grep -o 'min:[0-9e]*,max:[0-9e]*,apr:[.0-9]*'` returned all three tiers (numbers in minified form: 1e4, 5e4, 25e4). |
| Libraries + versions | grep `VERSION="..."`/license file: lodash 4.17.21, axios 1.6.8, moment 2.29.4. source-map-explorer (with `--no-border-checks`, it errors on both maps otherwise) gives bytes by package: moment 294 KB, lodash 70 KB, axios 29 KB, app 1.2 KB. REA gives names but not versions or sizes. |
| Validation rules | `prettier` of the esbuild bundle (1901 lines; webpack 22.9k lines / 834 KB) then reading, or Wakaru output; an LLM must read it either way. With a source map the original `validate.js` is in `sourcesContent`; a 5-line script prints it verbatim, which REA does not export. |
| Source maps exposed? | `ls *.map` / `grep sourceMappingURL`. REA's check adds severity labelling but fails on large maps. |
| HAR | `jq '.log.entries[]\|[.request.method,.request.url,.response.status]'` gives the same table instantly. |
| OpenAPI | any YAML/JSON viewer or `jq '.paths\|keys'`. |
| Electron IPC / nodeIntegration | `npx asar extract` then `grep -n 'ipcMain\|nodeIntegration\|contextIsolation'`; trivial on this tiny app. REA's value is exactness on larger code (AST, alias resolution, handler location, 0 false positives) and the structured `unknown`s. |

## 6. Honest verdict (web / JS targets only)
- **Where REA adds real value**: (a) Electron/ASAR static security-relevant structure (IPC channels, handlers, window flags, preload exposure) is correct, structured and cited to source ranges; (b) Wakaru wrapper (unminify/unpack webpack5 with manifest, provenance, resource limits) is genuinely useful but Wakaru does the work and is installable on its own; (c) honest evidence model (`unknown`, `partial`, "does not establish absence") is a good fit for an auditable bank workflow; (d) browser scenario capture + CDP bundle capture work in this sandbox (Chromium + Playwright, with the no-sandbox flag).
- **Where it is marginal or worse than simple tools**: endpoint extraction missed template-literal and concatenated URLs that grep catches, returned base URL unresolved and without HTTP methods; hard-coded config/secrets/rate-tier/validation-rule discovery is not a first-class capability (secret scan has size caps and prefix-rule matching; rules/tiers only via `trace-javascript-semantics` if you already know the literal); hash routes not detected; static-to-HAR correlation produced zero joins and hits a fixed 100 MB budget with default settings; HAR and OpenAPI inspection are loaders that jq already does.
- **Usability cost**: 40 MB evidence artifacts and 30 s runs on a 400 KB bundle, a two-step analyze-then-view flow with large JSON view specs, and per-tool caps that silently degrade to `unknown`. An LLM agent has to learn those schemas; a grep+prettier+LLM pipeline needed no learning and answered more of my 10 questions on this target set.
- **Net**: for a typical legacy web front end, REA is a slower, more careful, auditable layer with some correct high-value outputs (Electron, Wakaru, audit schema) but not yet a clear win over grep + prettier/Wakaru + an LLM for the business-logic questions a bank cares about (rules, tiers, endpoints, secrets). If rebuilt, the parts worth copying are: the evidence/unknown model, the Wakaru and source-map plumbing, the Electron graph. The part that would add actual recall is something REA does not have: string-literal and template-aware endpoint resolution with constant propagation of the base URL, per-endpoint method, and a rule/threshold extractor.
- Caveat: one small synthetic app, one bundler pair (webpack5, esbuild), no obfuscation, no real SPA router, no code-splitting. The result is indicative, not statistical.
