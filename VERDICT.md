> **Update 2026-12-29:** the current status and recommendation are in `docs/FINAL-VERDICT.md` (draft, pending owner review), supported by `docs/EVIDENCE-SUMMARY.md`. The text below is the 2026-12-21 verdict and is kept for history.

> **Update 2026-12-21:** the six feasibility spikes (`validation/20`–`25`) changed the recommendation to **Lite-first**; see `PLAN-LITE.md`. The "run both side by side" verdict below is superseded pending Gate 0 in that plan.

# Verdict: does doing it our way keep REA's power?

Date: 2026-12-21. Rules applied: `validation/DECISION-CRITERIA.md` (written before the
head-to-head results existed). Evidence: `validation/*.md`, `deep-dive/*.md`.

## The decision, in one paragraph

**Do not replace REA, and do not run REA alone. Run both, side by side.** A small tool we
fully own and understand (Lite, ~2,300 lines today) handles the day-to-day questions;
REA, vendored and pinned, stays as the robust backstop and platform for everything Lite
cannot do. Replacing REA with a simplified version **would lose power** in specific,
measured places (listed below). Using REA alone **loses on cost and on questions it answers
poorly** (also measured). Hybrid keeps most of the power of both.

## What was tested

Four areas, each answered by an independent evaluator who wrote answers BEFORE seeing the
ground truth, on held-out targets neither tool's builder had seen (138 questions, 12 hostile
inputs). Each question was answered once with REA only and once with Lite only
(max 6 tool calls each).

| Area | Questions | REA | Lite | Verdict |
|---|---|---|---|---|
| Native (ELF, Ghidra) | 44 | 44 correct | 44 correct | **HYBRID** |
| .NET | 31 | 28 correct / 3 partly / 0 wrong | 27 / 3 / 1 | **HYBRID** |
| Java and Java EE | 34 | 30 / 4 / 0 | 29 / 3 / 2 | **HYBRID** |
| Web / JS | 13 | 1.5 of 13 | 5.0 of 13 | **HYBRID** (both weak) |
| Robustness and safety | 12 inputs, 15 questions | more exact and honest, cleaner cleanup | better on damaged ELFs, caches | **Lite does not match REA yet** |

Cost (same questions):

| Area | REA | Lite |
|---|---|---|
| Native | ~484 KB, ~240 s, ~11 KB per correct answer | ~88 KB, ~97 s, ~2 KB per correct answer |
| .NET | ~471 KB, 53 s, ~16.8 KB per correct answer | ~74 KB, 21 s, ~2.8 KB per correct answer |
| Java | ~114 KB, ~46 s, 20 calls | ~64 KB, ~12 s, 23 calls |
| Web | ~4.9 MB, ~195 s (one trace call returned 4.47 MB) | ~90 KB, ~30 s |

In native and managed code the correct answers come from the same engines (Ghidra's
decompiler text was byte-identical in both tools; ilspycmd and Vineflower for managed).
**The engines are the power. The two tools differ in cost, caching, honesty about limits,
and edge cases.**

## What a simplified-only approach would LOSE (measured)

These are real power losses if we replace REA with Lite as built:

- **Java EE descriptors.** Lite cannot read `web.xml`, `ejb-jar.xml` or `application.xml`
  (servlet mappings, context root, EJB types, security constraints, datasource refs).
  REA gets them.
- **Config and metadata.** Lite has no `.config` reader; assembly version and reference
  list were only partly answered.
- **Decompile at an arbitrary address / where Ghidra made no function.** Lite returned
  `not_in_function` for 4 of 6 C++ virtual-method stubs; REA can decompile at any address.
- **C++ qualified names.** Lite resolves an ambiguous name silently.
- **HAR and capture decoding, Electron graph, browser capture, OpenAPI, IDA and Hopper
  providers, write operations (annotate, define types), batch decompile, function matching.**
- **Robustness on malformed input.** Lite reports a truncated .NET dll as healthy with
  `partial=false`, shows raw stack tails as errors, has no string recovery for damaged
  dlls or jars, and sets `partial=false` next to its own "unparsable class" limitation.
- **Process cleanup.** SIGTERM to Lite's daemon mid-import orphans a 1.5 GB child. Killing
  the Lite CLI does not cancel the work. REA's SIGTERM cleans up in under 5 s with no residue.
- **Overfitting.** On held-out web targets Lite missed `fetch()` calls and wrapper-call paths,
  missed a signing secret on builds without source maps, and found 1 of 6 rules.

## What REA-only would LOSE (measured)

- **Cost.** 5 to 6 times more output per correct answer; 4.5 MB trace dumps; 40 MB evidence
  files; the CLI re-imports every binary on every call (12 to 118 s).
