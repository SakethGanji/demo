# 02 - src/domain core (Evidence, analysisView, errors, misc) deep dive

Repo: /home/user/morluto/rea (shallow clone, read-only). Labels: VERIFIED = read in source or measured with a command; INFERRED = reasoned from what I read.
Line counts are `wc -l` over `*.ts`; "test" = `*.test.ts`; fixtures are counted as source unless noted.

## 0. Scope numbers (VERIFIED)

- src/domain total: 140,279 lines in top-level `*.ts` alone (76,207 src + 64,072 test, 393 src files), plus sub-dirs. The 361K figure covers everything under src/domain.
- My scope (src/domain minus javascript, managed, apple, android, apkSignature, firmware, desktop, native, windows, linux, pe): **79,439 src lines + 55,967 test lines, 572 files** (sub-dirs only; top-level files are counted separately below).
  - analysisView alone: 49,858 src + 43,244 test = 93,102 (391 files).
  - Top-level domain/*.ts: 76,207 src + 64,072 test.
  - Combined my scope, approx: 155K src + 120K test (VERIFIED arithmetic from the two lines above).
- src/identity.ts: 20 lines (product name/version constants, reads generated package metadata). Trivial.
- src/model: 10 files (GGUF, safetensors, pickle, pytorch readers); a format-reader family, not an identity/model abstraction (VERIFIED by `ls`). Domain also has domain/model (444 lines, 3 files, no tests).
- tests/conformance: 12,631 lines, 55 files. tests/composition: 14,542 lines, 32 files (VERIFIED). Total 27,173.

## 1. Map of src/domain sub-dirs (src lines / test lines / files)

Excluded (other analysts): javascript 132,776 total, desktop 50,252, firmware 51,769, native 36,028, apple 29,370, managed 16,636, android 5,172, apkSignature 4,827, linux 4,421, windows 4,161, pe 2,283.

| Dir | src | test | files | What it is (from reading) |
|---|---|---|---|---|
| analysisView | 49,858 | 43,244 | 391 | Retained-evidence projection layer. See section 3. |
| process | 4,764 | 5,085 | 26 | Process-capture model: scenario, capture schema, comparison across runs, trace spec/evaluation, evidence provider. Zod schemas plus pure comparison logic; no spawning (spawn code lives in src/process, outside domain). |
| formatMetadata | 3,280 | 0 | 17 | Per-format metadata projections (JAR, JVM class, PEF, .NET, SWF, ROMs, PSX, macOS pkg, firmware, GPU, media). Pure shape translators; untested here (tested indirectly). |
| apiContract | 1,820 | 1,034 | 13 | OpenAPI/GraphQL contract parsing into facts (uses the `graphql` npm package for parse/visit/TypeInfo) with a byte "fact allowance" budget (GraphqlDocuments.ts:1, contractFactAllowance.ts). |
| iso9660 | 1,773 | 778 | 6 | ISO 9660 volume descriptor/directory/date parser. |
| java | 1,701 | 635 | 11 | Class-file parser, access flags, modified UTF-8, JAR manifest/class selection, Maven/Gradle metadata. |
| python | 1,412 | 461 | 10 | .pyc/marshal reader, wheel metadata. |
| evtxArchive | 1,085 | 1,274 | 7 | Windows EVTX archive parsing, event XML, query. |
| adb | 1,030 | 154 | 3 | ADB device analysis and transport identity types. |
| il2cpp | 871 | 0 | 4 | Unity IL2CPP metadata parse. |
| cargoManifest | 846 | 892 | 5 | Cargo.toml/lock extraction. |
| compression | 817 | 384 | 5 | Decompressor wrappers with budgets. |
| gpu | 775 | 40 | 4 | GPU code-object/asset formats. |
| rust, go, wasm, flutter, v8, yara, uefi, oci, sqlite, harmony, erlang, jeb, jvm, labview, nuget, deb, vsix, zip, evm, electron, pcap, signals, playwrightTrace, captures, environment, apktool, model | small (83-676 each; ~7,500 combined) | mostly 0-300 | 1-8 each | One-format parsers/projectors: each is a schema + parser + limitation vocabulary. |
| (top-level files) | 76,207 | 64,072 | 393 | Core + a long tail. Breakdown by theme (VERIFIED by wc of named files): error/refusal algebra ~6.5K; browser/web capture & diff ~11K; artifact inspection/inventory/comparison/clustering ~6.6K; reconstruction coverage/ledger/verification ~3.3K; ~20 ROM/binary container parsers (amigaHunk, ndsRom, megaDriveRom, n64Rom, luaBytecode, swf, unityfs, qualcomm MBN, ...) ~9.3K; ELF structure parsers ~1.9K; JSON/canonical/digest/immutability ~4.3K; Evidence family ~5.8K; remainder = schemas, limits, budgets, small utils. |

Notes:
- Top-level `domain/` is not a "pure model" layer in the DDD sense. It is the home of every schema, every parser and every projection, i.e. most of the product's logic that is not process/IPC glue. VERIFIED by file listing (binary container parsers, ELF parsers, ROM parsers, web bundle analyzer all sit there).
- binaryTarget.ts (1,034 lines) is mostly header sniffing and PE CodeView parsing (functions at binaryTarget.ts:145-1017: parsePeRecordStructure, parseCodeViewData, peRvaToFileOffset, machoBinaryArchitecture), not a target type. The types live in binaryTargetTypes.ts (459 lines; 13 architectures at :20-35). It overlaps with the `pe` sub-area.
- Test ratio: top-level 0.84 test/src; analysisView 0.87; many format sub-dirs 0 (il2cpp, rust, go, wasm, uefi, formatMetadata have no `*.test.ts` in domain; they are covered elsewhere or not at all - INFERRED, not checked).

## 2. The Evidence model

Primary file: src/domain/evidence.ts (835 lines); family: evidence*.ts = 5,761 lines incl. tests (src ~3,300).

### 2.1 Definition (VERIFIED, evidence.ts:208-241)

```ts
const evidenceBaseSchema = z.object({
  evidence_id: prefixedDigestSchema("ev"),      // ev_<sha256 of canonical semantic content>
  evidence_format: evidenceFormatSchema,        // literal 2 (evidenceFormat.ts:6)
  subject: subjectSchema,                       // file | directory | non-file | session identity
  provider: providerSchema,                     // {id,name,version|null}
  analysis_profile: analysisProfileSchema.nullable(), // {provider, parameters, digest}
  predicate_type: z.string().min(1),            // default "rea.analysis" (evidence.ts:64)
  operation: z.string().min(1),
  parameters: jsonObjectSchema,
  caller_input_path / caller_input_paths / provider_selection  // optional, OUTSIDE identity
  raw_result: jsonValueSchema.nullable(),
  normalized_result: jsonValueSchema,
  confidence: z.enum(["observed","derived","inferred"]),
  authority: evidenceAuthoritySchema,
  environment: executionEnvironmentSchema.nullable(),
  limitations: z.array(z.string()),
  relationship_coverage: evidenceRelationshipCoverageSchema.nullable(),
  locations: z.array(evidenceLocationSchema),
  evidence_links: z.array(prefixedDigestSchema("ev")),  // provenance DAG edges
}).strict();
```

- Confidence: 3 levels, `observed | derived | inferred` (evidence.ts:233). Rank order inferred<derived<observed is used when resolving unknowns (evidenceBundle.ts:632-635). Default is "observed" (evidence.ts:798).
- Authority: 5 values `shipped-artifact | controlled-replay | historical-reference | external-service | analyst-inference` (evidence.ts:144-150). Default `analyst-inference` for unknown subject else `shipped-artifact` (evidence.ts:799-803). (My first grep of `authority:` literals showed many other values; those are unrelated fields in other schemas.)
- Subject identity (targetIdentity.ts, 280 lines): kinds file (sha256+format+arch+selection), directory (tree digest), url, process (pid+start_time+exe hash), session, unknown(reason) etc. File selection is validated against format (evidence.ts:71-94).
- Location: address, address-range, artifact-path, file-offset, file-offset-range (evidence.ts:125-142).
- Environment: id/platform/architecture/isolation(none|process|container|virtual-machine) (evidence.ts:152-157).
- Limitations: free-text string array. Relationship coverage: complete | partial(limitations, limited_directions) | unknown(reason) (relationshipCoverage.ts:9-60).

### 2.2 Immutability and identity (VERIFIED)

- Identity: `evidence_id = "ev_" + digestCanonicalValue(evidenceSemanticContent(record))` (evidence.ts:497-521). Semantic content = subject identity, provider, profile, predicate, operation, parameters, raw/normalized result, confidence, authority, environment, limitations, coverage, locations, links. Excluded (display metadata): subject name/local_path, caller_input_path(s), provider_selection (evidence.ts:533-541). Canonical form is RFC 8785-style (analysisProfile.ts comment; canonicalDigest.ts 172 lines).
- Authentication on read: `parseEvidence` recomputes the id and rejects mismatch (evidence.ts:282-300, 523-531). Format revision gate rejects older bundles ("Recreate observations", evidenceFormat.ts:9-12). There is no backward compatibility: format 2 only.
- Immutability: `immutableEvidence` deep-freezes via `freezeJsonSnapshot` and registers in a module-level `WeakMap` (`immutableEvidenceSnapshots`, evidence.ts:311, 696-700); immutableJson.ts (301 lines) keeps a WeakSet of sealed JSON trees and `isImmutableJsonSnapshot` is a runtime type guard. The WeakMap is an identity-cache trick: sealed objects skip reparse. Re-binding display metadata makes a new sealed copy (rememberReboundEvidence, evidence.ts:684-691).
- Cooperative (yielding) hashing for huge results: `createImmutableEvidenceSteps` is a generator (evidence.ts:730-764) with a parallel `canonicalJsonDigestSteps.ts`, `zodCollectionSteps.ts`, `jsonValueValidationSteps` - an event-loop-fairness feature, not a provenance one.
- Tamper evidence: content-addressed ids only. There is NO signature, no signing key, no timestamp field, no hash chain across records; links are by id into a DAG (`evidence_links`). VERIFIED by schema above (no signature/time fields).

### 2.3 Creation and consumption (VERIFIED counts)

- Creation: `createEvidence(target, provider, observation, options)` (evidence.ts:707). Callers: 88 non-test files, 97 call sites. 277 non-test files import from evidence.js; 252 non-test files mention `evidence_id`; 21 use parseEvidence/immutableEvidence.
- Predicates in use (grep `predicateType:`): `rea.analysis` dominates; others include rea.analysis-view, rea.android-application-graph, rea.apple-application-graph, rea.api-contract-inventory, rea.artifact-comparison, rea.process-capture, rea.desktop-application-capture (counts in head of grep output; list truncated, so INFERRED ~10-20 predicate types).
- Explicit `confidence:` literals in src (incl. tests): observed 163, derived 108, inferred 17.
- Bundles: evidenceBundle.ts (718 lines): `{evidence_format, artifacts, providers, environments, scenarios, captures, unknowns, records}`, sorted canonically, duplicate-id rejection, unknown-graph validation (evidenceBundle.ts:64-190). Plus `evidenceRecordSummary.ts` (699), `evidenceCompletionLedger.ts` (141), `evidenceInputContract.ts` (296: how tool inputs reference evidence), `evidenceReference.ts`, `evidenceSubject.ts`.
- Residual Unknowns (residualUnknown.ts, 393 lines): versioned questions with stable ids `unk_<digest>`, revisions, required confidence/authority/environment, resolution by supporting Evidence. They are the "what we don't know" half of the model.
- The application layer holds the live store: application/investigation/EvidenceLedger.ts (887) + InvestigationRetention.ts (125) + others, 4,799 lines in application/investigation.

### 2.4 Judgement: minimal version vs what REA adds (INFERRED)

Minimal version that preserves the guarantees (content-addressed, authenticated, provenance-linked, honest about uncertainty):
`{id, format, subject{sha256,kind}, provider{id,name,version}, operation, parameters, result, confidence(3), authority(5), limitations[], locations[], links[]}` + canonical JSON (JCS) hashing + id recheck on load + a format version. That is about 400-600 lines in a language with a good JSON/hash library, plus tests. Essential for a bank audit trail.

What REA adds on top, all real and tested but not core to the guarantee:
1. Dual `raw_result` / `normalized_result` plus owned/detached/immutable zod schema variants (3 schema copies, evidence.ts:268-280, 319-321).
2. Weak-map identity caching and freeze machinery (immutableJson.ts, 301 lines) to avoid reparse cost. Performance, not semantics.
3. Cooperative generator hashing (`*Steps.ts`) so a multi-MB result does not block the Node event loop. Node-specific; in Rust/Go this disappears.
4. Display-metadata vs semantic-identity split (path rebinding, caller_input_path, provider_selection provenance with candidate lists, evidence.ts:159-206, 543-682). Valuable for same-file-moved cases, adds ~300 lines.
5. analysis_profile commitments (digest of provider+params, analysisProfile.ts) and relationship_coverage - domain-specific completeness claims for call graphs.
6. Seven kinds of subject identity (file/directory/url/process/session/unknown/...), selection-vs-format checks.
7. Bundle/unknown graph/completion ledger/record summary - the investigation-state product (~2.5K src).
Verdict: model is genuinely richer than a minimal provenance record and the extras mostly protect real invariants (id stability across path moves, huge results, cross-version refusal). Roughly 70% of evidence.ts line count is Node/zod/performance plumbing.

## 3. analysisView (VERIFIED + INFERRED)

What it is (VERIFIED): a read-only projection service over an already-recorded parent Evidence. Tool `inspect_analysis_view` (server/createServer.ts:177; cli/analysisViewCommands.ts; application/analysisView/AnalysisViewService.ts, 440 lines) takes a parent `evidence_id` and a `view` request (`{kind: ...}`) and returns a bounded, paged, digest-stamped page of that record's content (`viewResultBaseFields` = parent_evidence_id, parent_digest, view_digest, artifact, coverage, limitations, unknowns, analysisViewBase.ts:19-27). Purpose: agents have token budgets; big Evidence is never returned whole, the view API pages it with explicit coverage (`next_offset`) and re-stamps limitations.

Structure: `retainedViewProjectors` in analysisView.ts is a table of **~95 parent operations -> projector function** (analysisView.ts:~220-310: inspect_macho, inspect_pe_imports, analyze_function, inspect_android_package, compare_artifacts, inspect_sqlite_database, ...). Generic kinds on top: cyclonedx, recorded-array, evidence-json, javascript-routes, web-bundle, api-surface, environment-manifest, environment-coverage, environment-state (analysisView.ts:~330-369).

Why 93K lines (VERIFIED by measurement):
- 118 non-test `*View*.ts` projectors + `summarySchemas/` (76 files, 1,551 lines) + per-view `*PageBudget.test.ts` for byte budgets. Each retained operation needs: a zod result schema, a row projector, a page-budget calculator, and a test. Pure per-operation boilerplate, ~1:1 with the number of tools.
- **environmentState*/EnvironmentState*/environmentManifest*/webNetwork* = 93 `environmentState*` files, 37,724 lines (src+test) incl. EnvironmentStateWriteSimulation.ts (1,184), environmentStateWriteCreate (978), WriteEffects (832), WriteExplain (844). Reading EnvironmentStateWriteSimulation.ts:1-40 and environmentStateView.ts:1-60: this replays recorded HTTP/PostgREST traffic (filter syntax `eq.`/`in.(...)`, list queries, create/update/delete write semantics, clock formats, generated ids, ordering) to reconstruct and simulate a backend's entity state (the repo even depends on `@supabase/supabase-js` in tests). This single feature is ~40% of analysisView (src ~15.8K of 49.9K) and is one product capability ("environment-state / manifest / coverage" for rebuilding a web backend), not a view framework.
- The rest (~34K src) is the ~95 projectors, ~350 lines each.

