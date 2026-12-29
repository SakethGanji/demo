# Lite: size audit

Date 2026-12-29. Method: `wc -l` on production files in `/home/user/demo/lite` (tests, fixtures, docs and `node_modules` excluded); registry count from `python -m lite --list` (79 signature lines; `lite/README.md` also says 79). No code was changed. Savings estimates are file sizes, not measured removals: coupling in `tools.py`, `wrapper_tools.py` and the tests was not examined (unverified).

## 1. Totals against the 9,000-line target

Target: PLAN-LITE section 6 ("Size check"; 9,000 lines before Phase 2). It does not say whether Node counts, so both are shown.

| Measure | Lines | vs 9,000 |
|---|---|---|
| Python production, physical (`lite/*.py` + `lite/wrappers/*.py`, 60 files) | **12,729** | **+3,729, +41.4% over** |
| Node web production (`web/cli.js`, `web/lib`, `web/tools`, 19 files) | 1,143 | |
| **Python + Node, physical** | **13,872** | **+4,872, +54.1% over** |
| Python, non-blank only | 11,419 | +2,419 (+26.9%) |

Tests for reference: `tests/*.py` 4,255 lines (not counted). Density: 664 Python lines are longer than 160 characters, so the physical count understates readable size (same caveat as validation/21).

The previous audit (2026-12-28) measured 9,646 Python lines and 73 tools. The growth since (+3,083 Python lines, +6 tools) is the fix rounds 4-11 and difftest-driven work: validation/62 about 1,060 lines, 64 about 735, 66 about 507 (with tests), 68 about 741 (with tests; new `masking.py`), 73 about 420 production, 75 about 390 production (`trackb_secrets.py` 243 plus about 150 in edits). Round reports say budgets were exceeded in 62, 64 and 66 (66 by about 7 lines over its stop line when tests are counted). The 9,000 target was exceeded before these rounds (validation/42, 51, 53) and has not been formally re-decided; no decision to accept the overage is recorded in the repo (unverified: ask the project owner).

## 2. Production lines per module group

| Group (modules) | Lines | Tools |
|---|---|---|
| Track B: `trackb_config` 676, `trackb_sql` 674, `trackb_shell` 450, `trackb_sched` 427, `trackb_perlps` 296, `trackb_secrets` 243, `trackb_bundle` 246, `trackb_plsql` 209, `trackb_common` 147, `trackb_tools` 10 | 3,378 | sql_outline, sql_rules, sql_deps, sql_seed, script_outline, script_secrets, sched_jobs, config_read, bundle_map |
| Native: `native` 757, `pe` 332, `dossier` 350, `elfinfo` 246, `matching` 212, `bulk` 231, `nativewrite` 160, `trace` 140, `nativediff` 91, `native_import` 6 | 2,525 | native_* (19), pe_info, elf_info, strings_scan |
| Java EE / descriptors / identify: `descriptors` 401, `identify` 403, `archive_resources` 331, `archive` 214, `appdesc` 132, `xmlsafe` 121, `javaprops` 88 | 1,690 | java_descriptors, archive_resources, identify, archive_list |
| Masking and text: `masking` 897, `textdecode` 213, `cachepurge` 62 | 1,172 | cache_purge (masking is shared) |
| Managed: `managed` 590, `dotnet_meta` 285, `outline` 247, `netmeta` 188 | 1,310 | net_* (7), java_* (5) |
| Plumbing: `common` 295, `tools` 166, `web_tools` 127, `cli` 84, `mcp_server` 40, init/main 5 | 717 | page, web_* via `web_tools` |
| Wrappers: `wrapfw` 210, `safeext` 194, `wrapper_tools` 84, `wrappers/*.py` 208 | 696 | capa, floss, ghidriff, yara, jdeps, diec, mdb_*, olevba, oledir, msi_tables, msi_table, safe_extract |
| Supervision: `sup` 394, `daemon` 215, `worker` 47 | 656 | none |
| Installers: `msi_raw` 272, `nsis` 192, `packers` 121 | 585 | unpack, msi_dump |
| **Python total** | **12,729** | **79** |
| Node (`web/cli.js` 38, `web/lib` 388, `web/tools` 678 approx.) | 1,143 | web_* (14) |

Largest single files: `masking.py` 897, `native.py` 757, `trackb_config.py` 676, `trackb_sql.py` 674, `managed.py` 590, `trackb_shell.py` 450, `trackb_sched.py` 427. Group sums verified to equal the total (3,378+2,525+1,690+1,172+1,310+717+696+656+585 = 12,729). Node sub-split is from the previous audit (unverified for the current tree beyond the 1,143 total).

