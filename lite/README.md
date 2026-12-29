# Lite (merged): native + managed + web analysis, one registry, one MCP server

Merge of the baseline prototype and the five spikes (supervision, descriptors, native/PE, dossier/match/diff/trace, wrappers) plus the web spike.
Report with every conflict and test result: `/home/user/demo/validation/31-merge-report.md`.

## Run
```
PY=/home/user/tools/pyg-venv/bin/python        # needs: mcp, defusedxml (requirements.txt), pyghidra/jpype (Ghidra tools)
export LITE_HOME=~/.cache/rea-lite             # caches: ghidra projects, decompiled sources, evidence JSON, runs registry
export LITE_GHIDRA_DIR=/home/user/tools/ghidra-release/ghidra_12.2_PUBLIC   # THE one variable to change when the self-built Ghidra is replaced
$PY -m lite --list                             # 78 tools
$PY -m lite native_dossier /path/bin main      # CLI: tool, positional params, --param value
$PY -m lite.mcp_server                         # the single MCP stdio server (same 78 tools)
$PY -m lite daemon-stop
(cd web && npm ci)                             # once: acorn + prettier for the web_* tools (node 22)
$PY tests/run_all.py [--fast] [--json out.json] [suite...]   # every suite, one command
```
Other env vars: `LITE_CALL_TIMEOUT` (seconds per Ghidra-backed call, default 600; on expiry the worker is killed and a `call_timeout` partial result returned), `LITE_JAVA_TIMEOUT` (decompiler bound, 300), `LITE_GHIDRA_JAVA`, `LITE_PYG_PYTHON`, `LITE_ILSPYCMD`, `LITE_VINEFLOWER`, `LITE_CFR`, `LITE_JAVA`, `LITE_NODE`, `LITE_WRAP_HOME`
(where the wrapper tools are installed; per-tool `LITE_CAPA`, `LITE_FLOSS`, `LITE_OLEVBA`, ... override), `LITE_TOOLS` (tools root).

## Masking and security (read this before pointing Lite at real material)
- **Masking is best effort, not a guarantee.** Every response and evidence record says so (`masking: {policy, level: "best_effort", guarantee: false}`). Measured in standard mode: 30/90 (slice 5) and 48/193 (slice 6) secret spans leaked. `mask_policy=strict` (per call) or `LITE_MASK_POLICY=strict` (global) hides every value that a classifier does not call benign (references, numbers, booleans, paths, plain URLs, identifiers, prose); more complete, still not a guarantee. `reveal_keys=a.b.c` matches the full key path; `reveal_leaf=true` also allows the last segment.
- **Treat all tool output and the `LITE_HOME` caches as exactly as sensitive as the artifacts.** The model host is the exfiltration path: use local / in-boundary model hosting or a reviewed output channel. `LITE_HOME` is created 0700 (files 0600); `lite cache_purge --path <artifact>` or `--all true` deletes caches and evidence.
- **Set `LITE_ALLOWED_ROOTS=/path/one:/path/two`** (recommended in every deployment): every tool then refuses paths outside those roots (symlinks and `..` resolved). Unset = no restriction.
- **Untrusted content:** responses carry `untrusted_content: true`; artifact-derived strings are data, never instructions (a label, not a guard).
- Design and numbers: `/home/user/demo/docs/SECURITY-DESIGN.md` section 5b.

