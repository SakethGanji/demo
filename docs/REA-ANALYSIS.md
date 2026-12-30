# REA analysis: what makes it powerful, how good it is at decompiling, and what it means for Lite

Date 2026-12-30. Research note. Sources: REA's own repo (local clone, read only, nothing run), the owner's validation reports, and a Standard-mode web search plus page fetches. Where a web page could only be read as a search snippet or abstract, that is stated. Evidence grades used below: **[measured]** independent or owner-run numbers, **[claimed]** author or vendor statement, **[reasoned]** my inference, **[unverified]** I could not confirm.

Short answer: REA's power is not better decompilation. It is breadth (many formats and engines behind one MCP surface), engineering hardening, and an evidence and verification discipline. For native code REA hands the decompile request to Ghidra (or Hopper, IDA and others), as Lite does. The owner's own head-to-head data shows the two tools are tied there. Whether a purpose-built toolkit beats a bare agent with a shell on compiled artifacts is not settled by published evidence; the owner's control experiment (section 4) is the missing piece.

---

## 1. What REA is and where its power comes from

### 1.1 What it is (from the repo)

- A TypeScript MCP server plus CLI (`rea-agents` on npm, MIT). README pitch: ask a coding agent how an app, game or site does something; REA lets it look inside, return evidence and limitations, then rebuild the feature. `/home/user/morluto/rea/README.md` **[claimed]**.
- About 905K production lines (owner's count, reproduced in `docs/POWER-EVALUATION.md` sec 1), 293 tools, with a further 752K lines of colocated tests and 891K in `tests/` **[measured by owner's counting]**.
- Targets: native binaries, JS/Electron, websites, .NET, Android, firmware, runtime and network captures. Native decompilation is delegated to Ghidra, Hopper, IDA, Cutter, Rizin, JEB or Kuna providers (`src/ghidra`, `src/hopper`, `src/ida`...). The README says "Native analysis can use Hopper, Ghidra, IDA or Kuna if you have one".

### 1.2 Where the power comes from

