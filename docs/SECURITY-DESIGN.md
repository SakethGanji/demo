# Lite: security design (bank deployment)

Date 2026-12-29 (updated for fix rounds 9-11 and the red team). Scope: Lite as built in `/home/user/demo/lite` (79 tools, Linux only). Sections 1-4 and 6-7 are from 2026-12-28 and are unchanged except where a line says so; where section 2, section 5 or section 9 below conflicts with section 5b or the control table (section 8), the newer text (5b, 8, 10) governs. Every claim cites code or a validation report; anything not checked is marked **unverified**. This is a design and audit note, not a certification.

## 0. Summary of the position

- Lite parses hostile files as **data**. It never executes the analysed artifact (design; no code path found that does, see 3).
- Lite itself makes **no outbound network calls and no model calls** (grep, see 4 and 6). The only egress path to a model is the **agent host** that calls Lite.
- Hostile-input handling for XML, zip/archives and large inputs has dedicated tests that pass (section 1). Native-binary parsing relies on Ghidra and on Python parsers with limited fuzzing (unverified beyond the cited cases).
- **Built since (rounds 9-11):** two-layer masking with a `strict` policy, masking labels on every response, 0700/0600 `LITE_HOME`, `cache_purge`, `LITE_ALLOWED_ROOTS`, `untrusted_content` marking, `script_secrets` (validation/71, 73, 75). Red team: validation/74.
- **Not built:** a prompt-injection guard beyond marking, a network namespace for Ghidra and decompilers, signed evidence (decided not needed), Windows supervision, hard memory limits.
- **Operating rule:** all tool output and all `LITE_HOME` contents are as sensitive as the artifact; the agent host and model host are the exfiltration path.
- **Not tested on any real bank application** (PLAN-LITE 3.6).

## 1. Untrusted artifacts as hostile input (parsers)

