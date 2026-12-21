# Validation 07b: tool triage, artifact / managed / rest (158 tools)

Date: 2026-12-21. Scope: the 16 families other than session, native, direct, enhanced. Source of truth for names:
`/home/user/morluto/rea/src/contracts/toolContracts.ts` (family membership in `toolFamilies.ts`), cross-checked with
Appendix A of `deep-dive/01-core-server-tools.md`. Read-only: no git run, nothing under `/home/user/morluto` modified, no tool executed.
Method: for each tool I read the contract description and the backing provider/service (paths cited as `contracts/...` or `src/...`),
and used validation reports 02 and 03 where a tool was actually run. Tools marked "unvalidated" were not run by anyone.

## 0. Count check

Rows in table: **158**. Family counts: artifact 36, managed 9, firmware 2, uefi 3, android 6, apktool 2, jvm 2, jeb 4, adb 24,
pcap 2, flutter 2, frida 9, browser 12, electron 6, javascript-runtime 2, application 37 = 158.
The other families (session 25, native 51, direct 43, enhanced 16 = 135) plus 158 = **293**, matching the registry total. No mismatch.

Class legend: UNIQUE = hard to replicate with plain tools; WRAPPER = convenience over an engine; REPLACEABLE = a better plain tool exists;
PLUMBING = session/evidence/paging/setup; OUT-OF-SCOPE = mobile, Apple, firmware, ROM, desktop capture, etc.
"Output risk" is small/large/unbounded for the retained evidence a call can produce (delivered summaries are budgeted; see 02 #8).
Policy for verdicts: REPLACE-WITH-WRAPPER only where REA's own implementation is demonstrably weaker than a plain engine; tools that are already thin wrappers stay KEEP-AS-IS; DROP = remove from the bank build (out of wave 1, or replaceable with no loss).

## 1. Table (one row per tool)

| # | tool | family | class | wave1 | external binaries | executes target | output risk | verdict | evidence / reason |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `inspect_artifact` | artifact | UNIQUE | YES | none (pure TS readers) | no | large | KEEP-AND-IMPROVE | Typed, hashed, budget-bounded inventory over ~100 formats (PE/ELF/.NET bundle/JAR-WAR-EAR/ASAR/PyInstaller/SEA/tar); no reader for MSI/CAB/OLE/NSIS/InstallShield/RPM/7z (grep 0 hits); nested non-ASAR archives recorded only (ArtifactProviderMetadata.ts:31) [`contracts/artifactToolContracts.ts:132`] |
| 2 | `extract_artifact` | artifact | WRAPPER | YES | none | no | small | KEEP-AS-IS | Safe extraction to absent dir, rejects traversal/symlink, never overwrites, jar_class selector (artifactToolContracts.ts:145); nested archives copied not unpacked [`contracts/artifactToolContracts.ts:145`] |
| 3 | `inspect_jvm_members` | artifact | REPLACEABLE | YES | none | no | small | REPLACE-WITH-WRAPPER | Own class-file reader; no const-pool strings, no disassembly, hex bytes only (02 sec7 #6); `javap -c -p -constants` strictly richer [`contracts/artifactToolContracts.ts:152`] |
| 4 | `decode_interface_builder` | artifact | OUT-OF-SCOPE | NO | none | no | large | DROP | Apple-only (artifacts/apple/*); note shared Apple code is entangled with PE/Ghidra paths (GAPS sec1) [`contracts/artifactToolContracts.ts:158`] |
| 5 | `inspect_keyed_archive` | artifact | OUT-OF-SCOPE | NO | none | no | small | DROP | Apple-only (artifacts/apple/*); note shared Apple code is entangled with PE/Ghidra paths (GAPS sec1) [`contracts/artifactToolContracts.ts:175`] |
| 6 | `inspect_asset_catalog` | artifact | OUT-OF-SCOPE | NO | macOS assetutil | no | small | DROP | Apple-only; unavailable off macOS (ArtifactProviderMetadata.ts:40) [`contracts/artifactToolContracts.ts:181`] |
| 7 | `trace_dylib_resolution` | artifact | OUT-OF-SCOPE | NO | none | no | small | DROP | Apple-only (artifacts/apple/*); note shared Apple code is entangled with PE/Ghidra paths (GAPS sec1) [`contracts/artifactToolContracts.ts:187`] |
| 8 | `audit_release_exposure` | artifact | REPLACEABLE | YES | none | no | small | REPLACE-WITH-WRAPPER | 10 credential regexes only, no JDBC/conn-string rule (releaseExposureCredentialMarkers.ts:1-20); silently skips text >256 KiB, maps >1 MiB (releaseExposure.ts:30-35; 03 #3: 1/2 secrets); gitleaks/trufflehog + grep better; keep `unknown` semantics [`contracts/releaseExposureToolContracts.ts:11`] |
| 9 | `inspect_desktop_application` | artifact | WRAPPER | YES | none | no | small | KEEP-AND-IMPROVE | Heuristic triage of installed app dir: .NET/Unity/Unreal/Godot/GameMaker/Electron, Qt/SDL/MSVC markers (desktopApplicationToolContracts.ts:19); no Java/Delphi/VB6/PowerBuilder; not validated [`contracts/desktopApplicationToolContracts.ts:13`] |
| 10 | `inspect_evm_interface` | artifact | OUT-OF-SCOPE | NO | none (EVMole WASM npm) | no | small | DROP | Blockchain bytecode [`contracts/evm/evmToolContracts.ts:20`] |
| 11 | `verify_solidity_metadata` | artifact | OUT-OF-SCOPE | NO | none | no | small | DROP | Blockchain [`contracts/evm/solidityMetadataToolContracts.ts:10`] |
| 12 | `inspect_go_binary` | artifact | REPLACEABLE | MAYBE | none | no | small | DROP | Reads Go buildinfo; `go version -m` equivalent; Go rare in bank legacy [`contracts/go/goToolContracts.ts:12`] |
| 13 | `inspect_il2cpp_metadata` | artifact | OUT-OF-SCOPE | NO | none | no | large | DROP | Unity IL2CPP games [`contracts/il2cpp/il2cppToolContracts.ts:12`] |
| 14 | `inspect_model_artifact` | artifact | OUT-OF-SCOPE | NO | none | no | small | DROP | GGUF/safetensors/pickle ML files [`contracts/model/modelToolContracts.ts:13`] |
| 15 | `inspect_gpu_code_objects` | artifact | OUT-OF-SCOPE | NO | none | no | large | DROP | CUDA/HIP code objects [`contracts/gpu/gpuToolContracts.ts:15`] |
| 16 | `inspect_rust_binary` | artifact | REPLACEABLE | NO | none | no | small | DROP | cargo-auditable dep list; `cargo audit bin` equivalent [`contracts/rust/rustToolContracts.ts:14`] |
| 17 | `inspect_labview_artifact` | artifact | OUT-OF-SCOPE | NO | none | no | small | DROP | LabVIEW VI [`contracts/labview/labviewToolContracts.ts:15`] |
| 18 | `inspect_python_pyc` | artifact | REPLACEABLE | MAYBE | none | no | large | DROP | Headers+code objects, no source recovery; python `dis`/pycdc cover; defer [`contracts/python/pythonPycToolContracts.ts:29`] |
| 19 | `inspect_deb_package` | artifact | REPLACEABLE | MAYBE | none (own xz decoder) | no | small | DROP | `dpkg-deb -I/-c` equivalent; bank Linux estates are mostly RPM, which has no reader [`contracts/deb/debPackageToolContracts.ts:15`] |
| 20 | `inspect_nuget_nupkg` | artifact | WRAPPER | YES | none | no | small | KEEP-AS-IS | Zip+nuspec inventory; ran OK on Humanizer.nupkg (02 sec3); .NET dependency inventory [`contracts/nuget/nupkgToolContracts.ts:15`] |
| 21 | `inspect_python_wheel` | artifact | REPLACEABLE | NO | none | no | small | DROP | zip+METADATA; unzip equivalent [`contracts/python/pythonWheelToolContracts.ts:15`] |
| 22 | `inspect_vsix_package` | artifact | OUT-OF-SCOPE | NO | none | no | small | DROP | VS Code extensions [`contracts/vsix/vsixPackageToolContracts.ts:15`] |
| 23 | `inspect_baml` | artifact | UNIQUE | MAYBE | none | no | large | KEEP-AS-IS | Pure-TS WPF BAML decoder to element tree/bindings/x:Name (bamlToolContracts.ts:21); WPF thick clients; ILSpy GUI has a BAML decompiler, ilspycmd support not verified; not validated [`contracts/managed/bamlToolContracts.ts:15`] |
| 24 | `inspect_oci_image_layout` | artifact | REPLACEABLE | MAYBE | none | no | small | DROP | index.json/blob listing; skopeo/jq/tar equivalent [`contracts/oci/ociImageLayoutToolContracts.ts:15`] |
| 25 | `inspect_yara_matches` | artifact | WRAPPER | MAYBE | yara (REA_YARA_COMMAND) | no (scans bytes) | small | KEEP-AS-IS | Thin supervised wrapper around yara CLI; keep as exemplar of generic external-tool provider (YaraMatchesProvider.ts) [`contracts/yara/yaraToolContracts.ts:11`] |
| 26 | `inspect_erlang_beam` | artifact | OUT-OF-SCOPE | NO | none | no | small | DROP | Erlang [`contracts/erlang/beamToolContracts.ts:29`] |
| 27 | `inspect_v8_code_cache` | artifact | OUT-OF-SCOPE | NO | none | no | small | DROP | bytenode caches [`contracts/v8/v8CodeCacheToolContracts.ts:11`] |
| 28 | `inspect_maven_gradle_metadata` | artifact | WRAPPER | YES | none | no | small | KEEP-AS-IS | Static pom.xml/.module parse, no dependency resolution (contract: 'without running Maven'), so no transitive tree; useful Java dependency inventory [`contracts/java/mavenGradleMetadataToolContracts.ts:11`] |
| 29 | `inspect_wasm_artifact` | artifact | WRAPPER | NO | wabt 1.0.42 (REA_WABT_BIN_DIRECTORY) | no | large | DROP | WebAssembly [`contracts/wasm/wasmToolContracts.ts:20`] |
| 30 | `compare_wasm_interfaces` | artifact | OUT-OF-SCOPE | NO | none | no | small | DROP | WebAssembly [`contracts/wasm/wasmComparisonContracts.ts:59`] |
| 31 | `inspect_apk_signature` | artifact | OUT-OF-SCOPE | NO | none | no | small | DROP | Android APK signing [`contracts/apkSignature/apkSignatureToolContracts.ts:13`] |
| 32 | `inspect_sqlite_database` | artifact | REPLACEABLE | MAYBE | none (node:sqlite, needs Node>=24) | no | small | REPLACE-WITH-WRAPPER | No arbitrary SQL/WHERE/ORDER BY; unavailable on Node 22 (SqliteDatabaseInspection.ts:2; contract line 27); `sqlite3 -readonly` on a copy is more powerful [`contracts/sqlite/sqliteToolContracts.ts:15`] |
| 33 | `inspect_packet_fields` | artifact | REPLACEABLE | MAYBE | tshark | no | large | DROP | Lists tshark field registry; `tshark -G fields` [`contracts/captures/captureToolContracts.ts:14`] |
| 34 | `inspect_packet_capture` | artifact | WRAPPER | MAYBE | tshark (REA_TSHARK_COMMAND) | no | large | KEEP-AS-IS | Field extraction with display filter, decode-as, supervised/prlimit'd tshark; useful for protocol traces (ISO 8583 etc.) but tshark does the work [`contracts/captures/captureToolContracts.ts:39`] |
| 35 | `inspect_signal_decoders` | artifact | OUT-OF-SCOPE | NO | sigrok | no | small | DROP | Logic analyser [`contracts/signals/signalToolContracts.ts:14`] |
| 36 | `decode_signal_recording` | artifact | OUT-OF-SCOPE | NO | sigrok | no | large | DROP | Logic analyser [`contracts/signals/signalToolContracts.ts:39`] |
| 37 | `inspect_managed_artifact` | managed | WRAPPER | YES | none | no | large | KEEP-AND-IMPROVE | Hand-written ECMA-335 reader (dotnet/*.ts ~8K lines): identity, MVID, digests, TFM; correct in 02 #1 but reports x86 for AnyCPU; ilspycmd/S.R.Metadata could supply the facts, REA adds evidence form [`contracts/managed/managedToolContracts.ts:60`] |
| 38 | `inspect_managed_members` | managed | REPLACEABLE | YES | none | no | unbounded | KEEP-AND-IMPROVE | Tokenised CIL tuples + sha256 triples: 32-37 KB/type, 8.4 MB for 308 KB assembly, default returns no members (02 #2,#8); ilspycmd gives 2.3 KB C#. Keep only as hash/token anchor for compare/import; add ilspycmd beside it [`contracts/managed/managedToolContracts.ts:82`] |
| 39 | `inspect_managed_native_boundaries` | managed | WRAPPER | YES | none | no | small | KEEP-AS-IS | Lists ModuleRef/ImplMap P/Invoke declarations; ran on sample with none (02 sec8, not meaningful); .NET->native DLL boundary is common in banks [`contracts/managed/managedToolContracts.ts:114`] |
| 40 | `recover_protobuf_descriptors` | managed | UNIQUE | MAYBE | none | no | small | KEEP-AS-IS | Decodes embedded base64 FileDescriptorProtos from Google.Protobuf reflection ctors into a FileDescriptorSet (protobufDescriptorToolContracts.ts:21); gRPC .NET services; not validated [`contracts/managed/protobufDescriptorToolContracts.ts:15`] |
| 41 | `inventory_managed_features` | managed | UNIQUE | YES | none | no | small | KEEP-AS-IS | Enums with values, constants passed to enum-typed params, GUID literals with sites; 'best managed tool' (02 #3); limit: direct constants only, member null for foreign enums [`contracts/managed/managedFeatureInventoryToolContracts.ts:15`] |
| 42 | `compare_managed_members` | managed | UNIQUE | YES | none | no | large | KEEP-AND-IMPROVE | Identity-locked method diff, unknown-not-guess; found exactly 2 changed methods, 0 false positives, but does not compare constants and says where not what (02 #5; managedMemberComparisonCoverage.ts:282) [`contracts/managed/managedWorkflowToolContracts.ts:36`] |
| 43 | `verify_managed_native_boundaries` | managed | UNIQUE | YES | none | no | small | KEEP-AS-IS | Joins managed P/Invoke declarations to authenticated native export Evidence with verified/inferred/contradicted/unresolved states (managedWorkflowToolContracts.ts:59); no plain equivalent; needs native Evidence input; NOT RUN in validation [`contracts/managed/managedWorkflowToolContracts.ts:52`] |
| 44 | `import_managed_reconstruction` | managed | PLUMBING | YES | none | no | small | KEEP-AS-IS | Attaches externally produced C# to a method locked by SHA-256/MVID/token/IL hash, marked inference (ManagedReconstructionService.ts:36-60): the ready-made slot for an ilspycmd wrapper [`contracts/managed/managedWorkflowToolContracts.ts:71`] |
| 45 | `project_managed_application_graph` | managed | PLUMBING | YES | none | no | large | KEEP-AS-IS | Projects managed Evidence into provider-neutral application graph (managedApplicationGraph.ts); feeds obligation ledger; NOT RUN [`contracts/managed/managedWorkflowToolContracts.ts:87`] |
| 46 | `inspect_firmware_regions` | firmware | OUT-OF-SCOPE | NO | binwalk 3.1.x | no | large | DROP | Firmware carving [`contracts/firmware/firmwareToolContracts.ts:15`] |
| 47 | `extract_firmware` | firmware | OUT-OF-SCOPE | NO | unblob 26.6.x | no | unbounded | DROP | Firmware extraction [`contracts/firmware/firmwareToolContracts.ts:40`] |
| 48 | `inspect_uefi_firmware` | uefi | OUT-OF-SCOPE | NO | none | no | large | DROP | UEFI flash images; UefiArtifactReader is imported by artifactFormats.ts so pruning needs an edit there [`contracts/uefi/uefiToolContracts.ts:73`] |
| 49 | `extract_uefi_firmware` | uefi | OUT-OF-SCOPE | NO | none | no | unbounded | DROP | UEFI flash images; UefiArtifactReader is imported by artifactFormats.ts so pruning needs an edit there [`contracts/uefi/uefiToolContracts.ts:114`] |
| 50 | `inspect_uefi_nvram` | uefi | OUT-OF-SCOPE | NO | none | no | small | DROP | UEFI flash images; UefiArtifactReader is imported by artifactFormats.ts so pruning needs an edit there [`contracts/uefi/uefiToolContracts.ts:148`] |
| 51 | `inspect_android_jni_bindings` | android | OUT-OF-SCOPE | NO | Java + jadx-headless-mcp jar (REA_JADX_MCP_JAR) | no | large | DROP | Android APK only via JADX bridge (JadxConfiguration.ts:542); for Java use Vineflower/CFR directly [`contracts/android/androidToolContracts.ts:29`] |
| 52 | `inspect_android_package` | android | OUT-OF-SCOPE | NO | Java + jadx-headless-mcp jar (REA_JADX_MCP_JAR) | no | large | DROP | Android APK only via JADX bridge (JadxConfiguration.ts:542); for Java use Vineflower/CFR directly [`contracts/android/androidToolContracts.ts:64`] |
| 53 | `search_android_classes` | android | OUT-OF-SCOPE | NO | Java + jadx-headless-mcp jar (REA_JADX_MCP_JAR) | no | large | DROP | Android APK only via JADX bridge (JadxConfiguration.ts:542); for Java use Vineflower/CFR directly [`contracts/android/androidToolContracts.ts:118`] |
| 54 | `inspect_android_class` | android | OUT-OF-SCOPE | NO | Java + jadx-headless-mcp jar (REA_JADX_MCP_JAR) | no | large | DROP | Android APK only via JADX bridge (JadxConfiguration.ts:542); for Java use Vineflower/CFR directly [`contracts/android/androidToolContracts.ts:141`] |
| 55 | `inspect_android_method` | android | OUT-OF-SCOPE | NO | Java + jadx-headless-mcp jar (REA_JADX_MCP_JAR) | no | large | DROP | Android APK only via JADX bridge (JadxConfiguration.ts:542); for Java use Vineflower/CFR directly [`contracts/android/androidToolContracts.ts:179`] |
| 56 | `trace_android_references` | android | OUT-OF-SCOPE | NO | Java + jadx-headless-mcp jar (REA_JADX_MCP_JAR) | no | large | DROP | Android APK only via JADX bridge (JadxConfiguration.ts:542); for Java use Vineflower/CFR directly [`contracts/android/androidToolContracts.ts:211`] |
| 57 | `inspect_apktool_client` | apktool | PLUMBING | NO | apktool | no | small | DROP | Android launcher probe [`contracts/apktool/apktoolToolContracts.ts:38`] |
| 58 | `decode_android_resources` | apktool | OUT-OF-SCOPE | NO | apktool (REA_APKTOOL_COMMAND) | no | large | DROP | Android resources [`contracts/apktool/apktoolToolContracts.ts:55`] |
| 59 | `inspect_jvm_decompiler` | jvm | PLUMBING | YES | java + Vineflower | no | small | KEEP-AS-IS | Probes launcher/version (VineflowerProvider.ts); reusable pattern for 'inspect external tool' (use for ilspycmd/CFR) [`contracts/jvm/jvmToolContracts.ts:21`] |
| 60 | `decompile_jvm_artifact` | jvm | WRAPPER | YES | Vineflower (REA_VINEFLOWER_COMMAND; not bundled) | no | small | KEEP-AND-IMPROVE | Supervised Vineflower with manifest/digests/diagnostics, correct on all Java questions (02 #9-12); rejects .war/.ear: extension whitelist .class/.jar/.zip (VineflowerFiles.ts:222-232) - trivial fix; nested lib/*.jar untested [`contracts/jvm/jvmToolContracts.ts:38`] |
| 61 | `inspect_jeb_client` | jeb | WRAPPER | MAYBE | JEB (commercial) running with MCP | no | small | DROP | MCP-to-MCP bridge to a licensed JEB engine (jeb/JebMcpConnection.ts); not needed if Vineflower/ilspycmd/Ghidra used [`contracts/jeb/jebToolContracts.ts:11`] |
| 62 | `open_jeb_project` | jeb | WRAPPER | MAYBE | JEB (commercial) running with MCP | no | small | DROP | MCP-to-MCP bridge to a licensed JEB engine (jeb/JebMcpConnection.ts); not needed if Vineflower/ilspycmd/Ghidra used [`contracts/jeb/jebToolContracts.ts:28`] |
| 63 | `list_jeb_units` | jeb | WRAPPER | MAYBE | JEB (commercial) running with MCP | no | small | DROP | MCP-to-MCP bridge to a licensed JEB engine (jeb/JebMcpConnection.ts); not needed if Vineflower/ilspycmd/Ghidra used [`contracts/jeb/jebToolContracts.ts:51`] |
| 64 | `decompile_jeb_item` | jeb | WRAPPER | MAYBE | JEB (commercial) running with MCP | no | large | DROP | MCP-to-MCP bridge to a licensed JEB engine (jeb/JebMcpConnection.ts); not needed if Vineflower/ilspycmd/Ghidra used [`contracts/jeb/jebToolContracts.ts:77`] |
| 65 | `inspect_adb_client` | adb | PLUMBING | NO | adb (REA_ADB_PATH) + Android device | no | small | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:11`] |
| 66 | `list_adb_devices` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | no | small | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:28`] |
| 67 | `inspect_adb_device` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | no | small | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:46`] |
| 68 | `list_adb_packages` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | no | large | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:66`] |
| 69 | `pull_adb_package` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | no | large | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:89`] |
| 70 | `read_adb_logcat` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | no | large | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:118`] |
| 71 | `inspect_adb_package` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | no | small | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:141`] |
| 72 | `pull_adb_file` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | no | small | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:164`] |
| 73 | `push_adb_file` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | yes (device mutation) | small | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:193`] |
| 74 | `capture_adb_screen` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | no | small | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:224`] |
| 75 | `list_adb_processes` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | no | large | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:252`] |
| 76 | `list_adb_directory` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | no | small | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:270`] |
| 77 | `list_adb_features` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | no | large | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:296`] |
| 78 | `list_adb_services` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | no | large | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:314`] |
| 79 | `inspect_adb_display` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | no | small | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:332`] |
| 80 | `inspect_adb_window` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | no | small | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:352`] |
| 81 | `read_adb_setting` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | no | small | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:372`] |
| 82 | `collect_adb_bugreport` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | no | large | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:399`] |
| 83 | `resolve_adb_packages` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | no | small | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:427`] |
| 84 | `install_adb_package` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | yes (device mutation) | small | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:450`] |
| 85 | `uninstall_adb_package` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | yes (device mutation) | small | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:484`] |
| 86 | `start_adb_app` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | yes (device mutation) | small | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:510`] |
| 87 | `start_adb_activity` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | yes (device mutation) | small | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:536`] |
| 88 | `stop_adb_app` | adb | OUT-OF-SCOPE | NO | adb (REA_ADB_PATH) + Android device | yes (device mutation) | small | DROP | Android device control (adb/AdbProvider.ts) [`contracts/adb/adbToolContracts.ts:574`] |
| 89 | `inspect_pcap_client` | pcap | PLUMBING | MAYBE | tshark + capinfos | no | small | KEEP-AS-IS | Probes tshark/capinfos selection and version (PcapConfiguration.ts:55-58); pairs with inspect_pcap_capture [`contracts/pcap/pcapToolContracts.ts:16`] |
| 90 | `inspect_pcap_capture` | pcap | WRAPPER | MAYBE | tshark, capinfos | no | large | KEEP-AS-IS | Summarises pcap: packet count, SHA-256, IP endpoints, DNS, TLS SNI, protocols; tshark+capinfos do the work [`contracts/pcap/pcapToolContracts.ts:34`] |
| 91 | `identify_flutter_build` | flutter | OUT-OF-SCOPE | NO | none | no | small | DROP | Flutter/Dart mobile [`contracts/flutter/flutterToolContracts.ts:14`] |
| 92 | `inspect_dart_aot` | flutter | OUT-OF-SCOPE | NO | none | no | large | DROP | Flutter/Dart mobile [`contracts/flutter/flutterToolContracts.ts:36`] |
| 93 | `list_frida_devices` | frida | WRAPPER | MAYBE | frida 17.31.1 npm native module (LGPL) | no | small | DROP | Runtime instrumentation (FridaInstrumentationManager.ts:352-361 device.spawn/attach); runtime capture deferred (GAPS decision 7), LGPL avoidable; revisit in phase 2 [`contracts/fridaToolContracts.ts:98`] |
| 94 | `list_frida_processes` | frida | WRAPPER | MAYBE | frida 17.31.1 npm native module (LGPL) | no | small | DROP | Runtime instrumentation (FridaInstrumentationManager.ts:352-361 device.spawn/attach); runtime capture deferred (GAPS decision 7), LGPL avoidable; revisit in phase 2 [`contracts/fridaToolContracts.ts:112`] |
| 95 | `start_frida_session` | frida | WRAPPER | MAYBE | frida 17.31.1 npm native module (LGPL) | yes (spawn) / injects | small | DROP | Runtime instrumentation (FridaInstrumentationManager.ts:352-361 device.spawn/attach); runtime capture deferred (GAPS decision 7), LGPL avoidable; revisit in phase 2 [`contracts/fridaToolContracts.ts:154`] |
| 96 | `load_frida_script` | frida | WRAPPER | MAYBE | frida 17.31.1 npm native module (LGPL) | yes | large | DROP | Runtime instrumentation (FridaInstrumentationManager.ts:352-361 device.spawn/attach); runtime capture deferred (GAPS decision 7), LGPL avoidable; revisit in phase 2 [`contracts/fridaToolContracts.ts:199`] |
| 97 | `resume_frida_session` | frida | WRAPPER | MAYBE | frida 17.31.1 npm native module (LGPL) | yes | small | DROP | Runtime instrumentation (FridaInstrumentationManager.ts:352-361 device.spawn/attach); runtime capture deferred (GAPS decision 7), LGPL avoidable; revisit in phase 2 [`contracts/fridaToolContracts.ts:247`] |
| 98 | `unload_frida_script` | frida | WRAPPER | MAYBE | frida 17.31.1 npm native module (LGPL) | no | small | DROP | Runtime instrumentation (FridaInstrumentationManager.ts:352-361 device.spawn/attach); runtime capture deferred (GAPS decision 7), LGPL avoidable; revisit in phase 2 [`contracts/fridaToolContracts.ts:272`] |
| 99 | `frida_session_status` | frida | WRAPPER | MAYBE | frida 17.31.1 npm native module (LGPL) | no | small | DROP | Runtime instrumentation (FridaInstrumentationManager.ts:352-361 device.spawn/attach); runtime capture deferred (GAPS decision 7), LGPL avoidable; revisit in phase 2 [`contracts/fridaToolContracts.ts:302`] |
| 100 | `close_frida_session` | frida | WRAPPER | MAYBE | frida 17.31.1 npm native module (LGPL) | no | small | DROP | Runtime instrumentation (FridaInstrumentationManager.ts:352-361 device.spawn/attach); runtime capture deferred (GAPS decision 7), LGPL avoidable; revisit in phase 2 [`contracts/fridaToolContracts.ts:320`] |
| 101 | `instrument_with_frida` | frida | WRAPPER | MAYBE | frida 17.31.1 npm native module (LGPL) | yes | large | DROP | Runtime instrumentation (FridaInstrumentationManager.ts:352-361 device.spawn/attach); runtime capture deferred (GAPS decision 7), LGPL avoidable; revisit in phase 2 [`contracts/fridaToolContracts.ts:345`] |
| 102 | `list_browser_targets` | browser | REPLACEABLE | YES | Chrome/Chromium with loopback CDP | no | small | KEEP-AS-IS | Wraps CDP /json/list; trivial but needed setup step [`contracts/browserToolContracts.ts:192`] |
| 103 | `inspect_web_page` | browser | WRAPPER | YES | Chrome CDP | no | large | KEEP-AS-IS | Passive page snapshot, no JS evaluation; unvalidated [`contracts/browserToolContracts.ts:210`] |
| 104 | `analyze_web_bundle` | browser | WRAPPER | YES | Chrome CDP | no | large | KEEP-AND-IMPROVE | Live-page JS graph: 3 of 5 endpoint candidates, 13 s, 4.3 MB evidence (03 #14); grep better recall [`contracts/browserToolContracts.ts:229`] |
| 105 | `observe_web_session` | browser | WRAPPER | MAYBE | Chrome CDP | no (user drives page) | large | KEEP-AS-IS | Timed CDP observation window; unvalidated [`contracts/browserToolContracts.ts:260`] |
| 106 | `discover_webmcp_tools` | browser | OUT-OF-SCOPE | NO | Chrome (experimental CDP domain) | no | small | DROP | WebMCP is experimental and irrelevant to legacy apps [`contracts/browserToolContracts.ts:280`] |
| 107 | `compare_web_captures` | browser | UNIQUE | MAYBE | none | no | large | KEEP-AS-IS | Diff of two stored page inspections/scenarios; unvalidated [`contracts/browserToolContracts.ts:300`] |
| 108 | `capture_web_screenshot` | browser | REPLACEABLE | MAYBE | Chrome CDP | no | small | DROP | Playwright/CDP screenshot; plain tools suffice [`contracts/browserToolContracts.ts:330`] |
| 109 | `compare_web_screenshots` | browser | REPLACEABLE | NO | none | no | small | DROP | Pixel diff; ImageMagick `compare` equivalent [`contracts/browserToolContracts.ts:349`] |
| 110 | `capture_browser_scenario` | browser | WRAPPER | YES | playwright-core + Chromium (REA_BROWSER_NO_SANDBOX in containers) | yes (drives app) | large | KEEP-AS-IS | Deterministic click/network/console capture; validated correct (03 #15); network events opt-in; Playwright itself is the engine [`contracts/browserScenarioToolContracts.ts:29`] |
| 111 | `observe_web_execution` | browser | WRAPPER | MAYBE | Chrome CDP | no (page runs anyway) | large | KEEP-AS-IS | Precise JS coverage window (WebRuntimeService.ts); unvalidated [`contracts/webRuntimeToolContracts.ts:25`] |
| 112 | `inspect_web_event_listeners` | browser | REPLACEABLE | NO | Chrome CDP | no | small | DROP | Listeners on first CSS match element only; devtools equivalent [`contracts/webRuntimeToolContracts.ts:63`] |
| 113 | `inspect_web_network_capture` | browser | WRAPPER | YES | none for HAR/SAZ/qlog; mitmdump 12.3.1 for mitm | no | large | KEEP-AS-IS | Decodes HAR/Fiddler SAZ/mitmproxy/qlog; HAR 7/7 correct (03 #11) but jq equals it; SAZ+mitm normalisation is the value (MitmproxyCaptureAdapter.ts:12) [`contracts/webNetworkCaptureToolContracts.ts:15`] |
| 114 | `list_electron_targets` | electron | WRAPPER | MAYBE | Electron app with loopback CDP | no | small | KEEP-AS-IS | Lists file:// CDP targets; unvalidated [`contracts/javascript/electronToolContracts.ts:42`] |
| 115 | `inspect_electron_page` | electron | WRAPPER | MAYBE | Electron app with CDP | no | large | KEEP-AS-IS | Passive page inspection; unvalidated [`contracts/javascript/electronToolContracts.ts:60`] |
| 116 | `analyze_javascript_application` | electron | UNIQUE | YES | none (Babel AST in worker) | no | unbounded | KEEP-AND-IMPROVE | Strongest validated result: ASAR IPC channels, nodeIntegration/contextIsolation, 138 modules (03 #9); but 17-40 MB evidence, 30 s, misses template-literal endpoints and hash routes (03 #1,#10) [`contracts/javascript/javascriptApplicationContract.ts:65`] |
| 117 | `reconcile_javascript_runtime` | electron | UNIQUE | MAYBE | none | no | large | KEEP-AS-IS | Joins static JS graph with passive CDP/V8 observations; unvalidated [`contracts/javascript/electronToolContracts.ts:80`] |
| 118 | `capture_electron_scenario` | electron | WRAPPER | MAYBE | playwright-core + Electron app | yes (launches app) | large | KEEP-AS-IS | Playwright-Electron launch and exercise; unvalidated [`contracts/javascript/electronToolContracts.ts:97`] |
| 119 | `inspect_electron_fuses` | electron | WRAPPER | MAYBE | none | no | small | KEEP-AS-IS | Reads Electron fuse bytes in PE/ELF/Mach-O; `@electron/fuses read` equivalent; unvalidated (needs real Electron binary, 03 not-run) [`contracts/javascript/electronToolContracts.ts:123`] |
| 120 | `list_javascript_runtime_targets` | javascript-runtime | WRAPPER | MAYBE | Node/Electron --inspect on loopback | no | small | KEEP-AS-IS | Lists V8 Inspector targets [`contracts/javascript/javascriptRuntimeObservationToolContracts.ts:18`] |
| 121 | `observe_javascript_runtime` | javascript-runtime | WRAPPER | MAYBE | Node/Electron inspector | no | large | KEEP-AS-IS | Loaded-script/context metadata only; low power alone [`contracts/javascript/javascriptRuntimeObservationToolContracts.ts:39`] |
| 122 | `inspect_analysis_settings` | application | PLUMBING | YES | none | no | small | KEEP-AS-IS | Runtime admission sizes/deadlines (analysisSettingDefinitions) [`contracts/analysisSettingsContracts.ts:130`] |
| 123 | `update_analysis_settings` | application | PLUMBING | YES | none | no | small | KEEP-AS-IS | Atomic update of runtime defaults [`contracts/analysisSettingsContracts.ts:145`] |
| 124 | `inspect_analysis_view` | application | PLUMBING | YES | none | no | large | KEEP-AND-IMPROVE | Pages retained Evidence; essential for 8 MB results but view JSON had to be discovered via --schema (03 sec3; 02 #8) [`contracts/analysisViewToolContracts.ts:35`] |
| 125 | `inspect_api_contract` | application | REPLACEABLE | YES | none | no | small | KEEP-AS-IS | OpenAPI JSON/YAML (+GraphQL) inventory; 7/7 correct (03 #13); jq equals it, kept because already works [`contracts/apiContractToolContracts.ts:16`] |
| 126 | `inspect_cargo_manifest` | application | REPLACEABLE | NO | none | no | small | DROP | Cargo.toml; `cargo metadata` [`contracts/cargoManifestToolContracts.ts:9`] |
| 127 | `inspect_evtx_archive` | application | REPLACEABLE | NO | none | no | large | DROP | Windows event log; evtx_dump/python-evtx; forensic not comprehension [`contracts/evtxArchiveToolContracts.ts:24`] |
| 128 | `inspect_ntfs_journal` | application | OUT-OF-SCOPE | NO | none | no | large | DROP | NTFS forensic [`contracts/ntfsJournalToolContracts.ts:16`] |
| 129 | `inspect_playwright_trace` | application | REPLACEABLE | NO | none | no | large | DROP | Playwright trace zip; unzip+jq [`contracts/playwrightTraceToolContracts.ts:14`] |
| 130 | `search_guidance` | application | PLUMBING | YES | none | no | small | KEEP-AS-IS | Serves installed guidance bundle (GuidanceAccess.ts); rewrite content for bank [`contracts/applicationToolContracts.ts:121`] |
| 131 | `guided_workflows` | application | PLUMBING | YES | none | no | small | KEEP-AS-IS | Serves installed guidance bundle (GuidanceAccess.ts); rewrite content for bank [`contracts/guidedWorkflowToolContract.ts:9`] |
| 132 | `read_guidance_section` | application | PLUMBING | YES | none | no | small | KEEP-AS-IS | Serves installed guidance bundle (GuidanceAccess.ts); rewrite content for bank [`contracts/applicationToolContracts.ts:137`] |
| 133 | `trace_application_feature` | application | UNIQUE | YES | none | no | large | KEEP-AS-IS | Literal-seeded traversal of JS Application Graph; unvalidated [`contracts/applicationToolContracts.ts:147`] |
| 134 | `trace_javascript_semantics` | application | UNIQUE | YES | none | no | large | KEEP-AND-IMPROVE | Data-flow/call/closure from a known literal; 'a lookup, not discovery', 0 nodes for rate tiers (03 #7,#8) [`contracts/applicationToolContracts.ts:165`] |
| 135 | `compare_application_versions` | application | UNIQUE | YES | none | no | large | KEEP-AS-IS | Graph-level bundle version diff; unvalidated [`contracts/promptContracts.ts:245`] |
| 136 | `compare_static_and_observed_endpoints` | application | UNIQUE | YES | none | no | large | KEEP-AND-IMPROVE | Zero joins and resource_constraint (100 MB projection budget) in validation (03 #12) [`contracts/staticObservedEndpointsToolContract.ts:14`] |
| 137 | `compare_source_to_bundle` | application | UNIQUE | MAYBE | none (isomorphic-git) | no | large | KEEP-AS-IS | Maps committed history to bundle graph; needs source repo; unvalidated [`contracts/sourceToBundleToolContract.ts:22`] |
| 138 | `compare_javascript_export_shapes` | application | UNIQUE | MAYBE | none | no | small | KEEP-AS-IS | Return-property shape diff for one export; niche, unvalidated [`contracts/applicationToolContracts.ts:218`] |
| 139 | `build_reconstruction_obligation_ledger` | application | PLUMBING | YES | none | no | large | KEEP-AS-IS | Fail-closed ledger of what is owned/proved/unknown (applicationToolContracts.ts:247); fits the comprehension layer; unvalidated [`contracts/applicationToolContracts.ts:240`] |
| 140 | `evaluate_reconstruction_coverage` | application | PLUMBING | YES | none | no | small | KEEP-AS-IS | Per-boundary coverage verdict partial/unknown/fail (applicationToolContracts.ts:270) [`contracts/applicationToolContracts.ts:266`] |
| 141 | `project_android_application_graph` | application | OUT-OF-SCOPE | NO | none | no | large | DROP | Mobile inventory projection [`contracts/applicationToolContracts.ts:310`] |
| 142 | `project_apple_application_graph` | application | OUT-OF-SCOPE | NO | none | no | large | DROP | Mobile inventory projection [`contracts/applicationToolContracts.ts:330`] |
| 143 | `project_harmony_application_graph` | application | OUT-OF-SCOPE | NO | none | no | large | DROP | Mobile inventory projection [`contracts/applicationToolContracts.ts:351`] |
| 144 | `trace_web_source_location` | application | WRAPPER | MAYBE | none | no | small | KEEP-AS-IS | Generated->original position via local source map with byte-identity checks; mozilla/source-map equivalent [`contracts/webScriptToolContracts.ts:39`] |
| 145 | `trace_web_module_imports` | application | WRAPPER | MAYBE | none | no | small | KEEP-AS-IS | Native ES import/re-export resolution in exported scripts [`contracts/webScriptToolContracts.ts:79`] |
| 146 | `export_web_scripts` | application | WRAPPER | YES | none | no | small | KEEP-AS-IS | Writes JS bytes retained in a capture to JSON/files for other tools [`contracts/webScriptToolContracts.ts:110`] |
| 147 | `export_environment_bundle` | application | OUT-OF-SCOPE | NO | agentenv | no | small | DROP | agentenv environment bundle (REA_AGENT_ENV_COMMAND) [`contracts/environmentToolContracts.ts:10`] |
| 148 | `start_build_computer` | application | OUT-OF-SCOPE | NO | agentenv + Docker (REA_AGENT_ENV_COMMAND, REA_DOCKER_COMMAND) | yes | small | DROP | Desktop capture/agent-environment builder (desktopBuildToolContracts.ts) [`contracts/desktopBuildToolContracts.ts:135`] |
| 149 | `act_on_build_computer` | application | OUT-OF-SCOPE | NO | agentenv + Docker (REA_AGENT_ENV_COMMAND, REA_DOCKER_COMMAND) | yes | small | DROP | Desktop capture/agent-environment builder (desktopBuildToolContracts.ts) [`contracts/desktopBuildToolContracts.ts:185`] |
| 150 | `start_build_capture` | application | OUT-OF-SCOPE | NO | agentenv + Docker (REA_AGENT_ENV_COMMAND, REA_DOCKER_COMMAND) | yes | small | DROP | Desktop capture/agent-environment builder (desktopBuildToolContracts.ts) [`contracts/desktopBuildToolContracts.ts:235`] |
| 151 | `mark_build_checkpoint` | application | OUT-OF-SCOPE | NO | agentenv + Docker (REA_AGENT_ENV_COMMAND, REA_DOCKER_COMMAND) | yes | small | DROP | Desktop capture/agent-environment builder (desktopBuildToolContracts.ts) [`contracts/desktopBuildToolContracts.ts:296`] |
| 152 | `stop_build_capture` | application | OUT-OF-SCOPE | NO | agentenv + Docker (REA_AGENT_ENV_COMMAND, REA_DOCKER_COMMAND) | no | small | DROP | Desktop capture/agent-environment builder (desktopBuildToolContracts.ts) [`contracts/desktopBuildToolContracts.ts:345`] |
| 153 | `export_build_environment` | application | OUT-OF-SCOPE | NO | agentenv + Docker (REA_AGENT_ENV_COMMAND, REA_DOCKER_COMMAND) | yes | small | DROP | Desktop capture/agent-environment builder (desktopBuildToolContracts.ts) [`contracts/desktopBuildToolContracts.ts:396`] |
| 154 | `check_build_task` | application | OUT-OF-SCOPE | NO | agentenv + Docker (REA_AGENT_ENV_COMMAND, REA_DOCKER_COMMAND) | yes | small | DROP | Desktop capture/agent-environment builder (desktopBuildToolContracts.ts); spawns agentenv helper that calls a model (ScreenJudgeProcess.ts) - qualifies the 'no model calls' claim [`contracts/desktopBuildToolContracts.ts:476`] |
| 155 | `record_build_consent` | application | OUT-OF-SCOPE | NO | agentenv + Docker (REA_AGENT_ENV_COMMAND, REA_DOCKER_COMMAND) | no | small | DROP | Desktop capture/agent-environment builder (desktopBuildToolContracts.ts) [`contracts/desktopBuildSecretsContract.ts:77`] |
| 156 | `close_build_computer` | application | OUT-OF-SCOPE | NO | agentenv + Docker (REA_AGENT_ENV_COMMAND, REA_DOCKER_COMMAND) | no | small | DROP | Desktop capture/agent-environment builder (desktopBuildToolContracts.ts) [`contracts/desktopBuildToolContracts.ts:538`] |
| 157 | `measure_build_task` | application | OUT-OF-SCOPE | NO | agentenv + Docker (REA_AGENT_ENV_COMMAND, REA_DOCKER_COMMAND) | yes | small | DROP | Desktop capture/agent-environment builder (desktopBuildToolContracts.ts); spawns agentenv helper that calls a model (ScreenJudgeProcess.ts) - qualifies the 'no model calls' claim [`contracts/desktopBuildMeasureContract.ts:36`] |
| 158 | `recover_javascript_sources` | application | WRAPPER | YES | wakaru 1.14.0 (REA_WAKARU_COMMAND) + prlimit, Linux x64 | no | large | KEEP-AS-IS | Supervised Wakaru unminify/unpack with manifest; useful, readable app logic (03 #6); Wakaru does the work [`contracts/javascript/javascriptRecoveryToolContracts.ts:11`] |

## 2. Summary counts

By family and verdict:

| family | tools | KEEP-AS-IS | KEEP-AND-IMPROVE | REPLACE-WITH-WRAPPER | DROP |
|---|---|---|---|---|---|
| artifact | 36 | 6 | 2 | 3 | 25 |
| managed | 9 | 6 | 3 | 0 | 0 |
| firmware | 2 | 0 | 0 | 0 | 2 |
| uefi | 3 | 0 | 0 | 0 | 3 |
| android | 6 | 0 | 0 | 0 | 6 |
| apktool | 2 | 0 | 0 | 0 | 2 |
| jvm | 2 | 1 | 1 | 0 | 0 |
| jeb | 4 | 0 | 0 | 0 | 4 |
| adb | 24 | 0 | 0 | 0 | 24 |
| pcap | 2 | 2 | 0 | 0 | 0 |
| flutter | 2 | 0 | 0 | 0 | 2 |
| frida | 9 | 0 | 0 | 0 | 9 |
| browser | 12 | 7 | 1 | 0 | 4 |
| electron | 6 | 5 | 1 | 0 | 0 |
| javascript-runtime | 2 | 2 | 0 | 0 | 0 |
| application | 37 | 16 | 3 | 0 | 18 |

By class and verdict:

| class | count | KEEP-AS-IS | KEEP-AND-IMPROVE | REPLACE-WITH-WRAPPER | DROP |
|---|---|---|---|---|---|
| UNIQUE | 15 | 10 | 5 | 0 | 0 |
| WRAPPER | 40 | 22 | 4 | 0 | 14 |
| REPLACEABLE | 19 | 2 | 1 | 3 | 13 |
| PLUMBING | 14 | 11 | 1 | 0 | 2 |
| OUT-OF-SCOPE | 70 | 0 | 0 | 0 | 70 |

By wave-1 relevance and verdict:

| wave1 | count | KEEP-AS-IS | KEEP-AND-IMPROVE | REPLACE-WITH-WRAPPER | DROP |
|---|---|---|---|---|---|
| YES | 38 | 25 | 11 | 2 | 0 |
| MAYBE | 40 | 20 | 0 | 1 | 19 |
| NO | 80 | 0 | 0 | 0 | 80 |

Totals: class UNIQUE 15, WRAPPER 40, REPLACEABLE 19, PLUMBING 14, OUT-OF-SCOPE 70. Verdict KEEP-AS-IS 45, KEEP-AND-IMPROVE 11, REPLACE-WITH-WRAPPER 3, DROP 99.
So 59 of 158 tools survive (45+11+3 replaced by wrappers), and 70 of the DROPs are pure out-of-scope families (adb 24, android 6, apktool 2, firmware 2, uefi 3, flutter 2, frida 9, jeb 4, Apple/EVM/GPU/model/etc. artifact readers, desktop-build tools, mobile projections).
Wave-1 YES is only 38 tools; of those 36 are kept or improved.

## 3. Power ledger (genuinely UNIQUE and valuable in this share)

1. **Typed artifact inventory and safe extraction** (`inspect_artifact`, `extract_artifact`, `inspect_desktop_application`). Pure-TypeScript, no external binary, with hashing, expansion budgets, traversal/symlink rejection and integrity-mismatch policy. For formats plain tools handle (zip, tar, JAR/WAR/EAR) this is only a convenience; the unique part is the single-file container readers a bank installer or modern-packaged client needs: .NET single-file bundles, PyInstaller, Node SEA, ASAR, plus PE/ELF classification in one graph. **Gap that matters:** grep found no MSI, CAB, OLE/CFB, NSIS, Inno, InstallShield, RPM or 7z reader, which are the common bank installer formats. Needs a new reader or a wrapper (7z/msiextract/cabextract) before this is a bank installer tool.
2. **.NET static verification layer** (`inventory_managed_features`, `compare_managed_members`, `verify_managed_native_boundaries`, `import_managed_reconstruction`, `project_managed_application_graph`, `inspect_managed_members` as anchor). Value is not decompilation (ilspycmd wins: 2.3 KB C# vs 32-37 KB IL per type, 02 sec6). Value is identity-locked facts: each method pinned to artifact SHA-256, MVID, token, signature hash and IL hash; comparison that returns `unknown` instead of guessing (found exactly the 2 changed methods, 0 false positives, 02 #5); P/Invoke declarations joined to native export evidence; and a slot to attach ilspycmd C# marked as inference. Fix needed: constants are not compared, and the default delivery returns no members on realistic assemblies (02 sec7).
3. **Capability/feature detection** (`inventory_managed_features`). Compact orientation list of enums with values, constants passed to enum-typed parameters (rounding mode, localization keys, command kinds) with IL offsets, and GUID literals. Best managed tool in validation (02 #3, 2.5 KB). Limits: direct constants only; enum names for foreign enums are null.
4. **Electron/ASAR/JS application graph** (`analyze_javascript_application`, `compare_application_versions`, `trace_application_feature`, `reconcile_javascript_runtime`). The one clearly strong web result: IPC channels, handler locations, `nodeIntegration`/`contextIsolation` flags, with `unknown` where unproven (03 #9). Costly (17-40 MB evidence, 30 s) and weak on endpoints and hash routes. The comparison and trace tools built on it are unvalidated except `trace_javascript_semantics` (weak: needs the literal first) and `compare_static_and_observed_endpoints` (zero joins, budget error).
5. **BAML decoding** (`inspect_baml`) and **protobuf descriptor recovery** (`recover_protobuf_descriptors`). Narrow but real: WPF compiled XAML to element tree and bindings, and embedded gRPC schemas to a FileDescriptorSet. No plain tool I could confirm for either under ilspycmd (ILSpy GUI has a BAML decompiler; ilspycmd coverage not verified). Both unvalidated.
6. **Reconstruction obligation ledger and coverage** (`build_reconstruction_obligation_ledger`, `evaluate_reconstruction_coverage`). Fail-closed bookkeeping of what is owned, proved or unknown for a boundary. No plain equivalent and a natural backbone for the comprehension layer in GAPS sec4. Unvalidated, so treat as a candidate.
7. **Platform plumbing worth keeping** (`inspect_analysis_view`, settings tools, guidance tools, `inspect_jvm_decompiler`, `inspect_pcap_client`): the retained-evidence paging and the "probe an external tool and report version/source" pattern are exactly what a generic external-tool provider (GAPS sec11 item 3) needs. `inspect_analysis_view` needs a friendlier default (view JSON had to be discovered via `--schema`, 03 sec3).

Not unique despite appearances: HAR/OpenAPI inspection (jq equals it), `inspect_jvm_members` (javap is richer), `audit_release_exposure` (10 regexes, no connection-string rule, silent 256 KiB cap), screenshots, SQLite, Go/Rust/deb/wheel/OCI readers.

## 4. Behavior I could not determine, and caveats

- Never run by anyone (all findings are from code and contract text): every tool outside `inspect_managed_*`, `inventory_managed_features`, `compare_managed_members`, `decompile_jvm_artifact`, `inspect_artifact`/`extract_artifact`/`inspect_jvm_members`, `audit_release_exposure`, `inspect_api_contract`, `inspect_web_network_capture`, `capture_browser_scenario`, `analyze_*`/`trace_javascript_semantics`/`compare_static_and_observed_endpoints`, `recover_javascript_sources`, `list_browser_targets`/`analyze_web_bundle`, `inspect_analysis_view`.
- `inspect_desktop_application`, `inspect_baml`, `recover_protobuf_descriptors`, `verify_managed_native_boundaries`, `project_managed_application_graph`, `compare_application_versions`, `compare_source_to_bundle`, `reconcile_javascript_runtime`, `build_reconstruction_obligation_ledger`: real behavior beyond the contract text is unknown; their wave-1 value is a judgment from the description.
- Whether `ilspycmd` covers BAML: not verified.
- `check_build_task` and `measure_build_task`: the contract says a screen judge runs "through its configured model endpoint" and measures a model; the call is made by an external agentenv helper, not REA code (no model SDK or endpoint in `src/`). This qualifies the earlier "REA makes no model calls" claim: REA code makes none, but these two tools drive a process that does. I did not trace where the endpoint is configured. Both are DROP anyway.
- Output-size labels for unvalidated tools are inferred from what the tool returns (inventories and graphs = large), not measured.
- Prune cost is not assessed here: coupling noted for UEFI (imported by `artifacts/artifactFormats.ts`) and Apple readers (GAPS sec1: shared with Ghidra/IDA/PE code).
- JADX could in principle decompile Java/DEX; REA restricts its bridge to APKs (`android/JadxConfiguration.ts:542`), so the android family is classed OUT-OF-SCOPE.
- `inspect_sqlite_database` needs `node:sqlite` limits (Node 24); on the Node 22 used for validation it is unavailable (contract line 27), so it was never exercised.
