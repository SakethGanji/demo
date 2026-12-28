# Lite: size audit

Date 2026-12-28. Method: `wc -l` on production files (tests, fixtures, docs and `node_modules` excluded), run in `/home/user/demo/lite`; non-blank counts from a small script. No code was changed. Estimates of what a cut would save are **file sizes**, not measured removals: coupling in `tools.py`, `wrapper_tools.py` and the tests was not examined (unverified).

## 1. Totals against the 9,000-line target

PLAN-LITE section 6 ("Size check"): stop and review if merged Lite exceeds 9,000 lines before Phase 2. It does not say whether the Node web code is counted, so both are shown.

| Measure | Lines | vs 9,000 |
|---|---|---|
| Python production, physical (`lite/*.py` + `lite/wrappers/*.py`, 53 files) | **9,646** | **+646 over, +7.2%** |
| Node web production (`web/cli.js`, `web/lib`, `web/tools`, 19 files) | 1,104 | |
| **Python + Node, physical** | **10,750** | **+1,750 over, +19.4%** |
| Python, non-blank only | 8,692 | 308 under (-3.4%) |
| Python + Node, non-blank only | 9,757 | +757 over (+8.4%) |

Density caveat: 378 Python lines are longer than 160 characters and 1,184 longer than 120 (`awk length`). Reformatting to a conventional width would raise the physical count (validation/21 estimated about +100 lines for one 790-line module). The physical figures understate readable size. PLAN-LITE's 9,000-line check is therefore **exceeded on the physical count**, and the reason (understandability) argues for treating the overage seriously.

Tests, for reference: `tests/*.py` 2,459 lines (+ `tests/web/run.mjs`, fixtures).

How it got here (each session report admits a breached stop line): PLAN-LITE estimated 6,000-6,500 after G1-G6; the parity check (validation/30, PLAN-LITE section 8) estimated about 9,000-9,300 for the top gaps and 11,000 for full parity; Track B v1 added 1,661 physical lines against a 1,500 stop line (validation/42; `trackb_*.py` now 2,803 with later rounds); fix round 2 about 950 against 900 (validation/51); fix round 3 about 1,370 against 1,200 (validation/53). SESSIONS-PLAN rule: "if a session would exceed its line budget by more than 25%, stop and report" (rounds 2 and 3 reported, did not stop).

## 2. Production lines per module

| Module(s) | Lines | Tools registered from it (73 total) |
|---|---|---|
| `trackb_sql.py` 658, `trackb_config.py` 402, `trackb_shell.py` 426, `trackb_sched.py` 428, `trackb_perlps.py` 282, `trackb_plsql.py` 209, `trackb_bundle.py` 233, `trackb_common.py` 156, `trackb_tools.py` 9 (**Track B, 2,803**) | 2,803 | sql_outline, sql_rules, sql_deps, sql_seed, script_outline, sched_jobs, config_read, bundle_map (8) |
| `native.py` 670, `native_import.py` 6, `pe.py` 268, `dossier.py` 344, `matching.py` 212, `nativediff.py` 84, `trace.py` 140, `bulk.py` 229, `nativewrite.py` 160 (**native, 2,113**) | 2,113 | native_info, functions, decompile, xrefs, strings, find_constant, callgraph, read_bytes, dossier, match, diff, trace, decompile_all, decompile_batch, rename, set_comment, define_type, set_signature, changes (19); pe_info |
| `descriptors.py` 391, `appdesc.py` 132, `archive.py` 158, `archive_resources.py` 283, `xmlsafe.py` 120, `identify.py` 324 (**Java EE / descriptors / identify, 1,408**) | 1,408 | java_descriptors, archive_resources, identify |
| `managed.py` 361, `outline.py` 223, `dotnet_meta.py` 270 (**managed, 854**) | 854 | net_assembly, net_config, net_members, net_decompile, net_strings, net_diff; java_classes, java_members, java_decompile, java_strings, java_diff (11) |
| `sup.py` 394, `daemon.py` 203, `worker.py` 45 (**supervision, 642**) | 642 | none |
| `wrapfw.py` 204, `safeext.py` 174, `wrapper_tools.py` 84, `wrappers/*.py` 208 (framework 462 + per-tool 208) (**wrappers, 670**) | 670 | capa, floss, ghidriff, yara, jdeps, diec, mdb_tables, mdb_schema, mdb_export, olevba, oledir, msi_tables, msi_table, safe_extract (14) |
| `packers.py` 119, `nsis.py` 192, `msi_raw.py` 272 (**installers, 583**) | 583 | unpack, msi_dump |
| `common.py` 222, `tools.py` 128, `cli.py` 67, `mcp_server.py` 37, `web_tools.py` 114, `__init__`/`__main__` 5 (**plumbing, 573**) | 573 | page; web_* (14) are registered via `web_tools.py` |
| **Python total** | **9,646** | **73** |
| Node: `web/cli.js` 38, `web/lib/*` 388 (ast 147, core 98, sources 94, coverage 25, units 24), `web/tools/*` 678 (endpoints 174, secrets 87, rules 57, templates 61, libs 51, har 49, constants 44, electron 40, unpack 31, identify 30, routes 26, index 17, sourcemap 11) | 1,104 | web_identify, unpack, sourcemap, endpoints, secrets, rules, constants, libs, routes, har, harlist, electron, templates, page (14) |

