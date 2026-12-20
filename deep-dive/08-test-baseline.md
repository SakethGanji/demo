# 08 - Test baseline: build/test infrastructure and parity-oracle potential

Analyst 8 of 8. Repo: morluto/rea @ 49065a6 (shallow clone), package `rea-agents` 7.1.0, MIT.
All runs were done in a copy, `/home/user/morluto/rea-build` (original untouched).
Host: Linux, 4 cores, 15 GB RAM, **Node v22.23.5**, npm 10.9.9, Python 3.13, JDK + gcc/clang/go/cargo present.
Nothing from tests/fixtures was executed outside the vitest runner.

## 1. Tooling

**Toolchain pins.** `.nvmrc` = 24.24.0; `engines.node` = `^22.23.4 || ^24.22.1 || >=26.12.1`; `packageManager` npm@11.21.3; `.npmrc` sets `engine-strict=true`. ESM (`"type":"module"`). 44 runtime dependencies, 30 devDependencies, 1 optional (`frida`). Notable dev stack: TypeScript **7.0.2** (native Go/Rust `tsrs` checker is used for typecheck, official `tsc` for the emit), vitest 5.1.2, turbo 2.11, oxlint + oxlint-tsgolint, oxfmt, knip, jscpd, stryker, rolldown, vitepress, release-please.
Runtime deps worth noting for a rebuild: `@modelcontextprotocol/{client,server}`, `zod`, `ajv`, `@babel/parser`, `isomorphic-git`, `openpgp`, `playwright-core`, `pino`, `evmole`, `@xterm/headless`, `@lydell/node-pty`, `@napi-rs/lzma`, `ws`.

**Scripts.** ~290 npm scripts. Roughly: build (`build`, `compile`, `artifacts:*`), static gates (`check*`, `lint`, `knip`, `jscpd`, `verify:architecture-guards`, `verify:module-boundaries`, `verify:test-discovery`, `verify:mutation-targets`), test (`test:local|focused|changed|fast|built|boundary|mcp|acceptance|integration|python|coverage|ci:shard|mutation:reverse-tools`), and ~150 `verify:*` scripts, which are standalone "real toolchain" verifiers (ghidra x ~25 architectures, hopper, ida, jeb, frida, adb, cutter, rizin, browser, electron, android, firmware, 12 agent-client registration verifiers, etc.). Most call `npm run build:cached` first (turbo, cached `artifacts:skills`).
`docs/development/testing.md` is the canonical guide (read in full); CONTRIBUTING.md defers to it plus per-skill procedures under `.agents/skills/`.

**Build.** `compile` = `clean-build-output` -> `tsc --noCheck -p tsconfig.build.json` (emit only, no typecheck) -> record catalog digests, `dist/mcp-catalog.json`, CLI command list -> `bundle-runtime.mjs`. Type safety is a *separate* `typecheck` task (application + scripts via `checkJs`). A recorded MCP catalog (293 tools, with full and compact output schemas, 6 prompts, tool families) is baked into dist and used for fast stdio startup.

**CI (43 workflows).** `ci.yml` (about 1,700 lines): change classifier -> `static` (architecture guards, new-comment rejection, typed lint on changed files, workflow lint) -> `static-deep` (compile, metadata, jscpd, TODO scan) -> `python` (Python bridge tests) -> `test-source` (domain/services/adapters/composition/conformance/evaluation, no build) -> `test-shard` (built projects sharded, with v8 coverage) -> `reverse-tools-quality` (coverage + mutation preflight) -> `build` (package, knip, Windows/macOS gated selections) plus a macOS (macos-15) and a Windows job. `ci-full-pr.yml` = label-gated full qualification. `mutation.yml` = nightly Stryker (2 suites, 90-min timeout). 24 `real-*.yml` workflows are `repository_dispatch`/manual lanes that run the real tools (Ghidra Windows, Hopper, Rizin, Cutter, Termux, browsers, JVM, APK signature, pcap...). Also codeql, scorecard, pages, release, release-recovery, sqlite-runtime (Node 22/24/26 matrix), nativeaot-fixtures.

