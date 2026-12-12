# Rebuild plan — a bank-focused static analysis server, modelled on REA

Status: plan for decision. Nothing has been built or run. All sizes are estimates in
engineer-weeks (ew) and none has been validated by building anything.

This is the index for the whole rebuild. It says what is in scope, where each part is
specified, and the order to build it.

---

## 1. Scope

We rebuild the **static** capabilities of the open-source project `morluto/rea` in our own
code, for the application types a bank mostly runs, and extend it where REA has gaps.

| In scope | Out of scope |
| --- | --- |
| Windows executables and libraries (native) | Debuggers, runtime instrumentation, network capture |
| .NET assemblies and desktop apps | Android, iOS, firmware, game formats |
| React, Angular, AngularJS and other web front-ends | Other commercial analysis engines |
| Java archives and applications | Unpacking protected or obfuscated software |
| Python packages, compiled files and frozen apps | Work on third-party software without written authorisation |
| Electron apps; ZIP, tar and ASAR containers | Rewriting code (the coding agent does that) |

REA at the commit studied: about 881,000 lines of product code, 275 tools in 19 families.
Ours: about 75 tools, with no deployment profile exposing more than about 40 at once.

Constraints kept from the original brief: our own code, no copying; nothing from a target is
ever executed; no network; an audit trail; every result states its coverage.

Licence note: REA is MIT-licensed. The no-copying rule is the bank's choice. Legal and
open-source review should confirm, because approving REA's static families as they are would
cost far less than this rebuild for the parts REA already has.

---

## 2. How much is REA and how much is ours

| Stack | REA already has (so we adapt the design) | We design ourselves |
| --- | --- | --- |
| Native executables | Header readers, hardening checks, imports, Ghidra bridge, function tools, comparison | Dialog and menu decoding, API grouping, string classification, call-argument query, containerisation readiness |
| .NET | Metadata and code reader, native-boundary list | Type hierarchy, cross-assembly call graph, resources, screen recovery, portability, data access |
| Web front-ends | Bundle splitting, source-map recovery, routes, endpoints, Electron facts | Component and module inventories, AngularJS, upgrade rules, all styling tools |
| Java | A single build-file reader | Almost everything: archives, class files, call graph, annotations, configuration |
| Python | Compiled-file inspector, PyInstaller reader | Packages, dependencies, source inventory, upgrade rules |
| Method | Evidence records, coverage, unknowns, claim-by-claim checking | Knowledge packs, migration ledger, reports |

About half of this rebuild goes beyond what REA does. That half has no reference
implementation to check against.

---

## 3. Where each part is specified

| Document | Covers | Tools | Size |
| --- | --- | --- | --- |
| `BUILD_GUIDE.md` (part 1) | Server, evidence store, containers, native headers, .NET reader, JavaScript and Electron, Ghidra bridge, comparison | 21 | about 40 ew |
| `MODERNISATION_GUIDE.md` (part 2) | Source workspaces, knowledge packs, web inventories, styling, API surface, desktop and .NET extras, ledger, parity, optional runtime comparison | up to 38 | about 44 ew (50 with the runtime module) |
| `JAVA_PYTHON_GUIDE.md` (part 3) | Java archives and classes, Python compiled files, packages and source | 16 | about 26.5 ew |
| `FINAL_PLAN.md` | The process register that consumes these tools' output | — | separate |

Total: about 110 ew, roughly two and a half engineer-years for people. How much faster a
coding agent builds it is unknown and should be measured on the first release, not assumed.

---

## 4. Build order, as releases

Each release is usable on its own. Stop after any of them if the value is not showing.

| Release | What it delivers | Phases | Size |
| --- | --- | --- | --- |
| **R1 Foundation** | Server, case control, audit, evidence store, container reading | Part 1: 0–4 | 10 |
| **R2 Executables** | Readiness report for every `.exe` and `.dll`: type, runtime, dependencies, what it touches, what blocks a container. No Ghidra needed | Part 1: 7 · Part 2: MA, MI, MJ | 19 |
| **R3 Java** | Archive, class, endpoint, scheduled-job, configuration and dependency inventories | Part 3: JA–JE | 15 |
| **R4 Web** | Dependency, component and route inventories; upgrade findings; API surface | Part 1: 5–6 · Part 2: MB, MC, ME, MG | 20 |
| **R5 Python** | Compiled-file, frozen-app, package and source inventories | Part 3: PA–PD | 11.5 |
| **R6 Deep native** | Ghidra: functions, decompiled code, references, call paths, call arguments | Part 1: 8–9 · Part 2: MK | 11 |
| **R7 Assurance** | Comparison, migration ledger, parity checks, security hardening tests, packaging | Part 1: 10–12 · Part 2: ML | 12 |
| **Optional** | Styling tools, AngularJS, bundle recovery, runtime comparison, decompilers | Part 2: MF, MD, MH, MM | up to 18 |

R2 comes first after the foundation because the executable estate is the stated priority and
it needs neither Ghidra nor a browser. R6 is late because it is the highest-risk phase and only
needed where the internal logic of a native program must be understood.

A security-test pass (part 1, phase 11) is listed in R7 but its checks for each parser should
be written with that parser, not left to the end.

---

## 5. Decisions needed before R1

1. Legal and open-source review: confirm the no-copying rule, or approve REA's static families
   directly.
2. Approved versions of the runtime, the Ghidra and JDK pair, and each third-party package
   (lists in each guide's dependency section).
3. Whether the server may run beside a source checkout (part 2, decision M1).
4. Whether a Python interpreter is allowed in the image (part 3, decision P1), and which
   Python and Java versions are actually deployed.
5. Who owns the knowledge packs.
6. Whether analysing compiled code may send decompiled text to the approved model endpoint,
   and the ceilings on how much.

Each guide has its own full ask-list.

---

## 6. Risks specific to rebuilding

| Risk | What to do |
| --- | --- |
| Half the scope has no reference implementation | Fixtures from sanitised real applications before trusting any inventory |
| Scope keeps growing | Releases are fixed; anything new goes to "optional" |
| Format knowledge is from general knowledge in places | Every such item is marked VERIFY; resolve them against the format specifications as each parser is built |
| The Ghidra bridge is fragile across versions | Pin one version; compile and probe it in CI |
| Tools nobody calls | Measure tool use per release; drop what is unused |
| It does not address the P1 on its own | The process register (`FINAL_PLAN.md`) is what answers that; these tools feed it |

---

## 7. How it connects to the process register

The register lists what runs and whether it is current. These tools are how it reads the hard
cases: scheduled jobs and endpoints inside Java archives, routines inside executables with no
source, hardcoded values in compiled code. The two can be built in parallel; neither blocks
the other.