(Per-file numbers rounded from `wc -l`; group sums add to 9,646.) Some per-file sums above: group boundaries assign `identify.py` to descriptors/identify and `pe.py` to native, following the README layout table.

## 3. Tool count and comparison to REA

| | Lite | REA |
|---|---|---|
| Production lines | 9,646 Python (10,750 with Node) | about 905,000 (PLAN-LITE 8) |
| Ratio | 1.07% (1.19% with Node) | 100% |
| Tools | 73 registered (CLI = MCP = registry, `tests/test_registry.py`; `python -m lite --list` = 73) | 293 |
| Tools vs parity-matrix scope | 73 vs 148 non-dropped REA tools (validation/30) | |

One Lite tool often replaces several REA tools, so tool-count parity understates capability (validation/30 section 2.1). REA remains the reference on correctness in held-out set 2 secondary scoring (Lite 91.8% vs 94.5%); on held-out 3 the tools tie (validation/32, 54).

## 4. What could be cut or deferred to get under 9,000

Needed: -647 lines for the Python-only count (-1,751 if Node counts). Candidates, lines by file size, cost from the validation reports:

| Candidate | Lines | Tools lost | Cost to capability |
|---|---|---|---|
| Web analysis (`web_tools.py` + all Node) | 1,218 | 14 `web_*` | Large for bank front ends: conversion runs scored web 100% (run 1, 9/9) and 90% (run 2) with these tools plus manual reads. But recall on real bundles is about 0 (PLAN-LITE 4), held-out 3 B2 needed manual reads on 12 of 16 questions, and REA is equally weak. Defer to REA's JS analyser or to plain reading. Does not reduce the Python-only count except 114 lines |
| Cross-build native analysis: `matching.py`, `nativediff.py`, `trace.py` | 436 | native_match, native_diff, native_trace | Loses version-to-version matching (13/13 on test pairs vs ghidriff 1/13), changed-constant diff (12/12), value-flow tracing (22/22); all self-graded (validation/25). Useful for "what changed between builds", less for single-version conversion. Feedback files do not request these (the one mention wants cross-ABI diff that they do not do). Keep `native_dossier` (24/24, 344 lines) |
| Niche wrappers: `capa` 23, `floss` 16, `yara_` 17, `ghidriff` 22, `jdeps` 21, `diec` 21 | 120 (+ their registrations in `wrapper_tools.py`, not measured) | 6 | Malware-style capability/strings detection, duplicate diff, duplicate identify. Cutting `ghidriff` also removes the GPL-3.0 tool. capa ran only with 3 self-written rules (no official rules). Low cost for a conversion project |
| Native write path: `nativewrite.py` | 160 | native_rename, set_comment, define_type, set_signature, changes | Recovered names/types would no longer persist or improve later decompiles; parity-matrix item 4; was built in session 2 (validation/41, 48 checks). Medium cost for compiled batch engines |
| Access/VBA wrappers: `mdbtools` 24, `oletools` 24 | 48 | mdb_tables, mdb_schema, mdb_export, olevba, oledir | Access databases and VBA macros are common in bank desktop estates; no real sample tested. Low line saving, keep unless the estate has none |
| `msi_raw.py` vs msitools wrappers | 272 vs ~15 | msi_dump vs msi_tables/msi_table | `msi_dump` fixed 21 calls per MSI and needs no msitools; the cheap cut is the 2 msitools wrappers (about 15 lines), not worth it |
| `bundle_map` (`trackb_bundle.py`) | 233 | bundle_map | Noisy but is the specified first step; do not cut |
| `trackb_plsql.py` | 209 | none (adds kinds to `sql_rules`/`sql_outline`) | Oracle/T-SQL control flow; high value for banks; do not cut |

