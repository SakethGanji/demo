# 03 - Process supervision, artifact handling, infra modules, scripts, setup/doctor

Repo: /home/user/morluto/rea (rea-agents 7.1.0, MIT). Read-only review. Paths are relative to the repo root.
Labels: VERIFIED = read in source or measured with wc/ls/grep. INFERRED = deduced from names, structure or tests, not read line by line.
Line counts are physical lines from `wc -l` (src = non-test .ts incl. *.fixture.ts; test = *.test.ts).

## 0. Headline numbers (VERIFIED, measured)

| Area | files | src lines | test lines |
|---|---|---|---|
| src/process (incl. 7.6K in process/capture) | 213 | 26,155 | 33,956 |
| src/artifacts | 334 | 54,629 | 75,883 (total 130.5K, matches the "130K" figure) |
| src/resources (artifact IO core, safe output tree, zip reader) | 49 | 8,424 | 3,088 |
| src/filesystem | 23 | 1,721 | 0 |
| src/compression | 7 | 586 | 335 |
| src/captures | 8 | 893 | 769 |
| src/oci | 5 | 2,611 | 4,122 |
| src/deb | 9 | 2,294 | 2,364 |
| src/gpu | 20 | 4,923 | 1,012 |
| src/sqlite | 10 | 3,052 | 417 |
| src/yara | 8 | 2,815 | 1,100 |
| src/pcap | 15 | 4,092 | 2,030 |
| logger.ts + config/homeDirectory.ts + cliLogging.ts + server/toolLogging.ts | 4 | 13 + 39 + 181 + 22 | - |
| doctorRuntime.ts / mcpDoctor.ts | 2 | 854 / 687 | tests separate |
| **Subtotal (this area)** | | **~112K** | **~125K** |

Key observation: tests are larger than source in nearly every module. Roughly 1.1x overall; 3x for process lifecycle edge cases.

## 1. Process supervision

### 1.1 How it works (VERIFIED unless noted)

Layering, bottom up:

1. **Spawn** - `spawnOwnedProviderProcess` (src/process/ProviderProcess.ts:248-346).
   - `spawn(..., {shell:false, detached: platform!=="win32", windowsHide:true})` (:305-312). Detached on POSIX makes the child its own process-group leader, so `process.kill(-pgid)` reaches the whole tree (:351).
   - Injects a per-run token `REA_PROCESS_RUN_ID=<runId>` into the child environment (:270-274). This token is the ownership proof, because children inherit it.
   - On Windows it does not use Node spawn. It uses `WindowsOwnedProcess` (src/windows/WindowsOwnedProcess.ts, 529 lines), which calls a bundled native addon that puts the child in a Job Object with `killOnOwnerClose` and optional job memory limit (:12-17). The C++ is native/windows/src/process.cc etc.
   - Optional "baseline" capture of all processes before launch for `sweepTokenOwnedProcesses` (:257-266).
2. **Supervisor** - `ProviderProcessSupervisor` (ProviderProcess.ts:358-1130). Bounded stdout/stderr capture with tail truncation, output checkpoints/markers, output-limit enforcement, exit observation, "stream closed vs process exited" distinction (OUTPUT_CLOSE_GRACE_MS), stop sequences.
3. **Stop** - `#stopWithin` (ProviderProcess.ts:834-915): if the launch has an ownership-aware `cleanup`, request graceful stop (SIGTERM, grace), then `cleanupOwnedProcessGroup`, wait for exit, retry cleanup once, and report `verified-cleanup` or `incomplete`. If not owned: SIGTERM, wait, SIGKILL, wait. Results are a closed union (verified-cleanup / terminated / killed / already-exited / not-owned / incomplete).
4. **Ownership-verified cleanup** - `cleanupOwnedProcessGroup` (src/process/ProcessOwnership.ts:315-500+, 1,995 lines, plus ProcessOwnershipObservation.ts 1,961 lines). Before signalling any group it:
   - reads the live process table (`ps -axo pid=,ppid=,pgid=,uid=,stat=,command=`, src/process/systemPs.ts:10-14),
   - for each candidate reads a native "start identity" (Linux: `/proc/<pid>/stat` field 22 starttime, src/process/LinuxProcessStat.ts:37-48; macOS: Swift helper using sysctl KERN_PROC + KERN_PROCARGS2, bridge/process/ProcessRunTokenReader.swift:52-290; Windows: native addon),
   - reads each member's environment to confirm it carries the run token (Linux `/proc/<pid>/environ`; macOS KERN_PROCARGS2),
   - checks same-generation both before and after the token read (`identityBefore`/`identityAfter`, ProcessOwnership.ts:106-112) so a recycled PID is detected,
   - walks descendants (PPID tree across group boundaries) and token-owned escapees that reparented outside the tree,
   - sends SIGKILL to the group only if every live member is token-owned (test "signals only a group whose every member carries the run token"), ignoring ESRCH (:395-410),
   - loops with a revalidation cap (`OWNED_GROUP_REVALIDATION_LIMIT = 2`, :306) for groups that reappear,
   - finally polls up to 1,000 ms at 25 ms for "no token-owned process remains" (ProcessLifecycle.ts:12-13, ProcessOwnership.ts:455-480).
   - Windows: `taskkill.exe` path at ProcessOwnership.ts:264 for the non-native route; native Job Object for the owned route.
