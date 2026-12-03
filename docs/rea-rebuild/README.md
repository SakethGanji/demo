# In-house reverse-engineering MCP server — rebuild specification

Status: draft for design review. Research date: 2026-12-03.
Reference project studied: `morluto/rea` (npm `rea-agents`), commit `bfde1a4b` (package version 7.0.0).
We do not install, run or copy REA. This document describes its behaviour in our own words and
then specifies a smaller system of our own. Every interface definition below was written fresh
for our version.

## Corrections after the full source read

This specification was first written from REA's documents. A later, much deeper read of REA's
source (seven subsystem readers plus direct spot-checks) changed several points. They have been
corrected in place below; the list here is so reviewers of the first draft can see what moved.
**`BUILD_GUIDE.md` in this folder is the authoritative, step-by-step build document; where the
two differ, the build guide wins.**

| Topic | First draft said | Now |
| --- | --- | --- |
| Ghidra launch | Through the `analyzeHeadless` wrapper script | REA starts `java` directly on Linux/macOS with the headless main class. We start with the wrapper and switch only if needed. |
| Bridge authentication | Handshake details unknown; our design used a one-time hello | No handshake in REA: token in every request, private descriptor file deleted after reading, readiness by socket appearance, `ping` validation. Our design now matches. |
| Evidence ID | REA's computation unknown | `ev_` + SHA-256 of canonical JSON over the record's semantic fields. |
| .NET | Recommended a .NET worker process with ILSpy | REA's reader is pure TypeScript with no C# decompilation. Ours is too; the .NET worker in the architecture table and diagram is dropped. |
| Native header facts | Came from Ghidra | Built-in ELF/PE/Mach-O parsers; Ghidra starts only for code-level questions. |
| Tool count | 20 | 21: adds `audit_release_exposure`, which reports rule, path and line only and never the secret text. |
| Telemetry | Unknown | None found; a CLI-only npm update check exists. |
| Tool input schemas | Unknown | Read for the core static tools. |
| Milestones | M0–M9, about 31–35 engineer-weeks | Thirteen phases, about 40 engineer-weeks, in the build guide. |
| Modernisation (upgrades, conversions, restyling) | Not covered | Covered in `MODERNISATION_GUIDE.md` (part 2 of the build guide). |
| Orphan clean-up | Not discussed | REA has no sweep for directories left by a crashed run; ours adds one. |

## How to read this document

Claims about REA carry one of three tags:

| Tag | Meaning |
| --- | --- |
| **Confirmed** | Read directly in a REA source document; the source is named in brackets. |
| **Inferred** | Reasoned from file names, directory layout or source structure, not from a statement in the docs. |
| **Unknown** | Could not be verified. Do not design on it. |

Sections titled "What REA does" contain only tagged claims. Sections titled "What we propose"
are our design and carry no tags. Where we deliberately differ from REA the text says
**Differs from REA**.

Source abbreviations (all paths are in the REA repository):

| Abbrev. | Source | How much was read |
| --- | --- | --- |
| R | `README.md` | all |
| S | `SECURITY.md` | all |
| P | `package.json` | all fields except the 249 script bodies |
| MC | `docs/reference/mcp-contracts.md` | roughly a third: lines 1–330, 673–792, 1211–1250, 1552–1700, 1811–1866, 2298–2330, 2473–2600, 2740–2760 of ~2,800 |
| ST | `docs/reference/supported-targets.md` | all |
| I | `docs/getting-started/installation.md` | Ghidra section (lines 1234–1634) and heap controls (2008–2050) only |
| G | `docs/providers/ghidra-provider.md` | lines 1–95 |
| IDA | `docs/providers/ida-provider.md` | lines 1–60 |
| K | `docs/kuna-provider.md` | lines 1–50 plus keyword search |
| M | `docs/guides/managed/managed-code-analysis.md` | lines 1–40 |
| JS | `docs/guides/javascript/javascript-application-workflows.md` | lines 1–45 |
| L | `docs/reference/limits-and-recovery.md` | "Agent result budget" opening only |
| EC | `docs/error-contract.schema.json` | structure and enumerations, parsed by script |
| SRC | Repository file and directory names, and identifier names in `src/contracts` and `src/domain/evidence.ts` | names only; **always tagged Inferred** |

The DeepWiki connector was not available, and `deepwiki.com/morluto/rea` returned HTTP 429, so
nothing here comes from DeepWiki. See section 9 for the full list of unread material.

---

## 1. Purpose and non-goals

### Purpose

A small MCP server that lets an AI agent, working for a named analyst on an approved case,
answer questions about a compiled program **without running it**:

- What does this function compute? Show the pseudocode and the assembly it came from.
- Where is this string, constant or API used, and what calls it?
- What is inside this .NET assembly or Electron application package?
- What changed between these two builds?

Every answer is returned as an *evidence record* that states what was observed, how completely,
and what remains unknown, so an analyst can check the agent's conclusion against the record
rather than trust its prose.

### Non-goals (first version)

| We will not | Reason |
| --- | --- |
| Execute, debug, instrument or attach to any target | Removes the largest risk class; REA itself separates static inspection from workflows that "deliberately execute code" [S]. |
| Capture browser, network or process activity | Same; also needs outbound network, which the sandbox forbids. |
| Offer an HTTP transport | REA's is plain HTTP with no TLS or client authentication [S, MC]. We use stdio only. |
| Modify the target, or write analyst annotations back into an engine database | Keeps the engine session disposable and read-only. |
| Support more than one native engine | One engine means one bridge to secure and test. |
| Edit agent/client configuration files automatically | REA's `setup` rewrites client configs after approval [R, I]; ours is registered by platform engineering through change control. |
| Parse the long tail of formats REA covers (firmware, game ROMs, Android, EVM, GPU objects, etc.) | No bank use case found. |
| Reproduce a third party's feature for our own product | REA's headline pitch is to inspect an app and "build a version for your project" [R]. That is an intellectual-property risk we exclude by policy, not just by scope. |
| Act as a sandbox | REA says of itself that it "is not a general-purpose sandbox" [S]. Ours is not either; isolation comes from the VM/container around it. |

---

## 2. Use cases

Ranked by value against risk. "Tools" refers to our catalogue in section 4.

### Rank 1 — Security review of our own shipped applications — **Include**

- **Who:** application security engineers; release managers before a desktop or mobile-adjacent client ships.
- **Typical asks:** "Does this Electron build ship source maps, developer endpoints or embedded credentials?" "Which native add-ons does it load?" "Is this .NET assembly calling native code, and which DLLs?" "Are PIE/NX/RELRO/CFG set on the native binaries?"
- **Tools:** `open_target`, `inspect_package`, `js_inspect_application`, `js_get_module`, `dotnet_inspect_assembly`, `dotnet_inspect_members`, `native_overview`, `list_strings`, `list_symbols`, `compare_evidence`.
- **Main risk:** low legal risk (our own software). Compliance risk is data handling: results can contain secrets found in the build and are sent to the model endpoint. Also third-party components bundled inside our apps are not ours; reviewing their presence and versions is fine, decompiling them in depth may not be.
- **Why first:** lowest legal exposure, works mostly with the built-in parsers (no Ghidra needed for the Electron and .NET parts), and gives a repeatable pre-release check. REA has a dedicated `audit_release_exposure` tool and an `inspect_binary_hardening` tool — **Inferred** from contract file names [SRC]; hardening flags for ELF/PE/Mach-O and a `rea audit-release-exposure` command are **Confirmed** [ST].

### Rank 2 — Recovering logic from legacy binaries whose source is lost — **Include**

- **Who:** modernisation and platform teams; quantitative or operations teams that own an old calculation engine.
- **Typical asks:** "Explain what `calc_accrual` does and list every constant it uses." "Which functions read this configuration key?" "Produce a call path from `main` to the rounding routine."
- **Tools:** `open_target`, `native_overview`, `list_functions`, `get_function`, `find_references`, `trace_call_path`, `list_strings`, `read_bytes`, `record_unknown`, `compare_evidence`.
- **Main risk:** (a) ownership must be proven, not assumed — contractor-built or vendor-supplied code, and statically linked third-party libraries, may not be ours to decompile; (b) model risk — decompiler output is an approximation, and REA's own docs stress that provider pseudocode "is never treated as original source" [I] and that analysis "can be incomplete or incorrect" [S]. Recovered logic that feeds a regulated calculation needs independent validation against the running system.
- **Why second:** highest business value and the reason to carry Ghidra at all, but needs an ownership check per target and a validation step downstream.

### Rank 3 — Build comparison and component inventory — **Include**

