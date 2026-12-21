# 13 eval web: REA vs Lite, held-out web area

Independent evaluator. Answers were written to `13-eval-web-answers.md` BEFORE `GROUND_TRUTH.md` was opened (the app `src`, `app/` and `tools/` dirs were never opened). Targets: `/home/user/eval/heldout/web/dist/*`, two HARs, `/home/user/eval/heldout/hostile/oneline-2mb.min.js`. REA 7.1.0 (rea-eval-web, Wakaru 1.14.0 via `REA_WAKARU_COMMAND`); Lite = `lite-prototype/web` v0.1.0. No git run, no originals modified (scratch outputs in the session scratchpad dir `ev13/`).

## 0. How to read the scores
Neither toolset has an analyzer for most business questions, but both wrap the same Wakaru, so a human/LLM can read the recovered code and answer W2, W4-W8, W10 equally with either (Tier B, shared floor: 1 unpack/recover call plus 2-3 reads of about 12 KB). The scores below are **Tier A = what each toolset's own analyzers delivered** (the product-specific part). Scale: correct 1, partly 0.5, wrong 0.

## 1. Per-question table (Tier A)
Calls = tool calls made for that question, with the shared REA analyze call counted once where first used. Bytes = stdout returned. Seconds = wall, solo run unless noted.

| Q | Topic | REA answer (Tier A) | REA score | REA calls / bytes / s | Lite answer (Tier A) | Lite score | Lite calls / bytes / s |
|---|---|---|---|---|---|---|---|
| W1 | Endpoints | Only the lazy-chunk `fetch` as an unresolved expression (no method, base unresolved) + `Za.dY` var + 3 junk rows (`content-type`, `set-cookie`, `authorization`). 0 axios calls. About 2 of 10 | wrong | 4 / 40 KB / 49 | 7 of 10 surfaced (5 with method; `/auth/login` method unknown); missed GET /accounts, POST /wires, both reports fetches. Base flagged unresolved | partly | 1 / 4.2 KB / 0.7 |
| W2 | Base URL | none | wrong | 0 extra (reuse) | `https://{r.sub}.wirehub-bank.example/v3` with provenance; no `gw` default, no `baseOverride` | partly | 0 extra (reuse) |
| W3 | Secrets | 0 findings: audit skips the 848 KB bundle ("unknown"); trace probe 4.4 MB, 0 nodes | wrong | 2 / 4.48 MB / 10 | export token (chunk) found; pk_live only as entropy lead; MISSED whsec signing secret (1), analytics id; Google key only in endpoints | partly | 1 / 1.6 KB / 0.9 |
| W4 | Validation rules | no tool | wrong | 0 | 1 of 5 core rules (approver) + an axios false positive | wrong | 1 / 1.7 KB / 0.9 |
| W5 | Fee tiers | no tool | wrong | 0 | domestic + international tables + express 30; missed fxMarkupBps | partly | 1 / 1.9 KB / 0.7 |
| W6 | Express domestic 12,000 | none | wrong | 0 | 55 (agent computes from the table) | correct | 0 extra |
| W7 | Signed headers + signature | none (trace: 0 nodes) | wrong | 0 | none ("headers not extracted") | wrong | 0 |
| W8 | Unsigned endpoints / credentials | none | wrong | 0 | endpoint list only, no header association | wrong | 0 extra |
| W9 | Lazy chunk | partial `${base}/reports/${r}/export.csv...` + audit branch; no token, no load mechanism | partly | 0 extra | export token + readable unpacked chunk; fetch calls missed, load mechanism not stated | partly | 1 / 1.7 KB / 0.7 |
| W10 | Click "go" | none | wrong | 0 | none | wrong | 0 |
| W11 | HAR only | 9/9 requests, all 200, X-WH-Signature on exactly records 2, 3, 5, X-Export-Token flagged | **correct** | 2 / 49 KB / 3.5 | correlation tool, not a HAR lister: 5 observed groups, no statuses, no headers; cannot answer signatures | wrong | 1 / 3.2 KB / 1.1 |
| W12 | Map: secret file + file list | file list (64 of 70 on page 1; incl. signing.js); cannot say which file defines the secret (audit skips the map; no secret scanner) | partly | 3 / 131 KB / 9 (+39 analyze) | `src/signing.js` line 3 `REQUEST_SIGNING_SECRET` (masked) + 70 sources (8 app, 62 dep), exposed flag | **correct** | 2 / 10.6 KB / 1.8 |
| W13 | Cross-build same facts | same lone reports-fetch fact in all 5; no secret in any | wrong | 8 / ~120 KB / ~125 (4 analyses in parallel) | export token, tables, endpoints in all 5; whsec found in 3 of 5 (missed on both no-map minified builds); lib versions vary (weak/absent); builds' differences visible | partly | 15 / ~45 KB / ~20 |

