# 05 - Managed runtimes (.NET, JVM, Python, Flutter) and Web/JavaScript

Repo: /home/user/morluto/rea (shallow clone, read-only). Line counts are `wc -l` over `*.ts`. "nontest" excludes `*.test.ts` and `*.fixture.ts`. Labels: VERIFIED = read in source or counted. INFERRED = my judgment from code plus general knowledge of the upstream tools.

## 0. Headline numbers

| Area | all .ts | nontest | tests+fixtures |
|---|---|---|---|
| src/dotnet | 18,458 | 6,668 | ~11.8K |
| src/domain/managed | 16,636 | 14,230 | ~2.4K |
| src/contracts/managed + src/application/managed | ~2.2K | ~1.3K | ~0.9K |
| **.NET total** | ~37K | **~22K** | |
| src/java + src/jvm + src/domain/java (+JvmMemberReader) | 6,482 | ~4.2K | ~2.3K |
| src/domain/javascript | 132,776 (415 files) | 73,113 | 59,663 |
| src/application/javascript | 34,368 | 17,922 | ~16.4K |
| src/javascript (worker, wakaru adapter, source maps) | 13,475 | 8,006 | ~5.5K |
| src/electron + src/inspector + src/v8 + src/domain/electron | ~8.0K | ~3.6K | |
| src/domain/web*.ts + browser*.ts (web bundle analyzer, capture diff, etc.) | | ~11K | |
| src/contracts/javascript + web/browser contracts | | ~1.2K+ | |
| **JS/Web non-browser total (approx)** | | **~115K nontest** | |
| src/browser | 76,347 | 40,602 | ~35.7K |
| src/python + src/domain/python | 7,978 | ~4.4K | |
| src/flutter + src/domain/flutter | 4,577 | ~3.0K | |
| src/domain/apiContract (+ application/apiContract 839 nontest) | 2,854 | 1,820 | |
| bridge/nativeaot (Java, Ghidra extension) | 363 | 363 | |

Key observation (VERIFIED): roughly 45% of the lines in this area are tests (e.g. domain/javascript 59.7K of 132.8K; browser 35.7K of 76.3K). A rebuild would be sized on the nontest figures, but would need the test corpus rebuilt too.

Test counts (it/test blocks, VERIFIED by grep): src/dotnet 330, domain/managed 82, domain/javascript 2,410 (214 test files), browser 767, application/javascript 438, src/javascript 129, python 89, flutter 53.

## 1. .NET

### 1.1 Is the PE/CLI parser a full re-implementation? VERIFIED: yes, entirely hand-written TypeScript, no CLR, no library

- Zero third-party metadata libs. `package.json` dependencies contain nothing for PE/CLI (no dnfile/dnlib/System.Reflection.Metadata equivalent). The reader uses REA's own `BinaryReader` and PE helpers (`src/domain/managed/managedPeReader.ts:1-26`).
- PE: DOS/COFF/optional headers, section RVA mapping, CLI header (COR20), data directories, ReadyToRun signature detection, mixed-mode vs IL-only classification (`managedPeReader.ts:44-75`, `managedCliHeaderPrefix.ts`).
- Metadata layout: `METADATA_TABLE_NAMES` lists all 45 ECMA-335 tables (Module ... GenericParamConstraint) (`managedMetadataLayout.ts:21-70`). Anything beyond bit 44 is rejected through `SUPPORTED_TABLE_MASK` (`managedMetadataLayout.ts:141,411`). So **Portable PDB tables are not supported** (INFERRED consequence: no debug-info reading; I did not find a pdb reader in src/dotnet).
- Heaps: #Strings, #US, #Blob, #GUID with ambiguity/duplicate-stream handling (`managedMetadataHeaps.ts`, 499 lines; tests `ManagedHeapStreamAmbiguity`, `ManagedTableStreamConflict`).
- Row-size computation with coded indexes, wide/narrow heap flags, delta/ENC streams (`managedMetadataRowSizes.ts`, `ManagedMetadataDelta.test.ts`).
- Method bodies: tiny/fat headers, exception regions, switch targets (`src/dotnet/ManagedMethodBodyReader.ts` 433 lines, `ManagedExceptionRegionValidation.ts`).
- IL decoding: a full opcode table, 233 hex entries (`src/dotnet/ManagedMemberInstructionDecoder.ts:21-660`), prefix opcodes, operand kinds (tokens, strings, floats, branch targets).
- Signatures: method/field/local-var signature blobs, generic instantiations, MethodSpec/TypeSpec (`managedSignatureTypeNames.ts`, `ManagedMethodSpecs.ts`, `ManagedTypeNames.ts`).
- Heavy defensive engineering: decode budgets (`managedDecodeBudget.ts`), range checks, `ManagedReaderFailure` taxonomy, 12+ adversarial test files (ambiguous streams, unresolved module names, header prefixes).

