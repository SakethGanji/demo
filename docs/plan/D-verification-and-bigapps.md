# Plan D: behavioural verification harness and big-app trial

Date 2026-12-30. Author role: systems architect. Status: design plus reachability probe; nothing in the harness is built yet. Facts below are labelled **checked** (run on this machine today), **from repo docs** (cited), or **estimate/unverified** (from memory or reasoning; confirm before relying on it).

Inputs read: `docs/SECURITY-DESIGN.md` (sections 0, 1, 3), `docs/POWER-EVALUATION.md` (section 3, gap 1: verification is "certain" value, 1,500-2,500 lines, "thin differential harness, not a port"), `validation/89` (Lite 92.0% facts, 128/128 golden vectors replayed), `validation/90` (plain agents match Lite on recall and vectors: the differentiator must come from somewhere else, and verification is the best candidate), `/home/user/eval/modern2/run1/INTERFACE.md` and `truth/GOLDEN/*.md` + `truth/mkgolden.sh`.

## 0. Why this is the product's missing half

Today the only behavioural evidence is hand-built golden vectors: `mkgolden.sh` wraps a command list and its captured output into a Markdown file per app (136 lines across 8 apps), replayed by a scorer through the `INTERFACE.md` contract (`reset()` + `request(method, target, body, headers) -> (status, body)` for services; `run(argv, stdin, cwd) -> (exit, stdout)` for CLIs; app6 through a connection-stream function). That contract is good: it is the seed for the harness's rewrite-side adapter. What is missing: (a) automatic input generation, (b) normalisation, (c) typed diffs, (d) coverage of what the vectors exercise, (e) a repeatable loop. A plain Claude session (validation/90) already reaches about the same recall; a conversion that comes with a machine-checked differential report is what a bank auditor cannot get from a chat session.

## 1. Verification harness design ("difftest")

### 1.1 Machine facts (checked 2026-12-30)

| Capability | Result |
|---|---|
| `unshare` | present; `unshare -Urmn` works as unprivileged-looking root (uid_map `0 0 1`); mount of tmpfs works; `--pid --fork --mount-proc` works; outbound connect from `unshare -Urn` fails ("Network is unreachable"), only `lo` in `/proc/net/dev` (note: `/sys/class/net` still lists host NICs because sysfs is not remounted; do not use it as the test) |
| `bwrap`, `firejail`, `podman` | not installed |
| `docker` | CLI present, no daemon (`/var/run/docker.sock` missing): unusable here |
| `strace` | present (useful for the "did the original touch the network/FS outside the sandbox" audit) |
| Runtimes | Java 21, Maven 3.9.11, Gradle 8.14.3, dotnet SDK **8.0.134 only**, Node 22, Python 3.13, PHP 8.3 + composer, Go 1.24, Rust/cargo |
| DB servers | PostgreSQL **16.15 server binaries** under `/usr/lib/postgresql/16/bin` (initdb, pg_ctl), `psql`, `redis-server`; no MariaDB/MySQL; no sqlite3 CLI (Python `sqlite3` module is enough); H2/Derby via Maven jars |
| Other | 4 CPUs, 16 GB RAM, 8.6 GB free disk (tight: see 4.5), no `hypothesis` (pip-installable: pypi reachable), no `faketime` |

Consequence: the sandbox is `unshare` only (user + mount + net + pid + ipc + uts namespaces, plus rlimits and a wall-clock supervisor), which is exactly what `lite/wrapfw.py` and `lite/sup.py` already do for analysers. On a bank deployment host prefer bubblewrap or rootless podman (not here), but the harness must not depend on them: define a `Sandbox` interface with `unshare`, `bwrap`, `podman` backends and pick by availability. Docker-in-CI is the bank's likely production choice; the design keeps it pluggable.

### 1.2 Components

```
 corpus/                     difftest/
  legacy app (built)  ──►  sandbox.py     run original / rewrite under namespaces+rlimits
  rewrite             ──►  adapters/      http.py cli.py lib.py sproc.py job.py   (one per app type)
  seeds (tests,       ──►  inputs/        harvest.py gen_boundary.py gen_prop.py mutate.py
   traffic, spec)          normalize.py   rule set per field (time, id, order, float, encoding)
                           compare.py     exact | normalised | tolerance | state-diff, typed verdicts
                           state.py       DB/file setup, snapshot, reset
                           report.py      JSON + Markdown verdict with evidence, coverage, unresolved
                           loop.py        rewrite -> verify -> diff report -> fix queue
```

Everything is a plain file format (JSONL "trace" records), so the original run and the rewrite run are decoupled: record once on the original (the dangerous step), replay many times against rewrites (safe, fast). That split is the central safety and speed decision.

**Trace record (one per case):**
```json
{"id":"c0172","adapter":"http","setup":"s3","input":{"method":"POST","target":"/xfer","headers":{...},"body":"..."},
 "clock":"2024-03-01T12:00:00Z","seed":1729,
 "out":{"status":200,"headers":{...},"body":"...","exit":null,"stdout":null,"stderr":null,
        "db_after":{"account":[...]},"files_after":{"out.csv":"sha256:..."}},
 "provenance":"harvested:test/XferTest#m4 | recorded | gen:boundary(amount) | mut:c0099/3"}
```