### Test layers (from `scripts/lib/test-projects.mjs`; each test file must be owned by exactly one vitest project)

| Layer / project | Location | Needs build? | What it verifies |
|---|---|---|---|
| domain (`isolate:false`) | `src/{contracts,domain,kernel,ports}/**/*.test.ts` | no | pure logic, schemas, parsers, value objects, contract definitions |
| services | `src/application/**` | no | application services/orchestration with fake ports |
| adapters | `src/<~60 provider dirs>/**` (ghidra, hopper, ida, frida, adb, artifacts, native, browser, sqlite ...) | no | provider adapters, wire protocols, binary format readers; most use `fakeGhidra.mjs`, `fakeHopper.mjs`, fake CDP browser, etc. |
| composition | `tests/composition` | no | factory wiring, capability declarations, service bindings, optional-adapter failure isolation |
| conformance | `tests/conformance` | no | capability/catalog/README/doc consistency, provider capability cases, release config, plus C/Swift/ObjC/ASM *sources* for the real-toolchain fixtures |
| evaluation | `tests/evaluation` | no | meta-tests: lint rules (`no-locale-compare`, `no-shared-module-mock`), import-cycle guard, test deadlines, CI test selection, NativeAOT build script |
| boundary | `tests/boundary/**` (excl. cli/mcp/process) | yes (dist) | feature behaviour across the compiled boundary; many subdirs (android, jvm, javascript, native, firmware, providers...) |
| cli-boundary | `tests/boundary/cli` | yes | CLI parsing/output/exit codes, golden parity text |
| mcp-boundary | `tests/boundary/mcp` | yes | MCP server over stdio/in-memory against the built runtime |
| process-boundary | `tests/boundary/process` | yes | subprocess lifetime/cleanup |
| acceptance | `tests/acceptance/**` | yes | end-to-end CLI and MCP workflows, per format/tool |
| process-global | `tests/process-global` | yes | tests that mutate process-wide state (env, signals, stdio) and so cannot share a worker |
| python | `scripts/run-python-tests.py` | partly | 71 Python test files: bridges (ghidra, hopper, ida, cutter, mitmproxy, pwndbg, native) and analysis-efficiency checkers |
| `verify:*` real-toolchain | `scripts/verify*` | yes + external tools | NOT vitest. Run the actual Ghidra/IDA/Frida/adb/etc. against built fixtures. |

Tests use `isolate:false` for several projects, and a per-test `testDeadlines` policy, a `ciTestSequencer`, temp-dir hygiene and process-lineage checks (`processOwnershipRunner`). Local concurrency is capped at 2 vitest workers (4 on GitHub runners), which matters for run time below.

## 2. What I actually ran

All commands from `/home/user/morluto/rea-build`. Outbound proxy needed no special handling for npm.

