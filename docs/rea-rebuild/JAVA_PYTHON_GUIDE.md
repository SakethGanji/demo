# Build guide, part 3 — Java and Python

Audience: the same builder as `BUILD_GUIDE.md` (part 1) and `MODERNISATION_GUIDE.md` (part 2).
All ground rules, contracts, the result envelope, error codes, limits conventions, knowledge
packs and marks — (V), (R), (U), **ASK**, **VERIFY** — carry over unchanged. Build part 1
through phase 4 (server, targets, evidence store, containers) before starting here.

Nothing in this part has been built or tested. Sizes are estimates.

---

## 1. What the reference project has for these two stacks

A reader went through REA's source for Java and Python handling (R):

| Stack | REA has | REA does not have |
| --- | --- | --- |
| **Java (server-side)** | One tool that reads a single Maven POM or Gradle module file and reports declarations as written, with unresolved properties listed | JAR, WAR or EAR as a recognised kind (they are plain ZIPs); manifest parsing; opening nested JARs; **any class-file parser**; bytecode call graph; JVM decompilation (its decompiler path accepts Android packages only); Spring or servlet configuration parsing; launcher detection; Java dependency list |
| **Python** | A compiled-file (`.pyc`) inspector for CPython 3.7–3.13 that walks code objects without an interpreter; a PyInstaller archive reader that lists and extracts members and refuses encrypted ones | Bytecode disassembly or decompilation; wheels, source distributions or eggs; any Python source analysis; other freezers; extension-module mapping |

**Consequence.** For Python we adapt two real designs. For Java there is almost nothing to
adapt: the Java tools below are **our own design**, guided by REA's method (evidence, explicit
coverage, declarations reported as written, nothing executed). "Rebuilding REA" for Java means
building what REA lacks.

---

## 2. Decisions for this part

| # | Decision | Recommendation |
| --- | --- | --- |
| J1 | Java facts come from **compiled classes**, not from parsing Java source | Yes. A class-file parser is a fixed public format; annotations, endpoints, schedules and call edges are all in the classes. For in-house apps, point the tool at the build output. No Java source parser in the first release. |
| J2 | Optional JVM decompiler (an approved open-source decompiler run as a separate process in the sandbox; the JDK is already present for Ghidra) | Defer; add when analysts need readable method bodies. Output is stored as *inferred* evidence pinned to the class hash, as in part 2 `import_decompilation`. **ASK** which decompiler is approved. |
| P1 | Python source is parsed by a **Python worker process** using the standard library's syntax-tree module — parse only, never import or run | Yes, if an interpreter is approved for the image. It is the only parser guaranteed to match the language. Alternative: a third-party grammar in the JavaScript worker. **ASK.** |
| P2 | Which Python versions matter (compiled-file layout and opcodes change every release) | **ASK** for the list actually deployed; build tables for those only. |
| P3 | Python bytecode disassembly | Later release. Costly to maintain per version; names, constants and code-object structure cover most needs. |
| P4 | Python decompilation | Not planned. Open-source decompilers generally lag current Python versions (general knowledge — **VERIFY**). |
| X1 | Nested archives for Java are opened to depth 3 (part 1 allows one level) | Yes, for this family only, under the same archive budgets. |

---

## 3. New dependencies (all need approval)

| Package | Purpose | If not approved |
| --- | --- | --- |
| A YAML parser in safe mode (no custom tags, bounded aliases) | Spring-style `application.yml` | Report YAML files as present but unparsed |
| A TOML parser | `pyproject.toml`, lock files | Hand-write a minimal reader for the needed keys |
| A Python interpreter in the image (decision P1) | Source parsing worker | No Python source inventory |
| A JVM decompiler (decision J2) | Optional readable Java | No decompiled text |

Hand-written: class-file parser, bytecode decoder, manifest reader, properties reader, `.pyc`
and marshal reader, PyInstaller reader, wheel metadata readers. XML uses the part-2 parser with
entity expansion disabled.

---

## 4. Java

