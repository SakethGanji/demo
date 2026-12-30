# C. Industry evidence and research for AI-driven code migration

Scope: how real migration systems work at scale, what was measured versus claimed, and what that implies for an end-to-end legacy conversion product (source code usually available, decompilation otherwise; output is a converted app plus proof of equivalence).

Method and honesty notes: this was done with standard web search plus a few page fetches. Most figures below come from search-result summaries, not from reading full papers. Items marked **[UNVERIFIED]** could not be confirmed against a primary source. Items marked **[VENDOR]** are self-reported by the seller and not independently audited. Anything not listed was not found, e.g. nothing was found for JPMorgan, Goldman, Lloyds, and CBA's link to COBOL/Thoughtworks/AWS Transform (the CBA migration found was SAP R/3 to S/4HANA on AWS, which is not an AI-conversion case).

---

## 1. Google

**Sources**
- "How is Google using AI for internal code migrations?" arXiv 2501.06972, Jan 2025. https://arxiv.org/abs/2501.06972 (also https://research.google/blog/accelerating-code-migrations-with-ai/)
- "Migrating Code At Scale With LLMs At Google" arXiv 2504.09691, Apr 2025. https://arxiv.org/abs/2504.09691

**Pipeline (read from the paper):** (a) discovery: expert-seeded search, Kythe cross-reference graph out to ~3 hops, then regex/AST/value filters to remove false positives; (b) transformation: a fine-tuned Gemini generates edits per file group, with related files (tests, interfaces) auto-added and Kythe used to cluster interdependent files; (c) validation: build plus unit tests; failures go to an ML repair step; multiple prompt variants run in parallel and candidates are scored; (d) human review, split into changelists per code owner, gradual rollout.

**Measured**
- int32 to int64 (Ads): about 80% of code modifications in landed CLs were AI-authored. Engineer-estimated 50% total time reduction.
- JUnit3 to JUnit4: 5,359 files, over 149k lines in three months; about 87% of AI-generated code committed unchanged. Review speed was the bottleneck.
- Joda time to java.time: tech leads estimated ~89% time savings on small clusters; migration ongoing.
- 39 migrations, 3 developers, 12 months: 595 changes, 93,574 edits submitted, about 74.45% of changes and 69.46% of edits LLM-generated. Developers estimated ~50% time reduction.

**Claimed vs measured:** LLM-share figures are counted from landed code (measured). Time savings are engineer estimates and historical comparisons, not controlled experiments; the authors call it an experience report.

**Reported limitations:** engineers had to revert some wrong or unnecessary changes; ambiguous locations still needed humans; call graphs missed Guice-wired dependencies; large clusters need careful ordering; review and rollout capacity became the bottleneck; bespoke models carry maintenance cost.

**Lessons from the paper:** combine LLMs with deterministic AST/symbol tools (tools find locations and validate, LLM generates edits); keep each LLM step small and well defined (planning steps often added complexity without value); build reusable sub-steps such as build repair; use validation loops; measure business outcomes.

**Design implications:** decomposition into small units; deterministic discovery and validation around the LLM; repair loop fed by build/test errors; human review as an explicit throughput-limited stage.

---

## 2. AWS (Amazon Q Developer Code Transformation, AWS Transform)

**Sources**
- Jassy post, Aug 2024, as reported by https://the-decoder.com/amazons-ai-assistant-saves-4500-years-of-development-time-ceo-andy-jassy-says/ and https://developers.slashdot.org/story/24/08/25/0049230/
- AWS blog "Amazon Q Developer just reached a $260 million dollar milestone" https://aws.amazon.com/blogs/devops/amazon-q-developer-just-reached-a-260-million-dollar-milestone/ (page body could not be fetched; content below is from search summaries **[UNVERIFIED against full text]**)
- AWS Transform mainframe: https://aws.amazon.com/transform/mainframe ; GA post https://aws.amazon.com/blogs/migration-and-modernization/aws-transform-generally-available

**Claimed [VENDOR]:** tens of thousands (reported ~30,000) of production Java 8/11 apps upgraded to 17; average upgrade time from ~50 developer-days to a few hours; 4,500 developer-years saved; $260M annualized efficiency (largely from hosts removed due to Java 17 performance); more than 50% of production Java systems upgraded in under six months.

