# 07 - Firmware, embedded, misc formats, native/, third_party/, license audit

Repo: /home/user/morluto/rea (rea-agents 7.1.0, MIT, copyright 2026 morluto; LICENSE:3). Read-only.
Labels: VERIFIED = read in file/command output; INFERRED = deduced.
Line counts: `prod` excludes `*.test.ts` and `*.fixture.ts` (VERIFIED by wc). Test code is large (typically 0.7-0.9x of prod).

## 0. Headline findings
- REA does not bundle any GPL/AGPL code. Copyleft exposure is: (a) `openpgp@6.3.3` LGPL-3.0+ in the runtime npm graph (the only real copyleft runtime dependency); (b) `frida@17.31.1` LGPL-2.0 WITH WxWindows-exception-3.1, optional; (c) the Windows addon statically links the GCC/MinGW runtime (GPLv3 with the Runtime Library Exception); (d) bring-your-own tools that REA only invokes: GDB (GPL-3), Unicorn 2.1.2 (GPL-2), OpenJDK (GPLv2+CPE). The "bundled" vs "BYO" split is stated in THIRD_PARTY_NOTICES.md:8-12, 60-62.
- third_party/ is mostly empty git submodule pointers plus README/LICENSE records. binwalk, unblob, ghidra-nativeaot, jadx-headless-mcp and wakaru are gitlinks that are empty in this shallow clone (VERIFIED: `ls third_party/binwalk` is empty; .gitmodules lists 5). Submodules are for inspection only and "are not included in the npm package" (THIRD_PARTY_NOTICES.md:62).
- native/ is one Windows-only C++ Node-API addon (5.5K lines C++), not Rust. About 40% of it (ui.cc) is UI automation that a bank may not need. The rest is security boundary code (handles, Job Objects, DACLs) that is hard to rebuild.
- The firmware/embedded domain is very large (about 43K prod lines across firmware + uefi + domain/firmware + iso9660 + evtx + formatMetadata + evm) and is of low relevance to a bank modernizing Windows/.NET/Java/web apps. It can be pruned almost entirely.

## 1. Capability list and size

