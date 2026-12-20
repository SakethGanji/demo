# 01 - Core server, tool surface and plumbing (REA 7.1.0)

Scope: `src/server`, `src/composition`, `src/application`, `src/contracts`, `src/model`, `src/config`, `src/cli*`, `src/main*`, `src/ports`, plus the tool docs. Source: shallow clone at `/home/user/morluto/rea` (kept read-only). To get exact numbers I copied the tree to a scratch directory, ran `npm ci --ignore-scripts`, and executed the real registries with `tsx` and `vitest`. Labels: **VERIFIED** = read in source or produced by running code or grep. **INFERRED** = my reading, not run.

## 0. Headline numbers (all VERIFIED unless marked)

| Fact | Value | How obtained |
|---|---|---|
| MCP tools advertised (default `full` catalog) | **293** | Booted `createServer` in-memory with the repo's own `createApplicationMcpHarness` and paged `tools/list`. 293 returned. |
| Same 293 in the static contract registry | 293 (`TOOL_CONTRACTS`, 66 groups, 20 families) | Ran `src/contracts/toolContracts.ts`. Set difference vs live list is empty both ways. |
| CLI commands (`rea <cmd>`) | **235** top-level | `createCli().serve(["--llms"])` index. 202 share a name with an MCP tool (name with `_` -> `-`). 33 are CLI-only. |
| MCP-only tools (no CLI command) | 91 | Set difference (names listed in section 1). |
| MCP prompts | 6 | `listPrompts`: investigate_feature, compare_application_versions, verify_reconstruction, trace_crash, audit_residual_unknowns, prepare_bounded_process_capture |
| MCP resources | 1 template, `rea://evidence/{evidence_id}` (`src/server/retainedEvidenceResource.ts:25,166`) | grep `registerResource` |
| `tools/list` payload, full profile | 517,219 bytes (about 505 KiB) | measured; the repo docs say "about 496 KB" (`docs/getting-started/client-configuration.md:496`), same ballpark |
| `tools/list` payload, `hot-cold` profile | 5 tools, 9,213 bytes | measured. Tools: `binary_session, open_binary, close_binary, get_evidence_bundle, discover_tools` |
| `REA_*` environment variables referenced in src | about 180 distinct names (73 in `src/config` + `domain/analysisSettings*`) | grep |
| Production TS in `src/` | 3,731 files, 905,023 lines | `wc -l` (includes blanks and comments) |
| Test TS beside source (`*.test.ts`, `*.fixture.ts`) | 780,733 lines | `wc -l` |
| `tests/` tree | 2,953 files, 843,694 lines | `wc -l` |
| `scripts/` | 1,055 files, 139,610 lines (build, release, verification) | `wc -l` |
| `bridge/` helper code (Python/Swift/Java) | 52 files, 24,309 lines | `wc -l` |

Notes on the tool count:
- The count does not vary by host. Platform and tool availability (for example GDB is Linux-only) is reported through `binary_session`, not by hiding tools. This matches `docs/development/tool-design.md:10-13` ("report capability/session availability independently of catalog visibility"). I only ran on Linux, so a different host is INFERRED to give the same 293.
- Nine browser contracts exist twice in the contract table (`BROWSER_PROVIDER_TOOL_CONTRACTS` and `BROWSER_TOOL_CONTRACTS`/`BROWSER_SCENARIO_TOOL_CONTRACTS`, `src/contracts/toolContracts.ts:130-135`). Only the catalog groups feed `TOOL_CONTRACTS` (`toolContracts.ts:101-141`). They are the same 9 names, not extra tools.
- MCP annotations are derived from the effect flags (`src/contracts/toolEffects.ts:81-100`). By my runtime count 42 of 293 tools carry `destructiveHint: true` and 9 carry `readOnlyHint: true` (because almost every tool "mutates session" by retaining Evidence). The effects model has 10 flags per tool: mutatesTarget, mutatesSession, writesFilesystem, launchesProcess, accessesNetwork, changesUiState, mayDiscardData, executesForeignCode, mutatesDevice, idempotent.

## 1. Feature inventory (parity checklist)

Authoritative registry: `TOOL_CONTRACT_GROUPS` / `TOOL_CONTRACTS` in `src/contracts/toolContracts.ts:101-141`, grouped into 20 "tool families" by `src/contracts/toolFamilies.ts:11-168` (ids at `src/contracts/toolFamilyIds.ts:1-22`). The docs do not hold a full list: `docs/reverse-engineering-tools.md` covers only objdump/GDB/Rizin; `docs/api-contracts.md` is about the `inspect_api_contract` tool (OpenAPI/GraphQL); `docs/architecture-patterns.md` is generic background (event sourcing, CQRS) and says nothing REA-specific; `docs/development/tool-design.md` is design policy. All VERIFIED by reading the heads of each.

### 1.1 Count by family (sums to 293)

| Family id | Tools | Surface label | Main backing area |
|---|---|---|---|
| session | 25 | session | `application/binary` + `application/investigation` |
| direct | 43 | official-proxy | analysis provider (Hopper/Ghidra/IDA/Kuna) |
| enhanced | 16 | enhanced | `application/EnhancedTools` |
| native | 51 | native-provider | `src/native` (30 offline binary-format inspectors, 9 native, LLDB/UI), Cutter 2, objdump/Rizin 2, GDB 4, Rizin debug 4 |
| artifact | 36 | artifact-provider | many small format readers (each one tool) |
| managed | 9 | managed | `src/dotnet` |
| firmware | 2 | firmware-provider | `src/firmware` |
| uefi | 3 | firmware-provider | `src/uefi` |
| android | 6 | android-provider | `src/android` (JADX) |
| apktool | 2 | apktool-provider | `src/apktool` |
| jvm | 2 | jvm-provider | `src/jvm` |
| jeb | 4 | jeb-provider | `src/jeb` |
| adb | 24 | adb-provider | `src/adb` |
| pcap | 2 | pcap-provider | `src/pcap` |
| flutter | 2 | flutter-provider | `src/flutter` |
| frida | 9 | instrumentation-provider | `src/frida` |
| browser | 12 | browser-provider | `src/browser` |
| electron | 6 | electron-provider | `src/electron` + `src/browser` |
| javascript-runtime | 2 | runtime-provider | `src/inspector` + `src/javascript` |
| application | 37 | application-workflow | `application/*` workflows, desktop build computer, env bundle, web scripts, JS recovery |
| **Total** | **293** | | |

### 1.2 Other entry points (not tools)

CLI-only commands (33, VERIFIED): `analyze, inspect, decompile, function, instructions, search, trace` (friendly front doors over the `direct`/`enhanced` operations), `setup, config, doctor, uninstall, update, capabilities, providers, guidance` (installation and diagnostics), `import-reference-source, list-objdump-architectures, debug-with-gdb, debug-with-rizin` (one-shot forms of MCP session tools), `inspect-evidence-bundle, evidence-import, evidence-export, compare` (Evidence bundles), `environment-serve, environment-export, environment-compare, environment-build` (agent environments), `capture-process, capture-desktop-application, inspect-desktop-application-state, export-desktop-application, describe-desktop-application-task` (process and desktop capture), `validate-browser-scenario`.

Non-tool MCP surface: stdio transport and opt-in streamable HTTP (`src/server/http/*`, 1,275 lines; `main.ts:68-95`), `rea mcp doctor` (`src/mcpDoctor.ts`), stdio drain logic (`src/main/DrainingStdioTransport.ts`), client registration for Claude Desktop/Code, Cursor, Gemini, Goose, Hermes, Junie, Kilo, Cline, etc. (`src/application/Client*.ts`, 30 files; INFERRED from filenames in `ls src/application`, config writing logic itself VERIFIED only for TOML/JSON document handling file names), Hopper download/install (`MacHopper.ts`, `LinuxHopper*.ts`, `HopperDownload.ts`), and environment serving (`src/server/environment/*`, 1,147 lines).

### 1.3 Full tool table

The complete 293-row table is Appendix A at the end of this file.

Columns: "CLI cmd" shows the matching `rea` command if one exists, else "MCP-only". "Inputs" are the top-level keys of the Zod input schema, extracted at runtime; where a tool uses a refined or discriminated-union schema the keys could not be listed and "(union/refined schema)" is shown. "Purpose" is the first sentence of the contract description. "Backing" is my mapping from the contract group to the implementing source area (the group-to-directory mapping is INFERRED from composition file names and imports; the tool name list itself is VERIFIED). Host tools required (YARA, WABT, TShark, sigrok, apktool, adb, gdb, Rizin, objdump, Docker) are flagged where I saw them in descriptions or docs.

## 2. How a tool call flows end to end

### 2.0 Startup and wiring

1. `scripts/rea.mjs` (bin) classifies argv with `classifyCliEntrypoint` (`src/cliBuiltinArguments.ts:457-472`): `rea mcp` -> stdio MCP, `rea mcp --http...` -> streamable HTTP, `rea mcp doctor` -> doctor, else CLI. VERIFIED.
2. MCP: `src/main.ts` `run()` (`main.ts:92-130`) parses config, then picks `runDeferred` (a lazy "recorded catalog" fast-start path, `src/main/deferredRuntime.ts`, 273 lines) or `runEager` (`src/main/eagerRuntime.ts`, 190 lines). The deferred path only activates when `RECORDED_MCP_CATALOG_SHA256` is defined (`src/recordedMcpCatalog.ts:29`); in the source tree it is `undefined`, so it is a build-time optimisation that the build script fills in (`scripts/record-mcp-catalog.mjs`). INFERRED that the published package sets it; I did not run the build.
3. `createServer(source, options)` (`src/server/createServer.ts:145-640`) builds delivery (budgets), capability services, then calls `registerToolFamilies({...20 registrars})` (`createServer.ts:393`; the family type is `src/contracts/toolFamilyIds.ts:30-37`, which forces every family to have a registrar). Each registrar calls `registerServiceTools(server, services, ...)` -> `serviceToolBindings` (`src/server/serviceToolBindings.ts:771-783`, table at `:~60-750`) -> `registerContractTools` (`src/server/contractToolBindings.ts:463-530`) which matches each binding key to a contract by name, checks provider-operation name equals contract name (`:490-496`), and calls `server.registerTool`. Prompts at `createServer.ts:637`; hot-cold at `:639`.
4. Two admission modes per tool: `"sdk"` (the MCP SDK validates input against the Zod schema) and `"application"` (REA parses itself so it can produce its own error contract) (`contractToolBindings.ts:497-500`).

### 2.1 MCP path

```
client tools/call
  -> EvidenceMcpServerCore.registerTool wrapper (src/server/EvidenceMcpServerCore.ts:351-400; tracks requests, input-element budget)
  -> per-tool handler, one of three shapes:
     a) provider-operation tools (direct 43 + native 9): createProviderOperationToolHandler
        (src/server/providerOperationToolHandler.ts:56-191)
     b) service tools (everything else): createEvidenceToolHandler
        (src/server/contractToolHandler.ts:167-204) or value handler (:206-460)
     c) session tools: registerSessionTools (src/server/registerSessionTools.ts) + sessionToolBindings
  -> runAdmittedToolOperation (src/server/admittedToolOperation.ts:11-25)
       -> source.session.withAdmittedAnalysis (src/server/analysisAdmission.ts:38-53)  [serialises/guards against session state, cancellation]
  -> analysis.execute(operation, params, {signal, progress, snapshotContext})
       (BinarySession.execute, src/application/binary/BinarySession.ts:1350-1393)
       -> SessionProviderRouter / CompositeProvider (src/application/binary/SessionProviderRouter.ts) picks the bound provider client
       -> provider adapter (Hopper bridge, Ghidra headless, IDA MCP, Kuna, native...) returns AnalysisExecution
  -> completedOperationEvidence(...) wraps it as Evidence (providerOperationToolHandler.ts:140-153; createEvidence at src/domain/evidence.ts:707-731)
  -> dependencies.recordEvidence(evidence)  -> InvestigationRecords / EvidenceLedger (in memory)
  -> server.delivery.toEvidenceToolResult(...)  (src/server/ToolResultDelivery.ts:391-470) -> CallToolResult (text + structuredContent)
```
VERIFIED by reading each cited function. Service tools that do not go through a long-lived provider (all the offline format inspectors) skip the router: their handler calls a service object created in `src/composition/<name>.ts` and the result is turned into Evidence by the service itself.

### 2.2 CLI path

```
scripts/rea.mjs -> dist/cli-runtime/cli.js (src/cli.ts createCli, :146-171)
  -> createCliShell (src/cli/cliShell.ts:60-144) registers 70 command modules (`cli.ts:91-166`) from CLI_REGISTRATION_ORDER
  -> runCliCommand (src/cli/runCliCommand.ts:105-230): parse argv (argvParser.ts) -> validate output flags -> withCliEvidencePublication
  -> entry.definition.run(...) = registerContractCommand (src/cli/contractCommand.ts, 426 lines) built from the SAME contract object
       -> service call (e.g. inspectWithService(() => createYaraMatchesService(env)))  [src/cli/yaraCommands.ts: 37 lines for one command]
       -> or createDirectAnalysis(env).runDirectAnalysis (src/composition/directAnalysis.ts:67-106 -> src/application/DirectAnalysis.ts, 971 lines),
          which opens a one-shot BinarySession in-process and calls the same session.execute
  -> projectCliCommandOutput + cliResultOutput: json / jsonl / toon / human table, --filter-output, --format, evidence_output files
```
Key point (VERIFIED): the CLI and MCP adapters both derive from the same `ToolContract` objects (name, Zod input/output schemas, examples, effects). A typical CLI registration is 25-70 lines binding one contract to one service (`src/cli/yaraCommands.ts`, `cutterCommands.ts` 71 lines, `coreAnalysisCommands.ts` 23 lines). So the 235-command surface is generated, not hand-written, and the expensive part is the contracts plus services, not the adapters.