Comparison with off-the-shelf options (INFERRED from knowledge of those tools, not from the repo):
- `System.Reflection.Metadata` (.NET BCL) or `dnlib`/`Mono.Cecil` would give PE, all tables, heaps, signatures, IL instruction decoding in a few hundred lines of glue. `ICSharpCode.Decompiler` adds type system, IL-to-C# decompilation and PDB reading.
- Python `dnfile` + `dncil` give tables/heaps and IL decoding but not decompilation.
- REA chose not to use any of them. The design contract (stated in `ManagedStaticProviderMetadata.ts:35-44`) is: never load the assembly, never resolve dependencies via a CLR, never decompile, never execute. Replacing the hand parser with System.Reflection.Metadata in a .NET sidecar would cut ~6-8K lines but moves analysis into a .NET process, which is a deliberate trade the authors avoided.

### 1.2 Is there decompilation to C#? VERIFIED: **No. REA does not decompile.**

- Tool descriptions and runtime notes say it: "never ... decompiles C#" (`src/dotnet/ManagedArtifactInspector.ts:396`, `ManagedStaticProviderMetadata.ts:35,40,44`).
- REA never spawns ilspycmd. `grep ilspy` over src shows only: config env var `REA_ILSPY_CMD_PATH` (`src/config/environment.ts:112`), a Doctor check that runs `ilspycmd --version` (`src/application/Doctor.ts:1170`), a doc example (`contracts/managed/managedWorkflowExamples.ts:296`), and a `family` enum (`managedReconstruction.ts:29`).
- The only decompile path is `import_managed_reconstruction`: the caller (the LLM agent or human) runs ilspycmd/dnSpy themselves and feeds the C# text back. REA binds each method's text to artifact SHA-256, MVID, metadata token, signature hash, and a normalized-IL hash, tags it "analyst inference", and refuses to treat it as canonical (`managedReconstruction.ts:26-60,293-305`; tool description in `contracts/managed/managedWorkflowToolContracts.ts:71-75`).
- ilspycmd is used for real only in an optional verification script (`scripts/verify/managed/oracles.mjs:245-300`, skipped when `REA_ILSPY_CMD_PATH` is unset). The unit/fixture tests use synthetic, source-owned PE files (`src/dotnet/ManagedPe.fixture.ts`, 1,485 lines) built in-process.

**Implication for a bank:** REA gives metadata/IL facts, not readable C#. A bank wanting to understand legacy .NET code needs ilspycmd (or ICSharpCode.Decompiler) as a separate tool. Rebuilding "feature parity" does not require writing a decompiler; it requires the static inspector plus an import/binding step.

### 1.3 .NET capability inventory (MCP tools and sizes)

Sizes are nontest lines, approximate groupings of the files I read.

| Capability (tool) | What it does | Size |
|---|---|---|
| `inspect_managed_artifact` | PE/CLI identity, MVID, CLI flags (32-bit, R2R, mixed), metadata inventories, assembly refs, resources, custom attributes, strong-name/CLR directories | PE+metadata core ~4.5K domain + ~1.2K in src/dotnet (`ManagedArtifactInspector.ts` 432, `ManagedSnapshot.ts` 323) |
| `inspect_managed_members` | Types, fields, methods, signatures, CIL hashes + instruction tuples, exception regions, static calls, field accesses, #US strings, field constants, ownership/nesting | domain ~1.5K + src/dotnet ~3K (`ManagedMemberRows.ts` 937, decoder 660, inspector 558, `managedMemberInspectorCore.ts` 1,203) |
| `compare_managed_members` | Cross-build member diff by exact type/name/signature/CIL or structural match; unknown stays unknown | ~2.0K (`managedMemberComparison*`) |
| `inspect_managed_native_boundaries` + `verify_managed_native_boundaries` | P/Invoke, ImplMap, native boundary rows, matched against native export evidence | ~1.1K domain + ~660 (`ManagedNativeBoundary*`) |
| `import_managed_reconstruction` | Binds external decompiler output to evidence | 404 |
| `project_managed_application_graph` | Graph of managed app entities/relations | ~1.26K |
| `inspect_baml` | WPF BAML decoder (compiled XAML) incl. `wpfBamlKnownTypes.ts` 1,309-line type table | ~2.5K |
| .NET resources | `.resources`/`.g.resources` reader | 662 |
| `recover_protobuf_descriptors` | Finds base64 literals in CIL for Google.Protobuf `*Reflection` static ctors, decodes FileDescriptorProto via `@bufbuild/protobuf` | ~122 domain + 581 src/dotnet |
| `inventory_managed_features` | Enum and enum-typed-call-argument feature surface | ~104 + 666 |

