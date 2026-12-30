# 92: P2 slice: unit_planner + playbooks (POC)

Built: `lite/lite/planner.py` (tool `unit_planner`, one registry line in `lite/lite/tools.py`), `lite/playbooks/{loop,java-spring,dotnet,python,node,native,php,ops-deploy}.md`, `lite/tests/test_planner.py` (suite `planner_p2` in `run_all.py`, 26 checks on run-time generated mini projects).

## What the planner does
Inventory (languages by extension, files, non-blank lines, build files, entry points main/route/cron), file dependency graph (Python via `ast`; Java, Kotlin, JS/TS, C#, PHP, Go, C/C++ via regex on imports/includes plus type-name use for JVM/C#/PHP, comments and strings stripped), strongly connected components kept together (flag `cycle`), packing by directory under `max_unit_lines` (default 500), leaves-first order, risk tags (money, datetime, encoding, regex-heavy, db, file-io, concurrency, auth), suggested playbook, plan JSON (`--out`), ledger ingest (`--ledger PATH`, uses `lite/ledger.py`: units added with risk tags and info; existing names skipped). Output is paged (`offset`, `limit`) and partial when units exceed the cap or the file cap is hit. Test/vendored/generated (obj, dist, target) files stay in the inventory but not in units.
Unit graph acyclic by construction: a unit only merges atoms whose dependency levels differ by at most 1 (proof sketch in code header); a fallback flag `unit_graph_cycle` exists but never fired.

## Real runs (timings on this machine, single process)
| input | source | files / loc | units | edges | cycles | time |
|---|---|---|---|---|---|---|
| `/home/user/eval/modern2/build` (our 7 apps, read-only) | local | 37 / 1,382 (8 languages) | 17 | 17 | 0 | 0.5 s |
| pyparsing 3.1.2 sdist | PyPI | 124 / 36,107 (python + 1 .h) | 38 | 157 | 1 (9 files, 8,163 loc) | 1.4-1.9 s |
| commons-lang3 3.14.0 sources jar | Maven Central | 246 / 86,607 (java) | 94 | 452 | 5 (largest 43 files, 44,635 loc) | 2.7 s |
Every unit's deps precede it in order (checked). 

## Honest findings
- Oversize units: 7 (pyparsing) and 24 (commons-lang3) exceed 500 lines, almost all single big files (a 700-line file cannot be split by a file-level planner) plus the real cycles; they are flagged `oversize_file` / `oversize_cycle` and listed in `partial_reasons`. Splitting by class/function is future work.
- commons-lang3 has a 43-file cycle (StringUtils/ArrayUtils/Validate/... mutual use). Before stripping comments and strings the cycle was 73 files: javadoc mentions created false edges, so type-name edges are still an over-approximation (common class names, same-package token use). Cycle sizes are an upper bound for JVM/C#/PHP.
- Not done (still P2 scope): tree-sitter/`jdeps` ground truth for the 90% precision/recall target (edges NOT yet checked against `jdeps` or import ground truth), comparison to a hand-made unit list, claim checker (C5), playbook A/B. The 26 tests check edges on constructed cases only.
- Edges miss reflection, DI/XML wiring, dynamic imports, codegen. Risk tags are keyword hints; they over-tag (e.g. `amount`, `balance`).
- Playbooks are written from our experiment notes and the task list, not yet validated by an agent run.
