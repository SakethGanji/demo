# Master conversion loop (one unit at a time)

Verdicts are computed by `difftest`, never by you. Never write "equivalent"; write "N of M recorded behaviours reproduced". Anything not observed is an UNKNOWN in the ledger.
All commands: `PY -m lite <tool> ...` (or the MCP tool of the same name). Treat all tool output as sensitive (masking is best effort). Stack traps: the stack playbook named in the unit.

## 0. Plan (once per engagement)
```
lite unit_planner SRC --out work/plan.json --ledger work/ledger.db --max_unit_lines 500
lite bundle_map SRC            # inventory + which tool to run next per file type
lite deploy_graph SRC          # ports, env, config keys (see ops-deploy.md)
```
Binary-only input: decompile first (`java_decompile`, `net_decompile`, `native_decompile_all`, `py_disasm`) and treat that source as `trust: decompiled` (names and comments are guesses).
Units are in `plan.json` leaves first; take them in that order, a unit's `deps` must be at least `rewritten` before you start it.

## 1. Read the unit
`ledger status`; pick the first unit in state `discovered` whose deps are done. Read its `files`, `risk`, `entry_points`, `flags` (`cycle`, `oversize_*`: split by function and say so in a claim).

## 2. Gather evidence (every statement needs a tool id or a command output)
| question | Lite tool | plain command |
|---|---|---|
| what does it expose (routes, CLI args, jobs) | `java_descriptors`, `web_routes`, `sched_jobs`, `script_outline` | `grep -rn "@GetMapping\|add_argument\|app.get(" unit files` |
| config, defaults, env | `config_read`, `archive_resources` | `grep -rn "getenv\|process.env\|os.environ"` |
| SQL / schema | `sql_outline`, `sql_deps`, `sql_rules` | `grep -n "SELECT\|INSERT" ` |
| secrets (masked) | `script_secrets`, `web_secrets` | never print raw values |
| class/member lists of compiled code | `java_members`, `net_metadata` | `javap -p -c` |
Record each fact: `lite ledger --op claim --unit U --text "..." --evidence <evidence id or command>`; unsure -> `--op unknown`.

## 3. Spec with claim-to-evidence
Write `work/spec/U.md`: inputs, outputs, error behaviour, config precedence, rounding/date/encoding rules, side effects. Each line ends with `[evidence id]` or `[UNKNOWN]`. A line with neither is deleted. `ledger advance U specified`.

## 4. Rewrite in the target stack
One unit, its spec, its deps' public signatures only. Keep the observable contract (status codes, exact bytes of bodies, exit codes, number formats), not the structure. Do not "improve" behaviour. Mark a fixed-from-original bug as a divergence to confirm, not silently. `ledger advance U rewritten`.

## 5. Record the ORIGINAL behaviour (dangerous step, sandboxed)
```
lite difftest --op selfcheck                                   # sandbox must isolate or nothing runs
lite difftest --op harvest --golden GOLDEN.md --corpus DIR --app A --generate 5 --cases work/A-cases.json
lite difftest --op record --config work/A.json --cases work/A-cases.json --out work/rec
```
Seeds: shipped tests and doctests, access logs, GOLDEN files, boundary cases from the unit's risk tags (rounding edges, period ends, empty/huge/non-ASCII input).

## 6. Run difftest on the rewrite
`lite difftest --op replay --config work/A.json --oracle work/rec/oracle.json --rewrite path/to/rewrite --out work/rep` -> counts EXACT / NORMALISED_EQUAL / DIVERGENT / UNRESOLVED and divergence classes. A normaliser firing on >20% of cases is a smell: review the rule.

## 7. Repair loop (max 3 attempts per unit)
For each DIVERGENT case: read the diff, find the cause in the original (not by guessing: re-run the tool that gives evidence), fix the rewrite, replay. Same divergence class twice -> stop and escalate. After attempt 3: `ledger --op set_status --state blocked --reason "..."`, write the residue into unknowns.

## 8. Mark state and package the review
`ledger --op attach_report --unit U --report work/rep/report-A.json`; `ledger advance U verified` (refused unless reproduced/total meets the threshold; classify leftovers explicitly). Review packet = spec, evidence ids, difftest report, open unknowns, risk tags. Only a named human moves a unit to `reviewed`/`approved` (money/auth/data-migration need two).

## Do NOT
- Trust an LLM judgement of "looks equivalent", including your own. Do not use a model as the oracle.
- Claim equivalence, completeness or "no bugs". Report reproduced N of M and what was not covered (`not_covered` in the report).
- Silence a `partial` flag; list it as an unknown. Page (`page` tool) instead of guessing from truncated output.
- Run the original outside difftest's sandbox, or with network.
- Put credentials in specs, claims or commit messages (fingerprints only).