Native AOT: separate. `bridge/nativeaot/*.java` (363 lines) is a Ghidra extension, with upstream `ghidra-nativeaot` as a submodule that is empty in this clone (`third_party/ghidra-nativeaot/` has no files). Related PE parsing lives in `src/domain/native/nativeAotPe.ts` (outside my area).

Not present (INFERRED from absence in tool list and METADATA_TABLE_NAMES): C# decompilation, control-flow graph/IL-to-expression, type-system resolution across assemblies (explicitly "dependencies not resolved"), Portable PDB, obfuscator (ConfuserEx etc.) deobfuscation, ReadyToRun native code disassembly.

## 2. Java / JVM

- **Class file parsing: hand-written.** `src/domain/java/jvmClassFile.ts` (566): constant pool, fields, methods, interfaces, modified-UTF-8 (`jvmModifiedUtf8.ts`), access flags. `jvmMembers.ts` (341) page/filter schema. `include_bytecode` returns the original method byte range + SHA-256 only; **there is no opcode disassembler** (VERIFIED: tool description in `contracts/artifactToolContracts.ts:152`; no opcode table in src/domain/java). Tool: `inspect_jvm_members`.
- **JAR handling:** manifest parser (`jarManifest.ts` 212), multi-release class selection (`jarClassSelection.ts`), extraction via the artifact layer. Tool: `inspect_maven_gradle_metadata` (pom.xml and Gradle `.module`, 301 + 990 lines) parsed with `@xmldom/xmldom`/`saxes`-class libraries (INFERRED from deps) and no Maven/Gradle execution.
- **Decompilation: Vineflower, external.** `decompile_jvm_artifact` and `inspect_jvm_decompiler` spawn a caller-supplied Vineflower launcher (`REA_VINEFLOWER_COMMAND`) with flags such as `--include-runtime=current`, `--decompile-inner=0`, `--bytecode-source-mapping=1` (`src/jvm/VineflowerProvider.ts:77-84,343`). REA installs neither Vineflower nor Java (tool description, `contracts/jvm/jvmToolContracts.ts`). Output goes to a caller-chosen absent directory with hash manifest. 1,368 nontest lines, nearly all process lifecycle, output-tree safety and cleanup.
- **CFR, javap, procyon: not used** (grep across src/java, src/jvm, src/domain/java found only Vineflower).
- **jadx is for Android DEX only** (`src/android/Jadx*.ts`, 6.2K nontest total in src/android, covered by another analyst). It talks MCP/stdio to `jadx-headless-mcp` JAR (pinned v0.8.0 in `third_party/README.md`; README text also says "v0.7.1" for the audited JAR hash - an internal inconsistency, VERIFIED at `third_party/README.md`).
- Size total: ~4.2K nontest (+2.3K tests). Small.

## 3. JavaScript (src/domain/javascript, 132,776 lines in 415 files)

### 3.1 Libraries vs hand-written (VERIFIED from imports)

Third-party libs used by the JS stack: `@babel/parser` and `@babel/types` (the *only* parser/AST: ~hundreds of files `import * as t from "@babel/types"`), `@jridgewell/trace-mapping` (source map decode, `src/javascript/sourceMaps/TraceSourceMap.ts`), `parse5` (HTML), `ws` + `playwright-core` (CDP), `graphql`, `yaml`, `zod` (schemas everywhere), `lossless-json`, `har-schema`. **acorn, esprima, escodegen, uglify, terser: not used. No webpack/rollup/esbuild libraries are used for analysis.** `@electron/asar` is only a devDependency/override; REA reads ASAR with its own reader (`src/artifacts/AsarArtifactReader.ts`, `src/resources/AsarHeader.ts`).

