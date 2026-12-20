# 06 - Mobile, Apple and Desktop-app analysis (REA deep dive)

Repo: /home/user/morluto/rea (read-only shallow clone). NOCA at /home/user/morluto/noca (README only).
Labels: VERIFIED = read in code/grep output; INFERRED = reasoned from code/docs, not executed.
LOC are `wc -l` of `.ts`; "src" excludes `*.test.ts`/`*.fixture.ts` unless noted. Nothing was built or run.
Registry size: 294 advertised MCP tools (VERIFIED, `ls scripts/verify/advertised-schemas/tools | wc -l`).

## 0. Headline numbers

| Area | Own-dir src LOC | In-src test LOC | tests/ dir | MCP tools | Prune: non-test src files to edit | Verdict |
|---|---|---|---|---|---|---|
| Android/APK/adb/apktool/jadx | 38.6K (142 files incl. app/contracts/ports/cli/composition layers) | 27.4K | 113 files / 33.8K LOC | 34 | 24 (+10 src tests, 37 tests/, 22 scripts/CI, ~11 docs/other) | Cleanly prunable |
| Apple (Mach-O core + ObjC/Swift/plist/nib/IPS/pkg) | ~39K (domain/apple 18.6K, artifacts/apple 4.2K, macosPkg 2.5K, native/apple 3.6K, native/Apple*+NativeMacOS* ~9.9K) | ~23K+ | not counted exactly | ~15 | 70+ non-Apple src files import `domain/apple` | Mach-O core NOT prunable; Apple extras partly |
| Desktop-app capture/export/build (+ agentenv bridge) | 43.8K (src/desktop 8.4K, domain/desktop 23.9K, application/desktop 11.5K) | 55K | 72 files | 11 (+1 static) | 60 listed (about 45 real; rest false positives) | Prunable as a unit, but wide surface |

Note: the "50K" for `src/domain/desktop` is 166 files = 23.9K src + 26.4K tests (VERIFIED). Roughly half of that directory is tests.

---

## 1. Android / APK / adb / apktool

