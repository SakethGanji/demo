# Validation 06: Lite prototype, web / JavaScript

Code: `/home/user/demo/lite-prototype/web/` (Node 22, acorn + prettier, optional Wakaru). Tuned and tested on the SEEN samples in `/home/user/eval/web` only. The held-out set was not read, and nothing here is validated against it yet.

## Design
- One CLI, one tool per question. Each tool returns an evidence record: id = sha256 of the canonical JSON of the record, tool + version, input sha256, command, parameters, `partial` flag, limitations, raw-output sha256 and a `raw_path` to the full output. Default page <= 8 KB (compact JSON, summary first, `next_cursor`, `page <id>` command). Largest page seen in the self-test: 8.1 KB incl. headers (budget counts items; fixed head is not trimmed).
- Parsing: acorn only. Never executes target code. A parse failure is reported as a limitation for that file; regex scans still run.
- Constant folding (the piece REA lacks): string literals, templates, `+` concatenation, `.concat`, `new URL(p, base)`, identifiers resolved through lexical scope (reassigned or shadowed bindings resolve to nothing), `baseURL` config. Unresolved parts are rendered as `{name}` and flagged ("URL begins with runtime value: base unresolved").
- Source maps: recovered `sourcesContent` is analysed together with the shipped bundle and the results are de-duplicated (maps can be incomplete: webpack dropped `validate.js` from the map, so map-only analysis lost the validation rules; found by self-test, fixed).
- Secrets scan: every text file, no size cutoff, binary files listed as skipped, maps scanned per source entry; patterns + AST (header values, `'Bearer ' + literal`, credential-named props/vars resolved through constants) + entropy. Values are masked.
- Supervision: Wakaru runs with `prlimit --as --cpu`, own process group, wall timeout, output cap, group SIGKILL. Verified: a hung fake Wakaru is killed at the timeout, no orphan left, falls back to prettier with a limitation.

