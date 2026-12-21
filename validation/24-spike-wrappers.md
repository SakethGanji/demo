# 24 - Spike: thin wrappers for installer formats and extra RE tools

Date: 2026-12-21. Code: `/home/user/demo/lite-prototype-spikes/wrappers/native_managed/lite/` (`wrapfw.py`, `safeext.py`, `wrappers/*.py`),
tests in `.../native_managed/tests/` (`run_wrappers.py`, `test_hostile.py`, `make_hostile.py`), raw outputs in
`.../wrappers/evidence-samples/` (full budgeted evidence JSON per run) and `.../wrappers/logs/`. Tools installed under `/home/user/spikes-wr/`
(venv, apt packages, downloaded releases, samples). Lite copy only; `/home/user/morluto` and `lite-prototype` untouched; no git run.

## Pre-registered question and success criteria (verbatim)

PRE-REGISTERED QUESTION: can these be added as thin, uniform, safe wrappers cheaply? SUCCESS CRITERIA: (1) a generic wrapper framework <= 250 lines: declarative per-tool spec (command template, input kinds, output parser, limits, version probe, license note), supervised subprocess with timeout/memory/output caps, evidence record (tool, version, input sha256, command, limits, partial flags), 8 KB budget with paging; (2) each individual wrapper <= 120 lines; (3) installer/archive formats: MSI (msitools or equivalent: list tables, extract files, custom actions), CAB, OLE/compound files, NSIS, InstallShield (unshield), RPM, 7z/zip variants; produce a safe-extraction layer (path traversal, symlinks, bombs: ratio/size/entry/depth limits) and list members with hashes; (4) wrappers for capa, FLOSS, diec, ghidriff, YARA, oletools/mdbtools, jdeps: actually INSTALL each (PyPI, apt, Maven Central, release downloads via the allowed proxy; record exact versions and the licenses you can verify from the package metadata; if GitHub releases are blocked, say so and use alternatives), run it on real samples, and show the evidence output; (5) test on real samples: obtain real MSI/CAB/RPM/7z/NSIS/OLE (e.g. an .msi from a NuGet or PyPI package or generated with msitools/wixl, CABs generated with lcab/gcab, OLE docs, an RPM from a public repo) and real PEs for capa/FLOSS/diec; use the PE/ELF samples in /home/user/eval/ for capa/FLOSS/diec too; (6) report license risks (GPL/AGPL tools must be run as subprocesses only; note any that cannot be used) and Linux-headless viability; (7) estimate the cost of each remaining wrapper from the 15-item shortlist in validation/11 that you did not build.

## Verdict: FEASIBLE WITH CAVEATS

