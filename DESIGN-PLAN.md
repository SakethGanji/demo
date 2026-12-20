# Legacy analysis toolkit: redesign plan (draft)

Working name: TBD. Goal: a small, owned toolkit that lets an AI agent analyze legacy
binaries and produce evidence-backed specs and characterization tests. Simple to
maintain, strong enough to be useful.

Inspired by REA (MIT, morluto/rea). We borrow its ideas, not its 3.7M lines.

## 1. Principles (the parts of REA worth keeping)

1. **Wrap, don't reimplement.** Ghidra, ILSpy, jadx/CFR and friends do the analysis. We
   run them, normalize their output and attach evidence. Never write our own decompiler.
2. **Every answer carries evidence.** Each finding records: tool and version, input file
   SHA-256, exact command, raw output location, and a kind:
   `observation` (tool output), `derivation` (computed from observations),
   `inference` (judgment), `unknown` (could not determine).
3. **Agent-first, token-frugal results.** Small summaries by default, paging for detail,
   full output kept on disk and referenced by id.
4. **Read-only and local.** Never modify the target. No network calls from the toolkit.
5. **Fail closed, say what is missing.** If a backend tool is not installed, return a
   plain explanation the agent can relay, not a stack trace.
6. **Small surface.** Few tools, each composable. Adding one requires removing or
   justifying another.

## 2. What we drop

Android/Apple/firmware/UEFI/container analysis, 25 languages of README, desktop-app
capture, installers for many agent hosts, and the multi-layer contract and schema
machinery. Add back only when a real need appears.

## 3. Architecture (five parts)

```
agent (MCP client)         human (CLI)
        \                    /
         +---- Tool layer ---+      ~12 tools, schemas, paging, budgets
                  |
            Case / session          one folder per analysis, holds inputs + evidence
                  |
   +--------------+---------------+
   |              |               |
Evidence store   Provider runner   Cache
(append-only,    (supervised       (key = file hash + tool version
 hash-chained)    subprocesses,     + arguments)
                  timeouts, limits)
                  |
   Providers: native (Ghidra headless), .NET (ilspycmd), Java (CFR or jadx),
              JS/web (unpack + beautify + source maps), basics (file, hash, strings)
```

- **Case**: a directory per investigation. Inputs copied in read-only, evidence and cache
  alongside. Easy to archive for audit.
- **Provider interface** (the main extensibility point, keep to about five methods):
  `detect(file)`, `inventory(file)`, `list(file, kind)`, `inspect(file, symbol)`,
  `search(file, query)`. A new provider should fit in roughly 300 lines.
- **Evidence store**: JSONL or SQLite, append-only, each record hash-chained to the
  previous one so tampering is detectable.
- **Cache**: avoids rerunning slow decompiles. Key includes tool version, so upgrades
  invalidate it.
- **Language**: pick the one the team already maintains. Default recommendation is Python
  (official MCP SDK, easy subprocess work, Pydantic schemas). TypeScript is equally fine.

## 4. Tool surface (target: about 12)

| Tool | Purpose |
|---|---|
| `open_case` / `list_cases` | create or resume an investigation |
| `identify` | what is this file: format, language/runtime, packer hints |
| `inventory` | modules, types, functions, imports, resources (summary + paging) |
| `search` | names, strings, constants across a case |
| `decompile` | one symbol, or bulk-export a module to disk and return an index |
| `xrefs` / `call_graph` | who calls whom, bounded depth |
| `strings` | strings with context |
| `data_model` | recovered structs, schemas, message formats |
| `note_claim` | agent records an inference, linked to the evidence behind it |
| `compare` | diff legacy vs rewritten (symbols, behavior traces) |
| `import_trace` | bring in runtime observations (NOCA recordings, Frida logs, captured traffic) as evidence |
| `export_spec` | produce a spec and characterization-test skeletons from claims plus evidence |

Progressive disclosure: the agent first sees only `identify` and `inventory`; other tools
appear based on what the file turned out to be.

## 5. Where the power comes from (without bulk)

1. **Bulk export plus index.** Decompile a whole assembly once to disk; the agent
   searches the index instead of calling a tool per function.
2. **Static and runtime evidence together.** `import_trace` treats NOCA or Frida or
   traffic recordings as another evidence kind. A claim backed by both static and runtime
   evidence is flagged as high confidence; one backed by neither is flagged unknown.
3. **Claims ledger.** The agent's conclusions are first-class objects linked to
   evidence, so reviewers can audit "why do we believe this rule exists".
4. **`export_spec`.** Turns the ledger into test skeletons. This is the bridge from
   analysis to the rewrite.
5. **`compare`.** Re-run the same checks against the new system to prove equivalence.

## 6. Bank controls (built in from day one)

- Runs offline in an isolated VM. Test data only, no production credentials.
- Targets are copied in read-only; the toolkit never executes them (runtime observation
  happens elsewhere, in a separate sandbox, and is imported).
- Append-only hash-chained audit log: who, when, which file hash, which tool version.
- Pinned, internally mirrored versions of every backend tool; license review recorded
  per tool (Ghidra is Apache-2.0; check each wrapped tool).
- Model access limited to an approved or self-hosted endpoint.
- Redaction hook for output that may contain customer data.

## 7. Size budget and guardrails

- Target: **about 10k to 15k lines including tests**, versus REA's 3.7M. Estimate, to be
  validated by the first provider.
- Tests follow the same rule: one fixture app per provider, plus contract tests for the
  evidence store and tool schemas. No test suite larger than the code.
- Hard rules: no prose-heavy abstractions; new provider under about 300 lines; no
  feature for a platform without a named app that needs it.

## 8. Phases

| Phase | Output | Exit test |
|---|---|---|
| 0 (about 1 week) | skeleton: case, evidence store, MCP server, `identify`, `inventory`, plus **one** provider (the stack your PoC app uses) | agent can answer 5 questions about the PoC app with evidence attached |
| 1 | second and third providers, bulk export, search, cache | same questions on a second app type |
| 2 | claims ledger, `export_spec`, characterization-test skeletons | generated tests run against the legacy app |
| 3 | `import_trace`, `compare` | catches planted differences in a rewritten build |
| 4 | hardening: audit log verification, redaction, packaging, docs | security review sign-off |

Stop after any phase if the value is not there. Phase 0 and 1 alone are a usable PoC.

## 9. What we borrow from REA (MIT, keep notices)

Read, don't copy wholesale: evidence kinds and provenance model, progressive tool
catalog, result paging and token budgets, "recovery" messages that tell the agent what to
ask the person, provider lifecycle and timeout handling. Anything copied keeps REA's MIT
notice; do not copy from its `third_party/` or bundled components without license review.

## 10. Open decisions

1. Implementation language (match the team).
2. Which legacy stacks first (decides providers): native Windows, .NET, Java, JS/web, COBOL/mainframe?
3. Model hosting: approved external endpoint or self-hosted.
4. Is NOCA in scope for the PoC, or only REA-style static analysis first?
5. Who owns the toolkit long term (a small team of 1 to 2 is realistic at this size).

## 11. Risks

- Wrapped tools change output formats: pin versions, add snapshot tests per provider.
- Static analysis of obfuscated or packed code is weak: surface this as `unknown`, do not guess.
- Scope creep back toward REA's breadth: enforce section 7 rules.
- Mainframe and COBOL are not covered by binary-analysis wrappers: would need a different provider, possibly source-based.