Usage (VERIFIED): imported by 17+ server/cli/application files; `AnalysisViewService` is the only runtime entry. Everything in analysisView is called through `projectAnalysisView`/`prepareAnalysisViewProjection` (analysisView.ts) via the service. Domain imports from other domain sub-areas (native, apple, android, javascript, firmware) for their result schemas - this is the coupling that makes it large.

Can it be replaced? (INFERRED) Yes for a general mechanism: one generic pager (path/JSONPointer + byte budget + coverage envelope + digest) driven by a per-operation declarative descriptor (which array to page, which summary fields, row sort key) would replace most of the ~95 hand-written projectors; estimate 5-8K lines instead of ~34K for that part. The existing `evidence-json` and `recorded-array` kinds are already that generic pager (evidenceJsonView.ts, recordedArrayView.ts). Caveat: hand-written projectors currently enforce per-tool schema contracts and limitation text that agent-facing tests assert (tests/conformance/contracts), so parity needs a snapshot test per operation. The environment-state feature is a separate product; either port as-is (high difficulty) or declare it out of scope and obtain explicit sign-off - it is not required for the core analysis/evidence workflow.

## 4. Session / lifecycle / ownership invariants (VERIFIED where stated)

- Important location fact: **domain has no session implementation.** domain/investigationLifecycle.ts (38 lines) is only receipt/statistics schemas (`persistence: z.literal("memory")`, investigationLifecycle.ts:17-23). Sessions live in src/application/binary/BinarySession.ts (2,008 lines) + 8 helper files (~2,300 more) and src/application/investigation/* (4,799 lines).
- docs/development/tool-design.md#own-the-lifecycle (line 566+) claims, and code agrees where checked:
  - `close_binary` drains earlier admitted work then releases engine: BinarySession.ts:891-900 `close()` awaits `#drainCalls(admittedThrough)` then `#closeActive`. VERIFIED.
  - `reset_investigation` drains, then clears; target-free close keeps investigation: BinarySession.ts:947-964 awaits drain, honors cancellation; InvestigationRetention.ts exists. VERIFIED to exist; full semantics not read.
  - Memory allowance = one quarter of available V8 heap: InvestigationRetention.ts:32 `Math.floor(getHeapStatistics().total_available_size / 4)`. VERIFIED. Retention is memory only, no persistence, no silent eviction (docs; refusal on overflow - INFERRED from docs + file name, admission code in EvidenceLedger.ts not fully read).
  - Failed cleanup keeps owner for retry: BinarySession.ts:321-358 retry paths, `#offerCleanupRetry` :924, tests binarySession cleanup retry (tests/composition/analysis-sessions/binarySessionCleanupRetry.test.ts). VERIFIED to exist.
- Cancellation / cleanup algebra in domain: analysisErrorCancellation.ts, analysisErrorCleanup.ts (215), analysisCleanupRelease.ts, setupCancellation.ts, providerCleanupError.ts, internalInvariant.ts. Errors carry a cleanup observation and `AnalysisCleanupRetry` (analysisErrorBase.ts:57-85) so a failed-cleanup error can be re-offered. VERIFIED.
- AGENTS.md line 25-29: ownership proof separate from validity/readiness; unknown identity must stay "unknown" not "absent". Domain mirrors it in `unknownTarget(reason)` and `relationship_coverage.unknown`. VERIFIED.

## 5. Dependencies

- Domain -> outward (VERIFIED by script resolving every relative import in non-test domain files): the ONLY imports leaving src/domain are `src/kernel/*` (18 small helpers: isRecord 45 uses, sha256Hex 36, byteToHex 18, hasUnpairedSurrogate, partitionPoint, ...). **No imports of application, server, cli, providers, ports, browser, process, etc. from non-test domain code. Layering is clean.**
- Test files in domain import `tests/fixtures` (297), `tests/support` (24) and, as the only upward leak, `src/contracts/*` (about 20 imports: artifactComparisonExample, javascript, managed, investigationExamples, enhancedToolContracts, ...). Tests only.
- Third-party in non-test domain: zod 568 files, @babel/types 97, node:path/crypto/zlib/buffer, @xmldom/xmldom 9, graphql 5, plist 2, diff 2, @jridgewell/trace-mapping 2, @babel/parser 2, yaml, semver, saxes, parse5, lossless-json 1 each. node:fs appears in only 4 non-test files (desktop/appBuild.ts and 3 javascript/*). So "domain" is not I/O-free in strict terms, but nearly.
- Inbound (VERIFIED): 2,697 non-domain files import domain (incl tests). Non-test by top dir: application 451, artifacts 157, native 133, browser 124, contracts 123, ports 84, cli 78, ghidra 72, process 63, server 45, config 42, desktop 30, kuna 29, resources 28, dotnet 27, composition 25, hopper 24, providers 20, ... So `result.ts` (7 lines, `Result<T,E>`) has 201 intra-domain importers, `jsonValue` 213, `evidence` 93 inside domain alone.
- Violations of "domain depends on nothing outward": none in src; domain/analysisView imports domain/native, domain/apple (e.g. analysisView/machoView.ts:12, analysisViewResult.ts:16) - sideways coupling between domain sub-areas, noted but within the layer. Cross-area cycles not checked (UNVERIFIED).

### Error algebra (VERIFIED)
- `Result<T,E> = {ok:true,value}|{ok:false,error}` + `ok`/`err` (result.ts, 7 lines) - trivial, universally used.
- AnalysisError class hierarchy with a `_tag` closed set of **21 tags** (analysisErrorBase.ts:7-29: ProtocolError, InputError, AccessDenied, ArtifactChanged, OutputError, CapabilityUnavailable, TargetFailure, Cancelled, Timeout, ResourceConstraint, ProviderSelection, ProviderAdapter, BrowserObservation, ArtifactOperation, ProcessCapture, EvidenceIntegrity, EvidenceFile, UnknownRegistry, Configuration, NoBinaryOpen, BinaryTarget). Each carries remediation/userMessage, selector recovery, cleanup retry, captured output. Error family src ~6.5K lines (core 726, presentation 835, projection 929, classification 635, inputIssueProjection 851, ...), i.e. presentation/projection to agent-facing JSON dominate over the algebra itself. Minimal rebuild of the algebra: ~600 lines; the remaining ~6K is message wording/remediation tables that tests assert (INFERRED from AGENTS.md "assert wording when it is part of the contract").

### Other sub-areas I read
- functionComparison*.ts (~2,400 lines incl normalizedViews/dimensions/textParsing): compares two `FunctionSnapshot`s (decompiled function evidence) across dimensions, produces a comparison Evidence with links to both (functionComparison.ts:26-50). Pure, deterministic, testable.
- artifactComparison.ts (1,017), bundleComparison, artifactFamilyClustering (412+144+147), webCaptureDiff (1,516), pngVisualDiff (598), browserScenarioDiff: diff engines. Pure.
- reconstruction*.ts (3.3K): obligation ledger and coverage verification for "reconstruction" claims (source rebuilt from binary). Niche but a bank-relevant completeness checker.
- releaseExposure.ts (979): scans for secrets/credentials/Go paths leaking into artifacts (releaseExposureCredentialMarkers.ts).

## 6. Rebuild difficulty (INFERRED from the code read)

| Area | Difficulty | Essential for parity? |
|---|---|---|
| Result, JSON value/canonical digest, id | Low | Essential |
| Evidence core + bundle + unknowns | Medium (many invariants, ~3.3K src) | Essential (the product's spine) |
| Immutability/WeakMap/cooperative hashing | Low in Rust/Go (ownership/ordinary hashing), medium in TS | Performance only; reimplement idiomatically |
| Error algebra + presentation | Medium (volume of wording/remediation and test-pinned strings) | Essential for agent-facing parity |
| targetIdentity/analysisProfile/relationshipCoverage | Low | Essential |
| Container/ELF/PE/Mach-O header sniffing (binaryTarget, binaryContainer 886, elf*) | Medium-high (many edge cases, ~7K lines) | Essential |
| Format parsers (ROMs, ISO9660, EVTX, java, python, compression, ~20 ROM/console formats ~9.3K + sub-dirs ~12K) | Medium each, large in aggregate; independent and parallelizable. Libraries exist (e.g. in Rust: goblin, zip, flate2, graphql-parser) | Mixed: java/python/zip/iso/evtx/sqlite plausible bank scope; Amiga/NDS/N64/GBA/MegaDrive/Switch/PSX/NES ROM parsers are speculative for a bank (INFERRED) |
| analysisView generic pager | Medium | Essential in concept |
| analysisView ~95 projectors | High by volume (mechanical) | Parity needs them; collapse to descriptor-driven |
| environmentState* (37.7K lines) | High (intricate semantics, many edge-case tests) | Speculative for a bank unless web-backend replay is a requirement |
| apiContract (GraphQL/OpenAPI facts) | Low-medium (library does parsing) | Likely useful |
| process capture/comparison | Medium | Useful (behavioral diff) |
| web/browser capture, diffs, pngVisualDiff | Medium-high | Depends on browser analysis scope |
| session lifecycle (application/, not domain) | High (2K-line session class, drain/cancel/retry races) | Essential |

Rough size of an idiomatic rebuild of my scope: core (evidence/errors/identity/json/budgets) 6-9K lines; header/container parsers 6-8K; analysisView re-architected 8-12K plus generic tests; optional format parsers 15-25K; environmentState 15-25K if kept. Compared to ~155K src now (my scope). These are estimates (INFERRED), not measured.

## 7. UNVERIFIED / could not determine

- Whether all ~95 view projectors are exercised by real tools (they are registered; usage by an agent not measured).
- Full list/count of predicate_type values (grep output truncated at 10 lines).
- Whether domain test files without `*.test.ts` siblings (il2cpp, rust, go, wasm, uefi, formatMetadata) are covered elsewhere (e.g. under src/application or tests/).
- Memory-allowance admission and "no silent eviction" in EvidenceLedger.ts (only InvestigationRetention.ts:32 and docs verified).
- Cross-sub-area import cycles inside domain (analysisView <-> native/apple).
- tests/conformance depend on real tools (Ghidra, IDA, compiled fixtures via `npm run verify:fixtures`, macOS-only ObjC/Swift); I read README.md only and did not run any of it. tests/composition (14.5K) are in-process with fakes (file names only; not read in depth).
- Whether any consumer relies on `raw_result` being non-null for "observed" records (no schema rule enforces it - evidence.ts:231 allows null).
- Did not run build or tests (read-only task).