| Step | Command | Result | Time |
|---|---|---|---|
| Node check | `node -v` | v22.23.5 vs `.nvmrc` 24.24.0. Satisfies `engines` (`^22.23.4`) so `engine-strict` passes; **not** the pinned version | - |
| Install | `npm ci` | OK: 698 packages added, node_modules 932 MB, frida optional dep installed | 16 s |
| Build | `npm run build` (turbo -> metadata:check, compile, artifacts:skills) | **PASS**, `dist/` 81 MB, `mcp-catalog.json` with 293 tools | 18.7 s |
| Typecheck | `npm run typecheck` | **PASS** (0 errors) | 26 s |
| Lint | `npm run lint` | **PASS**: 9,674 files, 0 errors, **5,814 warnings** (max-lines-per-function 1,535; max-params 1,326; complexity 1,321; max-depth 583) | 43 s |
| Knip | `npm run knip` | PASS (no findings) | 33 s |
| jscpd | `npm run jscpd` | 8,411 files, 6,510 clones, **2.70% duplicated lines** (reports; the 4% threshold not exceeded) | 6 s |
| Arch guards | `npm run verify:architecture-guards` | PASS, 3,731 source files | 8.6 s |
| Module boundaries | `npm run verify:module-boundaries` | PASS, 5,867 files | 7.7 s |
| Test discovery | `npm run verify:test-discovery` | PASS, "all 4515 test and spec files discovered exactly once" | 4 s |
| Mutation target guard | `npm run verify:mutation-targets` | PASS (2 configs) | 1 s |
| Comment lint | `npm run lint:comments` | PASS (silent) | 2.8 s |
| composition + conformance + evaluation | `node scripts/run-vitest.mjs --project composition --project conformance --project evaluation` | **131 files, 2,028 passed, 1 skipped, 0 failed** | 45 s |
| domain + services + adapters (all source tests, `test:fast`-equivalent) | `node scripts/run-vitest.mjs --project domain --project services --project adapters` | **2,005 files; 40,799 tests: 40,721 passed, 2 failed, 76 skipped.** | 575 s (9.6 min) |
| Python | `npm run test:python` | **72 tests OK** | 37 s (incl. npm pre-steps) |
| acceptance (sample) | `node scripts/run-vitest.mjs --project acceptance`, **killed by me** after the first 38 of 449 files | 38 files / 607 tests, **0 failures** in those files. Rate about 25 s per file on this box, so the full project would take about 2-3 h. NOT completed. | ~16 min |
| mcp-boundary + cli-boundary (sample) | same runner, 900 s timeout (exit 124, i.e. NOT completed) | 185 files / 3,284 tests finished; **5 files with 11 failed tests** (below) | 15 min |

**Why the failures happened** (honest classification):
- `src/deb/DebPackageParser.test.ts` "refuses a truncated zstd control member" and `src/sqlite/SqliteDatabaseWorkerShortHeader.test.ts` "reports a SQLite header cut ... as truncated" (got `unavailable` instead of `truncated`). Both rely on Node built-ins (zlib zstd, `node:sqlite`, which are experimental and version-sensitive). I ran Node 22.23.5, not the pinned 24.24.0. Most likely a Node 22-vs-24 behaviour difference, but I did **not** re-run on 24.24.0, so this is a hypothesis. The repo even has a dedicated multi-Node `sqlite-runtime.yml` job, which supports the idea that these are Node-sensitive.
- `tests/boundary/cli/closedStdout.test.ts` "stops quietly when the reader closes during streamed JSON": expected exit 141 (SIGPIPE), got 1. Re-run in isolation: still fails. Likely a sandbox/shell stdio/pipe artefact of this container (unverified).
- `runtimeUrlPrefixMappingCli`, `cliRetainedEvidence`, `javascriptApplicationJsonOutput`, `javascriptApplicationProgress` failures: seen only in the long loaded run. `runtimeUrlPrefixMappingCli` passed 3/3 when re-run alone, so at least that one is load/timing-sensitive (2 workers on a 4-core VM already saturated). The other three I did not re-run in isolation, so cause is **undetermined**.
- None of the observed failures was caused by missing Ghidra/IDA/Java/Frida/adb, because the default suites do not need them (see section 3). I saw no failure attributable to a genuine logic bug in REA, but 11 failures in the built layer are not fully explained.

Not run: `verify:*` real-toolchain lanes (no Ghidra, IDA, Hopper, Rizin, Cutter, adb, Frida server, dotnet, swift here), `process-global`, `process-boundary`, the full `boundary` project, full `acceptance`, mutation testing (Stryker), coverage runs, full `check`, `docs:build`, `verify:package`, macOS/Windows lanes.

## 3. Test inventory

Counts are from the filesystem plus my own regex (`it/test/mcpTest/processTest(.each...)(`). The runner's own count of source tests is higher because of `it.each` expansion (runner: 40,799 source tests from 2,005 files; regex: 22,930 cases).