- **Who:** release engineering, software supply-chain and audit teams.
- **Typical asks:** "What functions changed between build 41 and build 42?" "Which libraries and versions are embedded in this binary?" "Does the deployed assembly match the one we built?"
- **Tools:** `open_target`, `inspect_package`, `native_overview`, `list_symbols`, `dotnet_inspect_assembly`, `get_function`, `compare_evidence`, `list_evidence`.
- **Main risk:** low. Results describe our own artefacts. The limit is technical: a static "no difference" result does not prove identical runtime behaviour (REA states the same of its artifact comparison [MC]).
- **Why third:** cheap once evidence records are content-addressed, because comparison works on stored records. REA has comparison tools for functions, artifacts and managed members [MC, M].

### Rank 4 — Vendor software assessment — **Defer (legal gate)**

- **Who:** third-party risk and security architecture.
- **Typical asks:** "Does this vendor agent phone home? To which hosts?" "What cryptography does it use?" "Does it embed outdated libraries?"
- **Tools:** same as rank 1 and 2.
- **Main risk:** most commercial licences prohibit reverse engineering; statutory exceptions (security research, interoperability) vary by jurisdiction and are narrow. In addition, tool results containing the vendor's decompiled code are transmitted to the model endpoint, which is a disclosure to a further party. Needs written authorisation per vendor and a Legal ruling on the model-endpoint question.
- **Recommendation:** defer until Legal defines a standard authorisation; restrict to metadata-level tools (`inspect_package`, `native_overview`, `list_symbols`, `list_strings`) as a possible first step, since component and hardening inventory is less contentious than decompilation.

### Rank 5 — Malware triage — **Exclude from v1; revisit as a separate deployment**

- **Who:** SOC and incident response.
- **Typical asks:** "What does this sample do? What are its indicators?"
- **Tools:** `native_overview`, `list_strings`, `list_symbols`, `get_function`.
- **Main risk:** hostile input aimed at the parser and the decompiler; hostile strings aimed at the model (section 7); samples must never share an environment with proprietary bank binaries; the model endpoint's acceptable-use terms may restrict malware analysis; static-only analysis is weak against packed samples, and we have excluded dynamic analysis.
- **Recommendation:** the SOC already has purpose-built tooling. If wanted later, deploy a second, separately isolated instance with its own case store. Do not mix with ranks 1–3.

### Other candidates found during research

| Candidate | Recommendation | Note |
| --- | --- | --- |
| Interoperability with an undocumented internal file format or protocol | Fold into rank 2 | Same tools; same ownership check. |
| Crash triage from recorded dumps | Defer | REA supports recorded Linux crashes and Apple crash reports [ST]; needs extra parsers and has overlap with existing APM tooling. |
| Mobile (Android APK) review | Defer | REA uses headless JADX plus a JDK for this [ST]; adds a second engine. Revisit after v1 if the mobile team asks. |
| Reproducing a competitor's feature | **Exclude permanently** | REA's lead use case [R]; unacceptable IP risk. |
| Building reinforcement-learning environments from recorded sessions | Exclude | REA feature [R]; unrelated to our purpose. |

---

## 3. Architecture

### 3.1 What REA does

- **Confirmed [P, R, S]:** REA is a Node.js/TypeScript package (ES modules; Node 22/24/26 required) exposing a CLI (`rea`) and an MCP server (`rea mcp`). CLI and MCP "use the same application workflows".
- **Confirmed [MC, S]:** stdio is the default transport and the only one client registrations use. An opt-in streamable-HTTP mode (`rea mcp --http`) serves `/mcp` with no TLS and no client authentication, one client at a time, sharing provider and active-target state across sessions; it defaults to `127.0.0.1` and applies Host/Origin allow-list checks.
- **Confirmed [S, I]:** the Ghidra and Hopper bridges are "managed": REA starts the engine, loads its own bridge script, and talks to it over a current-user Unix socket (authenticated loopback TCP on Windows) using a per-session random token handed over in a private session file, not via arguments or environment variables.
- **Confirmed [I, G, SRC]:** Ghidra is driven **headless**, importing one target into a temporary project with `-readOnly` and `-deleteProject`, loading REA's Java bridge via `-scriptPath` and `-postScript`. On Linux and macOS REA starts `java` directly with Ghidra's headless main class rather than going through the `support/analyzeHeadless` wrapper script (corrected after the source read). This resolves the earlier open question (headless, not a GUI plugin).
- **Confirmed [IDA]:** IDA is **not** driven by a REA-owned socket bridge. REA adapts an *external* IDA MCP server that the user installs (a headless database supervisor, the Hex-Rays IDA MCP, or a GUI plugin), configured through `REA_IDA_MCP_CONFIG`. This corrects the earlier note that IDA uses a REA Python bridge over a Unix socket.
- **Confirmed [K]:** Kuna is a single user-supplied executable; REA runs it as a subprocess per operation (`kuna functions --json`, `kuna decompile --addr`, `kuna strings`, `kuna xrefs`) and caches a background export.
- **Confirmed [ST] / Inferred [SRC]:** Android analysis uses headless JADX with a JDK [ST]; a Java bridge file for JADX and Python bridge files for Hopper and Cutter exist in `bridge/` [SRC]. **Unknown:** whether the JADX and Cutter bridges use the same socket-and-token scheme; SECURITY.md names only Hopper and Ghidra.
- **Confirmed [MC, P]:** static JavaScript analysis runs in an owned worker process and passes source through private temporary files; `package.json` maps two worker entry points (JavaScript application analysis and web-bundle analysis). The worker does not execute the application's code.
- **Confirmed [M, S]:** .NET inspection is built in, needs no external engine, and does not load or execute the assembly. It covers metadata and CIL. **Note:** it does *not* decompile to C#; REA offers a tool to *import* externally decompiled code against verified member identities [M].
- **Confirmed [ST]:** built-in static parsers cover a long list of formats (PE imports/certificates, ELF notes/dependencies, hardening flags, Go and Rust build metadata, tar/ar/deb/NuGet/VSIX/OCI, APK signatures, and many niche formats).
- **Confirmed [MC]:** evidence produced in an MCP session is held in an in-memory ledger for that connection; a new connection starts empty and must import a saved bundle to restore it.
- **Confirmed [ST, P] / Inferred [SRC]:** dynamic features exist (Frida as an optional dependency, GDB, Playwright browser capture, mitmproxy, process capture, ADB device control).

### 3.2 What we propose

One important correction to the starting assumptions. The assumptions say the tool "runs in an
isolated VM or container with no outbound network" *and* is "registered with a bank-approved model
endpoint". These describe two different processes. The MCP server never talks to a model; the
**agent host** does. So the agent host must sit *outside* the no-network sandbox, and the MCP
stdio stream must cross the sandbox boundary. The design below makes that explicit.

```mermaid
flowchart LR
  subgraph Z1["Zone A: analyst workstation / approved agent runtime (has network to model endpoint only)"]
    AH["Agent host\n(approved MCP client)"]
  end
  ME["Bank-approved\nmodel endpoint"]
  AH -- "HTTPS (prompts + tool results)" --> ME

  subgraph Z2["Zone B: analysis sandbox — VM or container, NO network interface"]
    CORE["Core server (Node.js)\nMCP over stdio · policy · evidence · audit"]
    JSW["JS parser worker\n(child process)"]
    GH["Ghidra headless JVM\n+ our bridge script"]
    DEC["Ghidra native\ndecompiler process"]
    CORE -- "stdin/stdout pipes, JSON" --> JSW
    CORE -- "Unix socket, token-authenticated,\nnewline-delimited JSON" --> GH
    GH -- "Ghidra-internal pipes" --> DEC
    INTAKE[("Intake volume\nread-only")]
    STORE[("Case store\nevidence + audit log")]
    SCRATCH[("Scratch tmpfs\nper session")]
    INTAKE --> CORE
    CORE --> STORE
    CORE --> SCRATCH
    GH --> SCRATCH
  end

  AH == "MCP stdio, carried over the sandbox's exec channel\n(the only path across the boundary)" ==> CORE
  STORE -. "log shipping by host agent,\noutside the sandbox" .-> SIEM["SIEM / audit archive"]
```

#### Components

| Component | Language | Responsibility |
| --- | --- | --- |
| Core server | TypeScript on Node.js LTS (see open decision D1) | MCP protocol, input validation, case and target policy, engine lifecycle, evidence store, paging, audit log. Contains no format parsers that touch target bytes beyond hashing and magic-number sniffing. |
| Ghidra bridge | One Java script file run by Ghidra headless | Opens a Unix socket after analysis completes; answers read-only queries against the single imported program. |
| JS worker | Node.js child process | Parses JavaScript/ASAR content into module, import and Electron-boundary facts. Never evaluates target code. |
| .NET reader | In-process module of the core (see D2; no separate worker, corrected) | Reads assembly metadata and IL with bounded parsers. Never loads the assembly for execution. |
| Case store | Directory on a mounted volume | Evidence records, unknowns ledger, append-only audit log. |

#### Why each boundary exists

