# 91: P1 difftest + ledger (build and validation)

Date 2026-12-30. Scope: PRODUCT-PLAN P1. Code: `lite/lite/difftest/` (sandbox, driver, harvest, normalize, compare, runner, mutate, tool), `lite/lite/ledger.py`, tests `lite/tests/test_difftest.py` (36 checks, wired into `tests/run_all.py` as `difftest_p1`, registry test updated: 90 tools), validation scripts and raw results `lite/validation/p1/` (`modern2.py`, `mutation.py`, `mutation3.py`, `v3.py`, `classify.py`, `results/`; the 31 MB `out/` directory holds oracles that contain the corpus's fake placeholder credentials in recorded request headers and is git-ignored). Usage: `docs/DIFFTEST-USAGE.md`. No secrets appear in this file or in `results/` (grepped).

Size (true count): difftest 1,020 lines + ledger 185 = 1,205 source; tests 191 (+5 registry/run_all); validation scripts 258. Total about 1,660.

## 1. Sandbox: what worked on this machine

Backend `unshare -r -n -m -p --fork --mount-proc` (user, net, mount, pid namespaces; `-r` maps uid 0), then `_boot.py` (pid 1 of the namespace): brings `lo` up with an ioctl (no `ip` binary here), `mount --make-rprivate /`, `remount,bind,ro` on every mount except `/proc` (the single-call `--bind -o ro` problem from plan D does not arise: remounting `/` and each mount read-only after bind works), tmpfs 256 MB on `/tmp` (hides the host `/tmp`: apps and rewrites must live elsewhere), scrubbed environment (PATH, HOME=/tmp/home, TZ=UTC, LANG=C.UTF-8, no inherited variables), rlimits CPU, FSIZE (2 GB), NOFILE, CORE=0, AS only when configured (a JVM or dotnet cannot run under an address-space limit), `SIGXFSZ` ignored (dotnet probes huge sparse files; with the default action it died with signal 25 and the harness reported the original as UNRESOLVED "killed by signal": a real finding, fixed), `PR_SET_PDEATHSIG` so that killing the launcher kills the whole namespace.
Fail closed: the first `run()` triggers `selfcheck()`, a canary executed inside the sandbox: a listener on the HOST loopback must be unreachable, 1.1.1.1:53 and 8.8.8.8:53 unreachable ("Network is unreachable"), writing under `/` fails (EROFS), `/tmp` writable, `getpid()==1`, own loopback connect works. A deliberately weakened sandbox (no `-n`) makes the canary connect and the check fail, and `run()` then refuses (tested). Audit log: JSONL, hash-chained, per run: argv, limits, flags, exit, timeout, wall, output size, canary state.
Not available/used: bwrap, podman, cgroups (no delegation), seccomp, strace audit (design item, not built), time namespace for wall clock.
Process hygiene: a wall-clock overrun kills the process group; an orphan scare during validation (gunicorn workers left by a `pkill` of the host script before PDEATHSIG existed) was cleaned by pid and is now covered by a test ("no orphans").
ps: 86 processes before, 88 after the final run; none of java, dotnet, node, php, gunicorn, fxd, unshare left; no server of mine is running.

## 2. V1: replay of the 8 modern2 apps

Cases: golden command blocks expanded by bash with shim programs (curl/java/dotnet/php/node log argv and do nothing; a DEBUG trap skips any command that is not a shim; tested with a payload script that did not run). app6 (binary frames) cases are built from the golden client's frames: 16 cumulative sessions plus 2 (new connection, bad magic). app8 has no code interface (spec only): 0 cases, as in 89. Originals recorded twice in fresh sandboxes (flake detector): 0 UNRESOLVED.
Cross-check: the recorded original bodies/stdout equal the golden files for all 7 apps (http: bodies equal the golden non-empty lines; cli: each recorded stdout occurs in the golden text).

| rewrite set | reproduced | notes |
|---|---|---|
| Lite-run K1-K4 | **128/128** (app1 20, app2 15, app3 16, app4 17, app5 16, app6 18, app7 26) | all EXACT or NORMALISED_EQUAL (only trailing newline/CRLF rules configured) |
| baseline B1 | **124/128** | 4 DIVERGENT in app2: `withheld=0` vs `0.00` (cases 001, 002, 006, 007), class `stdout_numeric_value`: the failures named in 89/90 |
| baseline B2 | **128/128** | |

Disagreement with the independent scorer (validation 90): 90 reports B2 127/128 and says 128 "if connection state is reset between connections". difftest resets the module before every bytes case (each case is a fresh connection), so it lands on the 128 branch; this is a harness-definition difference, not a rewrite difference. Everything else agrees with 89 (Lite 128/128) and 90 (B1 124). status codes are also compared for http apps and matched. The report text never says "equivalent": "128 of 128 recorded behaviours reproduced ... not a proof".

### Finding beyond the golden set: the generator exposes real divergences of the 128/128 rewrites
Round-3 control (unmutated K rewrite against golden + boundary + structural cases, 232 to 2,900 cases per app): app3 0 and app4 0 and app6 0 not reproduced; app5 3; app1 103 (class `body_empty_vs_nonempty`: POST/PUT/DELETE and unknown paths, the servlet returns an error page body, the rewrite an empty body); app2 65 (missing-argument and extra-argument paths: stdout empty vs non-empty, exit code); app7 137 (exit code 255 and fatal-error output of the PHP original versus the rewrite interface that returns (500, "") and exit 0: partly an adapter limit, since `request()` cannot express a PHP fatal). So golden-only 128/128 hides error-path divergence in 4 of 7 apps; this is the practical value of the generator.

## 3. V2: mutation test of the harness

AST mutator (`difftest/mutate.py`): arithmetic, comparison flips, and/or, constants (int +-1, float +-0.01, numeric string +1, other string suffix), rounding-mode swap, branch negated, branch body removed, return value to None. 130 sampled mutants per app (seeded), 910 total, all of the Lite-run K rewrites. A mutant counts as killed only if a case DIVERGES that the unmutated rewrite reproduces (controls above excluded).

| round | oracle | killed | rate |
|---|---|---|---|
| 1 | golden cases only | 611/910 | 67.1% |
| 2 | + boundary generator (+-1/0.01, x10, 0, -1, huge, non-numeric, empty, 300 chars, dates +-1 day/leap/invalid), 8 per seed | 637/910 | 70.0% |
| 3 | + structural generator (other HTTP methods, unknown path, dropped/duplicated parameters, constants taken from the rewrite source with +-0.01, date sweep over 2026 + leap days, usage/missing-argument variants) and for app6 a protocol-aware frame grid | **698/910** | **76.7%** |

Per app after round 3 (killed/mutants): app1 111/130, app2 98, app3 89, app4 115, app5 102, app6 85, app7 98. **The target (>= 95% of non-equivalent mutants) is NOT met.** 212 survivors; I did not prove any survivor equivalent. Classification of survivors by what kept them alive (heuristic on the source line, `results/v2-classification.txt`):

| count | cause | what the generator should add |
|---|---|---|
| 22 | app6 `run(argv)` wrapper of the rewrite; the harness drives `handle_stream`, so this code is not the original's surface (equivalent under this adapter) | original daemon CLI variants (`-c` other conf, `-p`, missing value) as cases |
| 31 | app3 numeric/time string forms (hex, binary, octal, exponent, tz offsets, fractional seconds, 24:00) | string-form generator per declared numeric/date parameter; Lite constants of the original as seeds |
| 28 | input-file parsing (screen.dsl rules, fxd.conf, GL extract records) | file-content mutation cases (new rule lines, comments, CRLF, bad trailer, zoned-digit variants) |
| 13 | data-table and threshold constants (holiday lists, wire table, FX, segment limits) not reached | enumerate table keys from the spec; full date sweep per date parameter (done for 2026, which killed most holiday mutants in app4) |
| 13 | error text, usage and exit paths on stderr (stderr not compared; some error bodies unreachable) | compare stderr as an option; more error-path cases |
| 105 | unclassified: single-parameter boundaries such as `dti > cap`, `net < 0`, `d > WH_MIN` need two or more parameters at a boundary together; initial values (`j = 0`) are probably equivalent | multi-parameter boundary search (pairwise grid around spec constants), then manual equivalence review of what is left |

Conclusion: with golden cases alone the harness catches two thirds of single-edit defects; with the generators written here, three quarters. It is not yet a 95% harness; kill rate must be quoted beside any "N of M reproduced" (as the plan requires). The mutation harness itself is cheap (about 2 minutes per app) and should run in CI on every generator change.

## 4. V3: determinism
Two complete independent runs (fresh sandboxes, new oracles, golden record + replay of K and B1 over the 7 apps): identical oracle ids and identical verdict digests (`results/v3.log`: "V3 identical: True"). Bug found and fixed on the way: the content address included per-case timings; they are now recorded but excluded from the hash. HTTP `Date`/`Server` headers are dropped from recorded headers.

## 5. Ledger
SQLite, units with a state machine (only the next state is allowed), claims with mandatory evidence, unknown registry, hash-chained events (tamper and deletion detected, tested), `verified` needs an attached difftest report whose reproduced/total >= threshold and no unclassified DIVERGENT/UNRESOLVED, `reviewed`/`approved` need a named reviewer, `approved` needs a prior review, no open unknowns, and a second distinct signer for money/auth/data-migration risk tags, `blocked`/`waived` need reasons (waived a name). Not built: spec-claim checker, packet-hash invalidation of reviews, build-exit check for `rewritten`.

## 6. Open problems
1. Kill rate 76.7%, target 95%: add the generators listed in section 3 and a manual equivalence review.
2. Adapters: no DB/file state diff, no stderr/headers compare by default, no frozen clock, HEAD/OPTIONS not modelled, library (non-HTTP/CLI) interface missing; bytes adapter reads until 0.5 s of silence (slow, protocol-agnostic).
3. The rewrite is sandboxed too, but its module path must be readable from inside (not under `/tmp`).
4. `unshare` needs user namespaces: on the bank's OpenShift this is the open question in the product plan (option b, deny-all pod, is untested).
5. Constants for the generator were taken from the rewrite under test; in production take them from the spec/Lite output of the original, otherwise a rewrite with a wrong constant steers the generator away from the right boundary.
6. Oracle files hold raw case inputs (including fake credentials of the corpus): treat them as sensitive; reports are masked with the shared masking module (best effort).