### 2.3 Evidence, retention, paging

- `Evidence` (`src/domain/evidence.ts:208-240`): id, format, subject (target sha256/path), provider, analysis_profile, predicate_type, operation, parameters, raw_result, normalized_result, confidence (observed/derived/inferred), authority, environment, limitations, relationship_coverage, locations, evidence_links. `evidence_id` is `ev_` + a digest over canonical semantic JSON (`evidence.ts:707-751`), so it is content-addressed, immutable and re-verified on import (`authenticateParsedEvidence`, `:602`).
- Retention is in memory only: `InvestigationRecords` (`src/application/investigation/InvestigationRecords.ts:25-187`) wraps `EvidenceLedger`. The cap is one quarter of V8 `total_available_size` (`InvestigationRetention.ts:29-33`); nothing is ever evicted; recovery is `export_evidence_bundle` then `reset_investigation` (`InvestigationRetention.ts:77`). No database or disk persistence in this layer. VERIFIED.
- Durable output is explicit: `export_evidence_bundle`/`import_evidence_bundle`, CLI `--evidence_output`, `rea evidence-export`; CLI retains in a directory with a byte cap (`src/cli/cliEvidenceRetention.ts`, `CLI_RETAINED_EVIDENCE_ENVIRONMENT`).
- Retrieval of retained data: `inspect_analysis_view` pages JSON of a retained record (`src/application/analysisView`, `src/domain/analysisView` ~50k lines of per-producer summary/page schemas), `get_evidence_bundle`, and the `rea://evidence/{id}` resource.

## 3. Progressive catalog and result budgets

### 3.1 Tool-catalog controls (all VERIFIED)

| Control | Mechanism | Where |
|---|---|---|
| `REA_MCP_TOOL_CATALOG_PROFILE=full` (default) / `hot-cold` | hot-cold registers everything, then disables all but 4 hot tools and adds `discover_tools`; `discover_tools{query|names, load, offset, limit}` enables chosen tools and sends `notifications/tools/list_changed` (needs a client that refreshes) | `src/config/mcpToolCatalogProfile.ts`, `src/server/ProgressiveToolCatalog.ts:44-211`, `EvidenceMcpServerCore.ts:234-262`, `createServer.ts:639` |
| Hot set | `binary_session, open_binary, close_binary, get_evidence_bundle` | `src/contracts/catalog/catalogDiscovery.ts:5-10` |
| Discovery page | default 3 tools, max 20; descriptions cut to 240 chars unless exact names; word-ranked search | `catalogDiscovery.ts:12-18`, `ProgressiveToolCatalog.ts:23-30,92-103`, `toolCatalogSearch.ts` (136 lines) |
| `REA_MCP_TOOL_FAMILIES` | advertise only a subset of the 20 families | `src/config/mcpToolFamilies.ts`, `toolFamilies.ts:170-181` |
| Schema presentation | compact input schema + `REA_MCP_OUTPUT_SCHEMA_PROFILE`, `REA_MCP_INPUT_SCHEMA_PROFILE`; `tools/list` pagination budget | `src/contracts/compactInputSchema.ts` (189), `compactOutputSchema.ts` (160), `src/server/toolListPagination.ts`, `config/mcpToolsListPageBudget.ts` |
| Catalog identity | sha256 digests of tools/prompts to detect catalog drift between recorded and live | `src/contracts/catalog/catalogIdentity.ts` (227) |

Measured effect: 293 tools = 517 KB of `tools/list`; hot-cold = 5 tools / 9.2 KB (about 56x smaller).

### 3.2 Result budgeting (all VERIFIED)

Two budgets, both in `src/server/ToolResultDelivery.ts` (1,105 lines, the largest single server file):
1. Transport ceiling: `REA_MCP_MAX_RESPONSE_BYTES`, floor and default 10 MiB (`src/domain/analysisResourceLimits.ts:163`, `src/config/mcpResponseBudget.ts`); usable result budget = ceiling - 1024 (`ToolResultDelivery.ts:288`). Also a Node single-string ceiling check (`toolResultEncoding.ts`, `mcpResultStringAllowance`).
2. Agent token-oriented budget: `REA_AGENT_RESULT_BUDGET_BYTES` default 32,768, min 4,096, max 10 MiB (`analysisResourceLimits.ts:159-161`, `src/domain/agentResultBudget.ts`, `agentBudgetFailure.ts`); runtime changeable via `update_analysis_settings`. It estimates tokens from JSON bytes.

Overflow behaviour (`toEvidenceToolResult`, `ToolResultDelivery.ts:391-470`): if the complete Evidence fits, return it inline; if over agent budget and retainable, return a *summary* Evidence plus `delivery` facts and a `rea://evidence/...` link, and let the caller page via `inspect_analysis_view` (follow `coverage.next_offset`) or export; if the summary also does not fit, return a typed `resource_constraint` error whose `details` names the next call (`OverflowRecovery`, `:122`). Partial results on cancellation/failure are budgeted too (`toPartialErrorToolResult`, `:572-700`). Every contract can declare a `retainedSummary` with a producer-specific summary view (`providerOperationToolHandler.ts:62-66`), which is why `domain/analysisView` is so large.

### 3.3 Essential versus incidental

- **Essential to the product idea (rebuild):** Evidence record + content-addressed id; retained ledger; overflow -> retained summary -> paged view -> export bundle; typed error contract with recovery instructions; contract-driven registration. This is roughly: `domain/evidence*.ts`, `InvestigationRecords/Ledger/Retention` (~2.5k lines), `ToolResultDelivery` core (could be about 300-400 lines for a simpler policy), `analysisView` generic pager.
- **Incidental/optional (can drop or simplify):** hot-cold catalog (about 700 lines incl. identity) only matters for clients with small tool budgets; `REA_MCP_TOOL_FAMILIES` is a cheaper alternative; recorded-catalog deferred start (`main/deferredRuntime.ts`); output-schema profiles; 20+ per-producer summary schemas under `domain/analysisView/summarySchemas`. The defensive size machinery (UTF-16 code-unit allowances, string-ceiling recovery text) exists because stdio buffers are small; INFERRED that a bank deployment over HTTP or with fixed clients needs much less.

## 4. Layering (production code only; tests and fixtures excluded)

Method: Node script scanning `import ... from "./..."`, `export ... from` and dynamic `import()` in `src/**/*.ts`, resolving each to the top-level `src/` directory (67 directories counted, `/home/user/demo` scratch script, not committed). Counts are import statements. VERIFIED.

### 4.1 Declared model

`scripts/lib/module-layers.mjs:1-12` fixes the order (low to high): kernel, domain, contracts, foundation (compression, config, filesystem, hopperPaths, platform, process, resources, windows, identity.ts, logger.ts), ports, providerCore (`providers`), providers (about 45 directories), application, composition, adapters (cli, main, server, root entry files). Rules are enforced in `npm run lint` via `scripts/verify-module-boundaries.mjs`, with baseline `scripts/lib/module-layers.baseline.json` = `{"upward":{}, "cycles":[], "crossProvider":{}, "entry":{}}` and `LAYER_EXCEPTIONS = []`. I ran it: "Checked resolved module boundaries in 5867 source files", exit 0. `docs/architecture-patterns.md` is NOT a description of this; it is generic.

### 4.2 Import matrix (rows import columns; number of import statements)

| from \ to | kernel | domain | contracts | config | ports | foundation (resources, filesystem, process, platform, windows...) | provider pkgs (incl. providers core, model) | application | composition | server | cli |
|---|---|---|---|---|---|---|---|---|---|---|---|
| domain | 165 | - | | | | | | | | | |
| contracts | 19 | 483 | - | | | | | | | | |
| config | | 144 | 3 | - | | | | | | | |
| ports | | 279 | 5 | | - | 8 | | | | | |
| model | 4 | 43 | | 1 | 2 | 9 | | | | | |
| application | 105 | 2,595 | 64 | 33 | 280 | 375 | 62 | - | | | |
| composition | 3 | 56 | 4 | 9 | 38 | 34 | 194 | 124 | - | | |
| server | 16 | 178 | 61 | 20 | 25 | 23 | 7 | 222 | 4 | - | |
| cli | 20 | 284 | 102 | 11 | 15 | 47 | 16 | 117 | 96 | 4 | - |
| main | 5 | 13 | 2 | 5 | 3 | 3 | | 5 | 3 | 11 | 1 |

(Rows import columns. Blank = zero. Root entry files such as `cli.ts`, `main.ts` add 89 imports of `cli/*`, 12 of `application`, 10 of `contracts`, etc.)

Other facts from the same scan:
- Imported-by: `domain` by all 67 dirs; `ports` by about 45 provider dirs plus application/server/cli/composition/main; `application` ONLY by root files, cli, composition, main, server; `server` ONLY by root files, cli, main; `cli` ONLY by root files and main; `composition` by root, cli, main, server; `model` ONLY by composition. So the adapter tier is cleanly outermost.
- No provider directory (about 45 of them) imports `application`, `server`, `cli`, `composition` or `main`. Provider-to-provider edges total 6 declared pairs: artifacts->uefi 2, artifacts->native 1, browser->electron 5, captures->pcap 1, desktop->electron 1, inspector->browser 10.
- `composition` is the only place that names concrete providers (41 imports from `native`, 19 from `browser`, 9 firmware, 8 dotnet, and so on, about 45 provider packages) - the intended dependency-injection root (`src/composition/binary.ts:8-12` constructs HopperProvider, GhidraProvider, IdaProvider, KunaProvider).

### 4.3 Violations and smells

By the repo's own rules there are zero violations (the check passes, baseline empty). Against a strict hexagonal reading, I found these:
1. `application` imports concrete adapter packages: `desktop` (34 imports, 15 files, e.g. `application/SetupHost.ts` -> `../desktop/DesktopBuildSetupHost.js`), `hopperPaths` (Doctor, MacHopper, LinuxHopper, SetupPlan), `reference` (ReferenceSourceImport*.ts x6), `frida` (`UpdateRuntime.ts` -> `FridaBindingReadiness`), `uefi` (`BinaryTargetResolver.ts` -> `UefiFormatProbe`), `windows` (`ClientConfigPath.ts`), `artifacts` (`releaseExposure/ReleaseExposureService.ts` -> `artifacts/DesktopApplicationService`), `providers` (14), and root files (28). These are permitted by the declared order (providers are below application) but mean "application" is not provider-agnostic. The `application/desktop` folder (11.5k lines) is itself a provider-sized subsystem inside the application layer.
2. `server` reaches concrete adapters directly: `server/debuggerToolBindings.ts` -> `cutter/CutterBridgeService`, `gdb/GdbSessionManager`, `rizin/RizinDebugSessionManager`; `server/sessionToolBindings.ts` -> `browser/history/playwrightTrace/PlaywrightTraceDecoder`; `createServer.ts` and `browserToolBindings.ts` -> `composition/*` (4). Several `server` files import `process/*` capture and identity types.
3. `ports/AnalysisProvider.ts:12-17` builds its `AnalysisOperation` union from contract tool-name types (`OfficialToolName`, `EnhancedToolName`, `NativeToolName`, ...). The port is therefore coupled to the MCP tool catalog; a new tool changes the port type. This is the biggest design coupling I found.
4. `application` also imports `contracts` (64) and `cli` -> `domain` (284) directly; `cli` -> concrete `desktop, apkSignature, electron, inspector, browser, objdump, rizin, gdb, uefi, hopperPaths` (about 10 files). Minor.
5. `src/model` is named like a domain package but is a provider (GGUF/safetensors/pickle reader for `inspect_model_artifact`), imported only by composition. `src/providers` is the shared provider core, not "providers".
6. `domain` is not "pure small domain": 350k lines, 1,409 files, with subtrees `javascript` 72k, `analysisView` 50k, `firmware` 29k, `native` 25k, `desktop` 24k, `apple` 18k, `managed` 14k. It holds format parsers and output schemas, which is why everything depends on it (2,595 imports from `application` alone). This is a size/ownership problem more than an import-direction problem.

## 5. Real size (lines, `wc -l`, so includes blank/comment lines)

Per-directory (production / test beside source), files = production `.ts` files. Test-to-code ratio is high (0.86 inside `src/`, plus another 844k lines under `tests/`).