**Deobfuscation/unbundling is delegated entirely to Wakaru**, an external Linux-x64 binary (`REA_WAKARU_COMMAND`, accepted range ^1.13.0, verified with 1.14.0; `src/javascript/recovery/WakaruRelease.ts:3`, `WakaruExecution.ts:116-120` passes `--unpack=<mode> --provenance --emit-source-map --json`). Runs under `prlimit` (120 s, 64 MiB in, 128 MiB out). The adapter is 2.7K lines (`src/javascript/recovery/*`), almost all process containment/report parsing. `third_party/wakaru` is a git submodule pointer (empty in this clone, `.gitmodules`), not vendored code. Linux x64 only (`docs/guides/javascript/javascript-recovery.md`).

Everything else - the 73K lines - is hand-written analysis on top of Babel's AST.

### 3.2 Capability areas with sizes (domain/javascript, nontest/test, VERIFIED by filename-prefix counts)

| Area | nontest | test | Notes |
|---|---|---|---|
| **Semantic engine** (`javascriptSemantic*`) | 35,011 | 25,249 | The largest part. A custom abstract interpreter/IR: scopes, bindings, aliases, call resolution, closure capture, object/property slots, getters, promises/async, iteration, typed arrays, evaluation order, mutation tracking, effect log, require-origin resolution, precision/work budgets. Produces a "semantic graph" with node kinds such as module, function, call-site, closure-capture, promise, task, timer, child-process, stdio, signal, config-source, request, response, resource, boundary, unknown-frontier and ~45 relation types (spawns, supplies-argv, supplies-env, reads-environment, schedules-timer, constructs-request, owns, awaits, etc.) (`javascriptSemanticGraphSchemas.ts:57-140`). Heavily oriented to "how does this app spawn child processes / issue requests / manage resources". |
| Electron static analysis (`electron*`, contextBridge, window constructor surfaces) | 5,297 | 9,824 | BrowserWindow/webPreferences, preload, contextBridge exposure, IPC channels, protocol handlers, dynamic-code facts, app-path changes |
| Route/RPC/endpoint/SDK extraction (`javascriptRoute*`, `Rpc*`, `Network*`, `Graphql*`, `ClientSdk*`, `Supabase*`, `staticObservedEndpoints`) | 6,456 | 4,960 | Route inventory (incl. Next.js `__NEXT_DATA__`, Turbopack, router tables), fetch/XHR/axios-style request URLs, GraphQL operations, RPC endpoints, and a 1.9K-line **Supabase SDK profile** (a vendor-specific recognizer) |
| Static bundle analysis (`javascriptStaticAnalysis*`, bundler factory roles, bootstrap, bundled require origin) | ~4,175 + ~1.3K | 8,049 | Webpack runtime/chunk tables (`webpackChunk`, loader member writes), Vite `__vite__mapDeps` preload tables, module registrations, AST fingerprints. Explicit rollup/esbuild/parcel/metro handling was **not** found by grep (INFERRED: they appear only as generic function-wrapper patterns). |
| Symbolic values/bindings/control flow (`javascriptSymbolic*`) | 3,234 | 1,881 | Constant folding and partial evaluation for resolving string/URL values |
| Runtime reconciliation (`javascriptRuntime*`) | 3,535 | 149 | Matches static graph to live CDP/V8 observations (scripts, frames, workers) |
| Application graph/version comparison (`javascriptApplication*`) | 3,932 | 3,158 | Provider-neutral cross-layer graph (files, packages, bundles, Electron boundaries, native add-ons); canonical RFC 8785 JSON; version diff |
| Module resolution/interop (`javascriptModule*`, package imports/exports aliases, CJS/ESM interop) | 2,195 | 383 | Node-style resolution rules |
| Export shape comparison, feature trace/seed/graph, source-to-bundle comparison | ~3.6K | ~1.8K | Cross-build export-shape diff; "feature trace" |
| Hermes bytecode | 24 | 0 | stub (type/identity only) |
| Application orchestration (`src/application/javascript`) | 17,922 | ~16.4K | Path resolution (2,238), semantic graph builder (1,345), Electron boundary graph, ASAR/directory reconstruction |
| Worker, cache, transfer (`src/javascript/analysis`) | ~4.6K | ~2.4K | Runs analysis in a separate worker process with resource limits |
| Source maps (`src/javascript/sourceMaps`) | 1,486 | 1,762 | Decoding via trace-mapping in a bounded process |
| V8 code cache (`src/v8`, bytenode .jsc) | 461 | | Header/identity only, no decompile |