| Layer | Files | Test cases (regex, undercount for `.each`) | LOC |
|---|---:|---:|---:|
| src co-located (domain, services, adapters) | 2,005 | 22,930 (40,799 per runner) | 752k |
| tests/boundary | 1,816 | 11,698 | 612k |
| tests/acceptance | 449 | 1,327 | 112k |
| tests/process-global | 113 | 577 | 32k |
| tests/evaluation | 52 | 345 | 9.6k |
| tests/conformance | 48 | 311 | 10.7k |
| tests/composition | 32 | 276 | 14.5k |
| **Total** | **4,515** | **~37,500 (regex) / 55k+ with each-expansion** | **1,543,365** |

Production source is only 933k LOC of non-test `.ts` in `src/` (68 MB on disk incl. tests), so tests are roughly 1.65x the code. `git ls-files` = 11,105 files. The "1.6M-line test suite" is correct: 1.54M LOC in `*.test.ts` alone (plus ~0.4M of helper/fixture code under tests/).
`src/` test directories by file count: domain 776, application 340, artifacts 157, process 111, native 92, browser 83, ghidra 51, contracts 41, desktop 37, server 27.

**Fixtures.** `tests/fixtures` is only 4.2 MB (676 files); `tests/support` 1.1 MB. Almost everything is TypeScript *builders* that synthesize binary formats in memory or in temp dirs at test time (e.g. `elfAndroidPacked.ts`, `godotPck.ts`, `hermesBytecode.ts`, `espImage.ts`, `evtxLog.ts`), plus fakes of the external tools (`fakeGhidra.mjs`, `fakeHopper.mjs`, `fakeCdpBrowser*.ts`, `fakeAgentEnvComputer.ts`). Committed non-code files: 142 `.txt`, 111 CLI golden text captures (`tests/fixtures/cli-parity`: complete-bash, error, help, output, schema, terminal, llms, version, discovery), `tests/fixtures/golden` (real `NSKeyedArchiver`/`assetutil` captures with provenance.json), Java/Smali/Swift/C sources for fixtures built by `npm run build:fixtures` (needs gcc/clang/javac/swiftc, writes to `build/conformance`). **No compiled third-party binaries are committed** ("Compiled binaries and catalogs are not committed"); only a LICENSE-bearing graphql fixture and small hand-written inputs. This is good news for a bank: no opaque blobs, but it means fixture realism relies on the builders in the TS code being right.

**External tools.** By skipIf count in tests: `skipIf(process.platform === "win32")` 1,154; darwin-only 99+10; linux-only 84; windows-only 37; `rizin===undefined` 8; `jdk===undefined` 8. Mentions of tools in test files (src+tests): ghidra 311, adb 276, hopper 236, rizin 69, ida 86, frida 33, cutter 41, jeb 32, apktool 41; but 151 test files use the fake Ghidra/Hopper. So the default suites are **hermetic**: no Ghidra/IDA/Hopper/Frida/adb/Cutter/JEB is required, and the real engines are exercised only by the ~150 `verify:*` scripts and 24 `real-*` workflows, which are NOT part of `npm test`. Java/rizin/gcc are used opportunistically (skipped when absent). macOS-only tests are gated and run on a macos-15 CI job; a "curated" Windows lane exists.

## 4. Can the tests act as a parity oracle for a rewrite?

**Short answer: only a small slice, and not without re-plumbing.** Everything is vitest/TypeScript. Even tests that spawn the real CLI or MCP server via stdio import REA's own TS for schemas, contracts and builders. A Python (or any other language) rebuild cannot run any of these files unchanged; it can reuse them only as (a) a specification to port or (b) via a small adapter that points the existing harness at a different executable.

**Method.** For every `*.test.ts` I parsed relative imports, resolved those landing in `src/`, and detected a "process harness" (uses `createSharedCliRunner`/`cliFixture` -> spawns `node scripts/rea.mjs ...`; or `connectLocalToolsMcp`/`StdioClientTransport` -> spawns `scripts/rea.mjs mcp` over stdio; `streamableHttpProcess`). Tests using `mcpTest`/`InMemoryTransport`/`createServer(` run the server **in-process** and are not black-box. Counts are file-level, cases by regex.

