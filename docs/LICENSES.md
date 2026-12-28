# Lite: dependency and external-tool licence manifest

Date 2026-12-28. Sources: package metadata read from installed files (`*.dist-info/METADATA`, `package.json`, `/usr/share/doc/*/copyright`, `NuGet .nuspec`, jar manifests, Ghidra `licenses/`), plus the licence the wrapper code itself declares (`lite/wrappers/*.py`). **"metadata"** = read from the installed package; **"wrapper claim"** = what Lite's own code says, not independently checked; **unverified** = from memory or not found. Nothing here is legal advice; no licence text was reviewed by a lawyer.

Lite's own licence: none found in `/home/user/demo/lite` (no LICENSE file): **unverified / undefined**. Add one before distribution.

Use modes: **import** (Python/Node library loaded into Lite), **subprocess** (separate executable, output parsed), **install** (downloaded at install time, not shipped by Lite).

## 1. Python packages in `lite/requirements.txt`

| Name | Version installed | Licence (source) | Use | Risk notes |
|---|---|---|---|---|
| mcp (`mcp>=2.4`) | 2.4.0 | MIT (metadata) | import (`mcp_server.py`) | none; pulls the dependency set in 2 |
| defusedxml (`==0.7.1`) | 0.7.1 | PSFL (metadata) | import (all XML parsing) | permissive; security-critical, pin |
| sqlglot (`>=30,<32`) | 30.41.0 | MIT (metadata) | import (Track B SQL) | none |
| PyYAML (`>=6.0`) | 6.0.5 | MIT (metadata) | import (SafeLoader) | none |
| dnfile (commented, test oracle only) | 0.18.0 in `/home/user/spikes-wr/venv`; not in pyg-venv | MIT (metadata) | test only (`crosscheck_net.py`, skipped by default) | none |

## 2. Python venv `/home/user/tools/pyg-venv` (Python 3.13), every installed distribution

Read with `METADATA` files. Transitive deps of `mcp`, `pyghidra` or pip unless noted.

| Name | Version | Licence (metadata) | Notes |
|---|---|---|---|
| pyghidra | 3.2.0 | Apache-2.0 | import; drives Ghidra in-process via JPype (`native.py`) |
| JPype1 | 1.8.1 | Apache-2.0 | import |
| annotated-types 0.8.0, anyio 4.16.0, attrs 26.1.0, jsonschema 4.26.0, jsonschema-specifications 2025.9.1, pip 26.2.2, pydantic 2.14.4, pydantic_core 2.50.5, PyJWT 2.15.1, referencing 0.37.0, rpds-py 2026.9.1, truststore 0.10.5, typing-inspection 0.4.5 | as listed | MIT | transitive |
| click 8.5.1, httpcore2 2.18.1, httpx2 2.18.1, idna 3.22, pycparser 3.12, sse-starlette 4.0.1, starlette 1.11.2, uvicorn 0.58.0 | as listed | BSD-3-Clause | transitive (HTTP stack of `mcp`; not used by stdio server) |
| h11 | 0.16.0 | MIT | transitive |
| cffi | 2.1.1 | MIT-0 | transitive |
| cryptography | 51.0.1 | Apache-2.0 OR BSD-3-Clause | transitive |
| opentelemetry-api | 1.46.2 | Apache-2.0 | transitive |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause | transitive |
| python-multipart | 0.0.37 | Apache-2.0 | transitive |
| typing_extensions | 4.16.0 | PSF-2.0 | transitive |
| **bashlex** | 0.18 | **GPLv3+ (metadata)** | **installed in the venv but not imported anywhere in `lite/` or `tests/` (grep).** validation/42 says it was rejected for this reason. Remove it from the venv before any redistribution (`pip uninstall bashlex`). |

Note: the venv has no lockfile. `requirements.txt` uses ranges for mcp, sqlglot, PyYAML.

## 3. Node packages (`lite/web/package.json`, `package-lock.json`; Node 22, `/opt/node22`)

| Name | Version | Licence (package.json) | Use | Notes |
|---|---|---|---|---|
| acorn | 8.19.2 (lock) | MIT | import (JS parser) | none |
| prettier | 3.10.3 (lock) | MIT | import (fallback beautifier) | none |
| Wakaru (`@wakaru/cli`) | not installed by `npm ci`; found on this host under `/home/user/eval/web/wakaru` (`selftest.sh`) | **unverified** (from memory MIT; not checked) | optional subprocess via `PATH` / `LITE_WAKARU_COMMAND` | falls back to prettier when absent |
| Node.js | v22 | **unverified** (MIT-style per upstream, not read) | subprocess runtime | |

`node_modules` contains exactly two packages (`ls | wc -l` = 2).

## 4. Disassembly / decompilation engines

