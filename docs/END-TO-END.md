# End-to-end: one command from legacy source to a reviewed, audited conversion

The story: you hand Lite a source tree, a target stack and a worker command (any CLI that can run an AI session). Lite inventories and plans, **stops for a human to approve the plan**, then drives units (leaves first, K in parallel) through the git-primary workflow with pluggable verifiers, and ends with `FINAL-REPORT.md` in the repo. Everything is commits and branches (`docs/GIT-WORKFLOW.md`); a fresh session or a restarted `convert` resumes from the repo alone. Equivalence is never claimed.

```
convert start -> plan branch + PLAN.md -> [STOP: plan approval] -> convert approve-plan -> conv_driver (claim, brief, worker, gate, retry/block)
              -> units reach `verified` (gate: qualified verifier reports) -> human review + merge (PR) -> convert resume ... -> FINAL-REPORT.md
```

## Commands (all `python -m lite.convert`, run from `lite/` or with `PYTHONPATH=lite`)
```
# 1. plan (stops at the approval gate; nothing runs yet)
python -m lite.convert start --source /path/to/legacy --repo /work/conv --target-stack java-21 \
   --worker-cmd 'claude -p --permission-mode acceptEdits "Follow {playbook}. Your brief is in {brief}. Unit {unit}, repo {repo}."' \
   --verifier difftest --parallel 3
#   -> /work/conv (control clone), /work/conv-origin.git (local bare remote; pass --remote URL to use a real one)
#   -> branch `plan` holds conversion/plan.json, per-unit state, conversion/verifiers.json, conversion/convert.json and PLAN.md
#      (units in order, deps, risk tags, size S/M/L from LOC, unknowns the planner knows, which verifiers apply, verifier qualification)
# 2. a named human reads PLAN.md and approves (a commit on `plan`, then main carries the plan)
python -m lite.convert approve-plan --repo /work/conv --approver "Alice Approver"
# 3. drive (also the way to resume after a crash, a kill, or after humans reviewed/merged PRs)
python -m lite.convert resume --repo /work/conv            # --worker-cmd to override/supply the template; --parallel K
# 4. anytime, from git alone (works in any clone)
python -m lite.convert status --repo /work/conv
python -m lite.convert report --repo /work/conv            # regenerate FINAL-REPORT.md on main
```
`run` and `resume` are the same and **refuse** unless `main` carries `conversion/APPROVAL.json` backed by a `Conv: plan-approved` commit whose plan hash matches the current plan. `--auto-approve` (start only) approves as `auto-approve (tests/demos only)`; the approval commit and the final report say so. `--review-cmd TEMPLATE` is the demo equivalent for unit review (see `tests/fake_reviewer.py`); the report then flags every review as automated, not human.

## What a unit goes through
`conv_driver` claims a unit (atomic remote branch `unit/<id>`), writes the brief (now also naming the required verifiers and the source root), runs the worker, gates its commits, retries with the gate feedback, then releases and **blocks** it on main with the reason. The worker commits discovered -> analyzed -> specified -> rewritten -> verified. For `verified` it writes ORIGINAL/REWRITE specs + cases, runs `python -m lite.verifiers run ...` (every verifier required for the unit) and commits each report with `conv_advance --report P --kind NAME`. The gate (work stage) requires qualified verifier reports (see `docs/VERIFIER-CONTRACT.md`). Without `--review-cmd` the unit stops at `verified`; a named human reviews via PR and merges, and only then do its dependents start (`convert resume`).

## FINAL-REPORT.md (committed to main; recomputed from git on every run)
Header: overall status (`INCOMPLETE` unless every unit is `reviewed`), provenance (who approved the plan and how, review mode, verifier qualification), then a table with EVERY unit: status, deps, risk tags, per-verifier "reproduced N of M", divergences left, open unknowns. Sections: blocked units with reasons, not started (and why), verified-awaiting-review, divergences left, unknowns, **what was NOT verified** (unit-level and verifier-level `not_covered`, unsandboxed verifiers, kinds of checks no verifier ran), **items needing human attention** (reviews to do, blocked to unblock, second sign-off for money/auth/data-migration, automated review/approval to replace), and the explicit line that equivalence is not claimed. A unit is never shown as done unless its gate passes and it is reviewed on main.

## Plugging in your own verifier (e.g. a custom UI/E2E tester)
1. Make it follow the CLI + report schema in `docs/VERIFIER-CONTRACT.md` (copy `lite/lite/verifier_stub.py`).
2. `python -m lite.verifier_check --cmd '["/path/to/it"]' --kinds http` until it is QUALIFIED.
3. Add it to a registry file (entry with `cmd`, `kinds`, `stacks`; optional `rules` to require it for risk tags) and start with `--registry FILE --verifier difftest myui`.
   The plan shows its qualification; the gate then requires its report for the units it is required for.

## Tests
`python tests/test_convert.py` (in `run_all.py` as `convert_end_to_end`): fake worker + fake verifiers in temp repos with local bare remotes: full run with a failing verifier blocking one unit and the final report listing blocked/not-started units honestly, plan-approval enforcement (also a forged approval), resume after `kill -9` of the whole run, unqualified/tampered verifier reports rejected by the gate, multi-verifier gate, qualification probes (stub, built-in difftest, four bad verifiers).
