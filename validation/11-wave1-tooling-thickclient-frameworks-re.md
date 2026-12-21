# 11 - Wave-1 tooling research: thick clients, .NET, Java EE, cross-cutting RE tools

Date: 2026-12-21. Method: WebFetch of GitHub release pages and WebSearch. Nothing was installed or run.
Marking: [V] = verified from a fetched page this session (URL given). [M] = from my memory, NOT verified
(licence/maturity claims especially; confirm before legal sign-off). GitHub API was blocked for this
session, so repo licence metadata could not be pulled programmatically; every [M] licence needs a
check of the LICENSE file. Release dates on fetched pages were shown without year in some cases.

Context read: GAPS-AND-NEXT-STEPS.md sections 10-11 (provider contract, generic external-tool provider with
tool/version/input hash/limits as evidence) and DECISION-CRITERIA.md (rule 4: each uncovered category needs
at least one viable, licensable, wrappable tool).

## Bottom line

- Every category has at least one wrappable Linux CLI route EXCEPT two weak spots: VB6 native/p-code and
  PowerBuilder code recovery. Both are limited by the formats themselves (PBD holds no source), and the
  open-source tooling is thin. Treat those as "extract structure and strings, flag low confidence".
- .NET and Java are well covered by permissively licensed CLIs. Deobfuscation (de4dot) is GPLv3 and archived.
- Highest leverage cross-cutting additions: capa, FLOSS, Detect It Easy (diec), YARA, LIEF/pefile.
  All are Apache/MIT/BSD class and emit JSON or are easily wrapped.
- Licence watch list for a bank: de4dot (GPLv3), dnSpyEx (GPLv3, Windows GUI), Diaphora (AGPL [M]),
  jQAssistant (GPLv3 [M]), Tattletale (LGPL [M]). Running a GPL tool as a separate subprocess is
  generally not distribution; still get Legal to confirm, and avoid linking or bundling into a shipped image.

## 1. Windows thick clients

