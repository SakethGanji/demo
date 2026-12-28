# 31 - Merge of baseline + five spikes + web into one codebase (`/home/user/demo/lite/`)

Date: 2026-12-28. No git was run. Originals (`lite-prototype`, `lite-prototype-spikes`) were only read. Python: `/home/user/tools/pyg-venv` (3.13); Ghidra: `/home/user/tools/ghidra/ghidra_12.2_DEV` (self-built, to be replaced), configured by **one env var, `LITE_GHIDRA_DIR`** (`LITE_GHIDRA_JAVA` for its JDK). `ghidriff` and the tests now read it too.

## 1. Layout
```
lite/README.md  requirements.txt  .gitignore
lite/lite/      Python package (production code)      lite/web/   Node web analysers (cli.js, lib/, tools/)
lite/tests/     all suites + run_all.py               lite/tests/native_pe/ lite/tests/web/ lite/tests/web_eval/
```
One command: `/home/user/tools/pyg-venv/bin/python /home/user/demo/lite/tests/run_all.py [--fast] [--json F] [suite]`. CLI `python -m lite --list`, MCP `python -m lite.mcp_server`, both generated from `lite/tools.py` (one registry).

## 2. Production line counts (`wc -l`, blank lines included, tests excluded)
| module group | lines |
|---|---|
| common.py, cli.py, mcp_server.py, tools.py, `__init__`, `__main__` | 422 |
| sup.py, daemon.py, worker.py (supervision) | 642 |
| native.py, native_import.py, pe.py (native/PE) | 874 |
| dossier.py, matching.py, nativediff.py, trace.py (dossier) | 780 |
| identify.py, archive.py, descriptors.py, dotnet_meta.py, xmlsafe.py (descriptors) | 1,112 |
| managed.py, outline.py | 566 |
| wrapfw.py, safeext.py, wrapper_tools.py, wrappers/*.py (wrappers) | 665 |
| web_tools.py (Node bridge) | 91 |
| **Python total** | **5,152** |
| web/ (cli.js, lib/*.js, tools/*.js, Node) | 969 |
| **Total** | **6,121** |
(Tests: 1,914 lines.) For scale: baseline production Python was 1,858; the spike reports' "dense style" caveats apply unchanged.

## 3. Tool count in the registry: **54**
19 baseline (identify, page, 8 native, 4 net, 5 java... as in prototype) + 3 descriptors (`java_descriptors`, `net_assembly`, `net_config`) + 1 native (`pe_info`) + 4 dossier (`native_dossier`, `native_match`, `native_diff`, `native_trace`) + 14 wrappers (`diec capa floss yara ghidriff olevba oledir mdb_tables mdb_schema mdb_export jdeps msi_tables msi_table safe_extract`; spike 24 left these unregistered) + 13 web (`web_identify unpack sourcemap endpoints secrets rules constants libs routes electron har harlist page`). CLI `--list` and the MCP `list_tools` were verified equal to the registry (`tests/test_registry.py`). MCP tool-schema payload grew from 9.5 KB (19 tools) to 24.9 KB (54 tools): a context cost to weigh.

## 4. Conflicts and how each was resolved
Method: `diff -rq` of each spike against baseline; 3-way `diff3 -m` where two spikes edited one file; conflicts resolved by hand toward the owning spike.
Files touched by exactly one spike were copied verbatim: `daemon.py` (supervision), `native.py` (native), `web/*` (web spike only; the other five spikes' `web/` copies are byte-identical to baseline).
| file | spikes | resolution |
|---|---|---|
| `common.py` `run_supervised` | supervision (new `sup.run` guard) vs wrappers (own Popen loop adding `no_net`, `fsize_mb`, `watch=(dir,bytes)`) | **real conflict.** Supervision owns lifecycle: kept the `sup`-based body, then extended its signature with wrappers' `no_net` (prefix `unshare -rn --`), `fsize_mb` (forwarded to sup, which already supports RLIMIT_FSIZE) and `watch=(dir, bytes)` (mapped to sup's `watch` + `max_dir_mb`). Kill label for a directory cap is sup's `output_limit` (wrappers had `disk_limit`); nothing tests the old label. |
| `common.py` other hunks | descriptors (oversized-item preview in `page`), native (`ghidra_root`, clean cache path), dossier (`data_inline`), wrappers (imports) | disjoint hunks, auto-merged clean. Added `CFG["node"]` for web. |
| `managed.py` | supervision (`watch=out` on ilspy/java decompile) vs descriptors (nested EAR/WAR walker, `#US` handling) | disjoint, auto-merged. |
| `identify.py` | descriptors (EAR/WAR nested walk) vs native (PE detail hook into `pe.parse`) | disjoint, auto-merged. |
| `tools.py` | descriptors, native, dossier all edit `LOCAL`/`DOC`/`NATIVE_NAMES` | union by hand; `REQUIRED` extended with `function seed rules table har evidence_id`. Dossier's `SPIKE_MODULES` lazy import kept so the client never imports Ghidra. |
| `daemon.py`/`worker.py` | supervision only | taken whole; dossier tools run inside the supervised worker via the existing lazy import. |
| wrappers registration | spike 24 had no `tools.py` entries | new `wrapper_tools.py` gives each Spec an explicit-signature function; `ghidriff.py` now takes Ghidra paths from `CFG`. |
| web | Node, not in the Python registry | new `web_tools.py` runs `node web/cli.js` under `run_supervised` (no network when userns works) and returns its evidence JSON; `web_page` pages stored web results. |

## 5. Test results, before (each spike's own tree, run from scratch copies) vs after (merged tree)
| suite | before | after |
|---|---|---|
| baseline `selftest.py` (native, managed, robust) | 34 pass, 1 FAIL (M10, present in baseline itself) | 34 pass, 1 FAIL (same M10) |
| `mcp_smoke.py` | 19 tools, 5 calls OK | 54 tools, same 5 calls OK |
| supervision matrix (27 scenarios) | 27/27 | 27/27 |
| descriptors `hostile.py` (42) | 42/42 (needs defusedxml) | 42/42 |
| descriptors `verify_counts.py` (held-out WAR/EAR) | 10 compared, 0 diffs | same |
| descriptors `crosscheck_net.py` (8 DLLs, dnfile oracle) | 8 OK | 8 OK (manual: dnfile not installed in pyg-venv, so skipped by `run_all`) |
| native PE eval (48 questions, Ghidra) | 47/48 (K2 clang fold: ground-truth flaw, fails for REA too) | 47/48, same K2 |
| dossier (new `test_dossier.py`, 19 assertions from report 25; the spike shipped only an eval library) | 19/19 on spike tree | 19/19 |
| wrappers `test_hostile.py` (no assertions in spike: scored by canary/refusal/limit lines) | 11 | 11 |
| wrappers `run_wrappers.py` (38 real samples) | 38 ok, 0 FAIL | 38 ok |
| web `run.mjs` (22) | 22/22 | 22/22 |
| web accuracy scoreboard fresh/r2/real (new `web_eval/check.py`) | recorded | 3/3 corpora identical |
| web `selftest.sh` (43 rows) | 43 | 43, identical summaries |
| `test_registry.py` (new: 54 tools, CLI == MCP == registry) | n/a | 15/15 |
Skipped: `crosscheck_net` in default run (no dnfile), `rea_matrix.py` (compares against REA at `/home/user/morluto`; a comparator, not a Lite test, copied but not in `run_all`).

## 6. Regressions found
1. **Directory-cap enforcement weaker after merge** (wrappers `test_hostile.py` "lying extractor", cap 50 MB): spike killed after 207 MB / 0.1 s; merged first run 1,344 MB / 0.8 s because `sup.guard` polled the watched dir every 0.5 s. Fixed: poll every 0.1 s (`sup.py`); now 316-363 MB at 0.2-0.3 s (same order as before; per-file `RLIMIT_FSIZE` still bounds each file exactly, 16 MB case unchanged). Residual: overshoot is ~6x the cap instead of ~4x; 0.05 s would tighten it at CPU cost.
2. Environment, not code: `defusedxml` is absent from `pyg-venv`, so `java_descriptors`/`net_config` refused every XML file there (hostile suite 30/42 until installed). I ran `pip install defusedxml==0.7.1` into `pyg-venv` (listed in `requirements.txt`; revert with `pip uninstall defusedxml`). This is the only change outside `lite/`.
3. Test path fixes (not weakening): `run_wrappers.py` wrote evidence to `../../evidence-samples`, `evalpe_lite.py` wrote into its dir, `run.mjs` cli path, `spec.py` PE bin path, Ghidra paths in `supervision_matrix.py`; all now env/`LITE_HOME` based.
No test that passed in its spike fails after the merge; two failures (M10, K2) are identical before and after and are listed as known in `run_all.py`.

## 7. Not merged / limits
- Not copied (big or third party): `node_modules` (restored with `npm ci` in `lite/web`), PE test binaries (4.8 MB, `LITE_PE_BIN`), dossier builds, `fresh*` web corpora, `spikes-wr` tool installs (`LITE_WRAP_HOME`), eval GT JSON for REA runs, `evalpe_rea.py`, `rea_out/score_trace.py` (REA comparators), spike result JSON/logs.
- Spike reports' own caveats stand (self-graded, Linux-only supervision, no real MSVC/VB6, wrappers on small samples).
- Web results use their own record shape (`evidence_id`, no `bytes_returned`) and their own pager; Python `page` does not page them.
- `unshare -rn` needs user namespaces; wrappers/web fall back to running without network isolation and say so in limitations (wrapfw behaviour).
- `web analyze` (run all web tools) is CLI-only in Node, not a registered tool.

## 8. Parity matrix check (`30-parity-matrix.md`)
Of 46 rows marked COVERED-TESTED, every Lite tool/file they cite is present in the merged tree and registered (including `safeext.py`, `yara_.py`, `pe_info`, `native_dossier/match/diff/trace`, web `har/endpoints/electron/unpack`). The matrix caveat "wrapper code not registered in MCP tools.py" no longer holds: all 14 are registered. **None missing.**

## 9. Final one-command run (`tests/run_all.py`, merged tree, after the sup.py fix)
13 suites run, 1 skipped (`crosscheck_net`, no dnfile), 0 unexpected failures: registry 15, baseline_selftest 34 (+1 known M10), mcp_smoke 6, supervision_matrix 27, descriptors_hostile 42, verify_counts 10, native_pe_eval 47 (+1 known K2), dossier 19, wrappers_hostile 11, wrappers_real_samples 38, web_regression 22, web_eval 3, web_selftest 43. Wall time about 14 minutes (Ghidra suites dominate; `--fast` skips them).