| Tool | Version | Licence | Use | Risk notes |
|---|---|---|---|---|
| Ghidra | 12.2 PUBLIC (build 2026-Oct-16, `application.properties`; needs Java 25) | Apache-2.0 (LICENSE file read); bundled third-party licences under `licenses/` (BSD, EPL-2.0, LGPL-2.1/3.0, MPL-2.0, GPL-2 with Classpath, etc.); `GPL/DemanglerGnu` module is **GPL-3** (its LICENSE.txt) | in-process via pyghidra (JPype) in the worker, plus import child | GPL-3 demangler ships inside the Ghidra tree; linking vs subprocess status for Lite: **needs legal review**. Zip hash not yet compared with upstream (see RUNBOOK) |
| JDK (Temurin 25.0.5.1+2, `release` file) | 25.0.5.1 | GPL-2.0 with Classpath Exception (JDK `legal/` files; `ADDITIONAL_LICENSE_INFO`, `ASSEMBLY_EXCEPTION` present) | runtime for Ghidra and Vineflower/CFR/jdeps | tarball `jdk25.tgz` SHA-256 `760f91b2...a62c0` computed locally; **not compared with Adoptium's published value** |
| Vineflower | 1.11.1 (jar manifest) | **unverified** (from memory Apache-2.0) | subprocess (`java -jar`) | |
| CFR | 0.152 (file name; manifest has no version) | **unverified** (from memory MIT); jar has no licence file | subprocess (`java -jar`, `engine=cfr`) | |
| ilspycmd | 8.2.0.7535 (`ilspycmd --version`) | MIT (nuspec `<license type="expression">MIT`) | subprocess; needs a .NET runtime (`dotnet` 8.0.134 on this host; Lite sets `DOTNET_ROLL_FORWARD=Major`) | .NET runtime licence itself: **unverified** |
| Humanizer (`humanizer.nupkg`) in tool dir | not inspected | **unverified** | present beside ilspycmd; purpose unverified | |

## 5. Wrapper tools (subprocess only; `lite/wrappers/*.py`, `wrapfw.py`, `safeext.py`)

Installed versions from dpkg or the tool's own `--version` on this host. Licence column: "metadata" = Debian `copyright` file or Python METADATA; "wrapper claim" = text in Lite code.

| Tool | Version here | Licence | Use / how installed | Risk notes |
|---|---|---|---|---|
| ghidriff | 1.1.0 (`/home/user/spikes-wr/venv`) | **GPL-3.0** (metadata: "GPL-3.0 license"; wrapper comment: doc 11 said Apache-2.0, wrong) | subprocess only (`wrappers/ghidriff.py`), never imported, pip-installed | copyleft; keep out-of-process; do not redistribute inside a Lite bundle without review |
| FLARE capa | 10.0.0 | Apache-2.0 (classifier; wrapper claim) | subprocess (`LITE_CAPA`, default `/home/user/spikes-wr/bin/capa`) | rules (capa-rules) are a separate repo, licence **unverified**; tests used 3 self-written rules (PLAN-LITE 4); official rule set never run |
| FLARE FLOSS | 3.2.0 | Apache-2.0 (classifier) | subprocess (pip) | |
| capa/FLOSS dependency **ida-packs** | 0.1.0 | **Proprietary (metadata)** | present in the spikes venv (pulled with capa); not used by Lite | **needs legal review** |
| ida-hcli 0.30.0 (MIT), idapro 0.0.12 (MIT), ida-settings 3.5.2 (no licence field), ida-netnode 3.0 (Apache-2.0) | as listed | as listed | same venv, transitive | Hex-Rays-related client packages; check if the bank's IDA terms apply: unverified |
| oletools (olevba, oledir) | 0.60.2 | BSD (metadata) | subprocess | its dependency **pcodedmp 1.2.6 is GPL (metadata, GPLv3 classifier)**; msoffcrypto-tool MIT, olefile BSD |
| YARA (CLI) | 4.5.0 (dpkg `yara 4.5.0-1build2`) | Apache-2.0 and BSD-3-Clause (Debian copyright); wrapper claims BSD-3-Clause | subprocess (`apt`) | yara-python 4.5.4 (Apache 2.0, metadata) is in the spikes venv only |
| Detect It Easy (`diec`) | 3.10 (`diec --version`) | wrapper claim MIT; **no copyright file shipped by the package; unverified** | subprocess (release .deb) | open item since PLAN-LITE; uses Qt libraries (Qt licence **unverified**) |
| msitools (`msiinfo`, `msiextract`) | 0.103 (dpkg) | Debian copyright: GPL-3+, LGPL-2.1+, MS-RL; wrapper claim GPL-2.0+ (differs) | subprocess | copyleft, subprocess only; wrapper text should be corrected |
| mdbtools (`mdb-tables`, `mdb-schema`, `mdb-export`) | 1.0.0 (dpkg) | Debian copyright: GPL-2+, LGPL-2+ | subprocess | copyleft utilities |
| cabextract | 1.11 (dpkg) | Debian copyright points to GPL (version not stated in the lines read); wrapper claim GPL-2.0 | subprocess | |
| 7-Zip / p7zip | `7z` reports 7-Zip 23.01; dpkg shows `p7zip-full 16.02+transitional` | p7zip Debian copyright: GPL-2+; wrapper claim "LGPL-2.1 + unRAR restriction" (upstream 7-Zip text) | subprocess (`safe_extract`, `unpack`) | two different versions in one host: which is used is **unverified**; unRAR restriction applies to the RAR code; p7zip 16.02 is old (patch level unchecked) |
| UPX | 4.2.2 (dpkg `upx-ucl`) | GPL-2+ with special exception for compressed executables (Debian copyright) | subprocess `upx -d` (`packers.py`) | exception covers the stub in compressed output; running `upx -d` on hostile files is an attack surface |
| libarchive `bsdtar` | 3.7.2 (dpkg) | wrapper claim BSD-2-Clause; **not read in package** | subprocess | |
| unshield | 1.5.1 (dpkg) | wrapper claim MIT; **not read in package** | subprocess (InstallShield cabinets; no sample ever tested) | |
| innoextract | 1.9 (dpkg) | Debian copyright: BSD-3-clause, Zlib | **not wrapped**; installed on host only; Inno Setup is unsupported (validation/54 B1-12) | |
| NSIS `makensis` | 3.09 (dpkg) | Debian copyright: Zlib, bzip2, lzma-cpl-exception | **test fixtures only** (builds NSIS installers for tests); not a runtime dependency | |
| jdeps | JDK 25 | GPL-2.0 + Classpath Exception (JDK) | subprocess | |
| `unshare` (util-linux) | host | **unverified** | subprocess for network isolation | |
| Python 3.13 | pyg-venv | PSF-2.0 (from memory, **unverified**) | runtime | |