| Tool | What | Licence | Maturity | Linux headless / wrappable | I/O | Fit and gaps |
|---|---|---|---|---|---|---|
| Ghidra (already in REA) + PE loader | Native x86/x64 decompiler; handles MFC/ATL/Delphi/VB6 native as plain PE code | Apache-2.0 [V via search: https://buttondown.com/devirt/archive/reverse-engineering-software/ ; Ghidra 12.2 per that source, Oct 2026] | Active | Yes, headless (REA already wraps) | Scripted; REA envelope | No VB/Delphi/MFC class awareness; PE is untested in REA (01-native.md). Needs RTTI/MFC message-map helpers |
| Interactive Delphi Reconstructor (IDR, crypto2011) | Delphi 2-XE4 forms, classes, RTTI, knowledge-base signatures | MIT [V: https://awesome.ecosyste.ms/projects/github.com%2Ftmcdos%2Fidr, search result] | Old, effectively frozen (stops at XE4) | Windows Delphi GUI; has a console mode per kandi listing. Runs under Wine only, so poor wrappability. Pascal ports exist (tmcdos/IDR) [https://www.github.com/tmcdos/IDR] | Text/IDC map files | Valuable signatures and DFM forms. Wrap via Wine as last resort, or reuse its knowledge-base. Gap: modern Delphi (post XE4) |
| DeDe | Older Delphi decompiler (forms, event handlers) | Freeware, closed [M] | Abandoned | Windows only | GUI | Not recommended; IDR supersedes |
| Delphi support in Ghidra/IDA | ESET DelphiHelper (IDA only) loads IDR signatures [https://github.com/eset/delphihelper] | IDA plugin, needs commercial IDA | Active-ish | No (IDA) | n/a | Ghidra Delphi scripts exist but I could not verify a maintained one: UNVERIFIED |
| pcodedmp / semi-VB-decompiler / VBDec / VB Decompiler | VB6 p-code disassembly. pcodedmp is for Office VBA p-code (not VB6 EXEs) [https://github.com/ThunderFrame/pcodedmp]. Semi-VB-Decompiler open-sourced by vbgamer45 (p-code and native). VBDec (sandsprite) free, closed [https://sandsprite.com/vbdec]. VB Decompiler (Lite/Pro) is commercial | Semi-VB: open [V via search], VBDec: closed freeware, VB Decompiler: commercial | Semi-VB: old; VB Decompiler: commercial active | All Windows; Wine at best | GUI, some text export | Weakest category for headless use. Rust crate `visualbasic` parses VB6 internal structures down to p-code instructions [https://docs.rs/crate/visualbasic/0.1.0 ] and a new DaCodeChick/VBDecompiler is "Phase 1 - Foundation" [https://gh.r-mj.com/DaCodeChick/VBDecompiler]. Both immature. Gen Digital notes VB6 p-code obfuscation [https://www.gendigital.com/blog/insights/research/vb6-p-code-disassembly] |
| PowerBuilder: pb-pbldump / pb-toolkit | Extract objects from PBL, mass extraction across PB versions | Open [V search: https://github.com/rwxce/pb-toolkit]; exact licence UNVERIFIED | Unknown activity | Native tool (C++?) UNVERIFIED; check Linux build | Files on disk | PBD (compiled) has no code source; only DataWindows recoverable per Appeon forum threads [https://community.appeon.com/index.php/qna/q-a/access-source-from-pbd-files]. PBL (if the bank has them) holds source and is the real win. Ask the bank for PBLs, not PBDs |
| PowerBuilder commercial | Ispirer extraction docs [https://wiki.ispirer.com/sqlways/powerbuilder/extracting-source-from-powerbuilder-6x-7x-files], PB decompilers (paid) | Commercial | Active | Windows | n/a | Flag as commercial fallback |
| Classic ASP / VBScript | Source text, no decompile. Use grep/tree-sitter-vbscript or ANTLR VBScript grammar [M]; include files and global.asa parsing | n/a | n/a | Yes, plain text | n/a | Track B (source analysis), not Track A. Encoded scripts (.vbe, Microsoft Script Encoder) have public decoders (e.g. scrdec) [M, unverified] |
| MS Access | .mdb/.accdb: `mdbtools` (GPL/LGPL [M]) lists tables, exports data, SQL for schema; `olevba` (oletools, BSD [M]) extracts VBA macros; `pcodedmp` for VBA p-code | mdbtools GPLv2/LGPL, oletools BSD-2 [M] | oletools active [M] | Yes, CLIs | CSV/SQL/JSON (olevba `--json`) | Good for schema and VBA. Forms/queries metadata partly. ACCDE (compiled) strips source, p-code only |
| MFC/ATL C++ | Ghidra + MFC message-map and COM typelib recovery. Ghidra has a Windows COM/TypeLib analyzer; MFC class recovery is manual/scripts [M] | Apache-2.0 | Active | Yes | | Gap: no off-the-shelf MFC recovery; build small helper scripts as part of the native provider |

Takeaway: treat VB6 and Delphi as "native PE with a runtime-metadata extractor", i.e. wrap Ghidra plus
structure extractors (LIEF/pefile, capa, FLOSS, DiE) and be explicit in evidence about low confidence.

## 2. .NET Framework

| Tool | What | Licence | Maturity | Linux CLI | I/O | Fit and gaps |
|---|---|---|---|---|---|---|
| ilspycmd (ILSpy) | C#/IL decompile of assembly, type, or whole project (`-p`), IL view, reference listing | MIT [M: ILSpy is MIT; release page did not state it] | v11.3 released 2026-12-12; v11.2 shipped native-AOT ilspycmd for linux-x64 and a pinned CLI contract in 11.3 [V https://github.com/icsharpcode/ILSpy/releases] | Yes: dotnet tool, or AOT binary, or container image | Text to stdout, project dirs | Excellent first wrapper. Gap: no JSON; wrap with per-type output and size budgeting. Missing-reference handling must be reported as a limitation |
| dnSpyEx | Debugger+decompiler+editor GUI | GPLv3 [M] | Maintained fork | Windows GUI only | GUI | Not wrappable; skip. Also includes debugging (execution), which breaks the read-only rule |
| dnlib / AsmResolver / System.Reflection.Metadata / Mono.Cecil | Metadata libraries for custom extraction (ToString of resources, WinForms resx, custom attributes) | dnlib MIT, AsmResolver MIT, Cecil MIT, SRM MIT [M] | Active | Yes via small .NET helper | JSON easy to emit | Needed to analyze WinForms/WPF (BAML), WCF endpoints, `*.config`. Write one small helper CLI emitting JSON |
| ILSpy BAML/resx | ILSpy GUI decompiles BAML to XAML; CLI coverage of BAML UNVERIFIED | | | | | Check whether ilspycmd exposes it; else use dnlib + a BAML reader |
| de4dot | Deobfuscate/unpack: .NET Reactor, ConfuserEx-like (limited), Dotfuscator, Eazfuscator, SmartAssembly, CryptoObfuscator, Babel, Agile.NET and more [V https://github.com/de4dot/de4dot] | GPLv3 [V same page] | ARCHIVED 2020-10-17 [V]; community forks exist (de4dot-cex, others) [M] | Builds on .NET; Windows oriented but runs with `dotnet` [partially M] | Writes a cleaned assembly | High value for obfuscated banking apps, GPLv3 and unmaintained: run as isolated subprocess, record the exact commit. Modern ConfuserEx forks and newer .NET Reactor need NETReactorSlayer [M, GPL, UNVERIFIED] or manual work |
| ConfuserEx unpackers | ConfuserEx is archived; unpackers (e.g. ConfuserExTools, UnConfuserEx) vary in quality | Mostly GPL/MIT [M] | Spotty | Windows .NET | | Case-by-case; capture as optional, low-trust provider |
| Detect It Easy | Identifies .NET obfuscators/packers | MIT [V] | Active | Yes `diec` | Text/JSON [json UNVERIFIED on page; verify docs/RUN.md] | Use as the gate to decide which deobfuscator to try |
| ASP.NET / WCF / WinForms config | Source-like: web.config, *.svc, *.aspx(.cs), app.config, resx, XAML | n/a | n/a | Yes plain XML parsing | | Track B style XML parsers; WCF binding/endpoint/security extraction is a small custom script |
| Ghidra .NET | No official CLR support; community CIL extensions (dvsaf/ghidra-cli) [V search https://github.com/dvsaf/ghidra-cli] with unknown maintenance | | | | | Do not rely on Ghidra for managed code; use ilspycmd |

REA already has .NET metadata/IL (02-managed.md: correct but token-heavy, no C#). The proposed replacement
is ilspycmd for C# plus REA's metadata/compare/evidence layer: HYBRID.

## 3. Java EE and frameworks

| Tool | What | Licence | Maturity | Linux CLI | I/O | Fit and gaps |
|---|---|---|---|---|---|---|
| Vineflower | Decompiler (fork of Fernflower) | Apache-2.0 [M] | v1.12.0 "latest" on release page [V https://github.com/Vineflower/vineflower/releases] | Yes, jar | Source dir/jar | Already validated in REA; best modern-Java choice |
| CFR | Decompiler, strong on newer language features | MIT [M] | Slow but maintained [M] | Yes, jar | Source to stdout/dir | Cheap second opinion for disagreement detection |
| Procyon | Decompiler | Apache-2.0 [M] | Largely stale [M] | Yes | | Third opinion only |
| Fernflower (IntelliJ) | Source of Vineflower | Apache-2.0 [M] | Active in IntelliJ | jar | | Skip, covered by Vineflower |
| jdeps (JDK) | Package/class dependency graph, jdk-internal usage, `--multi-release` | GPLv2+CPE (part of OpenJDK) [M] | Shipped with JDK | Yes | Text/dot (`-dotoutput`), `--print-module-deps`, no JSON | Cheap, reliable; wrap and convert to JSON |
| jQAssistant | Scan jars/classes/XML/Maven into Neo4j graph; Cypher rules. Plugins for JavaEE, Spring, JPA, JMS [M] | GPLv3 [M] | Active: CLI 2.9.1 on 2026-02-17, 2.10.0-M2 2026-02-18 [V search https://mvnrepository.com/artifact/com.buschmais.jqassistant.cli/application/versions] | Yes, Java CLI; embedded Neo4j | Cypher results (JSON/CSV) | Strongest "framework-aware" option: gives call/dependency graph queries. Heavy runtime (Neo4j), GPL, needs graph schema work. Effort L |
| Spoon (INRIA) | Java source AST/analysis and transformation library | CeCILL-C (LGPL-like) [M] | Active [M] | Library, needs a custom CLI | custom | Requires source; for bytecode use ASM/ClassGraph. Useful on decompiled output; not first |
| Tattletale (JBoss) | Jar dependency/duplicate/unused reports | LGPL [M] | Dormant [M] | Yes (jar) | HTML | Mostly superseded by jdeps/jQAssistant |
| ProGuard retrace | Reverse ProGuard/R8 stack traces with mapping.txt | Apache-2.0 [M] (retrace is in R8/ProGuard) | Active | Yes (jar) | Text | Only useful if a mapping file exists; small wrapper (S) |
| ClassGraph, ASM, javaparser | Library-level scanning of annotations/class hierarchy | MIT/BSD/Apache [M] | Active | Library | JSON easy | A small custom scanner jar gives annotation-based Spring/JAX-RS/EJB maps cheaply |
| Descriptor/config parsing | web.xml, ejb-jar.xml, weblogic-*.xml, jboss-*.xml, ibm-*-bnd.xmi, struts-config.xml, applicationContext.xml, hibernate.cfg.xml/*.hbm.xml, persistence.xml, JDBC URLs and JMS destinations | n/a | n/a | Pure XML parsing | | No good existing agent-facing tool; this is custom (S to M), highest bank-specific value |
| Obfuscated Java | Compare decompiler outputs per class; failures flagged. Deobfuscators (Java Deobfuscator, Bytecode Viewer) are mostly GUI/GPL [M] | | | | | Use multi-decompiler diff, record per-method failures as limitations |

## 4. Cross-cutting RE power tools

| Tool | Adds what Ghidra+decompilers lack? | Licence | Maturity | Wrappable | Verdict |
|---|---|---|---|---|---|
| FLARE capa | Rule-based capability detection (ATT&CK/MBC mapping), works on PE/ELF/.NET (and shellcode) | Apache-2.0 [M] | v10.0.0 "latest" [V https://github.com/mandiant/capa/releases]; JSON output and SARIF/YARA scripts exist [V same] | Yes, Python CLI (`-j`); rules are separate repo, pin both | Wrap early. Gives "what does this binary do" fast. Note: designed for malware; findings on benign banking apps will be noisy but useful |
| FLOSS | Extracts static, stack, tight and decoded strings via emulation | Apache-2.0 [M] | v3.2.0 stable; v4.0.0-alpha.2 prerelease; PE/ELF/Mach-O; JSON with metadata/hashes `-j` [V https://github.com/mandiant/flare-floss/releases] | Yes, standalone binaries or pip | Wrap early. Plain `strings` loses obfuscated strings. Pin to stable 3.x |
| Detect It Easy (diec) | Compiler/packer/obfuscator/protector ID, entropy; the gate for which unpacker to use | MIT [V https://github.com/horsicq/Detect-It-Easy] | Active; available on REMnux/Arch/Docker build [V same] | Yes: `diec` console; JSON flag UNVERIFIED on README (check docs/RUN.md) | Wrap early, cheap |
| YARA / yara-python | Signature scanning; custom rules for bank-specific patterns | BSD-3 [M] | Active [M] | Yes (`yara`, JSON via yara-python or `-m -s`) | Wrap; rules directory is user data. S |
| BinDiff | Function-level diff of two binaries (needs exports from Ghidra/IDA) | Apache-2.0 [V search https://github.com/google/bindiff]; Ghidra support beta in BinDiff 7 [V same search] | Active | Headless CLI; depends on exporter plugin, Java GUI optional | Works but needs a Ghidra exporter build; ghidriff is simpler |
| ghidriff | Ghidra-headless-based function/patch diff with Markdown/JSON/HTML reports [V https://pypi.org/project/ghidriff] | Apache-2.0 [M] | Active [M] | Yes, Python over headless Ghidra | Best fit for release-to-release delta questions. Wrap. M |
| Ghidra Version Tracking | Built-in matcher; GUI centric, headless scripting is thin [V search https://www.lrqa.com/en/cyber-labs/version-tracking-in-ghidra/] | Apache-2.0 | Active | Awkward | Use via ghidriff instead |
| Diaphora | Diffing as IDA/Ghidra/Binary Ninja plugin | AGPL-3.0 [M] | Active | Possible but AGPL | Avoid (licence), ghidriff covers it |
| radare2 / Rizin | Alternative disassembler with scriptable CLI; REA already has Rizin command capture | r2: LGPL-3.0; Rizin: LGPL-3.0 [M] | Active | Yes | Keep as cheap second engine for quick disassembly/xrefs, not primary |
| angr | Symbolic execution, CFG recovery, constraint solving | BSD-2 [M] | Active | Python lib; heavy, nondeterministic | Defer. High cost, narrow payoff for banking legacy |
| LIEF | Cross-format (PE/ELF/Mach-O) parsing and modification; resources, imports, exports, Authenticode, .NET headers partially | Apache-2.0 [M] | Active | pip, C++, Python | Wrap parsing only. Good for PE resources (version info, manifest, VB/Delphi markers) |
| pefile | PE parser (imports, resources, rich header, overlay, imphash) | MIT [M] | Mature | pip | Wrap alongside LIEF; imphash/rich header useful for estate clustering |
| oletools (olevba) | Office/Access VBA macro extraction | BSD-2 [M] | Active | pip | Wrap for Excel/Access (Track B overlap) |
| Ghidra extensions for Delphi/.NET | Community only; none verified maintained | Various | Unknown | | Do not depend on |

## 5. Agent-facing evidence wrapper (short spec)

Every wrapped tool call returns one envelope. The platform (REA's evidence/limitation model) already has
this shape; keep it and fill these fields:

- `tool`: name, version string from `--version`, absolute path, and for jars/dotnet tools the SHA-256 of the
  binary and the runtime (JDK/dotnet) version. Rule/signature sets (capa rules, YARA rules, IDR KB, DiE
  db) get a version or commit hash too, otherwise results are not reproducible.
- `inputs`: list of `{path, sha256, size}` for every input file (including referenced libraries), plus the
  exact `argv` array, environment allowlist, working dir, and timeout/limits applied.
- `result`: structured JSON where the tool offers it (capa, FLOSS, yara, diec if supported, ghidriff,
  jdeps via conversion); otherwise stdout stored as an artifact with a hash, with a paged excerpt returned
  and an explicit `truncated: true`, `bytes_total`, `next_cursor`.
- `status`: ok / partial / failed / timeout, exit code, stderr excerpt. Partial examples: ilspycmd
  missing-reference warnings, FLOSS emulation skipped, capa "not supported" for packed samples.
- `limitations`: tool-specific known gaps (e.g. "PBD has no source", "p-code, not native", "obfuscator
  detected: X, deobfuscation not attempted", "decompilers disagree on N methods").
- `confidence`: coarse (high/medium/low) with the reason, never a hidden score.
- Execution policy: read-only input mount, no network, no execution of the target, process group kill on
  timeout, memory/output caps, temp dir cleaned, and the run record (argv, timing) kept so an answer is
  replayable.
- Derived-file rule: if a tool writes files (de4dot output, ilspycmd project), the derived artifact
  gets its own hash and a `derived_from` link back to the input hash.

## 6. Ranked shortlist: what to wrap first

| # | Tool | Justification | Licence risk | Effort |
|---|---|---|---|---|
| 1 | ilspycmd | C# source for .NET; fixes REA's "no C#" gap; AOT linux binary shipped | Low (MIT [M]) | S |
| 2 | Detect It Easy (diec) | Gate for packer/obfuscator/compiler ID across all native and managed targets | Low (MIT [V]) | S |
| 3 | capa | Fast capability summary of unknown binaries, JSON, ATT&CK mapping | Low (Apache [M]) | S |
| 4 | FLOSS (3.x stable) | Recovers obfuscated strings, JSON with hashes | Low (Apache [M]) | S |
| 5 | pefile + LIEF | PE structure, resources, imports, imphash; VB6/Delphi markers | Low (MIT/Apache [M]) | S |
| 6 | Vineflower + CFR | Multi-decompiler Java with disagreement flags | Low (Apache/MIT [M]) | S-M |
| 7 | jdeps (JDK) | Dependency graph for jars/WARs/EARs, JSON conversion | Low-med (GPL+CPE, JDK tool, subprocess only [M]) | S |
| 8 | Java/.NET descriptor and config extractors (custom, ClassGraph/ASM + XML) | Spring/Struts/EJB/Hibernate/WCF/JDBC/JMS maps; no good existing tool | None (own code; libs permissive) | M |
| 9 | YARA | Bank-authored signatures and estate-wide hunting | Low (BSD [M]) | S |
| 10 | ghidriff (over headless Ghidra) | Version-to-version deltas; fits existing Ghidra provider | Low (Apache [M]) | M |
| 11 | de4dot (pinned fork) | Needed for obfuscated .NET; no permissive equivalent | HIGH (GPLv3 [V], archived [V]): subprocess only, Legal sign-off | M |
| 12 | oletools/olevba + mdbtools | Access/Excel VBA and Access schema extraction | Low (BSD) / mdbtools GPL [M], subprocess | S |
| 13 | jQAssistant | Graph queries over Java/Maven/JPA/JMS; best framework-aware option | MED-HIGH (GPLv3 [M]), heavy (Neo4j) | L |
| 14 | pb-pbldump (PBL extraction) | Only open route for PowerBuilder; only valuable if PBLs exist | Unverified licence | M |
| 15 | IDR (via Wine) / VB6 tools | Last resort for Delphi/VB6 forms and class maps | MIT [V search], Windows/Wine fragile | L |

Not recommended now: dnSpyEx (GUI, GPL, debugger), Diaphora (AGPL), angr (cost vs payoff), DeDe (dead),
Tattletale (superseded), Spoon (needs source; later with Track B).

## Open items / unverified

- All [M] licences and "active" claims; confirm LICENSE files and last-commit dates.
- Whether diec has a JSON flag; whether ilspycmd exposes BAML/resource decompilation.
- Linux buildability of pb-pbldump; maintained Ghidra Delphi/VB6 scripts; NETReactorSlayer status.
- Nothing here was executed. Next step: a one-day spike running 1-5 and 8 against a small PE/.NET/jar
  fixture set, measured against DECISION-CRITERIA dimensions 1-6.