New `engine.name`: `class-reader`. Family name: `java` (profile: sandbox and workspace).

### 4.1 Recognition

A ZIP is a Java archive when its **content** says so (suffix is only a hint):
`META-INF/MANIFEST.MF` present, or `WEB-INF/` present (web archive), or
`META-INF/application.xml` or nested module archives (enterprise archive), or `BOOT-INF/`
(executable Spring Boot layout). Handler: `java-archive`.

A bare class file is recognised by its four-byte magic **and** a plausible version field
(major version 45 or higher) — the same magic begins fat Mach-O files, where that field is a
small architecture count (part 1, phase 3).

Nested archives (`BOOT-INF/lib`, `WEB-INF/lib`, enterprise modules) are opened in place to
depth 3. Every nested member's path is the chain of archive paths. All part-1 archive budgets
apply to the total.

### 4.2 Tools

**JV1 `java_inspect_archive`** — no inputs. Output:
- `layout`: plain / spring-boot / web / enterprise.
- `manifest`: main attributes as written — main class, start class, class path, multi-release
  flag, module name, implementation title and version, agent classes (`Premain-Class`,
  `Agent-Class`). Manifest format: 72-byte line continuation; parse strictly.
- `signing`: signature files present (names only). **No verification** in the first release.
- `java_versions`: lowest and highest class-file version found, mapped to the minimum Java
  release needed.
- `libraries[]`: nested archives with `{path, sha256, coordinates}` where coordinates come from
  an embedded `META-INF/maven/**/pom.properties` (*observed*) or are guessed from the file name
  (*candidate*).
- `services[]` (`META-INF/services`), `module_descriptor` present, class and resource counts.

**JV2 `java_inspect_classes`** — inputs: `class` (exact name, optional), `member` (optional),
`body` (`none` | `bytecode`), paging. Mirrors part 1's `dotnet_inspect_members`. Without
`class`: rows `{name, super, interfaces, flags, version, method_count, field_count, source_file}`.
With `class`: fields, methods (name, descriptor, generic signature, flags, declared exceptions),
annotations with their element values. With `member` and `body: "bytecode"`:
`{max_stack, max_locals, code_length, code_sha256, instructions[] {offset, opcode, operand},
exception_table[], calls[], field_accesses[], strings[], line_numbers}`.

**JV3 `java_type_graph`** — inputs: `scope`, `max_nodes`, paging. Type hierarchy and call graph
across every class in the archive and its nested libraries. Call edges from the four ordinary
invoke instructions are *observed*. Lambda and method-reference call sites are resolved through
the bootstrap-method table where the standard lambda factory is used (*observed*); any other
dynamic call site, and all reflection, are listed as **unresolved**. Virtual calls record the
declared target only; which override runs is not determined. Coverage is `partial` whenever
anything is unresolved.

**JV4 `java_app_inventory`** — inputs: `kinds[]` (`endpoints`, `components`, `scheduled`,
`messaging`, `entities`, `queries`, `servlets`), paging. Reads annotations from compiled
classes plus deployment descriptors. Which annotation means what comes from the knowledge pack
`java-frameworks` (so new frameworks are data, not code). First pack covers the common web,
dependency-injection, persistence, scheduling and messaging annotations of the mainstream Java
frameworks. Output examples:
- `endpoints[] {method, path, class, handler, source: "annotation"|"descriptor"}` — class-level
  and method-level path parts joined; non-literal parts as `{?}`.
- `scheduled[] {class, method, cron_or_interval}` — **every scheduled job in the application**,
  which feeds the process register directly.
- `messaging[] {kind, destination, class, method}`.
- `entities[] {class, table, columns}` and `queries[] {text, class, method}`.
Limitation always stated: components registered programmatically or by classpath scanning
rules outside annotations are not seen.

**JV5 `java_config`** — inputs: `member_path` (optional). Parses `web.xml`,
`application*.properties`, `application*.yml`, `persistence.xml`, bean-definition XML files,
`ejb-jar.xml`. Output: servlets and filters with mappings, data sources, profiles, property
keys, external endpoints. **Values of keys that look like secrets are replaced by a fixed
marker** (key-name rules in the `credential-rules` pack); connection strings are masked as in
part 2. Property placeholders are reported unresolved, never guessed.