Spikes venv (`/home/user/spikes-wr/venv`), other distributions seen and their metadata licences: vivisect 1.3.2 Apache-2.0, viv_utils 0.8.1 Apache-2.0, dncil 1.0.2 Apache classifier (licence field "UNKNOWN"), dnfile 0.18.0 MIT, pefile 2024.8.26 MIT, lief 1.0.0 Apache 2.0, python-flirt 0.11.1 Apache classifier, binary2strings 0.1.13 MIT, protobuf 7.37.1 BSD-3-Clause, certifi 2026.11.20 **MPL-2.0**, networkx 3.7 BSD-3-Clause, ruamel.yaml 0.19.1 MIT, rich 15.0.0 MIT, Pygments 2.21.0 BSD-2-Clause. Many more small packages not individually listed (45+ dists).

## 6. Referenced but not used by shipped code

- REA (the 905,000-line baseline, `/home/user/morluto`): comparator in `tests/rea_matrix.py` only, not a dependency; its licence/terms are outside this manifest (`validation/12-red-team.md` reviewed REA's notices: not re-checked here).
- de4dot (GPLv3, archived) and Diaphora (AGPL): excluded (validation/24 section 4).
- bashlex: see section 2 (installed, unused).
- dotnet SDK/runtime, NuGet packages inside `ilspy/.store`: not enumerated (unverified).

## 7. Needs legal review

1. **Lite's own licence** (none) and the decision on whether Lite is distributed outside the bank.
2. **ghidriff GPL-3.0** and **pcodedmp GPL**: confirm subprocess-only use is acceptable and keep them out of any shipped bundle.
3. **bashlex GPLv3+** sitting in `pyg-venv`: remove, or confirm non-use is enough.
4. **Ghidra's `GPL/DemanglerGnu` (GPL-3)** inside the Ghidra tree loaded in-process through JPype, and the Ghidra third-party licence set.
5. **ida-packs (Proprietary)** and other IDA-related packages pulled by capa/FLOSS in the spikes venv.
6. **Detect It Easy**: no licence file in the Debian package; Qt dependency.
7. **capa-rules** licence and any signatures bundled with capa; official rules never tested.
8. **Vineflower, CFR, Wakaru, Humanizer, .NET runtime, Node.js**: licences taken from memory or not checked.
9. **p7zip 16.02 vs 7-Zip 23.01** and the unRAR restriction; which binary is used.
10. Wrapper licence strings that disagree with package metadata (msitools: wrapper says GPL-2.0+, Debian says GPL-3+/LGPL/MS-RL; ghidriff comment already corrected in code).
11. Vendor EULAs for any bank-supplied decompilers or Hex-Rays products (none are used by Lite; confirm none are added).
12. Any redistribution of Ghidra, the JDK or the decompilers inside a bank-internal image.