### 1.1 Capabilities (VERIFIED from advertised tool list and docs/guides/android/*)
34 MCP tools:
- jadx-backed decompile/query (6 + graph): `inspect_android_package`, `inspect_android_class`, `inspect_android_method`, `search_android_classes`, `trace_android_references`, `inspect_android_jni_bindings`, `project_android_application_graph`.
- apktool: `decode_android_resources`, `inspect_apktool_client`.
- APK signing: `inspect_apk_signature` (pure TS; v1 JAR signature, v2/v3/v3.1/v4 signing block, cert facts).
- adb (23): `list_adb_devices`, `inspect_adb_client/device/display/window/package`, `list_adb_packages/processes/services/features/directory`, `read_adb_logcat`, `read_adb_setting`, `resolve_adb_packages`, `push_adb_file`, `pull_adb_file`, `pull_adb_package`, `install_adb_package`, `uninstall_adb_package`, `start_adb_app`, `stop_adb_app`, `start_adb_activity`, `capture_adb_screen`, `collect_adb_bugreport`.
Separate from the above (firmware, other analyst's area but Android-named): `src/artifacts/Android{BootImage,Dtbo,OtaPayload,SparseImage,SuperImage,Vbmeta}ArtifactReader*` = 2,981 src LOC + 4,429 test LOC, reached through `inspect_artifact`/`extract_firmware`; not pruned by removing the mobile tools.

### 1.2 How it works / external tools (VERIFIED)
- jadx: not linked in-process. `src/android/JadxRelease.ts:3-8` pins `jadx-headless-mcp-0.8.0-all.jar` (sha256 pinned, downloaded from GitHub). REA ships its own 1,364-line Java bridge `bridge/android/ReaJadxBridge.java`, launched as a child JVM and spoken to over MCP stdio (`JadxMcpTransport.ts`, `JadxProtocol.ts`, `JadxJavaProbe.ts` probes the Java runtime). Requires a JDK on the host.
- apktool: external launcher via env var (`ApktoolConfiguration.ts:59-60`, "absolute apktool launcher or java -jar script"); `ApktoolProvider` runs `apktool d` in a private workspace, then parses decoded manifest/strings tables itself (`ApktoolStringTables.ts`, `ApktoolDecodedInventory.ts`).
- adb: `AdbProvider` shells out to Android SDK platform-tools adb (`AdbConfiguration.ts:33-38`, env var `ADB_BINARY_ENV`). Real-device operations; includes destructive ones (install/uninstall/push), listed in `src/contracts/destructiveTools.baseline.json`.
- APK signature: zero external tools; pure TS zip/ASN.1 parsing (`src/domain/apkSignature` 4.8K LOC incl. tests, `src/apkSignature` 2.3K).
- Also, `scripts/rea-android-workspace-guardian.mjs` (a watchdog for jadx workspaces) and 8 `scripts/verify/android/*.mjs` real-world verifiers.

### 1.3 Size (VERIFIED by file-name and directory match; 376 files)
- src non-test: 142 files, 38.6K LOC. In-src tests: 73 files, 27.4K LOC. `tests/`: 113 files, 33.8K LOC. Own dirs: android 6.9K LOC/26 files, adb 11.8K/28, apktool 7.9K/19, domain/android 5.2K/21, domain/apkSignature 4.8K/16, apkSignature 2.3K/10 (all incl. tests), plus application/{android,adb,apktool,apkSignature}, contracts/*, ports/android, cli/*Commands, composition/*.
- 34 per-tool JSON schemas under scripts/verify/advertised-schemas, 22 verify scripts, `.github/workflows/real-android-metadata.yml`, 4 fixtures dirs.
- Fixtures: `tests/fixtures/android`, `tests/fixtures/apkSignature`.

### 1.4 Coupling / prune cost (VERIFIED by import grep + tool-name grep)
Importers of the four dirs from outside them, other than their own application/contract/cli/composition layers, were enumerated. Files OUTSIDE the mobile-owned set that must be edited if mobile is deleted:

Non-test src (24):
`src/application/InventoryProjectionEvidence.ts`, `src/application/ProviderOperationServices.ts`, `src/cli/applicationCommands.ts`, `src/cli/cliCommandRegistrations.ts`, `src/composition/capabilityDeclarations.ts`, `src/composition/capabilityServices.ts`, `src/contracts/applicationToolContracts.ts`, `src/contracts/destructiveTools.baseline.json`, `src/contracts/promptContracts.ts`, `src/contracts/toolContracts.ts`, `src/doctorRuntime.ts`, `src/domain/analysisSettingDefinitions.ts`, `src/domain/analysisView/{analysisView,analysisViewRequest,analysisViewResult,retainedSummaryViewResults,retainedViewOperations}.ts`, `src/domain/releaseExposure.ts`, `src/domain/zip/zipMemberRegion.ts`, `src/main/transport.ts`, `src/server/{createServer,offlineInspectionToolBindings,serviceToolBindings,sessionToolBindings}.ts`.
- Heaviest: `src/server/serviceToolBindings.ts` (59 mobile hits of 783 lines), `src/composition/capabilityServices.ts` (26), `src/main/transport.ts` (21), `analysisViewResult.ts` (23).
- Hidden coupling: `src/domain/zip/zipMemberRegion.ts:8-10` imports `apkSigningBlock` from `domain/apkSignature` (shared zip reader knows about the APK signing block); `releaseExposure.ts:87` lists `android.manifest`; `src/application/InventoryProjectionEvidence.ts` and `src/domain/android/androidApplication.ts` feed the mobile application graph (`domain/mobileApplicationGraphProjection.ts`, shared with Apple/Harmony projections).
Plus: 10 in-src tests/fixtures, 37 files under `tests/` (e.g. `tests/boundary/mcp/sessionMcp*.ts`, `cliInputSchemaRequired.test.ts`, `capabilityDeclarations.test.ts`, `moduleBoundaries.test.ts`), 22 scripts/CI files (`scripts/ci/scopes.mjs`, `scripts/lib/module-layers.mjs`, `scripts/verify/architecture-guards.mjs`, `rea-numeric-limits.mjs`, `fixed-ceiling-registry.json`, baselines, `windows-protocol-input.mjs`, `verify-windows-package.mjs`, the workflow), ~11 docs (`docs/reference/*`, release contribution JSONs, `supported-targets.md`).
Totals: **24 non-test src + 10 src test + 37 tests + 22 scripts/CI + ~11 docs = ~104 files to edit**, after deleting ~376 owned files. Compilation of the rest does not otherwise depend on mobile (no deep type coupling found beyond registries/unions). INFERRED: the numeric-limits/architecture-guard scripts will fail CI until their registries are edited.

### 1.5 Rebuild difficulty
- apkSignature: LOW (pure parsing, ~7K LOC incl. tests; spec-based).
- adb: MEDIUM (24 tools; the volume is process/timeout/cleanup/cancellation plumbing, 11.8K LOC; real logic is thin wrappers on `adb`).
- apktool: MEDIUM-LOW (wrap CLI + parse output; most LOC is bounded-process lifecycle tests).
- jadx analysis: HIGH to replicate natively (do not; keep jadx + the 1.4K-line Java bridge or replace with jadx CLI/JSON). Cost is the MCP-over-stdio JVM lifecycle, workspace guardian, budgets, class/method/reference queries.
- android application graph: MEDIUM.

---

## 2. Apple / macOS / iOS

### 2.1 Capabilities (VERIFIED, tool list + `src/domain/apple`)
Tools: `inspect_macho`, `inspect_macho_function_starts`, `inspect_signature` (codesign), `inspect_plist`, `list_architectures`, `demangle_swift`, `analyze_swift_types`, `get_objc_classes`, `get_objc_protocols`, `inspect_native_dispatch_metadata`, `decode_interface_builder` (nib/xib), `inspect_keyed_archive`, `inspect_asset_catalog` (.car), `trace_dylib_resolution`, `inspect_apple_ips` (crash reports), `project_apple_application_graph`, `observe_native_calls` (lldb tracer), and artifact formats via `inspect_artifact`: macOS `.pkg` (xar+cpio), Image4, classic PEF, universal/fat slices, dmg detection (`diskImageFormat.ts`), CarPlay metadata. Plus `docs/apple-ips.md`, `docs/macos-pkg.md`.
iOS: there is no device bridge (no libimobiledevice or ideviceinstaller found; grep for those names returned nothing). iOS support = static: IPA treated as a zip (`src/domain/zipPackageFormat.ts`), Info.plist/bundle anatomy (`appleBundleAnatomy.ts`), Mach-O FairPlay encryption check (`machoEncryption*.ts`), simulator/legacy platform detection (`machoPlatform.ts`, `scripts/verify/apple/legacy-simulator.mjs`).

### 2.2 How it works / external tools
- Two tiers (VERIFIED):
  (a) Pure TypeScript offline parsers, run on any OS: Mach-O headers/load commands/fat/fixups/function-starts, binary+XML plist, NSKeyedArchive, nib, asset catalog, IPS JSON, xar, Image4, PEF. Location `src/domain/apple` (77 files, 18.6K src LOC), `src/artifacts/apple` (4.2K), `src/artifacts/macosPkg` (2.5K), `src/native/apple` (3.6K), `src/native/Apple{Objc,Swift,Dispatch}*.ts`.
  (b) Darwin-only `NativeMacOSProvider` (`src/native/NativeMacOSProvider.ts`): shells to `xcrun` tools (`codesign` at :917, `plutil` at :1140/1218/1235, `vtool`, `lipo`, `lldb` via `LldbCallTracer`); capability gate `available = platform === "darwin"` (`NativeMacOSProviderMetadata.ts:~28`). Unavailable elsewhere with code `unsupported_host`.
- Hopper (macOS-focused disassembler client, `src/hopper` 9.7K LOC) and Ghidra/IDA clients are separate providers; not counted here, but they import `domain/apple` (see 2.4).

### 2.3 Size (VERIFIED)
domain/apple 18.6K src + 10.8K test; artifacts/apple 4.2K + 8.8K; macosPkg 2.5K + 0.5K; native/apple 3.6K + 2.6K; native Apple*/NativeMacos*/NativeMacho*/Lldb*/MachoBinaryProjection ~9.9K src; `scripts/verify/apple/*.mjs` 2.4K (9 verifiers). Total about 39K src + 23K in-src tests. `tests/fixtures` contains Apple/macOS fixtures (`appleLaunchdPlists.ts`, `binaryPlist*`, `native-macos/`).

### 2.4 Coupling / prune cost
- VERIFIED: `domain/apple` is imported by 188 files (59 tests). 70+ non-test src files outside Apple import it, notably Ghidra (`GhidraProviderClient`, `GhidraMachoEntryHint`, `GhidraCompanionDsym`), IDA (`IdaSessionClient`), Hopper (5 files), Go/Rust/Il2cpp binary providers, Electron fuse reader, PE overlay parser, `native/{dwarf,hardening,initializers,toolchain,parsers}`, `artifacts/{ArtifactProvider,ArtifactClassificationProbe,HeaderOnlyArtifactReader,inventory/classify,releaseExposure}`, `application/binary/BinarySession*`, `ports/AnalysisProvider.ts`. Reason: Mach-O is a general binary container the rest of the native stack reads. Deleting `domain/apple` wholesale = editing ~70 files; practically, the Mach-O core (`macho*.ts`, `lipo`, `plist*` ~ 40 files) must stay.
- Apple-only extras are separable: `artifacts/apple` (importers: mostly tests, within `artifacts/*`), `artifacts/macosPkg` (reader + `domain/macosPkgFormat.ts` + `formatMetadata/macosPkgMetadata.ts` + `artifactFormats.ts` + `inventory/classify.ts`; ~6 outside files + 3 tests), `native/apple` IPS (composition/binaryDiagnostics 2 files + service + CLI), ObjC/Swift dispatch (`application/native/ObjcClassDiscovery.ts`, `NativeDispatchMetadataInspection.ts`, `EnhancedTools.ts`).
- Non-test src files outside Apple-owned dirs that reference Apple tools/formats and must be edited to drop them: ~70 (list in scratch: `CapabilityInventory`, `DirectAnalysis`, `EnhancedTools`, `BinarySession*`, `contracts/{applicationToolContracts,artifactToolContracts,enhancedToolContracts,native/*,toolOutputSchemaGroups,toolContractExamples,promptContracts}`, `domain/analysisView/{machoView,interfaceBuilderView,...}`, `server/{offlineInspectionToolBindings,sessionToolBindings}`, `cli/{applicationCommands,artifactCommands,binaryDiagnosticsCommands,coreNativeCommands,utilityCommands}`, `composition/{binary,capabilityDeclarations}`) plus 11 verify scripts. INFERRED prune answer: removing "Apple tooling but keeping Mach-O reading" is feasible (~60 file edits, moderate); removing Mach-O is not realistic without losing macOS binary support in all native providers.

### 2.5 Rebuild difficulty
- Mach-O/fat/load-command/fixups/function-starts parsing: MEDIUM (well-specified; heavy edge-case tests).
- plist (bin/xml), keyed archive, nib: MEDIUM.
- ObjC/Swift metadata reader (class/protocol/vtable/conformance from sections): HIGH (relative pointers, chained fixups, Swift ABI churn).
- IPS, pkg (xar), Image4, PEF, asset catalog: LOW-MEDIUM each.
- Native macOS provider shell-outs: LOW; lldb call tracer: MEDIUM.

---

## 3. Desktop applications

### 3.1 Two different things share the name (VERIFIED)
1. **Static inspection** `inspect_desktop_application` (`src/artifacts/DesktopApplicationReader.ts`, `docs/desktop-applications.md`): reads an install directory's entries/headers/metadata and reports runtime candidates (Electron/Unity/Qt/Java/.NET...) and next probes. "It does not run the application" (docs/desktop-applications.md:3-8). Small.
2. **Capture/state/task/export/build pipeline** (the 43.8K LOC): turns a real Linux GUI app into an agentenv (computer-use RL/eval) environment.

### 3.2 What capture/state/tasks/export/build-witness mean (VERIFIED from docs + code)
- Capture (`rea capture-desktop-application`, `src/desktop/DesktopApplicationSession.ts`, `X11WindowObserver.ts`, `HomeStateWalker.ts`): launches an installed Linux app (desktop entry or executable), watches it while a person/driver uses it, records app identity/inventory (dpkg/apt/.deb/ELF deps), X11 windows via `xprop` + EWMH `_NET_CLIENT_LIST` (`X11WindowObserver.ts:70`), and snapshots of files under `$HOME` at named checkpoints. Linux+X11 only; "not a sandbox" (`docs/desktop-application-capture.md:10-12`). It records state; REA itself does not click.
- State (`rea inspect-desktop-application-state`, `domain/desktop/{appStateViews,stateFormats,stateChanges,stateRoles,...}`): parses retained files (JSON/XML/sqlite/dconf/gzip/zip) into diffable views.
- Task (`describe-desktop-application-task`, `appTask*.ts`, 40+ `appTaskDraft*` files): an agent (not REA) writes a prompt + declarative checks; REA validates the checks fail on the seed state and pass on the captured end state. Optional "readers" run commands/Python; "screen judges" (`ScreenJudgeProcess.ts`, Python judge via agentenv) use a model when no file shows the change.
- Export (`export-desktop-application`, `domain/desktop/appExport*.ts`, 20+ files): writes an agentenv bundle: `env.toml` (`type="computer_app"`, `computer="ubuntu-24.04"`, `driver="reference"`), install script (apt / .deb / AppImage), seed files scrubbed of host/user names, a data service plus generated Python verifier (`appExportPython*.ts` are TS strings emitting Python).
- Build computer / witness (`docs/desktop-build-*.md`, `BuildComputerController.ts`, `AgentEnvComputer*.ts`, `application/desktop/DesktopBuild*.ts`): REA keeps an agentenv Docker "computer" up and exposes 3 computer-use tools to an outer agent (e.g. Claude Code): `start_build_computer`, `act_on_build_computer` (actions `screenshot/click/drag/scroll/type/type_secret/key/wait/reset`, `domain/desktop/computerActions.ts:9-19`), `close_build_computer`; plus `start_build_capture`, `mark_build_checkpoint`, `stop_build_capture`, `export_build_environment`, `check_build_task`, `measure_build_task`, `record_build_consent`. Witness = run the exported task in a fresh computer and grade it with the same checks; `measure_build_task` runs solver models via `bridge/agentenv/solve.py` to estimate difficulty.

### 3.3 The agentenv bridge (VERIFIED)
`bridge/agentenv/` (3 helper scripts + cleanup, 1,093 LOC; 1,040 LOC python tests): `capture.py` (776 lines) runs inside the build computer to start/mark/stop REA's capture and apt update; `computer.py` (100) keeps a computer up (`run_bundle(keep=True)`), prints MCP URL and control token as JSON; `solve.py` (151) runs a bundle task with `agent_env.bundle.run_bundle(model=, agent=)`. They are sent via the computer's `computer-exec/v1` route (`AgentEnvComputer.ts:582`). "agentenv" is the third-party Python `agentenv-framework==0.9.1485` (`DesktopBuildSetupHost.ts:186`), requires `uv`/Docker; REA does not vendor it (INFERRED: its source is not in repo; I did not inspect it).
Related but separate: `src/application/environment/*` + `rea environment-build/serve/export` turn a recorded web HAR into an agentenv MCP environment (same framework, web instead of desktop; other analyst's area; `docs/agent-environments.md` 1,248 lines).

### 3.4 Is it a computer-use agent like NVIDIA NOCA?
No. It is environment-construction and evaluation tooling around a computer-use agent, not the agent. (VERIFIED/INFERRED mix)
- REA contains no agent loop, planner or model-driven action policy. The GUI actions in `act_on_build_computer` are forwarded to agentenv's driver (`AgentEnvComputer.ts:308,412` "agentenv driver MCP", `computer_screenshot`); the actor is the outer agent (Claude Code) or the solver agentenv launches. The only model call REA triggers is the screen judge and `measure_build_task` solves, both delegated to agentenv.
- NOCA (README: "Run AI agents across multiple desktops from one terminal"; Go CLI that manages VMs and OpenShell sandboxes; Python agent doing planning/execution/assessment; VM services exposing screen/browser/terminal over HTTPS) IS the agent harness plus infrastructure. Overlap is only in the substrate: an isolated machine whose screen/keyboard is driven remotely. REA's analog of NOCA's "VM services" is agentenv's Docker computer; REA has nothing equivalent to NOCA's agent, tool-approval/sandbox-policy research, or multi-VM orchestration.
- Complement, not substitute: REA's unique piece is turning an observed app + state diff into a gradeable task with a deterministic verifier; NOCA's is running and studying agents. If the bank wants only "agents operate GUIs", NOCA-style is closer; if it wants "reverse engineering", the desktop pipeline is peripheral.

### 3.5 Size, coupling, prune cost
- src/desktop 76 files (8.4K src, 12.5K tests); domain/desktop 166 files (23.9K src, 26.4K tests); application/desktop 86 files (11.5K src, 16.0K tests); `bridge/agentenv` 2.1K incl. tests; 7 docs = 3,547 lines (+1.5K agent-env docs).
- Outside files referencing it (VERIFIED by import + name grep): 60 non-test src, 18 src tests, 72 `tests/` files, 12 scripts/config. About 15 of the 60 are false positives (Claude Desktop client config, `DebPackageParser`, `bfltExecutable`, javascript graph builders, etc.) so the real number is about 45. Key ones: `composition/{desktop,capabilityDeclarations,capabilityServices}`, `contracts/{desktopApplicationToolContracts,desktopBuild*,environmentToolContracts,toolContracts,cliCommandNames,destructiveTools.baseline.json}`, `ports/{BuildComputerControl,DesktopApplicationSession,DesktopBuildHost,DesktopTaskReader,CaptureContentStore}`, `server/{desktopBuildToolBindings,desktopBuildDelivery,createServer,serviceToolBindings,offlineInspectionToolBindings}`, `cli/{desktopCaptureCommands,desktopApplicationCommands,environmentCommands,setupCommands,interactiveSetup}`, `application/{Setup,SetupHost,SetupTypes,SetupDesktopBuild,DesktopBuildDoctor,Doctor,DoctorScope}`, `domain/{analysisView/*,doctorProviderIds,toolSetupRemediation}`. Pruning only the capture/export/build pipeline while keeping static `inspect_desktop_application` is possible; the setup/doctor code (`--desktop-build --install-agentenv`) must also go.
- `application/environment/*` (web HAR bundles) imports some desktop helpers (`environmentBundle.ts`, `environmentTools.ts`, `serveEnvironment.ts`), so the two env-building features share code.

### 3.6 Rebuild difficulty: HIGH for parity, but low strategic value
Reasons (VERIFIED by file count): 40+ task-draft modules with deep format-aware diffing (JSON/XML/sqlite/dconf/gzip/zip), generated Python verifiers (a code generator emitting Python, which then must be tested separately), seed scrubbing, apt/.deb/AppImage install synthesis, owned-process lifecycle/cleanup, and dependence on a pinned third-party framework (agentenv 0.9.1485) and Docker. Static desktop inspection alone: LOW.

---

## 4. Rebuild difficulty summary
| Sub-area | Difficulty | Basis |
|---|---|---|
| APK signature | Low | pure TS, spec-driven |
| adb (24 tools) | Medium | thin wrappers, heavy plumbing |
| apktool | Medium-low | wrap CLI, parse outputs |
| jadx analysis | High | JVM bridge, query semantics |
| Mach-O/plist/nib/pkg/IPS | Medium | spec-driven, many edge cases |
| ObjC/Swift metadata | High | ABI-level reading |
| Desktop capture+export+build | High, low value | generator + agentenv dependency |

## 5. UNVERIFIED / could not determine
- Nothing was built/tested; file counts are from name/import/tool-name grep and may over-include (e.g. "android"/"desktop" in unrelated files) or miss dynamic references (string-keyed registries, `docs`, `knip` configs, `package.json` script entries). Prune edit counts are estimates, not compile-verified.
- Exact `tests/` LOC for Apple was not computed (name-based match is ambiguous; ~832 files match broad Apple-ish names incl. Hopper/bundle).
- agentenv-framework internals and its licence were not inspected (not in repo); NOCA comparison is README-only.
- Whether features are gated off by default (build-computer tools appear MCP-only and need host setup) was not checked in `createServer`.
- Real-device/jadx/apktool runtime behaviour (version pins, JDK requirements) not exercised.
- Hopper (src/hopper 9.7K) and Ghidra Apple paths were treated as other analysts' areas.