**Totals (Tier A):**

| | correct | partly | wrong | points /13 | tool calls | bytes | wall s |
|---|---|---|---|---|---|---|---|
| REA | 1 | 1 | 11 | 1.5 | about 18 | about 4.9 MB (4.47 MB is one trace call; about 0.43 MB without it) | about 195 (the 4 build analyses ran in parallel, about 110 s) |
| Lite | 2 | 6 | 5 | 5.0 | about 31 (more calls, because it runs per-build) | about 90 KB | about 30 |

Per point of correctness: REA about 12 calls, about 130 s, 290 KB (excl. trace) per point; Lite about 6 calls, 6 s, 18 KB per point.
Tier B (shared): both toolsets' Wakaru output answered W1-W10 correctly in my reading (W1 11/11 endpoints, W2-W10 fully), at 2.4 s / 10.6 KB (REA recover) vs 0.7 s / 1.7 KB (Lite unpack) plus about 12 KB of reading. Tier B is not a differentiator, and it measures the reader, not the tool.

### Failures that favour each side
- REA favoured: W11 (HAR decode, lossless, complete: Lite has nothing comparable); REA is honest ("unknown", "skipped_members: 1", "inline JS not analyzed") where Lite sometimes says `partial: false` while missing whole call classes (fetch, wrapper literals); REA never reports a wrong endpoint as a real one except the 3 header-name rows tagged low-confidence candidate.
- Lite favoured: everything else with structured output (W1, W2, W3, W5, W6, W12, W13), 100x cheaper.
- Both fail: W7, W8, W10 (behaviour: signing scheme, which calls sign, click-flow). Neither has an analyzer; reading code is the only path.

