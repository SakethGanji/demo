# What we know, what is missing, and what to do next

Status date: 2026-12-20. Subject: whether and how to build a bank-owned replacement
for REA (github.com/morluto/rea, MIT) for modernizing legacy applications.

Evidence base:
- `deep-dive/01..07-*.md`: seven code-reading reports (no code was run).
- `validation/02-managed.md`: REA run on real .NET and Java samples.
- `validation/04-claim-audit.md`: independent re-check of 15 load-bearing claims.
- Still running when this was written: native validation (Ghidra), web/JS
  validation, and the test baseline (`deep-dive/08-test-baseline.md`). Results from
  those are NOT in this document. Section 6 lists what each will decide.

## 1. What we know (verified)

| Fact | Source |
|---|---|
| REA is ~905K production lines and ~1.6M lines of tests; **293 MCP tools**, 235 CLI commands, 104 artifact formats | deep-dive 01, audit |
| REA has no analysis engine of its own; it wraps Ghidra, IDA, Hopper, Kuna, GDB, Rizin, Frida | deep-dive 04 |
| REA does **not** decompile .NET to C#; it parses metadata and IL by hand. Java decompilation goes to an external Vineflower you configure | deep-dive 05, validation 02, audit |
| On real samples REA's managed tools were correct but token-heavy (8.4 MB of output for a 308 KB assembly against a 32 KB budget; 32-37 KB per type vs 2.3 KB of C# from ilspycmd) | validation 02 |
| REA's .NET member comparison found exactly the two changed methods but missed a constant-string change and reported where, not what, changed | validation 02 |
| Evidence is content-hashed (tamper-evident) but has **no signatures or timestamps** | deep-dive 02, audit |
| No GPL/AGPL is bundled; `openpgp` (LGPL-3.0+) and `frida` (LGPL-2.0 + exception) are avoidable; the Windows addon statically links MinGW/GCC runtimes (GPLv3 + runtime exception) | deep-dive 07, audit |
| Pruning mobile and desktop is mechanical but wide (Android ~386 files plus edits across registries, tests, CI, docs; Apple core is shared by Ghidra/IDA/PE code and cannot be removed whole) | deep-dive 06, audit |
| Roughly 25% of production code is irrelevant to a Windows/Linux/.NET/Java/web bank; ~30% is directly relevant; the rest is plumbing that could be smaller | deep-dive synthesis |

## 2. What changed in our thinking

1. **Parity with REA is the wrong target.** The power comes from the engines REA wraps
   (Ghidra, decompilers) plus a few things around them, not from REA's 905K lines. On
   managed code, `ilspycmd`/CFR/Vineflower + `diff` beat REA's own tools on answer
   quality per token.
2. **Define parity as outcomes,** not tool count: the same questions answered correctly,
   with evidence, on the same targets. That is also the test suite (see section 5).
3. **Keep, because they are worth the code:** evidence with limitations and confidence;
   result budgeting and paging; the small default tool catalog (hot-cold: 5 tools / 9 KB
   vs 517 KB); safe process supervision; read-only, no-execution default; cross-build
   comparison (and make it better: it must say *what* changed).
4. **Do not rebuild 1:1:** the hand-written .NET parser (~22K lines) and Java parsers
   (~4K) as analysis tools. Wrap decompilers; keep a thin metadata layer for provenance.
5. **Revisions to `DESIGN-PLAN.md`:**
   - Wrapper-first for managed code (ilspycmd, Vineflower or CFR), deterministic diffing.
   - Add signatures and trusted timestamps to evidence (REA has neither; a bank needs
     non-repudiation either way).
   - Add per-tool output budgets measured in tokens, with a "summary then page" default.
   - Tool surface is not capped at ~12; target is outcome coverage, tagged per tool.

## 3. What is missing (gaps, with why it matters)

### 3a. Evidence we do not have yet

| Gap | Why it matters | How to close it |
|---|---|---|
| Native analysis quality unknown (REA on Ghidra) | Core of any bank use | Native validation (running) |
| Web/JS analysis quality unknown | Many legacy front ends | Web validation (running) |
| Whether REA's tests can verify a rewrite (black-box vs white-box split) | Decides the cost of "test it" | Test baseline (running) |
| **Nothing has been run on the bank's real apps or stacks** | All samples so far are small, synthetic and unobfuscated | Section 4, step 1 |
| MCP mode with a real agent never tested (only CLI) | Token behavior in practice is what matters | Eval harness with an agent in the loop |
| .NET Framework assemblies, obfuscated code, large JARs, big native binaries | Typical legacy reality | Add to the eval set |
| Windows PE analysis under Ghidra (REA marks Windows support experimental) | Most bank legacy is Windows | Test on a Windows VM or PE samples via Linux Ghidra |
| IDA integration | Banks often hold IDA licenses | Only if licenses available |
| COBOL / mainframe / batch / stored procedures | Likely a large share of bank legacy; REA does not cover it | Separate source-based track; scope decision |
| Runtime observation (Frida, traffic capture, NOCA) as evidence | The static/runtime cross-check is the main validation idea | Spike after core works |
| NOCA read at README level only | Claims about its fit are unproven | Clone and evaluate if it stays in scope |
| Third-party licenses not fully verified (empty submodules; `agentenv-framework`; missing license texts for `clean-git-ref`, `minimisted`, `@napi-rs/lzma`, `frida`) | Legal sign-off | Legal review of `THIRD_PARTY_NOTICES.md` and a fresh scan of whatever we ship |