### 1.3 Sandbox for running the original

Layered, strongest-available-first. Ordering below is also the build order.

| Control | Mechanism here (checked works) | Stronger on bank host |
|---|---|---|
| No network | `unshare -n` (loopback only; the harness starts the app and its client inside the same netns so they talk over `lo`) | same, plus egress firewall at the host |
| Read-only FS | `unshare -m` then bind-mount the app tree read-only (`mount --bind` then remount `ro`; note a plain `--bind -o ro` single call failed on `/` in the test, so use bind then `remount,bind,ro` per subtree, or an overlay with a tmpfs upper dir) and a fresh tmpfs for `/tmp`, `HOME`, work dir | bwrap `--ro-bind`, podman `--read-only` |
| No real data | Run only from a build artifact copy; environment scrubbed (`env -i` plus explicit allowlist); `HOME` empty tmpfs; DB created fresh from schema plus synthetic fixtures; refuse to start if a path under a configured "production data" prefix is visible | same + separate non-prod host |
| Resource limits | `prlimit`/`resource`: CPU seconds, AS, NOFILE, NPROC, FSIZE, CORE=0; wall timeout; process-group kill; output cap (reuse `sup.py` guard) | cgroup v2 memory (not available here: sampled RSS only, as in SECURITY-DESIGN 3) |
| Time | Clock control is per runtime, not per sandbox (see 1.6); `unshare --time` (time namespace) offsets monotonic/boottime only, not wall clock | libfaketime in the image |
| Audit | `strace -f -e trace=network,execve,openat -o trace.log` in a dedicated "audit run" of each corpus case set; fail the audit if any `connect` leaves loopback or any write lands outside the allowed dirs | same, plus host audit log |
| Process model | one fresh process (or one fresh netns+process tree for services) per suite, state reset per case, never reuse a process across different apps | |

### 1.4 Getting inputs (ranked by evidence value)

1. **Shipped tests** (best): harvest assertions from the app's own test suite. For Java run the unit and integration tests against the original with a recording shim (JUnit extension that logs call, args, return, and DB diff) rather than parsing assertions. Expected output is whatever the original returns, which is what behavioural equivalence needs. Cost: highest build effort per language; do HTTP and CLI first.
2. **Recorded traffic / scenarios**: HAR or access-log replay for HTTP; shell session scripts for CLI; recorded in the non-production environment only (policy, section 2). The `mkgolden.sh` command files are already this.
3. **Generated from spec**: OpenAPI/WSDL/JSON-schema, CLI `--help` grammar, config rule tables from the conversion's own spec ("rule X: fee = ..., boundary 10000.01"). The spec is an LLM-derived artifact, so these generate hypotheses, never expected values. The original's answers are the oracle.
4. **Boundary-value generation**: for each numeric/string/date parameter and each rule threshold extracted by the analyser (the 38 "rule" facts in 89 are thresholds) emit min-1, min, min+1, threshold-epsilon, threshold, threshold+epsilon, 0, negative, max, overflow, empty, unicode, very long. Pure Python, about 150 lines.
5. **Property-based**: Hypothesis strategies built from the same type model, used differentially (`original(x) == rewrite(x)` over random x, with shrinking to a minimal counterexample). Hypothesis is not installed here but pip is reachable (checked: pypi).
6. **Mutation of seeds**: take every harvested case and perturb one field at a time (flip sign, swap currency, truncate, repeat, reorder multi-step flows). This is cheap and finds the "trap" class (non-monotonic fee at 10000.01, JPY divided by 100) that 89 marks as the weakest family (77% strict).

Selection policy: run all harvested cases, then spend a fixed budget (default 2,000 cases per app, 60 s) on 4-6 chosen adaptively: prefer inputs that increase coverage on the original (line/branch via JaCoCo, coverage.py, dotCover or `-fprofile`; where unavailable, fall back to distinct-output-class counting).

### 1.5 Output normalisation

A declarative rule file per app (`normalize.yml`), applied identically to both sides; each rule logs how many values it rewrote, so over-normalisation is visible in the report.

| Class | Rule | Danger to report |
|---|---|---|
| Timestamps | regex/field-path to canonical `<TS>`; or, better, freeze clock so none differ | a timestamp rule hiding a wrong timezone: also check relative order and offset when both sides emit one |
| Ids / UUIDs / tokens | replace by first-seen ordinal (`<ID1>`, `<ID2>`) so cross-references stay consistent; consistent mapping per side | collisions: assert the equality graph (which fields are equal to which) is identical |
| Ordering | sort lists marked unordered; keep order where spec says ordered; JSON object key order compared separately (INTERFACE.md asks for matching field order, so compare ordered by default and report order-only diffs as a distinct, lower-severity type) | |
| Floats / money | parse; compare as `Decimal` with scale and rounding mode; tolerance only when declared per field (`abs 0.005` for currency, relative `1e-9` for double math); format difference (`1.0` vs `1`, `1e3`) reported as FORMAT-ONLY | rounding mode (HALF_UP vs HALF_EVEN) is a real bug, so tolerance never hides a 1-cent difference on money fields |
| Encoding | decode to Unicode with declared charset, NFC-compare, compare BOM and line endings separately (CRLF vs LF = FORMAT-ONLY) | |
| Headers | allowlist compare (`Content-Type`, status, `Location`, cookies attributes); drop `Date`, `Server`, `Content-Length` after body compare | |
| Stack traces / messages | error class and code compared; message text compared exact then fuzzy (rapidfuzz-style ratio, stdlib `difflib` is enough), traces dropped | |
| Paths / hostnames / ports | map sandbox temp dirs and loopback ports to placeholders | |