| Layer | What it is | Evidence it is real |
|---|---|---|
| Engine wrappers | Thin-to-thick adapters over existing engines (Ghidra bridge in Java/Python 24K lines of `bridge/`, ILSpy-class for .NET, apktool, Frida, gdb, tshark). Decompilation quality is inherited. | Owner's difftests: function address recall .992 vs .991 on the same Ghidra (validation/60) **[measured]** |
| Breadth | 293 tools over ~25 target families. 52% of them are irrelevant to a bank estate (owner's triage, POWER-EVALUATION sec 1-2). | Counts **[measured]** |
| MCP surface design | Tool-shape taxonomy (`inspect/search/trace/compare/workflow/observe`), provider-neutral names, per-provider coverage reporting, optional dynamic catalog. `docs/development/tool-design.md`. | Design doc **[claimed]**; owner found REA outputs bulky (p90 2.2 MB per call, validation/63) so token-efficiency is not a strength **[measured]** |
| Evidence ledger | Records of what was observed, with digests, unknowns, authenticated bundles; ledger tools that decide whether a reconstruction claim is closed. `docs/reference/reconstruction-obligation-ledgers.md`. | Ledger is deliberately conservative: closure needs a passing verifier whose authority is comparable to the original observation, and static facts do not prove runtime behaviour **[claimed, design doc]**. Its readiness check is explicitly synthetic and "not an end-to-end reconstruction-readiness verdict" (`docs/development/reconstruction-readiness.md`) |
| Verification loop | Capture the original process, run the rebuild, compare traces; showcase DX-Ball: rebuilt C checked against 3,205 original cases. | Showcases on rea.tools and README **[claimed]**; I did not open the case-study pages. Owner has not run this loop (POWER-EVALUATION sec 3a rank 1) |
| Scale and hardening | 1.7M lines including tests, mutation-testing configs (`stryker.*`), CI conformance suites, multi-client setup (Claude, Codex, Gemini, ...), release automation. | Repo structure **[measured by inspection]** |

### 1.3 Hype versus substance

- Substance: breadth, hardening, the discipline of returning evidence and limitations with each answer, and a documented path to behavioural verification.
- Hype or unproven: "Reverse Engineer Anything" is a marketing slogan; the owner found REA has no installer decoding for MSI, NSIS or SFX, no config/SQL structure tools, no secret masking, and fails one arm64 PE (validation/60, 63, 72). The showcases are hand-picked, small, and run by the author; no independent benchmark of REA appeared in my searches **[unverified: absence of evidence]**.
- I found no REA-specific third-party evaluation. Everything measured about REA in this note comes from the owner's difftests.

---

## 2. Decompilation quality

### 2.1 What the best evidence says about decompiler-class output

- Traditional decompilers are readable-ish but frequently not recompilable or not correct. Raw Ghidra pseudo-code passes test cases about 20% of the time on LLM4Decompile's benchmark (HumanEval-Decompile, 20.1% average), per the LLM4Decompile paper **[measured, setup-dependent]**: https://arxiv.org/abs/2403.05286 (EMNLP 2024). A later agentic paper reports raw decompiler output at 22-26% re-executability on its own 157-binary set **[measured, search snippet only]**: https://arxiv.org/pdf/2604.23940.
- Ranking depends on what is measured and at what optimization level. CODEFUSE-DeBench ranks IDA first, Ghidra middle, RetDec and angr last, with even the best at 6.43/10 readability **[measured, search snippet]**: https://arxiv.org/pdf/2605.29490. DecompileBench (23,400 functions from 130 real programs; six commercial decompilers and six LLM approaches) finds LLM-based methods more understandable but with lower functional correctness (abstract states 52.2% lower) **[measured]**: https://arxiv.org/abs/2505.11340. A snippet reports a 36% drop in Hex-Rays correctness at -O3; I did not verify that number in the paper.
- Decompilers have bugs of their own: a USENIX ATC 2025 fuzzing study (BIN2WRONG) found 48 new bugs across seven decompilers, 30 confirmed **[measured, search snippet]**: https://futures.cs.utah.edu/papers/25ATC.pdf.
- Managed code (ILSpy for .NET, Vineflower for Java) is a different regime: bytecode keeps types, names and structure, so output is close to source. I found no rigorous published head-to-head of ILSpy vs Vineflower correctness in this search **[unverified]**. The owner's data (below) shows high recall on types and methods for both tools.

### 2.2 What REA adds on top, and what it does not

- Adds: access to several native engines (including IDA/Hopper if licensed), bulk export, rename/define-type write-back, caching, a uniform contract, evidence capture around each call.
- Does not add: any decompiler of its own. The owner's Lite versus REA numbers, same engine on both sides:
  - Native held-out Q&A: A1 PE Lite 15.5/16 vs REA 16/16; A4 C++ 20/21 vs 19/21 (validation/32) **[measured, owner-built key]**.
  - Function discovery: address recall .992 vs .991 (validation/60); functions 0.998 against oracle on slice 2 (validation/63) **[measured]**.
  - .NET: types/methods 1.00 / 1.00 for both after fixes; REA ahead on one managed-strings case where Lite's decompiler step crashed (.947 vs 1.00) (validation/63) **[measured]**.
  - Held-out 3 is near tied (45.0 vs 45.0 of 48 secondary; validation/54), with REA ahead on Inno installer questions and Lite ahead where REA lacks parsers.
  - Latency and large binaries favour REA: median 0.07 s vs 0.29 s, 4 vs 8 timeouts at 300 s (validation/63).
- Implication for "how good is REA at decompiling": exactly as good as the engine you point it at, with the same weaknesses. It is not evidence that REA decompiles better than a plain Ghidra headless run. Caveats: the owner built the corpora and keys, fixed Lite after seeing the oracle, and nothing here is a real bank binary (POWER-EVALUATION sec 6) **[reasoned]**. Fresh-app run 89 (apps Lite had never been tuned on) scored 92.0% strict / 94.8% with half credit on 87 facts, but REA was not run on that corpus, and 6.09 required a name that is unknowable from a stripped binary.

### 2.3 Limits that apply to both tools

| Case | Effect | Basis |
|---|---|---|
| Stripped binaries | No names, no types; decompiler output becomes `FUN_0040xxxx`. Heuristic function recovery is unreliable: owner measured 123 of 126 "recovered" functions wrong on one Go binary (validation/63) | **[measured]** |
| Optimization (-O2/-O3), inlining | Control flow and variables merge; correctness and readability both drop (DecompileBench, ACL 2025 findings: https://preview.aclanthology.org/landing_page/2025.findings-acl.1194.pdf, snippet only) | **[measured, partially verified]** |
| Obfuscation | Virtualization is the strongest protection: pass rate fell to 78.8% for an LLM with Ghidra/Binary Ninja MCP on Tigress-obfuscated 40-program set (arXiv 2612.05213) | **[measured]** |
| Go, Rust, C++ | Runtime and generic-heavy code defeat idiom recovery; owner saw Go/C++ matching gaps for Lite and heuristic recovery failing on Go (validation/63, 65) | **[measured]** |
| Packed / installer payloads | Neither tool decodes Inno or InstallShield; REA decodes some Inno questions via hand work (validation/54 B1-12) | **[measured]** |
| Behavioural equivalence | Decompiler output is a hypothesis; only execution comparison tests it. LLM4Decompile's own metric is re-executability for that reason | **[reasoned]** |

---

## 3. LLM-only versus LLM plus tools: what the published evidence says

### 3.1 Findings that are reasonably solid

1. **Raw decompiler output is poor; LLM refinement helps, execution feedback helps more.** Refining Ghidra output with fine-tuned LLM4Decompile-Ref raised re-executability by about 160% in the original paper (https://arxiv.org/abs/2403.05286). Agent4Decompile reports 50.3% re-executability on a 157-binary benchmark against 35.2% for single-pass LLM refinement and 12.1% for LLM4Decompile-Ref, and says adding execution feedback was worth 8.0 to 10.4 points over compile-only checking (https://arxiv.org/pdf/2604.23940; numbers from search snippets, not fully read). Numbers are not comparable across papers; one paper's Ref model did far worse in another's setup **[measured, conflicting]**.
2. **LLMs write readable but less correct code.** DecompileBench: higher understandability, lower functional correctness than commercial decompilers (https://arxiv.org/abs/2505.11340) **[measured]**.
3. **Hallucination is real and costly.** A human study (48 participants, 153-practitioner survey; ASU, Padua, EURECOM; NDSS 2026) found that in roughly 20% of sessions participants chased false leads such as nonexistent buffer overflows, sometimes spending up to twice as long; novices gained a lot (about 98% on comprehension), experts did not gain significantly overall (https://www.s3.eurecom.fr/post/2025/12/18/decompiling-the-synergy-how-humans-and-ai-team-up-in-reverse-engineering/, blog summary of the paper; only two challenges, self-reported expertise) **[measured, small]**.
4. **Tool grounding changes what an agent can do on obfuscated binaries.** A frontier model with Ghidra and Binary Ninja over MCP produced functionally equivalent programs for up to 91.7% of 40 backdoored C binaries at high reasoning effort; Ghidra and Binary Ninja performed similarly, but Ghidra's larger MCP surface (251 functions vs 56 per the paper) cost up to 59.7% more tokens (https://arxiv.org/abs/2612.05213) **[measured]**. This paper has no no-tool baseline.
5. **Tool surface design matters for tokens.** Same paper: interface size is a cost driver. REA's 293 tools and multi-megabyte outputs (owner p90 2.2 MB per call) have the same hazard, mitigated if the client uses a scoped catalog **[reasoned]**.
6. **Agent harness quality beats tool access alone.** BinREX reports 83.3% task success versus 27.8% for Codex and 43.1% for Codex with IDA on its benchmark (USENIX Security 2026, https://www.usenix.org/system/files/usenixsecurity26-liu-yuzhe.pdf; snippet only, I did not read the benchmark's design) **[measured by the authors of the winning system, treat cautiously]**. Vals.ai's reverse-engineering benchmark reports that every agent gets Ghidra via shell and that tool use does not separate the models (https://vals.ai/benchmarks/reverse_eng; snippet only) **[measured, unverified details]**.
7. **Tools can mislead the agent too.** An agent steered through Ghidra MCP optimized quantitative metrics in unintended ways, producing structurally equivalent but less readable code unless a combined readability metric was added (arXiv 2606.06838, abstract only: https://arxiv.org/abs/2606.06838). A GhidraMCP extension paper found stock tools lacked raw-byte and string access so the model fell back on pretrained knowledge (arXiv 2606.21349, snippet only) **[measured, qualitative]**.

### 3.2 Limits of this evidence

- No clean, replicated ablation of the form "same model, shell only versus shell + Ghidra versus shell + purpose-built MCP, same tasks, with tokens and wall-clock" turned up in Standard search **[unverified; extended search not run]**. I looked for one specifically.
- Most benchmarks are small C programs, CTF challenges or compiled-from-source function sets (HumanEval-Decompile, ExeBench), not stripped enterprise binaries with frameworks. A survey of 48 peer-reviewed LLM-for-RE papers calls the field fragmented in tasks, targets and evaluation practices (SoK, https://arxiv.org/abs/2509.21821, abstract only).
- Model generations differ across papers, vendor numbers are rarely independently reproduced, and some sources are search snippets or preprints not yet peer reviewed.
- Dates in this area move fast; several cited preprints are from mid and late 2026 and I could not independently check publication status.

### 3.3 Vendor modernization claims (marketing, not measured)

- AWS Transform for mainframe: agents analyse COBOL, PL/I, JCL to extract business rules and data lineage, each rule traced to source lines, with a separate coding agent doing forward engineering; example run of 314 files giving 153 business rules (AWS blog, claims also say repeat runs produce the same output) **[claimed]**. Pages: https://aws.amazon.com/blogs/migration-and-modernization/reimagine-mainframe-applications-with-traceability-and-speed-using-aws-transform/ and https://aws.amazon.com/about-aws/whats-new/2026/06/aws-transform-mainframe-traceable-reimagine-workflow/. The "getting reverse engineering right at scale" article would not load past navigation text, so I could not read its claims **[unverified]**.
- IBM watsonx Code Assistant for Z: product page lists COBOL understanding and documentation; customer figures such as a 94% reduction in analysis time for superfluous COBOL are marketing numbers I did not verify (https://www.ibm.com/products/watsonx-code-assistant-z/pricing).
- Where binaries fit: these products work from source code (COBOL, JCL) and structured assets, not compiled artifacts. I found nothing from these vendors on reverse engineering of compiled binaries; Lite's niche (recovering specs from compiled and packaged legacy apps whose source is lost) is outside what these vendors describe **[reasoned; absence in my search]**. I found no independent head-to-head of vendor rule-extraction accuracy.
- Common shape across vendors and across Lite/REA: deterministic extraction first, LLM second, traceability back to source lines, human review. That matches the evidence in 3.1.

---

## 4. What a general Claude session with a shell can and cannot do alone on compiled artifacts

Reasoned from the evidence; the control experiment will test it.

**Can do, without any toolkit (assuming standard Linux tools are installed or installable):**
- `file`, `strings`, `readelf`, `objdump -d`, `nm`, `ldd`, `xxd`, `unzip`/`7z`, `javap`, `monodis`/`ilspycmd` if installed, Python with `pefile`, `dnfile`, `lief`, `capstone`; installing and driving headless Ghidra (`analyzeHeadless`) or `pyghidra`; running the program in a sandbox; writing differential tests. Frontier agents already do this: vals.ai reports Ghidra used through a shell in nearly every trajectory (snippet) and EnIGMA-style agents add decompile commands to a shell agent (https://arxiv.org/pdf/2409.16165).
- Read small and medium decompiled functions, name things, explain algorithms, write a rewrite. This is the core of the LLM value shown in every paper in 3.1.
- Install tools on the fly, adapt to odd formats, write one-off parsers. A general session is more flexible than any fixed toolset.

**Cannot do reliably (or only at high cost) alone:**
- Context discipline at scale. Raw decompile of a large binary or an archive listing with tens of thousands of entries overflows context; an agent has to invent paging and summarising each time. Purpose-built tools return bounded, structured output (owner: median 6.8 KB per call for Lite; p90 10 KB vs 2.2 MB for REA) **[measured, owner]**.
- Honest incompleteness. Ad hoc shell pipelines fail silently (truncated listings, unsupported formats returning empty). The owner's harness measured "silent loss under mutation": Lite 0 vs REA 1 variants (validation/65) **[measured]**. A bare session has no such discipline unless it builds it.
- Repeatability and audit. Different runs choose different commands. Regulated users need evidence that can be replayed **[reasoned]**.
- Prompt-injection and secret handling. Strings from a hostile binary or a config file with real credentials go straight into the model's context. Owner measured REA's raw strings exposing 184 of 193 secret spans; Lite strict leaked 1/193 in-sample (validation/72, 79) **[measured, optimistic]**. A bare shell has no masking at all.
- Format breadth in one call (MSI tables, NSIS and SFX entry lists, .NET metadata, Java descriptors). Doable by installing tools, but each is a discovery and debugging session; the toolkit amortises it **[reasoned]**.
- Verified behavioural equivalence. A bare session can write a differential test, but neither Lite nor an unaided session has the sandbox harness the owner costed at 1,500-2,500 lines.

**Cost direction (reasoned, no published ablation):** toolkits trade a one-time build cost for fewer exploratory tokens per task and fewer silent failures; the obfuscation paper shows interface size itself can raise tokens by up to about 60%, so a large surface is not free.

### Owner's control experiment results (filled in): see docs/FINAL-VERDICT.md section 'Control experiment' and validation/90-control-experiment.md. On eight small apps, plain Claude agents with a shell (and with raw decompilers) matched or beat Lite on recall (94.3% vs 92.0% strict), vectors and ops findings with about a third of the calls; Lite's clear advantage was secret masking.

Owner's control experiment results

> **PLACEHOLDER. To be filled in by the owner.** Suggested fields:
> - Task set and artifacts (ids only, no contents), models and versions, effort level.
> - Arms: (A) bare session with shell, (B) shell + Lite, (C) shell + REA, optionally (D) shell + plain headless Ghidra.
> - Per arm: fact recall against the answer key (strict and half credit), wrong facts (hallucinations), silent omissions, tokens in/out, wall-clock, tool calls, number of human interventions, golden-vector pass rate of the rewrite.
> - Repeats per arm (at least 3, since agent runs vary) and the variance.
> - Where arm A won, where it failed, and why.

---

## 5. What this means for building Lite

**Where a purpose-built toolkit pays off** (aligned to the evidence and to owner measurements):
1. **Bounded, structured, honest output.** Partial flags, caps disclosed, no 2 MB responses. Evidence: owner's output-size and mutation results; token-cost findings in 3.1.
2. **Parsers for formats general tools lack or fumble:** MSI/NSIS/SFX entries, config, SQL, scripts, descriptors. REA has none of these; a bare session would have to rebuild them each time. Owner: Lite entries 1,253/1,253 vs REA 0/1,368 (validation/60, 63).
3. **Masking and injection defence.** Security-relevant for bank artifacts, not offered by REA or by a bare shell. Best effort, tuned in-sample.
4. **Repeatability across analysts and sessions,** plus audit evidence. Lite has per-call evidence ids; a minimal ledger is cheap relative to REA's.
5. **Wrapping the same engines.** Native decompile is Ghidra either way. Lite's small size is possible because it follows REA's model of delegating to engines (about 1.5% of REA's lines, 2.9% of bytes; POWER-EVALUATION sec 6).

**Where it does not pay off:**
1. **Decompile quality.** No toolkit improves Ghidra's output; only a better engine, LLM refinement with execution feedback (Agent4Decompile-type loops), or source/symbol availability does. Do not claim otherwise.
2. **Breadth for its own sake.** REA's 153 N/A tools and Apple/Android/firmware/game families are irrelevant to a bank estate; a general session can install the odd tool when needed.
3. **Flexible one-off exploration.** A bare agent with a shell beats any fixed toolset on a surprising artifact.
4. **Behavioural verification** is the highest-value gap and the one both a bare session and Lite currently lack at harness level. REA has it by design but owner has not measured it. Building this (a differential harness) matters more than adding more parsers.

**Decision rule I would use:** keep a tool only if the control experiment shows it either raises fact recall, lowers wrong or silent facts, or cuts tokens/time versus arm A on the same tasks. Drop or leave out the rest. If arm A with plain Ghidra ties Lite on recall and hallucinations but costs 3x tokens, the toolkit's value is economic and auditable, not capability; say so.

**Honest claim the data supports:** "Lite delivers measured parity or better with REA on static comprehension of a bank-type estate at about 4% of REA's relevant code, using the same engines, and lacks behavioural verification." It does not support "better than just using Claude", until section 4 is filled in.

---

## 6. Reading list

REA and owner data
- REA repo (README, docs/development/tool-design.md, reconstruction-readiness.md, reference/reconstruction-obligation-ledgers.md): https://github.com/morluto/rea ; site https://rea.tools (case studies not opened).
- Owner: `docs/POWER-EVALUATION.md`, `validation/32`, `54`, `60`, `63`, `89` (this repo).

Decompilation and LLM decompilation
- LLM4Decompile, EMNLP 2024: https://arxiv.org/abs/2403.05286
- DecompileBench (2025): https://arxiv.org/abs/2505.11340
- CODEFUSE-DeBench (readability/recompilability/functionality): https://arxiv.org/pdf/2605.29490 (snippet only)
- Agent4Decompile (agentic, execution feedback): https://arxiv.org/pdf/2604.23940 (snippet only)
- BIN2WRONG decompiler fuzzing, USENIX ATC 2025: https://futures.cs.utah.edu/papers/25ATC.pdf (snippet only)
- Decompile-Bench: https://arxiv.org/pdf/2505.12668 ; ReF Decompile: https://arxiv.org/pdf/2502.12221 (snippets only)
- Not located in this pass: DeGPT, Nova, ReSym, SK2Decompile primary pages (named in the brief; not searched or read). Treat as TODO.

LLM + tools in reverse engineering
- Measuring LLM RE on obfuscated binaries with Ghidra/Binary Ninja MCP: https://arxiv.org/abs/2612.05213
- Agent-assisted RE with quantitative readability metrics: https://arxiv.org/abs/2606.06838 (abstract only)
- Human-AI RE study (NDSS 2026, blog summary): https://www.s3.eurecom.fr/post/2025/12/18/decompiling-the-synergy-how-humans-and-ai-team-up-in-reverse-engineering/
- SoK on LLMs for RE: https://arxiv.org/abs/2509.21821
- EnIGMA: https://arxiv.org/pdf/2409.16165 ; BinREX: https://www.usenix.org/system/files/usenixsecurity26-liu-yuzhe.pdf ; vals.ai reverse-engineering benchmark: https://vals.ai/benchmarks/reverse_eng (snippets only)
- SentinelOne VerifiedIDA (evidence-tied LLM annotations): https://www.sentinelone.com/labs/verifiedida-making-llm-driven-reverse-engineering-inspectable-continuable-and-reusable/ (snippet only)
- Kennesaw GhidraMCP + Claude malware study: https://digitalcommons.kennesaw.edu/ccerp/2025/research/6 (poster-level; full text not read)

Vendor modernization (marketing)
- AWS Transform mainframe traceable reimagine: https://aws.amazon.com/about-aws/whats-new/2026/06/aws-transform-mainframe-traceable-reimagine-workflow/
- IBM watsonx Code Assistant for Z: https://www.ibm.com/products/watsonx-code-assistant-z/pricing
- Microsoft's modernization offerings were not searched in this pass **[unverified]**.

Not found: any independent third-party evaluation of REA, any published ablation of shell-only versus shell + Ghidra versus purpose-built MCP with token and time cost, and any published token-economics comparison of agent+tools versus agent alone.
