# Git-primary conversion workflow (Lite POC)

Git commits, branches and PRs are the source of truth for conversion state and audit. The SQLite ledger is a derived cache: `conv_rebuild` rebuilds it from the repo and checks it against `git log`. Many sessions can work in parallel; a fresh session resumes from the repo alone.

## Layout (in the target conversion repo)
```
conversion/plan.json                          unit_planner output
conversion/units/<id>/state.json              state, deps, risk, evidence refs, unknowns, reports (+sha256), reviewer, checklist, history
conversion/units/<id>/spec/  reports/  claim.json
```
One commit per state transition, trailers `Unit:`, `State:`, `Report:` (`path sha256:... N/M`), `Reviewer:`. Branch `unit/<id>` = the claim and the PR head. A unit counts as MERGED when `main` holds it as `reviewed`/`approved` (or waived). Merge PRs with a merge commit or rebase (squash drops the trailers).

## Tools (all `python -m lite <tool> ...`, same names over MCP)
| tool | use |
|---|---|
| `conv_init --repo R --src SRC [--remote BARE]` | plan + one state.json per unit, committed and pushed |
| `conv_next --repo CLONE [--owner O]` | next unit: deps merged, unclaimed (or stale / own = resume), not blocked, leaves first |
| `conv_claim --repo CLONE --unit U --owner O [--ttl S]` | atomic claim = push of new ref `unit/U` (expect-absent lease); stale claims (tip older than ttl) are taken over |
| `conv_brief --repo CLONE --unit U --out F` | worker brief: files, deps, risks, playbook, difftest + transition commands |
| `conv_advance --repo CLONE --unit U --to STATE [--report F --claim T --evidence ID --unknown T --reviewer N --check all --push true]` | ONE commit per transition; refused unless the ledger rules hold (verified needs a report at threshold, reviewed needs a named reviewer, ...) |
| `conv_gate --repo CLONE --unit U [--stage work\|merge --threshold 1.0]`; CI: `python -m lite.convgate` (exit 1) | report exists + hash (file, state, commit trailer), reproduced >= threshold with leftovers listed as unknowns, no secret-shaped values in files changed vs main, checklist complete, named reviewer different from the rewrite author, deps merged, log consistent |
| `conv_pr --repo CLONE --unit U --out F` | PR title/body (dry run). Real creation: `--create true --github_repo OWNER/NAME` AND env `CONV_ALLOWED_GITHUB_REPO=OWNER/NAME`; `gh api` REST only. Never run in tests |
| `conv_release --repo CLONE --unit U [--block true --reason R]` | drop a claim; block records `State: blocked` on main |
| `conv_rebuild --repo CLONE --ledger DB [--replace true]` | ledger from git (main + remote `unit/*`); reports hand edits, forged trailers, changed reports, uncommitted edits |
| `conv_driver --remote BARE --worker TEMPLATE --workdir D --owner O [--parallel K --max_units N --retries N --timeout S --merge none\|local --review_cmd T]` | the loop; progress table; resume = rerun with the same owner |

Worker template placeholders: `{unit} {brief} {repo} {playbook} {owner}` (shlex-split, no shell; env `CONV_UNIT CONV_BRIEF CONV_REPO CONV_PYTHON` too). Any CLI works; the brief tells it to follow `lite/playbooks/loop.md`. Driver stops each unit at `verified` + pushed branch (open the PR, human reviews, merge). `--merge local --review_cmd` exist only for local demos/tests.

CI template (inactive): `lite/deploy/ci/conv-gate.yml`.

## Demo (temp repos, local bare remote, fake worker, no network)
```
cd /home/user/demo/lite && bash tests/demo_git_workflow.sh
```
It generates a tiny app, runs `conv_init --src`, `conv_next`, `conv_driver` (parallel 2, fake worker, fake reviewer, local merge), shows the git-log audit trail, the PR dry run, the gate, `conv_rebuild`, and a detected hand edit. Fake worker/reviewer: `tests/fake_worker.py`, `tests/fake_reviewer.py`. Tests: `tests/test_conv.py` (60 checks).

## Not done / caveats
Real parallel Claude sessions; real PR creation; branch protection wiring; the worker's real difftest runs (the fake worker writes a report in the real format, nothing is executed); heartbeat for long workers (a claim is stale when the branch tip is older than ttl, so workers must push); concurrent pushes to main by block/merge are retried 4x only.