**JV6 `java_dependencies`** — inputs: `format` (optional `cyclonedx`). From nested libraries and
embedded coordinates (binary target), or from `pom.xml`, Gradle files and lock files
(workspace target). Declarations are reported **as written**: no parent or bill-of-materials
inheritance, no property interpolation, no repository access; every unresolved property and
missing version is listed. This is REA's stance for its single-file reader (R), extended to
archives. Joined with the `lifecycle` pack for support status.

**JV7 `java_upgrade_scan`** — inputs: `target_java`, `target_platform` (optional). Applies the
`java-upgrade` pack to class references: use of APIs removed from the Java platform, internal
platform classes, the old enterprise namespace versus the new one, class-file versions above
the target. Output as part 2 `scan_upgrade_rules`. Appendix A has unverified starter ideas.

**JV8 `java_native_boundary`** — no inputs. Methods declared `native`, matched to exported
symbols of bundled native libraries by the standard naming rule; unmatched on either side are
listed. Adapted from REA's Android-only linker (R).

**JV9 `java_risk_markers`** — no inputs. References to Java serialisation read paths, agent
declarations, runtime class loading from computed names, process execution, and
script-engine use. Each is a *candidate* with location — a prompt for review, not a verdict.

**Launchers.** Part 2 `app_triage` gains indicators for Java launcher executables. When a PE
overlay contains a valid ZIP, the archive can be opened as a member and handled by this family.
**VERIFY** indicators per launcher with fixtures.

### 4.3 Class-file parser requirements

Write from the public Java Virtual Machine Specification (class-file chapter).

1. Header: magic, minor, major. Reject major below 45; accept unknown higher majors but mark
   attributes you cannot interpret as opaque (name, length, hash).
2. Constant pool: every tag. Two-slot entries (long, double) consume two indices. Strings are
   **modified UTF-8** (NUL as two bytes, supplementary characters as surrogate pairs): write a
   dedicated decoder; an invalid sequence is an issue on that entry, not a crash.
3. Fields, methods, attributes with strict length checks: an attribute whose declared length
   exceeds the remaining bytes ends parsing of that class with a typed issue.
4. Attributes decoded: Code, exception table, line numbers, constant value, declared
   exceptions, generic signature, source file, inner classes, enclosing method, bootstrap
   methods, visible and invisible annotations (class, method, field, parameter) with nested
   element values, module descriptor, record components, nest host and members, permitted
   subclasses. Everything else: name, length, hash.
5. Bytecode: an opcode table with operand sizes. Handle the two switch instructions (padding
   to a four-byte boundary relative to the method start), the `wide` prefix, and the
   dynamic-invoke instruction. An unknown opcode ends decoding of that method with an issue.
6. One shared byte budget per archive (`java.max_decoded_bytes`), charged per constant, member
   and instruction, as in the .NET reader.
7. Limits (add to the registry): `java.max_class_bytes` 16 MiB; `java.max_classes` 200,000;
   `java.max_nesting_depth` 3; `java.max_annotation_depth` 16; `java.max_decoded_bytes` 256 MiB.

Fixtures: compile small Java sources in CI with the pinned JDK (already present), one per
feature; plus byte-generated malformed classes. Seeded mutation test: only typed issues, within
budget.

---

## 5. Python

New `engine.name` values: `pyc-reader`, `python-ast`. Family name: `python`.

### 5.1 Compiled files and frozen applications (profile: sandbox)

**PY1 `python_inspect_pyc`** — inputs: paging over code objects. Adapted from REA's design (R):
- Header: 16-bit magic number looked up in a **pinned table** → Python version and code-object
  layout; hash-based-validation flags; source hash, or modification time and source size.
  An unknown magic is a typed `unsupported` failure naming the magic — never a guess.