### 3b. Decisions only you can make

1. Which legacy stacks first (native Windows, .NET, Java, JS/web, COBOL/mainframe)?
2. What does "feature parity" mean: all 293 tools, or the outcomes needed for those stacks?
3. Why can REA not be forked/used as-is: legal, policy or ownership? This decides prune vs
   rebuild vs depend-on-unmodified.
4. Approved model hosting (external endpoint or self-hosted)?
5. Is NOCA / runtime capture in the first phase?
6. Who owns it long term and how large is the team?
7. Is non-repudiation (signed evidence) a requirement?

### 3c. Engineering work not yet done

- Tag all 293 tools keep / drop / optional (data is in `deep-dive/01`, Appendix A).
- Build the outcome-based evaluation set (section 5).
- Spike: PyGhidra for open / analyze / list / decompile / xrefs (the native validator is
  testing this; the Python route was never used by REA).
- Spike: decompiler wrappers with token-budgeted output and a real diff (what changed).
- Define the evidence schema, including signatures and timestamps.
- Threat model and sandbox design for the analysis host.

## 4. Plan

| Step | Output | Exit criteria |
|---|---|---|
| 0. Finish validation (in progress) | Native, web and test-baseline reports | Tool-value ranking; share of REA tests reusable as a black-box oracle |
| 1. Get real targets | 3-5 representative, approved legacy apps (non-production, no customer data), plus their known behavior | Legal/security approval to analyze them; ground truth from someone who knows the app |
| 2. Decide scope | Answers to 3b | Stack list, parity definition, ownership model |
| 3. Tool triage | 293 tools tagged, with evidence from validation | Written keep/drop/optional list with reasons |
| 4. Evaluation set | ~10 questions per target, expected answers, scoring script | REA scored as the baseline; plain-tools baseline scored too |
| 5. Spikes (2 weeks) | PyGhidra wrapper, decompiler wrappers, evidence with signing | Spike beats or matches REA's score on the eval set at lower token cost |
| 6. Build core + first provider | MCP server, case folder, evidence store, one provider | Passes the eval set for that stack |
| 7. Add providers in value order | Per stack | Each passes its eval set; no regressions |
| 8. Harden | Audit log verification, redaction, sandbox, packaging | Security and legal sign-off |

Stop rule: after step 5, if wrapping plain engines already scores as well as REA, then
the bank's best option may be "use REA unmodified in a sandbox, plus our own thin
orchestrator" rather than a rebuild.

## 5. How parity will be tested

- **Outcome tests (primary):** for each target, a fixed question list with expected answers.
  Score correctness, tool calls, tokens, and whether the answer carried evidence and
  stated limitations. Run the same set against REA, against plain tools, and against the
  rebuild.
- **Diff tests:** v1 vs v2 builds with planted differences (constants, rounding rule,
  control flow); pass only if the tool says *what* changed.
- **Contract tests:** the evidence schema and tool schemas.
- **Reuse REA's own tests only where black-box:** the baseline report quantifies how many
  call the CLI or MCP and assert on output; those can be reused against a different
  implementation. White-box tests (importing TypeScript internals) cannot.
- **Safety tests:** process cleanup, cancellation and PID-reuse scenarios (REA's ~25
  lifecycle test files are a good checklist).

## 6. What the three running agents will decide

| Agent | Decides |
|---|---|
| Native validation | Whether Ghidra-backed native analysis is worth keeping as-is, how much PyGhidra replaces |
| Web/JS validation | Whether the ~73K-line JS analysis beats `grep` + source maps + an LLM; whether Wakaru is needed |
| Test baseline | How much of the 1.6M-line test suite is reusable; whether REA's tests pass in this environment |

Update this document with their results before step 3.

## 7. Size estimates (my estimates, not measurements)

| Option | Production lines |
|---|---|
| Full parity with all 293 tools | ~600-900K |
| Prune a copy of REA | ~650K remain |
| Bank-relevant rebuild | ~200-300K, likely less if managed code is wrapper-first |
| Thin PoC | ~10-15K |

Given the managed-code validation, the bank-relevant rebuild is probably at or below the
low end of its range. Revisit after the native and web results.

## 8. Risks

- Optimizing for tool count instead of answer quality.
- Samples that are easier than real legacy code (all so far are small and unobfuscated).
- Agent token cost: output too large to use, as seen with REA's default .NET output.
- Ghidra/JDK environment management on bank machines.
- Mainframe/COBOL being a large uncovered area.
- Treating an LLM-read report as ground truth: all analyst reports are model output and were
  spot-checked only in part (the audit confirmed or corrected 15 claims, not all).