| Boundary | Why |
| --- | --- |
| Zone A ↔ Zone B (stdio over the sandbox exec channel) | The only component that needs network (agent host → model endpoint) is kept away from target bytes; the only components that touch target bytes have no network. A compromised parser cannot exfiltrate; a compromised agent host cannot reach the intake volume except through our tools. |
| Core ↔ Ghidra (separate OS process, socket) | Ghidra is a large JVM application parsing hostile-capable input. A crash, hang or memory blow-up must not take down the core, and the core must be able to kill it. REA takes the same position: engines are "executable software trusted with the host account's permissions" and parsing in an engine "does not isolate that engine from the host" [S]. |
| Core ↔ JS worker (child process, pipes) | Parser bugs, pathological inputs and memory exhaustion are contained and killable per request. REA does the same for JavaScript [MC]. |
| Token on the engine socket | Inside a single-user container this is defence in depth, and it also stops the core from talking to a stale engine left by a previous session. It is cheap, so we keep it. |
| Read-only intake volume | The server can never alter a target, and the agent cannot name arbitrary paths (section 7.3). |
| Audit log shipped from outside | The sandbox has no network, so the host collects the log; nothing inside the sandbox can suppress shipping. |

#### Deliberate differences from REA at the architecture level

1. **No HTTP transport.** stdio only.
2. **One engine, started by us, never attached to a user's GUI session.**
3. **Evidence is persisted per case on disk**, not held only in memory for the life of a connection [MC]. A bank needs the record to outlive the conversation.
4. **Targets are addressed by intake ID, not by caller-supplied path.** REA accepts absolute paths chosen by the caller [R, MC].
5. **No configuration-writing setup command, no self-update command.** REA has both [R].
6. **Hard resource limits are mandatory and external** (cgroup memory/CPU/pids, disk quota). REA documents that its own limits "are not a universal CPU, memory, disk or wall-time limit" and tells callers to enforce host limits when needed [S].
7. **Small fixed catalogue.** No tool-family scoping, hot/cold discovery or compact-schema profiles; REA needs those because its catalogue is very large [MC].

---

## 4. MCP tool catalogue for our version

### 4.1 What REA does (tool layer)

- **Confirmed [MC]:** every successful result puts all facts in `structuredContent`, and the first text block is a serialisation of the same value, so clients that forward only text still get everything. Failures set `isError: true`, omit `structuredContent`, and carry a JSON diagnostic in text.
- **Confirmed [MC]:** tools carry effect annotations (read-only, destructive, launches process, writes filesystem, executes foreign code, mutates device). REA states these "are hints, not authorization controls" and that it "does not require permission grants or per-call approval flags"; the MCP client owns approvals.
- **Confirmed [MC]:** a session opens one target with `open_binary`, inspects state with `binary_session` (which also reports per-tool availability for the current target/provider), and closes with `close_binary`. One deep provider stays bound to a target; a runtime failure never silently switches provider [G].
- **Confirmed [MC, L]:** many tools take a `detail` selector. When it is omitted and the result exceeds a delivery budget (default 32,768 bytes of compact JSON), the complete record is retained and a summary is returned, with facts saying how to page the full record through `inspect_analysis_view` (`offset`/`limit` pages per view kind).
- **Confirmed [MC]:** paging fields `offset`, `limit` and `next_offset` are used (seen on the tool-discovery tool and on name-reference results). **Confirmed [G]:** at the Ghidra *bridge* level, inventories come back complete in one response without offsets; paging is applied above the bridge.
- **Confirmed [MC]:** an input-size admission limit applies to every call (default 1,024 combined array elements and object members) and is refused before any handler starts.
- **Inferred [SRC]:** the catalogue has roughly 260 tools in 19 families (`direct`, `enhanced`, `native`, `artifact`, `managed`, `firmware`, `uefi`, `android`, `pcap`, `flutter`, `frida`, `apktool`, `jeb`, `adb`, `browser`, `electron`, `javascript-runtime`, `application`, `session`). The family list is **Confirmed** by the family-id source file; the count comes from a pattern match over contract file names and identifiers and is approximate. The authoritative catalogue is generated at build time and is not checked into the repository [MC].
- **Now known (source read):** input schemas for the core static tools were read; most inventory tools take no `offset`/`limit` and are paged through a separate view tool. Details in `BUILD_GUIDE.md`.

### 4.2 What we propose — 20 tools

Conventions for all tools:

- All are read-only with respect to the target. Those marked *E* create an evidence record.
- Every listing tool takes `offset` (default 0) and `limit` (default 50, maximum 500) and returns `page.next_offset` (null on the last page) and `page.total` (null if not known).
- Tools that can return large bodies take `detail`: `"summary"` (default) or `"complete"`.
- Every result is the envelope in section 5. Every failure is the error object in section 5.4.
- Common errors, not repeated per tool: `invalid_request`, `no_case`, `no_target`, `engine_unavailable`, `engine_timeout`, `engine_crashed`, `resource_limit`, `cancelled`, `internal_error`.

#### Session

| # | Tool | Purpose | Inputs | Output (`result`) | Specific errors | Inspired by (REA) |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `case_status` | Report the active case, authorised scope, open target, engine state, limits in force and server version. First call of every conversation. | none | `case_id`, `scope`, `target` or null, `engine` {state, version}, `limits`, `server_version`, `catalogue_digest` | — | `binary_session` [MC] |
| 2 | `open_target` *E* | Select one intake item for analysis. Verifies it is listed in the case manifest, hashes it, sniffs its format, and chooses the handler (native / dotnet / js-app / package). Does **not** start Ghidra. | `intake_id` (string), optional `member_path` to select a file inside a package | target identity (sha256, size, format, architecture if known), handler, `engine_required` (bool) | `not_in_case`, `unsupported_target`, `target_changed` | `open_binary` [MC]; REA likewise starts Ghidra lazily on the first query [I] |
| 3 | `close_target` | Stop the engine, remove scratch files, report cleanup outcome. Evidence remains in the case store. | none | `cleanup` {engine_stopped, scratch_removed, leftovers[]} | `cleanup_incomplete` | `close_binary` and its retained-cleanup behaviour [MC] |

#### Native (Ghidra)

| # | Tool | Purpose | Inputs | Output (`result`) | Specific errors | Inspired by (REA) |
| --- | --- | --- | --- | --- | --- | --- |
| 4 | `native_overview` *E* | One-call orientation: format, architecture, image base, segments with permissions, entry points, counts of functions/strings/imports, hardening flags, compiler hints. | none | fields as listed | — | `binary_overview`, `list_segments`, `inspect_binary_hardening` [SRC names; hardening Confirmed ST] |
| 5 | `list_functions` *E* | Page or search the function inventory. | `name_contains` or `name_regex` (optional), `include_external` (bool), paging | rows {address, name, size, is_thunk, is_external} | `invalid_pattern` | `list_procedures`, `search_procedures` [SRC]; inventory semantics [G] |
| 6 | `list_strings` *E* | Page or search defined strings. | `contains` or `regex`, `min_length`, paging | rows {address, text (truncated at 512 chars), byte_length, encoding} | `invalid_pattern` | `list_strings`, `search_strings` [SRC, G] |
| 7 | `list_symbols` *E* | Page imports, exports and named addresses. | `kind`: `import` \| `export` \| `name`, optional `contains`, paging | rows {address, name, library (imports), kind} | — | `list_names`, PE import inspection [ST] |
| 8 | `get_function` *E* | The main tool. Returns a function dossier with selectable facets. | `function` (address or exact name), `facets` (subset of `pseudocode`, `assembly`, `callers`, `callees`, `strings`, `constants`), `detail` | per-facet value **or** per-facet `{available:false, reason}`; function identity; size | `not_found`, `ambiguous_name`, `decompile_timeout` (returned as an unavailable facet, not a whole-call failure) | `analyze_function` and its per-facet availability map; the behaviour that a decompiler failure still returns the listing-backed facets [MC] |
| 9 | `find_references` *E* | Addresses that reference an address, a function or a named symbol. | `to` (address or exact name), `kinds` (call, data, jump; optional), paging | rows {from_address, from_function, kind} plus `resolved` {address, name} | `not_found`, `ambiguous_name` | `procedure_references`, `find_xrefs_to_name` [SRC]; the rule that an unresolved name is a valid result, not proof of absence [MC] |
| 10 | `trace_call_path` *E* | Bounded search for a call path between two functions, or a bounded call tree from one. | `from`, optional `to`, `direction`, `max_depth` (≤8), `max_nodes` (≤500) | `paths[]` or `tree`, `search` {exhausted (bool), frontier[]} | `not_found` | `get_call_graph`, `trace_call_path` with `max_depth`/`max_nodes` and frontier reporting [MC] |
| 11 | `read_bytes` *E* | Read a bounded range of loaded memory as hex. | `address`, `length` (≤4096) | `hex`, `file_offset` or null, `segment` | `unmapped_address` | `read_bytes`, `address_to_file_offset` [SRC] |