- **"What changed".** `compare_managed_members` says where, not what (missed constant,
  version and spread changes that Lite's diff listed). No Java member diff, no Java
  string-constant table.
- **Web analysis.** Found about 2 of 10 endpoints; the release-exposure audit silently skips
  files over 256 KiB; the semantic trace returned nothing and dumped 4.47 MB.
- **Native.** In stripped -O2, `main` is missing from the function list; cross-build function
  matching found 2 functions.
- **Robustness defects of its own.** Refuses ELFs with a damaged section table that Ghidra can
  analyze; fails a whole jar on one corrupt class; SIGKILL leaves a 1.1 GB Ghidra JVM running.
- **Missing formats.** No reader for MSI, CAB, OLE, NSIS, InstallShield, RPM or 7z.

## The plan this supports

1. **Vendor REA, pinned, as the platform and backstop.** Do not rewrite it. Strip the
   problem dependencies at vendoring (`openpgp`, `frida` if not needed, the statically linked
   GCC/MinGW runtime, empty submodules). Run it in its small `hot-cold` catalog profile
   (5 tools, 9 KB, instead of 517 KB). Of the 293 tools, 148 are not drop candidates (136 keep or improve, 12 replace with a wrapper); the other
   145 (mobile, desktop capture, firmware, console ROMs and so on) are disabled, not
   maintained. Delete them only where cheap: the Android prune took ~45 minutes, 366 files
   deleted and 95 edited, with 25 boundary-test expectations still stale; desktop capture is
   estimated at 1.5 to 2 times that. Disabling is cheaper than deleting.
2. **Own and fully understand Lite.** It is ~2,300 lines (native/managed Python ~1,560 plus
   web Node ~790). That is the part the team can read end to end in days, and it is the
   daily driver.
3. **Fix Lite's measured defects before relying on it** (list in section below), then
   re-measure on a FRESH held-out set; the current one is burned for Lite.
4. **Extend through providers.** Adding a wrapper tool to REA's core is cheap (~10 minutes,
   ~360 lines including tests, ~58 provider-specific lines). Use it for `capa`, `FLOSS`,
   `diec`, `ghidriff`, installer-format readers, and wave-1 categories REA lacks.
5. **Scope of "understanding all the code":** Lite (full), REA's platform (evidence, session,
   budgeting, supervision, adapters; ~60 to 100K lines), the wave-1 modules we keep
   (native, managed, artifact formats we need), and a documented "present but disabled"
   list for the rest.

## Lite fixes needed before it is trusted (from the evaluators)

Native and managed: decompile at any address; namespace-qualified C++ names with an
ambiguity error; fix the default cache path (`~/.cache/rea-lite` fails with
`ghidra_import_failed`); `identify` must report EAR/WAR properly and must not call a
truncated or corrupt dll healthy; a real config/descriptor reader (`web.xml`,
`ejb-jar.xml`, `application.xml`, `.config`); assembly version and references; string
recovery for damaged dlls and jars; honest `partial` flags; fix `net_strings` on
obfuscated assemblies; cancel work on SIGTERM and never orphan an import child; flag
mangled (ProGuard/Obfuscar) names; flag no-op changes.
Web: `fetch`/XHR and wrapper-call detection, value-pattern secret detection (not name-based),
identifier folding in rules, object tables, HAR listing, honest `partial`.

## Whole-plan gate (from DECISION-CRITERIA)

| Gate | Result |
|---|---|
| 1. Native and managed come out REPLACE or HYBRID without losing power | **Met as HYBRID**, not REPLACE |
| 2. Adding a provider to the vendored core is feasible | **Met**: LIGHT for CLI wrappers, MEDIUM with a custom schema |
| 3. Cutting an out-of-scope area builds cleanly at reasonable cost | **Met with caveats**: MODERATE; stale tests and ~124 leftover mentions; disable instead of delete |
| 4. Wave-1 categories REA lacks have a viable, licensable tool | **Partly met.** Met: set-based SQL, T-SQL, shell, Perl, PowerShell, VBA/Access, copybook-style layouts, SWIFT, FIX. Met only with custom work: MQ, TIBCO/Mule, SSIS, schedulers, SSRS. **Not met by open source:** Oracle/DB2/Sybase procedural logic, Informatica/DataStage, IBM ACE, Crystal, VBScript, Windows batch. These need the bank's inventory first. |
| 5. Red team finds no blocker | **No outright blocker; one conditional blocker**: native validation ran on a self-built unsigned Ghidra; the bank needs a hash-verified release or its own build, then a re-run. Serious open items: sandbox and egress design, prompt-injection controls, legal intake for vendor EULAs, model risk management, ops burden of air-gapped installs. |

## What this evidence does NOT show

- Everything is small, synthetic code; one operator model wrote, ran and graded it, in one run.
- **PE (Windows) binaries were never tested.** No `mingw-w64` here; REA calls its Windows
  Ghidra support experimental. Most bank legacy is Windows, so this is the biggest gap.
- REA was run through its CLI; its MCP session mode (which avoids the repeated re-import) was
  not measured. Some of Lite's native speed advantage may shrink there.
- No .NET Framework 4.x, no real deployed EAR, obfuscation only on one variant each, no
  control-flow obfuscation, no large real-world assemblies.
- Unique REA tools nobody ran: `analyze_function`, `compare_functions`, `trace_native_values`,
  the process-capture family, BAML and protobuf recovery, `import_managed_reconstruction`.
- Web: one synthetic app; Lite's results are overfitted to its seen samples.
- The held-out set is now burned for Lite; a fresh set is needed to re-measure.
- Reports are model-written; the claim audit confirmed or corrected 15 claims, not all.

## Next steps

1. Re-establish Ghidra from a hash-verified official release (or the bank's pipeline build)
   and re-run the native evaluation on it.
2. Build PE samples (needs a Windows toolchain or a Windows VM) and test both toolsets.
3. Fix Lite's defects above; write a second held-out set (new programs, include PE,
   .NET Framework 4.x if possible, a real-looking EAR) and re-measure Lite and REA.
4. Measure REA in MCP session mode.
5. Design the sandbox and egress lockdown and the prompt-injection controls before any real
   bank code touches either tool.
6. Provide the legacy inventory and 3 to 5 approved pilot apps; the first wave-1 wrappers
   after that are `capa`, `FLOSS`, `diec`, `ghidriff`, installer-format readers, and
   the descriptor/config extractors for Java EE and .NET.
7. Legal review of the third-party licenses and vendor EULAs.