## 3. Tool count and comparison to REA

| | Lite | REA |
|---|---|---|
| Production lines | 12,729 Python (13,872 with Node) | about 905,000 (PLAN-LITE section 8; GAPS-AND-NEXT-STEPS) |
| Ratio | 1.4% (1.5% with Node) | 100% |
| Tools | 79 (CLI = MCP = registry) | 293 |
| Tools vs matrix scope | 79 vs 148 non-dropped REA tools (validation/30) | |

One Lite tool often covers several REA tools, so tool-count parity understates capability (validation/30 section 2.1). Lite is not a superset of REA: it has no process capture, no evidence ledger and no reconstruction verifier.

## 4. What could be cut, and what it would cost

Reaching 9,000 now needs about -3,730 Python lines (-4,870 with Node). No single cut does it; cuts below are by file size and overlap partly.

| Candidate | Lines | Tools lost | Capability cost |
|---|---|---|---|
| Web analysis (`web_tools.py` plus all Node) | 1,270 | 14 `web_*` | High for front ends, but web recall on real bundles is about 0 (PLAN-LITE 4) and held-out 3 B2 needed manual reads on 12 of 16 questions (validation/54). Run 2 web 90% (validation/52) |
| Cross-build native: `matching`, `nativediff`, `trace` | 443 | native_match, native_diff, native_trace | Loses version matching and diff; self-graded results (validation/25). Little demand in conversion feedback |
| Niche wrappers: capa, floss, yara_, ghidriff, jdeps, diec | about 120 plus registrations | 6 | Low cost for conversion work; removes the GPL-3.0 ghidriff tool |
| Native write path: `nativewrite` | 160 | 5 | Recovered names and types stop persisting (validation/41) |
| `strict`-policy code in `masking.py` | not separable by file | none | Would remove the only mode that measured near zero leaks (see KNOWN-LIMITS); not recommended |
| Do not cut | | | `sup/daemon/worker` (supervision, DECISION-CRITERIA rule 4), `safeext/archive/xmlsafe` (hostile-input defence), `masking`, Track B SQL/script/scheduler modules (largest source of recall in runs 1-2) |

Combination: web (1,270) + cross-build native (443) + niche wrappers (120) + write path (160) = 1,993, leaving about 10,736 Python-only and 11,879 total: still over. Honest conclusion: **9,000 is not reachable without dropping core capability; the realistic options are to accept about 13,000 lines or to move the target.** This is a decision for the owner, not recorded anywhere.

## 5. Parity-matrix tools still unbuilt

validation/30: 148 non-dropped REA tools; 46 covered and tested, 13 covered untested, 19 wrapper-possible, **38 not covered**, 32 not needed.

Built since the matrix (6 of the 38; equivalence with REA behaviour not verified): `decompile_all`, `batch_decompile`, `annotate_native_function`, `set_address_name`, `set_addresses_names`, `define_native_data_types` (validation/41). Tools added since the matrix outside it (not matrix items): `script_secrets`, `cache_purge`, `elf_info`, `strings_scan`, `net_metadata`, `archive_list`, `native_changes` and others.

**Still unbuilt: 32 of the 38** (no matching name in `python -m lite --list`; checked by name, not behaviour):

| Group | Unbuilt tools |
|---|---|
| Reconstruction verification | `verify_reconstruction`, `build_reconstruction_obligation_ledger`, `evaluate_reconstruction_coverage`, `import_managed_reconstruction`, `project_managed_application_graph` |
| Evidence ledger | `export_evidence_bundle`, `import_evidence_bundle`, `compare_bundles`, `list_unknowns`, `record_unknown`, `update_unknown`, `verify_unknown_resolution` |
| Process capture | `capture_process_scenario`, `compare_process_captures`, `find_changed_behavior`, `correlate_static_and_runtime` |
| Desktop triage | `inspect_desktop_application`, `cluster_artifacts` |
| Native conveniences | `inspect_native_data_type`, `list_names`, `search_bytes`, `address_to_file_offset` |
| .NET extras | `inventory_managed_features`, `verify_managed_native_boundaries`, `inspect_baml`, `recover_protobuf_descriptors` |
| Web graph | `trace_application_feature`, `trace_javascript_semantics`, `compare_application_versions`, `compare_source_to_bundle`, `compare_javascript_export_shapes`, `trace_web_module_imports` |

The matrix estimated about 3,000+ lines for these 32; at that estimate Lite would reach roughly 16,000 lines (estimate). The matrix recommends leaving the long tail to REA as an optional external tool; no decision is recorded. Which five of the 19 "wrapper-possible" tools remain unregistered is unverified.
