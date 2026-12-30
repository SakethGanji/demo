# 98 - git-primary conversion workflow (POC)

Owner decision: git (commits/branches/PRs) is primary for conversion state and audit; the SQLite ledger is a derived, rebuildable cache.
Built under `lite/lite/`: `convrepo.py` (layout, transitions, claims, next, rebuild), `convgate.py` (gate, PR packet, brief), `convdriver.py` (driver); 10 registry tools (`conv_*`), `deploy/ci/conv-gate.yml` (inactive template), usage in `docs/GIT-WORKFLOW.md`.

## Tests (`tests/test_conv.py`, wired into run_all as `conv_workflow`): 60 PASS, 0 FAIL, ~42 s
Local temp repos + local bare remote only; secrets generated at run time; PR creation never attempted (refusal paths tested).
- claim race: two clients, one push wins (`--force-with-lease=ref:` expect-absent), loser left clean; third claim refused; stale claim (ttl) taken over.
- ordering: only leaves eligible; verified/reviewed-but-unmerged units do not release dependents; after merge b and c, then d; claim refuses unmerged deps.
- gate fails for: missing report, report hash tampered (file vs state vs commit trailer), secret-shaped value in a changed file (value never echoed), no reviewer, reviewer == rewrite author, incomplete checklist, ratio below threshold, unmerged dependency; passes on the full valid path.
- rebuild-from-git: clean repo reproduces ledger states (including in-progress units from remote `unit/*` branches); detects uncommitted hand edit, committed edit without trailers, forged trailer with skipped states, report changed after its transition.
- PR dry run: body has N of M, divergences left, unknowns, risk tags, checklist, spec/evidence links, "Equivalence is NOT claimed"; create refused without operator allow-list.
- driver: 4-unit diamond merged in dependency order with parallel=2 and the result is audit-clean in git; no-report worker -> retried then blocked on main (dependents never started); run-time secret leak -> blocked; max_units; resume after `kill -9` of driver and worker (same owner, new workdir): finishes with exactly one `analyzed` commit.

## Demo transcript summary (`bash tests/demo_git_workflow.sh`)
Generated 4-file python app -> `conv_init --src` (planner: 2 units, u002 depends on u001) -> `conv_next` = u001 only -> `conv_driver --parallel 2 --merge local` with fake worker/reviewer: u001 then u002 claimed, each 5 transition commits + reviewer commit, merged; table shows both `reviewed`. `git log` shows `demo-driver` for claim/analyzed/specified/rewritten/verified and `Pat Reviewer` for reviewed. PR dry run title `conv(u001): ... - 3 of 3 recorded behaviours reproduced`. Gate at main PASS. `conv_rebuild` OK (2 units, 0 problems); after editing a state.json by hand the rebuild reports the uncommitted edit.

## Untested / open
Real parallel Claude sessions (parallelism tested with threads and a fake worker); real GitHub PR creation and branch protection; real difftest inside the loop (fake report in the real format); no heartbeat for workers that do not push; squash merges lose trailers (documented, CI template notes it).
