# 04 - Native binary analysis providers and bridges (REA deep dive)

Scope: `src/native`, `src/domain/{native,windows,linux,pe}`, `src/{ghidra,ida,hopper,hopperPaths,kuna,cutter,rizin,gdb,frida,il2cpp,go,evm,wasm,erlang,labview,objdump}` and `bridge/`.
Repo read at `/home/user/morluto/rea` (package `rea-agents` 7.1.0, MIT), read-only. Nothing was executed (no Ghidra/IDA/Hopper installed here); everything below is from reading source and docs.

Labels: **VERIFIED** = read in source or docs with file:line. **INFERRED** = my reasoning from what I read. Line counts are `wc -l` on `*.ts/*.java/*.py/*.swift`, split into "src" (excluding `*.test.ts` and `*.fixture.ts`) and "test".

---------------------------------------------------------------------------

## 0. Executive summary

1. REA does not contain a binary analysis engine. It is a **harness and evidence layer around third-party engines** that the user brings: Ghidra (+JDK 25), Hopper (commercial GUI), IDA (via someone else's MCP server), Kuna (external decompiler CLI), plus GDB/Rizin/Cutter/Frida/objdump/pwntools/LLDB for debug and dynamic work. REA does not download or install them (VERIFIED, e.g. `docs/kuna-provider.md:3`, `docs/providers/ida-provider.md:3`, `docs/providers/windows-ghidra-p0.md:63`).
2. Ghidra is the only provider that matters for a bank-owned build. It costs **25.1K TS (24.4K excluding fixtures) + 11.2K Java + 32.2K TS test lines + 18.6K lines of `verify-real-ghidra-*.mjs`**. Only about 40-45% of that is what the 32 Ghidra-backed operations need. The rest is exotic-architecture profiles, JDK/installation discovery, error taxonomy, checkpoint persistence and evidence hardening (section 2).
3. The wire design is simple and repeated per provider: a launcher spawns the engine, a bridge script inside the engine opens a token-authenticated socket and speaks **newline-delimited JSON**, and a TS client queues requests. This is rebuildable. The cost is in the guard-rails around it, not the protocol.
4. `src/native` (56K src lines) is **not a Ghidra layer**. It is a hand-written static parser library for PE/ELF/Mach-O/DWARF plus a large Apple/macOS subsystem. There is **no PE/ELF/Mach-O parsing dependency in package.json** (VERIFIED: dependencies list has no `pe-parser`, `elfy`, `lief`, and so on), so every format parser is hand-written TypeScript. About 16-17K of `src/native` + `domain/native` is Apple-only and can be dropped for a Windows/Linux bank.
5. `src/domain/windows` and `src/domain/linux` are **forensic log/file parsers** (NTFS MFT/USN, prefetch, systemd journal, auditd, Kubernetes audit, utmp). They are not binary analysis. No Rich header parser exists (grep, no hits).
6. "No target execution" is **not a global rule**. It is a per-workflow claim in the docs, enforced by per-tool effect flags (`launchesProcess`, `executesForeignCode`, `mutatesTarget`). GDB, Rizin debug, Frida, LLDB tracing and `execute_rizin_command` do execute or instrument targets, and say so (section 4).

---------------------------------------------------------------------------

## 1. Provider-by-provider integration

Common shape (VERIFIED): every static provider implements the `AnalysisProvider` port (`src/ports/AnalysisProvider.ts`) and advertises a subset of the shared operation names. Operation names are the MCP tools (`list_procedures`, `procedure_pseudo_code`, `xrefs`, ...). Per-provider operation lists:

| Provider | Operations advertised (file) | Count |
|---|---|---|
| Ghidra | `GHIDRA_INVENTORY_OPERATIONS` (18) + `GHIDRA_FUNCTION_OPERATIONS` (14) (`src/ghidra/GhidraInventoryOperations.ts`, `GhidraFunctionOperations.ts`): read_binary_inventory_summary, inspect_native_load_image, read_bytes, search_bytes, search_instructions, address_to_file_offset, address_name, list_documents/names/procedures/segments/strings, procedure_address, resolve_containing_procedure, search_procedures/strings, set_address_name(s), annotate_native_function, define_native_data_types, inspect_native_data_type, inspect_native_instruction, resolve_native_call_targets, analyze_function, procedure_assembly/callees/callers/info/pseudo_code/references, read_function_instructions, xrefs | 32 |
| Hopper | `src/hopper/HopperProviderMetadata.ts:17-53`: adds GUI-state ops (current_address, goto_address, comments, bookmarks, next/prev_address) | ~36 |
| IDA | `src/ida/IdaProviderMetadata.ts:10-23`: list/search procedures and strings, pseudo_code, assembly, callers/callees, read_function_instructions, xrefs, analyze_function, resolve_containing_procedure, list_documents | 14 |
| Kuna | `src/kuna/KunaProviderMetadata.ts:11-23`: list_documents, list/search procedures and strings, procedure_address, address_name, pseudo_code, assembly, analyze_function, callers/callees, xrefs | 13 |

(Native-provider tool schemas live in `src/contracts/officialToolContracts.ts`; the full contract list is in `src/contracts/native/*.ts`.)

### 1.1 Ghidra (headless subprocess + Java bridge script, JSON-lines over socket)

- **Integration (VERIFIED)**: REA runs Ghidra's `analyzeHeadless`, imports the target, lets auto-analysis finish, then runs the REA bridge as a `-postScript`. Args are built in `src/ghidra/GhidraLauncher.ts:1037-1230` (`-import`, `-readOnly`, `-deleteProject`, `-scriptPath`, `-preScript`/`-postScript ... ReaGhidraBridge.java <descriptor>`). Existing-project mode uses `-process <program> -noanalysis -readOnly` against a private copy (`GhidraLauncher.ts:1115-1122`, `GhidraProjectSnapshot.ts`).
- **Bridge (VERIFIED)**: `bridge/ghidra/ReaGhidraBridge.java:159` `class ReaGhidraBridge extends HeadlessScript`; `run()` at `:277` reads a descriptor file (transport, endpoint path, token, run_id, target_sha256, provider_version, profile_digest), checks the imported SHA-256 and Ghidra version against the descriptor, then serves.
- **Wire protocol (VERIFIED)**: one JSON object per line. Request `{id, token, method, params}` (`REQUEST_KEYS`, `ReaGhidraBridge.java:~182`); response `{id, ok:true, result}` or `{id, ok:false, error:{code,message,...}}` (`src/ghidra/protocol.ts:8-26`). List/search methods stream results (`writeStreamingSuccess`, Java `:615-640`). `cancel` and `abandon_decompile_read_ahead` are handled on a separate reader thread (Java `:~500-520`). Transport is a mode-0600 Unix socket on POSIX and authenticated IPv4 loopback TCP on Windows (`src/ghidra/GhidraTransport.ts:28`, Java `serveUnixSocket`/`serveLoopbackTcp`).
- **Session lifecycle (VERIFIED)**: ephemeral private runtime root (project/home/tmp/cache/config dirs, `GhidraLauncher.ts` `ghidraRuntimePaths`) -> spawn with owned process group (Windows Job Object) -> wait for the socket/endpoint (`GhidraClient.ts #startWithin`, `GhidraSocketConnection.ts`) -> `ping` handshake returns session info -> serialized request queue (`GhidraRequestQueue.ts`) -> `shutdown` -> process-group cleanup and runtime removal (`GhidraClient.ts #cleanup`). Cancelling a read cancels one request; cancelling an edit kills the DB and the session restarts from the original import (`GhidraProviderCapabilities.ts:healthLimitations`). Default JVM heap 2G (`GhidraJavaLaunch.ts:38`). Optional checkpoint dir `REA_GHIDRA_CHECKPOINT_DIR` persists analysis between sessions (`GhidraCheckpoint.ts`).
- **MCP tools backed**: the 32 operations above (via `open_binary`, `decompile`, `list_*`, etc.), plus composed workflows built on them elsewhere in the repo.
- **Size**: TS 25,065 src / 32,183 test; Java 11,231 (no unit tests; verified by 33 `npm run verify:ghidra:*` lanes backed by 42 `scripts/verify-real-ghidra-*.mjs`, 18,639 lines).
- **User installs (VERIFIED)**: Ghidra 12.2+ (12.1 refused because the bridge calls the 4-arg `PrototypeModel.getStorageLocations` added in 12.2, `docs/getting-started/installation.md:1384-1386`) and a full 64-bit JDK 25 (`GhidraReleasePolicy.ts:3-4`). Windows is "experimental P0": native PE x86/x64/ARM/ARM64, DOS MZ, raw 6502 only, no ELF, no existing-project, no write operations (`docs/providers/windows-ghidra-p0.md`, `Java :run()` rejects extensions on non-unix transport).
- **Known engine defects carried as records**: `ghidra-9996`, `ghidra-10154` (`installation.md:1388-1403`).

### 1.2 IDA (REA is an MCP *client* of someone else's IDA MCP server)

- **Integration (VERIFIED)**: `src/ida/IdaMcpConnection.ts` uses the MCP client SDK with either stdio (`OwnedMcpStdioTransport`) or `StreamableHTTPClientTransport` (`:640-672`). Three upstream profiles: attached GUI via the `ida-free-mcp` native plugin, headless database supervisor (`mrexodia/ida-pro-mcp`, tools `idb_open/idb_list/idb_close`), and Hex-Rays IDA MCP (`open_database/list_databases/close_database/execute_python`) (`docs/providers/ida-provider.md`, `IdaHexRaysProtocol.ts:12-16`).
- **Bridge script**: `bridge/ida/hexrays_queries.py` (365 src lines) is sent through the upstream `execute_python` tool. It runs inside IDA using `ida_hexrays`, `idautils`, etc. and offers `list_funcs, lookup_funcs, find_regex, string_at, decompile, disasm, callees, callgraph, xrefs_to, survey_binary` (`IdaHexRaysProtocol.ts:19-31`).
- **Lifecycle**: config file path `REA_IDA_MCP_CONFIG` (64 KiB cap), attached mode never saves or closes the user's database; hash identity check before and after each request.
- **Size**: TS 5,808 src / 10,859 test; Python 365 / 445 test.
- **User installs**: IDA Pro or Free (licensed), the upstream MCP server/plugin of their choice, and for the GUI plugin a firewall rule (upstream 1.1.2 binds `0.0.0.0`, `ida-provider.md`).

### 1.3 Hopper (commercial GUI app driven through its embedded Python)

- **Integration (VERIFIED)**: REA launches Hopper (macOS via AppleScript-style launcher handoff; Linux via a verified launcher inside a private Xvfb/X11 display and user mount namespace, `BridgeLauncher.ts:640-710`, `LinuxPrivateDisplayProbe.ts`), passing `--executable|--database --analysis -Y` and a bootstrap that injects `REA_SOCKET` + `REA_TOKEN` into `bridge/hopper_bridge.py` (1,792 lines) which runs on Hopper's dedicated Python thread (docstring `hopper_bridge.py:1-6`).
- **Wire**: Unix socket `AF_UNIX`, mode 0600 (`hopper_bridge.py:1767-1771`), JSON lines, 16 MiB default request cap (`:20`), `hmac` token check. TS side `src/hopper/protocol.ts`, `HopperClient.ts` over `JsonLineBridgeReader`.
- **Lifecycle**: launch -> bridge handshake -> serialized queue (`HopperRequestQueue.ts`) -> optional lease/cleanup (`HopperLease.ts`, `HopperCleanup.ts`). Hopper-only extras: comments, bookmarks, goto/cursor navigation, Mach-O image copy for reads.
- **Size**: TS 9,749 src / 7,550 test; Python 1,792 + 538 test; `hopperPaths` 214 src.
- **User installs**: Hopper (paid; free demo has limits). Supported hosts: macOS and Linux x86_64 only. **No Windows** (`installation.md` Hopper section, `src/hopperPaths/{Mac,Linux}HopperPaths.ts`).

### 1.4 Kuna (external decompiler CLI, one child process per query plus project-export cache)

- **Integration (VERIFIED)**: no persistent bridge. REA runs `kuna functions <img> --json`, `kuna decompile <img> <addr> --addr`, `kuna xrefs <img> --to <addr> --json`, `kuna strings ... --json`, `kuna decompile-graph`, and `kuna decompile-project <img> -o <dir> --jobs N` (`KunaProjectExport.ts:291-310`, `KunaSessionClient.ts:1346`, `KunaReferenceQueries.ts:50,214`, `KunaStringQueries.ts:34`). Results are cached in a hashed project directory (`KunaProjectCache.ts` 1,238 lines, spec-tree identity `KunaSpecIdentity.ts` 704).
- **Size**: TS 11,885 src / 626 test (most test-light provider). **User installs**: `kuna` binary (Apache-2.0, verified release 1.1000), `REA_KUNA_COMMAND`. Linux/macOS only; native Windows is `unsupported_host`, WSL2 route (`docs/kuna-provider.md`).
- INFERRED: this is a large amount of REA code (11.9K) for a thin CLI because of the cache/identity/hash machinery.

### 1.5 Cutter and Rizin

- **Cutter (VERIFIED)**: `bridge/cutter/rea_bridge.py` (1,384 lines) is a plugin the user installs into the Cutter GUI (`import cutter`, PySide). It opens a loopback TCP server with a mutual-HMAC handshake (`rea-cutter-server-v2` / `client-v2` proofs, `rea_bridge.py:~771-783`) and publishes a descriptor JSON in `~/.cache/rea/cutter-bridge`. It runs `cutter.cmd/cmdj` for an arbitrary caller-supplied Rizin command. MCP tools: `list_cutter_sessions`, `cutter_command` (`src/contracts/cutterToolContracts.ts:39,53`). TS `src/cutter` 2,089 src. This is a raw-command passthrough, not part of the common operation set.
- **Rizin static**: `execute_rizin_command` runs one caller-chosen command on a local artifact; flagged `executesForeignCode: true`, `mutatesTarget: true` (`reverseEngineeringToolContracts.ts:44-60`).
- **Rizin debug**: `start_rizin_debug_session`, `rizin_debug_command`, `rizin_debug_session_status`, `close_rizin_debug_session`; spawns `rizin -d` with NUL-framed output on Linux with a caller TTY (`RizinDebugSessionManager.ts:201,445`, `rizinDebugToolContracts.ts:40-41,75`). `src/rizin` 2,402 src / 43 test.
- **User installs**: Cutter + plugin, or `rizin` (`REA_RIZIN_COMMAND`).

### 1.6 GDB (and pwndbg)

- **Integration (VERIFIED)**: `GdbSessionManager.ts:592-600` spawns `gdb --nx --quiet --interpreter=mi3` (falls back to `mi2`, `:556-566`) under an owned process group and parses GDB/MI records (`GdbMiRecord.ts`). MCP tools `start_gdb_session`, `gdb_console`, `gdb_session_status`, `close_gdb_session`. `gdb_console` is documented "unrestricted... can run shell, change target state, access files and network" (`gdbToolContracts.ts:67`). Closing detaches (verified output TTY) and never kills attached/remote targets (`:132`).
- pwndbg: `bridge/pwndbg/{launch,core_context}.py` (174 src) loaded to read core-file context for `inspect_recorded_crash`.
- **Size**: `src/gdb` 2,704 src / 0 test. **User installs**: `gdb` (`REA_GDB_COMMAND`), optionally pwndbg.

### 1.7 Frida (in-process native bindings)

- **Integration (VERIFIED)**: optional dependency `frida@17.31.1` (`package.json` optionalDependencies); loaded only when used (`docs/guides/runtime/frida-instrumentation.md:3`). No separate bridge file. `FridaInstrumentationManager.ts` (1,503) + `FridaMessageCapture.ts` (513). Nine MCP tools: `list_frida_devices`, `list_frida_processes`, `start_frida_session` (attach|spawn, local or remote), `load_frida_script`, `resume_frida_session`, `unload_frida_script`, `frida_session_status`, `close_frida_session`, `instrument_with_frida` (`fridaToolContracts.ts`).
- **Size**: 2,253 src / 2,363 test. **User installs**: the `frida` npm binding is optional; the target host needs frida-server for remote/device targets (REA does not install it).

### 1.8 objdump, LLDB, pwntools, UI helpers

- `src/objdump` (58 lines): wraps a caller-installed `objdump`/`llvm-objdump` for file headers, sections, symbols, relocations, DWARF, disassembly (`ObjdumpCommand.ts`). Tool `inspect_with_objdump`.
- **LLDB call tracer (macOS only)**: `src/native/LldbCallTracer.ts` (1,645) + `bridge/native/rea_lldb_tracer.py` (954). Tool `observe_native_calls` launches the Mach-O under LLDB and kills the owned process at `max_events` or `duration_ms` (`nativeToolContracts.ts:~130-140`).
- **pwntools**: `bridge/pwntools/*.py` (770) run caller-supplied pwntools for offline ELF layout / recorded crash decoding, Linux x64 only (`docs/reference/supported-targets.md:88`).
- **Native UI automation**: Swift helper `bridge/native/*.swift` (265) for macOS AX and `native/windows` C++ addon (4.5K lines) for Windows UI Automation, process sampling, DACLs, Job Objects. Tools `observe_native_ui`, `capture_native_ui_scenario`, `sample_windows_process`.

### 1.9 Format-specific "providers" (static, no external engine)

All VERIFIED as pure TS readers (sizes src/test):

| Dir | Role | src / test |
|---|---|---|
| `src/il2cpp` | Unity IL2CPP metadata (`global-metadata.dat`) versions 24/27/29/31/39 plus binary registration, emits Ghidra seed files (`Il2cppGhidraSeeds.ts`) | 5,433 / 0 |
| `src/go` | Go build info, modules, string literals from ELF/PE/Mach-O | 1,969 / 854 |
| `src/evm` | EVM interface recovery via npm `evmole`, Solidity metadata | 2,159 / 1,186 |
| `src/wasm` | wraps external `wabt` commands (wasm2wat and similar, `WabtRuntime.ts`, `third_party/wabt/README.md`) | 2,376 / 3,619 |
| `src/erlang` | BEAM chunk parser | 706 / 556 |
| `src/labview` | RSRC container parser | 1,017 / 939 |

---------------------------------------------------------------------------

## 2. Ghidra in depth

### 2.1 TS client: 24,447 lines (src, excluding `*.test.ts` and `*.fixture.ts`), classified file by file

Every non-test, non-fixture file in `src/ghidra` (81 files) is in exactly one class. The classes sum to 24,447. (INFERRED: classification is mine from filenames and reading headers; boundaries are a judgement call.)

| Class | Lines | Files (representative) |
|---|---:|---|
| **A. Essential: client, queue, transport, wire, provider adapter, value decoders, launcher** | **10,054** | `GhidraClient.ts` 2,062; `GhidraProviderClient.ts` 1,715; `GhidraLauncher.ts` 1,324; `GhidraProvider.ts` 908; `GhidraLaunchPreparation.ts` 468; `GhidraProviderCapabilities.ts` 379; `GhidraFunctionValues.ts` 503; `GhidraInventoryValues.ts` 477; `GhidraRequestQueue.ts` 273; `GhidraSessionValues.ts` 267; `GhidraClientWire.ts` 255; `GhidraTransport.ts` 228; `GhidraAddressNameValues.ts` 192; smaller wire/socket/startup files |
| **B. Installation, JDK and release discovery, doctor** | **3,484** | `GhidraInstallation.ts` 447, `GhidraJavaLaunch.ts` 457, `GhidraJavaProbe.ts` 410, `GhidraInstallationChecks.ts` 380, `GhidraJavaSelection.ts` 312, `GhidraDoctor.ts` 312, `GhidraJavaOptions.ts` 265, `GhidraReleasePolicy.ts` 255, `GhidraInstallationPolicy.ts` 168, `GhidraJavaCandidates.ts` 148, `GhidraJavaProperties.ts` 124, `GhidraInstallationProperties.ts` 117, `GhidraInstallationPathDiscovery.ts` 89 |
| **C. Exotic architecture/format profiles** | **3,155** | `GhidraMipsProfile.ts` 648, `GhidraRiscvProfile.ts` 551, `GhidraNativeAotSnapshotOwner.ts` 395, `GhidraPspExtension.ts` 308, `GhidraDolLoadImage.ts` 240, `GhidraComImport.ts` 206, `GhidraArmProfile.ts` 202, `GhidraDosSnapshot.ts` 140, `GhidraRawBinaryLanguage.ts` 143, `GhidraXtensaProfile.ts` 129, `GhidraPowerPcProfile.ts` 89, `GhidraPspProfile.ts` 55, `GhidraDolProfile.ts` 49 |
| **D. Mainstream format profile, language catalog, load-image attestation, analyzer options** | **2,939** | `GhidraLoadImageValues.ts` 682, `GhidraAnalysisProfile.ts` 547 (dispatches to the C files), `GhidraLanguageCatalog.ts` 315, `GhidraLoadImageAttest.ts` 240, `GhidraAnalysisSeeds.ts` 231, `GhidraNativePlatform.ts` 156, `GhidraCompanionDsym.ts` 145, `GhidraAnalyzerOptions.ts` 130, `GhidraMachoEntryHint.ts` 122, `GhidraPeProfile.ts` 100, `GhidraExecutableHeader.ts` 97, `GhidraDisabledAnalyzers.ts` 68, small checks files |
| **E. Error taxonomy, diagnostics, admission** | **2,738** | `GhidraSessionErrorProjection.ts` 1,414, `GhidraSessionError.ts` 867, `GhidraDiagnostics.ts` 308, `GhidraAdmission*.ts` 149 |
| **F. Checkpoint, project snapshot, file artifacts, history** | **1,614** | `GhidraCheckpoint.ts` 677, `GhidraTargetSnapshot.ts` 324, `GhidraProjectSnapshot.ts` 304, `GhidraFileArtifacts.ts` 259, `GhidraProjectHistory.ts` 50 |
| **G. Extension framework (NativeAOT adapter)** | **463** | `extensions/GhidraExtensions.ts` 274, `NativeAotReport.ts` 121, others |
| Total | 24,447 | (25,065 including fixtures; 32,183 more in `*.test.ts`) |

Reading of the split (INFERRED): of 24.4K, only class A (10.1K) is the live "talk to Ghidra" path, and even A contains extreme hardening (request size limits, stream cancellation, cgroup memory evidence, `GhidraClient.ts #withMemoryCgroupEvidence` `:2018`). Classes B, C, E, F, G (about 11.4K) are not needed to open a binary, analyze it and query it. D (2.9K) mixes essential language selection with REA's provenance attestation of the loaded image.

### 2.2 Java bridge: 11,231 lines

Files (VERIFIED line counts): `ReaGhidraBridge.java` 8,750; `ReaGhidraRiscvCallingConvention.java` 762; `ReaGhidraPrepareElfLoad.java` 308; `ReaGhidraNoReturnFix.java` 262; `ReaGhidraAnalyzerOptions.java` 219; `ReaGhidraPrepareDol.java` 184; `ReaGhidraMipsSoftFloat.java` 165; `ReaGhidraApplySeeds.java` 140; `ReaGhidraExtensions.java` 112; `ReaGhidraAnalysisOptions.java` 109; `ReaGhidraXtensaCall0.java` 74; `ReaGhidraPrepareRaw.java` 67; `ReaGhidraPrepareCom.java` 67; `ReaGhidraBundleActivator.java` 12.

The main file has 399 method-like declarations; I bucketed it by method line ranges (ranges are VERIFIED method starts; bucket assignment is INFERRED and approximate to about +/-150 lines):

| Class | Lines | Where in `ReaGhidraBridge.java` |
|---|---:|---|
| **Protocol, session, validation** (descriptor, socket server, auth, request parse, dispatch, error writer, limits) | ~1,380 | `1-130` imports/consts, `159-730` bootstrap/serve/dispatch (`dispatchAndWrite` `:615`, `handleRequest` `:644`), `8094-8750` parsers/records |
| **Essential read operations** | ~3,470 | inventory `listNames/listProcedures/listStrings/search` `4063-4780` (717); decompile + decompile cache and 8-worker read-ahead `1605-1785`, `6084-6370` (`DECOMPILE_AHEAD_WORKERS = 8` `:252`); asm/callers/callees/info/references/xrefs/data-type/instruction inspection `1786-2290` (504); read/search bytes, instruction search, load-image inspect, file offset `731-1600` (870); helpers (address parsing, matchers, rendering) `6820-7185`, `7545-8094` (915) |
| **Deep function dossier** (`analyze_function`: value flow, API-boundary inference, jump-table recovery incl. AArch64 relative tables, no-return/terminal-call inference, call coverage) | ~2,160 | `3453-3860`, `4778-6084`, `6370-6820` |
| **Write operations** (`annotate_native_function`, `define_native_data_types` incl. a hand-rolled C-token validator layered on Ghidra's `CParser`, `set_address_name(s)`) | ~1,365 | `2292-3453`, `3858-4062` |
| **Swift string-literal recovery** | ~360 | `7187-7545` |
| Other bridge files: exotic arch preparation | 1,627 | RISC-V CC 762, ELF load prep 308, DOL 184, MIPS soft float 165, Xtensa 74, raw 67, COM 67 |
| Other bridge files: generic analysis options, seeds, extensions | 592 | `AnalyzerOptions` 219, `AnalysisOptions` 109, `ApplySeeds` 140, `Extensions` 112, activator 12 |
| Other bridge files: x86 no-return fix (workaround for Ghidra mislabeling returning imports as no-return, non-Windows only) | 262 | `ReaGhidraNoReturnFix.java` (`:20-60`) |
| Total | 11,231 | |

**Essential per your definition (open, analyze, list functions, decompile, xrefs, strings, types):** about 3.5K (read ops) + ~1.4K for the types/names write path if parity for `define_native_data_types` is required = roughly 4.9K of 11.2K Java, and about 10K of 24.4K TS. The rest is quality/hardening/format breadth. Combined: roughly 15K of 35.7K Ghidra-adapter lines (about 42%) are on the open/analyze/list/decompile/xrefs/strings/types path, but note this is lines in REA's *current style*, not a rebuild estimate.

### 2.3 Can pyghidra replace the bridge?

Facts from REA (VERIFIED): REA deliberately does not use PyGhidra: "The adapter uses the packaged Java `HeadlessScript`; Python and PyGhidra are not prerequisites" (`docs/providers/windows-ghidra-p0.md:63`). The only repo hits for "pyghidra" are that sentence and unrelated `copyGhidraRegularFile` substrings.

Assessment (INFERRED, plus my general knowledge of PyGhidra, which I could not verify in this repo or offline): PyGhidra is Ghidra's official Python 3 binding (ships in the Ghidra distribution, uses JPype, starts the JVM in-process, `pyghidra.open_program(...)` with analysis). It exposes the same Java API surface REA calls (`DecompInterface`, `FunctionManager`, `ReferenceManager`, `DataTypeManager`, `CParser`, `HighFunction`), so **every operation in sections 2.2's "essential" and "write" buckets could be re-implemented in Python**, and `analyze_function`'s dossier could be re-implemented too (it uses only the Ghidra Java APIs, e.g. `SymbolicPropogator`, `HighFunction`, `PcodeOp`, imports at Java `:73-153`). Likely result: the 4.9K essential Java collapses to perhaps 0.8-1.5K Python (INFERRED, guess based on typical size of Ghidra scripts), and the whole 11.2K Java to 2-4K if exotic-arch preparation is kept.

What REA's approach gives that PyGhidra would not give for free:
1. **No Python/JPype dependency chain.** The bridge is compiled by Ghidra itself; the only prerequisites are Ghidra + JDK. For a bank this removes a third runtime to approve and patch (VERIFIED as REA's stated reason, `windows-ghidra-p0.md:63`; the "why" beyond that is INFERRED).
2. **Process isolation and killability.** `analyzeHeadless` is its own process group (Job Object on Windows) that REA can kill when a decompile hangs or the JVM exhausts its stack (`StackOverflowError` branch, Java `serveRequests`). PyGhidra would run the JVM inside the Python process, so you would still need a supervised child process (so the Node-to-bridge socket stays) (INFERRED).
3. **Ghidra's own script/OSGi loader and headless pre/post-script ordering** for exotic profile preparation (`-preScript` for COM/raw, `-postScript` for no-return, MIPS, Xtensa, RISC-V; `GhidraLauncher.ts:1127-1230`). PyGhidra can do all of this, but it means re-engineering the sequencing (INFERRED).
4. **Java-thread parallel decompile read-ahead** (8 daemon workers, `ReaGhidraBridge.java:252`). JPype releases the GIL for Java calls, so this is possible from Python but not free (INFERRED).
5. Strict typed Java compile-time checking against the Ghidra API version. Note the cost: it already caused a hard version pin (12.1 refused because of one API signature change, `installation.md:1384`).

What PyGhidra would give: smaller code, Python scripting for the bank's own analysts, and a more direct path to ad-hoc queries. It would not change licensing: Ghidra itself is Apache-2.0 either way (general knowledge, not verified here).

Bottom line: yes, technically replaceable. The Java bridge's size comes mostly from REA's evidence-grade validation and optional dossier/write features, not from the amount of Ghidra API needed. A rebuild could use PyGhidra (small, one extra runtime) or Java (no extra runtime) and either would be about 1/4 to 1/3 the current Java size for the essential set.

---------------------------------------------------------------------------

## 3. Native static parsing (`src/native`, `src/domain/{native,pe,windows,linux}`)

### 3.1 What these directories actually are

- `src/native` is **56,007 src / 50,198 test lines** (255 files). It is **not** the Ghidra layer. Breakdown of non-test src (VERIFIED by `wc -l` per subdir): `elf/` 10,518; `pe/` 5,218; `hardening/` 2,643; `initializers/` 3,119; `dwarf/` 2,537; `pwntools/` 2,121; `windows/` (LNK parser) 1,733; `apple/` 3,194; `parsers/` 1,231; `pwndbg/` 471; `toolchain/` 496; and **14,694 in top-level files**, of which about 10.9K is Apple/Mach-O/macOS (ObjC/Swift dispatch metadata, `NativeMacOSProvider.ts` 1,592, `LldbCallTracer.ts` 1,645, `MachoBinaryProjection.ts`, plist handling) and about 1.2K is UI automation helpers, 1.6K Windows process sampling.
- `src/domain/native` is 24,934 src / 11,035 test: schemas, Zod contracts and decoders for those parsers (the "domain" half). E.g. `nativeAotPe.ts` 1,890, `nativeExportParser.ts` 1,445, `elfPointerRelocations.ts` 1,359, `nativeToolchain.ts` 942, `windowsProcessSampling.ts` 751, `objcSwiftMetadata.ts` 682.
- `src/domain/pe` is 1,195 src: PE resource tree layout and inventory (`peResourceInventory.ts` 507, `peResourceLayout.ts` 321).
- `src/domain/windows` is 2,343 src and `src/domain/linux` is 3,375 src. **These are forensics, not binary analysis**: NTFS `$MFT` and USN journal (`ntfsMft.ts` 1,006), Prefetch (`prefetchFormat.ts`), LNK header; and systemd journal, Kubernetes audit logs, auditd, utmp (`src/domain/linux/*.ts`, VERIFIED by file headers). Likely belongs to another analyst's scope but counted in your list.

### 3.2 What is hand-written (VERIFIED: no parser dependency in `package.json`)

Dependencies are limited to utility libs (`zod`, `plist`, `@zip.js/zip.js`, `@napi-rs/lzma`, `evmole`, `openpgp`, `@xmldom/xmldom`, `ws`, ...). There is no PE, ELF, Mach-O, DWARF or disassembler library. So all of the following is REA code:

**PE** (`src/native/pe`, `src/domain/native/pe*.ts`, `src/domain/pe`; about 5.2K + 2.1K + 1.2K = 8.5K src, plus `nativeAotPe*.ts` 2.1K): header/section layout (`peImage.ts` 463), imports + delay-load + pefile-compatible imphash and ordinal-name table (`PeImportParser.ts` 654, `pefileImphash.ts`, `pefileOrdinalNames.ts` 713), exports incl. forwarders and ordinals (`nativeExportParser.ts`), resources (type/name/language tree, payload ranges, icon groups), Authenticode `WIN_CERTIFICATE`/PKCS#7 with a hand-written ASN.1 DER reader (`PeCertificateAsn1.ts` 901; explicitly does **not** verify signatures or chains, `PeCertificateParser.ts:108`), load config (CFG/SEH/guard tables, `PeLoadConfigParser.ts` 540), overlay (`PeOverlayParser.ts`), x64 unwind/exception ranges (`PeUnwindRangesParser.ts` 551), NativeAOT ReadyToRun metadata.
**ELF** (`src/native/elf` 10.5K + `hardening/ElfHardening.ts` 1,483 + `initializers/Elf*` ~1.7K + `domain/native/elf*` ~4.9K): dependencies/DT_NEEDED/RPATH/versions (`ElfDependencyParser.ts` 1,985), unwind tables `.eh_frame`/`.eh_frame_hdr` (`ElfUnwindTables.ts` 2,101), notes (build-id, GNU property, FDO; `ElfNoteParser.ts` 1,496), debug link / build-id / compressed debug sections, pointer relocations, dynamic exports (DT_HASH/GNU_HASH), kernel modules (`.ko`, `KernelModuleParser.ts` 1,570) and kernel build config (`KernelBuildConfig.ts` 1,095), init/fini arrays and constructors.
**Mach-O and Apple** (about 16K): load commands, function starts, hardening, fat/universal slice selection, signature, ObjC/Swift dispatch metadata, IPS crash reports, plist, bundle anatomy, Image4. Needs host tools (`codesign`, `lipo`, `plutil`, `swift-demangle`, `vtool`) for some.
**DWARF** (about 3K): unit headers and sections, not line programs or full DIE trees (INFERRED from names `DwarfUnitParser`, `DwarfSections`).
**Other**: Windows LNK shortcut parser (1,480), UniFFI library metadata, firmware ROM/image headers (out of this analyst's scope).

### 3.3 Full list of native analysis capabilities (MCP tools, VERIFIED from `src/contracts/native/binaryDiagnosticsToolContracts.ts` and `nativeToolContracts.ts`)

Static, no engine needed (execute no target):
- `inspect_binary_hardening` (ELF: `pie`, `nx`, `relro`, `stack_protector`, `fortify`, `cet_ibt_shstk`, `aarch64_bti_pac`, `rpath`, `runpath`, `stripped`; PE: `dynamic_base`, `high_entropy_va`, `nx_compat`, `force_integrity`, `no_seh`, `guard_cf`, `cfg_instrumented`, `authenticode_present`, `debug_record_present`; Mach-O: `pie`, `allow_stack_execution`, `no_heap_execution`, `restrict_segment`, `code_signature_present`, `encrypted`, `arm64e`, `stack_protector`, `hardened_runtime`; states enabled/disabled/partial/unknown/not_applicable; `binaryHardening.ts:68-111`)
- `inspect_pe_imports`, `inspect_pe_resources`, `inspect_pe_certificates`, `inspect_pe_load_config`, `inspect_pe_overlay`, `inspect_pe_unwind_ranges`, `inspect_native_exports` (PE and ELF)
- `inspect_elf_dependencies`, `inspect_elf_notes`, `inspect_elf_debug_link`, `inspect_elf_unwind_ranges`, `inspect_kernel_module`, `inspect_kernel_build_config`
- `inspect_macho` (via host tools), `inspect_macho_function_starts`, `inspect_signature`, `inspect_plist`, `list_architectures`, `demangle_swift`, `inspect_apple_ips`
- `inspect_dwarf_units`, `identify_native_toolchain`, `inspect_native_initializers`, `inspect_binary_layout`, `inspect_byte_entropy`, `inspect_file_strings`, `inspect_windows_shortcut`, `inspect_uniffi_library`, `inspect_devicetree`, `inspect_recorded_crash` (core files via pwndbg/pwntools), firmware helpers (`inspect_firmware_*`, `inspect_esp_nvs`)
- Format helpers elsewhere: Go build info, IL2CPP metadata, EVM, WASM (wabt), BEAM, LabVIEW RSRC (section 1.9)
- Not present: **Rich header** (no hits for "rich header"/"richHeader" in `src`), TLS callbacks (no hits for `tls_callbacks`), signature chain verification (explicitly disclaimed).

Runtime/effectful (not execution-free; see section 4): `observe_native_calls` (LLDB), `observe_native_ui`, `capture_native_ui_scenario`, `sample_windows_process` (read-only sampling of an already running PID, no injection, `nativeToolContracts.ts:~195`), `inspect_with_objdump` and `execute_rizin_command` (launch external tools).

---------------------------------------------------------------------------

## 4. Frida and dynamic analysis, and the "no target execution" policy

### 4.1 What exists (VERIFIED)

| Capability | Tools | Execution/mutation flags | Size (src/test) |
|---|---|---|---|
| Frida | 9 tools (1.7) | `start_frida_session`: `mutatesTarget`, `launchesProcess`, `accessesNetwork`, `idempotent:false` (`fridaToolContracts.ts:156-163`) | 2,253 / 2,363 |
| GDB | 4 tools | `gdb_console` unrestricted (shell, files, network) | 2,704 / 0 |
| Rizin debug | 4 tools | `rizin_debug_command` unrestricted (plugins/shell/files/network) | ~2,400 total rizin / 43 |
| Rizin static | `execute_rizin_command` | `executesForeignCode`, `mutatesTarget`, `writesFilesystem`, `mayDiscardData` (`reverseEngineeringToolContracts.ts:48-59`) | in `src/rizin` |
| LLDB tracer (macOS) | `observe_native_calls` | launches the Mach-O, kills at event/time limit | 1,645 TS + 954 Py |
| Cutter | `cutter_command` | arbitrary Rizin command in a GUI | 2,089 + 1,384 Py |
| Windows process sampling | `sample_windows_process` | read-only by PID, no injection | ~1.6K + C++ addon |

### 4.2 Safety rules (VERIFIED)

- The "no execution" statement is **per workflow**, repeated across docs (for example `docs/guides/native/...`, `docs/binary-hardening.md:5`, `docs/kuna-provider.md:5`, "does not execute the image..."). It is not a global invariant.
- `CONTRIBUTING.md:186-191`: runtime investigation "needs explicit boundaries": launching or attaching to a process, injecting, running scripts, changing memory or registers require review of "target selection, execution and mutation authority, provenance, resource limits, cancellation, and cleanup". "General Frida or debugger support is not inherently read-only." `CONTRIBUTING.md:225-232`: new provider or capability involving target execution, injection or mutation needs an explicit maintainer scope decision first; unresolved boundaries fail closed.
- Excluded by policy (`CONTRIBUTING.md:196-199`): packer/VM defeat workflows, anti-debug evasion, DRM/license/anti-cheat bypass, exploit payload automation.
- Per-tool effect flags (`src/contracts/toolEffects.ts:21-35`: `mutatesTarget, mutatesSession, writesFilesystem, launchesProcess, accessesNetwork, changesUiState, mayDiscardData, executesForeignCode, mutatesDevice`) feed MCP annotations and a **destructive tool baseline** (`src/contracts/destructiveTools.baseline.json`: includes `cutter_command`, `execute_rizin_command`, `gdb_console`, `instrument_with_frida`, `load_frida_script`, `observe_native_calls`, `rizin_debug_command`, ...).
- Even "static" native tools set `launchesProcess: true` (`nativeEvidenceEffects`, `toolEffects.ts:38-41`) because they shell out to `lipo`, `codesign`, etc.
- Frida specifics (`docs/guides/runtime/frida-instrumentation.md`): spawn starts paused so scripts load first; **REA never kills the target** (closing detaches, resumes a paused spawn only after instrumentation cleanup is confirmed); script source is not stored in Evidence (path + SHA-256 only); auth tokens excluded from Evidence; message capture budgets (default 16 MiB per session); scripts run with the target process's own authority; local device lookup 1,000 ms.
- GDB: close detaches only with a verified output TTY and never kills attached/remote targets (`gdbToolContracts.ts:132`). A debug session retires any active binary-analysis session in a shared server (e.g. Ghidra must be closed first, `gdbToolContracts.ts:67`).

Rebuild note (INFERRED): for a bank, dynamic tooling is the area most worth leaving out of v1 or placing behind a separate policy gate. It is about 13K src lines of REA code (frida 2.3K + gdb 2.7K + rizin 2.4K + cutter 3.5K + lldb 2.6K) plus the safety design, and the "never kills target / detach only with verified TTY" semantics are intricate.

---------------------------------------------------------------------------

## 5. Rebuild difficulty and bank relevance

Difficulty is INFERRED from what the code does, not measured. "Relevance" assumes a bank maintaining legacy enterprise Windows and Linux applications (native x86/x64 PE and ELF, some .NET/Java which belong to other analysts).

| Component | Rebuild difficulty | Why | Bank relevance |
|---|---|---|---|
| **Ghidra provider (core ops)** | **Medium** | Protocol is simple JSON-lines; the work is robust process ownership, cancellation, a decompile cache, and error mapping. 32 ops, ~15K current lines for the essential path, plausibly 3-6K in a lean rebuild | **Highest**: free, runs on Linux/macOS, Windows P0 limited (PE only, read-only, no ELF) |
| Ghidra exotic profiles (MIPS, RISC-V, Xtensa, PPC/DOL, COM/DOS, PSP, NativeAOT) | Medium-High each (needs real binaries and per-arch Ghidra quirks, 33 verify lanes) | | **Low** for a Windows/Linux x86 shop; drop unless embedded/firmware work |
| Ghidra install/JDK discovery | Low | Just `GHIDRA_INSTALL_DIR` and `JAVA_HOME` checks | Needed in simpler form; bank can pin one Ghidra + JDK in an image |
| Ghidra `analyze_function` dossier | High | 2.2K Java of jump-table/value-flow/no-return logic | Nice-to-have; replace with decompile + xrefs + callers/callees first |
| Ghidra write ops (annotate, define types) | Medium | CParser plus extensive validation (~1.4K Java) | Useful for analyst workflow, but optional for read-only parity |
| IDA adapter | Low-Medium | It is an MCP client and a 365-line Python query script; difficulty is dependence on third-party MCP servers that change | **High** if the bank holds IDA licenses; REA reuses upstream MCP, so a rebuild can simply speak MCP |
| Hopper | Medium | GUI automation via Python on Hopper's thread, Xvfb/namespace launch on Linux | **Low**: commercial, no Windows, GUI-bound |
| Kuna | Low-Medium | CLI wrapper plus cache; most of the 11.9K lines is cache/identity machinery | Low-Medium: young third-party tool, Linux/macOS only |
| Cutter / Rizin | Low | Raw command passthrough | Low |
| GDB (MI) | Medium | MI parsing plus the detach/TTY safety semantics | **High for Linux apps** if dynamic analysis is allowed; policy review needed |
| Frida | Medium | Bindings are easy, lifecycle/cleanup/safety is the cost | Medium; policy-sensitive for a bank |
| LLDB tracer, macOS Swift UI helper, Mach-O/ObjC/Swift/IPS/Image4/plist (~16K) | Medium-High | Apple host tools and metadata decoders | **None** for Windows/Linux |
| PE parsers (imports, exports, resources, certs, load config, overlay, unwind, hardening) | Medium (each parser Low-Medium; correctness against malformed input is the cost) | Hand-written today (about 8.5K src); a lib (LIEF/`object`/goblin/pelite or `pefile`) could replace much of it (INFERRED, unverified) | **High** (Windows bank apps) |
| ELF parsers (dependencies, notes, unwind, debug link, kernel module, hardening, exports) | Medium | About 17K src hand-written; `.eh_frame`, notes, kernel modules are niche | **High** for deps/hardening/exports/notes; **Low** for kernel module/build config/unwind unless needed |
| Windows native addon (C++ 4.5K: process ownership, DACL, Job Object, UI Automation, process sampling) | High | Needed for REA's own safety model on Windows | Medium: only if running REA itself on Windows |
| Forensics parsers (`domain/windows`, `domain/linux`, 5.7K) | Low-Medium each | Not binary analysis | Possibly useful for incident work, optional |
| IL2CPP, Go, EVM, WASM, BEAM, LabVIEW (~14K) | Low-Medium each | Independent static readers | **Low** (not typical bank legacy stack) except Go build info |

Shared infrastructure not counted here but required by all providers (INFERRED from imports): `src/process` (owned process groups, Windows Job Objects, `JsonLineBridgeReader`), `src/resources` (artifact scope/cleanup leases), Evidence/zod contract layers, `src/providers`. These are outside this brief but dominate rebuild cost.

---------------------------------------------------------------------------

## 6. UNVERIFIED / could not determine

- **Nothing was run.** No real Ghidra, IDA, Hopper, Kuna, GDB or Frida was exercised; all behaviour is from source/docs. I could not check that `npm run verify:*` lanes pass.
- **Java bucket boundaries** (section 2.2) are approximate (about +/-150 lines per bucket) because the bridge mixes concerns inside shared helpers. Method start lines are exact; I did not read all 8,750 lines.
- **TS file classification** (section 2.1) is by filename and header reading; I did not read every file. Totals add exactly to the measured 24,447.
- **PyGhidra** claims about its API, packaging and JPype behaviour come from general knowledge, not from this repo. I did not check which Ghidra release first bundled it or whether Ghidra 12.2 still supports a Jython path.
- **Hopper Linux private-display flow** (`BridgeLauncher.ts` `unshare`/X11 mount namespace, `LinuxHopperLauncherVerification`) was only skimmed.
- **Cutter plugin protocol and Windows native addon** (4.5K lines C++) read only at header level.
- **Whether a Rich header or TLS callback parser exists elsewhere** is based on grep with no hits in `src`; other spellings could exist.
- **Parity claims for third-party-backed tools** (wabt, evmole, kuna) depend on those upstream versions.
- **Line counts**: include all `.ts/.java/.py/.swift/.cs` under each directory except where stated; "test" means `*.test.ts`, `test_*.py` and `tests/` paths. C++ (`native/windows`) counted separately (4,459 lines). `scripts/verify-real-ghidra-*.mjs` = 18,639 lines.
- **Git history**: the clone is shallow, so I did not assess churn or which areas are actively changing.