**What is actually measured:** the time-saved number is modeled from the count of dependencies migrated, i.e. an estimate, not a stopwatch measurement. Success rate and share of upgrades needing human edits were not found.

**Mainframe (AWS Transform):** agentic pipeline: code analysis and categorization (JCL, BMS, COBOL, copybooks), business-logic extraction at several hierarchy levels, documentation, then refactor of COBOL/JCL/DB2/VSAM to Java Spring Boot plus Postgres, using state machines / state-transition graphs "for accuracy". "Up to 4x faster" in the GA headline is a general enterprise claim, not a mainframe benchmark. Other cited figures (80x, 33%) are inconsistent marketing. No independent accuracy data found.

**Design implications:** Java upgrades are the easy case (same language, well-defined API deltas, strong build/test signal) and are partly carried by deterministic OpenRewrite-style transforms (see section 5). Do not extrapolate those savings to cross-language conversion. The mainframe flow confirms the shape: analyze, extract logic, document, then convert in dependency-aware units.

---

## 3. Microsoft (GitHub Copilot app modernization, .NET upgrade)

**Sources:** https://learn.microsoft.com/azure/developer/github-copilot-app-modernization/overview ; https://dotnet.microsoft.com/platform/modernize ; https://docs.github.com/en/copilot/tutorials/modernize-java-applications

**Described workflow (documentation, not measurement):** assess project (dependencies, outdated libs, blockers) then generate a plan then apply upgrades and fix compile errors/CVEs then generate unit tests as a pre-upgrade baseline "to verify behavior is preserved" then containerize/IaC/CI for Azure. Custom tasks are learned from commits of previously migrated apps. Work can be delegated via GitHub issues/PRs to a cloud agent. Some stages in preview; .NET path is C# only.

**Measured:** no success rates found. **[UNVERIFIED]** whether any published numbers exist.

**Design implications:** assessment then plan then execute with build-fix loop; generating tests before changing code is the right order; learning recipes from previously migrated apps is a reuse mechanism worth copying (a "transform library" grown from verified conversions).

---

## 4. IBM watsonx Code Assistant for Z / Java

**Sources:** product page https://www.ibm.com/products/watsonx-code-assistant-z ; IBM Research "Quality Evaluation of COBOL to Java Code Transformation" arXiv 2507.23356 (Jul 2025); IBM validation framework paper arXiv 2504.10548 (Apr 2025).

**What is described:** refactor COBOL into modular services using a metadata database across programs and copybooks; translate paragraph to Java class/method; auto-generate unit tests via symbolic execution (mocking external calls) and turn COBOL runs into JUnit tests; reuse recorded integration tests (Test Accelerator for Z) on the Java side for side-by-side comparison.

**Measured (paper 2507.23356):** an evaluation harness with syntactic checks (parsable, non-empty, no repeated text), semantic checks (variable access, PERFORM, EXEC SQL/CICS/IMS call matching, hallucination detection), compile checks, and LLM-as-a-judge (7-point scale). Findings: judge scores mixed across two models and two benchmarks; per-construct quality varies (ADD avg 5.04/7, CALL avg 2/7 in the example); the LLM judge missed two of three injected faults and wrongly passed an incorrect ABEND translation; dynamic testing "had the lowest return on investment so far" (their words, i.e. hardest to make work). Number of programs not stated. IBM's own statement: LLM output cannot be trusted and manual validation is labor-intensive; equivalence is undecidable so multiple checkers are used.

**Design implications:** LLM-as-judge is not an acceptable equivalence gate (it missed seeded faults). Cheap static checks (variable/call-set matching, hallucination detection) catch real faults. Per-construct metrics show where a converter is weak, so track quality by construct.

---

## 5. Moderne / OpenRewrite

**Sources:** O'Reilly "AI for Mass-Scale Refactoring" chs. 1 and 4 (https://www.oreilly.com/library/view/ai-for-mass-scale/9781098175849/ch04.html); New Stack "Why AI alone fails at large-scale code modernization" https://thenewstack.io/why-ai-alone-fails-at-large-scale-code-modernization ; Duolingo https://blog.duolingo.com/automating-jvm-golden-path ; Spring I/O 2026 slides https://2026.springio.net/slides/hybrid-modernization-combining-openrewrites-precision-with-llm-intelligence-for-spring-springio26.pdf