Also note ASAR, fuses: `inspect_electron_fuses` (`src/electron/*` 1,168 nontest) reads fuse bytes from macOS/Windows/Linux Electron binaries by sentinel; derives implications for ELECTRON_RUN_AS_NODE, inspector flags, ASAR integrity.

### 3.3 Reality check on the 133K figure (VERIFIED)

- Only 55% is production code. Of 73K nontest lines, ~35K is the semantic engine and ~3K more is symbolic evaluation: ~52% of the production code in this directory is a general-purpose JavaScript abstract interpreter. Another ~6.5K is route/endpoint heuristics and ~5.3K is Electron-specific.
- The engine is not a thin wrapper over a library. Babel supplies only parsing and node types; scope analysis, call graphs, data flow, effect tracking and precision/budget accounting are bespoke.
- Excessive decomposition is visible: 415 files averaging ~320 lines; the semantic area alone is ~140 files with names like `javascriptSemanticCopiedReferencePaths.ts`, `javascriptSemanticReadPresence.ts`. Many modules exist to keep each file small rather than to give distinct capabilities (INFERRED).

## 4. Browser (src/browser, 76,347 lines; nontest 40,602)

### 4.1 How it analyzes websites (VERIFIED)

Two stacks, both through the Chrome DevTools Protocol:
1. **Passive CDP attach** (`Cdp*.ts`, ~11.5K nontest for page capture + ~2.3K Electron-specific + `execution/` 1.7K): connect to a user-owned Chromium at a **literal loopback endpoint only** (`http://127.0.0.1:PORT` or `ws://127.0.0.1:PORT/devtools/browser/ID`, explicit port required; `src/domain/browserObservation.ts:70-109,145`). Captures DOM snapshot (`DOMSnapshot.captureSnapshot`), accessibility tree, frame/resource tree, scripts (`Debugger.scriptParsed` + source), network/console metadata, WebSocket frame sizes, workers, storage key names, precise V8 coverage (`Profiler.takePreciseCoverage`), event listeners, WebMCP tool registrations. Tools: `list_browser_targets`, `inspect_web_page`, `observe_web_session`, `observe_web_execution`, `inspect_web_event_listeners`, `discover_webmcp_tools`, `export_web_scripts`, `trace_web_module_imports`, `trace_web_source_location`, `capture_web_screenshot`, `compare_web_captures`, `compare_web_screenshots`, `analyze_web_bundle`.
2. **Playwright scenario runner** (`Playwright*.ts` + `Scenario*.ts`, ~11K nontest, 15.7K test): `capture_browser_scenario` launches (or connects to) Chromium via `playwright-core` and runs a **declarative** scenario with a fixed action vocabulary, explicit HTTP(S) targets, deterministic browser settings, seeded storage, saved values, request steps; produces comparable artifacts (screenshots, DOM, a11y, network). Service workers blocked by default; Chromium sandbox on unless `REA_BROWSER_NO_SANDBOX=true` (`ChromiumSandbox.ts`).

HAR / traffic: a third area, **historical capture readers** (`src/browser/history`, 7.2K nontest, 5.6K test): HAR 1.2 (via `har-schema`), Fiddler SAZ, qlog, mitmproxy flows (protobuf decode, 2.9K), Playwright trace zips (2.2K), Node capture adapters, with redaction (`CaptureRedaction.ts`). These are offline file parsers, not live capture.

### 4.2 Safety/execution rules (VERIFIED)

