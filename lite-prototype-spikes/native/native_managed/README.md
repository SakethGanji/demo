# Lite: native + managed analysis prototype

Thin wrappers over real engines (Ghidra via PyGhidra, ilspycmd, Vineflower/CFR) with our own evidence, budget and
supervision layer. Python (3.12-compatible code; run under the pyghidra venv, 3.13), ~1,560 code lines in `lite/`.

## Run
```
export LITE_HOME=~/.cache/rea-lite            # caches: ghidra projects, decompiled sources, evidence JSON
PY=/home/user/tools/pyg-venv/bin/python       # any python works for the CLI; the Ghidra daemon always uses LITE_PYG_PYTHON
$PY -m lite --list
$PY -m lite identify  /home/user/eval/native/license_O2_stripped
$PY -m lite native_find_constant /home/user/eval/native/license_O2_stripped 0x6799eb4f
$PY -m lite native_decompile /home/user/eval/native/loan_O0 lookup_rate_bp
$PY -m lite native_read_bytes /home/user/eval/native/loan_O0 RATE_TABLE --fmt '<qqiI' --count 4
$PY -m lite net_diff  v1/Acme.Bank.dll v2/Acme.Bank.dll
$PY -m lite java_strings app.war --sql-only
$PY -m lite page <next_cursor>                # next page of a truncated result
$PY -m lite daemon-stop
$PY -m lite.mcp_server                        # MCP stdio server, same 19 tools (official mcp SDK, tested with 2.4.0)
$PY tests/selftest.py [native|managed|robust] # self-test on the SEEN samples; $PY tests/mcp_smoke.py
```
External tools are located via env vars (defaults in `lite/common.py`): `LITE_GHIDRA_DIR`, `LITE_GHIDRA_JAVA` (JDK 25),
`LITE_PYG_PYTHON`, `LITE_ILSPYCMD`, `LITE_VINEFLOWER`, `LITE_CFR`, `LITE_JAVA`.

## Layout
- `common.py` config, SHA-256, supervised child processes, evidence records, budgeted paging
- `identify.py` header parsing (ELF/PE/.NET CLR/ZIP/class), hardening, packer/obfuscator/compiler hints
- `native.py` PyGhidra tools + import child + function recovery; `daemon.py` persistent session daemon (unix socket)
- `managed.py` .NET (ilspycmd) and Java (Vineflower/CFR) tools; `outline.py` source outliner + semantic diff
- `tools.py` registry/dispatch; `cli.py`; `mcp_server.py`

## Behaviour contract
- Every result: `id` (sha256 of canonical JSON of tool, engine+version, input sha256, command, params, full result),
  `engine`, `input{path,sha256,size}`, `command`, `params`, `limitations`, `partial`, `unknown`, `raw_output` (full result on disk),
  `bytes_returned`, `next_cursor`. Default budget 8 KB, summary first.
- Targets are never executed. Children run in their own process group with timeout, RSS limit (polled), output cap, group SIGKILL.
- Ghidra import/analysis runs in a killable child (900 s, 6 GB RSS cap); results cached per SHA-256; the daemon serves queries in-memory.