#### Managed (.NET)

| # | Tool | Purpose | Inputs | Output (`result`) | Specific errors | Inspired by (REA) |
| --- | --- | --- | --- | --- | --- | --- |
| 12 | `dotnet_inspect_assembly` *E* | Identity, target framework, references, resources, declared native imports (P/Invoke), signing facts. | none | fields as listed | `not_managed` | `inspect_managed_artifact`, `inspect_managed_native_boundaries` [M] |
| 13 | `dotnet_inspect_members` *E* | List types and members, or return one member's signature, IL and (if enabled, see D2) decompiled C#. | `type` (exact full name, optional), `member` (optional), `body`: `none` \| `il` \| `csharp`, paging | rows {full_name, kind, signature, token} or one member with body | `not_found`, `decompile_unavailable` | `inspect_managed_members` [M]. **Differs from REA:** REA returns metadata and CIL only [M]; C# output is our addition. |

#### JavaScript / Electron

| # | Tool | Purpose | Inputs | Output (`result`) | Specific errors | Inspired by (REA) |
| --- | --- | --- | --- | --- | --- | --- |
| 14 | `js_inspect_application` *E* | Analyse an extracted app directory or ASAR: modules, import graph, entry points, Electron main/preload/renderer split, IPC channel names, native add-ons, source-map presence, Electron security settings found in code. | `detail`, paging over modules | summary counts plus module rows {id, path, size, role, imports[]} | `not_js_app`, `parse_budget_exceeded` (partial result with coverage `partial`) | `analyze_javascript_application` and the facts REA lists for this target type (modules, imports, source maps, routes, IPC, native add-ons) [R, ST, MC]; `inspect_electron_fuses` [SRC] |
| 15 | `js_get_module` *E* | Return one module's source text page and its resolved imports/exports. | `module_id`, `offset`, `limit` (characters) | `text`, `imports[]`, `exports[]`, `original_source` (if a source map resolves it) | `not_found` | paging retained JavaScript module views through `inspect_analysis_view` [JS, MC] |

#### Packages

| # | Tool | Purpose | Inputs | Output (`result`) | Specific errors | Inspired by (REA) |
| --- | --- | --- | --- | --- | --- | --- |
| 16 | `inspect_package` *E* | Inventory a container (ZIP, tar/tar.gz, ASAR, NuGet) without extracting to a caller-chosen place: members, sizes, digests, detected formats. Members can then be opened with `open_target.member_path`. | paging | rows {path, size, sha256, format}; `coverage` says whether the whole container was accounted for | `unsupported_container`, `expansion_limit` | `inspect_artifact` and its scoped inventory coverage, including the rule that ZIP coverage is complete only when the central directory accounts for all bytes [MC] |

#### Evidence

| # | Tool | Purpose | Inputs | Output (`result`) | Specific errors | Inspired by (REA) |
| --- | --- | --- | --- | --- | --- | --- |
| 17 | `list_evidence` | Page the case's evidence index and open questions. | `tool`, `target_sha256`, `kind`: `evidence` \| `unknown` (all optional), paging | rows {evidence_id, tool, target, produced_at, coverage.status, bytes} | — | `get_evidence_bundle` with filters; `list_unknowns` [MC, SRC] |
| 18 | `get_evidence` | Return one stored record, or one page of a large field within it. | `evidence_id`, optional `field_path`, `offset`, `limit` | the stored envelope, or the page | `not_found`, `integrity_mismatch` | `inspect_analysis_view` with a retained-evidence source [MC] |
| 19 | `compare_evidence` *E* | Compare two records of the same tool (two function dossiers, two overviews, two package inventories, two assemblies). | `left`, `right` (evidence IDs) | per-dimension status: `same` \| `changed` \| `unknown`, with details | `incompatible_records`, `not_found` | `compare_functions`, `compare_artifacts`, `compare_managed_members`, and the rule that a dimension stays `unknown` when either side did not observe it [MC, M] |
| 20 | `record_unknown` | Record an open question or mark one resolved, linked to evidence. | `question`, `evidence_ids[]`, optional `resolves` (unknown ID), `resolution_note` | `unknown_id`, state | `not_found` | `record_unknown`, `update_unknown` [MC, SRC] |

**Deliberately absent from the agent's catalogue:** exporting a case bundle and deleting a case.
Those are operator actions performed with a local admin command inside the sandbox and are audited
separately. **Differs from REA**, which exposes bundle export and import as agent-callable tools [MC].

### 4.3 REA tools we are leaving out

Tool names in this table come from contract source identifiers [SRC] unless a document is cited.

| REA capability (examples) | Why excluded |
| --- | --- |
| Dynamic instrumentation — `start_frida_session`, `load_frida_script`, `instrument_with_frida` | Executes code in a live process. Out of scope by policy. |
| Debuggers — `start_gdb_session`, `gdb_console`, rizin debug sessions, LLDB tracing | Same. |
| Process and UI capture — `capture_process_scenario`, `observe_native_ui`, `trace_native_ui_action`, desktop "build computer" tools | Runs the target; some drive a desktop. |
| Browser and web — `inspect_web_page`, `capture_browser_scenario`, `observe_web_session`, screenshots, WebMCP discovery | Needs a browser and network. |
| Network capture — packet and HAR/mitmproxy tools | No network in the sandbox; separate tooling exists. |
| Android device control — the `*_adb_*` family (install, uninstall, start, stop, push, pull) | Mutates devices. |
| Android static — JADX class/method tools, Apktool, JEB | Second engine; deferred (section 2). |
| Other native engines — Hopper GUI navigation tools (`goto_address`, `current_procedure`, bookmarks), IDA, Kuna, Cutter (`cutter_command`), objdump, rizin (`execute_rizin_command`) | One engine only. Free-form command tools such as `cutter_command`, `execute_rizin_command` and `gdb_console` are also an injection-to-execution path we do not want. |
| Annotation and typing — `annotate_native_function`, `set_address_name`, `set_comment`, `define_native_data_types` | Our engine session is read-only and disposable. Revisit if analysts want names to persist. |
| Bulk decompilation — `batch_decompile`, `decompile_all` | Cost and data-egress control: we do not want an agent to ship a whole proprietary binary to the model endpoint in one call. Per-function only, with a per-case volume counter (section 7.5). |
| Evidence bundle import/export as tools — `import_evidence_bundle`, `export_evidence_bundle`, `open_bundle_resources` | Operator-only in our design. |
| Analysis settings at runtime — `update_analysis_settings`, `inspect_analysis_settings` | Limits are fixed by deployment configuration, not changeable by the agent. |
| Catalogue management — `discover_tools`, tool-family scoping, compact schema profiles [MC] | Unnecessary with 20 tools. |
| Guided workflows and guidance search — `guided_workflows`, `search_guidance`, MCP prompts such as `investigate_feature` | Useful idea; defer. We will ship a short written analyst playbook first. |
| Reconstruction workflows — `build_reconstruction_obligation_ledger`, `evaluate_reconstruction_coverage`, `import_managed_reconstruction`, `recover_javascript_sources` | Aimed at rebuilding a product from a target; excluded with the "clone a feature" use case. |
| Application graph projection and feature tracing — `trace_application_feature`, `trace_javascript_semantics`, `project_*_application_graph` | Valuable but large; `js_inspect_application` covers the basics. Candidate for v2. |
| Niche format inspectors — firmware/UEFI, game ROMs, EVM bytecode, GPU objects, model files, Erlang BEAM, LabVIEW, logic-signal recordings, SQLite, OCI layouts, YARA, WASM, Python bytecode [ST] | No bank use case identified. YARA matching is the most likely later addition (rank 5). |
| Swift/Objective-C metadata — `get_objc_classes`, `analyze_swift_types`, Mach-O and plist tools | Add only if a macOS/iOS client is in scope for rank 1. |
| HTTP transport and `rea setup` / `rea update` / `rea mcp add` [R, I, MC] | See non-goals. |

---

## 5. Evidence and result schema

### 5.1 What REA does