## Size (wc -l)
cli 36, lib/core 98, lib/ast 100, lib/sources 85, lib/units 14, tools: endpoints 115, secrets 65, rules 40, constants 27, electron 40, har 27, identify 28, libs 22, routes 20, unpack 31, sourcemap 11, index 16 = ~790 lines (lines are dense; long lines in tools/*.js). Under the 1,000 target.

## Tools
identify (webpack/esbuild/vite/rollup/browserify/parcel/obfuscator signatures + map sources + minified flag), unpack (Wakaru `--unpack --provenance`, else prettier; source-map recovery), sourcemap (exposure report), endpoints, secrets, rules, constants (tier tables + keyword constants), libs (name+version), routes (hash, path-router, ngRoute, ui-router, history), har (correlation), electron (ASAR reader, IPC, webPreferences, contextBridge, loadURL, shell.openExternal, CSP/webview in HTML).

## Self-test vs REA (seen samples; REA numbers from 03-web-js.md)
| Question | REA | Lite |
|---|---|---|
| Endpoints, webpack no map (5 true) | 4/5, no methods, base unresolved, no template | **5/5**, all with method, full base URL, `/api/loans/{o}/status` template |
| Endpoints, esbuild min (7 true) | 5/7 | **7/7** with methods; DELETE concat and template included |
| Endpoints, webpack+map | n/a | 7 (map adds tree-shaken `adminAudit`, flagged `in_bundle:false` for audit-log) |
| Base URL | not found | found, plus `config property`/`const` provenance |
| Body keys | none | quote: `amount,term,apr,fee` via IIFE-inlined wrapper (webpack) and call-site union (esbuild); apply not found (arg is a variable) |
| Secrets | 1/2 (skips >256 KB) | stripe key + X-Api-Key header + `Bearer admin-debug-token` all found where present in the file. In the nomap webpack bundle the admin token is genuinely absent (tree-shaken), so 1 real secret there and 2 in the map/small build. Scanned 1.8 MB incl. the map. 3 low-confidence entropy leads of which 2 are noise (lodash/moment strings) |
| Validation rules (6 true) | 0 | **6/6** with messages and bounds (all 3 bundle types) |
| Tier table / fee / late fee | 0 | table 3/3 rows (all builds); fee 0.0125 and 35 as adjacent constants (minified) or named constants (map) |
| Libraries + versions | names only, no versions | axios 1.6.8, lodash 4.17.21, moment 2.29.4 on webpack (with module counts and bytes from map); esbuild small: axios 1.6.8 weak; dist-es: lodash name without version |
| Hash routes | 0 | 3/3 (#/apply #/status #/admin), also in source-map and nomap builds; esbuild small has none in code (index.js not in that build) |
| Source map exposure | unknown on large map | found on all, 182 sources / 3 app (webpack), 48/4 (esbuild) |
| Electron asar | correct | IPC `loan:export`, `app:quit`, nodeIntegration=true, contextIsolation=false: same answers |
| HAR correlation | 0 joins | flow.har vs site-small: 5 matched, 2 static-only (admin, delete), 0 HAR-only; flow2 vs webpack: 5 matched, 2 HAR-only (calls only the other bundle makes) |
| Cost | 30 s, 17-40 MB evidence | 0.1-0.5 s per tool on 400 KB bundle; evidence 1-5 KB per record plus raw file; whole 5 target x 8 tool run 12 s |

## What could NOT be replicated, and why
- REA's Electron graph and semantic engine: no cross-file data-flow, no IPC argument flow into fs/exec sinks, no alias resolution beyond names. Lite lists IPC/webPreferences correctly but does not trace what a handler does. For a bank, "which IPC handler reaches `fs.writeFileSync`" is a real question; Lite cannot answer it. REA answered only the structural part in this test too, but it has the machinery.
- REA's provenance to byte ranges (Wakaru `--provenance` is passed through but Lite does not index it), `trace-javascript-semantics`, browser/CDP capture and scenario recording, WebMCP, electron fuses (needs binary), compare-source-to-bundle. None were exercised by Lite; browser capture is simply not built (could wrap Playwright/CDP, not done).
- OpenAPI inspection: not built (jq does it).

## Weaknesses (honest)
- Constant folding is lexical and syntactic. Base URLs built from runtime config (`window.CONFIG.api`, env injection, fetched JSON) stay unresolved (flagged). Values assigned through destructuring, object spreads, or function returns are not followed.
- Request body keys are only found when a literal object reaches the call directly or through a wrapper whose call sites are visible. `submitLoan(f)` with a variable stays unknown.
- The rule finder needs a human-readable message guarding the condition. Silent clamping, rules inside a library-like validator (yup/zod schemas, `.min(5)`), and messages built dynamically are missed. Not tested on yup/zod/Angular forms.
- Scalar constants are found by finance keywords in names; mangled scalars not next to a table are missed. "maxContentLength -1" style noise appears at low confidence.
- Library versions rely on fingerprints and VERSION strings: weak or absent on esbuild/dist-es builds.
- Entropy findings are noisy (2 of 3 on webpack are lodash/moment text). They are labelled low.
- Matching to HAR is path-template based, host-agnostic; it cannot tell two clients with the same path apart.
- Tested on one synthetic app, 2 bundlers (+1 esbuild unminified), no obfuscation (obfuscator.io string arrays are only identified, not decoded), no code splitting, no real SPA router (path-style routing code was never exercised), no Vite. 5 Wakaru calls total. Robustness spot checks only: malformed JS, binary file, 7.8 MB file (secret found past the old 256 KB cutoff), missing path (clean JSON error), hung child (killed).
- Identify is low-confidence on unminified esbuild and scope-hoisted output (dist-es once reported rollup/unknown).
- Evidence ids are deterministic per input+parameters+output; there is no signing or store integrity check.

## Verdict input for the web area (not the decision)
On the seen samples Lite beats REA on every business-logic question (endpoints, methods, base URL, secrets, rules, tiers, routes, versions, HAR join) at about 100x lower cost, and ties on Electron structure. It loses on depth (Electron/IPC data-flow, browser capture, semantic trace). Whether that holds on the held-out set is unmeasured.
