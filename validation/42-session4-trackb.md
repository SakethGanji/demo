# Session 4 / Track B: source and system comprehension (Lite)

Tools (registered in lite/tools.py via lite/trackb_tools.py; all return budgeted evidence records with cursors, static analysis only, secret-like values masked unless `reveal=true`):
`sql_outline`, `sql_deps`, `sql_rules`, `script_outline`, `sched_jobs`, `config_read`, `bundle_map`.

## Libraries
| library | license | use |
|---|---|---|
| sqlglot 30.41 | MIT | CREATE TABLE columns/types/constraints, view queries (T-SQL and Oracle dialects) |
| PyYAML 6.0 | MIT | YAML compose with SafeLoader (line numbers, no object construction) |
| defusedxml 0.7.1 (already present) | PSF | Control-M XML parsing |
| stdlib shlex, expat, zipfile | - | shell tokenising, XML config with line numbers, archive entries |
Rejected: bashlex (GPLv3), so shell parsing is shlex plus a small line scanner. Added to lite/requirements.txt: sqlglot, PyYAML.

## Size (honest numbers)
Production: 1661 physical lines / 1526 non-blank in lite/trackb_*.py (7 files). This is OVER the 1,500 stop line; I stopped adding features at that point. Tests: tests/s4_trackb.py 188 lines plus fixtures in tests/s4_fixtures (sql, scripts, sched, conf, bin jar, src).

## Tests
`tests/s4_trackb.py` registered in run_all as `s4_trackb` (fast): 92 PASS / 0 FAIL (31 s). test_registry updated (+7 tools), 18/18 pass.
Covers: outline of T-SQL and PL/SQL (tables/PK/FK/check/index/view/function/proc OUT params/trigger events), invalid SQL -> partial=true, deps (reads/writes/calls/temp tables/params used, graph with unresolved callees), rules (thresholds, CASE, ROUND/FLOOR/TRUNC styles, constants, date calls, error codes with line numbers), shell/ksh/batch facts and call graph, heredoc skipped, cron/Control-M/Autosys graph with cycle and dangling flags, config in six formats with classes and masking, bundle cross-reference (scheduler->script, jar->table, source->host/port/config key), 8 KB budget and paging for every tool.
Hostile (all pass, no crash, <8 KB per page): 6.8 MB SQL with 36k procs (2-5 s, truncated at 4 MB, partial=true), random-byte .sql/.sh/.xml, 60k-deep nested parentheses, 5 MB shell script (8 s, first 60k logical lines, partial), 20k-deep XML, XML entity bomb (DTD entities refused), YAML alias bomb, 3000-deep YAML, 3 MB single-line config, malformed crontab, empty file, missing path (structured error).
Two ReDoS-style quadratic regexes were found by these tests and fixed (bounded token classes).

## Limits (constructs that fail or degrade)
- SQL: procedural bodies are not parsed into ASTs (sqlglot only keeps them as commands); reads/writes/calls come from regexes on comment+string-blanked text. Dynamic SQL (EXECUTE IMMEDIATE, sp_executesql) is flagged, not resolved. Cursor/variable-driven table names, synonyms, schema search paths unresolved. DEFAULT/identity/computed-column options sqlglot rejects fall back to regex column splitting (partial=true, no constraint detail). sqlglot normalises type names (INT shows as INTEGER). ALTER TABLE ADD CONSTRAINT/FK is ignored. Object end is found by GO or `/` batch separators or the next CREATE; a file with neither, containing a CREATE inside a string or a nested CREATE, can mis-split. PL/SQL package members are split by a line-start PROCEDURE/FUNCTION heuristic. `=` comparisons need an IF/WHEN/WHERE-style context to count as a rule. DB2/MySQL/Postgres dollar-quoted bodies are not specifically handled.
- Shell: `$(...)`, eval, computed command names and aliases are not resolved; heredoc detection is per line; case/select constructs are scanned as plain lines; csh/fish and PowerShell are not supported; batch `for /f` bodies and delayed expansion are approximate; only the first 60k logical lines are analysed.
- Schedulers: Control-M calendars/ODATE and Autosys lookbacks/box semantics are listed, not evaluated; the XML detector needs JOB/TASK elements (other vendors' XML needs the attribute aliases extended); cron has no declared dependencies; Quartz 6/7-field cron is flagged as unparsed or invalid.
- Config: classes are heuristics; YAML aliases expand once (alias targets of mappings are skipped and flagged partial); nginx include/map/if are flattened not evaluated; TOML is read as INI (no nested tables); JSON is not handled.
- bundle_map: matching is by case-insensitive identifier token, so common words used as object names give false references; symbols under 4 characters and a generic-word list are ignored; binaries and archives match on printable strings only (archives: entry names and first 2 MB of each entry, 32 MB budget).