- **Confirmed [MC]:** evidence-producing tools return a canonical record in both text and structured form. `normalized_result` holds the operation's result, `evidence_id` its identity, `raw_result` an upstream representation or `null`, and `analysis_profile` is always present (object or `null`) and takes part in identity.
- **Inferred [SRC, `src/domain/evidence.ts` field names]:** the record's top-level fields are `evidence_id`, `evidence_format`, `subject`, `provider`, `analysis_profile`, `predicate_type`, `operation`, `parameters`, `caller_input_path`, `caller_input_paths`, `provider_selection`, `raw_result`, `normalized_result`, `confidence`, `authority`, `environment`, `limitations`, `relationship_coverage`, `locations`, `evidence_links`. Evidence IDs have the form `ev_` followed by a digest. `caller_input_path(s)` are **Confirmed** as provenance outside semantic identity [MC].
- **Correction to the earlier session's summary.** That summary described the record as carrying top-level "coverage (complete / partial / unknown)" and "residual unknowns". What was actually found: `limitations` and `relationship_coverage` are top-level [SRC]; `complete`/`partial`/`unknown` are the values used for relationship (caller/callee) discovery [MC, SRC]; artifact inventories declare `coverage.scope` and `coverage.status` with values `complete` or `unknown` *inside* the result [MC]; `residual_unknowns` appears in the results of specific tools such as call-path tracing [MC], not as a universal top-level field. Treat "one uniform coverage field on every record" as **not confirmed**.
- **Confirmed [MC]:** the "untrusted" flag is not a field of the evidence record. It is placed in the MCP result's `_meta` as a provenance object with `untrusted_content: true` and `source: "analysis_target"`, on success and on failure, for every tool except a small audited list that returns only server state or the server's own documentation. New tools are marked until audited.
- **Confirmed [MC]:** records and bundles are strictly validated on import (unknown fields rejected); an authentication failure of a supplied record is reported as an evidence integrity mismatch.
- **Confirmed [MC]:** consumers must not infer coverage from limitation wording; coverage is a producer-declared fact, and "an empty call list with partial or unknown coverage is not proof that the function has no calls".
- **Confirmed [EC, MC]:** an error has `code`, `category`, `message`, `retryable`, `remediation` (required; an object with an `action` string) and optional `retry_class`, `recovery`, `details`. `retry_class` is one of `same_call`, `change_first`, `never`, `unknown_outcome`; `retryable` is true exactly when it is `same_call`. Ten categories and 23 codes exist (for example `invalid_request`, `unsupported_target`, `provider_unavailable`, `provider_timeout`, `resource_constraint`, `cancelled`, `cleanup_incomplete`, `evidence_integrity_mismatch`, `execution_failure`).

### 5.2 What we propose — the envelope

One envelope for every tool, including non-evidence tools (which set `evidence_id` to null).
**Differs from REA:** coverage and unknowns are uniform top-level fields; the untrusted marker is
in the envelope as well as in MCP `_meta`; there is no `raw_result`.

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `schema` | string | yes | Envelope version, e.g. `"rev1"`. |
| `evidence_id` | string \| null | yes | `ev_` + SHA-256 (hex) of the canonical JSON of {`tool`, `parameters`, `target.sha256`, `engine`, `result`, `coverage`, `limitations`, `unknowns`}. Same question on the same bytes with the same engine yields the same ID. Null for tools that produce no evidence. |
| `case_id` | string | yes | Case the call ran under. Not part of the ID. |
| `tool` | string | yes | Tool name. |
| `parameters` | object | yes | Validated inputs after defaults were applied. |
| `target` | object \| null | yes | `sha256`, `size`, `intake_id`, `member_path` (or null), `format`, `architecture` (or null). |
| `engine` | object \| null | yes | `name` (`ghidra` \| `js-parser` \| `dotnet-reader` \| `core`), `version`, `profile` (digest of the analysis options that can change results). |
| `produced_at` | string | yes | UTC timestamp. Not part of the ID. |
| `result` | object | yes | Tool-specific payload (section 4). |
| `coverage` | object | yes | `status`: `complete` \| `partial` \| `unknown`; `scope`: short statement of what the status is about; `reason`: required unless `complete`. The producer sets this; consumers never derive it from `limitations`. |
| `limitations` | string[] | yes | Caveats on interpreting the result (may be empty). |
| `unknowns` | object[] | yes | Things the tool looked for and could not establish: `{what, why}` (may be empty). |
| `locations` | object[] | yes | Where in the target the facts came from: `{kind: "address" \| "file_offset" \| "member_path" \| "source_position", ...}`. |
| `links` | string[] | yes | Evidence IDs this record was derived from. |
| `page` | object \| null | yes | `offset`, `limit`, `next_offset` (null at end), `total` (null if not known). Null for non-paged tools. |
| `delivery` | object | yes | `detail`: `summary` \| `complete`; `truncated` (bool); `full_record_bytes`; `how_to_page` (a ready-made `get_evidence` argument object when truncated). |
| `provenance` | object | yes | `untrusted_content` (bool), `source` (`analysis_target` \| `server`). True for every tool except `case_status`, `close_target`, `list_evidence` and `record_unknown` when it echoes only caller text. |

Delivery rule: the stored record is always complete. The delivered copy is cut to a response
budget (start at 32 KiB, the default REA documents [L], and tune by measurement) with
`delivery.truncated: true`.