### 1.6 Comparison engine and verdict types

Compare per channel: HTTP (status, selected headers, body), CLI (exit code, stdout, stderr), file outputs (per-file normalised content or hash), DB state (after-snapshot per table keyed by primary key, ignoring declared volatile columns), return values (library adapter), events (messages emitted, if captured). Result per case is one of:

`EXACT`, `NORMALISED-EQUAL` (equal after rules, lists which rules fired), `TOLERANCE-EQUAL` (within declared tolerance, shows the delta), `FORMAT-ONLY`, `ORDER-ONLY`, `DIFF` (semantic difference, shows minimal differing path), `ORIGINAL-ERROR-REWRITE-OK` / `REWRITE-ERROR-ORIGINAL-OK`, `ORIGINAL-FLAKY` (same input gave two outputs on the original: excluded from the verdict and listed), `TIMEOUT`, `NOT-REPLAYABLE` (with reason, e.g. needs an external system).

### 1.7 Nondeterminism handling

1. **Measure first**: run every case on the original twice in two fresh sandboxes. Any case whose two outputs differ after normalisation is marked flaky and the differing fields are proposed as new normalisation rules (human or LLM approves; approval is logged). This one rule removes most hand-tuning.
2. **Freeze the clock**: Java: `-Duser.timezone=UTC` plus an agent (or `libfaketime` on the bank host; not installed here) and `java.time.Clock` is rarely injectable in legacy code, so use a small `-javaagent` that redirects `System.currentTimeMillis`/`Instant.now` (about 80 lines; unverified, standard technique). Python: `freezegun`-style patch in the adapter process or `LD_PRELOAD` faketime. .NET: `TimeProvider` only if the code uses it; otherwise run under faketime. Node: `--require` shim or `sinon` fake timers. Declared fallback when none works: normalise by rule and flag the case "clock not frozen".
3. **Seed randomness**: set known env/flags (`PYTHONHASHSEED=0`, `-Djava.security.egd`, app config seeds); for apps with `Random()` calls without injection, mark the endpoints "nondeterministic by design" and compare shape and constraints only (length, charset, uniqueness).
4. **Concurrency**: serial execution per app instance; ordering of async side effects is compared as a multiset unless the spec states an order.
5. **Locale/TZ/umask**: pinned in the sandbox env (`LC_ALL=C.UTF-8`, `TZ=UTC`, `umask 022`).

### 1.8 State setup and reset

| Store | Setup | Per-case reset | Notes |
|---|---|---|---|
| SQLite | copy a template file | copy again (ms) | trivial; best default for original and rewrite |
| H2 / Derby (embedded Java) | template files/in-memory with a script | file copy or `DROP ALL OBJECTS` + reload | OFBiz default is embedded Derby; Spring/OpenMRS tests use H2 |
| PostgreSQL | **available here**: `initdb` into a tmpfs dir, start with `pg_ctl` on a unix socket/`lo`, `CREATE DATABASE x TEMPLATE tmpl` for per-suite reset (about 100-300 ms per clone, unverified) | `TEMPLATE` clone per suite, `TRUNCATE ... RESTART IDENTITY` per case, or a single transaction rolled back if the app allows | needed for Fineract, Odoo, Saleor, Bank of Anthos; keep `fsync=off`, `shared_buffers` small for 16 GB host |
| MySQL/MariaDB | not available here | | the bank may need it; defer; or run the app's `H2 MySQL mode` if supported |
| Oracle / SQL Server | not available, no container runtime | | see section 1.10 |
| Files | per-case temp dir seeded from fixtures | wipe | compare dir tree after (names + normalised content) |
| Redis | `redis-server` available here, `--save "" --appendonly no` | `FLUSHALL` | |

State handling for comparison: snapshot the DB after each case as table -> sorted rows; diff by primary key; strip declared volatile columns; for the rewrite run use the SAME schema (the conversion product must either keep the schema or provide a mapping file; a mapping file adds about 100 lines to compare).

### 1.9 Adapter model per app type