5. **OwnedCommand** (src/process/OwnedCommand.ts, 679 lines) wraps spawn + supervisor + deadline + cancellation (AbortSignal) + output limits into `runOwnedCommand`, returning a typed `OwnedCommandFailure` with reason `cancelled | timeout | output-limit | process` plus cleanup evidence. It is used by every external-tool provider (tshark, yara, hdiutil, etc.).
6. **Resource limits** - Linux `prlimit` wrapper for address space, file size, CPU, no core dumps (src/process/LinuxResourceLimits.ts:80-93; LinuxLimiterAdmission.ts:178 uses `/usr/bin/prlimit`; reads `/proc/self/limits` to avoid loosening inherited limits). Also `LinuxCgroupMemory.ts` (216). Windows uses Job memory limit. macOS: `memory_limit_unsupported` is thrown (ProviderProcess.ts:296-297).
7. **Leases / singleton hosts** - OwnedLease.ts (465): owner-only directory + Unix socket lease with owner probe (250 ms), stale-lease recovery, 12 explicit failure kinds (:41-52). Used for Hopper (HopperLease.ts) and persistent debugger hosts.
8. **Other owned runtimes**: OwnedWorkerRuntime.ts (504, worker-thread/process registry with cleanup), OwnedMcpStdioTransport.ts + OwnedMcpClient.ts (469; supervise child MCP servers over stdio), OwnedDebuggerSessionRegistry.ts, PrivateRuntimeRoot.ts (owner-only temp dir; on Windows via native private-DACL), DarwinHelperCache.ts (429; compiles the Swift helper with `xcrun swiftc` on first use and caches it, then verifies ownership of the cache), ExecutableLookup/executableSearch/WindowsBatchCommand/WindowsExecutable (PATH resolution, `.bat` quoting via cmd.exe), DetachedPgpSignature.ts (openpgp verification of downloaded packages), JsonLineBridgeReader/Utf8NdjsonLineBuffer (bounded NDJSON framing for bridges).
9. **process/capture/** (7.6K src, 16 files + 28 test files): the "process harness" for dynamic capture of a run: sampling (LinuxProcessSampling, ProcessSampling), filesystem before/after snapshots and effects, terminal rendering (node-pty + @xterm/headless), sensitive-output redaction, journal, scenarios. This is a product feature (record what a program did), not just safety plumbing.

### 1.2 Real size (VERIFIED)
- src/process total: 26,155 src lines / 33,956 test lines in 213 files (83 *.test.ts at top level, 28 in capture/).
- Ownership/identity core alone (ProcessOwnership*.ts, ProcessRunToken*, ProcessInspection*, Linux*/Darwin* readers, Token-owned termination, lifecycle): about 8.5K src lines and ~25K test lines (ProcessOwnership.*.test.ts is ~25 separate files).
- Plus native: native/windows/src 5.5K lines C++ (ui.cc 1,672 is UI automation; process.cc 500 + process_identity.hpp 498 + process_sample.cc 843 + authority.hpp + handle_close + private_dacl are the process-safety part, roughly 2.3K); bridge/process/*.swift 476 lines.

### 1.3 Concrete failure modes handled (VERIFIED from test titles in src/process/ProcessOwnership*.test.ts, OwnedCommand.test.ts, ProcessInspection*.test.ts)
- PID reuse: "stops at PID reuse and preserves the changed generation"; "refuses to signal when PID identity changes after token validation"; "revalidates fallback environment owners before signaling after PID reuse"; "fails closed when candidate PIDs change identity during token reading".
- Foreign process in same group: "does not signal a group when a member only inherits its matching token"; "fails before signaling when any descendant-group member is unowned"; "leaves an unrelated Hopper process group untouched".
- Reparented/escaped descendants: "signals token-owned groups that were reparented outside the launcher tree"; "token-checks a reparented grandchild that appears only after the launcher exits"; "signals an escaped group discovered while revalidating".
- Groups that respawn or change groups: "stays unresolved when a processed group keeps reappearing"; "signals the group a token-owned member joins during confirmation".
- Zombies/exiting processes: "does not report a native zombie as a live member"; "observes a zombie-only group as settled"; "keeps an exiting descendant whose termination cannot be confirmed".
- Unreadable environment (permission denied, hidepid, malformed procargs, sysctl failures): "refuses cleanup when a live member's token is unverifiable"; "reports fixed malformed procargs stages"; "keeps permission, parser, and unexpected failures unavailable".
- Cancellation at every await: during table observation, descriptor read, liveness recheck, native exit settlement; cancellation kept distinct from inspection refusal.
- Partial failure bookkeeping: failure after SIGKILL is flagged so callers retain the intervention ("marks an inspection failure thrown after a signal"); retained retry owners for failed descriptor closes; idempotent when already exited.
- Launcher identity/parent identity change, stale `ps` command display vs native relation.
- Output: bounded capture, output-limit stop, late-output budget after stop, stream-close vs exit race.
- Resource: per-process prlimit ceilings, descriptor pressure (hostDescriptorPressure.ts), runtime exhaustion markers.
- Leases: stale owner, owner not responding, directory permission/ownership, recovery race.

### 1.4 Minimum a rebuild needs to be equally safe
INFERRED design, based on the above:
1. Spawn each child as its own session/process group (POSIX) or in a kill-on-close Job Object (Windows). Never `kill(pid)` alone.
2. Generate a random run id, put it in the child env; treat env token + OS start-time as the ownership proof; re-verify start time immediately before every signal (TOCTOU/PID reuse).
3. Cleanup = SIGTERM group, grace, then verify-then-SIGKILL; enumerate token-owned escapees by scanning `/proc/*/environ` (Linux) / procargs (macOS); fail closed (report "unverified") rather than kill an unproven PID.
4. AbortSignal + hard deadline + output byte cap on every child; bounded stdout/stderr; typed result (ok/timeout/cancel/limit/cleanup-incomplete).
5. prlimit (Linux) for memory/CPU/file size; Job limits on Windows.
6. Owner-only temp dirs and exclusive leases for singleton tool hosts.
7. If the bank only targets Linux + Windows: drop the macOS Swift helper (DarwinProcessRunTokenReader 700+, DarwinHelperCache 429, bridge/process/*.swift 476) and macOS-specific tests. A Linux+Windows-only version could plausibly be 4-6K lines TS + a Windows native module (Windows can alternatively use Node + a small N-API or `koffi`-style FFI to Job Objects; INFERRED).
Estimated minimal-but-equally-safe core: 3-5K lines TS plus ~1.5K lines native for Windows, versus ~26K now. The remaining REA volume is mostly the paranoid handling of partial inspection failures (see 1.3), which a simpler design can avoid by using Linux pidfd / cgroup v2 (`cgroup.kill`) or Windows Job Objects, which give kernel-enforced membership with no PID-reuse problem. INFERRED; REA does not use cgroup.kill (grep found only LinuxCgroupMemory for reading memory).

## 2. src/artifacts

### 2.1 Format list (VERIFIED: ARTIFACT_FORMAT_IDS at src/domain/artifactGraph.ts:66-163 = 94 literal ids + 10 spread zip-family ids = 104 ids; ZIP families at src/domain/zipPackageFormat.ts:1-43; reader registry src/artifacts/artifactFormats.ts, 985 lines; reader factory createArtifactReader.ts)

Approximate size per family (src/artifacts only, by filename glob, so approximate; tests in brackets). "Hand" = hand-written parser in TS, no external binary.

**A. Enterprise-relevant (Windows / Linux / Java / .NET / web)**
| Format ids | Reader / size | Mechanism |
|---|---|---|
| zip, jar, war, ear | resources/ZipArtifactReader.ts 875, Zip64TailReader, RandomAccessZipReader, zipJarManifest | Hand-written central-directory/ZIP64 reader; `@zip.js/zip.js` used for member decompression (7 imports in artifacts, 6 in resources). JVM class parsing is elsewhere (src/jvm, src/java). |
| msix, appx, app-pack | zip family + Windows package metadata | Zip + `@xmldom/xmldom` XML |
| pe, dos-mz, dos-com, elf, mach-o, mach-o-universal, raw-binary | classification in ArtifactClassificationProbe.ts 433 + domain parsers (outside this area) | Hand |
| dotnet-assembly, dotnet-bundle, dotnet-resources, baml | DotnetAssemblyArtifactReader 324, DotnetBundleArtifactReader 345, DotnetResourcesArtifactReader 382, artifacts/dotnet 704; ~1.75K src [~1K tests] (full .NET stack is 8.2K in src/dotnet) | Hand-written metadata/bundle parsers |
| tar (incl. gz) | artifacts/tar 1,515 + TarArtifactReader | Hand-written tar walker; gzip via node:zlib |
| ar, deb | ArArtifactReader 366; src/deb 2.3K | Hand parsers; xz through `@napi-rs/lzma/xz` (src/deb/xzDecoder.ts:52-53), gzip/zstd via node:zlib (DebPackageParser.ts:26) |
| oci (image layout) | src/oci 2.6K src / 4.1K test | Hand; JSON via zod; zlib/zstd |
| asar, node-sea, bun-standalone, deno-standalone, pyinstaller, javascript-bundle, source-map, hermes-bytecode | AsarArtifactReader 961 + AsarListing/EntryStream; nodeSea 1,368; bun 1,621; deno 2,229; pyinstaller 2,318; javascript 795; ~11.6K src / 12.8K test | Hand parsers (Electron/Node/Bun/Deno single-file apps, PyInstaller CArchive+PYZ with a marshal subset). |
| release exposure (secrets, source maps, debug files in a release package) | ReleaseExposureReader 3,018 + releaseExposure/ 970 = ~4.0K src / 6.5K test | Hand; this is a security-review feature, high value for a bank |
| sqlite | src/sqlite 3K | `node:sqlite` (DatabaseSync, built into Node, no npm dep), run in a worker (SqliteDatabaseWorker.ts) |
| evtx, windows-shortcut (lnk), windows-prefetch, ntfs-mft, systemd-journal, auditd-log, kubernetes-audit-log | small readers 23-112 lines each; ~0.65K src / 4.1K test (evtx/lnk readers live outside src/artifacts, INFERRED) | Hand |
| iso9660 | Iso9660ArtifactReader 587 | Hand |
| pkg / dmg (macOS installers) | MacosPkg 1,350 + macosPkg/ 2,488 (xar+cpio, inflate); NativeDmgArtifactReader 1,031 | pkg hand-written (xar TOC, cpio ODC); **dmg shells out to `/usr/bin/hdiutil`** (NativeDmgArtifactReader.ts:45, :840) so macOS-only |
| pcap / captures | src/pcap 4.1K, src/captures 0.9K | external `tshark` + `capinfos` |

**B. Mobile**: apk, ipa, hap, hsp (zip family), android-boot-image (AndroidBootImageFormat 1,174 + reader 327), android-dtbo, android-ota-payload (uses `@bufbuild/protobuf/wire`), android-vbmeta, android-sparse-image, android-super-image, wxapkg (WeChat mini programs), apple asset catalog / nib / keyed archive (artifacts/apple 4.2K; `/usr/bin/assetutil` in AppleAssetCatalogAnalysis.ts:69), plist (npm `plist`). About 3.5K src [5.5K tests] for Android/Wxapkg and ~10K src [15K tests] for the Apple group (incl. DMG/PKG above).

**C. Firmware / embedded**: esp-image, esp8266-image, esp-flash-image, esp-nvs, uf2, dfuse, mcuboot, fit, uimage, ubi-image, romfs, bflt, amiga-hunk, intel-hex, srec, qualcomm-mbn, apple-img4, apple-pef, devicetree, uefi (src/uefi 6.5K, uses LZMA worker), mql-program. About 4.2K src [10.2K tests] here, plus src/firmware 4.8K and src/uefi 6.5K outside.

**D. Games / consoles / media**: ines, game-boy-rom, gba-rom, nds, mega-drive-rom, n64-rom, psx-exe, gamecube-dol, nso, nro (SwitchExecutable 605), godot-pck, unityfs (UnityFs 493+499+91+coverage), swf, lua-bytecode; media assets: dds, glb, ktx, ktx2, ogg-opus, riff-xma2, bink2, vulkan-pipeline-cache (artifacts/mediaAsset 1.4K + gpuAsset 1.1K). About 6.2K src [9.6K tests] plus compression/ (LZ4, LZMA1) used by UnityFS/Switch/UEFI.

**E. Generic**: directory, file, hopper (saved Hopper db), analysis-database, plist, entitlements, unknown. Plus the graph/inventory/extraction layer (inventory/ 3,582, extraction/ 935, ArtifactProvider 870, DesktopApplicationReader 518, DesktopFileInspection 544): about 8.3K src.

### 2.2 External tools vs libraries inside src/artifacts (VERIFIED by import grep)
- No archive format uses an external extractor except DMG (`/usr/bin/hdiutil`) and Apple asset catalogs (`/usr/bin/assetutil`). Everything else is hand-written TypeScript over bounded positional reads.
- npm libs imported in src/artifacts: `plist` (10), `@zip.js/zip.js` (7, plus 6 in resources), `@xmldom/xmldom` (3), `zod` (2), `canonicalize` (1), `@bufbuild/protobuf` (1, Android OTA). Native zlib/zstd/crc32 from `node:zlib`.
- The cost of "hand-written everything" is the safety envelope: every reader has `*.boundaries.test.ts` and `*.test.ts`, stable-file observation (re-stat after read), read budgets (artifactReadBudget.ts), traversal/zip-bomb admission (artifactExpansionAdmission.ts), and cancellation. Test volume is 75.9K lines.

### 2.3 Windows/Linux/Java/.NET/web relevance (INFERRED classification)
- Keep for a bank (enterprise): zip/jar/war/ear, tar/ar/deb, oci, msix/appx, pe/elf, .NET (assembly, bundle, resources, baml), asar/node-sea/bun/deno/pyinstaller/javascript-bundle/source-map, release-exposure, sqlite, evtx/lnk/prefetch/mft/journal/auditd/k8s-audit, iso9660, pcap, yara. Roughly 25-30K of the 54.6K src lines and 35K of the 76K test lines. The big-ticket items to keep are ReleaseExposure (4K), JS-runtime packagers (11.6K), tar/ar (1.9K), .NET (1.8K) and the inventory/graph layer (8.3K).
- Likely prunable (mobile/firmware/games/Apple): Android* + wxapkg 3.5K, Apple (dmg/pkg/img4/pef/macho/nib/asset catalog) ~10K, firmware ~4.2K, games/media/gpu assets ~6.2K, plus src/uefi, src/firmware. Roughly 24-27K src lines and ~40K test lines, i.e. about half of src/artifacts. The `ArtifactFormatId` enum entries for them must also be removed from the domain/contract schemas (INFERRED coupling: formats are in a zod enum shared with MCP tool schemas and `advertised-schemas` snapshots, scripts/verify/advertised-schemas/tools has 294 JSON files).
- Caveat: a bank that ships Android/iOS apps (apk/ipa, wxapkg) may still want apk/ipa since those are plain zips; the cost is in the deep Android image formats, not apk.

## 3. Other infra modules

| Module | Purpose | Size src/test | Dependencies / external binaries |
|---|---|---|---|
| src/compression | LZ4 block, LZMA1 (alone), Unity LZMA block decoders (hand-written; header says derived from LZMA SDK spec/LzmaDec.c) | 586 / 335 | none. (LZMA1 hand decoder; separate `@napi-rs/lzma` for xz in deb/uefi; `lzma-purejs` is also in package.json deps, used by UEFI/Unity, INFERRED from grep list) |
| src/captures | Wrapper over Wireshark `tshark` for capture inspection, field-glossary cache, packet output parsing | 893 / 769 | external `tshark` (Wireshark 4.x/5.x). REA does not install it (pcap/PcapConfiguration.ts:58) |
| src/pcap | pcap analysis provider: runs `tshark` + `capinfos`, bounded output, DNS wire parse (hand), HTTP URI extraction | 4,092 / 2,030 | external `tshark`, `capinfos` (env REA_TSHARK_COMMAND / CAPINFOS_COMMAND); `jsonc-parser` |
| src/oci | Parse OCI image layout (index/manifest/config/layer tars), report layers, files, whiteouts, secrets-ish metadata | 2,611 / 4,122 | none (zod, node:zlib) |
| src/deb | .deb parser: ar members, control.tar, data.tar (gzip/zstd/xz/none), maintainer scripts, file list | 2,294 / 2,364 | `@napi-rs/lzma` (native xz decode) with explicit "unavailable" binding; node:zlib |
| src/sqlite | Read-only inspection of SQLite DBs on a snapshot, with limits, in worker thread | 3,052 / 417 | `node:sqlite` built-in (Node >= 22.5), no npm dep |
| src/yara | Run YARA / YARA-X over artifacts with rule-include resolution, bounded JSON output parsing | 2,815 / 1,100 | external `yara` (4.x) or `yr` (YARA-X); env REA_YARA_COMMAND (yara/YaraProviderIdentity.ts:14-26); `stream-json`, `stream-chain` |
| src/gpu | Parse CUDA fatbins / PTX / cubin / AMD code objects / offload bundles; kernel inventories | 4,923 / 1,012 | none external (hand parsers); `@msgpack/msgpack` for AMD metadata; lz4/zlib/zstd |
| src/filesystem | TOCTOU-safe primitives: owned file handles, stable-read with re-stat, staged output publication, change-time baselines, caller-path canonicalization | 1,721 / 0 (tested via artifacts/resources tests) | node:fs only |
| src/resources | Artifact reader abstraction, budgets, resource scope/cleanup leases, SafeOutputTree (safe extraction), ZIP reader, ASAR header, TextFileWrite | 8,424 / 3,088 | `@zip.js/zip.js` |
| logger*, homeDirectory | pino logger to stderr (13 lines), cliLogging (181), home resolution (39) | tiny | `pino` |

Relevance to enterprise: pcap/captures (network forensics, optional), yara (malware triage, optional), oci/deb (container/Linux packages: yes), sqlite (app data: yes), gpu (almost certainly not needed), compression (needed only by Unity/Switch/UEFI/Android/gpu; INFERRED prunable if those are cut, except xz for deb).

## 4. scripts/ (VERIFIED: `find scripts -type f` = 1,055)

By directory (files / lines of code excluding JSON):
| Dir | files | lines | What it is |
|---|---|---|---|
| scripts/verify/ | 437 (303 JSON) | 20.8K | Verifier support: `advertised-schemas/` 297 files (294 JSON snapshots, one per MCP tool, used to detect contract drift), `baselines/`, `clients/` (24, per-agent-client verifiers), android/apple/firmware/javascript/jvm/managed/recorded-crash/termux subdirs |
| scripts/lib/ | 261 | 31.4K | Shared helpers for verifiers/e2e (browser e2e fixtures, artifact e2e, agent evaluation harness, advertised-catalog, arm-objcopy, etc.) plus shipped runtime launchers (cli-compiled-runtime.mjs, runtime-admission.mjs, cli-process-environment.mjs are in package.json `files`) |
| scripts/ci/ | 60 | 11.4K | CI orchestration: change planning, test selection/sharding, timing history, npm release state/recovery/attempt, pr-ci-health, qualified-package envelope, codeql scope. Used by 43 workflow files (.github/workflows, 5,987 lines total) |
| scripts/fixtures/ | 42 | 3.2K | Source for test fixtures (C/asm for binary layout, browser sites, android/apple/dotnet-bundle/firmware/flutter/harmony fixtures, evm solidity, mitmproxy generator) |
| scripts/lint/ | 36 | 2.2K | Custom lint rules (no-buffer-deep-equality, cancellation-cause, comment rules) |
| scripts/verify-tools/ | 2 | - | skill JSON |
| scripts/ top level | 217 | 76.8K incl. below | see next |

Top-level 217 files (VERIFIED by name listing):
- ~155 `verify-*.mjs`: live end-to-end verifiers against real third-party tools. Families: real-ghidra-* (about 40 for different architectures/loaders: arm, mips, ppc, riscv, xtensa, 6502, m68k, dol, switch...), real-hopper-*, real-ida, real-cutter, real-kuna, real-browser/real-electron, browser-* (about 12), *-client (claude, codex, cline, gemini, qwen, grok, copilot, commandcode, deepseek, omp, opencode: agent-client registration checks), package-* (about 17: pack/install/setup/update/home/mcp/platform of the npm package), release-*, windows-native-*, wasm-*, pcap/packet-capture/qlog/http3 captures, jvm/apktool/adb/apk-signature, frida, evm/solidity, go-binary, il2cpp, flutter, node-sea/bun/deno standalone, test-temp-hygiene/test-discovery/module-boundaries (repo hygiene).
- Build/generate: bundle-runtime, build-windows-native, build-ghidra-nativeaot, build-conformance-fixtures, generate-* (package metadata, product catalog, skill metadata, error schema, third-party inventory, completion ledger, wpf baml known types, nativeaot fixtures), record-mcp-catalog/cli-commands/catalog-digests (the "recorded catalog" that doctor compares against), prepack, prepare, clean-build-output.
- Release: release-notes, release-npm-tag, release-proposal (release-please config also at repo root).
- Test runners: run-vitest, run-exact-tests, run-development-tests, run-exclusive(-command), run-turbo, run-typescript, run-python-tests, scan-todos, check-doc-facts, check-knip-build, check-dependency-install.
- Website (Python): website.py, website_*.py, test-website-*.py, audit-website-links, prepare-website (a website/ directory exists in the repo).
- Shipped at runtime (listed in package.json `files`): rea.mjs (bin entry), plugin-mcp-launcher.mjs, rea-android-workspace-guardian.mjs, electron-active-hook*.cjs, hopper-demo-x11.py, prepack/prepare, windows-native-ui-worker, windows-process-sample-worker, verify-windows-native-artifact. These are product, not tooling.

What is needed to keep the project healthy (INFERRED): about 3-4K lines: build/bundle, typecheck+lint, test runner, package smoke (`pack -> install -> run setup/doctor`), release workflow, one advertised-schema snapshot check, dependency audit/licence inventory. The per-provider "real-ghidra-*" matrices are only needed if you keep that provider and architecture coverage. package.json has 262 npm scripts (142 match setup/doctor/install/release/verify) and 43 CI workflows; this is the largest maintenance burden in the repo after the code itself. Note that `turbo.json`, `stryker` mutation testing, `knip`, `jscpd` and `architecture-guards` are all wired into `check`.

## 5. Setup / doctor / installer flows

**install.sh (VERIFIED, 180 lines bash)**: macOS/Linux only. Checks node/npm versions (22.23.4+ / 24.22.1+ / 26.12.1+), resolves latest GitHub release tag via curl to api.github.com unless `--version`, runs `npm install --global rea-agents@X` (Linux uses `--prefix ~/.local`), verifies installed version equals requested, warns on PATH shadowing, then starts `rea setup` if a TTY. Supports `--dry-run --no-setup --verbose`. No Windows path here (Windows uses the npm package + native addon, INFERRED).

**`rea setup` / `npx rea-agents setup`**:
- CLI: src/cli/setupCommands.ts 445, interactiveSetup.ts 399 (@clack/prompts), mcpRegistration.ts 418, updateNotice.ts 357 (about 1.6K).
- Application: Setup.ts 793, SetupPlan 483, SetupHost 516, SetupClientConfiguration 1,548, SetupSkill 747, SetupInstallFailure 265, SetupCleanupOwner 238, SetupDesktopBuild 181, etc.
- It (1) discovers state, (2) plans actions, (3) optionally installs Hopper (Mac: MacHopper.ts 635; Linux: LinuxHopper 841 + LinuxHopperPublisher 1,116 with PGP signature check via openpgp; HopperDownload 313; HopperReleaseFeed 216), (4) detects installed agent clients and writes their MCP configuration (JSON/TOML/YAML files with backup, transaction/rollback, atomic write via `write-file-atomic`), (5) installs the REA "skill" into those clients, (6) runs a doctor summary and prints next steps. `--yes`, `--dry-run`, accessible prompts are supported; there is recovery/rollback (Setup.recovery.test.ts 1.2K lines).
- Supported agent clients: about 40 (VERIFIED names in application/SupportedClients.ts): claude_code, claude_desktop, codex, cursor, codebuddy, cline, gemini_cli, windsurf, devin, opencode, antigravity, copilot_cli, commandcode, qwen_code, kimi, vscode, trae, workbuddy, lm_studio, grok_build, omp, pi, hermes, qoder, droid, zcode, dsh, freebuff, kiro, mastracode, zed, amp, mcporter, fx, junie, goose, kilo, muse, vibe, grok_bot. Each has its own config path/format quirks. This client-config machinery (ClientConfiguration*, ClientRegistration*, SupportedClient*, McpRegistration*, Uninstall*, per-client settings) is the bulk.
- Size of the whole setup/doctor/registration/Hopper-install family under src/application: **28.4K src lines + 13.3K test lines** (VERIFIED by file-glob union; application/ total is 334 files, 92K lines including tests and unrelated application services).

**`rea doctor`**: application/Doctor.ts 1,467 + DoctorDiagnostics 570 + DoctorScope 379 + DesktopBuildDoctor 398, plus src/doctorRuntime.ts (854, the real host: probes providers, reads saved registration, resolves tools) and src/mcpDoctor.ts (687, spawns the production MCP server through OwnedMcpClient, times each startup phase against budgets, compares the tool catalog against `recordedMcpCatalog` digest). Checks provider readiness for hopper, ghidra, ida, jadx, kuna and desktop_build (domain/doctorProviderIds.ts:3-10), client registration alignment, skill identity, a target app path, and resource cleanup.

Rebuild cost: for a bank targeting 2-4 internal agent clients (e.g. Claude Code, Codex, Cursor, VS Code), a rewrite of setup could be about 1.5-2.5K lines. Doctor reduces to a ~500-line "provider found + version + MCP handshake" check.

## 6. Rebuild difficulty per component (INFERRED judgments, based on VERIFIED size/complexity)

| Component | Difficulty | Why |
|---|---|---|
| Process supervision, Linux | Medium-High | Correctness is subtle (PID reuse, escapees, zombies). Simplifies a lot with cgroup v2 / pidfd but needs privilege/delegation assumptions. Needs a real chaos test suite. |
| Process supervision, Windows | High | Native Job Object code (C++ addon or FFI), handle-leak and DACL subtleties; REA ships 2.3K C++ plus a build lane requiring MinGW. |
| Process supervision, macOS | High | No cgroups/jobs; REA compiles a Swift helper at runtime. Drop if not required. |
| Process capture/harness | Medium | Product feature; node-pty + xterm; large but mostly plain logic. |
| Artifacts: zip/jar/war/tar/ar/deb/oci/asar | Medium | Well-specified formats; difficulty is bounded-read safety, zip-bomb/traversal rules. Could use zip.js/yauzl style libs but REA chose hand-written for resource bounding. |
| Artifacts: pe/elf/.NET | Medium-High | .NET metadata tables and bundle format; PE/ELF are decoder-heavy (partly outside this area). |
| Artifacts: pyinstaller / node-sea / bun / deno | Medium | Reverse-engineered undocumented layouts; version drift. 8K src total. |
| Release-exposure reader | Medium | 4K src; mostly rule logic and bounded scanning. |
| Android/Apple/firmware/game/media formats | Low per format, High in aggregate | Each is small and spec'd, but there are ~50 of them with 60K+ lines of tests. Prune. |
| NativeDmg | High (and macOS-only) | hdiutil attach lifecycle, ownership of mounts, existing-attachment refusal. |
| sqlite | Low | node:sqlite plus worker and limits. |
| yara, pcap, captures | Low-Medium | External-binary wrappers; difficulty is bounded output parsing and version compatibility (yara vs yara-x JSON). |
| gpu | Medium | Parsers for CUDA/AMD containers; only if wanted. |
| compression (lz4/lzma1) | Low-Medium | Could use libs; REA hand-wrote to bound memory and support cancellation in workers. |
| filesystem/resources safe-IO core | Medium | Small but pervasive; design once and reuse. |
| scripts / CI | Medium-High (volume) | 1,055 files, 43 workflows; mostly verification of third-party tool behavior. Keep only what covers retained features. |
| setup/doctor/installer | Medium (volume) | Lots of per-client config quirks; cut clients to cut work. |

### 6.1 External executables used in this area (VERIFIED)
- `ps` (/bin/ps, /usr/bin/ps, NixOS path; src/process/systemPs.ts:3-14)
- `prlimit` (/usr/bin/prlimit; LinuxLimiterAdmission.ts:178)
- `taskkill.exe` (ProcessOwnership.ts:264), `cmd.exe` (WindowsBatchCommand.ts:71)
- `xcrun` + `swiftc` (DarwinProcessRunTokenReader.ts:469, DarwinHelperCache.ts:155) and `/bin/ls`(DarwinHelperCache.ts:220)
- `/usr/bin/hdiutil` (NativeDmgArtifactReader.ts:45), `/usr/bin/assetutil` (AppleAssetCatalogAnalysis.ts:69)
- `tshark`, `capinfos` (Wireshark), `yara` or `yr` (YARA-X)
- `/bin/sh` (AubeBinShim.ts:36)
- Provider tools invoked from other areas (not mine): Hopper, Ghidra, IDA, Cutter, jadx, apktool, adb, frida, etc.
- Shell used by installer/scripts: bash, curl, node, npm; build lane: MinGW-w64 g++/dlltool, tar; Python for website scripts and bridges.

### 6.2 npm dependencies seen in this area's imports (VERIFIED by import grep) and full production dep list
In this area: `plist`, `@zip.js/zip.js`, `@xmldom/xmldom`, `zod`, `canonicalize`, `@bufbuild/protobuf`, `@msgpack/msgpack`, `@napi-rs/lzma` (xz), `jsonc-parser`, `stream-json`, `stream-chain`, `@lydell/node-pty`, `@modelcontextprotocol/client`, `openpgp`, `pino`, `@clack/prompts` (setup), `write-file-atomic` (setup writes, INFERRED), plus node built-ins (`node:sqlite`, `node:zlib`, `node:child_process`, `node:worker_threads`).
Full dependency list in package.json (45 production, 1 optional `frida`, 30 dev): @babel/parser, @babel/types, @bufbuild/protobuf, @clack/prompts, @jridgewell/trace-mapping, @lydell/node-pty, @modelcontextprotocol/client+server (2.4.0), @msgpack/msgpack, @napi-rs/lzma, @toon-format/toon, @xmldom/xmldom, @xterm/addon-serialize, @xterm/headless, @zip.js/zip.js, ajv, ajv-formats, canonicalize, cborg, cross-spawn, diff, evmole, graphql, har-schema, ignore, isomorphic-git, jsonc-parser, lossless-json, lzma-purejs, openpgp, parse5, pino, playwright-core, plist, saxes, semver, smol-toml, stream-chain, stream-json, tokenx, write-file-atomic, ws, yaml, zod; optional frida.
Engines: Node ^22.23.4 || ^24.22.1 || >=26.12.1 (strict, because of node:sqlite and zlib zstd).

## 7. UNVERIFIED / could not determine
- Exact per-format line counts for formats implemented in directories outside src/artifacts (uefi, firmware, dotnet, domain/*): sizes above are glob-based and approximate (glob overlaps possible, e.g. "Ar*" fixed once; Apple group includes DMG/PKG/MachO).
- Whether `lzma-purejs` is actually used in production paths (grep found `@napi-rs/lzma` in deb/uefi/compression only; lzma-purejs usage not located in my modules).
- Whether evtx, windows-shortcut, python-pyc, jvm-class, labview readers live under src/artifacts or other dirs. I did not locate them in src/artifacts.
- I did not execute the test suites, so I cannot confirm they pass or how long they take. I did not measure runtime/memory behaviour.
- The claim that cgroup.kill/pidfd would simplify the design is my engineering judgment, not tested.
- Windows behaviour of install flow (install.sh is POSIX only; the Windows installer path is not located; likely `npm i -g` plus portable package script package-portable-windows.mjs).
- Which of the ~40 agent clients are actually exercised by CI vs only by unit tests (scripts/verify-*-client.mjs exist for about 11).
- Contents of tests/ (3,520 files), website/, docs/ and skills/ were out of scope.
- Line citations for the failure-mode list are to test titles (names only; I did not read each test body).