| Tier | Definition | Files | Cases | LOC |
|---|---|---:|---:|---:|
| T1 | spawns real CLI/MCP process, **zero** direct `src/` imports | 204 | 545 | 31.9k |
| T2 | spawns process, imports only `src/contracts` (tool schemas) | 17 | 45 | 3.6k |
| T3 | spawns process, <=3 other `src/` imports (typically a Zod schema/domain type to validate output) | 373 | 1,168 | 86.6k |
| T4 | spawns process, >3 `src/` imports (deep coupling) | 171 | 1,086 | 78.9k |
| T5 | no harness, no src imports (fixtures-only, scripts, docs/consistency) | 382 | 2,149 | 81.0k |
| T6 | **white-box**: imports `src/` internals, no process harness | 3,368 | 32,471 | 1,261k |

- **Directly black-box (T1+T2) = 221 files (4.9%), ~590 cases, ~35k LOC (2.3% of test LOC).**
- **Black-box with light schema coupling (T1-T3) = 594 files (13.2%), ~1,760 cases, ~122k LOC (7.9%).** Plausibly portable by regenerating assertions against JSON Schema instead of Zod.
- **All process-spawning tests (T1-T4) = 765 files (17%), ~2,850 cases, ~201k LOC (13%).**
- **White-box (T6) = 3,368 files (74.6%), 32.5k cases (about 87% of cases), 1.26M LOC (82%).** Not reusable. Includes 1,844 co-located unit tests and 1,275 `tests/boundary` files that import internals (despite being named "boundary", those call compiled/source modules directly).
- Layer detail: acceptance is the best candidate: 449 files, 338 (75%) are T1-T3 and 93 more are T4; only 15 are pure white-box. In `tests/boundary`, 250 files (14%) are T1-T3 and 1,275 (70%) are T6. `composition`, `conformance`, `process-global`, `src/` co-located are overwhelmingly white-box or fixture-only.
- **Transitive caveat (important):** a separate transitive-import check showed that nearly every acceptance/boundary test reaches `src/` through shared helpers in `tests/fixtures` and `tests/support` (e.g. 431 of 449 acceptance files; only ~58 boundary and ~15 conformance/32 evaluation/5 process-global files have a closure free of `src/`). So even T1 tests need their *helpers* ported or decoupled (cliFixture imports `src/cliBuiltinArguments`, `src/config/processStart`, etc.). Realistically the reuse is "port the harness once, then port or point T1-T4 tests at it".
- In-process caveat: 16 acceptance, 239 boundary, 15 process-global and 26 src files use in-process servers (`createServer`, `InMemoryTransport`); these test the TS server object, not a process contract.

**Better oracles that exist (language-agnostic artifacts):**
1. `dist/mcp-catalog.json` (generated): 293 tools with input and output JSON schemas, compact output schemas, prompts, tool families, evidence-reference alternatives. This is the single best interface spec; a rebuild can be diffed against it, and `verify:advertised-schemas` already checks served vs advertised schemas.
2. `tests/fixtures/cli-parity/*.txt` (111 golden CLI stdout/stderr captures: help, errors, completion scripts, terminal output) and `tests/boundary/cli/cliParityGoldens.test.ts`; `tests/fixtures/golden/mcp-initialize.json`.
3. T1 acceptance tests as executable examples (about 225 cases in acceptance alone) for CLI JSON output per format.
4. The 71 Python test files and the Python bridges (Ghidra/Hopper/IDA/Cutter/pwndbg/mitmproxy) are already Python and reusable in a Python rebuild directly.
5. Real-toolchain `verify:*` scripts are partly black-box (they drive the built CLI/MCP against the real engine) but need installed engines.