| App type | Original adapter | Rewrite adapter | Difficulty | Notes |
|---|---|---|---|---|
| HTTP service | start process in sandbox netns on a loopback port; client in same netns; `request()` contract from INTERFACE.md for the rewrite (in-process) or the same port when the rewrite is also a server (preferred for apples-to-apples: same bytes on the wire) | `request(method,target,body,headers)` | low | cookie jar/session handling: per-case fresh session unless the trace says a flow (multi-step cases keep a session id) |
| CLI / batch | `subprocess` in sandbox: argv, stdin, cwd, env; capture exit/stdout/stderr and output files | `run(argv, stdin, cwd)` | low | batch jobs: compare output files and DB after; large inputs from generators |
| Library functions | needs a call shim in the original's language: Java/Kotlin: tiny harness class loaded in the sandbox JVM that reads JSONL calls (class, method, args via Jackson) and prints returns; .NET: same via a small console host reflecting on the assembly; Python: import + call | direct import of the rewrite | medium | argument construction for complex object graphs is the hard part; limit to pure value types and DTOs; objects needing DI containers go through the HTTP/CLI front instead |
| DB stored procedures | **Possible without Oracle** for PostgreSQL (PL/pgSQL), SQLite UDF-less logic, H2 aliases; run the proc in the sandboxed local PG, snapshot tables | rewrite is app code against the same fixtures | medium | **PL/SQL, T-SQL: not runnable here** (no Oracle/SQL Server, no containers). Options: (a) recorded input/output pairs captured by the bank on a non-production Oracle (the analyser provides the capture script), replayed offline against the rewrite; (b) PL/SQL-to-PG translation as a *separate* risky step whose result is verified the same way; (c) static-only with explicit "unverified" label. Do not claim equivalence without (a). |
| Scheduled jobs | run the job entry point once under frozen clock, with fixture DB/files | rewrite's job function/CLI | low-medium | the scheduler itself (cron/Quartz) is config, verified statically by `schedule` tools; verify the trigger time arithmetic separately by property test (next-fire-time for N generated clock values) |
| UI (desktop/WebForms/JSF) | skip | skip | n/a | verify the service layer below it; mark UI "not verified" in every verdict |
| Wire protocols (app6 ISO8583-like) | TCP client in same netns, frame stream replay | `handle_stream()` | medium | already working in 89's scorer |

### 1.10 Reporting and verdict

