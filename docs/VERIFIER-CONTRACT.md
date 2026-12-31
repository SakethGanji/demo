# Verifier contract (pluggable behaviour checkers)

A verifier decides, case by case, whether the rewrite behaved like the original. Any executable in any language can be one. The gate accepts a verifier's reports only after the verifier is **qualified**. Code: `lite/lite/verifiers.py`; examples: `lite/lite/verifier_stub.py` (standalone, stdlib only), `lite/lite/verifier_difftest.py` (built-in sandboxed difftest); checker: `lite/lite/verifier_check.py`.

## Invocation
```
VERIFIER --original ORIG_SPEC.json --rewrite REWRITE_SPEC.json --cases CASES.json --out REPORT.json
```
Exit codes: `0` report written (divergences are NOT an error), `2` bad usage/spec, `3` unsupported spec kind, anything else = failure (the unit gets no report).

### SPEC (how to start/reach one side)
```json
{"kind":"cli",  "command":["prog","arg"], "cwd":"/abs/dir", "env_names":["APP_HOME"]}
{"kind":"http", "start":["prog","--port","18081"], "url":"http://127.0.0.1:18081", "cwd":"/abs/dir", "env_names":[]}
{"kind":"other","description":"anything the verifier understands (browser URL + login flow, mobile build, ...)"}
```
`env_names` lists variable NAMES the verifier may read from its environment. Values are never in a SPEC (`env` with values is rejected). The runner passes a minimal environment (PATH, HOME, LANG, PYTHONPATH of Lite, plus the named variables).

### CASES
`{"cases":[{"id":"unique string", ...verifier-specific fields}]}`. The stub uses `{"id","argv":[..],"stdin":""}` for cli and `{"id","method","path","body"}` for http. A UI/E2E tester defines its own fields (steps, selectors, ...). Every case id must come back in the report; nothing may be invented or dropped.

### REPORT.json (difftest report schema, `schema: 1`)
| field | rule |
|---|---|
| `tool` | `{name, version, sha256}`; sha256 of the verifier's own code (see `verifiers.tool_info`). Qualification is bound to all three |
| `cases` | `[{id, verdict, classes?, reason?, fields?}]`, verdict one of `EXACT`, `NORMALISED_EQUAL`, `DIVERGENT`, `UNRESOLVED` |
| `counts`, `total`, `reproduced` | counts must equal the tally of `cases`; `total = len(cases)`; `reproduced = EXACT + NORMALISED_EQUAL` |
| `statement` | headline; if it mentions equivalence it must say "not a proof of equivalence". `claims_equivalence: true` is rejected |
| `not_covered` | non-empty list: what was NOT checked |
| `sandbox` | `{isolated: bool, audit: ...}`; say honestly if the original ran unsandboxed (`isolated:false`); the final report repeats it |
| `inputs` | `{original_sha256, rewrite_sha256, cases_sha256}` of the exact files given (binds the report to its inputs) |
| `divergence_classes` | optional `{class: count}` |

UNRESOLVED means "could not decide" (flaky original, crashed tool). It is never counted as reproduced.

## Registry: `conversion/verifiers.json` (committed; read by the gate from `main`)
```json
{"version":1,
 "verifiers":{"difftest":{"cmd":["{python}","-m","lite.verifier_difftest"],"kinds":["cli"],"stacks":["*"],"description":"..."},
              "ui-e2e":  {"cmd":["/opt/skydev/skydev-verify"],"kinds":["http"],"stacks":["java-21"]}},
 "default_require":["difftest"],
 "rules":[{"when":{"risk":["money","auth"]},"require":["difftest","ui-e2e"]}],
 "qualified":{"difftest":{"passed":true,"tool":{"name":"difftest","version":"1","sha256":"..."},"probes":[...]}}}
```
`cmd` is the argv prefix (`{python}` = the Lite interpreter); the four flags are appended. `default_require` plus any matching `rules` (by unit risk tag or target stack) give the verifiers **required** for a unit. Use `convert start --registry FILE` to start from your own registry (`--verifier NAME...` overrides `default_require`).

## Qualification (`python -m lite.verifier_check`)
```
python -m lite.verifier_check --cmd '["/path/to/my-verifier"]' --kinds cli,http          # one-off, exit 0 = qualified
python -m lite.verifier_check --registry REPO/conversion/verifiers.json --name ui-e2e --write
```
For every kind the verifier declares: (1) the report must conform to the schema and the input hashes must match; (2) a known-EQUAL pair (built-in probe app, fee rule `amount >= 1000 -> amount // 100`) must not DIVERGE and must decide something; (3) a seeded-WRONG pair (`>` instead of `>=`, differs at amount 1000) must DIVERGE. A verifier that says EXACT to everything, flags everything, writes a malformed report or claims equivalence is rejected. `convert start` runs this for every required verifier and records the result in the registry and PLAN.md; `approve-plan` is refused while a required verifier is unqualified.

The probe app serves both kinds: cli (`verifier_probe_app.py cli AMOUNT`) and http (`verifier_probe_app.py serve PORT`, `GET /fee?amount=N`). A verifier for another kind (browser UI) must expose its probe through one of these, e.g. a tiny page that calls the HTTP endpoint, and declare `"kinds":["http"]`.

## What the gate requires (`convgate.gate`, only when the registry exists on `main`)
- every attached report is schema-valid;
- every report comes from a registered, QUALIFIED verifier: report `tool` name+version+sha256 equal the qualification record, and the state `kind` of the report equals the verifier name. The registry is read from `main`, never from the unit branch, so a worker cannot qualify itself;
- at least one qualified report, and every verifier required for the unit has one;
- ALL reports pass the existing threshold/classification rules (one failing verifier fails the unit).

## Minimal JSON-over-CLI example
```
$ cat o.json  {"kind":"cli","command":["python3","legacy_fee.py"]}
$ cat r.json  {"kind":"cli","command":["python3","new_fee.py"]}
$ cat c.json  {"cases":[{"id":"fee-1000","argv":["1000"]},{"id":"fee-999","argv":["999"]}]}
$ python3 lite/lite/verifier_stub.py --original o.json --rewrite r.json --cases c.json --out rep.json; echo $?
0
$ python -m lite.verifiers validate rep.json
report conforms to the verifier report schema
```
Worker-side use inside a conversion repo: `python -m lite.verifiers run --repo . --unit u001 --original O --rewrite R --cases C --out work/rep` runs every verifier required for the unit and prints the report paths; commit each with `conv_advance --report P --kind NAME`.

## Limits
Qualification proves a verifier can tell one seeded bug from equality on a toy app; it does not prove it is good on your application. The tool hash binds a report to a verifier build, not to a trusted build. The built-in difftest adapter supports cli only (rewrite is a command run through a generated wrapper inside the sandbox). UI/E2E coverage exists only if a verifier for it is registered, qualified and required.