Criteria 1, 2, 3 (except one format), 4 (except capa's real rule set), 6 and 7 are met; criterion 5 is met for every format but InstallShield.
Two real gaps: no real InstallShield sample was obtainable (wrapper written, untested), and capa ran only with 3 self-written rules because the
capa-rules repository was not reachable without git (see caveats). Everything else ran on real samples.

## 1. Framework size (criteria 1 and 2)

| Item | Lines | Limit | Result |
|---|---|---|---|
| `lite/wrapfw.py` (Spec, magic-byte input kinds, version probe, argv templating, supervised run, evidence, paging glue) | 204 (165 non-blank/non-comment) | 250 | met |
| edits to existing `lite/common.py` (disk watcher, RLIMIT_FSIZE, no-network flag in `run_supervised`) | ~12 | not counted | disclosed |
| `lite/safeext.py` (safe-extraction layer, shared by all archive formats) | 174 | none set | separate from the framework |
| wrappers: capa 23, floss 16, diec 16, ghidriff 21, yara 17, oletools (olevba+oledir) 24, mdbtools (3 specs) 24, jdeps 21, archive.py (7z, bsdtar, cabextract, msiextract, unshield, msi_tables, msi_table) 35 | 16-35 each | 120 | met (lines are long; even at 3x it fits) |

Reused unchanged from Lite: process-group supervision (timeout, RSS poll, output cap, group SIGKILL), evidence record, 8 KB `view()` and `page`.
Paging verified: NSIS installer with 247 members returns 47 per 7.9 KB page, `next_cursor` fetches the rest.
Evidence carries tool, binary path, version (probed from the tool or pip metadata), licence, input sha256, exact argv, limits (timeout, RSS, output, per-file size, disk cap, network "none"), exit code, `partial`, `unknown`, limitations, and for rule-driven tools a hash of the rules.
Network isolation: every tool runs under `unshare -rn` (empty netns); verified `curl` fails inside it; recorded in evidence; falls back with a limitation if `unshare` is absent.

## 2. Tools: installed, version, licence, real-sample result

Licence column is from package metadata where marked (M), otherwise upstream claim (U), which I could not verify here.

| Tool | Installed via | Version | Licence | Real sample result | Wrapper lines |
|---|---|---|---|---|---|
| capa | GitHub release zip `capa-v10.0.0-linux.zip` (standalone, bundles FLIRT sigs); pip `flare-capa` too | 10.0.0 | Apache-2.0 (M) | ran on ELF `loan_O0` (4 s) and PE `7z2409-x64.exe` (18 s); **only 3 own rules, see caveats** | 23 |
| FLOSS | pip `flare-floss` | 3.2.0 | Apache-2.0 (M) | PE: 11 decoded + 1 tight strings from 7-Zip installer (e.g. `*\shellex\ContextMenuHandlers`), 19 s; Notepad++ installer 35 s | 16 |
| diec (Detect It Easy) | GitHub release `.deb` (needs 10 libqt5 apt packages, runs headless) | 3.10 | MIT (U; deb ships no licence file) | ELF GCC 13.3/GLIBC 2.34 (stripped too); Notepad++ -> "Nullsoft Scriptable Install System 3.09"; 7-Zip exe -> "Sfx: 7-Zip", heuristic packer flag | 16 |
| ghidriff | pip | 1.1.0 | **GPL-3.0 (M)**; doc 11 said Apache-2.0, that was wrong | two builds of a fee function (headless Ghidra 12.2 + JDK 25): `fee` modified, with decompiler diff showing the changed constants, 15-35 s | 21 |
| YARA | apt `yara` (CLI) | 4.5.0 | Apache-2.0 / BSD-3 (M, Debian copyright) | own rule file hashed into evidence; ELF and NSIS PE matched correct rules | 17 |
| oletools (olevba, oledir) | pip | 0.60.2 | BSD (M) | olevba on a real XlsxWriter `vbaProject.bin` and `.xlsm` (5 VBA modules, keyword flag); oledir on LibreOffice `.doc` and on the real MSI | 24 |
| mdbtools | apt | 1.0.0 | GPL-2+ utilities, LGPL-2+ lib (M) | tables, schema, bounded row export on a Jackcess-built `.mdb` (2 rows) | 24 |
| jdeps | JDK 21 (apt) and Lite's JDK 25 | 21.0.13.1 | GPL-2.0+CPE (U) | jackcess-4.0.8.jar (Maven Central): 5 providers, 5 unresolved packages; with `--class-path` of its 2 deps only 1 unresolved | 21 |
| msitools | apt | 0.103 | GPL-3+ utilities, LGPL-2.1+ lib, MS-RL (M) | see formats | in archive.py |
| 7-Zip | apt `7zip`/`p7zip-full` | 23.01 | LGPL-2.1+, BSD-3, public domain, **unRAR restriction** (M) | see formats | in archive.py |
| libarchive bsdtar | apt | 3.7.2 | BSD-2 (M) | see formats | in archive.py |
| cabextract | apt | 1.11 | GPL-2+ (U; no licence line in package copyright) | see formats | in archive.py |
| unshield | apt | 1.5.1 | MIT (M) | **no real InstallShield sample found** | in archive.py |
| also installed, no wrapper: innoextract 1.9 (BSD-3/Zlib, M), gcab 1.6 (LGPL, M), pefile 2024.8.26 (MIT, M), LIEF 1.0.0 (Apache-2.0, M), olefile 0.47 (BSD, M) | | | | | |

Network findings: GitHub **release assets download through the proxy** (diec .deb, capa zip, mdbtools tarball all OK). GitHub repo archives, codeload and the REST API are **403**. PyPI, Maven Central, apt, 7-zip.org and CentOS mirrors work; Fedora mirror URL guessed wrong (404), archive.org 503.

## 3. Installer and archive formats (criterion 3 and 5)

All through `safe_extract(path)`: magic-byte sniff, pick backend, pre-check, contained run, post-verify, members listed with sha256 and nested-archive flags.

| Format | Backend | Real sample | Result |
|---|---|---|---|
| MSI | msiextract (files), msiinfo (tables, any table export incl. CustomAction, Property) | real `7z2409-x64.msi` from 7-zip.org (32 tables, 36 properties, 106 files, 5.85 MB); wixl-built `legacy.msi` | tables listed, 106 files hashed; custom action recovered from the wixl MSI: `RunSetup type 3090 source cfg target "/silent /register"`; absent CustomAction table reported as such |
| CAB | cabextract | gcab-built 2-file cab; MSI's embedded `product.cab` is reachable via 7z on the MSI | 2 files hashed |
| OLE/compound | 7z (streams), oledir (directory), olevba | LibreOffice `.xls`, `.doc`; `vbaProject.bin`; the MSI itself | streams extracted and hashed; `\x01CompObj` etc. listed |
| NSIS | 7z | Notepad++ 8.7.1 installer (diec says NSIS 3.09) | 247 files, 25 MB, includes `$PLUGINSDIR/*`; 0.8 s |
| 7-Zip SFX exe | 7z | `7z2409-x64.exe` | 107 files |
| RPM | bsdtar (libarchive reads RPM payload) | CentOS Stream 9 `which-2.21-30.el9.x86_64.rpm` | 10 files hashed; 1 legitimate relative symlink (`.build-id`) deleted and reported, not kept |
| 7z, zip, jar, OOXML | 7z | built 7z/zip; jackcess jar (722 files); xlsm | all hashed |
| InstallShield | unshield | **none obtained** (archive.org 503, repo tarballs blocked, no apt source) | wrapper exists, parser for `unshield l` is written blind; UNPROVEN |

Not covered: Inno Setup (innoextract installed, no wrapper; a bank estate will have these), WiX bundles/Burn, ClickOnce, MSP patches, `.msm`, split/encrypted archives (flagged, not decrypted).

### Safe-extraction results on crafted samples (`logs/hostile.log`)

| Hostile input | Outcome |
|---|---|
| zip with `../evil`, `/tmp/evil_abs.txt`, `a/../../x` | refused before extraction (traversal), listing returned; no file written anywhere |
| zip with symlink `lnk -> /etc` then member `lnk/passwd_overwrite` | refused (link with unknown target, write-through name); nothing written. Raw `7z x` and `bsdtar` alone also refused to write through the link (separate manual test) |
| zip bomb 3 GiB zeros in 3 MB (1028:1) | refused: size, largest member, ratio |
| 7z bomb 3 GiB in 460 KB (6854:1) | refused |
| zip with 60,000 entries | refused (> 5000) |
| zip with 60-level path | refused (depth) |
| zip-in-zip, 4 copies x 6 levels, 84 MB | each level extracts and flags 4 nested archives without expanding; caller-driven recursion refused at depth 4 (limit 3); disk use stayed ~85 MB per level |
| tar with `../`, absolute path, symlink to /etc, write-through (stands in for RPM/cpio payload) | refused |
| CAB with name `..\..\evil_cab.txt` | cabextract itself sanitised to `xx/xx/evil_cab.txt`; extracted inside root; no escape |
| zip whose headers lie (claims 10 bytes, holds 4 MiB) | 7z honoured the header, wrote 10 bytes, CRC error; reported partial |
| lying extractor writing 2 GiB regardless of headers | disk watcher killed it at 127 MB written (cap 50 MB); RLIMIT_FSIZE stopped a single file at 16 MB |

Canary check: no `/tmp/evil_*`, no `/etc/passwd_overwrite`, nothing beside the output dir after the whole suite.
Known limits of the layer: the disk watcher polls every 0.1 s, so overshoot is bounded by write speed x 0.1 s (127 MB seen on a 50 MB cap) plus the per-file cap; policy refuses a whole archive if any member is unsafe (no "extract only the safe ones"); MSI and CAB traversal were only tested for CAB (hand-built), MSI and RPM-native traversal were not (a hand-built malicious RPM and MSI were not made); the lister for MSI/unshield gives names without sizes, so ratio and size checks are skipped there and only the runtime caps apply (reported as a limitation); no sandbox beyond netns, rlimits, process group and cwd containment: a tool bug that writes via an absolute path would not be caught (the escape check covers only the parent of the output dir).

## 4. Licence risks (criterion 6)

- Run as subprocess only, never imported or linked: ghidriff (GPL-3.0, corrects doc 11), msitools utilities (GPL-3+), mdbtools utilities (GPL-2+), cabextract (GPL-2+), jdeps/JDK (GPL-2+CPE), Detect It Easy (MIT claimed, unverified). The framework only spawns processes and reads their stdout/files, so Lite's own code stays unencumbered. Redistribution of any of these binaries with a bank product would trigger source-offer duties.
- 7-Zip carries the unRAR restriction (cannot be used to recreate RAR compression; extraction is fine).
- No AGPL tool was used. Diaphora (AGPL) remains excluded.
- capa-rules licence and the FLIRT signatures bundled in the capa binary were not verified here.
- Nothing is unusable. The one open legal item is the unverified DiE licence text (the deb ships none) and de4dot (GPLv3, archived) if ever added.

Linux-headless viability: all of it runs headless in this container with no X server (diec uses Qt5 libraries but only its console binary; ghidriff drives Ghidra headless, needs `GHIDRA_INSTALL_DIR` and JDK 21+). Runtime: capa PE 18 s, FLOSS 19-35 s (emulation; set timeout >= 600 s for big binaries), ghidriff 15-35 s on a tiny pair (real binaries will be far slower and need 8 GB+), others under 2 s.

## 5. Remaining shortlist items (criterion 7), cost estimate in engineer-days of one person

| # | Item | Status | Estimate |
|---|---|---|---|
| 1 ilspycmd | already in Lite | 0 |
| 5 pefile + LIEF | not built; in-process permissive libs or a 40-line helper script run as a subprocess; imphash, rich header, version info, resources | 0.5-1 |
| 6 Vineflower + CFR | already in Lite | 0 |
| 8 Java/.NET descriptor and config extractors (own code) | partly explored in the descriptors spike; web.xml/ejb-jar/Spring/WCF parsers are real code, not wrappers | 5-8 |
| 11 de4dot | not installed; needs a pinned fork build (mono or dotnet), GPLv3 subprocess, legal sign-off; wrapper itself small but outputs a derived assembly needing the derived-from hash rule (framework supports `outdir` + hashing) | 1-2 plus legal |
| 13 jQAssistant | not built; Neo4j, JVM, graph queries; a different kind of integration | 8-15 |
| 14 pb-pbldump | not built; licence unverified, only valuable if PowerBuilder PBLs exist | 1-2 plus licence check |
| 15 IDR via Wine / VB6 | not built; Wine fragility, no headless output contract | 5-10, risky |
| innoextract (not on the list, common installer) | installed, not wrapped; a 10-line spec through the safe layer | 0.25 |
| InstallShield real test | needs one real `data1.cab` + `.hdr` | 0.25 once a sample exists |
Wrapped here: diec (2), capa (3), FLOSS (4), jdeps (7), YARA (9), ghidriff (10), oletools+mdbtools (12). Realistic cost to take these wrappers from spike to product: about 3-5 days for hardening (config discovery instead of hard-coded `/home/user/spikes-wr`, MCP registration through `lite.tools`, tests per wrapper, rule-set pinning, container image with the apt/pip packages).

## 6. What remains unproven

1. capa with the real capa-rules set. `git clone` of capa-rules is permitted by this session's proxy, but my instructions said not to run git, so I used 3 hand-written rules. Real-rule runtime, memory, noise level on bank binaries and on .NET are unmeasured. FLOSS on large PEs is also only measured on two small installers.
2. InstallShield extraction (no sample).
3. Hand-crafted malicious MSI and RPM (traversal at the format level); only CAB, zip, 7z, tar variants were crafted.
4. Real VBA source through olevba: the only macro-bearing OLE found offline (XlsxWriter's `vbaProject.bin`) has empty stub modules, so keyword detection on real malicious-style code was not exercised.
5. ghidriff and jdeps on bank-scale artifacts; ghidriff memory and runtime on multi-MB binaries.
6. DiE and cabextract licence text, capa-rules/sigs licences.
7. The wrappers are not registered in `lite/tools.py` or the MCP server; they run through `wrapfw.run` and `safe_extract` only. Adding them is mechanical but not done or tested.
8. Whether an auditor accepts netns + rlimits as "safe"; no seccomp, no mount namespace (not permitted in this container).