| Area | Prod LOC (test LOC) | What it does | External tool needed | Bank relevance |
|---|---|---|---|---|
| src/firmware (30 files) | 4,759 (3,730) | MCP tool adapters: `extract_firmware`, `inspect_firmware_regions`, `inspect_devicetree`, `inspect_esp_nvs`, `inspect_firmware_vector_table`, `inspect_firmware_mmio`, `inspect_firmware_architecture_candidates`. Wraps Binwalk (inspection) and Unblob (extraction) as subprocesses via `REA_BINWALK_COMMAND` / `REA_UNBLOB_COMMAND` (src/composition/capabilityServices.ts:593,597; src/contracts/firmware/firmwareToolRequirements.ts:26,33). Staging budgets, deadlines, report parsing, symlink publication (FirmwareProvider.ts:483,568,580). | Binwalk 3.1.0 and Unblob 26.6.4, both user-supplied (MIT). Unblob in turn needs its own extractor binaries (INFERRED from upstream design; not in repo). Feature is disabled unless the commands are set and the host is supported. | Low |
| src/domain/firmware (100 files) | 29,221 (22,548) | Pure TS parsers: Android OTA payload (1,544), Android sparse and super image, vbmeta (1,152), DTBO, UBI image (2,039), romfs (1,123), devicetree/FIT (devicetree*.ts, fitImage.ts), ESP flash/image/NVS/partition table/OTA data (esp*.ts), UF2, DFU-SE, Intel HEX/SREC, MCUboot, vector tables for ARM/AVR/M68k/RISC-V, ARM exceptions, literal-pool and MMIO synthesis (2,276 + 1,332), SVD XML peripherals, hardware-instruction classifiers (x86/RISC-V), crc32 complement. | None (pure TS). Uses `@bufbuild/protobuf` for the OTA payload (androidOtaPayload.ts:14). | Low; Android OTA/vbmeta only matters if the bank has mobile device work |
| src/uefi (33 files) | 6,474 (5,428) | UEFI firmware volume, FFS file and section parsing, NVRAM (EDK2 and generic), image scan, LZMA worker (UefiLzmaWorker.ts:1-40 uses `lzma-purejs` plus a BCJ x86 filter adapted from public-domain Bra86.c, THIRD_PARTY_NOTICES.md:27-29). Tools `extract_uefi_firmware`, `inspect_uefi_firmware`, `inspect_uefi_nvram`. | None (pure JS LZMA) | Low (only bootkit/platform-security work) |
| src/domain/iso9660 (6 files) | 1,350 (1,201) | ECMA-119 volume descriptors, directory records, members (iso9660Structures.ts:1-25) | None | Low-Med (installer media, forensic) |
| src/domain/evtxArchive (7 files) | 1,085 (1,274) | Windows EVTX archive parse, CRC check, event XML decode, query (parseEvtxArchive.ts:1-12). Tool `inspect_evtx_archive`. | None | Medium: Windows event logs are plausible for a bank incident/ops context |
| src/domain/formatMetadata (17 files) | 3,280 (0 here; tests elsewhere) | Zod metadata schemas for dozens of formats: firmware (UF2, MCUboot, Image4, Qualcomm MBN), Android, macOS pkg, PEF, GPU assets, handheld ROMs, PSX EXE, SWF, MQL, JAR, JVM class, .NET assembly/resources, K8s audit, packages/game (firmwareMetadata.ts:1-40; file list VERIFIED). | None | Mixed. JAR/JVM class/.NET assembly schemas are relevant; ROM/PSX/GPU/SWF/MQL are not |
| src/evm (19 files) | 2,159 (1,186) | Smart-contract interface recovery: selectors, args, mutability, via `evmole@0.10.1` JS/WASM in an owned worker with a 256 MiB heap, plus Solidity metadata and IPFS hash parsing (EvmoleInterfaceWorker.ts; EvmoleRelease.ts:1-2). Tool `inspect_evm_interface`. | `evmole` npm (MIT, WASM). No node/RPC. | Low (only if the bank has blockchain/DeFi products) |
| src/erlang (5 files) | 597 (665) | BEAM chunk parser (BeamParser.ts 443). Skimmed; another analyst covers it. | None | Low |
| src/providers (34 files) | 3,913 (3,553) | NOT format analysis: generic provider plumbing. `NativeCommandRunner.ts` (657) and `runOwned.ts` (555) run owned child processes with ownership/cleanup (OwnedCommandCleanup.ts), failure classification, bridge startup coordination. Needed for every external-engine integration (Ghidra, jadx, binwalk, etc.). | None | Keep: core |
| src/domain/process (26 files) | 4,453 (5,396) | Process-capture data model: scenario, capture with terminal frames, trace specification/evaluation, comparison/diffing of runs (processCapture.ts, processComparison.ts 914). Pure domain logic. | None | Medium: behaviour-parity testing of legacy apps vs rewritten apps is a natural bank use case. Keep. |
| src/process (outside my list, noted) | 26,155 lines | Actual process spawning/inspection; not analyzed here (INFERRED from line count and imports in NativeCommandRunner.ts:5-9). | n/a | Core |
| src/domain/linux (11 files) | 3,323 (1,098) | Log/record parsers: systemd journal (688), Kubernetes audit record/log/probe (626/604/350), utmp (486), auditd (483). Skimmed (first lines read). | None | Low-Med (K8s audit if the bank runs K8s) |

Total of the rows above excluding src/process, providers, domain/process, linux, erlang: about 48K prod lines, about 36K test lines.

Relevance verdict (INFERRED): for a Windows/.NET/Java/web modernization, firmware, UEFI, ESP/UF2/DFU, MCUboot, devicetree, MMIO/vector-table, Android OTA/vbmeta, ISO9660, EVM, BEAM, ROM/PSX/SWF/GPU metadata and Binwalk/Unblob are all low or none. Keep or evaluate: EVTX, process capture/compare, JAR/JVM/.NET metadata schemas, provider plumbing.