- Body: walk the serialised object graph without an interpreter, listing each code object
  once: name, qualified name, file name, first line, argument counts, flags, names, local
  names, constants (strings truncated to the text limit; large integers by bit length), nested
  code-object indexes, bytecode length and SHA-256.
- No disassembly, no decompilation (decisions P3, P4); state it in `limitations`.
- Limits: file 16 MiB, 16,384 objects, depth 64, string 1 MiB — REA's defaults (R).
- REA fails with no partial result when a limit is exceeded (R). Ours returns what was read
  with coverage `partial` and the named limit.
- Supported versions: REA covers CPython 3.7 to 3.13 (R). Ours: the versions from decision P2.
  **The magic table and layouts must be built from CPython's own published sources and
  verified with fixtures compiled by each version in CI.**

**PY2 `python_inspect_frozen`** — no inputs. PyInstaller executables, adapted from REA (R):
- Detect by searching the tail of the file (16 MiB) for the archive's cookie; tolerate a
  trailing code signature. Report archive and table offsets, entry count, Python version,
  runtime library name.
- List every table entry: name, type, compressed flag, sizes, SHA-256. Runtime options and
  cross-executable dependencies are reported as metadata; other executables are not opened.
- The embedded module archive: parse its header and directory with a **restricted** reader
  for the serialised format (only the object types the directory uses); list modules,
  packages and data. Extracted modules get a synthesised compiled-file header, **flagged as
  derived**, so PY1 can read them.
- Encryption marker present → report encrypted, **refuse extraction**, no key recovery.
- Unsupported layout → archive stays opaque, coverage `unknown`.
- Other freezers and bundlers (several exist) are **labelled only** by `app_triage`
  indicators in the first release. **VERIFY** each indicator with a fixture.

**PY3 `python_native_extensions`** — no inputs. For bundled `.pyd` / `.so` files: the module
initialisation export that marks a Python extension, the module name it implies, and the
link to part 1's native tools for the file itself. REA has no such mapping (R).

Serialised object files (pickle and model files) are **labelled and hashed, never loaded**.

### 5.2 Packages (profiles: sandbox and workspace)

**PY4 `python_inspect_package`** — no inputs. Wheels, source distributions and eggs:
core metadata (name, version, required Python, declared requirements as written), entry
points, top-level modules, wheel tags (pure or platform-specific), bundled native extensions,
and **verification of the wheel's record file**: every listed member's hash recomputed;
mismatches, unlisted members and missing members reported. REA treats these as plain ZIPs (R).

**PY5 `python_dependencies`** — inputs: `format` (optional `cyclonedx`). From
`requirements*.txt`, `pyproject.toml`, `setup.cfg`, lock files, and `setup.py` **without
running it** (literal arguments are read from its syntax tree; anything computed is listed as
unresolved). Declared versus locked versions; required Python; `lifecycle` pack status.

### 5.3 Source inventory (profile: workspace)

**The Python worker.** A child process, isolated exactly like the JavaScript worker (part 1,
phase 5): no network, private empty working directory, minimal environment, interpreter
started in isolated mode with user site-packages and environment variables ignored, memory and
time limits, killed by process group on deadline. It receives one file at a time through the
same temp-file protocol, parses it with the standard library's syntax-tree module, and returns
facts as JSON. **It never imports, compiles to bytecode for execution, or runs target code.**
A crash or recursion failure on a hostile file marks that file failed and the run continues.
Python 2 source does not parse under Python 3: mark those files `python2` (itself a finding)
and extract nothing else.

**PY6 `python_inventory`** — inputs: `kinds[]` (`modules`, `entry_points`, `endpoints`,
`scheduled`, `tasks`, `models`, `queries`, `config_reads`, `external_calls`), paging.
Pattern-matched on the syntax tree, with framework patterns in the knowledge pack
`python-frameworks`:
- Import graph, resolved against the workspace file set only (as in part 1's JavaScript
  resolution); unresolved and dynamic imports listed.
- Web endpoints from route decorators and URL-pattern lists of the common web frameworks.
- Scheduled work: task-queue periodic schedules, workflow-scheduler definitions, cron-style
  decorators — again feeding the process register.