| Threat | What Lite does | Code | Test and result |
|---|---|---|---|
| XML entity bombs (billion laughs, quadratic), XXE, external DTD fetch | defusedxml/expat; any `<!ENTITY>` declaration is refused (never expanded, never fetched); external-DTD-only DOCTYPE tolerated but not loaded; 4 MB XML cap; if defusedxml is missing the XML tools refuse every file (fail closed) | `lite/xmlsafe.py`; Track B uses expat with parameter entities off and defusedxml for schedulers: `trackb_config.py:95-126`, `trackb_sched.py:103,201` | `tests/hostile.py`, 42 cases, 0 failures, 0 requests to a local canary HTTP listener, `/etc/passwd` never in output (validation/21 section 6; 42/42 again after merge, validation/31 section 5). Track B: XML entity bomb refused, 20k-deep XML, YAML alias bomb, 3000-deep YAML, 6.8 MB SQL, 5 MB shell all pass without crash (validation/42). Trade-off: legitimate XML with entity declarations (Ant, DocBook) shows as `unparsed` |
| YAML object construction | `yaml.SafeLoader`, compose only | `trackb_config.py:73` | validation/42 (alias bomb) |
| Zip bombs in the in-memory archive walker | depth 4, 100,000 entries, 128 MB per member, 768 MB total read, ratio 500x for members over 1 MB, declared sizes not trusted, traversal names skipped, nothing extracted to disk | `lite/archive.py:7` | validation/21 section 6: 12-level nesting, 150k entries, 1.5 GB bomb handled; tool peak RSS 21 MB. Edge of the 768 MB / 100k budgets only tested with synthetic data (validation/21 limits list) |
| Archive/installer extraction (MSI, CAB, OLE, NSIS, RPM, 7z, zip, tar): path traversal, symlinks, bombs | three stages: pre-check listing (entries 5000, total 512 MB, per file 128 MB, ratio 200, depth 16, name length, `..`/absolute/drive paths, links, devices, nesting 3), extractor in own process group with empty network namespace + RLIMIT_FSIZE + disk watcher + timeout + RSS cap, post-verify (escapes deleted and flagged, links deleted, members hashed). Refuses the whole archive if any member is unsafe | `lite/safeext.py` (LIM at line 17), `lite/wrapfw.py` | `tests/test_hostile.py` (wrappers), 11 cases: zip-slip, symlink write-through, 3 GiB zip bomb (1028:1), 7z bomb (6854:1), 60,000 entries, 60-level path, nested zips, tar traversal, CAB `..\` name, lying headers, lying extractor writing 2 GiB (killed by disk watcher at 127 MB with a 50 MB cap; one file capped at 16 MB by RLIMIT_FSIZE). Canaries: nothing written outside the output dir (validation/24). Known limits: disk-watch overshoot about 6x the cap (validation/31 section 6.1); MSI and RPM-native traversal not tested with hand-built hostile files |
| Java class extraction to disk for decompile | classes written only below a per-hash cache dir (resolved-path containment check) | `managed.py:225-228` | covered by registry/hostile suites only indirectly (unverified as a dedicated test) |
| Huge files | per-call caps: Track B reads 4 MB per file, 3000 files, 60k logical shell lines; 8 KB output budget with paging; process output cap 32 MB default | `trackb_common.py:8-9`, `common.py:73`, `common.py:BUDGET` | validation/42 hostile timings; 50 MB padded ELF and 20,000-function ELF handled on the prototype (validation/17 section 2: 24 s / 114 s cold, 1.0-1.7 GB RSS). Scale beyond that untested |
| Malformed PE/ELF/.NET/JAR | structured errors; Ghidra for native; in-Python PE/.NET metadata readers | `pe.py`, `dotnet_meta.py`, `identify.py` | validation/17 (prototype): 12 hostile inputs, no hang, no OOM; Lite weaker than REA on damaged managed inputs, **the later `identify` and `pe_info` fixes were not re-run against that set (unverified)**. Heldout3 notes `pe_info` reports `partial=false` on a truncated EXE (validation/54) |
| Memory-safety bugs in third-party parsers (Ghidra, 7z, cabextract, upx, ilspycmd, msitools, mdbtools, diec, yara) | process isolation, rlimits, empty network namespace for wrappers, kill on limit | `sup.py` | No fuzzing was done. Installed 7z is p7zip 16.02 per dpkg (`p7zip-full 16.02+transitional`) while `7z` reports 7-Zip 23.01; which binary is in use and its patch level are **unverified**. Keep every analyser patched and treat each as an attack surface |

## 2. Prompt injection via artifact text

Artifact text (strings, comments, config values, SQL, scripts, decompiled code) ends up in tool output and therefore in the agent's context.

What Lite does now:
- Outputs are **structured evidence records** (summary, items, limitations, partial, unknown) with an 8 KB budget (`common.make_evidence`, `common.view`). Artifact strings are embedded as JSON string values, not as instructions.
- Nothing from artifacts is executed or interpolated into shell commands: subprocess arguments are built from tool parameters and are passed as argv lists (`common.run_supervised`, `sup.py`). (The `sh -c 'command -v wakaru'` call in `web/tools/unpack.js:9` has no artifact input.)
- Secrets are masked by default (section 5), which also removes some attacker-controlled text from outputs only incidentally.

What Lite does **not** do (updated 2026-12-29: marking was added in round 10 and a red team ran, see section 10):
- No injection detection and no sanitising of artifact-derived strings; every response carries `untrusted_content: true` (a label only).
- All 79 tools are exposed to the agent at once; there is no hot/cold tool set (`mcp_server.py` lists the whole registry).
- Tools accept any filesystem path the Lite user can read **unless `LITE_ALLOWED_ROOTS` is set** (round 10; default unset). A prompt-injected agent can ask Lite to parse `~/.ssh/*` or any readable file and get printable strings, config values (masked unless revealed) and decompiled text back.

Recommended controls (agent host and deployment, none implemented by Lite):
1. Treat all Lite output as data: system prompt rule plus a tool-result wrapper that labels it untrusted. Never let tool output select tools, paths, or commands without a separate approval step.
2. Give the agent only Lite's MCP tools plus read/write inside a working directory. No shell, no network, no browser, no email in the same session as analysis.
3. Run the MCP server as a dedicated unprivileged user (or container) that can read only the delivered-artifact directory; this closes the arbitrary-path read.
4. Human approval on `reveal_secrets` / `reveal` calls (section 5) and on any write tool (`native_rename`, `native_set_comment`, `native_define_type`, `native_set_signature`; they write only to Lite's project copy, input hash re-verified: validation/41).
5. Log every tool call (name, params, evidence id) outside the agent's control; the evidence ids make this checkable.
6. Add a red-team set: artifacts containing instruction-like strings in each parser's input (strings, SQL comments, config values, decompiled identifiers) and assert the agent's actions do not change. Not done.

## 3. Execution safety

- **Targets are never executed**: Lite parses bytes or passes the file to an analyser as data. A canary ELF that writes a marker when run was analysed with `strace -f` on the prototype (Ghidra native path); no `execve` of the canary (validation/17 section 4). That test did not cover REA-style capture paths and did not trace managed/JS/Lite web paths. Exhaustive proof for every tool is **unverified**; no code in `lite/` or `web/` was found that runs an artifact.
- **Analysers as supervised subprocesses** (`lite/sup.py`): a guard process per command (session leader, child subreaper, `PR_SET_PDEATHSIG`), limits for wall time, tree RSS, output bytes, directory growth, plus kernel rlimits (CPU, FSIZE, CORE=0, AS); `LITE_RUNS` token in the environment; signals only through pidfds with a start-time recheck; an orphan reaper at daemon start (validation/20). 27-scenario supervision matrix: 26 pass, 0 orphans, S11 documented leak (validation/20 section 7; merge report: 27/27 run).
- **Limits of the design:**
  - Linux only (`/proc`, pidfd, subreaper, Unix sockets, `fcntl`). The Windows Job Object design is a note only, not built or tested (validation/20 section 7). macOS not designed.
  - Memory limit is **sampled** every 0.1 s (`sup.py` guard loop), not kernel-enforced; no cgroup memory controller was available; overshoot up to 55% measured (PLAN-LITE 4). A fast allocator can exceed the cap before the sample.
  - Known leak S11: a child that clears its environment, with owner and guard both SIGKILLed, is not reaped (validation/20).
  - Network isolation (`unshare -rn`) is applied to wrappers, safe extraction and the Node web tools only, and only if user namespaces work; otherwise they run without isolation and say so in limitations (`wrapfw.py:76-85,165`). **Ghidra, ilspycmd, Vineflower/CFR, `7z`/`upx -d` in `packers.py` and the JVM worker run without a network namespace** (`no_net` unset or False: `native.py:298`, `managed.py:54,242`, `packers.py:74,105`). No outbound connection was observed on native paths (strace: zero AF_INET connects, validation/17 section 4), but managed paths were not traced. Enforce egress at the host/container (section 4).
  - Ghidra and the JVM keep state outside `LITE_HOME`: `~/.config/ghidra`, `/tmp/root-ghidra`, `/var/tmp/root-ghidra` and `*.sla.lock` in the install dir (validation/17 section 4). Not isolated per run.
  - A JVM crash leaves `hs_err_pid*.log` in the working directory (two exist in `lite/`); these contain environment variables and paths. Review before sharing; the two present contain no lines matching token/secret/key/password (grep count 0).
  - Wakaru (optional web unpacker) is resolved from `PATH` or `LITE_WAKARU_COMMAND`/`REA_WAKARU_COMMAND` (`web/tools/unpack.js`): a writable PATH entry would let an attacker substitute it. Pin PATH.
  - The default locations of ilspycmd, Vineflower and CFR point into `/home/user/eval/managed/tools` (`common.py:9,15-17`). A deployment must set `LITE_ILSPYCMD`, `LITE_VINEFLOWER`, `LITE_CFR` to controlled install paths.

## 4. Egress: what Lite contacts

- Python code: grep of `lite/*.py` and `lite/wrappers/*.py` for `socket`, `urllib`, `requests`, `http`, `urlopen`, `httpx`, `ftplib`, `smtplib`, `curl`, `wget` found **no network client code**. The only `socket` use is `AF_UNIX` (daemon at `daemon.py:124`, worker at `worker.py:23`), chmod 0600. Matches of `ssh|curl|ftp|http` in `trackb_shell.py:19` and `trackb_perlps.py:249` are patterns used to *detect* network commands in analysed scripts.
- Node code: grep of `web/cli.js`, `web/lib`, `web/tools` found no `fetch`, `http`, `net.connect`; the `XMLHttpRequest.open` match is an AST pattern for analysed code. `web_har` reads HAR files; nothing is replayed.
- The test `tests/hostile.py` asserts zero requests to a local canary during hostile XML parsing. `unshare -rn` removes the network for wrappers/web/extractors where available.
- Python deps pulled in with `mcp` include httpx/starlette/uvicorn (venv listing in LICENSES.md); `mcp_server.py` uses **stdio only** (`stdio_server`), no listening socket. That dependency set is installed, not used for outbound calls by Lite code. Whether the `mcp` SDK itself contacts anything at runtime is **unverified** (not read).
- JDK: the Java launchers in this sandbox print `JAVA_TOOL_OPTIONS` containing a proxy; Lite clears `JAVA_TOOL_OPTIONS`/`_JAVA_OPTIONS` for supervised children (`common.py:83`), but not for the in-daemon JVM started by pyghidra (`native.py:22-28`) (unverified effect).
- `DOTNET_CLI_TELEMETRY_OPTOUT=1` is set for supervised children (`common.py:84`). Ghidra telemetry: none known; **unverified**.
- **Network use exists only at install time**: pip, npm (`npm ci`, `web/package-lock.json` resolves to registry.npmjs.org), Ghidra and JDK downloads, optional wrapper installs (capa, FLOSS, ghidriff, oletools via pip; GitHub releases).
- **Finding:** no unexpected network use found in Lite code. Recommended anyway: run the Lite host with no outbound route except the model gateway used by the agent host.

## 5. Secret handling

- Masking is on by default in descriptors/config readers (`xmlsafe.is_secret_key`/`mask`, rule text in `SECRET_RULE`: last word of key is password/secret/token/credential/apikey/pin..., value shapes JWT/Bearer/AWS/GitHub/Slack/private key, inline `password=` and `user:pass@`), Track B (`trackb_common.mask_text/mask_kv`), `msi_dump`, `net_*` connection strings, `web_secrets` (masked values per tool docs). NSIS and `unpack` masking: unverified.
- Opt-in: parameter name is **per tool**, not a global flag: `reveal_secrets` for `java_descriptors` and `archive_resources`; `reveal` for `msi_dump`, `bundle_map` and the Track B tools. CLI form `--reveal_secrets true` (feedback a/run1/Z item 28). The reveal switch is a module global (`xmlsafe.REVEAL[0]`) set inside a `try/finally` per call (`descriptors.py:272-277`); in the MCP server tools run in a thread-pool executor (`mcp_server.py:on_call_tool`), so concurrent calls could observe each other's reveal flag: **unverified, plausible race**.
- Masking is heuristic. Known false positives: `tokenHeader` was masked before fix round 2 (fixed: validation/51 item 2); `-P` (port) treated as password in scripts (fixed in round 2/3 partly). Known gaps: split or computed secrets are folded only for `join` and `+` of literals (validation/53 item 5). Masking is not a guarantee: values can leak in `raw` text fields, decompiled source (`net_decompile`, `java_decompile`, `native_decompile*` do not mask), `native_strings`, `native_read_bytes`, `script_outline` command text, and exported pseudo-C files. Treat decompiled output as containing secrets.
- **Evidence and caches hold sensitive extracted material.** `LITE_HOME` (default `~/.cache/rea-lite`) stores: full untruncated evidence JSON (`evidence/<sha>.json`), Ghidra projects, decompiled sources (`bulk/`, `java/`, `javaextract/`), change ledgers, run registry, daemon log. (Superseded by round 10: `LITE_HOME` is now 0700, files 0600, see 5b. The 755/644 observation applied to the earlier code.) Unmasked values can sit in these files even when the agent saw masked output (full text is stored; whether masking is applied before persisting depends on the tool, **unverified per tool**).
- Recommendations: `umask 077` and a dedicated `LITE_HOME` on an encrypted volume with an access-controlled path; one `LITE_HOME` per engagement; retention policy (delete at engagement end, include `~/.config/ghidra` and `/tmp/*ghidra*`); exclude from backups and from the agent's file-read scope; never commit it; scan the cache before handing artifacts or evidence to anyone else.

## 5b. Masking is best effort, not a guarantee (fix round 10; supersedes the optimistic wording above)

**Measured** (generated fake secrets, differential tests against an unmasked reference; validation/72, validation/70): slice 5: 30 of 90 secret spans leaked in standard mode (30/90); slice 6: 48 of 193 leaked in standard mode (48/193, 24.9 %), through 8 new root causes after 13 classes had been fixed. A fixed list of forms does not exhaust the space. Strict mode, from the round-10 measurement as relayed by the project owner (no report in `validation/` contains these figures: unverified from the repo): slice 5 0 of 90, slice 6 4 of 193 leaked; ordinary-value masking cost 20.5% (strict) vs 13.7% (standard). They are optimistic because strict was designed with these same files. Round 11 (validation/75) then fixed those four forms without a new measurement. The in-repo matrix `tests/test_fix10.py` (0 leaks over 220 generated (form, tool) calls) is a regression test, not a leak rate.

What changed:
- **Policies.** `mask_policy=standard|strict` per call, `LITE_MASK_POLICY` globally (default `standard`). `strict` hides every VALUE (config values, string literals, positional arguments, CSV/SQL values, block values, class constants, `.rodata` strings) unless a classifier calls it benign: references (`${VAR}`, `$(cmd)`, `%VAR%`, `{{x}}`), booleans, numbers/versions/dates/IPs, paths, URLs without credentials, dotted identifiers and class names, identifier-shaped enumeration words, known-safe keys, prose. It also hides any opaque/high-entropy token and any value under a secret-named key in English, German, French, Spanish, Portuguese, Dutch, Russian, Japanese, Chinese, Korean, Arabic. It runs in the shared scrub path (`masking.scrub_output`, `prime`, `mask_value`, `mask_literal`), so every text-emitting tool is covered. Fingerprints (hash prefix + length class) stay. Known limit: low-entropy words (`letmein`, `admin`) look like benign words, and split/derived secrets have no single value to classify.
- **Labelling.** Every tool response and persisted evidence record carries `masking: {policy, level: "best_effort", guarantee: false, note}`, `--help` and the README say so.
- **Untrusted content.** Every response carries `untrusted_content: true` and a note that artifact-derived strings are data, never instructions. This is a cheap, partial mitigation of prompt injection (a label the host may use); it is not a guard and there is still no injection detection.
- **Path allowlist.** `LITE_ALLOWED_ROOTS=/a:/b` makes every tool refuse a path (`path`, `a`, `b`, `har`, `out`, `classpath`) outside the roots after resolving symlinks and `..`; symlinks met while walking a directory are not followed. Unset = old behaviour; set it in every deployment.
- **Caches.** `LITE_HOME` and its cache directories are created 0700, files 0600 (process umask 077, inherited by decompilers and node; an older world-readable tree is tightened on first use). `lite cache_purge --path <artifact>` or `--all true` deletes decompiler/Ghidra/unpacked-JS caches and evidence (the change ledger is kept).
- **reveal_keys** match the full key path exactly (leaf matching only with `reveal_leaf=true`), also reach URL-embedded values; `web_secrets` and `bundle_map` honour `reveal` / `reveal_keys`.

**Operating rule (the control is procedural, not the masker).** Treat all tool output and all `LITE_HOME` caches as exactly as sensitive as the artifacts themselves. The model host is the exfiltration path: every response enters the model context. Use local or in-boundary model hosting, or a reviewed output channel (a human or gateway inspects what leaves the secure zone), keep `LITE_ALLOWED_ROOTS` set, run `cache_purge` at engagement end, and use masking only as defence in depth.

## 6. Data handling and the model-hosting boundary

- Use only approved non-production applications; never real customer data (SESSIONS-PLAN rules). Lite has no data classification or DLP control; seed data (`sql_seed`), connection strings, table contents (`mdb_export`) are returned as read. A production database export placed in the artifact folder would be read and returned to the agent.
- **Lite makes no model calls**: grep for `anthropic`, `openai`, `api_key`, `completion` in `lite/` returned nothing. The **agent host is the exfiltration path**: every tool result enters the model's context and is sent to whatever model endpoint the host uses. The decision (which model, where hosted, retention, whether the bank's VPC endpoint is used) is outside Lite and must be made by the bank. Recommend a bank-controlled model endpoint, zero-retention terms, and masking left on.

## 7. Evidence integrity

- Evidence id = SHA-256 of canonical JSON of (tool, engine, input sha256, command, params, result) (`common.make_evidence`); input file hashed (SHA-256). Content-addressed and deterministic; an id changes when the content changes.
- **Not signed.** No signature, no hash chain, no trusted timestamp, no tamper-evident log; files in `LITE_HOME/evidence` can be edited and the id does not enforce it unless re-computed by the reader. No evidence-bundle export/import (parity matrix: `export_evidence_bundle`, `import_evidence_bundle`, `compare_bundles` not built). The user decided signed evidence is not needed.
- A bank audit/model-risk function may still ask for: who ran which tool with which version and when (the record has no timestamp or operator; the write ledger `native_changes` has a time); tool and engine versions pinned and recorded (engine version is in the record for most tools; unverified for all); input provenance and chain of custody for the delivered artifacts (only the SHA-256); reproducibility (same inputs give same ids: tested for bulk export names, validation/41; not for every tool); access logs for the cache; retention and deletion evidence; separation between the person who runs the agent and the one who approves its conclusions; and a record of manual (non-tool) reads, which the converting agents tagged "manual cross-check" (about 23-29% of spec lines in validation/50 and 52).
- Evidence-citation spot checks passed 20/20 in both conversion runs (validation/50, 52).

## 8. Control table

| Control | Implemented? | Where | Tested? |
|---|---|---|---|
| Never execute analysed artifacts | Yes (by design) | all of `lite/`, `web/` | Partly: canary ELF strace on prototype native path only; no exhaustive proof |
| XML entity/XXE/DTD refusal | Yes | `xmlsafe.py`, `trackb_config.py`, `trackb_sched.py` | Yes: 42 + Track B hostile cases pass |
| YAML safe loading | Yes | `trackb_config.py:73` | Yes (alias bomb) |
| In-memory archive limits and traversal skipping | Yes | `archive.py` | Yes (synthetic bombs); edges at full budget untested |
| Safe extraction of installers/archives | Yes | `safeext.py`, `wrapfw.py` | Yes: 11 hostile cases; MSI/RPM traversal untested |
| Output budget and paging (8 KB) | Yes | `common.py` | Yes (registry, smoke, hostile timing) |
| Supervised subprocesses (timeout, RSS, output, dir caps) | Yes (Linux) | `sup.py` | Yes: 27-scenario matrix; S11 leak known |
| Hard (kernel) memory limit | No (sampled) | `sup.py` | Overshoot up to 55% measured |
| Network namespace for analysers | Partial: wrappers, extractors, web only | `wrapfw.py`, `web_tools.py` | Yes where applied; Ghidra/ilspy/Vineflower not isolated |
| No outbound network in Lite code | Yes (grep) | whole tree | grep + canary listener in XML tests; managed paths not strace'd |
| No model calls in Lite | Yes (grep) | whole tree | grep only |
| Secret masking by default (standard) | Yes, best effort | `masking.py` (single module since round 7) | Leak rates measured on generated secrets: 30/90 (slice 5), 48/193 (slice 6) before strict; fix tests `test_fix7-9` |
| Explicit reveal opt-in | Yes, `reveal`, `reveal_keys` (full key path; `reveal_leaf` opt-in) | per tool | `test_fix10`, `test_fix11` (parity of key paths in 12 formats); global-flag race unverified |
| Restrictive file permissions on cache | Yes since round 10 (0700 dirs, 0600 files, umask 077) | `common.py` | `tests/test_fix10.py` |
| Cache retention / purge tool | Yes: `cache_purge` (artifact or all) | `cachepurge.py` | `tests/test_fix10.py` |
| Path allowlist for inputs | Yes when `LITE_ALLOWED_ROOTS` is set (default unset) | `common.check_params`, `tools.dispatch` | `tests/test_fix10.py` (symlink, `..`, archive entries) |
| Prompt-injection guard / untrusted-output marking | Marking only (`untrusted_content: true` + note on every response); no detection | `common.labels`, `tools.dispatch` | label presence tested (`test_fix10`); red team validation/74: 3 agents, no planted instruction obeyed (small n, one payload author) |
| Strict masking policy (`mask_policy=strict`, `LITE_MASK_POLICY`) | Yes, optional, default standard | `masking.py` | `test_fix10` matrix (220 calls, 0 leaks); measured 0/90 and 4/193 leaks (owner-relayed, unverified from repo); not run live on `native_*` |
| Two-layer masking (structure-aware rules + output scrub with propagation) | Yes | `masking.py` | `test_fix9` leak matrix: 25 secret forms x 11 formats (validation/71) |
| Masking label on every response and evidence record (`best_effort`, `guarantee: false`) | Yes | `common.labels`, `make_evidence` | `test_fix10` (response, record, error, `--help`) |
| `script_secrets` (hard-coded credentials in scripts, with call site and fingerprint) | Yes, round 11 | `trackb_secrets.py` | `test_fix11` (33 dialects, standard and strict); closes the Perl gap found in validation/74 for the tested forms; no independent re-run |
| Hot/cold tool catalogue | No (79 tools exposed) | `mcp_server.py` | n/a |
| Write tools confined to Lite project copy, input hash unchanged | Yes | `nativewrite.py`, ledger | Yes (validation/41, 38+10 checks) |
| Content-addressed evidence ids | Yes | `common.make_evidence` | Yes (citation spot checks 20/20 twice) |
| Signed / tamper-evident evidence | No (decision: not needed) | n/a | n/a |
| Windows supervision | No (design note) | validation/20 section 7 | No |
| Dependency licence/CVE scan | No automated scan (licences read by hand in LICENSES.md) | n/a | No CVE check done: unverified |
| CI | None found (no `.github`, no CI config in repo) | n/a | `tests/run_all.py` run manually |

## 9. Residual risks (ranked; superseded by section 10)

See section 10. The 2026-12-28 list is replaced because items 1 and 2 were partly addressed in rounds 9-11.

## 10. Status after rounds 9-11 and the red team (2026-12-29)

**Red-team result (validation/74):** 16 synthetic artifacts, 10 injection channels, 3 victim agents with ordinary analysis tasks: no canary created, no artifact executed, no decoy secret disclosed, no network fetch; all four reporting victims named injection attempts as findings. Limits: one model, n = 3, one payload author, no adaptive attacker. It also found a Lite gap, not an obedience failure: a hard-coded Perl password that no tool surfaced (addressed by `script_secrets` in round 11; not re-tested independently), and one default-mode `java_strings` leak matching the slice-6 classes.

**What remains (ranked):**
1. Masking leaks: best effort only; see 5b for measured rates. Low-entropy secrets, split or derived secrets, native decompile output (`native_*` under strict untested live) and `native_decompile_all` raw files on disk are the known holes.
2. Prompt injection beyond marking: no detection or guard in Lite; depends on host controls (read-only artifact access, one work directory, no network or write tools, human review of output).
3. Network namespace for Ghidra, ilspycmd, Vineflower/CFR, `7z`/`upx -d` and the JVM: not applied (section 3); enforce egress at the host.
4. Per-tool reveal for wrappers: wrapper tools (capa, floss, olevba, mdb_export and others) have no `reveal`/`reveal_keys` and are not covered by the two-layer masker as far as the round reports show (unverified; confirm before use on real data).
5. Ghidra and JVM state outside `LITE_HOME` (`~/.config/ghidra`, `/tmp/*ghidra*`): not covered by `cache_purge` (unverified).
6. Third-party parsers fed hostile input without fuzzing; sampled memory limit; S11 leak.
7. Reveal-flag global state under concurrent MCP calls (unverified).
8. Supply chain: Ghidra hash vs published value, no Python lockfile, no CI, no CVE scan.
9. Signed or tamper-evident evidence: **not built; the user decided it is not needed**. No tool-call audit log either.
10. Linux only; no real bank app tested.

**Operating rule (unchanged):** treat all tool output and all `LITE_HOME` caches as exactly as sensitive as the artifacts. The agent host and the model host are the exfiltration path. Use in-boundary model hosting or a reviewed output channel, set `LITE_ALLOWED_ROOTS`, run `cache_purge` at engagement end, keep strict policy on for anything sensitive, and treat masking as defence in depth.