| Dir | Files | Code | Tests | Notes |
|---|---|---|---|---|
| domain | 1,409 | 349,988 | 263,392 | schemas + parsers + view schemas; largest by far |
| application | 478 | 128,086 | 134,414 | workflows, session, client registration, doctor, Hopper install, JS analysis (17.9k), desktop (11.5k), environment (9.8k), binary session (7.7k), investigation (2.5k) |
| artifacts | 162 | 51,643 | 78,869 | archive/app-package inventory |
| native | 137 | 48,244 | 57,961 | Mach-O/PE/ELF tooling, LLDB, UI |
| browser | 139 | 40,602 | 35,745 | CDP/Playwright |
| process | 100 | 26,075 | 34,036 | process lineage, capture, ownership |
| cli | 143 | 25,624 | 647 | adapters, mostly thin; most files are thin per-family registrations; the shared machinery is `contractCommand.ts` 426, `runCliCommand.ts` 230, `cliShell.ts` 144, plus output/format files (INFERRED split) |
| ghidra | 86 | 24,447 | 32,801 | |
| contracts | 152 | 20,811 | 7,511 | 293 contracts; 14.7k in top-level files |
| server | 66 | 13,560 | 11,149 | MCP server, delivery, catalog, HTTP, environment serving |
| kuna | 36 | 11,885 | 626 | |
| hopper | 29 | 9,719 | 7,580 | |
| resources | 37 | 8,424 | 3,088 | memory/heap/resource admission |
| desktop | 38 | 8,378 | 12,541 | |
| javascript | 23 | 8,006 | 5,469 | |
| dotnet / uefi / adb / android / ida | 28/22/19/20/20 | 6.7k/6.5k/6.4k/6.2k/5.8k | | |
| il2cpp, gpu, firmware, model, pcap | | 5.4k, 4.9k, 4.8k, 4.7k, 4.1k | | `il2cpp` and `model` have 0 test lines in `src/` (tests may be under `tests/`; INFERRED) |
| providers | 22 | 3,913 | 3,553 | shared provider core |
| config | 52 | 3,909 | 2,278 | about 73 env settings |
| composition | 94 | 3,426 | 0 | wiring only, no unit tests beside it (covered by `tests/composition`) |
| ports | 91 | 2,816 | 289 | interfaces only |
| all others (about 35 small dirs: sqlite, python, yara, flutter, gdb, apktool, rizin, wasm, oci, frida, evm, cutter, deb, go, ...) | | each 0.06k-3k | | |
| **TOTAL src** | **3,731** | **905,023** | **780,733** | plus `tests/` 843,694 (2,953 files), `scripts/` 139,610, `bridge/` 24,309 |

My area only: server 13.6k + composition 3.4k + application 128.1k + contracts 20.8k + model 4.7k + config 3.9k + cli 25.6k + main 1.7k + ports 2.8k + root entry files 3.1k = about 207,700 lines of production code (this excludes `domain`, which these layers lean on and which is bigger than all of them combined).

### Essential core versus breadth (judgment)

- **Essential core** (what a bank would still need for "analyze a binary, retain evidence, answer with budgeted results, drive it from MCP and CLI"): kernel 0.3k; `domain` evidence/error/result/budget plus the native/analysis schemas that the direct+enhanced tools return (a small subset of the 350k); `ports` 2.8k; `contracts` machinery (toolContractTypes/Helpers/Effects/advertisedTool/compact schemas about 1.2k) plus contract definitions; `application/binary` 7.7k, `application/investigation` 2.5k, `EnhancedTools`, `DirectAnalysis` about 1k; `server` core (EvidenceMcpServerCore, createServer, contractToolHandler, providerOperationToolHandler, ToolResultDelivery, ProgressiveToolCatalog, registerSessionTools about 6-7k); `cli` shell + contractCommand + output (about 10k); `composition/binary.ts` + capabilityServices (1k); one analysis provider (Ghidra 24k or Hopper 9.7k or IDA 5.8k). Rough total including contracts/schemas for the direct+enhanced+session tool set (about 100 tools): 60-100k lines. INFERRED estimate, not measured.
- **Breadth** (each one stand-alone and mostly independent): about 190 of the 293 tools are single-purpose static inspectors or provider wrappers (36 artifact formats, 30 binary diagnostics, 24 ADB, 12 browser, 9 Frida, ...). They are independent leaf modules; the platform owes them one contract, one service, one CLI registration and tests.
- **Largest breadth subsystems inside my area that are not "core":** `application/javascript` (17.9k, JS analysis/recovery), `application/desktop` (11.5k, desktop build computer), `application/environment` (9.8k, agent environment bundles), client-registration (30 `Client*.ts` files, about 6-8k INFERRED), Hopper download/install (about 15 files), `decompileDirectory` 3.4k.

## 6. Rebuild difficulty per component

Scale: Low = mostly mechanical from the contract (days); Med = real design (weeks); High = months or intricate invariants. Reasons are from code I read; "(I)" = inferred.

| Component | Rating | Why |
|---|---|---|
| Tool contract table (293 contracts) | High (volume, not design) | 20.8k lines of contracts plus the Zod schemas they reference live in `domain` (hundreds of thousands of lines); descriptions are long, behaviourally precise policy text (for example `search_instructions`, `procedure_pseudo_code`). Parity means reproducing every input/output schema and the exact limits. Fully mechanical to regenerate from the existing contracts if they can be reused; a re-spec from scratch would be weeks per family. |
| CLI adapter | Low | Generated from contracts (`contractCommand.ts`); each command registration is 25-70 lines (`yaraCommands.ts`). Output formats (json/jsonl/toon/human, filters, completion, update notice) are about 8-10k lines but standard. |
| MCP server shell + registration | Med | `createServer.ts` 705 + bindings. The SDK does the protocol; the work is admission, cancellation, progress, request tracking, input-element budget, HTTP (`RequestTrackingMcpServer`, `serveStreamableHttp`). Careful stdio drain/shutdown semantics (`DrainingStdioTransport`, 3 test files) are subtle. |
| Result delivery / budgets / overflow recovery | High (for exact parity) | `ToolResultDelivery.ts` 1,105 lines + `agentResultBudget`/`agentBudgetFailure`/`toolResultEncoding`; many corner cases (partial results on error, forwarded image content, string-length ceiling, recovery tool availability depending on scoped catalog). A simpler policy is Low-Med; tests in `ToolResultDelivery.*.test.ts` show how many cases exist. |
| Progressive catalog (`discover_tools`) | Low | 211 + 136 + 115 lines; straightforward ranking and enable/disable (`ProgressiveToolCatalog.ts`). Needs client `list_changed` support. |
| Evidence model + ledger + retention | Med | Content-addressed canonical-JSON hashing with immutability tracking, heap-headroom admission, import/export and authentication (`evidence.ts` 835 lines, ledger/retention about 2.5k). Idea is simple; the canonical digest, freeze, and size accounting need care. |
| Session lifecycle + provider routing | High | `BinarySession.ts` (1,400+ lines) with open/close, snapshot cache, provider alternatives/refusal reasons, liveness, restoration, snapshot replay (`application/binary` 19k lines incl. tests 7.7k prod). Many states and recovery paths. |
| Analysis providers (Ghidra, Hopper, IDA, Kuna) | High | Out of my scope but critical: 24k/9.7k/5.8k/11.9k lines, plus `bridge/` helper scripts and licensed host tools. Not available to rebuild without those apps. |
| Offline format inspectors (about 150 tools) | Low each, High in sum | Independent, bounded, no network; but each carries many format quirks and limits; total is hundreds of thousands of lines in `domain` + `artifacts` + `native` + others. |
| Runtime observers (Frida, GDB, Rizin debug, LLDB, UI Automation, ADB, browser, Electron) | High | Process ownership/lineage/cleanup (`src/process` 26k), cross-platform behaviour, external tools; safety-critical. |
| Config (about 73 settings) | Low-Med | `parseConfig.ts` + parsers; every setting is bounded and documented; `analysisSettings` also runtime-editable with revisions (`update_analysis_settings`). |
| Composition root | Low | 3.4k lines of wiring (`src/composition/*.ts`), mostly lazy `import()`. |
| Client registration/doctor/setup/update | Med | 30+ files each knowing one client's config format (JSON/TOML/YAML), transactional writes and backups; low value for a bank deployment (INFERRED). |
| Layer/architecture guards (`scripts/verify`) | Med | About 23 custom guard scripts under `scripts/verify` (completeness enums, ceiling registries, budget arithmetic) enforce domain invariants; worth keeping as test infrastructure. |

## 7. UNVERIFIED / could not determine

- Behaviour on macOS/Windows: I ran only on Linux. I believe the catalog is host-independent (availability is reported at runtime) but did not run it elsewhere.
- Whether the published npm package sets `RECORDED_MCP_CATALOG_SHA256` (deferred start path). Source says `undefined`; the build step `scripts/record-mcp-catalog.mjs` was not run.
- Exact input requiredness per field (I extracted top-level keys, not required/optional or types) and 22 contracts whose schemas are unions/refinements (the key list says "(union/refined schema)"). The full JSON schemas can be dumped from `tools/list` with the same harness.
- Which provider implements each tool at runtime (for provider-operation tools Hopper vs Ghidra vs IDA vs Kuna support differing subsets, recorded per capability in `CapabilityDescriptor`). The "Backing" column is a mapping from contract group to source area, not a per-tool runtime probe.
- Quality/coverage of the tests: I counted lines only, did not run the 780k+844k lines of tests, so "all features work" is NOT verified. Real-provider tests need Hopper/Ghidra/IDA, Rizin, GDB, Docker, devices (`docs/testing-lanes.md`).
- Whether `domain` (350k) could be cut: I did not analyse it; another analyst has it. I only measured its fan-in.
- The estimate "60-100k lines for a core subset" is a guess from directory sizes, not from dependency slicing of the 100 core tools.
- Client-config writers (30 files) were not read in detail; their count is from filenames.
- Mutation testing, `knip` dead-code analysis, and the product-catalog generator (`scripts/generate-product-catalog.mjs`) were not run; there may be additional counts there (CLI/MCP totals) I did not cross-check.
- Scratch artifacts used for measurement (not in the repo): `/tmp/claude-0/s/344089438544/scratchpad/tools.json` (293 contracts with names, families, groups, input keys), `mcplist.json` (live `tools/list` output: names, byte size, hot-cold output), `cli_llms.txt` (CLI index), `layer.json` (import matrix), `sizes.txt`.

---

## Appendix A. Complete tool inventory (293)

### Family `session` (25 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `open_binary` | MCP-only | path, format, architecture, entry_point, base_address, architecture_variant, vector_table_address, flash_offset, partition_table_offset, provider_id, snapshot_path | Open a validated local artifact or analysis database and bind its analysis provider. | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 2 | `open_bundle_resources` | MCP-only | path | Open a local app bundle for read-only plist, Interface Builder, asset catalog, and keyed archive inspection without resolving or i | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 3 | `close_binary` | MCP-only | snapshot_path, overwrite | Release the active engine and owned resources while retaining investigation Evidence and complete Unknown history in memory. | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 4 | `reset_investigation` | MCP-only | save_path, overwrite | Discard retained Evidence and Unknown revision history, including engine replay/source bindings, while keeping a healthy active en | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 5 | `binary_session` | MCP-only | detail, refresh_candidates, expected_package_version, expected_catalog_digest, expected_server_path | Inspect current target, provider capabilities, analysis and server identity without starting analysis. | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 6 | `export_evidence_bundle` | MCP-only | path, overwrite | Atomically write the session's deterministic Evidence bundle to the requested local path. | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 7 | `import_evidence_bundle` | MCP-only | path | Read the JSON bundle at the supplied local path, validate every Evidence ID and canonical manifest, then atomically merge it. | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 8 | `capture_process_scenario` | MCP-only | executable, arguments, dry_run, working_directory, environment, filesystem_observation_paths, terminal, events, timeout_ms, idle_timeout_ms, settle_ms, finalization_ms, limits, normalization | Run a caller-selected command under a PTY and return process capture Evidence and unknowns. | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 9 | `compare_process_captures` | `rea compare-process-captures` | left, right, trace_spec, max_capture_age_ms | Compare compatible process captures, inline or by {kind:"retained-evidence",evidence_id}, across terminal, interaction, lifecycle, | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 10 | `compare_artifacts` | `rea compare-artifacts` | left, right, detail | Compare complete artifact inventories by occurrence path, content identity, metadata and graph relations; root . | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 11 | `cluster_artifacts` | `rea cluster-artifacts` | max_members, max_index_nodes, max_working_bytes, detail, members, shared_member_minimum, offset, limit | Cluster two or more labelled artifact inventories by exact root bytes and shared byte-identified content. | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 12 | `match_native_functions` | `rea match-native-functions` | left, right, left_observations, right_observations, detail | Pair two retained list_procedures inventories by unique exact symbols, then unique identical observed bytes. | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 13 | `compare_functions` | MCP-only | left, right, include_normalized_views, max_named_symbol_code_units, max_normalized_diff_edits, normalized_diff_timeout_ms | Compare two analyze_function records or exact retained references. | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 14 | `compare_bundles` | MCP-only | left_bundle_path, right_bundle_path, record_pairs, detail | Compare two canonical Evidence bundles by exact record membership, explicit one-to-one observation pairs, and complete residual-un | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 15 | `find_changed_behavior` | MCP-only | comparisons | Aggregate validated process, artifact, and function comparison Evidence, supplied inline or by exact retained-evidence references  | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 16 | `build_call_path` | MCP-only | functions, start, goal, max_paths | Build the shortest direct-callee paths from complete analyze_function Evidence supplied inline or by exact retained-evidence refer | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 17 | `correlate_static_and_runtime` | MCP-only | static_comparisons, runtime_comparisons, mappings | Evaluate every explicit caller-declared hypothesis between static and runtime comparison Evidence supplied inline or by exact reta | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 18 | `verify_reconstruction` | MCP-only | specification | Verify a finite typed behavioral, structural, and visual specification against a canonical Evidence bundle. | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 19 | `list_unknowns` | MCP-only | status, severity, domain, offset, limit | List tracked questions' current revisions in deterministic ID order, with exact status/severity/domain filters. | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 20 | `record_unknown` | MCP-only | question, severity, domain, comparison_conclusion_scope, supporting_evidence_ids, contradicting_evidence_ids, required_authority, required_confidence, required_environment, recommended_probes, relationships | Create one deterministic residual unknown and immutable mutation evidence. | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 21 | `update_unknown` | MCP-only | unknown_id, expected_revision, status, severity, supporting_evidence_ids, contradicting_evidence_ids, required_authority, required_confidence, required_environment, recommended_probes, relationships, resolution | Append a full-state revision to one tracked question, with immutable mutation Evidence. | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 22 | `verify_unknown_resolution` | MCP-only | unknown_id | Check a tracked question's current resolution against bundled Evidence, required authority/confidence/environment and revision int | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 23 | `get_evidence_bundle` | MCP-only | detail, filters, offset, limit, traversal, linked_evidence_id, link_status | Read retained Evidence and tracked questions without rerunning providers; detail links with linked_evidence_id finds direct referr | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 24 | `get_navigation_context` | MCP-only | document | Return the selected document, current address, and containing/current procedure in one provider-neutral result. | application/binary/BinarySession + application/investigation (session & Evidence ledger) |
| 25 | `inspect_address_context` | MCP-only | address, document | Inspect one explicit reproducible address for its analyzed name, containing procedure, regular and inline comments, and matching b | application/binary/BinarySession + application/investigation (session & Evidence ledger) |