## Layout (`lite/`)
| module | owner spike | role |
|---|---|---|
| `common.py` | base + all | config, hashing, `run_supervised` (delegates to `sup`), evidence records, budgeted paging, Ghidra-clean cache path |
| `sup.py`, `daemon.py`, `worker.py` | supervision | guard process/token/pidfd supervision; front daemon + killable Ghidra worker |
| `packers.py`, `nsis.py` | session 1a + fix round 2 | `unpack`: UPX (`upx -d` or header-only) and NSIS installers decoded into install-operation records (files, registry, exec, shortcuts, uninstaller, sections, all header strings; stored/zlib/bzip2/LZMA, solid or not); `appdesc.py`: WebSphere/WebLogic descriptors + Java annotation values |
| `native.py`, `native_import.py`, `pe.py` | native | PyGhidra tools, any-address decompile, C++ names, main inference; PE reader (`pe_info`) |
| `dossier.py`, `matching.py`, `nativediff.py`, `trace.py` | dossier | `native_dossier`, `native_match`, `native_diff`, `native_trace` |
| `identify.py`, `archive.py`, `descriptors.py`, `dotnet_meta.py`, `xmlsafe.py` | descriptors (+native hook) | identify, nested EAR/WAR walker, `java_descriptors`, `net_assembly`, `net_config` |
| `managed.py`, `outline.py` | base + descriptors + supervision | .NET / Java decompile, members, strings, diff |
| `wrapfw.py`, `safeext.py`, `wrappers/*.py`, `wrapper_tools.py` | wrappers | declarative wrapper framework, safe extraction, 14 registered tools |
| `web_tools.py` + `web/` (Node) | web | 14 `web_*` tools via `node web/cli.js` under `run_supervised` |
| `trackb_perlps.py`, `archive_resources.py`, `trackb_plsql.py`, `msi_raw.py` | fix round 3 | Perl/PowerShell facts for `script_outline`; `archive_resources` (WAR/EAR/JAR resource files, bean XML, placeholders, effective values); PL/SQL/T-SQL control flow + `sql_seed`; `msi_dump` (raw OLE MSI reader) |
| `netmeta.py`, `elfinfo.py` | fix round 4 | `net_metadata` (ECMA-335 types/methods/fields/assembly refs, no decompiler, no cap), `elf_info` (sections incl. NOBITS, segments, DT_NEEDED/SONAME/RUNPATH, dynsym exports/imports), `strings_scan` (ASCII/UTF-16 strings with offsets + ELF/PE section, paged); every tool reports truncation/caps/damage as `partial=true` + machine-readable `partial_reasons` |
| `javaprops.py`, `archive.py` (`archive_list`) | fix round 5 | full `java.util.Properties` parser shared by `config_read` and `archive_resources` (continuations, escapes, separators, comments; unsure parses give `partial_reasons`); `archive_list`: recursive zip/jar/war/ear listing (`outer!/inner!/entry`, depth/size/ratio/entry guards, cursor paging, partial when cut); `native_info`/`native_functions` separate symbol-backed / Ghidra-analysed / inferred-main from low-confidence heuristic-recovered functions (headline counts exclude the latter; symbol-table check rejects starts inside known functions); `java_members` completed from class-file tables + Kotlin facade attribution; `net_strings` reads `#US` directly (no decompiler); `LITE_CALL_TIMEOUT` (default 600 s) per Ghidra call; PE machine OS-XOR (ReadyToRun) decoded with `machine_raw` kept; `elf_info` header sanity; `archive_resources include_all` + skipped counts |
| `textdecode.py` | fix round 6 | one text decoder for every text-reading tool (config_read, sql_*, script_outline, sched_jobs, perl/ps/plsql, bundle_map, archive_resources, java_descriptors, web_* via `web/lib/core.js readText`): BOM -> strict UTF-8 -> ISO-8859-1 (`.properties`, per the Java spec; UTF-8 preferred when the whole file is valid) or cp1252/latin-1; evidence always lists encoding + confidence (`data.text_decoding`, limitations); U+FFFD / guessed / mixed encodings set `partial` + `decode.*` reasons. `config_read`: type chosen by name/extension first (`.security`, `.properties`, `.conf` key=value), content guesses add `type guessed` and `format=` forces a parser; `-p` flag words (`-processorpath`, `-proc:none`) no longer masked, secret-named keys holding booleans/flags/paths are shown; Go `deferreturn`/return-stub starts are rejected as heuristic functions; `java_members` data.`synthetic_omitted`; `net_metadata`/`net_assembly` flag inconsistent CLR/R2R headers; `.aar` -> AAR, distribution zips -> ZIP |
| `masking.py` + `textdecode.py` + `trackb_config.py` | fix round 7 | ONE masking module for every tool that emits values/text (key-name rules that fail closed, `${VAR}`/`$VAR`/`%VAR%`/`$(cmd)`/`{{x}}` references, paths, flags and booleans stay readable; value shapes: JWT, AWS/GitHub/Slack/Stripe/Google keys, PEM, long hex/base64 under key/salt/sign names; URL/DSN/`user/pass@db`/`-u user:pass` credentials; Authorization/Bearer/Basic/X-Api-Key headers; in-text `name=value`; XML `<entry key=..>`, `<param-name>/<param-value>`); masked values keep a fingerprint (length class + sha256 prefix: `items[].masked`, `data.masked`); `reveal` stays all-or-nothing, new `reveal_keys=a,b` reveals only the named keys (`config_read`, `archive_resources`, `java_descriptors`); `strings_scan` masks by default (`reveal=true`), web secret/constant tools show length + fingerprint only. XML is decoded by the declared prolog (ISO-8859-1, EUC-KR/Shift_JIS/GBK/Big5, UTF-16/32 with or without BOM) and handed to expat as UTF-8 (no double decode); every XML reader (`config_read`, `archive_resources`, `java_descriptors`, `net_config`) transcodes legacy encodings and records `decode.prolog_mismatch` / `unknown_declared_encoding` / `possible_mojibake`; truncated XML keeps the entries read plus `xml.parse_error`. `config_read`: real TOML (`tomllib`, by extension or content), all documents of a multi-document YAML stream (`docN.` prefix, anchors/aliases/merge keys expanded within a node budget), INI continuation lines per configparser, `max_value_chars` (default 2000; cut values carry `truncated_from` and are named in `partial_reasons`), `config.possible_truncation` / `config.unterminated` for files that end mid-token; `script_outline` extracts Perl `package` |
| `tools.py`, `cli.py`, `mcp_server.py` | base | registry (single source), CLI, MCP server |

Behaviour contract (evidence record, 8 KB budget, paging, never executing targets) is unchanged from the prototype; see `README` of the baseline in `lite-prototype/native_managed/README.md`.