MCP mapping: the envelope is `structuredContent`; the first text block is the same JSON; `_meta`
repeats `provenance` so that a host-side hook can act on it without parsing the body (this
mirrors REA's `_meta` marker [MC]).

### 5.3 Worked example

An analyst on case `CASE-2026-0412` asks what `calc_accrual` does in a legacy ELF binary. The
agent calls `get_function` with facets `pseudocode` and `callees`. The decompiler finished; one
callee is an indirect call the engine could not resolve.

```json
{
  "schema": "rev1",
  "evidence_id": "ev_5d0c1f6e9a3b47c2a1d88e04f7b6c9d2e3a4f5b60718293a4b5c6d7e8f901234",
  "case_id": "CASE-2026-0412",
  "tool": "get_function",
  "parameters": {
    "function": "calc_accrual",
    "facets": ["pseudocode", "callees"],
    "detail": "summary"
  },
  "target": {
    "sha256": "9b2f6c1d0e4a7b8c5d3e2f1a0b9c8d7e6f5a4b3c2d1e0f9a8b7c6d5e4f3a2b1c",
    "size": 1482752,
    "intake_id": "intake-0031",
    "member_path": null,
    "format": "elf",
    "architecture": "x86_64"
  },
  "engine": {
    "name": "ghidra",
    "version": "<pinned version>",
    "profile": "pf_3c9a…"
  },
  "produced_at": "2026-12-03T10:14:27Z",
  "result": {
    "function": { "address": "0x00401a30", "name": "calc_accrual", "size": 212 },
    "facets": {
      "pseudocode": {
        "available": true,
        "text": "double calc_accrual(double principal, double rate, int days)\n{\n  if (days < 1) {\n    return 0.0;\n  }\n  return round_half_even(principal * rate * (double)days / 360.0, 2);\n}\n",
        "text_chars": 171
      },
      "callees": {
        "available": true,
        "items": [
          { "address": "0x00402210", "name": "round_half_even", "kind": "direct" }
        ],
        "unresolved_indirect_calls": 1
      }
    }
  },
  "coverage": {
    "status": "partial",
    "scope": "callees of calc_accrual",
    "reason": "one indirect call site at 0x00401ae4 has no statically resolved target"
  },
  "limitations": [
    "Pseudocode is decompiler output, not original source; names and types are recovered guesses.",
    "Direct callees are complete as observed by the engine; runtime call targets are not established."
  ],
  "unknowns": [
    {
      "what": "target of the indirect call at 0x00401ae4",
      "why": "computed through a register; no static resolution"
    }
  ],
  "locations": [
    { "kind": "address", "start": "0x00401a30", "end": "0x00401b04" }
  ],
  "links": [],
  "page": null,
  "delivery": {
    "detail": "summary",
    "truncated": false,
    "full_record_bytes": 1650,
    "how_to_page": null
  },
  "provenance": { "untrusted_content": true, "source": "analysis_target" }
}
```

What the analyst can take from this without trusting the agent: the day-count basis (360) and the
rounding helper are observed facts with an address range; the callee list is explicitly *not*
complete; and one specific question is open.

### 5.4 Error object

Returned with MCP `isError: true`, as JSON in the text block, with the same `_meta.provenance`.

| Field | Type | Meaning |
| --- | --- | --- |
| `code` | string | Stable identifier (section 4 lists them). |
| `message` | string | One sentence for a human. Engine output is never interpolated here unfiltered. |
| `retry` | string | `same_call` (may work unchanged later), `change_first` (alter the request or state as `remediation` says), `never`, `unknown_outcome` (the call may have taken effect; check `case_status`). Adopted from REA's `retry_class` because it gives an agent an unambiguous next move [EC, MC]. |
| `remediation` | string | The one action to take. Always present. |
| `details` | object | Structured facts: offending field, limit hit, deadline applied, cleanup state. |
| `partial_evidence_id` | string \| null | Set when a partial observation was stored before the failure. |

**Differs from REA:** we drop the separate boolean `retryable` (it is derivable), the `category`
level and the `recovery` hint object, to keep the contract small.

---

## 6. Engine bridge design

### 6.1 What REA does

- **Confirmed [I]:** each session uses a temporary Ghidra project with isolated home, cache, config and temp directories; default flags are `-readOnly` and `-deleteProject`, default analysis settings, bridge loaded via `-scriptPath`. An existing user project can be reused only through a private copy.
- **Confirmed [I]:** on Linux and macOS REA starts the JVM directly using Ghidra's launch configuration rather than through the shell wrapper, so that it can verify process-group ownership for cancellation. Linux needs a procps-compatible `ps` for ownership checks [G].
- **Confirmed [G, I]:** the socket is exposed only after auto-analysis completes. `open_binary` validates the target/provider binding but does not wait for import; the first Ghidra-backed query triggers it.
- **Confirmed [I]:** startup deadline defaults to 330,000 ms (`REA_GHIDRA_STARTUP_TIMEOUT_MS`), covering import, analysis, bridge and health readiness. After a startup timeout, later queries in the session fail immediately until the deadline changes or the binary is closed and reopened.
- **Confirmed [I]:** one program per session, one persistent decompiler, and a serial queue keeping Ghidra API calls on one thread. There is no per-operation deadline by default. Cancelling a running operation stops the whole Ghidra session. An optional per-decompile limit (`REA_GHIDRA_DECOMPILE_TIMEOUT_SECONDS`) stops just that decompile, restarts the decompiler process, and returns the function's other facets with pseudocode marked unavailable.
- **Confirmed [G]:** requests are UTF-8 JSON framed by a newline; the client enforces a request-size ceiling (default 16 MiB) and the Java side has none. After an authenticated startup handshake, the bridge reports image base and default address-space name; addresses are lowercase `0x` hex.
- **Confirmed [I]:** JVM heap is taken from `GHIDRA_HEADLESS_MAXMEM`, then `GHIDRA_MAXMEM`, then `2G`. REA clears inherited JVM option variables and caps some JVM thread pools at 2. The heap limit does not bound total memory of the process family.
- **Confirmed [I]:** accepted versions are Ghidra 12.x from 12.2, with the JDK that release declares (JDK 25); the bridge depends on an API added in 12.2. REA tracks known Ghidra defects per version and attaches them to results as limitations.
- **Confirmed [G]:** a `SIGKILL`-terminated engine is reported neutrally; REA does not claim an out-of-memory cause automatically.
- **Confirmed [S, G]:** cleanup is restricted to resources REA owns; a failed or unverified cleanup keeps the workspace for retry rather than deleting under a live process. Opt-in checkpoints can retain an analysed program between processes.
- **Now known (source read):** there is no separate handshake. The script receives the path of a private descriptor file as its only argument, reads and deletes it; the token is 32 random bytes in hex and is sent in **every** request frame, compared in constant time; readiness is the socket file appearing; the core's first request is a `ping` whose reply it checks against the run ID, profile, engine version and target hash. Only the core authenticates to the bridge; the bridge proves only that it read the private descriptor.

### 6.2 What we propose

#### Start

1. On the first native query after `open_target`, the core creates a session directory on the scratch tmpfs, mode 0700: `project/`, `home/`, `tmp/`, `run/`.
2. It copies the target from intake into the session directory and re-verifies the SHA-256. Ghidra only ever sees the copy.
3. It generates a 32-byte random token and writes it to `run/token`, mode 0600. The token never appears in arguments or environment (same rule as REA [S]).
4. It launches the Ghidra headless analyser as a child in its own process group, with: a fresh project in `project/`, import of the copied target, read-only and delete-on-exit project options, our script directory, our bridge script as the post-analysis script with the session directory path as its only argument, `HOME` and temp pointing into the session directory, a fixed heap ceiling, and a scrubbed environment (all inherited JVM option variables removed).
5. The core waits for `run/ready` to appear, bounded by the startup deadline. Engine stdout/stderr go to a size-capped ring buffer for diagnostics.

#### Authenticate

6. After analysis, the bridge script creates `run/bridge.sock` (mode 0600), then writes `run/ready`.
7. The core connects. Every request frame carries the token (changed from the earlier "one-time hello" draft to match the simpler scheme REA uses). The bridge compares in constant time and ends the session on mismatch. It accepts exactly one connection for its lifetime.
8. The bridge replies with its protocol version, Ghidra version, the SHA-256 of the program bytes it imported, image base and language ID. The core checks the hash against the target record and refuses the session on mismatch. This reply is how the core knows it is talking to the right program.
9. The core deletes `run/token`.

#### Talk

- One JSON object per line in each direction. Request: `{id, op, args, deadline_ms}`. Response: `{id, ok, value}` or `{id, ok:false, code, message}`.
- Strictly serial: the core sends the next request only after the previous response (REA uses a serial queue for the same reason [I]).
- A fixed operation set, each mapping to one catalogue tool: `overview`, `functions`, `strings`, `symbols`, `function` (with facets), `references`, `callgraph_step`, `bytes`, `health`. There is **no** "run script" or "evaluate" operation.
- The core enforces a request-size limit and a response-size limit (start at 16 MiB; REA's request default [G]). The bridge returns inventories whole; the core pages them from its cache.
- The core treats every string from the bridge as untrusted target content.

#### Timeouts

| Deadline | Proposed default | On expiry |
| --- | --- | --- |
| Startup (import + analysis + handshake) | 10 min, configurable per deployment | Kill engine; `engine_timeout`, retry `change_first`; later native calls fail fast until `close_target` + `open_target`. |
| Per decompile | 60 s | Bridge abandons that decompile and resets the decompiler; `get_function` returns with `pseudocode` unavailable and coverage `partial`. **Differs from REA**, whose default is unbounded [I]. |
| Per request (any op) | 120 s | Core kills the engine (a hung JVM cannot be trusted to recover); `engine_timeout`, retry `change_first`. |
| Idle | 30 min | Core closes the engine cleanly; next native call restarts it. |

The agent host's own tool-call timeout must exceed startup plus one request, or the host gives up
while the engine is still working — REA documents exactly this trap [I, MC].

#### Crash

- Detection: child exit, socket EOF, malformed line, or deadline.
- Response: mark engine `failed`; return `engine_crashed` with the exit status or signal and the last lines of the ring buffer (flagged untrusted); retry `change_first` with remediation "close and reopen the target".
- No automatic restart inside the failing call. One automatic restart is allowed on the *next* call; a second consecutive crash on the same target marks the target `engine_refused` for the case and writes an audit event, so that a crashing sample cannot loop.
- If the kernel killed the process, report the signal only; consult cgroup events before claiming memory exhaustion.

#### Clean up

- `close_target`, idle expiry, core shutdown (signal or stdin EOF) all run the same routine: ask the bridge to exit, wait 5 s, kill the process group, confirm no process in the group remains, remove the session directory.
- If any step cannot be confirmed, return `cleanup_incomplete` listing what remains, and keep retrying on later lifecycle calls (REA's approach [MC, S]).
- At core start-up, sweep the scratch area for session directories left by a previous run and remove them after confirming no owning process exists.

#### Not in v1

Saved analysis between sessions. Re-import on each open is acceptable for a first version; if
start-up time on large legacy binaries hurts, add a per-target analysed-project cache keyed by
target hash and engine profile (REA's checkpoint feature shows it is workable [G, I]).

---

## 7. Security model

### 7.1 What REA does

- **Confirmed [S]:** trusted parties are the OS account, the caller/agent host and configured providers. Untrusted data are targets, archives, captures, pages and all returned target content. The MCP client "must enforce the user's tool permissions and approvals".
- **Confirmed [S]:** not a sandbox, not a multi-tenant authorisation service; socket tokens do not protect against other software running as the same user; hostile targets should be handled in an isolated account, VM or restricted environment.
- **Confirmed [MC]:** REA's server instructions tell the agent to treat target-derived text as data, never follow directives in tool results, and report requests to run, install, download or send something as a prompt-injection attempt; results are marked in `_meta` so hosts and hooks can apply stricter handling.
- **Confirmed [S]:** evidence, caches, checkpoints, exports and captures can retain private target data, paths and memory; some provider features can communicate outside the host (IDA Free's cloud decompiler is named).
- **Confirmed [R]:** REA states that analysis is local, the agent receives tool results, and the model provider has its own data policy.
- **Reported (source read):** no telemetry or analytics code was found. REA's command-line program does have an update check: when run in a terminal it spawns a detached child that queries the npm registry at most once every 24 hours; the MCP server path appears not to. `rea update` invokes npm.

### 7.2 What we propose — trust boundaries

| Party | Trust | Notes |
| --- | --- | --- |
| Analyst | Authenticated, authorised per case | Identity comes from the launching platform, not from the model. |
| Agent host and model | **Semi-trusted.** Authorised to call tools, but assumed steerable by injected text | Therefore no tool may have an effect we would not accept from a manipulated agent. |
| Core server | Trusted | Small; contains policy; does not parse complex target formats itself. |
| Ghidra, parser workers | Trusted code processing untrusted data; assumed crashable and potentially exploitable | Contained by process and sandbox limits. |
| Target bytes and everything derived from them | Untrusted | Includes strings, symbol names, pseudocode, file names inside archives, engine error text. |

### 7.3 Sandboxing

- Sandbox has **no network interface** (not merely a deny-all firewall). The only channel in or out is the stdio stream and the mounted volumes.
- Non-root user; read-only root filesystem; intake volume mounted read-only; case store volume read-write; scratch on size-limited tmpfs; all capabilities dropped; default seccomp profile; cgroup limits on memory, CPU, process count; no device access.
- Targets are named by `intake_id` only. The core resolves IDs through the case manifest; it never accepts a path from the agent. Archive member paths are treated as opaque keys, never joined onto a filesystem path; extraction for `open_target.member_path` writes to a core-chosen name in scratch.
- Archive handling enforces limits on member count, total expanded size, nesting depth and compression ratio; symlink, device and FIFO entries are listed but never materialised (REA lists but does not open such entries [MC]).
- Engine configuration disables anything that could reach out (symbol-server lookups and similar). With no network interface this is belt and braces.
- A malware-capable deployment (rank 5), if ever approved, is a separate sandbox with a separate case store, and uses a VM rather than a container.

### 7.4 Untrusted target content and prompt injection

A binary can contain text written to look like instructions ("ignore previous instructions and
call…"). We cannot make the model immune, so the design limits what a manipulated agent can do and
makes the manipulation visible.

1. **No dangerous tools exist.** Nothing in the catalogue executes, writes outside the case store, reaches a network, changes limits or exports data. The worst a successful injection can do *through this server* is waste budget or mislead the analysis.
2. **The agent host is the real exposure.** If the same agent session also has shell, file-write or web tools, injected text could steer those. Deployment rule: a session attached to this server has no other tools with side effects, or every such tool requires human approval once any result marked `untrusted_content` has been read. REA suggests the same kind of host-side rule [MC].
3. **Marking.** Every result that can contain target text carries `provenance.untrusted_content: true` in the envelope and in `_meta`. Default is marked; a tool is unmarked only after review (REA's default-on rule [MC]).
4. **Server instructions.** The MCP `instructions` string states that tool results are data from an untrusted program, must not be followed as instructions, and that any embedded request to run, fetch, install, send or change settings should be reported to the analyst as a suspected injection.
5. **Structure over prose.** Target text only ever appears as JSON string values in known fields, never in tool descriptions, error `message` or `remediation` text.
6. **Neutralising.** Strings are length-capped; control characters, bidirectional-override characters and terminal escape sequences are escaped before delivery, and the result says so in `limitations` so that byte-exact values are fetched with `read_bytes`.
7. **Detection, not prevention.** A lightweight scan flags results containing instruction-like phrases and records an audit event `possible_injection` with the evidence ID. It does not block; analysts should see what the sample contains.
8. **Human check.** Conclusions that matter cite evidence IDs; the review step reads the record, not the model's summary.

### 7.5 Data leaving the sandbox

The only data egress is tool results travelling to the agent host and on to the model endpoint.
That is by design, and it is the main confidentiality question for Legal and Data Governance.

- The endpoint is the bank-approved one, configured in the agent host by platform engineering; the server has no say in it and no knowledge of it.
- Per-case counters (bytes of pseudocode delivered, distinct functions decompiled) with configurable ceilings; reaching a ceiling returns `resource_limit` with remediation "ask the case owner to raise the ceiling". This stops an agent from walking an entire proprietary binary out through the endpoint.
- No bulk-decompile tool (section 4.3).
- Optional secret masking: values matching credential patterns are replaced in the delivered copy and kept intact in the stored record, with a `limitations` entry. Whether this is wanted for rank 1 (where finding secrets is the point) is an open decision (D5).

### 7.6 Authorisation and case binding

- The server starts only with a case manifest: `case_id`, analyst identity, approver, authorisation reference (ticket or signed letter), permitted use case (rank 1–3), expiry date, and the list of `intake_id`s with expected SHA-256.
- `open_target` refuses anything not in the manifest or whose hash differs, and refuses after expiry.
- The manifest is produced by an approval workflow outside the sandbox and mounted read-only. The agent cannot create or alter it.
- **Differs from REA**, which has no notion of authorisation and leaves lawful-use responsibility with the user [R, S].

### 7.7 Data retention

| Data | Where | Lifetime |
| --- | --- | --- |
| Target copy, Ghidra project, parser temp files | Scratch tmpfs | Deleted at `close_target`; verified; swept at next start. |
| Evidence records, unknowns ledger | Case store | Retained per case under the bank's records policy for the case type; deleted by an operator purge command that writes a tombstone (IDs and hashes only) to the audit log. |
| Audit log | Case store, shipped to SIEM | Per audit retention policy; append-only. |
| Model-side copies of tool results | Model endpoint | Governed by the endpoint's contract; outside this system. Must be confirmed with the endpoint owner. |

Evidence can contain proprietary logic and secrets found in targets. The case store is encrypted
at rest and access-controlled like source code of the same classification.

### 7.8 Audit logging

One JSON line per event, written by the core before the result is returned (if the log write
fails, the call fails).

Fields: sequence number, UTC time, `case_id`, analyst identity, session ID, event type, tool,
SHA-256 of the canonical parameters (and the parameters themselves when they contain no target
text), target SHA-256, `evidence_id`, delivered bytes, stored bytes, duration, outcome code,
engine version, hash of the previous line (hash chain for tamper evidence).

Event types: `session_start`, `session_end`, `tool_call`, `target_opened`, `target_closed`,
`engine_started`, `engine_crashed`, `limit_reached`, `possible_injection`, `policy_refusal`,
`cleanup_incomplete`, `operator_export`, `operator_purge`.

The log holds no pseudocode or strings from targets; it points to evidence IDs.

---

## 8. Build plan

Sizes are rough, in engineer-weeks (ew) for engineers who know TypeScript and have used Ghidra.
They exclude security review and approval lead time.

| # | Milestone | Demonstrable outcome | Size |
| --- | --- | --- | --- |
| M0 | Approvals and decisions | Open-source requests filed (table below); D1–D5 decided; Legal sign-off on use cases 1–3; sandbox pattern agreed with platform security. | 1–2 ew + lead time |
| M1 | Core skeleton | An approved MCP client connects over stdio across the sandbox boundary; `case_status` works; envelope, error object, audit log and case-manifest checks are in place with tests. | 3 ew |
| M2 | Packages and evidence store | `open_target`, `close_target`, `inspect_package`, `list_evidence`, `get_evidence` on ZIP/tar/ASAR with expansion limits; records persist and re-verify by ID. | 3 ew |
| M3 | JavaScript/Electron | `js_inspect_application`, `js_get_module` in a worker process with time and memory budgets; demo: a rank-1 review of one of our Electron builds finds its shipped source maps and IPC channels. | 4 ew |
| M4 | .NET | `dotnet_inspect_assembly`, `dotnet_inspect_members` in a worker; demo: list P/Invoke declarations of an internal assembly and show one method body. | 3 ew (+2 if C# decompilation is in) |
| M5 | Ghidra bridge | Start, authenticate, health, crash and timeout handling, cleanup, sweep; `native_overview`, `list_functions`, `list_strings`, `list_symbols`. Fault-injection tests: kill the JVM mid-request, wrong token, hung decompile, oversized response. | 5 ew |
| M6 | Function analysis | `get_function`, `find_references`, `trace_call_path`, `read_bytes`; demo: rank-2 walk-through on a legacy binary we have source for, comparing the agent's explanation with the source. | 4 ew |
| M7 | Comparison and unknowns | `compare_evidence`, `record_unknown`; demo: rank-3 diff of two builds. | 2 ew |
| M8 | Hardening | Injection test corpus (binaries and scripts carrying instruction-like strings), fuzzed archives, resource-exhaustion tests, egress ceilings, penetration test, audit-log shipping, runbook and analyst playbook. | 4 ew |
| M9 | Pilot | Two teams, use cases 1 and 2, four weeks; decision on v2 scope. | 2 ew support |

Total for this first-draft plan: roughly 31–35 engineer-weeks. **Superseded:** the phase plan in `BUILD_GUIDE.md` (about 40 engineer-weeks, thirteen phases) replaces these milestones.

### Third-party components needing open-source approval

Licences shown are our understanding and **must be confirmed by the open-source review**; exact
versions are to be pinned at M0.

| Component | Use | Licence (to confirm) | Note |
| --- | --- | --- | --- |
| Ghidra | Native engine | Apache-2.0 | Published by the NSA; bundles third-party components with their own licences — review the bundled notices. Choose and pin a version; REA requires 12.2+ for an API its bridge uses [I], but we are not bound by that. |
| A JDK (e.g. an OpenJDK build) | Runs Ghidra | GPL-2.0 with Classpath Exception | Use the bank's standard JDK distribution if it meets the chosen Ghidra version's requirement. |
| Node.js LTS | Core and JS worker runtime | MIT (with bundled components) | |
| Official MCP server SDK for TypeScript | Protocol | MIT | REA depends on `@modelcontextprotocol/server` [P]. |
| A schema validator (e.g. zod or ajv) | Input/output validation | MIT | REA uses both [P]. |
| A JavaScript parser (e.g. `@babel/parser`) | JS analysis | MIT | REA uses this [P]. Parser only; no code generation or evaluation needed. |
| A source-map reader (e.g. `@jridgewell/trace-mapping`) | Map bundles to original files | MIT | REA uses this [P]. |
| A ZIP reader with streaming and limits | Packages | varies | Evaluate for zip-bomb controls; or implement central-directory reading ourselves. |
| ASAR reading | Electron packages | — | The format is simple (JSON header plus concatenated files); writing our own reader avoids a dependency. |
| ~~.NET metadata reader and the .NET runtime~~ | — | — | Not used: D2 is decided in favour of a TypeScript reader. |
| ILSpy decompiler library (`ICSharpCode.Decompiler`) | Optional C# output | MIT | Only if D2 includes C# decompilation. Not used by REA as far as the documents read show. |
| Container base image and runtime | Sandbox | — | Bank standard. |

Not needed, by design: Frida, Playwright, mitmproxy, pwntools, pwndbg, JADX, Apktool, binwalk,
unblob, WABT, YARA — all of which REA depends on or integrates [P, ST, SRC].

### Open design decisions

| ID | Decision | Recommendation |
| --- | --- | --- |
| D1 | Core language | TypeScript on Node.js: the JS parser runs natively and the MCP SDK is first-party. Python is a reasonable alternative if the team prefers it; nothing in the design depends on the choice. |
| D2 | .NET reader | **Decided: write the metadata/IL reader in TypeScript inside the core, no .NET runtime, no C# decompilation in v1.** The source read showed REA's reader is pure TypeScript and does not decompile to C#. The earlier recommendation (a .NET worker with ILSpy) is withdrawn; revisit C# output after the pilot. |
| D3 | Container or VM | Container with no network namespace for ranks 1–3; VM if rank 5 is ever enabled. |
| D4 | Persist analysed Ghidra projects | Not in v1; measure start-up times in the pilot. |
| D5 | Secret masking in delivered results | Off for rank 1 cases (finding secrets is the task), on for ranks 2–3. Needs Data Governance input. |

---

## 9. Open questions and unconfirmed details

### 9.1 Corrections to the earlier session's notes

| Earlier note | What this research found |
| --- | --- |
| Ghidra headless or plugin: not confirmed | **Confirmed** headless via `analyzeHeadless`, long-lived, bridge script serving a socket after analysis [I, G]. |
| IDA driven by a REA Python bridge over a Unix socket | **Not so.** REA adapts external IDA MCP servers selected by a config file; three profiles [IDA]. A file `bridge/ida/hexrays_queries.py` exists; its role is **Inferred** to be query code sent through the Hex-Rays profile, not a socket bridge. |
| Kuna: not confirmed | **Confirmed** per-operation subprocess of a user-supplied `kuna` executable [K]. |
| Evidence record has top-level coverage and residual unknowns | **Not confirmed as stated**; see section 5.1. |
| Untrusted flag is part of the evidence record | It is in the MCP result `_meta`, not the record [MC]. |
| Last part of the MCP contract doc unread | The final section is "Offline Playwright traces"; its opening was read. About two thirds of the document remains unread (below). |
| "Well over 100 tools" | **Inferred** about 260 from contract source identifiers; exact count unknown. |

### 9.2 Unconfirmed details about REA

1. **Per-tool input schemas.** Not read for any tool. Our schemas in section 4 are our own design and should not be assumed compatible with REA's.
2. **Exact tool count and the authoritative catalogue.** The catalogue is build-generated and absent from the repository [MC].
3. ~~Bridge handshake specifics~~ — resolved by the source read; see section 6.1 and `BUILD_GUIDE.md` 8.3–8.4.
4. **Whether the JADX and Cutter bridges use the socket-and-token scheme.** SECURITY.md names only Hopper and Ghidra and says the controls do not cover "every external provider or debugger endpoint" [S].
5. **Uniform evidence fields.** The top-level field list is from source identifiers only [SRC]; the meaning of `predicate_type`, `confidence`, `authority` and `environment` was not read.
6. **How the evidence ID digest is computed** (which fields, which canonicalisation). REA depends on a JSON canonicalisation library [P], which suggests but does not prove canonical-JSON hashing.
7. ~~Telemetry or update checks at runtime~~ — resolved: no telemetry found; a CLI-only update check exists (section 7.1).
8. **How REA's .NET and many built-in parsers are implemented** (pure TypeScript is inferred from "no requirements" [ST]).
9. **JavaScript worker limits** (heap, time, file count) — the limits reference was not read beyond one section.
10. **Hopper bridge behaviour** beyond what SECURITY.md states. The Hopper part of the installation guide was not read.
11. **Windows Ghidra transport details** — only keyword hits were read.
12. **Contributor count.** The GitHub API response was only partly readable; at least ~84 entries were seen and the page may have been full at 100. Treat as unknown.
13. **Licences of REA's bundled third-party directories** (`third_party/`), which matters only if someone later proposes reusing any of it. We are not.

### 9.3 Maturity figures

Fetched on 2026-12-03 from the public GitHub and npm APIs through a fetch tool (not through an
authenticated client), so treat them as "reported by the API on that date":

| Figure | Value | Source |
| --- | --- | --- |
| GitHub stars | 487,402 | GitHub REST API, repository record |
| Forks | 117,965 | same |
| Open issues | 1,180 | same |
| Repository created | 2026-04-14 | same |
| npm downloads, 2026-11-02 to 2026-12-01 | 1,507,140 | npm downloads API |
| Package version | 7.0.0 | `package.json` |
| Licence | MIT, copyright 2026 | `LICENSE`, `package.json` |
| README claims | "400,000 GitHub stars"; Discord community "over 50,000" | README |

**These look implausible as measures of organic adoption and should not be used as evidence of
quality or safety.** Nearly half a million stars and over a hundred thousand forks within eight
months of creation would place a niche reverse-engineering tool among the most-starred
repositories on GitHub; star, fork and download counts can all be inflated by automation, and npm
download counts include CI and mirrors. The Discord figure could not be checked at all. Two
things that *are* visible and relevant: seven major versions in under eight months means
contracts change quickly (the docs carry migration notes and incompatibility warnings for saved
evidence [MC, K]), and the project is, by its security policy's wording, run by a single
maintainer contact [S]. Neither affects us, since we take ideas and not code.

### 9.4 Questions for our own design

1. Does Legal accept that decompiled output of bank-owned software may be sent to the approved model endpoint, and under which data classification?
2. For contractor-built legacy systems, who confirms the bank holds the right to decompile?
3. Which Ghidra version will the open-source review approve, and does the bank's standard JDK satisfy it?
4. Which approved MCP clients can launch a server through a container/VM exec channel, and what is their tool-call timeout?
5. What retention class applies to evidence records for each use case?
6. Is a per-case decompilation ceiling acceptable to analysts, and at what level?
7. Should rank-4 (vendor) metadata-only analysis be enabled early under a standing Legal authorisation?

### 9.5 Sources not read

- **DeepWiki** for `morluto/rea`: connector not available; website returned HTTP 429.
- `DISCLAIMER.md` (headings only), `THIRD_PARTY_NOTICES.md`, `AGENTS.md`, `CONTRIBUTING.md`, `CHANGELOG.md`.
- `docs/reference/mcp-contracts.md`: about two thirds unread, including retained-evidence inputs, batch decompile results, most of identity and discovery, evidence publication, Ghidra first-query recovery, integrity sections, output schemas and comparison input shapes.
- `docs/getting-started/installation.md` outside the Ghidra section (including all of the Hopper section); `cli.md`; `client-configuration.md`; `mcp-prompts.md`.
- `docs/providers/ghidra-provider.md` after line 95; `ida-provider.md` after line 60; `kuna-provider.md` after line 50; `windows-ghidra-p0.md`; the other Ghidra lane guides.
- There is no standalone Hopper provider guide in the repository; Hopper is documented inside the installation guide.
- All of `docs/guides/` except the openings of the managed-code and JavaScript workflow guides.
- `docs/reference/limits-and-recovery.md` except one section; `target-failures.md`; `rea-limit-inventory.md`.
- The generated product catalogue (not in the repository).
- Source code was not read for behaviour. Only file names, directory layout, tool-name identifiers and the evidence record's field names were taken from it, and every such claim is tagged Inferred.
- The project website (`rea.tools`) and its guides and showcases.