### Family `direct` (43 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `annotate_native_function` | `rea annotate-native-function` | procedure, name, comment, inline_comment, signature, signature_max_utf16, parenthesis_max_depth | Atomically rename one function, set its prototype and/or change entry comments, verify readback, and return its refreshed complete | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 2 | `define_native_data_types` | `rea define-native-data-types` | declarations, declarations_max_utf16 | Add caller-authored C struct, union, enum and typedef definitions to the analysis database, e.g. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 3 | `inspect_native_load_image` | `rea inspect-native-load-image` | detail | Inspect provider source digests, loaded mappings, relocations, entries and register context without executing or changing the targ | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 4 | `inspect_native_data_type` | `rea inspect-native-data-type` | type, address, document | Inspect one recovered or caller-defined type by exact database category path or defined typed data address. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 5 | `inspect_native_instruction` | `rea inspect-native-instruction` | address, document | Inspect bytes, mnemonic, operand tokens, flow and typed incoming/outgoing references at one code/data address. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 6 | `resolve_native_call_targets` | `rea resolve-native-call-targets` | address, document | Resolve one call site from typed provider references. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 7 | `search_instructions` | `rea search-instructions` | mnemonic, operand, mode, case_sensitive, scalar, scalar_mask, procedure, start, end, limit, cursor, document | Find analyzed instructions by mnemonic, operand text and decoded immediate value, e.g. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 8 | `address_name` | MCP-only | document, address | Resolve the primary analyzed name at a code or data address. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 9 | `comment` | MCP-only | document, address | Read the regular analysis comment at an explicit address, or the current cursor where supported. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 10 | `current_address` | MCP-only | document | Return Hopper's current cursor address for the selected document. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 11 | `current_procedure` | MCP-only | document | Return the analyzed procedure containing Hopper's current cursor. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 12 | `current_document` | MCP-only | (union/refined schema) | Return the document currently selected by REA's Hopper bridge. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 13 | `goto_address` | MCP-only | address, document | Move Hopper's GUI cursor to a mapped address and return the observed cursor address. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 14 | `inline_comment` | MCP-only | document, address | Read the inline instruction comment at an explicit address, or the current cursor where supported. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 15 | `list_bookmarks` | MCP-only | document | List every bookmark in the selected Hopper document as address and name pairs; unnamed bookmarks retain a null name. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 16 | `list_documents` | MCP-only | (union/refined schema) | List provider program or document identities. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 17 | `list_names` | MCP-only | document, address, detail | List every analyzed memory and external symbol as address/value pairs. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 18 | `list_procedures` | `rea list-procedures` | document, detail | List every analyzed procedure as address/value pairs after provider analysis. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 19 | `list_segments` | MCP-only | document | List segments or memory blocks using exclusive end addresses. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 20 | `list_strings` | MCP-only | document, address, detail | List every provider-reported string object or candidate, or filter to one address, as address/value pairs with encoding, terminato | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 21 | `next_address` | MCP-only | document, address | Return the next analyzed object address after an explicit address or current cursor. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 22 | `prev_address` | MCP-only | document, address | Return the previous analyzed object start before an explicit address or current cursor. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 23 | `procedure_address` | MCP-only | procedure, document, detail | Resolve an unambiguous procedure symbol name or provider-normalized address to its canonical entry address. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 24 | `procedure_assembly` | MCP-only | procedure, document | Return assembly for one analyzed procedure identified by symbol or hexadecimal address. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 25 | `procedure_callees` | MCP-only | procedure, document, detail | List observed callees by symbol or address. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 26 | `procedure_callers` | MCP-only | procedure, document, detail | List observed callers by symbol or address. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 27 | `procedure_info` | MCP-only | procedure, document | Return provider metadata for one procedure identified by symbol or address: entrypoint, signature, locals, size, block count, and  | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 28 | `read_function_instructions` | MCP-only | procedure, document | Return every raw instruction for one analyzed procedure. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 29 | `search_bytes` | `rea search-bytes` | pattern, mask, document, start, end, limit, cursor | Find masked byte signatures in initialized analyzed memory. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 30 | `read_bytes` | `rea read-bytes` | address, length, document, detail | Read analyzed bytes from one provider-normalized virtual address. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 31 | `address_to_file_offset` | `rea address-to-file-offset` | address, document | Map one provider-normalized virtual address to its original nonnegative file offset. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 32 | `procedure_references` | `rea procedure-references` | procedure, direction, document, detail | Return incoming or outgoing reference edges for one procedure. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 33 | `procedure_pseudo_code` | MCP-only | procedure, document, analysis, detail | Decompile one analyzed procedure by symbol or provider-normalized address. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 34 | `resolve_containing_procedure` | MCP-only | address, document, detail | Resolve an arbitrary address, including an interior instruction or exact external entry, to its provider-analyzed containing proce | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 35 | `search_procedures` | MCP-only | pattern, mode, case_sensitive, document, detail | Find analyzed procedures by literal name (default) or regex, including accepted secondary names. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 36 | `search_strings` | MCP-only | pattern, mode, case_sensitive, document, detail | Find provider-reported strings by literal text (default) or regex. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 37 | `set_address_name` | MCP-only | address, name, document | Assign an analyst name to one mapped hexadecimal address and report whether the native edit succeeded and exact readback matched. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 38 | `set_addresses_names` | MCP-only | names, document | Assign analyst names to multiple mapped addresses in one call and return per-address edit/readback success booleans. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 39 | `set_bookmark` | MCP-only | address, name, document | Create or update a bookmark at a mapped hexadecimal address and report readback success. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 40 | `set_comment` | MCP-only | address, comment, document | Write a regular analysis comment at a hexadecimal address and return whether readback matched. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 41 | `set_inline_comment` | MCP-only | address, comment, document | Write an inline instruction comment at a hexadecimal address and return whether readback matched. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 42 | `unset_bookmark` | MCP-only | address, document | Remove the bookmark at a mapped hexadecimal address and return whether it is absent. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |
| 43 | `xrefs` | `rea xrefs` | document, address, detail | Return analyzed references to a code or data address. | Analysis provider (Hopper / Ghidra / IDA / Kuna) via SessionProviderRouter + providerOperations |

### Family `enhanced` (16 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `inspect_native_dispatch_metadata` | `rea inspect-native-dispatch-metadata` | max_records, objc_class_import_addresses, objc_class_import_addresses_complete, max_input_bytes | Read Objective-C and Swift dispatch metadata from the selected Mach-O slice when the native reader is available, including optiona | application/EnhancedTools over the active analysis provider |
| 2 | `get_objc_classes` | MCP-only | pattern, max_input_bytes | Find Objective-C class labels, and on Mach-O the classes the selected image's own class list decodes (including Swift @objc classe | application/EnhancedTools over the active analysis provider |
| 3 | `get_objc_protocols` | MCP-only | (union/refined schema) | Discover and deduplicate Objective-C and Swift protocol labels. | application/EnhancedTools over the active analysis provider |
| 4 | `batch_decompile` | MCP-only | addresses, detail | Decompile an explicit list of procedure symbols/addresses in input order, with one provider read active per batch. | application/EnhancedTools over the active analysis provider |
| 5 | `decompile_all` | `rea decompile-all` | output_directory, layout, resume, retry_failed, name, namespace, address_start, address_end, limit | Export pseudocode for all or selected analyzed functions to a directory; returns a manifest/index, with bodies kept in files. | application/EnhancedTools over the active analysis provider |
| 6 | `get_call_graph` | MCP-only | address, direction, max_depth, max_nodes, detail | Traverse the provider-observed caller or callee graph from one symbol/address, returning canonical-address nodes with per-node out | application/EnhancedTools over the active analysis provider |
| 7 | `analyze_swift_types` | MCP-only | category, pattern | Classify analyzed Swift procedure names into classes, structs, enums, protocols and extensions using manglings or same-address sym | application/EnhancedTools over the active analysis provider |
| 8 | `find_xrefs_to_name` | MCP-only | name, limit, offset | Find references to an analyzed symbol name: resolves an exact observed name, then an import by its imported or library-qualified n | application/EnhancedTools over the active analysis provider |
| 9 | `binary_overview` | MCP-only | (union/refined schema) | Summarize the bound document, complete provider-inventory procedure/string row counts, and segments when supported. | application/EnhancedTools over the active analysis provider |
| 10 | `analyze_function` | MCP-only | procedure, detail | Inspect one native function by symbol or provider-returned address. | application/EnhancedTools over the active analysis provider |
| 11 | `inspect_native_api` | `rea inspect-native-api` | procedure | Inspect recovered parameter/return boundary types and jump-table dispatch for one native function selected by symbol or address. | application/EnhancedTools over the active analysis provider |
| 12 | `inspect_procedure_hardware_instructions` | `rea inspect-procedure-hardware-instructions` | procedure, hardware_architecture | Extract and classify non-MMIO architectural hardware instructions from one disassembled procedure using an explicit hardware_archi | application/EnhancedTools over the active analysis provider |
| 13 | `trace_feature` | MCP-only | query, case_sensitive, detail | Search procedure/string inventories for the complete literal query, then query xrefs at matched start addresses. | application/EnhancedTools over the active analysis provider |
| 14 | `trace_call_path` | MCP-only | start, goal, direction, max_depth, max_nodes | Resolve start and optional goal symbols or addresses, then trace provider-reported callers or callees. | application/EnhancedTools over the active analysis provider |
| 15 | `trace_native_ui_action` | `rea trace-native-ui-action` | max_depth, max_nodes, max_edges, action | Trace one unique compiled UI action, object ID, native symbol or exact function address through authored connections, encoded or s | application/EnhancedTools over the active analysis provider |
| 16 | `trace_native_values` | `rea trace-native-values` | procedure, max_depth, max_functions, max_call_sites, max_nodes, max_edges, offset, limit | Trace static value dependencies across resolved calls from one native procedure: high-p-code def-use, constants, operators, memory | application/EnhancedTools over the active analysis provider |