**What it means for planning a rebuild:** to claim parity one would (a) freeze the 293-tool catalog + CLI goldens as the contract, (b) generate a language-neutral conformance corpus by *recording* inputs and outputs from the TS implementation for each tool across the hermetic fixture builders (the fixture builders themselves are TS and would have to be run once to emit bytes), then replay against the rebuild, and (c) port the ~590-1,760 black-box cases. The 1.26M LOC of white-box tests document behaviour (they encode bug-fix history and edge cases) but are not executable against a different language.

## 5. Quality gates

- **Architecture guards** (`scripts/verify/architecture-guards.mjs`, plus ~25 sibling guard modules): counted baselines per rule in `scripts/verify/baselines/*.json` that may only shrink (completeness enums, budget arithmetic, abort reclassification, module re-exports, tool registration owners, CLI text outside cli/, optional-fact defaults, fixed ceilings registry with 132 declarations/50 pending control, typed-script declarations). Passed here.
- **Module layering** (`verify-module-boundaries`, `scripts/lib/module-layers.mjs` + baseline): layer table for each top-level `src/` unit, counted outward/mutual/cross-provider imports, shrink-only. Passed.
- **Comment lint** (`scripts/lint/new-comments.mjs`): CI rejects *new* source comments (babel/yaml/tree-sitter style parse over many languages) with a reason-marker allowlist (`sample-cap`, `generation-cap`, ...). Policy-heavy; AGENTS.md style.
- **Lint**: oxlint with custom `rea/*` rules (no-buffer-deep-equality, cancellation-cause, no-evidence-json-preadmission, no-positional-tool-contract, no-fixture-root-cleanup, project-wait-deadline, no-shared-module-mock, ...), plus a typed-lint pass (`oxlint-tsgolint`). 0 errors, 5,814 warnings (complexity/length/params, an existing debt that is warn-only).
- **Knip** (dead code/exports/deps) passes; `knip:production` advisory reachability. **jscpd**: 2.7% duplication, threshold 4.
- **Mutation testing**: Stryker (vitest runner + typescript checker), 2 configs (`stryker.config.mjs`, `stryker.semantics.config.mjs`), scoped to `ReverseEngineeringService` methods and a few guard ranges ("reverse tools" only), `thresholds.break = null` (no failing threshold), nightly in `mutation.yml`. It is a targeted sample, not repo-wide. Not run by me.
- **Coverage**: v8 coverage in CI shards (thresholds zeroed per-shard, merged by `test:ci:merge`). I did not compute a figure.
- **Other**: CodeQL, OpenSSF Scorecard, dependabot, THIRD_PARTY_NOTICES generation + `licenses:check`, doc-fact checks (`docs:check`), MCP registry metadata check, package/Windows packaging verifiers, release-please.

## 6. UNVERIFIED / could not determine

- Full green baseline was **not** achieved: acceptance (38/449 files), mcp/cli-boundary (185 files then timeout), boundary, process-boundary, process-global were not fully run. Estimated 3-4+ hours total on this 4-core box at the repo's 2-worker local cap; CI uses sharding.
- Cause of the 2 source-test failures (probable Node 22 vs pinned 24.24.0) and of 4 of the 5 built-layer failing files is not confirmed. I did not install Node 24.
- The black-box classification is static (imports plus harness strings). A test labelled T1 may still assert on TS-only error classes or internal ids; and T6 files could include some that exercise real behaviour via helper functions. Cases counts are regex-based (undercount `.each`; the runner count for source tests is 40,799 vs 22,930 by regex, so scale totals by roughly 1.2-1.8x).
- Real-toolchain behaviour (Ghidra/IDA/Hopper/Frida/adb/Rizin/Cutter/JEB, macOS native, Windows) is untested here; those lanes live in `verify:*` scripts and `real-*` workflows that I read but could not run. Whether those workflows are currently green on GitHub was not checked.
- I did not run Stryker or compute mutation scores, coverage %, or flaky-rate history. `ci-timings.yml` and the CI shadow selection (`test-selection-shadow`) suggest flaky/slow-test governance exists but I did not inspect its data.
- The lint warning count (5,814) and 2.7% jscpd come from this checkout only.
