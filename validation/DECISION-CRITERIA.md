# Decision criteria (written BEFORE the head-to-head results exist)

Date: 2026-12-21. Purpose: decide, per area, whether "our way" (a simpler approach we own)
keeps REA's power or loses it. We commit to these rules first so the results cannot be
bent to fit a preferred answer.

## The question

For each wave-1 area (native, .NET, Java, web/JS, plus cross-cutting platform features):
does a simpler "Lite" approach (thin wrappers over the real engines, our own evidence and
budget layer) keep most of REA's power? If not, we keep REA's module.

## What counts as power (rubric)

| # | Dimension | How measured |
|---|---|---|
| 1 | Correctness | Fixed question set with ground truth on HELD-OUT targets (not used to build Lite). Score each answer correct / partly / wrong. |
| 2 | Efficiency | Tool calls, bytes and estimated tokens per correct answer. |
| 3 | Evidence quality | Each answer carries tool, version, input hash, command, and stated limitations or partial/unknown flags. |
| 4 | Robustness | Malformed, truncated, stripped, optimized, large, obfuscated inputs: clear result or clear error, no hang, no orphaned processes. |
| 5 | Unique capabilities | Capabilities REA has that Lite lacks, each classified needed / not needed for wave 1. |
| 6 | Safety | Read-only, no execution of targets, supervised child processes with timeouts and cleanup. |

## Verdict rules, per area

- **REPLACE** (use Lite or plain tools instead of REA's module) only if ALL hold:
  1. Lite's correctness is at least REA's on the held-out set (no question that REA answers
     correctly and Lite does not, unless the gap is fixed in the same area with small
     work and re-measured).
  2. Lite's cost per correct answer is no worse than REA's.
  3. Lite meets the evidence-quality bar (dimension 3) in full.
  4. Lite is not worse on robustness (dimension 4) or safety (dimension 6).
  5. The unique-capability ledger has no "needed" capability left uncovered.
- **KEEP REA** for the area if any rule above fails and the failure is not cheap to fix.
- **HYBRID** where Lite wins on some tools and REA on others: replace per tool, not per area.
- A tool is **DROPPED** only if it is out of wave-1 scope AND its removal is verified to
  build (prune spike), or it duplicates a better tool with evidence.

## Whole-plan gate (the "build it ourselves" decision)

We proceed with "vendor, understand, then replace" only if:
1. At least the areas that carry most wave-1 value (native, managed) come out REPLACE or
   HYBRID without losing power, OR the platform value (sessions, evidence, budgets,
   supervision) alone justifies owning it.
2. Adding a provider to the vendored core is feasible at reasonable cost (provider spike).
3. Cutting an out-of-scope area builds cleanly at reasonable cost (prune spike).
4. Wave-1 categories REA does not cover have at least one viable, licensable, wrappable tool.
5. The red-team review finds no blocking problem (legal, security, operations).

If the evidence says our way loses power, the decision is: **keep REA's analyzers, own and
document the platform around them, add wrappers beside them.** No rewrite for its own sake.

## Rules for the evaluators

- Held-out targets and ground truth are created by a separate agent; Lite builders must not
  read them.
- Same questions, same budget, same operator conditions for REA and Lite.
- Record failures and surprises, including ones that favour REA.
- Anything not run is stated as not run.