## 2. native/ directory
- VERIFIED: only `native/windows/` exists. It holds src/*.cc and *.hpp files, 5,489 lines of C++, and a README. No Rust and no C elsewhere.
- Files: addon.cc 212, filesystem.cc 860, process.cc 500, process_sample.cc 843, ui.cc 1,672, process_identity.hpp 498, authority.hpp 257, handle_close.hpp 190, private_dacl.hpp 85, plus two test files (254, 118).
- What it does (native/windows/README.md):
  - One Windows x64 Node-API 8 addon (`rea-windows-x64.node`).
  - Admits input files only from fixed local NTFS/ReFS volumes. It opens every path component with OPEN_REPARSE_POINT, holds handles that deny replacement or writing, and snapshots through a 64 KiB buffer with a digest.
  - Creates private runtime roots with `NtCreateFile` and a protected DACL (current user and SYSTEM only).
  - Launches processes suspended into a Job Object via `PROC_THREAD_ATTRIBUTE_JOB_LIST`, with kill-on-close, a memory limit and a completion port, and kills descendants on owner death.
  - Samples processes (process_sample.cc) and automates Windows UI (ui.cc).
- Build and ship:
  - Built on Linux with MinGW-w64 `x86_64-w64-mingw32-g++` and `dlltool` via `npm run build:windows-native`. It statically links the GCC runtime.
  - The Node-API headers come from Node 22.19.0 and are SHA-256 pinned.
  - Output is `native/windows/build/rea-windows-x64.node` plus `manifest.json`, which are listed in package.json "files" (package.json:98-99). Release CI builds them and `prepublishOnly` rejects stale ones.
  - The loader checks version, ABI, PE architecture and SHA-256 and has no override. The build/ directory is gitignored.
  - A source checkout has no addon unless it is extracted from the matching npm tarball.
- Licence: REA code is MIT, but the binary statically links the MinGW-w64 and GCC runtime. See the audit below.
- Bank relevance (INFERRED): Windows is the bank's main target, so the process and filesystem hardening may matter if the rebuilt tool runs untrusted legacy binaries or reads user-supplied files. A rebuild could instead use Rust (windows-sys) or a C#/.NET host with equivalent Win32 calls.

Other native things (VERIFIED from package.json "files"): bridge/native/*.swift (macOS UI, process token reader), bridge/native/rea_lldb_tracer.py, plus Python/Java bridges for Ghidra, IDA, Hopper, Cutter, jadx, mitmproxy. These are not in my area but are shipped source.

## 3. LICENSE AUDIT
Method: read THIRD_PARTY_NOTICES.md (144 lines, fully), licenses/README.md, licenses/upstream-sources.json, third_party/README.md and per-tool READMEs, package.json, and licenses/npm-dependencies.txt (952 locked packages: 195 runtime, rest dev/optional). The npm license values are lockfile declarations, not legal assessment (npm-dependencies.txt:3).

### 3a. Distribution model (VERIFIED)
- The npm package includes dist, scripts, bridge sources, skills, the Windows .node addon, licenses/, THIRD_PARTY_NOTICES.md and the third_party README/LICENSE files (package.json "files").
- Ghidra, jadx, binwalk, unblob, wabt, IDA, GDB and others are NOT bundled. They are bring-your-own through environment variables such as `REA_BINWALK_COMMAND`, `REA_UNBLOB_COMMAND`, `REA_WABT_BIN_DIRECTORY` and `REA_JADX_MCP_JAR`.
- REA says it "never downloads engines during analysis" (third_party/README.md).

### 3b. Component table
| Component | Version | License | How used | Bank risk |
|---|---|---|---|---|
| REA itself | 7.1.0 | MIT | the repo | None |
| openpgp (npm) | 6.3.3 | LGPL-3.0+ (declared) | Runtime npm dependency. Used by src/process/DetachedPgpSignature.ts (detached PGP signature verification). | AMBER. The only LGPL runtime dependency. Dynamic use via npm is normally fine; it still needs a replace-the-library right and notice handling if redistributed. Avoidable by rebuild (use a different signature verifier, or drop the feature). |
| frida (npm, optional) | 17.31.1 | LGPL-2.0 WITH WxWindows-exception-3.1 | optionalDependency; src/frida/* instrumentation. The npm archive omits a standalone licence file (THIRD_PARTY_NOTICES.md:40-45). | AMBER/low. The wxWindows exception relaxes LGPL for binary distribution. Optional and avoidable. |
| MinGW-w64 runtime and GCC runtime (libgcc/libstdc++) | MinGW v12.0.0 notice snapshot; GCC 14.2.0 texts (compiler in CI not pinned) | GPLv3 + GCC Runtime Library Exception 3.1; MinGW-w64 runtime mixed permissive/ZPL/etc. | Statically linked into the shipped Windows .node addon (THIRD_PARTY_NOTICES.md:24). | AMBER. The exception covers eligible compiled combinations; keep the notices. Avoidable by building with MSVC or Rust. |
| Node.js headers | 22.19.0 | MIT (+ component notices) | Node-API headers used to build the addon; not bundled. Runtime is caller-supplied. | Low |
| GDB | any | GPL-3.0-or-later | BYO, optional pwndbg core-file flow | GPL tool, executed separately, not linked. Low-Amber. |
| Unicorn | 2.1.2 | GPL-2.0 | BYO Python package used by pwntools PLT emulation | GPL, caller-installed. Low-Amber. Avoidable. |
| OpenJDK | any | GPLv2 + Classpath Exception | BYO for Ghidra/jadx | Low (Classpath exception) |
| Ghidra | 12.2 | Apache-2.0 (NSA; component licences; GPL support programs under `GPL/`) | BYO. REA ships 12.2 licence/NOTICE copies and Java bridge sources (bridge/ghidra/*.java) that are loaded into Ghidra. | Low, but the Ghidra distribution has its own GPL support programs. Verify what the bank's approved Ghidra build contains. |
| jadx / jadx-headless-mcp | JADX 1.5.6 / v0.8.0 | Apache-2.0 | BYO JAR; submodule inspection only. NOTE: third_party/README.md says both v0.8.0 (submodule) and v0.7.1 (the SHA-pinned JAR). Inconsistent. | Low |
| Binwalk | v3.1.0 (4fdab3d...) | MIT | BYO subprocess; submodule, not shipped | Low. Note: upstream Binwalk 3 is Rust (INFERRED). |
| Unblob | 26.6.4 | MIT (the tool); its extractors it shells out to (7z, squashfs-tools, etc.) have their own licences, some GPL | BYO | Low for the tool; Amber for transitive extractors (INFERRED, not in repo) |
| ghidra-nativeaot | effeb734 | MIT (Washi) | NativeAOT parser in REA is derived from it | Low; keep attribution |
| dotnet/runtime NativeAOT layouts, dotnet/wpf BAML known types | a3b2d40, bddc429 | MIT | Data/layout definitions copied/generated into REA source | Low |
| EVMole (npm evmole) | 0.10.1 | MIT | runtime npm dependency (WASM) | Low |
| WABT | 1.0.42 | Apache-2.0 | BYO executables (wasm-validate, wasm-objdump, wasm2wat) | Low |
| pwntools | 4.15.0 | MIT with GPL/BSD component qualifications | BYO Python, adapter in bridge/pwntools | Low-Amber (bundled GPL parts in upstream) |
| pyelftools | 0.33 | Public domain plus bundled Construct | BYO | Low |
| pwndbg | 2026.09.15 | MIT | BYO debugger extension | Low |
| pefile | 2024.8.26 | MIT | Import-hash ordinal tables derived from it (copied data) | Low |
| microsoft/uf2 | cf3bd7f | MIT | UF2 family name table copied | Low |
| Bra86.c (Igor Pavlov / EDK2) | 556dcfb | Public domain | Code adapted into the UEFI BCJ decoder | Low |
| lzma-purejs (npm) | 0.9.3 | "BSD" (non-SPDX, ambiguous) | runtime; UEFI LZMA | Low, but ambiguous licence text; avoidable (@napi-rs/lzma or hand-written decoder; REA already has src/compression/Lzma1.ts) |
| @napi-rs/lzma | 1.5.3 | MIT declared; archive has no licence text | runtime | Low; documented attribution gap |
| clean-git-ref 2.0.1 / minimisted 2.0.1 | | Apache-2.0 / MIT declared; no licence text in archives | runtime transitive | Low; documented gap |
| commander 2.0.0 | | UNDECLARED | runtime transitive | Low-Amber; no licence declared (npm-dependencies.txt) |
| Other npm runtime (195 packages) | | MIT 148, ISC 16, Apache-2.0 10, BSD variants 9, BlueOak 3, 0BSD 1, others combos | runtime | Low |
| Dev tooling: lightningcss (+11 platform packages) | 1.33.0 | MPL-2.0 | dev/optional only (VitePress website) | Low, not shipped in runtime |
| Dev: CC-BY-3.0/4.0 items, Python-2.0/PSF-2.0 | | | dev only | Low |
| Website dinosaur example | | BSD-3-Clause (Chromium) | website asset, not in the npm runtime | Low |
| incur 0.6.1 derived code | | MIT | CLI code derived from a removed dependency | Low |
| patches/release-please+17.11.2.patch | | patch to a dev tool (release-please, Apache-2.0 upstream) | 371 lines applied via `git apply` in scripts/lib/release-proposal.mjs:13,62 | None for runtime; release automation only |
| Commercial tools: IDA Pro/Hex-Rays, Hopper, JEB | | Proprietary | BYO bridges only; no keys shipped | HIGH contractual, not copyleft. JEB EULA restricts public disclosure of decompiled output; IDA EULA governs hosting and extra users (THIRD_PARTY_NOTICES.md:94-112). |
| IDA bridge `ida-pro-mcp` | | MIT (bridge), requires IDA Pro | BYO | See above |
| mitmproxy | 12.3.1 | MIT | BYO capture proxy | Low |
| ADB | | Apache-2.0 (Android SDK has separate terms) | BYO | Low |
| Kuna, Apktool, Wakaru, ILSpy | 1.1000, -, 1.14.0, - | Apache-2.0, Apache-2.0, Apache-2.0, MIT | BYO | Low |
| Python, Electron, Chromium, playwright-core 1.65.2 (Apache-2.0) | | PSF / MIT / BSD / Apache | BYO runtimes (playwright-core is an npm dep) | Low |

### 3c. Commercial/bank-specific restrictions (VERIFIED in text)
- REA's MIT licence "grants no rights to proprietary analysis tools" (THIRD_PARTY_NOTICES.md:4-6). IDA, Hopper and JEB need separate, correctly scoped licences; API or bridge access does not grant extra seats or hosting rights. JEB's EULA restricts disclosure of decompiled output.
- Ghidra carries the NSA disclaimer and component licences. Nothing in the files restricts commercial use of Apache-2.0 tools.
- The notices file admits unverified attribution gaps (clean-git-ref, minimisted, @napi-rs/lzma, frida) and says the inventory is "not a legal assessment" (npm-dependencies.txt:3). A bank legal team should review them.
- If the bank re-bundles anything (Binwalk, Unblob, Ghidra, GDB), the notice says GPL/other source obligations then apply to that distribution (THIRD_PARTY_NOTICES.md:139-144).

### 3d. What a rebuild can avoid
- Avoidable: openpgp (LGPL), frida (LGPL, optional), MinGW/GCC runtime linkage (switch toolchain), lzma-purejs (ambiguous licence), commander 2.0.0 (undeclared), the Unicorn/GDB/pwndbg/pwntools chain (drop ELF/pwn features).
- Not avoidable in principle: the bank's chosen decompiler engines (Ghidra, IDA, jadx), which are BYO either way.
- The firmware engines Binwalk and Unblob and the EVM engine evmole are MIT; dropping the firmware area removes the Unblob extractor dependency chain.

## 4. Rebuild difficulty per sub-area
| Sub-area | Difficulty | Basis |
|---|---|---|
| firmware tool adapters (src/firmware) | Low-Med | Wraps two external CLIs; mostly staging budgets, deadlines, report parsing (FirmwareProvider.ts 739). If feature is dropped: zero. |
| domain/firmware parsers | Med (volume) | Each parser is self-contained binary-format code (29K lines) with fixtures; no external deps except protobuf. Long tail, but each is independent. Prune. |
| UEFI | Med | FV/FFS/NVRAM parsing plus an LZMA worker with BCJ filter; careful bounds checking in 6.5K lines. Prune. |
| ISO9660, EVTX | Low-Med | Well-specified formats, 1.1-1.4K lines each. EVTX is worth keeping. |
| formatMetadata | Low | Schema definitions only; derive from whichever parsers remain. |
| EVM | Low | Thin wrapper over evmole (2.2K). Or drop. |
| providers / process plumbing | High | Owned-process ownership, cleanup, cancellation across platforms (NativeCommandRunner 657, runOwned 555, OwnedCommandCleanup 295; src/process 26K). Correctness-sensitive; rebuild last. |
| domain/process capture and compare | Med | Large Zod schemas and comparison logic (4.5K prod, 5.4K tests). |
| native/windows addon | High | 5.5K lines of Win32 security-boundary code plus a real-NTFS verification lane. Needs Windows CI; UI automation (1.7K) separable and likely droppable. |
| License bookkeeping | Low-Med | Notice generation is scripted (`npm run licenses:generate/check`); a rebuild with fewer deps shrinks the list from 952 to far fewer. |

## 5. UNVERIFIED / could not determine
- Submodule contents (binwalk, unblob, ghidra-nativeaot, jadx-headless-mcp, wakaru) are empty in this shallow clone, so I could not read the pinned source or confirm their licences first-hand. I relied on THIRD_PARTY_NOTICES.md and third_party/README.md.
- No bundled or transitive extractor list for Unblob (and its licences) in the repo; stated as INFERRED.
- The exact compiler/runtime used in release CI for the Windows addon is unpinned (licenses/README.md says so), so its exact runtime licence exposure cannot be fixed.
- Whether any shipped binary other than the Windows .node bundles GPL code: the package ships Swift and Python bridge sources only (INFERRED from package.json "files").
- openpgp is used in src/process/DetachedPgpSignature.ts (grep VERIFIED); I did not read how it is loaded (static import vs dynamic), which matters for LGPL analysis.
- Licences for the 195 runtime packages are lockfile declarations; I did not read the per-package texts in npm-runtime-notices.txt (12K lines).
- I did not run any tests or builds, and did not read implementation bodies of the firmware parsers beyond headers and file sizes; parity claims come from file inventories, not execution.
- Doc inconsistency: third_party/README.md names jadx-headless-mcp v0.8.0 (submodule) and v0.7.1 (the JAR pin).
- src/domain/linux, src/erlang only skimmed per instructions.