### Family `native` (51 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `observe_native_ui` | `rea observe-native-ui` | pid, window_id, screenshot, accessibility, max_nodes, native_ui_deadline_ms | Observe one already-running native app window by PID/window ID, bound to the active Mach-O (macOS) or PE (Windows) target. | src/native providers (Mach-O/PE tooling, LLDB, UI Automation) via providerOperations |
| 2 | `capture_native_ui_scenario` | `rea capture-native-ui-scenario` | pid, window_id, screenshot, accessibility, max_nodes, native_ui_deadline_ms, steps | Interact with one exact native app window on macOS (Mach-O, AX actions) or Windows (PE, UI Automation patterns) through selected-e | src/native providers (Mach-O/PE tooling, LLDB, UI Automation) via providerOperations |
| 3 | `sample_windows_process` | `rea sample-windows-process` | pid, duration_ms, interval_ms, max_samples, max_threads, max_modules, include_threads, include_modules | Sample one already-running Windows process read-only by PID, bound to the active PE executable target (verifying live MEM_IMAGE ba | src/native providers (Mach-O/PE tooling, LLDB, UI Automation) via providerOperations |
| 4 | `observe_native_calls` | `rea observe-native-calls` | capture_limits, breakpoints, arguments, environment, working_directory, duration_ms, max_events, argument_registers, backtrace_frames | Launch the active Mach-O under LLDB and record selected function/Objective-C method entries; the owned process is killed at max_ev | src/native providers (Mach-O/PE tooling, LLDB, UI Automation) via providerOperations |
| 5 | `inspect_macho` | `rea inspect-macho` | detail, native_command_timeout_ms | Inspect Mach-O slices, load commands, linkage, build metadata, segments/sections and permissions without launching Hopper. | src/native providers (Mach-O/PE tooling, LLDB, UI Automation) via providerOperations |
| 6 | `inspect_signature` | `rea inspect-signature` | native_command_timeout_ms | Inspect the selected Mach-O slice's signing identity, hashes, authorities, requirement, entitlements (with derived CarPlay categor | src/native providers (Mach-O/PE tooling, LLDB, UI Automation) via providerOperations |
| 7 | `inspect_plist` | `rea inspect-plist` | path, native_command_timeout_ms | Parse Info.plist from an open binary or bundle-resource session, or select path within that session. | src/native providers (Mach-O/PE tooling, LLDB, UI Automation) via providerOperations |
| 8 | `list_architectures` | `rea list-architectures` | native_command_timeout_ms | List thin/universal Mach-O slices with file offsets, sizes, alignment, coverage and native-tool provenance. | src/native providers (Mach-O/PE tooling, LLDB, UI Automation) via providerOperations |
| 9 | `demangle_swift` | `rea demangle-swift` | symbols, native_command_timeout_ms | Demangle an ordered list of single-line Swift symbols without Hopper. | src/native providers (Mach-O/PE tooling, LLDB, UI Automation) via providerOperations |
| 10 | `inspect_devicetree` | `rea inspect-devicetree` | path, max_file_bytes, max_nodes, max_properties, max_depth, max_decoded_bytes, detail | Inspect an explicit local flattened devicetree blob (FDT v16, v17 and later versions backwards compatible with v17) without execut | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 11 | `inspect_pe_load_config` | `rea inspect-pe-load-config` | path, max_file_bytes, max_callbacks | Inspect PE32/PE32+ TLS callbacks and sized load configuration without executing the image. | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 12 | `inspect_pe_overlay` | `rea inspect-pe-overlay` | path, max_file_bytes | Report the overlay appended after a PE32/PE32+ image without executing it. | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 13 | `inspect_binary_hardening` | `rea inspect-binary-hardening` | path, max_structure_bytes, max_table_entries, max_file_bytes | Inspect static hardening declarations in a local ELF, PE or Mach-O, including every universal slice. | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 14 | `inspect_native_initializers` | `rea inspect-native-initializers` | path, max_structure_bytes, max_file_bytes, offset, limit, architecture | List declared initializer/finalizer functions in a local ELF32/64 or selected Mach-O slice without execution. | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 15 | `inspect_elf_notes` | `rea inspect-elf-notes` | path, max_file_bytes, max_entries | Inspect one explicit local ELF32/ELF64 image's PT_NOTE program headers and SHT_NOTE sections without executing it or opening a dis | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 16 | `inspect_dwarf_units` | `rea inspect-dwarf-units` | path, max_structure_bytes, max_decompressed_bytes, max_file_bytes, offset, limit, architecture | Inspect DWARF 2 through 5 compile-unit headers and the unit DIE in one explicit local ELF, Mach-O, or PE image without executing t | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 17 | `identify_native_toolchain` | `rea identify-native-toolchain` | path, architecture, max_structure_bytes, max_file_bytes, max_scan_bytes, max_version_bytes | Identify whether a local ELF, PE or Mach-O image was built by Nim, Zig, Haskell (GHC), OCaml, D or Fortran (gfortran, Intel or LLV | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 18 | `inspect_elf_debug_link` | `rea inspect-elf-debug-link` | path, candidate_path, max_candidate_bytes, max_structure_bytes, max_file_bytes, max_entries | Inspect one explicit local ELF32/ELF64 image for separate debug-file linkage without executing it or opening a disassembler. | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 19 | `inspect_elf_unwind_ranges` | `rea inspect-elf-unwind-ranges` | path, max_structure_bytes, max_file_bytes, max_ranges, max_text_bytes, offset, limit | Inspect ELF32/64 .eh_frame and .eh_frame_hdr for paged FDE function ranges, associated CIE facts, LSDA/personality pointers, symbo | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 20 | `inspect_pe_unwind_ranges` | `rea inspect-pe-unwind-ranges` | path, max_file_bytes, max_entries, kind, offset, limit | Inspect the x64 PE exception directory (.pdata RUNTIME_FUNCTION entries): paged function begin/end/unwind RVAs, whether each entry | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 21 | `inspect_macho_function_starts` | `rea inspect-macho-function-starts` | path, architecture, max_file_bytes, max_structure_bytes, max_entries, kind, offset, limit | Decode LC_FUNCTION_STARTS and LC_DATA_IN_CODE for one thin Mach-O or one selected universal slice: paged function-start VM address | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 22 | `inspect_apple_ips` | `rea inspect-apple-ips` | path, max_file_bytes, max_threads, max_frames, max_images, max_registers, max_integer_text_bytes, join_path, max_join_bytes | Inspect a local Apple .ips crash report for process, exception/termination, thread, image and lossless register facts with determi | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 23 | `inspect_kernel_module` | `rea inspect-kernel-module` | path, max_structure_bytes, max_file_bytes, max_entries, max_modinfo_key_bytes, max_modinfo_value_bytes | Inspect an uncompressed local ELF32/64 ET_REL Linux kernel module for ordered .modinfo entries, classic __versions and CONFIG_EXTE | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 24 | `inspect_elf_dependencies` | `rea inspect-elf-dependencies` | path, max_file_bytes, max_needed, max_versions, max_imports, detail | Inspect one explicit local ELF32/ELF64 ET_EXEC or ET_DYN image's load-time dynamic dependencies without executing it, invoking the | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 25 | `inspect_kernel_build_config` | `rea inspect-kernel-build-config` | path, max_file_bytes, max_entries, max_config_bytes, max_payload_bytes, offset, limit, name | Inspect a local Linux kernel image (vmlinux, raw arm64 Image, x86 bzImage/zImage or configs.ko) for the version/builder/compiler b | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 26 | `inspect_byte_entropy` | `rea inspect-byte-entropy` | path, block_size, offset, length, detail | Inspect Shannon byte entropy for one explicit local file offline, without execution, extraction or external tools. | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 27 | `inspect_file_strings` | `rea inspect-file-strings` | path, min_length, encodings, offset, length, detail | List printable strings in one explicit local file offline, in any format, without a provider session, execution or external tools. | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 28 | `inspect_pe_certificates` | `rea inspect-pe-certificates` | path, max_file_bytes, max_entries | Inspect a local PE32/PE32+ certificate directory without executing it or verifying signatures. | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 29 | `inspect_pe_imports` | `rea inspect-pe-imports` | path, max_file_bytes, max_dlls, max_functions, max_text_bytes, detail | Inspect local PE32/PE32+ standard and delay-load imports without execution. | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 30 | `inspect_windows_shortcut` | `rea inspect-windows-shortcut` | path, max_file_bytes, max_id_list_items, max_extra_data_blocks, max_string_bytes | Inspect a local Windows Shell Link (.lnk) without resolving or executing its target, COM, or network access. | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 31 | `inspect_uniffi_library` | `rea inspect-uniffi-library` | max_structure_bytes, max_file_bytes, max_entries, max_text_bytes, path, detail | Recover the interface a Rust library exposes through UniFFI from its PE or ELF exports, without loading or calling it. | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 32 | `inspect_pe_resources` | `rea inspect-pe-resources` | path, max_file_bytes, max_metadata_bytes, max_entries, detail | Inspect a local PE32/PE32+ resource tree without execution: type/name/language identities, empty branches, UTF-16 names, payload R | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 33 | `inspect_native_exports` | `rea inspect-native-exports` | path, max_structure_bytes, max_entries, max_text_bytes, max_file_bytes, detail | Inspect PE/ELF exports without execution or an analysis engine; use inspect_macho for Mach-O. | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 34 | `inspect_binary_layout` | `rea inspect-binary-layout` | path, pwntools_timeout_ms, producer_limits, detail | Inspect static ELF section/segment, symbol, relocation, linkage and mitigation facts with artifact SHA-256 Evidence, without launc | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 35 | `inspect_recorded_crash` | `rea inspect-recorded-crash` | path, include_debugger_context, pwntools_timeout_ms, producer_limits | Inspect a saved Linux ELF64 little-endian amd64/AArch64 core without launching its target or attaching to a live PID. | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 36 | `inspect_esp_nvs` | `rea inspect-esp-nvs` | path, partition_offset, partition_bytes, max_file_bytes, max_decoded_bytes, max_entries, detail | Decode an ESP-IDF v1/v2 Non-Volatile Storage (NVS) flash partition or a 4096-byte aligned slice of a raw ESP flash dump without ex | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 37 | `inspect_firmware_architecture_candidates` | `rea inspect-firmware-architecture-candidates` | path, max_file_bytes, max_scan_bytes | Propose ranked CPU family, word-size, byte-order, and Cortex-M load-base candidates for a local firmware blob or container without | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 38 | `inspect_firmware_vector_table` | `rea inspect-firmware-vector-table` | path, architecture, base_address, vector_table_offset, avr_slot_bytes, max_entries, svd_xml, max_svd_xml_nodes, max_svd_expanded_chars, max_file_bytes, detail | Decode an ARM M-profile, ARM A/R, RISC-V mtvec, Atmel AVR, or Motorola 68000 interrupt/exception vector table from local firmware  | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 39 | `inspect_firmware_mmio` | `rea inspect-firmware-mmio` | path, architecture, base_address, scan_offset, max_scan_bytes, max_window_instructions, mmio_only, svd_xml, max_svd_xml_nodes, max_svd_expanded_chars, max_representation_bytes, max_file_bytes, detail | Find the MMIO peripheral addresses a raw firmware image accesses, by linear disassembly at an explicit base_address without execut | src/native + src/application/binaryDiagnostics (offline binary-format parsers) |
| 40 | `list_cutter_sessions` | `rea list-cutter-sessions` | (union/refined schema) | Find live REA bridge sessions in Cutter and return document identity and bridge-directory security status. | src/cutter (Cutter/Rizin bridge) |
| 41 | `cutter_command` | `rea cutter-command` | session_id, expected_generation, command, json | Run one arbitrary Rizin command in a selected Cutter session; it may persist edits or execute plugin effects. | src/cutter (Cutter/Rizin bridge) |
| 42 | `inspect_with_objdump` | `rea inspect-with-objdump` | (union/refined schema) | Inspect a local artifact with caller-selected objdump and GNU-style arguments; the executable implementation/version is unverified | src/objdump, src/rizin (host objdump/Rizin) |
| 43 | `execute_rizin_command` | `rea execute-rizin-command` | path, command, asm_arch, asm_bits, asm_cpu, base_address, command_timeout_ms, max_output_bytes | Run one caller-selected Rizin command on a local artifact. | src/objdump, src/rizin (host objdump/Rizin) |
| 44 | `start_gdb_session` | MCP-only | executable, inferior_tty | Start a persistent caller-supplied GDB session and return its session ID. | src/gdb (Linux, host gdb) |
| 45 | `gdb_console` | MCP-only | session_id, command, detail | Run one unrestricted command in a persistent GDB session; commands can run shell, change target state, access files and network. | src/gdb (Linux, host gdb) |
| 46 | `gdb_session_status` | MCP-only | session_id | Return the observed lifecycle state and bounded recent MI records and process diagnostics for one persistent REA GDB session; clos | src/gdb (Linux, host gdb) |
| 47 | `close_gdb_session` | MCP-only | session_id | Close the owned GDB process after verifying the inferior state. | src/gdb (Linux, host gdb) |
| 48 | `start_rizin_debug_session` | MCP-only | path, inferior_tty, backend | Start a persistent Rizin debugger for one selected target/backend. | src/rizin (host rizin) |
| 49 | `rizin_debug_command` | MCP-only | session_id, command | Run one unrestricted command in a persistent Rizin debugger; it can access target state, plugins, shell, files and network. | src/rizin (host rizin) |
| 50 | `rizin_debug_session_status` | MCP-only | session_id | Return observed lifecycle state and bounded recent NUL-framed output and process diagnostics for one Rizin debugger session; close | src/rizin (host rizin) |
| 51 | `close_rizin_debug_session` | MCP-only | session_id | Close the REA-owned Rizin debugger after verifying no inferior remains, detaching one with a verified caller-selected TTY output s | src/rizin (host rizin) |

### Family `artifact` (36 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `inspect_artifact` | `rea inspect-artifact` | integrity_policy, artifact_limits, path, detail | Inventory an archive, app package, directory, firmware container or supported packaged executable without running it: the path giv | src/artifacts (archive/app-package inventory, extraction) |
| 2 | `extract_artifact` | `rea extract-artifact` | artifact_limits, integrity_policy, output_root, occurrence_ids, jar_class, detail | Write all or selected regular files from the active supported archive to an absent absolute output_root, or a fresh temporary dire | src/artifacts (archive/app-package inventory, extraction) |
| 3 | `inspect_jvm_members` | `rea inspect-jvm-members` | table, owner, name, descriptor, include_bytecode, offset, limit | Read fields, methods, direct interfaces, class constants or member references from the active JVM class without loading it. | src/artifacts (archive/app-package inventory, extraction) |
| 4 | `decode_interface_builder` | `rea decode-interface-builder` | max_documents, max_objects, max_connections, detail | Decode compiled storyboard and nib archives inside the active Apple app bundle, including keyed property lists and NIBArchive obje | src/artifacts (archive/app-package inventory, extraction) |
| 5 | `inspect_keyed_archive` | `rea inspect-keyed-archive` | path, root, offset, limit | Inspect one Foundation keyed archive plist in the active standalone file or app bundle, written by NSKeyedArchiver or a subclass a | src/artifacts (archive/app-package inventory, extraction) |
| 6 | `inspect_asset_catalog` | `rea inspect-asset-catalog` | offset, limit, producer_limits | Inspect compiled Assets.car metadata in an active Apple app bundle. | src/artifacts (archive/app-package inventory, extraction) |
| 7 | `trace_dylib_resolution` | `rea trace-dylib-resolution` | roots, architecture | Trace how dyld would resolve each Mach-O dylib load for the active Mach-O, or for every executable in the active .app bundle (the  | src/artifacts (archive/app-package inventory, extraction) |
| 8 | `audit_release_exposure` | `rea audit-release-exposure` | path, max_file_bytes | Report what static analysis of a shipped application artifact recovers. | application/releaseExposure |
| 9 | `inspect_desktop_application` | `rea inspect-desktop-application` | path, max_entries, max_probe_bytes, detail | Identify runtime candidates and next probes in a local desktop app directory from bounded listings, headers and metadata. | src/desktop + artifacts/DesktopApplicationService |
| 10 | `inspect_evm_interface` | `rea inspect-evm-interface` | path, encoding, producer_limits, timeout_ms, detail | Infer interface candidates from explicit local flat EVM bytecode using the bundled EVMole WASM engine. | src/evm |
| 11 | `verify_solidity_metadata` | `rea verify-solidity-metadata` | path, encoding, metadata_path, max_file_bytes, max_metadata_bytes | Check whether a caller-selected local metadata JSON file is the one committed to by the CBOR trailer of local EVM bytecode (raw or | src/evm (solidityMetadata) |
| 12 | `inspect_go_binary` | `rea inspect-go-binary` | path, architecture, include_string_literals, max_input_bytes, max_report_bytes, max_build_info_bytes, max_header_search_bytes, max_string_literals, max_string_literal_bytes, max_string_bytes, max_string_header_scan_bytes, max_string_candidates, max_structure_bytes, detail | Read embedded Go compiler, module, dependency/replacement and build-setting metadata from a local ELF, PE or selected Mach-O slice | src/go |
| 13 | `inspect_il2cpp_metadata` | `rea inspect-il2cpp-metadata` | path, detail, binary_path, binary_architecture, generic_instances, max_file_bytes, max_output_bytes, max_binary_bytes, max_structure_bytes, max_native_index_bytes, max_native_type_text_bytes, max_native_candidates, max_module_array_candidates | Inspect Unity IL2CPP metadata versions 24/27/29/31/39, optionally linking a selected 64-bit little-endian Mach-O/PE/ELF binary wit | src/il2cpp |
| 14 | `inspect_model_artifact` | `rea inspect-model-artifact` | path, hash, max_pickle_opcodes, max_pickle_memo_entries, detail, view | Inspect GGUF v2/v3, safetensors, PyTorch checkpoint (ZIP or legacy torch.save) or protocol 2-5 pickle declarations without loading | src/model |
| 15 | `inspect_gpu_code_objects` | `rea inspect-gpu-code-objects` | path, analysis, expected_sha256, object_ids, targets, max_object_bytes, max_work_bytes, max_report_bytes, max_metadata_bytes, max_structure_bytes, max_parser_entries, max_parser_visits, max_token_bytes, detail, view | Inspect CUDA/HIP code objects in local ELF/PE, fatbins, CUBIN, PTX or Clang HIP bundles without GPU tools or target execution. | src/gpu |
| 16 | `inspect_rust_binary` | `rea inspect-rust-binary` | path, architecture, producer_limits, max_structure_bytes, max_wasm_sections, max_rustc_hashes, max_compressed_dependency_bytes, max_inflated_dependency_bytes, max_dependency_inflate_ratio, detail, view | Read the embedded cargo-auditable crate dependencies of a local ELF, PE, selected Mach-O slice or WebAssembly core module without  | src/rust |
| 17 | `inspect_labview_artifact` | `rea inspect-labview-artifact` | path, detail | Inspect the RSRC container of a local LabVIEW artifact: a .vi/.ctl/.llb file, or a LabVIEW-built PE whose VI tree is stored in a r | src/labview |
| 18 | `inspect_python_pyc` | `rea inspect-python-pyc` | (union/refined schema) | Inspect local CPython 3.7–3.15 .pyc headers and nested code objects without executing bytecode, invoking Python or recovering sour | src/python |
| 19 | `inspect_deb_package` | `rea inspect-deb-package` | path, max_file_bytes, max_ar_members, max_control_entries, max_data_entries, max_control_bytes, max_data_bytes, detail | Inspect a local Debian .deb without installing it, running maintainer scripts, or contacting a mirror. | src/deb |
| 20 | `inspect_nuget_nupkg` | `rea inspect-nuget-nupkg` | path, max_file_bytes, max_entries, max_nuspec_bytes, detail | Inspect a local NuGet .nupkg ZIP without restoring, executing, or contacting a feed. | src/nuget |
| 21 | `inspect_python_wheel` | `rea inspect-python-wheel` | path, max_file_bytes, max_entries, max_metadata_bytes, max_verified_bytes, detail | Inspect a local Python wheel (.whl) without installing, importing, executing, resolving dependencies, or contacting an index. | src/python |
| 22 | `inspect_vsix_package` | `rea inspect-vsix-package` | path, max_file_bytes, max_entries, max_manifest_bytes, max_member_bytes, detail | Inspect a local VS Code .vsix ZIP without installing, executing, or contacting a marketplace. | src/vsix |
| 23 | `inspect_baml` | `rea inspect-baml` | max_file_bytes, max_records, max_elements, max_text_bytes, path, detail | Inspect a local WPF BAML document (compiled XAML, such as a .baml member extracted from <Assembly>.g.resources) without loading WP | src/dotnet (baml) |
| 24 | `inspect_oci_image_layout` | `rea inspect-oci-image-layout` | path, include_env_values, max_json_bytes, max_blob_bytes, max_entries, max_descriptors, max_config_bytes, max_descriptor_bytes, max_index_depth, detail | Inspect a local OCI image-layout directory (oci-layout, index.json, blobs/) without unpacking a tar, decompressing layers, executi | src/oci |
| 25 | `inspect_yara_matches` | `rea inspect-yara-matches` | path, rule_paths, fast_scan, max_matches, max_output_bytes, command_timeout_ms, max_file_bytes | Scan one local file with caller-supplied YARA rule files using the installed YARA command: REA_YARA_COMMAND, else yara on PATH, el | src/yara (needs host yara) |
| 26 | `inspect_erlang_beam` | `rea inspect-erlang-beam` | (union/refined schema) | Inspect an Erlang BEAM IFF file without executing bytecode or requiring Erlang. | src/erlang |
| 27 | `inspect_v8_code_cache` | `rea inspect-v8-code-cache` | path, max_file_bytes, max_strings, min_string_bytes | Inspect a local bytenode .jsc or compatible V8 code-cache container as static bytes, without V8, bytenode, child processes or deco | src/v8 |
| 28 | `inspect_maven_gradle_metadata` | `rea inspect-maven-gradle-metadata` | path, max_file_bytes, report_limits | Inspect a local Maven pom.xml or Gradle .module metadata file as static bytes, without running Maven or Gradle, resolving a depend | src/java |
| 29 | `inspect_wasm_artifact` | `rea inspect-wasm-artifact` | path, glue_paths, candidate_paths, max_artifact_paths, max_interface_bytes, max_input_bytes, max_tool_bytes, max_output_bytes, command_timeout_ms, detail | Validate and inspect local WASM with caller-supplied WABT >=1.0.42 <1.1.0 (verified with 1.0.42), without executing it or fetching | src/wasm (needs host WABT) |
| 30 | `compare_wasm_interfaces` | `rea compare-wasm-interfaces` | left, right, max_interface_bytes, scope | Compare typed core WASM import/export names, kinds and exact signatures from two authenticated inspect_wasm_artifact Evidence reco | src/wasm (needs host WABT) |
| 31 | `inspect_apk_signature` | `rea inspect-apk-signature` | path, detail, view | Inspect declared APK v1/v2/v3/v3.1 signers, certificate fingerprints, digests, SDK ranges, rotation lineage and source stamp witho | src/apkSignature |
| 32 | `inspect_sqlite_database` | `rea inspect-sqlite-database` | table, columns, schema_scope, row_limit, row_offset, path, worker_timeout_ms, producer_limits, detail | Inspect a local SQLite snapshot and sibling WAL without modifying them. | src/sqlite |
| 33 | `inspect_packet_fields` | `rea inspect-packet-fields` | producer_limits, kind, protocol, query, offset, limit | Find protocols or field definitions registered in installed TShark 4.x or 5.x. | src/captures (needs host TShark) |
| 34 | `inspect_packet_capture` | `rea inspect-packet-capture` | producer_limits, path, fields, display_filter, decode_as, packet_limit, two_pass, match_offset, match_limit | Extract caller-selected TShark fields from a saved packet capture, with display filters, decode-as rules and pass mode preserved. | src/captures (needs host TShark) |
| 35 | `inspect_signal_decoders` | `rea inspect-signal-decoders` | producer_limits, decoder, query, offset, limit | List installed sigrok decoder IDs/names, or supply an exact decoder ID to inspect its channel/option help. | src/signals (needs host sigrok) |
| 36 | `decode_signal_recording` | `rea decode-signal-recording` | producer_limits, path, decoders, input_format, annotations, line_offset, line_limit | Decode a saved logic/signal recording with an explicitly selected sigrok decoder stack, channels and options. | src/signals (needs host sigrok) |

### Family `managed` (9 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `inspect_managed_artifact` | `rea inspect-managed-artifact` | max_snapshot_bytes, max_metadata_representation_bytes, path, detail | Inspect PE/CLI identity, classification and metadata inventories from an explicit path, or the open target when it is a managed PE | src/dotnet (PE/CLI metadata reader) |
| 2 | `inspect_managed_members` | `rea inspect-managed-members` | max_snapshot_bytes, max_metadata_representation_bytes, path, detail, type_names | Inspect PE/CLI types, members, signatures, CIL hashes/instruction tuples, exception regions, static calls, field accesses and load | src/dotnet (PE/CLI metadata reader) |
| 3 | `inspect_managed_native_boundaries` | `rea inspect-managed-native-boundaries` | max_snapshot_bytes, max_metadata_representation_bytes, path | Inspect PE/CLI ModuleRef, ImplMap/PInvoke declarations, CLI native-header indicators, and non-IL method implementation flags witho | src/dotnet (PE/CLI metadata reader) |
| 4 | `recover_protobuf_descriptors` | `rea recover-protobuf-descriptors` | path, max_snapshot_bytes, max_metadata_representation_bytes, max_descriptor_bytes, max_descriptor_depth, detail | Recover the protobuf FileDescriptorProtos a managed assembly embeds, without loading or running it. | src/dotnet |
| 5 | `inventory_managed_features` | `rea inventory-managed-features` | path, max_snapshot_bytes, max_metadata_representation_bytes, max_entries, max_text_bytes, detail | List a managed assembly's feature surface from its metadata and CIL, without loading or running it: the enums it defines with thei | src/dotnet |
| 6 | `compare_managed_members` | `rea compare-managed-members` | left, right | Compare two authenticated inspect_managed_members Evidence records, inline or retained, using unique exact type/name/signature/CIL | src/dotnet + application/managed |
| 7 | `verify_managed_native_boundaries` | `rea verify-managed-native-boundaries` | managed_boundaries, native_observations | Verify managed P/Invoke/native-boundary declarations against authenticated native export or function Evidence, with inline or exac | src/dotnet + application/managed |
| 8 | `import_managed_reconstruction` | `rea import-managed-reconstruction` | decompiler, methods, notes, static_members | Import decompiler-produced managed reconstruction against authenticated inspect_managed_members Evidence supplied inline or by exa | src/dotnet + application/managed |
| 9 | `project_managed_application_graph` | `rea project-managed-application-graph` | (union/refined schema) | Project authenticated managed artifact, member, and native-boundary Evidence, supplied inline or by exact retained reference, into | src/dotnet + application/managed |

### Family `firmware` (2 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `inspect_firmware_regions` | `rea inspect-firmware-regions` | path, analysis_timeout_ms | Inspect signature candidates in a local firmware file with Binwalk 3.1.x (verified with 3.1.0). | src/firmware |
| 2 | `extract_firmware` | `rea extract-firmware` | path, analysis_timeout_ms, output_directory, range, max_depth, max_output_bytes, max_output_files, publication_timeout_ms | Extract selected local firmware bytes with Unblob 26.6.x (verified with 26.6.4) into an absent output directory. | src/firmware |

### Family `uefi` (3 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `inspect_uefi_firmware` | `rea inspect-uefi-firmware` | path, max_depth, max_volumes, max_files, detail, view | Map PI firmware volumes, FFS files, section chains, AMD PSP directory candidates and uncovered ranges in a local flash image. | src/uefi |
| 2 | `extract_uefi_firmware` | `rea extract-uefi-firmware` | path, output_directory, target, max_depth, max_volumes, max_files, max_output_bytes, max_output_files, include_compressed, detail, view | Extract FFS bodies and section payloads from a local UEFI image into an absent directory. | src/uefi |
| 3 | `inspect_uefi_nvram` | `rea inspect-uefi-nvram` | path, max_stores, max_depth | Map AMI NVAR chains and TianoCore EDK2 / OVMF VARIABLE_STORE_HEADER regions inside a local flash image. | src/uefi |

### Family `android` (6 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `inspect_android_jni_bindings` | `rea inspect-android-jni-bindings` | class_name, method_names, descriptors, abis, library_paths, path, detail, view | Link an APK's DEX native declarations to Java_* exports and static JNINativeMethod candidates by ABI and exact library occurrence, | src/android (JADX / APK) |
| 2 | `inspect_android_package` | `rea inspect-android-package` | path, detail, view | Inspect APK package/SDK/permission declarations, decoded manifest, static components and class/resource counts without executing i | src/android (JADX / APK) |
| 3 | `search_android_classes` | `rea search-android-classes` | path, query, limit, offset | Search top-level decompiler class-name rows in an explicit local APK by case-sensitive substring. | src/android (JADX / APK) |
| 4 | `inspect_android_class` | `rea inspect-android-class` | path, class_name, mapping_path, detail, view | Inspect one exact Android class's methods, fields, inner classes, DEX prototypes and encoded static final values without generatin | src/android (JADX / APK) |
| 5 | `inspect_android_method` | `rea inspect-android-method` | path, class_name, mapping_path, method_name, overload_index, detail | Decompile one Android method, with explicit overload_index when names collide and smali fallback when needed. | src/android (JADX / APK) |
| 6 | `trace_android_references` | `rea trace-android-references` | path, class_name, method_name, overload_index, detail, view | Trace incoming static using nodes to an exact Android class or selected method overload. | src/android (JADX / APK) |

### Family `apktool` (2 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `inspect_apktool_client` | `rea inspect-apktool-client` | (union/refined schema) | Inspect the caller-selected apktool launcher: resolved command, selection source, and version. | src/apktool (needs host apktool) |
| 2 | `decode_android_resources` | `rea decode-android-resources` | path, include_strings, include_resource_ids, max_resource_id_table_bytes, string_offset, string_limit, max_total_strings, max_string_table_bytes, max_total_string_table_bytes, string_tables_only, locale, locales, decode_timeout_ms, producer_limits, detail, view | Decode APK resources with apktool d --no-src: readable manifest, version/SDK facts, string resources/locales and decoded file coun | src/apktool (needs host apktool) |

### Family `jvm` (2 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `inspect_jvm_decompiler` | `rea inspect-jvm-decompiler` | (union/refined schema) | Inspect the local Vineflower command, selection source, and version without decompiling an artifact. | src/jvm |
| 2 | `decompile_jvm_artifact` | `rea decompile-jvm-artifact` | path, output_directory, classpath, class_prefix, detail | Recover Java source from one local .class, .jar, or .zip with Vineflower without executing the target. | src/jvm |

### Family `jeb` (4 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `inspect_jeb_client` | `rea inspect-jeb-client` | (union/refined schema) | Inspect the running JEB client serving MCP: engine version, GUI or headless mode, and startup time. | src/jeb (JEB MCP endpoint) |
| 2 | `open_jeb_project` | `rea open-jeb-project` | path | Open or create a JEB project from an artifact file or existing .jdb2 database on the engine host. | src/jeb (JEB MCP endpoint) |
| 3 | `list_jeb_units` | `rea list-jeb-units` | filter, parent_unit_path, index, count | List project units by stable unit path and type, with optional wildcard filter, parent restriction, and pagination. | src/jeb (JEB MCP endpoint) |
| 4 | `decompile_jeb_item` | `rea decompile-jeb-item` | unit_path, item_address, item_kind | Decompile one type or method to engine pseudo-code using its decompiler (Dalvik, Java, or native). | src/jeb (JEB MCP endpoint) |

### Family `adb` (24 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `inspect_adb_client` | `rea inspect-adb-client` | (union/refined schema) | Inspect the caller-selected adb client: resolved binary, version, and install path. | src/adb (needs host adb + device) |
| 2 | `list_adb_devices` | `rea list-adb-devices` | (union/refined schema) | List attached devices exactly as `adb devices -l` reports them: serial, state, transport, model metadata, and an inferred emulator | src/adb (needs host adb + device) |
| 3 | `inspect_adb_device` | `rea inspect-adb-device` | serial | Inspect one device's build identity through a fixed `getprop` whitelist: Android and SDK versions, security patch, fingerprint, pr | src/adb (needs host adb + device) |
| 4 | `list_adb_packages` | `rea list-adb-packages` | serial, scope, limit, offset | List installed packages on one device with each base APK's device path, optionally scoped to third-party or system packages. | src/adb (needs host adb + device) |
| 5 | `pull_adb_package` | `rea pull-adb-package` | serial, package, output_directory | Pull one installed package's complete APK set (base plus every split, as `pm path` reports) from the device into a caller-selected | src/adb (needs host adb + device) |
| 6 | `read_adb_logcat` | `rea read-adb-logcat` | serial, count, buffer, pid | Read a bounded dump of the device log (`logcat -d -t`) for one buffer, optionally restricted to a process id. | src/adb (needs host adb + device) |
| 7 | `inspect_adb_package` | `rea inspect-adb-package` | serial, package | Inspect installed-package versions, install times, installer, user id, flags, and requested-permission count through read-only `du | src/adb (needs host adb + device) |
| 8 | `pull_adb_file` | `rea pull-adb-file` | serial, device_path, output_directory | Pull one absolute device path (a database, shared-preferences XML, or any readable file) into a caller-selected output directory,  | src/adb (needs host adb + device) |
| 9 | `push_adb_file` | `rea push-adb-file` | serial, local_path, device_path, overwrite | Push one local file to an absolute device path. | src/adb (needs host adb + device) |
| 10 | `capture_adb_screen` | `rea capture-adb-screen` | serial, output_directory | Capture one frame of the device screen as a PNG (`screencap -p` through exec-out, no device-side file) into a caller-selected outp | src/adb (needs host adb + device) |
| 11 | `list_adb_processes` | `rea list-adb-processes` | serial, limit, offset | List running processes exactly as `ps -A` reports them: user, pid, ppid, rss, state, and name. | src/adb (needs host adb + device) |
| 12 | `list_adb_directory` | `rea list-adb-directory` | serial, device_path, limit, offset | List the immediate children of one absolute device directory, including hidden entries: names, kinds, permissions, owner, group, s | src/adb (needs host adb + device) |
| 13 | `list_adb_features` | `rea list-adb-features` | serial, limit, offset | List the device's declared hardware and software features (`pm list features`) for device fingerprinting. | src/adb (needs host adb + device) |
| 14 | `list_adb_services` | `rea list-adb-services` | serial, limit, offset | List the device's binder services with their interfaces (`service list`). | src/adb (needs host adb + device) |
| 15 | `inspect_adb_display` | `rea inspect-adb-display` | serial | Read physical and override size/density from `wm size` and `wm density`. | src/adb (needs host adb + device) |
| 16 | `inspect_adb_window` | `rea inspect-adb-window` | serial | Report the window manager's focus declarations with display context, original lines and explicit summary status. | src/adb (needs host adb + device) |
| 17 | `read_adb_setting` | `rea read-adb-setting` | serial, namespace, key | Read one settings value (`settings get`) from the system, secure, or global namespace. | src/adb (needs host adb + device) |
| 18 | `collect_adb_bugreport` | `rea collect-adb-bugreport` | serial, output_directory | Collect one device-generated bugreport archive (`adb bugreport`) into a caller-selected output directory, digesting the zip. | src/adb (needs host adb + device) |
| 19 | `resolve_adb_packages` | `rea resolve-adb-packages` | serial, query | Find installed packages by case-insensitive package-name substring and return each base APK device path. | src/adb (needs host adb + device) |
| 20 | `install_adb_package` | `rea install-adb-package` | serial, apk_path, replace | Install one local APK on the device (`adb install [-r]`), recording the APK's host digest and byte size. | src/adb (needs host adb + device) |
| 21 | `uninstall_adb_package` | `rea uninstall-adb-package` | serial, package | Request package removal for user 0 (`adb shell pm uninstall --user 0`) without data retention. | src/adb (needs host adb + device) |
| 22 | `start_adb_app` | `rea start-adb-app` | serial, package | Start one installed app's resolved launcher activity with `am start -W -n`. | src/adb (needs host adb + device) |
| 23 | `start_adb_activity` | `rea start-adb-activity` | serial, action, data_uri, component, extras | Start an intent with `am start -W`: one action, optional data URI, optional explicit component, and up to 16 typed extras (string, | src/adb (needs host adb + device) |
| 24 | `stop_adb_app` | `rea stop-adb-app` | serial, package | Force-stop every process of one package (`am force-stop`), ending a dynamic-analysis run. | src/adb (needs host adb + device) |

### Family `pcap` (2 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `inspect_pcap_client` | `rea inspect-pcap-client` | (union/refined schema) | Inspect the caller-selected tshark and capinfos binaries: selected commands, selection sources, and versions. | src/pcap (TShark) |
| 2 | `inspect_pcap_capture` | `rea inspect-pcap-capture` | path, producer_limits, detail | Summarize a saved pcap/pcapng snapshot: exact packet count, SHA-256, IP endpoints, DNS questions/addresses, TLS SNI, protocols and | src/pcap (TShark) |

### Family `flutter` (2 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `identify_flutter_build` | `rea identify-flutter-build` | path, apk_limits | Identify a Flutter app's build facts by pure parsing: observed Dart snapshot hashes from lib/<abi>/libapp.so, per-ABI library dige | src/flutter |
| 2 | `inspect_dart_aot` | `rea inspect-dart-aot` | pool_policy, path, apk_limits, abi, detail | Inspect one APK ABI's Dart AOT snapshot without executing it. | src/flutter |

### Family `frida` (9 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `list_frida_devices` | `rea list-frida-devices` | remote | List Frida devices currently available to this host, optionally connecting to the caller-selected remote Frida endpoint. | src/frida (frida bindings) |
| 2 | `list_frida_processes` | `rea list-frida-processes` | device_id, remote, limit, offset | List processes observed on a selected Frida device or caller-supplied remote endpoint. | src/frida (frida bindings) |
| 3 | `start_frida_session` | MCP-only | mode, capture_limits, device_id, remote, pid, program, argv | Attach Frida to one selected process or spawn one selected target. | src/frida (frida bindings) |
| 4 | `load_frida_script` | MCP-only | session_id, source_kind, source, path | Load caller-supplied JavaScript into a Frida session. | src/frida (frida bindings) |
| 5 | `resume_frida_session` | MCP-only | session_id | Resume the process created by a paused Frida spawn session. | src/frida (frida bindings) |
| 6 | `unload_frida_script` | MCP-only | session_id, script_id | Unload one caller-selected Frida script from a live session. | src/frida (frida bindings) |
| 7 | `frida_session_status` | MCP-only | session_id, detail | Read observed Frida session state on each call. | src/frida (frida bindings) |
| 8 | `close_frida_session` | MCP-only | session_id | Unload session scripts and attempt to detach REA's Frida session. | src/frida (frida bindings) |
| 9 | `instrument_with_frida` | `rea instrument-with-frida` | mode, capture_limits, device_id, remote, pid, program, argv, source_kind, source, path, duration_ms | Run caller-authored Frida JavaScript against a selected process for one observation window, then detach. | src/frida (frida bindings) |

### Family `browser` (12 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `list_browser_targets` | `rea list-browser-targets` | cdp_endpoint, allowed_origins, discovery_timeout_ms, allowed_file_paths | List pages exposed by one loopback Chrome DevTools Protocol endpoint, optionally filtered by exact origin. | src/browser (CDP/Playwright; CLI-facing contract variant) |
| 2 | `inspect_web_page` | `rea inspect-web-page` | cdp_endpoint, allowed_origins, discovery_timeout_ms, target_id, command_timeout_ms, observation_ms, include_accessibility_text, include_console_text, include_json_body_shapes, include_websocket_shapes, include_storage_keys, include_storage_fingerprints, include_script_sources, detail | Passively inspect one selected page target through CDP without evaluating JavaScript, navigating, clicking, closing, or mutating t | src/browser (CDP/Playwright; CLI-facing contract variant) |
| 3 | `analyze_web_bundle` | `rea analyze-web-bundle` | (union/refined schema) | Recover a static chunk graph, route/endpoint candidates, vendor fingerprints and page-declared WebMCP metadata from JavaScript on  | src/browser (CDP/Playwright; CLI-facing contract variant) |
| 4 | `observe_web_session` | `rea observe-web-session` | cdp_endpoint, allowed_origins, discovery_timeout_ms, target_id, observation_ms, command_timeout_ms, timeline_retained_bytes | Arm a CDP observation window of the requested duration while the user operates the page. | src/browser (CDP/Playwright; CLI-facing contract variant) |
| 5 | `discover_webmcp_tools` | `rea discover-webmcp-tools` | cdp_endpoint, allowed_origins, discovery_timeout_ms, target_id, observation_ms, command_timeout_ms | Passively inventory every page-registered WebMCP tool and its complete structural input-schema summary using the experimental CDP  | src/browser (CDP/Playwright; CLI-facing contract variant) |
| 6 | `compare_web_captures` | `rea compare-web-captures` | (union/refined schema) | Compare two passive page inspections or two recorded browser scenarios. | src/browser (CDP/Playwright; CLI-facing contract variant) |
| 7 | `capture_web_screenshot` | `rea capture-web-screenshot` | cdp_endpoint, allowed_origins, allowed_file_paths, discovery_timeout_ms, target_id, command_timeout_ms | Capture the current visible viewport of one configured page as an inline, content-addressed PNG artifact. | src/browser (CDP/Playwright; CLI-facing contract variant) |
| 8 | `compare_web_screenshots` | `rea compare-web-screenshots` | before, after, channel_threshold, region_cell_pixels, max_regions, include_diff_image, max_region_pixel_visits, regions | Compare two self-verifying PNG screenshot artifacts with local pixel metrics, changed-pixel bounds, and optional rectangular regio | src/browser (CDP/Playwright; CLI-facing contract variant) |
| 9 | `capture_browser_scenario` | `rea capture-browser-scenario` | browser, start_url, environment, actions, storage, secrets, retain_literal_credentials, capture, command_timeout_ms, detail | Drive a browser scenario when passive observation cannot exercise the app. | src/browser (Playwright scenario capture) |
| 10 | `observe_web_execution` | `rea observe-web-execution` | cdp_endpoint, allowed_origins, target_id, command_timeout_ms, observation_ms, detail | Instrument one selected CDP page for a finite, externally driven precise coverage window. | src/browser |
| 11 | `inspect_web_event_listeners` | `rea inspect-web-event-listeners` | cdp_endpoint, allowed_origins, target_id, command_timeout_ms, selector | Inspect listeners registered directly on the first main-document CSS match in one selected CDP page. | src/browser |
| 12 | `inspect_web_network_capture` | `rea inspect-web-network-capture` | capture_path, format, record_ordinals, max_input_bytes, max_reply_bytes, max_nesting_depth, protobuf, sensitive_values, capture_timeout_ms, detail | Inspect a saved local HAR 1.2, mitmproxy, Fiddler SAZ or supported aioquic qlog capture without contacting recorded URLs. | src/browser (HAR) |

### Family `electron` (6 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `list_electron_targets` | `rea list-electron-targets` | cdp_endpoint | List every Electron file:// page target from a selected loopback CDP endpoint. | src/electron + src/browser |
| 2 | `inspect_electron_page` | `rea inspect-electron-page` | cdp_endpoint, target_id, observation_ms, command_timeout_ms, include_script_sources | Passively inspect one Electron file page by supplying its loopback CDP endpoint and target ID. | src/electron + src/browser |
| 3 | `analyze_javascript_application` | `rea analyze-javascript-application` | (union/refined schema) | Build a static application graph from a local ASAR or extracted JavaScript app without executing it. | src/electron + src/browser |
| 4 | `reconcile_javascript_runtime` | `rea reconcile-javascript-runtime` | static_layers, runtime_observations | Reconcile verified static JavaScript application graphs with existing passive web/Electron CDP, passive V8 Inspector, or provider- | src/electron + src/browser |
| 5 | `capture_electron_scenario` | `rea capture-electron-scenario` | executable_path, application_path, application_root, args, actions | Launch and exercise an owned Electron app when passive CDP/Inspector observation cannot answer the question. | src/electron + src/browser |
| 6 | `inspect_electron_fuses` | `rea inspect-electron-fuses` | path | Inspect packaged Electron fuse bytes in one local macOS app bundle, Electron Framework binary, Windows PE executable, or Linux ELF | src/electron + src/browser |

### Family `javascript-runtime` (2 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `list_javascript_runtime_targets` | `rea list-javascript-runtime-targets` | inspector_endpoint | List every eligible Node/Electron V8 Inspector target from an explicit literal-loopback endpoint. | src/inspector + src/javascript |
| 2 | `observe_javascript_runtime` | `rea observe-javascript-runtime` | inspector_endpoint, target_id, runtime_kind, observation_ms | Passively observe loaded-script and execution-context metadata on one loopback Node/Electron V8 Inspector target, selected by insp | src/inspector + src/javascript |

### Family `application` (37 tools)

| # | MCP tool | CLI cmd | Inputs (top-level keys) | Purpose (first sentence, truncated) | Backing |
|---|---|---|---|---|---|
| 1 | `inspect_analysis_settings` | MCP-only | settings, operation, provider | Inspect REA's editable runtime admission sizes, deadlines and worker heaps, their bounds, launch values and application points. | application/AnalysisSettings (runtime limits store) |
| 2 | `update_analysis_settings` | MCP-only | changes, expected_revision | Atomically set or reset editable runtime defaults for new work. | application/AnalysisSettings (runtime limits store) |
| 3 | `inspect_analysis_view` | `rea inspect-analysis-view` | source, view, retain_page | Read summaries, selected facts, or pages from completed Evidence without rerunning analysis. | application/analysisView (retained Evidence pager) |
| 4 | `inspect_api_contract` | `rea inspect-api-contract` | (union/refined schema) | Inspect declared APIs in local OpenAPI JSON or OpenAPI YAML (format defaults to "openapi-json"; YAML callers must pass format:"ope | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 5 | `inspect_cargo_manifest` | MCP-only | path, format, max_file_bytes | Inventory declared packages, dependencies, targets and features in one local Cargo.toml offline. | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 6 | `inspect_evtx_archive` | `rea inspect-evtx-archive` | (union/refined schema) | Inventory the records of one local Windows Event Log (.evtx) file offline. | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 7 | `inspect_ntfs_journal` | `rea inspect-ntfs-journal` | mft_path, journal_path, max_file_bytes, start_file_offset, max_rows, mft_record_limit, mft_record_start | Inspect USN V2/V3/V4 records from a local acquired NTFS journal with a caller-paired MFT from the same volume. | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 8 | `inspect_playwright_trace` | `rea inspect-playwright-trace` | path, detail, trace_limits, view | Inspect a local Playwright v10 trace ZIP offline, without browser replay or requests to recorded URLs. | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 9 | `search_guidance` | MCP-only | query, limit, cursor | Find installed REA workflow guidance by query words. | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 10 | `guided_workflows` | `rea guided-workflows` | (union/refined schema) | List or render REA's existing guided workflows. | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 11 | `read_guidance_section` | MCP-only | locator | Retrieve a section selected by search_guidance from the installed REA guidance bundle. | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 12 | `trace_application_feature` | `rea trace-application-feature` | native_observations, seed, semantic_page, direction, application, view | Trace a typed literal seed through every reachable part of an authenticated JavaScript Application Graph supplied as inline Eviden | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 13 | `trace_javascript_semantics` | `rea trace-javascript-semantics` | application, query | Trace static JavaScript data-flow, direct call/return, and closure relations from inline application Evidence or an exact same-ses | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 14 | `compare_application_versions` | `rea compare-application-versions` | left_native_observations, right_native_observations, left, right | Compare two authenticated JavaScript Application Graph versions, supplied inline or by exact retained reference. | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 15 | `compare_static_and_observed_endpoints` | `rea compare-static-and-observed-endpoints` | application, capture, origin, view, detail | Compare static JavaScript endpoints with requests recorded in HAR Evidence, supplied inline or retained; acquires no files, target | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 16 | `compare_source_to_bundle` | `rea compare-source-to-bundle` | reference, application, view | Map committed historical source to an authenticated JavaScript Application Graph. | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 17 | `compare_javascript_export_shapes` | `rea compare-javascript-export-shapes` | left_module_path, left_export_name, right_module_path, right_export_name, left, right | Compare static return-property shapes for one exact module/export on each authenticated JavaScript Application Graph, inline or re | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 18 | `build_reconstruction_obligation_ledger` | `rea build-reconstruction-obligation-ledger` | evidence_bundle, reviewed_obligations, manifest | Build a deterministic reconstruction-obligation ledger from an authenticated Evidence bundle, reviewed obligations and an explicit | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 19 | `evaluate_reconstruction_coverage` | `rea evaluate-reconstruction-coverage` | coverage, boundary_id | Check evidence-backed reconstruction coverage for one named boundary. | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 20 | `project_android_application_graph` | `rea project-android-application-graph` | inventory_evidence | Build a static Android application inventory from the authenticated nested inventory Evidence returned by inspect_artifact for an  | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 21 | `project_apple_application_graph` | `rea project-apple-application-graph` | inventory_evidence | Build a static Apple application inventory from the authenticated nested inventory Evidence returned by inspect_artifact for an IP | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 22 | `project_harmony_application_graph` | `rea project-harmony-application-graph` | inventory_evidence | Build a static HarmonyOS inventory from the authenticated nested inventory Evidence returned by inspect_artifact for a HAP, HSP or | application/* workflows over retained Evidence (offline) + application/apiContract etc. |
| 23 | `trace_web_source_location` | `rea trace-web-source-location` | (union/refined schema) | Map one generated position in an exported script through a caller-paired local source map, verifying manifest/script/map byte iden | application/WebSourceLocation + src/browser/assets |
| 24 | `trace_web_module_imports` | `rea trace-web-module-imports` | manifest_path, script_index, importer_url, import_map | Resolve native ES imports/re-exports from one script in a local export_web_scripts manifest. | application/WebSourceLocation + src/browser/assets |
| 25 | `export_web_scripts` | `rea export-web-scripts` | capture_path, capture, output_directory | Export JavaScript bytes already retained in one inspect_web_page or capture_browser_scenario capture: a local JSON file at capture | application/WebSourceLocation + src/browser/assets |
| 26 | `export_environment_bundle` | MCP-only | source, output_directory, name, template_rules, package_tarball, dry_run | Write an agent environment bundle from capture_browser_scenario Evidence or HAR inspect_web_network_capture Evidence to an absent  | application/environment (agentenv bundle) |
| 27 | `start_build_computer` | MCP-only | source, screenshot | Start a local agentenv computer, installing/downloading app packages as needed; returns computer_id and a first screenshot. | application/desktop + Docker/agentenv build computer |
| 28 | `act_on_build_computer` | MCP-only | computer_id, action, x, y, frame_id, space, norm_scale, button, count, modifiers, path, duration_ms, direction, amount, text, secret, keys, repeat, ms, region, format, quality, screenshot | Act on a running build computer with screenshot, click, drag, scroll, type, type_secret, key, wait, reset; actions can change app  | application/desktop + Docker/agentenv build computer |
| 29 | `start_build_capture` | MCP-only | computer_id, arguments, state_paths | Launch the app under capture on a request-built computer and return its open-window screenshot. | application/desktop + Docker/agentenv build computer |
| 30 | `mark_build_checkpoint` | MCP-only | computer_id, name | Checkpoint the running capture under a unique name; returns acknowledged counts and up to 10 changed files. | application/desktop + Docker/agentenv build computer |
| 31 | `stop_build_capture` | MCP-only | computer_id | Close the captured app and finish its capture. | application/desktop + Docker/agentenv build computer |
| 32 | `export_build_environment` | MCP-only | computer_id, tasks, directory, name, withhold, seed_sign_in | Export the stopped capture and given tasks as an agentenv app bundle, seeded at seed. | application/desktop + Docker/agentenv build computer |
| 33 | `check_build_task` | MCP-only | computer_id, task, stage, directory | Evaluate saved-state task checks or run a screen_judge through its configured model endpoint on a running exported app. | application/desktop + Docker/agentenv build computer |
| 34 | `record_build_consent` | MCP-only | computer_id, kind, subject, url, words | Record a consent the person gave, in their own words, after you asked them: kind licence when they accepted a licence the app or i | application/desktop + Docker/agentenv build computer |
| 35 | `close_build_computer` | MCP-only | computer_id | Tear down a build computer and discard its state, cancelling its active call and refusing queued calls. | application/desktop + Docker/agentenv build computer |
| 36 | `measure_build_task` | MCP-only | bundle, task, model, agent, budget_usd | Measure how hard an exported bundle's task is for a model: run it in fresh agentenv computers on this host, each solve the bundle' | application/desktop + Docker/agentenv build computer |
| 37 | `recover_javascript_sources` | `rea recover-javascript-sources` | path, additional_paths, output_directory, extraction_mode, rewrite_level | Recover readable modules from local UTF-8 JavaScript bundles into an absent output_directory, without executing application code. | src/javascript + application/javascript |