- Passive by design: docs state "a passive reverse-engineering capability, not a general browser automation or remote-control surface" (`docs/guides/web/browser-observation.md`). CDP calls go through a typed schema allowlist (`src/browser/protocol/CdpCommands.ts`, ~32 commands, each with a zod reply schema).
- The `Runtime.evaluate` uses I found are internal fixed expressions (service-worker policy restore `PlaywrightScenarioServiceWorkers.ts:324`; storage seeding in an isolated world `PlaywrightScenarioStorage.ts:833-845`), not caller-supplied JS. No tool accepts arbitrary caller JavaScript.
- Origin scoping: `allowed_origins`, `CdpOriginScopeError`, `CdpAuthorizedTarget/MainFrame`; omitted origins default to the page's current HTTP(S) origin. Scenario `request` steps send only to the start URL's origin, but the docs also say "there is no separate origin allowlist" for navigations (`browser-scenario-contract.md:21-25`, VERIFIED text).
- Deadlines/cancellation wrap everything (`PlaywrightExecutionBoundary.ts`), cleanup confirmation with 30 s timeout, `ElectronProcessCleanup.ts`.
- Bodies/secret handling: `BrowserScenarioSecrets.ts`, `CaptureRedaction.ts` (INFERRED from names; I did not read their policies in detail).
- Web-bundle analysis runs in an isolated worker (`IsolatedWebBundleAnalyzer.ts`, `WebBundleAnalysis*`), ~3.8K nontest.
- Active Electron: `capture_electron_scenario` launches and exercises an owned Electron app (click/wait, reload/crash, synthetic open-url) - the one clearly *executing* feature in this area (`contracts/javascript/electronToolContracts.ts:114`).

Size split (nontest): CDP page capture ~11.5K; Playwright scenario ~11K; history captures 7.2K; Electron CDP 2.3K; web-bundle worker 3.8K; execution 1.7K; remainder protocol/network/modules/assets/helpers.

## 5. Python, Flutter, API contracts, other

- **Python** (`src/python` 3,004 + `src/domain/python` 1,412 nontest): `inspect_python_pyc` parses CPython 3.7-3.15 .pyc with its own marshal reader (`marshalReader.ts` 410, `PythonPycParser.ts` 1,331, bytecode equality 500): code objects, names, constants, bytecode digests. **No decompilation, no Python invocation, no source recovery** (tool description). `inspect_python_wheel`: METADATA/WHEEL/entry_points and ZIP inventory (`PythonWheelParser.ts` 622). No PyInstaller/pyc-in-exe unpacking found in my area (INFERRED; may exist in artifact readers elsewhere).
- **Flutter/Dart** (`src/flutter` 2,726 + 316 domain): `identify_flutter_build` (snapshot hash from `libapp.so`, engine build-id, Dart version strings; `FlutterBuildProvider.ts` 1,445), `inspect_dart_aot` (kind 2/3 AOT snapshot header, profile, bounded `package:`/`dart:` strings; own ELF parser `DartElf.ts` 555). No Dart AOT decompilation or object-pool reconstruction.
- **API contracts** (`src/domain/apiContract` 1,820 + `application/apiContract` 839): `inspect_api_contract` reads OpenAPI 3.0/3.1/3.2 JSON/YAML and GraphQL SDL (uses `graphql` 17 and `yaml` libs), method/path declarations, `$ref` resolution within the document, no network. Small, low risk.
- **V8 code cache** (`src/v8` 461): bytenode `.jsc` header/identity only.
- **V8 Inspector** (`src/inspector` 1,390): connects to a Node `--inspect` endpoint passively for runtime script observation.
- **Wasm, Android, nuget/vsix, Hermes:** other analysts (note Hermes handled by a 24-line stub here).
- `third_party/`: only README/LICENSE stubs present in this clone; submodules (jadx-headless-mcp, wakaru, binwalk, unblob, ghidra-nativeaot) are **not checked out**, so their versions/contents are UNVERIFIED beyond `.gitmodules` and README pins.

## 6. Rebuild difficulty per sub-area