Per app, `report.md` plus `report.json`:
1. **Verdict** (one of): `EQUIVALENT-ON-CORPUS` (0 DIFF, all unresolved explained), `DIVERGENT` (n DIFF, with the minimal reproducing case and both outputs), `INCONCLUSIVE` (coverage below threshold or too many flaky/not-replayable).
2. **Evidence block**: case counts by type and provenance, normalisation rules fired and counts, tolerance deltas, flaky list.
3. **Coverage of the original**: line and branch coverage of the original while running the corpus; and **rule coverage**: for each extracted business rule/threshold (the analyser's rule facts), which cases hit each side of it. A rule with no case is listed as "untested rule", which is the number a bank reviewer reads first. Coverage tools: JaCoCo agent (Maven central) for JVM, coverage.py for Python, `dotnet-coverage`/coverlet (NuGet) for .NET; PHP `pcov`/xdebug if available (unverified).
4. **Unresolved diffs**: grouped by root-cause key (same differing path across cases), highest-impact first, each with an LLM-writable "suspected cause" slot left empty by the harness (the harness never guesses).
5. **Reproducibility block**: hashes of original build, rewrite, corpus, normalizer file, sandbox backend, kernel, tool versions, random seeds; hash-chained audit log (Lite's evidence ids fit).
6. Honest scope line: "UI not verified; external systems stubbed; N rules untested".

### 1.11 Conversion loop integration

```
 analyse (Lite) ──► spec + rule list ──► rewrite (agent) ──► difftest run
                                                  ▲               │
                                                  │      DIVERGENT: diff report (minimal case,
                                                  │      both outputs, field path, rule id if known)
                                                  └───────────────┘   agent fixes; max N iterations;
                                                                     escalate unresolved to human
```
Rules: the agent sees the diff report and the original's *outputs* but never gets edit access to the corpus or normaliser (prevents "fix the test" cheating); each iteration re-runs the whole corpus (regression), not just the failing case; the loop terminates on EQUIVALENT-ON-CORPUS, iteration cap, or no-progress; every iteration's report is kept. Generating new probing cases from a diff (mutate around the failing input) is automatic; it is what finds the neighbouring trap.

## 2. Policy proposal: executing legacy code in a bank context

Why a policy is needed: SECURITY-DESIGN 0 and 3 state "targets are never executed". The verification harness reverses that rule for one named component. The change must be explicit, scoped and approved, not an erosion.

**Proposed rule (replace the absolute with a two-zone model):**
- **Zone A, analysis (unchanged)**: Lite and agent sessions never execute delivered artifacts. Static only.
- **Zone V, verification (new)**: execution of the original and the rewrite is allowed only inside the verification sandbox, by the harness, never by the agent directly (the agent has no shell in Zone V; it only reads reports).

**Conditions for Zone V** (all required):
1. Non-production copy only; build artifacts from the bank's release repository, hash recorded; no production host, no production credentials, no production config files.
2. Synthetic data only (generated fixtures, or masked/tokenised extracts approved by data owner). Guard: the harness refuses fixtures that match configurable PII/PAN patterns (Luhn-valid 13-19 digit numbers, IBAN, national id formats) unless an approved-masked flag is present, as defence in depth, not as the control.
3. Isolation: separate user namespace + net namespace (no network) + read-only app tree + tmpfs scratch + rlimits; run on a dedicated, disposable, non-production VM or container with no route to bank networks; no mounted secrets; DNS disabled.
4. Dependencies resolved before the run (vendored/cached), so execution needs no network. Third-party dependencies are themselves supply-chain-reviewed.
5. Audit log: who/what/when, hashes of artifact, corpus and report, sandbox backend and limits, strace network/exec audit result, outcome. Append-only, hash-chained, stored outside the sandbox and outside the agent's control.
6. Kill switch and quarantine: any sandbox escape indicator (blocked syscall class, connect attempt, write outside allowed dirs) aborts the run, marks the artifact "ran hostile behaviour", and notifies security.
7. Sign-off: security owner approves the sandbox backend and limits once per environment; the application owner approves each corpus (data classification) per app.

Residual risks to state in the policy: kernel/namespace escape (mitigate by VM boundary on the bank host, keep the kernel patched); the original may be malicious (legacy third-party binaries) so the Zone-V VM has no secrets and is rebuilt per run; side channels through the shared harness are accepted.

**The owner must decide:**
1. Approve the two-zone rule (Zone V execution allowed under conditions 1-7), or keep static-only and accept that behavioural verification is then done by the bank's own QA team using the harness's corpus format only.
2. Whose machine: bank-provided isolated non-prod VM (recommended) vs our infrastructure with synthetic-only data (fast for the pilot on open-source apps; not allowed for any real bank code).
3. Sandbox backend of record (bubblewrap/podman rootless on the bank VM vs plain `unshare` as available here) and whether a hypervisor boundary is mandatory.
4. Who approves fixtures and masking, and the acceptable data classes.
5. Required evidence for sign-off: is `EQUIVALENT-ON-CORPUS` with the rule-coverage threshold enough, or does the bank require a parallel-run period?

## 3. Prototype plan

### 3.1 Line estimates (target 1,500-2,500; estimate, Python, stdlib plus optional Hypothesis)

| Module | Lines | Contents |
|---|---|---|
| `sandbox.py` | 220 | `unshare` backend (user/mount/net/pid/ipc/uts), ro bind + tmpfs, rlimits, wall timeout, process-group kill, output cap, env scrub; backend interface; strace audit mode |
| `adapters/http.py` | 190 | spawn service in netns, wait-ready, request with cookie/session, capture; in-process rewrite adapter per INTERFACE.md |
| `adapters/cli.py` | 120 | argv/stdin/cwd/env, exit/stdout/stderr, output files tree |
| `adapters/lib.py` | 200 | Python direct; Java/.NET JSONL call shim stubs (later) |
| `inputs/harvest.py` | 150 | parse GOLDEN-style command files, HAR, access log, JUnit/pytest recorder output into trace seeds |
| `inputs/gen.py` | 280 | boundary values, property strategies (Hypothesis optional), seed mutation, adaptive budget |
| `normalize.py` | 250 | rule engine (path/regex/type rules), id canonicalisation with equality-graph check, float/Decimal, encoding, ordering; rule-fired counters |
| `compare.py` | 280 | channel comparators, verdict types, minimal diff path, tolerance, DB table diff |
| `state.py` | 180 | sqlite template/reset, files, PostgreSQL initdb/clone, redis flush |
| `flaky.py` | 80 | double-run on original, auto-propose normaliser rules |
| `report.py` | 220 | JSON + Markdown verdict, coverage/rule-coverage table, root-cause grouping, reproducibility block, hash-chained log |
| `loop.py` | 130 | iterate rewrite -> run -> report; caps; regression; agent-facing diff view |
| `cli.py` + glue | 80 | `difftest record|replay|report|mutate-check` |
| **Total** | **~2,380** | Slice 1 (below) is about 1,100 |

### 3.2 Simplest first slice (about 1,000-1,200 lines, 3-4 days of agent work, estimate)

HTTP + CLI differential runner:
`sandbox.py` (unshare backend only), `adapters/http.py`, `adapters/cli.py`, `harvest.py` (GOLDEN files and plain JSONL only), `normalize.py` (timestamp, id, float, order, encoding), `compare.py` (exact/normalised/tolerance, exit/stdout/status/body), `flaky.py`, `report.py` (verdict plus unresolved, no coverage yet), `cli.py`. No generators beyond boundary values, no DB state diff yet, no PostgreSQL, no library shim.

**Slice-1 acceptance:** run it over the 8 modern2 apps: originals are in `/home/user/eval/modern2/build/a1..a8` (the golden vectors came from these), rewrites in `run1/K1..K4/python/<app>/main.py`. Expected: reproduce 128/128 replay of 89 automatically from the `truth/GOLDEN/*.md` files (parser needed: the files are Markdown command blocks), and report the known 4 vectors where B1 differed. If our harness does not reproduce the independent scorer's 128/128 and 124/128 numbers, the harness is wrong.

Slice 2: DB state diff + sqlite/H2 + coverage + rule coverage. Slice 3: PostgreSQL clone reset, Java/.NET library shim, Hypothesis, loop. Slice 4: stored-procedure capture protocol.

### 3.3 Validating the harness itself (a verifier that cannot fail is worthless)

1. **Mutation testing of the rewrite**: take a correct rewrite (the 128/128 ones), apply seeded mutants automatically (operator flip `<` to `<=`, boundary +-1, swap rounding mode, drop a validation branch, change a constant, reorder two fields, swap currency scale, off-by-one in loop, return default on error) via an AST mutator (Python `ast` rewrite, about 150 lines; or `mutmut`/`cosmic-ray` via pip). Harness must flag every non-equivalent mutant as DIVERGENT. **Kill rate target: at least 95% of non-equivalent mutants; each survivor classified (equivalent mutant vs corpus gap) and every corpus gap adds cases.** Report the kill rate next to every verdict as the harness's own recall.
2. **Seeded wrong rewrites by hand/agent**: ask an agent to produce 20 plausible "almost right" rewrites of 4 apps that pass naive tests (the traps in 89: non-monotonic fee, JPY /100, status map); harness must catch all.
3. **Metamorphic checks on the harness**: identical original vs original must give 100% EXACT/NORMALISED-EQUAL; original vs original with clock moved must show only timestamp rules firing; normaliser must not turn a mutant diff into equal (run mutants with normalisation on, fail if killed count drops versus normalisation off by more than the declared FORMAT-ONLY classes).
4. **Sandbox tests**: canary originals (as in validation/17 and 24) that try network connect, write outside, fork bomb, huge output, sleep forever, read `$HOME`; assert all contained and logged. Reuse `tests/test_hostile.py` patterns.
5. **Over-normalisation audit**: report counts of every rule firing; any rule that fires on more than 20% of cases gets a human review flag.

## 4. Big-app test candidates

### 4.1 Reachability probe (checked 2026-12-30, HEAD requests through the configured proxy; transfer total this session about 30 MB, limit 300 MB)

| Source | Result |
|---|---|
| `codeload.github.com/<owner>/<repo>/zip/refs/heads/<branch>` | **HTTP 200 for every repo tried** (fineract develop, openmrs-core master, nopCommerce develop, dotnet/eShop main, eShopOnWeb main, jenkins master, struts main, firefly-iii main, odoo master, saleor main, bank-of-anthos main, killbill master, ofbiz-framework trunk, OrchardCore main, moneymanagerex master, erpnext develop, actual master). A real GET of fineract develop transferred 29.6 MB (saved nowhere). Whole-repo source without git is therefore possible even though `github.com` itself gives 403 and `api.github.com` 403. Wrong branch name = 404 (`HEAD` as ref fails), so branch names must be right. The task note said GitHub is restricted to one repo: that restriction does not apply to codeload (observed). **Unverified**: whether this is intended; confirm with the environment owner before depending on it in the bank pipeline |
| `downloads.apache.org/ofbiz/apache-ofbiz-24.09.09.zip` | 200, 33.8 MB; release zips with `.asc`/`.sha512`; archive.apache.org and dlcdn also 200 |
| Maven Central (`repo1.maven.org`) | reachable but **intermittently 429 when probed rapidly** (first burst mostly 429; spaced requests 200/404). `struts2-core-6.3.0-sources.jar` 200, `struts2-showcase` metadata 200, `h2` metadata 200; Fineract/OpenMRS/Jenkins `-sources.jar` at guessed versions 404 (wrong guesses or not published as sources; Fineract publishes as `fineract-provider` only partly; unverified). Builds need throttling/retry; `~/.m2/repository` exists with some artifacts |
| PyPI | 200: django, odoo (the PyPI "odoo" project is a stub: version 1.0, no files), frappe (stub 0.0.1), saleor (2.10.1 sdist 6.5 MB, old), django-oscar (4.2.1 sdist 8.4 MB), trytond (8.2.6 sdist 1.0 MB), beancount (3.2.3 sdist 0.6 MB), fava, tryton, apache-airflow; erpnext 404 |
| npm | 200: `@medusajs/medusa`, `@actual-app/api`; `ghostfolio` 404 |
| NuGet | v3 index 200; `abp`, `orchardcore.*` 200; nopCommerce 404 (not a package). NuGet carries binaries plus sometimes source via symbols; not a source channel for apps |
| Packagist/composer | 200: laravel/framework, sylius, bagisto; `firefly-iii/firefly-iii` 404 under that name (get via codeload); composer binary installed; getcomposer.org 200 |
| Gradle (`plugins.gradle.org`, `services.gradle.org`) | 200 |
| Other | `sourceforge.net`/`dist.apache.org` 301 (not followed); `go.dev/dl` 405; Go module proxy 200 |

Sizes below are **estimates from memory (not measured)**; measure with `tokei`-style count after download. Whether each builds here is judged from the toolchain facts in 1.1 and has to be confirmed with an actual build.

### 4.2 Ranked list (business value x verifiability x feasibility on this machine)

| Rank | App | Lang / stack | Est. size | Build | Obtain | Builds here? | How behaviour is exercised | Why / risk |
|---|---|---|---|---|---|---|---|---|
| 1 | **Apache OFBiz** (accounting, order, party, product, manufacturing) | Java + Groovy + XML service/entity defs + FTL; Tomcat embedded | ~1M+ incl. XML (estimate); core Java ~500K | Gradle wrapper (Gradle 8.14.3 present) | Apache release zip 33.8 MB (checked 200) or codeload trunk | Likely yes (JDK 21: OFBiz 24.09 supports 17+; unverified), embedded **Derby by default**, no external DB | ships large test suite (`gradlew "ofbiz --test"`); web services (SOAP/REST/JSON-RPC) and `entity engine`; HTTP on 8443 | Real ERP business logic: invoicing, GL, taxes, payments. Declarative XML services are a hard conversion case. Convert slice (accounting + order services), not whole |
| 2 | **Apache Fineract** | Java 21, Spring Boot, Gradle, JPA/Liquibase | ~700K (estimate) | Gradle | codeload develop (200; 29.6 MB real GET) | Probably (Java 21 + PostgreSQL 16 present: initdb/pg_ctl available; Fineract wants MySQL/MariaDB or PostgreSQL; heavy build, tens of minutes; disk 8.6 GB free is tight: Gradle caches) | REST API (loans, savings, accounting, interest calculation); ships Cucumber and REST-assured integration tests that call a running server | The only real **core-banking** system here: loan schedules, interest, GL postings: exactly the rules a bank converts. Best business realism; heavy setup |
| 3 | **Tryton (trytond + account modules)** | Python, SQLite or PostgreSQL | trytond ~150K; modules (account, invoice, sale, purchase) ~300K more (estimate) | pip/sdist | PyPI sdists (trytond 8.2.6 1.0 MB, checked) | Yes (pure Python, SQLite backend supported, PostgreSQL 16 also here) | each module ships its own scenario doctests (`.rst` scenarios) and unit tests: ready-made golden scenarios; JSON-RPC server | Accounting/invoicing with deterministic logic, no heavy infra, ships tests. Best cost/benefit for Python. Download small |
| 4 | **Odoo community** (accounting, sale, stock modules) | Python 3 + XML + JS | ~3M+ total, Python ~1M (estimate) | pip deps + PostgreSQL | codeload master (200). **PyPI "odoo" is a stub** | Probably (PG 16 present; needs `psycopg2`, lxml, etc. via pip) | JSON-RPC/XML-RPC, shipped `TransactionCase` tests per module | Too large for a full conversion; use as the "scale" test for analysis and a module-slice conversion |
| 5 | **OpenMRS core** (+ reference app) | Java, Spring, Hibernate, Maven | ~400K core (estimate) | Maven | codeload master (200) | Likely: tests use H2 | ships many H2-backed tests; REST module separate | Healthcare, not banking, but classic layered Java with services/DAO; Maven central 429 throttle risk during build |
| 6 | **Kill Bill** (billing/payments) | Java, Maven multi-repo (killbill, killbill-platform, killbill-commons, billing plugins) | ~500K across repos (estimate) | Maven | codeload per repo (200 for killbill master); `repo1` path `org/killbill/billing/killbill` 404 as guessed (artifact names differ) | Likely, H2-embedded tests; many repos to fetch | shipped TestNG tests; REST API; deterministic clock abstraction (`ClockMock`) built in: very convenient for freezing time | Very good domain (subscriptions, invoicing, proration) and a built-in test clock; multi-repo fetch increases effort |
| 7 | **OrchardCore** | C# ASP.NET Core, modular | ~500K (estimate) | dotnet CLI; **only SDK 8.0 present**; current main may target a newer SDK (check `global.json`; unverified) | codeload main (200); NuGet packages reachable (checked) | **Uncertain** (SDK version) | supports SQLite; ships unit and functional tests; HTTP | Best "modern .NET with realistic modules" candidate; CMS not banking |
| 8 | **nopCommerce** | C# ASP.NET Core MVC, EF/linq2db | ~600K (estimate) | dotnet; targets recent .NET; SDK 8 only here | codeload develop (200) | **Uncertain/likely blocked** by SDK version and DB: officially SQL Server/MySQL/PostgreSQL (no SQLite): PostgreSQL 16 is here, so possible | HTTP storefront/admin; unit tests; no stable API | Commerce, pricing, tax, orders: decent business rules; web UI heavy |
| 9 | **Firefly III** (personal finance) | PHP 8 Laravel | ~150K (estimate) | composer (present), PHP 8.3 | codeload main (200), deps via packagist (200) | Likely yes: Laravel supports SQLite | REST API v1, PHPUnit tests ship | Real double-entry bookkeeping, rules engine, recurring jobs: strong small PHP case |
| 10 | **Bank of Anthos** | Java (Spring Boot, balancereader/ledgerwriter/transactionhistory), Python Flask (userservice, contacts, frontend) | ~15K (estimate, **below the 50K floor**) | Maven + pip | codeload main (200) | Likely: needs PostgreSQL (present), JWT keys, services talk over HTTP: all inside one netns works | HTTP API between services; has load generator | Only true "bank" sample and genuinely mixed-language microservices; small. Best as the mixed integration pilot, not a size test |
| 11 | Spring PetClinic | Java, Spring Boot, H2/PostgreSQL | ~5K | Maven/Gradle | codeload main (200) | Yes | HTTP + shipped tests | Too small for scale; use only as harness smoke test and mutation-check subject |
| 12 | Struts 2 showcase / struts2-core | Java, Struts 2 | core ~150K; showcase small | Maven | Maven central sources jar (struts2-core-6.3.0 checked 200), showcase metadata 200 | Yes | JSP/action URLs; shipped tests | Legacy-framework flavour (Struts) for the analyser; little business logic |
| 13 | Jenkins core | Java, Stapler/Jelly | ~400K+ (estimate) | Maven | codeload master (200) | Heavy | HTTP/CLI | Not a business domain; use only as scale test for analysis |
| 14 | Saleor 2.10.1 (old) / django-oscar 4.2.1 | Python Django | ~100K / ~60K (estimate) | pip | PyPI sdists (checked) | Yes; Saleor needs PG (present), oscar sandbox uses SQLite | Django test client, shipped tests | Commerce rules (basket, offers, tax); good Django stand-ins; old pinned deps may need Python 3.10-3.11 not 3.13 (unverified) |
| 15 | Beancount 3.2.3 | Python + C ext | ~40K (estimate) | pip | PyPI sdist 0.6 MB | Yes | CLI `bean-check`, `bean-report`; deterministic text-in/text-out | Under the size floor but the *cleanest differential target* (pure function of the input file); great for harness calibration |
| 16 | Actual Budget | TypeScript/Node, SQLite | ~200K (estimate) | yarn/node 22 | codeload master (200), npm 200 | Likely | sync server HTTP; shipped tests | Local-first, SQLite state is trivial to diff; fintech-adjacent |

Old ASP.NET WebForms/WinForms-style open-source apps: none were found reachable that build on this Linux host (WebForms needs .NET Framework/IIS; WinForms needs Windows). Treat the .NET slot as ASP.NET Core only and say so in the trial report; real WinForms estates remain a Windows-VM problem for the bank.

### 4.3 Recommendation: first three for a big-app conversion trial

**Prerequisite (days, not weeks):** build slice 1 of the harness and prove it on the 8 modern2 apps (3.2) and on Spring PetClinic plus Beancount as calibration. A trial without the harness only repeats validation/89-90 on bigger inputs.

1. **Java: Apache OFBiz, converted slice = accounting + invoicing/order services** (or Fineract if the owner wants literally banking).
   Reasons: embedded Derby means zero external services; release zip is 33.8 MB and checksummed; ships a test suite usable as seed corpus; HTTP/web-service surface for the adapter; the declarative XML service layer is the realistic hard case (legacy business logic hidden in config, which Lite's config/descriptor tools were built for); size is large enough to expose scale issues in analysis (Lite not tested above a 50 MB ELF; validation/17). Risk: JDK 21 vs OFBiz Java support (check `build.gradle`); Maven/Gradle downloads through the throttled proxy. Fallback and later: Fineract for real banking rules (PostgreSQL 16 is available; budget disk 5+ GB).
2. **Python: Tryton (trytond + account, invoice, sale, purchase, stock modules)** as the Django/Flask-era business app, with Django-oscar as second choice if Tryton's metaprogramming (model registry, XML views) is judged too exotic.
   Reasons: PyPI sdists are tiny downloads (about 1 MB each, checked), SQLite backend means a one-file DB per case, and every module ships scenario doctests, so we get golden scenarios for free instead of hand-building them (the cost that dominates validation/89). Accounting is bank-relevant (journals, taxes, invoice posting). Risk: runtime-generated models and heavy use of class inheritance hamper static extraction: an honest stress test of Lite's Python support (which notes say is regex-level for scripts: KNOWN-LIMITS #6, #12).
3. **Mixed: Bank of Anthos (Java Spring Boot + Python Flask + PostgreSQL), plus Firefly III (PHP/Laravel + SQLite) as the PHP leg if time allows.**
   Reasons: Bank of Anthos is the only real banking-domain mixed-stack app, with four or five services that talk over HTTP on one loopback netns, which tests the harness's multi-process sandbox, DB state diff (PostgreSQL clone reset available here), and cross-language conversion; its small size (about 15K, below the floor) keeps the first mixed trial cheap. Firefly III adds a PHP double-entry domain with a REST API and PHPUnit tests, and PHP is one of the stacks the earlier evaluation covered (app7 phar). Keep nopCommerce/OrchardCore in reserve for the .NET leg: both need an SDK newer than the 8.0.134 installed (unverified), so first action there is to check `global.json` and install a matching SDK if the registry allows.

Order of work: harness slice 1 -> calibration (PetClinic, Beancount, modern2) -> Tryton (cheapest big business app, best corpus) -> OFBiz slice -> Bank of Anthos -> Fineract. Each trial reports: analysis time, spec fact recall on a hand-checked sample, rewrite size, DIVERGENT count per iteration, final verdict, rule coverage, mutation kill rate, human minutes.

### 4.4 Download budget and housekeeping

Planned downloads: Tryton sdists about 5 MB total, OFBiz zip 33.8 MB, Bank of Anthos about 5 MB, Firefly III about 30 MB, Fineract 29.6 MB (already fetched once, not stored), Beancount 0.6 MB, PetClinic about 1 MB: roughly 110 MB plus build caches (Gradle/Maven/composer caches may add 1-3 GB, with 8.6 GB free; clean caches between apps). Each download goes in its own empty directory, scripts live elsewhere, Python reading them with `-I` (environment rule). Throttle Maven Central calls (sleep 2 s) and set `-Dmaven.wagon.http.retryHandler.count=5`.

### 4.5 Open items to verify before committing the trial

1. OFBiz 24.09 builds under JDK 21 here, runs Derby, passes a subset of its own tests (measure wall time and disk).
2. `unshare` mount recipe for read-only app tree + writable tmpfs (the single `--bind -o ro` on `/` failed; use per-subtree bind then remount).
3. Time-freeze agent for JVM and its effect on Tomcat/Quartz internals.
4. Whether codeload access is intentional/stable.
5. .NET SDK version needed by OrchardCore/nopCommerce main branches vs the installed 8.0.134.
6. Real line counts for all estimates in 4.2.