## 2. Overfitting check on Lite (tuned on the seen sample)
The held-out gaps are a pattern: each is a style that the seen app did not use.
- **fetch() not handled** (seen app: axios only): both lazy-chunk endpoints missed in all 5 builds.
- **Wrapper with a bare path argument** `Va("GET","/accounts")`, `Va("POST","/wires")`: not recognised. Seen app had URLs as string literals at the call.
- **Rules need a literal bound and a message in one condition**; the held-out validator uses named constants and regex variables with `errors.push(...)` -> 1 of 6 rules (seen: 6/6).
- **Secrets by name** (`REQUEST_SIGNING_SECRET`): found in 3 builds with names, missed in 2 minified; `whsec_` prefix and the maps/admin tokens are not pattern-detected (the seen app's `sk_live_` was). This is the most serious: the headline secret (99.7% deep) is found only when the variable name survives.
- Constants tool needs array tables; the `fxMarkupBps` object is missed.
- Library versions: weak on esbuild, lodash missing in one build. The selftest-only evidence was optimistic: README says "tested on one synthetic app", so the 6/6, 5/5 results on the seen samples did not transfer. Still, even degraded, Lite's results are far above REA's on this app, and every miss is a documented limitation class that is cheap to widen (fetch, wrapper arg, `whsec_` / `AIza` / `pk_live` / `rpt-` patterns, object tables).

## 3. Rubric (web)

| # | Dimension | REA | Lite | Verdict |
|---|---|---|---|---|
| 1 | Correctness (held-out) | 1.5/13 Tier A; strongest: HAR decoding | 5.0/13 Tier A; strongest: source-map + endpoint + tiers | Lite higher overall, but REA wins W11 (rule 1 not satisfied as stated) |
| 2 | Efficiency | 40 s analyze + 40 MB evidence per build, 16 KB stdout, 400-1000 MB RSS; hand-built view JSON; one 4.47 MB stdout | 0.1-1.7 s per tool, 1-8 KB pages, paged with `next_cursor` | Lite clearly better |
| 3 | Evidence quality | evidence id, provider+version, subject sha256, parameters (not the literal command), very detailed limitations/unknowns (about 10 of the 20 KB is generic boilerplate), honest `unknown` on skips | id, tool+version, input sha256, command string, parameters, `partial`, short limitations, raw_path. `partial` flag not calibrated (false while missing fetch calls) | Both meet the bar; REA's unknown-handling is better calibrated, Lite's is leaner and carries the command |
| 4 | Robustness (oneline 2 MB) | direct file rejected with a clear `unsupported_target`; via directory: success, 50.9 s, 1.02 GB RSS (heap-capped, semantic node limit reached, flagged); audit skips (unknown) | every tool 5.9-7.4 s, 235-350 MB, scanned past 2 MB, found `API_BASE + "/limits/" + MAX_WIRE` and a tail constant | Lite better on cost; neither hung or crashed |
| 5 | Unique capabilities | see ledger | | |
| 6 | Safety | static only for analyze/audit/recover; capture-browser-scenario/analyze-web-bundle run target code in Chromium (opt-in; I did not run them); Wakaru under prlimit; no orphans seen | parse-only (acorn); Wakaru in own process group + prlimit + timeout + output cap; timeout test: killed at 30 s, prettier fallback, `partial:true`, 0 orphans | Equal or Lite slightly better (timeout verified); REA timeout kill not tested |

## 4. Unique-capability ledger (REA does, Lite cannot)

| Capability | Evidence in this test | Needed for bank web legacy? |
|---|---|---|
| HAR / mitmproxy / SAZ / qlog lossless decoder (W11) | worked, complete | **Needed**, but trivially coverable: `jq` one-liner or a 30-line Lite tool. Not yet built in Lite. |
| Electron/ASAR graph (IPC, windows, preload, fuses) | not run here (03-web-js: correct on seen asar) | Not needed for typical bank web front ends; needed only if Electron thick clients are in scope (Lite already lists IPC/webPreferences structurally) |
| Browser capture: CDP bundle capture, scripted scenario, screenshots, WebMCP | not run (03 report: works with `REA_BROWSER_NO_SANDBOX`) | Not needed for static legacy review; possibly useful later for SSO/anti-bot SPAs |
| Semantic JS graph + `trace-javascript-semantics` | 40 MB evidence, 0 useful facts; trace returned 4.47 MB / 0 nodes for a literal that exists | Not needed (unproven value on this target) |
| `compare-application-versions`, `compare-source-to-bundle` | not run | Potentially needed (source-vs-deployed drift); not tested, so not credited |
| `inspect-api-contract` (OpenAPI) | not run (03: works) | Not needed (jq/any viewer) |
| Canonical evidence bundles, compare, export | platform feature, not web-specific | Platform-level, covered by the vendored core regardless of area |
| Lite-only (for completeness) | constant-folding endpoint resolver, rules/tables, unbounded secret scan, library versions, source-map recovery to disk, no size cap | the exact things the web questions asked for |

No "needed" capability remains uncovered once a HAR lister is added to Lite.

## 5. Bugs found
REA: (1) `audit-release-exposure` skips >256 KiB files and >1 MiB maps; every real bundle and the webpack map yields "unknown"; (2) endpoint extractor ignores axios and emits header names (`content-type`, `set-cookie`, `authorization`) as candidate endpoints; (3) `trace-javascript-semantics` dumped 4.47 MB to stdout for a no-result query; (4) analyze rejects a single file (needs directory + `--source-path`); `inspect-analysis-view` needs hand-built JSON (2 of my first 4 specs rejected); (5) a 2 MB one-line file takes 1 GB / 51 s; (6) default HAR call returns counts only for a 41 KB result (32 KB agent budget).
Lite: (1) fetch() unsupported; (2) wrapper-call literal paths not detected; (3) `partial:false` despite blind spots; (4) secrets: no value-pattern for `whsec_`, `AIza`, `admin-*`; name-dependent; (5) rules: identifiers not resolved, axios false positive; (6) `har` is a join tool with no HAR listing and "headers not extracted"; (7) `sourcemap` paging 21 pages for 70 sources.

## 6. VERDICT (web area): HYBRID, tool by tool

Strict application of the REPLACE rules: rule 1 fails (REA correct on W11, Lite wrong), rule 3 is close (evidence record present, `partial` miscalibrated), rule 5 passes only if a HAR lister is added. So this is not a clean REPLACE yet, but Lite is better on every other rule (correctness 5.0 vs 1.5 of 13, cost 20-100x lower, robustness, safety).

| Tool / job | Side | Reason |
|---|---|---|
| Endpoint extraction, base URL, source-map exposure + recovered sources, constant/fee-table extraction, secrets scan, library versions, per-build comparison | **Lite** (after the small fixes below) | REA either returned nothing (secrets skipped, 0 rules, 0 tiers) or 1 of 10 endpoints |
| Wakaru unpack/recover | **Either / identical** (same Wakaru bytes). Keep one wrapper; Lite's is lighter, REA adds provenance/manifest | tie |
| HAR / capture decoding (`inspect-web-network-capture`) | **REA** (keep) or write a Lite lister; do not use Lite `har` for listing | REA correct, Lite cannot |
| `analyze-javascript-application` semantic graph, `trace-javascript-semantics`, `audit-release-exposure` credential/map checks | not recommended for the web wave-1 flow (cost 40 s / 40 MB / 1 GB, results empty here); keep available but out of the default path. DROP only after a prune spike (out of scope here) | no measured value on this app |
| Electron, browser capture, OpenAPI, compare-source-to-bundle | **REA** retained, untested here, not needed by this question set | ledger |

Required Lite fixes before treating it as the primary (all small, all on documented limits): add `fetch`/`XMLHttpRequest`/`navigator.sendBeacon` call detection; resolve wrapper calls where a path literal is an argument; value-pattern secrets (`whsec_`, `AIza`, `pk_live_`, `rpt-`, `Bearer <literal>` fallbacks) independent of variable names; rules: fold identifiers/regex variables used in `if (...) errors.push(msg)`; object-valued tables (`fxMarkupBps`); a HAR lister with status and headers; set `partial: true` (or an explicit `coverage` list) when fetch/XHR or wrappers were present but unsupported. Re-measure on this held-out set after fixing (the held-out set is now burned for those fixes, so use a fresh second sample).

## 7. Evidence limits of this test
- One synthetic app (one family, 2 bundlers, 5 builds), no obfuscation, no framework, no Vite, one HAR flow; n=13 questions, single evaluator.
- Tier B reflects my reading ability, not a tool; I read Wakaru output before recording answers (allowed: built artifacts only). The Tier A scoring is conservative for REA: its documented flow (`trace-javascript-semantics` with a known literal) was probed once with a literal; `compare-application-versions`, Electron, browser capture, OpenAPI, `export-web-scripts` were NOT run. REA settings were defaults (no `semantic_precision` tuning, semantic node retention hit its cap); tuning might raise REA's recall somewhat, but not for secrets (hard size cap) or rules (no tool).
- Timings: REA's 4 build analyses ran in parallel (about 100-110 s each; 39 s solo for webpack-nomap). RSS from child max, approximate.
- Lite's REPLACE-grade claim from its own write-up (5/5, 6/6 on seen samples) did not hold on the held-out set; this evaluation's Lite numbers are the only fair ones.
- Lite is untested on code-splitting before (now tested: lazy chunk handled for secrets/unpack, missed for fetch), obfuscators, and Electron here.