| Sub-area | Difficulty | Reason (code-grounded) | Bank relevance |
|---|---|---|---|
| .NET PE/CLI metadata + IL decode | **Medium** (High if no-CLR constraint is kept and parity incl. adversarial inputs required) | Spec is public (ECMA-335) and the tables/opcodes are mechanical (45 tables, 233 opcodes), but the budget/failure/ambiguity handling and 330 tests encode many edge cases. If constraint relaxed: use System.Reflection.Metadata/ICSharpCode.Decompiler in a .NET sidecar: Low-Medium and you gain real decompilation | **Very high** (legacy .NET estate) |
| .NET extras (BAML, resources, protobuf, feature inventory, comparison, app graph, native verification) | Medium | BAML decoder + 1,309-line WPF known-types table is tedious but spec-driven; comparison logic is subtle (unknown-vs-removed semantics) | High for WPF modernization; comparison high for version/regression audits |
| ilspycmd decompile | Low (already external) | Only import/binding is in REA | Very high, but must be supplied |
| JVM class/JAR + Vineflower | Low | 1.5K parser + process wrapper | Very high (Java estate) |
| Maven/Gradle metadata | Low | 300-line parsers | High (dependency/SBOM) |
| JS Babel-based static analysis (route, endpoint, bundler, Electron) | **Medium-High** | The value is accumulated heuristics (webpack runtime shapes, Next/Vite tables, Electron patterns, Supabase profile) plus 25K test lines of regression | Medium-High: web front ends, API endpoint inventory, third-party SDK exposure |
| JS semantic engine (35K) | **High** | Bespoke abstract interpreter with effect logs, ~45 relations, precision budgets; tightly coupled across ~140 files. A pragmatic replacement would be a narrower taint/call-graph pass on a CodeQL/Semgrep-style engine, or Babel scope analysis + targeted rules; full parity is a multi-year-scale effort (INFERRED) | Low-Medium for a bank, except child-process/network-request provenance for supply-chain review |
| Wakaru recovery | Low (delegated) | Only the adapter (2.7K) | Medium (minified bundle readability) |
| Browser CDP passive capture | Medium | Protocol work with many lifecycle races (hence 11.5K lines plus lots of tests); doable with Playwright/CDP at ~1/3 the size if scope is trimmed | High (web app inventory, third-party scripts, DAST-adjacent evidence) |
| Playwright scenario runner | Medium | Declarative actions, request steps, saved values, storage fingerprints, diffing | Medium-High (repeatable regression capture of web flows) |
| HAR/SAZ/qlog/mitmproxy/trace readers | Low-Medium per format | Mostly format parsers | Medium |
| Electron static + fuses + active | Medium | Fuse reader is small; active launch is the risky part | Low unless Electron desktop apps exist |
| Python pyc/wheel, Flutter, V8 cache | Low-Medium | Self-contained parsers | Low-Medium (Python wheels/SBOM yes; pyc decompile absent anyway) |
| OpenAPI/GraphQL contracts | Low | Libraries do the heavy lifting | High (API inventory) |

Most relevant to a bank modernizing legacy .NET/Java/web apps (INFERRED ranking): .NET metadata/members/comparison/native boundaries/protobuf/BAML; JVM members + Vineflower + Maven/Gradle metadata; web bundle/route/endpoint extraction, OpenAPI/GraphQL contracts, browser capture and scenario comparison. Least relevant: the 35K semantic engine's child-process/timer tracking, Electron fuses, Flutter, V8 cache, Hermes.

Cross-cutting rebuild cost driver (VERIFIED by pattern): nearly every capability is wrapped in the same heavy envelope (Evidence objects with digests, zod schemas in `src/contracts`, budgets/limits, `coverage`/`limitations` fields, retained views, cancellation/cleanup ownership). A rebuild that keeps this envelope inherits much of the line count; a simplified envelope could cut the nontest total substantially (INFERRED, no measurement).

## 7. UNVERIFIED / could not determine

- Real-world correctness: tests use synthetic source-owned fixtures; the only real-tool oracle (ilspycmd) is optional and skipped without `REA_ILSPY_CMD_PATH`. I did not run the test suite, and I did not parse a real-world assembly, so robustness on obfuscated or very large production assemblies is unknown.
- Whether REA's .NET output matches dnlib/ILSpy field-for-field: not tested.
- Contents of `third_party/*` submodules (not checked out): jadx-headless-mcp, wakaru, ghidra-nativeaot, binwalk, unblob. Wakaru's actual unbundler coverage (webpack 4/5, browserify, rollup, esbuild) is therefore UNVERIFIED; REA only passes `--unpack` modes.
- Rollup/esbuild/parcel/metro-specific handling: not found by grep, but not exhaustively traced.
- Exact per-sub-file line counts for the semantic engine capabilities beyond the filename-prefix grouping (some files fall under multiple categories; groupings may overlap slightly).
- `src/domain/web*.ts` + `browser*.ts` ~11K figure is nontest across ~60 files, not individually classified.
- Secret/redaction policies in `BrowserScenarioSecrets.ts` and `CaptureRedaction.ts` were not read in detail.
- Whether a `.pyc` decompile or PyInstaller unpack exists elsewhere in the repo (outside my directories).
- Performance (time/memory) of any analyzer: not measured.
- `third_party/README.md` cites both jadx-headless-mcp v0.8.0 (submodule release) and v0.7.1 (audited JAR); which is current is UNVERIFIED.