- Data models and raw query strings; environment and configuration reads; process execution
  and outbound HTTP calls (*candidate* unless on a proven standard-library name).
- Command-line entry points.

**PY7 `python_upgrade_scan`** — inputs: `target_python`. Pack `python-upgrade`: Python 2
constructs, standard-library modules removed from the target version, deprecated calls.
Appendix A has unverified starter ideas.

Part 2 tools that already work for Python and Java workspaces with no change:
`open_workspace`, `scan_upgrade_rules` (rule engine), `compare_inventories`, `api_surface`
(extend its patterns), the ledger and parity tools.

---

## 6. Build phases

| Phase | Content | Size (ew, estimate) | Needs |
| --- | --- | --- | --- |
| JA | Java archive recognition, nested opening, manifest, embedded coordinates; `java_inspect_archive` | 2 | Part 1 phase 4 |
| JB | Class-file parser, bytecode decoder; `java_inspect_classes` | 4 | JA |
| JC | `java_type_graph`; `java_app_inventory` with the first `java-frameworks` pack | 4 | JB |
| JD | `java_config`, `java_dependencies`, `java_upgrade_scan` | 3 | JB, part 2 MA |
| JE | `java_native_boundary`, `java_risk_markers`, launcher indicators; optional decompiler import | 2 | JB |
| PA | `python_inspect_pyc`, `python_inspect_frozen`, `python_native_extensions` | 4.5 | Part 1 phase 4 |
| PB | `python_inspect_package`, `python_dependencies` | 2 | Part 1 phase 4 |
| PC | Python worker; `python_inventory` with the first `python-frameworks` pack | 4 | Part 2 MA, decision P1 |
| PD | `python_upgrade_scan` | 1 | PC |

About 15 for Java and 11.5 for Python.

**Tests in every phase:** present / absent / dynamic fixtures for each extractor (dynamic must
come back unresolved); determinism (same input, same evidence ID); hostile inputs (zip-in-zip
bombs across nested archives, malformed constant pools, a manifest with oversized lines, a
YAML alias bomb, a deeply nested Python expression, an encrypted frozen archive); secret-leak
test on configuration fixtures; a fixture whose every Python module raises at import time, to
prove nothing is imported.

---

## 7. What this part does not do

- Run, import or load any Java or Python target code.
- Resolve builds: no dependency resolution against repositories, no running of build tools.
- Decrypt or unpack protected or obfuscated archives.
- Determine which override or reflective target actually runs.
- Verify JAR signatures (first release).
- Decompile Python.

---

## 8. Open items

1. Every Java tool here is a design on paper with no reference implementation to compare to.
2. The annotation and framework packs decide how useful JV4 and PY6 are; they need owners and
   fixtures from representative (sanitised) bank applications.
3. Decisions J2, P1 and P2.
4. REA facts in this part are reader-reported (R), not re-checked line by line.

---

## Appendix A — starter ideas for the upgrade packs (UNVERIFIED)

From general knowledge, not from REA and not from a verified source. Check each against the
official release notes before it enters a pack.

**Java**
- Use of enterprise and XML-binding APIs that were removed from the Java platform itself and
  must now come from separate libraries.
- References to internal platform classes that are encapsulated in newer releases.
- The old enterprise package namespace versus its renamed successor (a framework major-version
  boundary).
- Security-manager use; finalizers; the applet API.
- Class files compiled for a release newer than the target runtime.
- Libraries known to break across the encapsulation boundary (bytecode and reflection
  libraries of older versions).

**Python**
- Python 2 syntax and modules: print statements, old exception syntax, renamed standard
  modules, implicit relative imports, text versus bytes handling.
- Standard-library modules removed in recent releases (the build-tools module, the old import
  machinery module, the legacy asynchronous socket modules, and the batch of long-deprecated
  modules removed more recently).
- Deprecated calls in unit-test, date-time and collections modules.
- Package metadata that still relies on running a setup script.