**Described:** recipes are deterministic programs over a Lossless Semantic Tree (type-attributed, format-preserving). AI is positioned for navigation, pattern discovery, recipe authoring, and orchestration; recipes make the actual edits and can be exposed to agents as tool calls. Duolingo: recipes gave "a very solid starting point", AI filled remaining gaps. A commentator argues some publicized AI-led migrations were mostly driven by recipes. Moderne's CEO argues loading source into an LLM does not scale (vendor position).

**Measured:** no controlled comparison found; evidence is vendor/practitioner narrative. **[UNVERIFIED]** Moddy internals.

**Design implications:** deterministic transforms first; use the LLM to write or select transforms and to handle the residue; expose transforms as tools; deterministic edits are reproducible and cheap to re-run across thousands of repos.

---

## 6. Banks, mechanical/services vendors

- **Morgan Stanley DevGen.AI.** WSJ/Business Insider, Jun 2025 (https://www.entrepreneur.com/business-news/morgan-stanley-builds-ai-tool-that-fixes-major-coding-issue/492697, https://tech.slashdot.org/story/25/06/04/1233253). Claimed [VENDOR]: ~9M lines processed in five months, ~280,000 developer hours saved. Key detail: it works best turning legacy code (COBOL etc.) into plain-English specs; full translation to modern code is described as less mature, so humans stay in the loop. Built on OpenAI models, small initial team. One syndicated article says "2023", which looks like an error. Hours saved are an internal estimate. Lesson: the proven win is comprehension and specification, not unattended translation.
- **Mechanical Orchard (Imogen).** https://www.mechanical-orchard.com/platform ; Thoughtworks partnership page https://www.thoughtworks.com/en-au/about-us/partnerships/technology/mechanical-orchard. Approach: instrument the mainframe to capture real production data flows as the test baseline, rebuild piece by piece, run legacy and new side by side, go live per component only after output matches; later dual-run on live traffic. Case study [VENDOR]: SulAmerica, 22 of 41 critical output tables reached 100% byte-for-byte equivalence using 600 GB of production data (i.e. not all tables at the time reported). Lesson: equivalence evidence comes from production-derived data and parallel running, not from the LLM.
- **Thoughtworks CodeConcise.** https://martinfowler.com/articles/legacy-modernization-gen-ai.html ; https://www.thoughtworks.com/codeconcise. AST forest in a graph DB, LLM enrichment, RAG over the graph; started on COBOL. Automotive C++ case [VENDOR]: reverse engineering per module cut from 6 weeks to 2, projected 60k person-days saved. They report needing workarounds for context limits and prompt work against hallucinations; still "somewhat immature". Lesson: build a code graph first, retrieve by graph neighborhood, not whole-file stuffing.
- **Commonwealth Bank, JPMorgan, Goldman, Lloyds.** Nothing usable found. CBA's core migration located was SAP R/3 to S/4 on AWS (https://www.commbank.com.au/articles/newsroom/2026/03/commonwealth-bank-core-banking-cloud-migration-case-study.html), reporting ~30% faster responses and ~30% lower daily operating costs; not an LLM code-conversion result. **[UNVERIFIED / not found]** for the other banks.

---

## 7. Academic work on LLM code translation

| Work | Source | What was measured |
|---|---|---|
| Lost in Translation (Pan et al.) | arXiv 2308.03109, ICSE 2024 | Correct translations ranged 2.1% to 47.3% across models/benchmarks (C, C++, Go, Java, Python). Taxonomy of 15 bug categories built from 1,748 failed GPT-4 translations; a group of categories is failure to handle semantic/syntactic differences between languages. The "15.1% / 5.3%" figures I was prompted with could not be found **[UNVERIFIED]**. |
| AlphaTrans | arXiv 2410.24117, FSE 2025 | Java to Python, 10 projects. v1: 6,899 fragments, 99.1% syntactically correct, 25.8% runtime/functionally validated. Later versions: 17,874 fragments, 96.4% syntactic, 27.03% runtime-validated, 25.14% functionally equivalent; 34 h average per project (3 to 121). Version-dependent, cite version. Approach: static analysis to decompose into fragments, translate, validate fragment by fragment, recompose, with test translation. |
| RepoTransBench | arXiv 2412.17744 | Repository-level, executable tests. v2: 1,897 samples, 13 language pairs, best method 32.8% success; dynamic-to-static directions far harder. v1 numbers conflict across snippets (21% Success@1 GPT-4o vs 7.33% Claude 3.5) **[UNVERIFIED which]**. |
| C to Rust: C2SaferRust, SafeTrans, RustAssure, ENCRUST | arXiv 2501.14257, 2505.10708, 2510.07604, 2604.04527 | SafeTrans: 6 LLMs, 2,653 C programs with tests, majority of output wrapped in unsafe, undercutting the point. C2SaferRust: start from C2Rust output, LLM lifts slices to safer Rust, up to 28% less unsafe, tests still pass. RustAssure adds differential symbolic testing. ENCRUST: 15 programs, unsafe reduced, test vectors pass. Exact numbers from snippets only. Pattern: deterministic transpile first, LLM improves slices, tests/symbolic checks gate. |
| COBOL to Java quality (IBM) | arXiv 2507.23356 | see section 4. |
| Long-context code | arXiv 2505.13353 (Storek et al.); arXiv 2602.17183 (IBM, COBOL/Java QA) | Accuracy on code reasoning can drop by up to 94% when the relevant code sits mid-context; irrelevant "needles" degrade COBOL/Java QA. Not translation-specific. |
| CodeTransOcean, TransCoder | not researched in this pass | **[UNVERIFIED]** no numbers gathered. |

**Read-across:** function-level translation looks good (high syntactic correctness), but behavioral validation rates for whole repos are low (about 25 to 33% in the best published systems). Compositional, fragment-level validate-then-recompose beats one-shot repo translation. Benchmarks use project test suites, which legacy systems often lack.

---

## 8. Equivalence-proving techniques

Sources: https://www.freecodecamp.org/news/differential-testing-legacy-migration/ ; https://en.wikipedia.org/wiki/Characterization_test ; https://hackernoon.com/validating-cobol-to-java-migrations-with-golden-master-tests-and-financial-reconciliation ; https://dev.to/servpp/can-ai-convert-cobol-to-java-what-a-differential-testing-oracle-teaches-you-2mc6 (blogs/tutorials, not peer reviewed).

- **Characterization / golden master:** record what the legacy system does for chosen inputs, pin it as tests. Verifies sameness, not correctness. Needs masking of timestamps, IDs, randomness.
- **Differential testing:** run old and new on the same inputs, bucket divergences into bug, intended change, harmless representation difference. Exact equality often fails for harmless reasons so define tolerances and normalizers per output type.
- **Shadow traffic / parallel run:** replay production inputs through both; strongest evidence but only covers inputs seen in the window; needs an output comparator and side-effect isolation.
- **Symbolic execution for test generation** (IBM, RustAssure): reaches paths random inputs miss.
- **Numeric specifics (blog-level):** recover original field precision/scale, rounding/truncation points, size-error behavior; rounding components then summing differs from summing then rounding; copybook layouts, implied decimals, EBCDIC/encoding need explicit adapters.
- **Limit:** equivalence is undecidable in general (IBM); evidence is probabilistic and scoped to the input distribution. State it as "equivalent on N recorded and generated cases covering X% of branches", never as proof.

---

## 9. What fails

- **Hallucinated behavior:** invented variables, wrong exception types, wrong API calls (IBM harness found wrong variable, undefined variable, wrong ABEND parameter). Thoughtworks reports hallucinations needing prompt workarounds.
- **Silent semantic drift:** numeric precision/rounding, date handling, string/encoding, integer overflow width, evaluation order, null/empty semantics. Plausible, compiles, passes shallow tests. Hardest class to catch without data-driven comparison. Little peer-reviewed measurement exists specifically on these **[UNVERIFIED gap]**; evidence is practitioner posts.
- **Judge failure:** LLM-as-judge missed 2 of 3 injected faults (IBM).
- **Unsafe/lazy translation:** C to Rust output largely in unsafe blocks.
- **Cross-file/dependency errors:** call graphs miss reflection/DI wiring (Google's Guice case); dynamic-to-static translation is much harder (RepoTransBench).
- **Long-context decay:** big accuracy drops for mid-context relevant code and distractors; the reason to retrieve narrowly.
- **Human bottleneck:** review and rollout capacity limits throughput (Google).
- **Cost and time:** AlphaTrans needed 34 h average per project; Google needs bespoke fine-tuned models. No published dollar cost per KLOC found **[UNVERIFIED gap]**.

---

## Realistic numbers (for planning, with caveats)

| Claim | Number | Quality |
|---|---|---|
| Share of landed edits LLM-authored (Google, same-language API migrations) | 70 to 80% | measured, landed code |
| Committed unchanged (JUnit) | ~87% | measured |
| Time saved | ~50% (up to ~89% small clusters) | engineer estimates |
| Cross-language repo translation, tests passing, academic | ~25 to 33% best | measured on benchmarks, 2024 to 2025 models |
| Syntactic correctness of translated fragments | 96 to 99% | measured |
| Java upgrade time | 50 dev-days to hours | vendor, modeled |
| Mainframe reverse engineering | 6 weeks to 2 per module | vendor |

Planning assumption: automation of 50 to 80% of edits is realistic only where transforms are well-scoped and tests exist; for cross-language or legacy-platform conversion plan for most of the verification effort, not generation, to be the cost.

---

## Design lessons for our product (ranked)

1. **Equivalence evidence is the product, not the translation.** Every successful system (Mechanical Orchard, IBM, AlphaTrans, Google) wraps generation in an external, non-LLM oracle: recorded legacy behavior, production-derived data, differential runs. Ship a per-unit verdict ("N cases, X% branch coverage, 0 divergences, tolerances listed") and never claim proof. Do not use LLM-as-judge as a gate (it missed 2 of 3 injected faults).
2. **Capture legacy behavior first (characterization before conversion).** Run the original (or a decompiled/emulated build), record inputs and outputs and side effects as golden masters, with normalizers for time, IDs, randomness. Microsoft's tests-before-upgrade and Mechanical Orchard's data capture point the same way.
3. **Decompose into small conversion units with a dependency graph.** AlphaTrans fragments, IBM paragraph-to-method, Google Kythe clusters. Convert leaves first, validate each, then recompose. Whole-repo one-shot translation tops out around 25 to 33% test success.
4. **Deterministic transforms and tooling first, LLM for the residue.** Parsers, AST/semantic model, recipes (OpenRewrite-style), C2Rust-style transpilers, then LLM to fill gaps and author new recipes. Google and Moderne both state this; it also makes runs reproducible and cheap.
5. **Build/test repair loop with a bounded budget.** Compile, run unit tests, feed errors back, try a few prompt variants, score candidates, then escalate to a human after N attempts. Make repair a reusable step across conversions (Google).
6. **Build a code graph and retrieve narrowly; keep context small.** Mid-context accuracy collapse and Thoughtworks' context workarounds argue for graph-based retrieval per unit (callers, callees, types, copybooks), not whole files.
7. **Cheap static fidelity checks on every unit.** Matching sets of variables, calls, I/O and DB operations; undefined-symbol and hallucination detection (IBM). Track quality per language construct to see where the converter is weak.
8. **Explicit semantic-risk catalog with targeted tests.** Numeric precision/rounding, dates and time zones, string encodings, integer widths, null handling, collation. Detect these patterns in the source, generate boundary-value tests for them, and flag units that touch them for review. This is the least-studied area, so expect to learn from your own divergences.
9. **Comprehension and spec output as a first-class deliverable.** Morgan Stanley's best result is code to plain-English spec, and Thoughtworks' is cutting reverse-engineering time. Emit per-unit specs, a dependency map, and business-rule lists; they double as the review artifact and as input to test generation. For decompiled input, treat the decompiler output as lower-trust source and lean harder on lesson 2.
10. **Progress ledger plus human review as a designed stage.** Track per unit: status, attempts, tests, divergences, reviewer, and cost. Cap review packet size, order by risk, and expect review throughput to be the bottleneck (Google). The ledger also supplies the cost/time numbers nobody has published, which is both a product feature and a way to resolve the gaps flagged above.