Combinations that clear the target (estimates, ignoring glue and test pruning):

- **A, Python-only count:** cross-build native (436) + niche wrappers (120) + native write path (160) = 716 lines, to about 8,930. Loses 3 + 6 + 5 = 14 tools (59 left); keeps all web tools.
- **B, either counting:** all web (1,218) + cross-build native (436) + niche wrappers (120) = 1,774 lines (Python 670 + Node 1,104), to 8,976 Python-only and 8,976 total. Loses 14 + 3 + 6 = 23 tools (50 left).
- Non-blank counting (Python 8,692) is already under 9,000 without any cut.

Not recommended as a cut: `sup.py`/`daemon.py`/`worker.py` (supervision is the reason Lite passed DECISION-CRITERIA rule 4), `safeext.py`/`archive.py`/`xmlsafe.py` (the hostile-input defences), `nsis.py`, Track B SQL/script/scheduler modules (largest source of recall in both conversion runs).

## 5. Parity-matrix tools still unbuilt

`validation/30-parity-matrix.md`: 148 non-dropped REA tools; 46 covered and tested, 13 covered untested, 19 wrapper-possible, **38 not covered**, 32 not needed.

**Built since the matrix (6 of the 38; by name, from the registry; equivalence of behaviour with REA's tools not verified):** `decompile_all` (native_decompile_all), `batch_decompile` (native_decompile_batch), `annotate_native_function` (native_rename / native_set_comment / native_set_signature), `set_address_name`, `set_addresses_names` (native_rename), `define_native_data_types` (native_define_type). These are the session 2 items (validation/41; 38 + 10 checks).

**Still unbuilt: 32 of the 38** (no matching Lite tool in `python -m lite --list`):

| Group | Unbuilt tools | Estimated lines (matrix) |
|---|---|---|
| Reconstruction verification | `verify_reconstruction`, `build_reconstruction_obligation_ledger`, `evaluate_reconstruction_coverage`, `import_managed_reconstruction`, `project_managed_application_graph` | about 750 for the group (rank 1) |
| Evidence ledger | `export_evidence_bundle`, `import_evidence_bundle`, `compare_bundles`, `list_unknowns`, `record_unknown`, `update_unknown`, `verify_unknown_resolution` | about 330 (rank 6) |
| Process capture | `capture_process_scenario`, `compare_process_captures`, `find_changed_behavior`, `correlate_static_and_runtime` | about 600 + 200 (ranks 2, 8) |
| Desktop triage | `inspect_desktop_application`, `cluster_artifacts` | about 90 + 100 |
| Native conveniences | `inspect_native_data_type`, `list_names`, `search_bytes`, `address_to_file_offset` | about 140 |
| .NET extras | `inventory_managed_features`, `verify_managed_native_boundaries`, `inspect_baml`, `recover_protobuf_descriptors` | about 520 |
| Web graph | `trace_application_feature`, `trace_javascript_semantics`, `compare_application_versions`, `compare_source_to_bundle`, `compare_javascript_export_shapes`, `trace_web_module_imports` | about 300 |

Top-six gaps from PLAN-LITE section 8: `verify_reconstruction`/ledger (not built), process capture (not built), `decompile_all` (built), write path (built), `inspect_desktop_application` (not built), evidence ledger (not built). Building the remaining ones, at the matrix's estimates (about 3,000+ lines for the 32), would take Lite to roughly 12,000-13,000 physical lines (estimate), which is incompatible with the 9,000-line target. The matrix recommends leaving the long tail to REA as an optional external tool; no decision recorded here.

Also unregistered: 5 of the 19 "wrapper-possible" tools (14 wrappers are registered; the matrix list was not re-read to identify which, so which five is **unverified**).
