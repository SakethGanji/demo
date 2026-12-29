# 83 - py_disasm (static Python bytecode analysis)

Tool `py_disasm(path, kind, module, function, max_items, reveal, reveal_keys)` in `lite/lite/pydisasm.py` (one line registers it in `tools.py`). No delivered code is imported or executed.

## Design
- Input: `.pyc`, wheel/zipapp/zip (shebang-prefixed zipapps work), or a directory of them. Guards: 16 MB per pyc, 256 MB total, 5000 entries per archive, compression ratio 200, 2000 files per directory, marshal depth 120, 3M objects, collection lengths checked against remaining bytes.
- Magic table CPython 3.8-3.14; unknown magic rejected with a partial reason (never a traceback).
- Own bounded marshal reader (layouts 3.8-3.10 and 3.11+) yields code-object facts for ANY supported version. If the magic equals the running interpreter, `marshal.loads` + `dis` give opcode-level facts (calls, decorators, comparisons, env reads, fields, DB ops) and `--function NAME` annotated disassembly.
- Other versions (older or newer than the runtime): names, line numbers, constants, class detection by code flags, env-name candidates; `partial_reasons` `pyd.opcode_analysis_unavailable` / `pyd.magic_newer_than_runtime`; `--function` says disassembly unavailable (partial).
- Rows: module/function/class (bases), constants per function, compare (operator + constant operands), call targets with constant args, route (FastAPI/Flask decorators: path, methods incl. `methods=[...]`), decorator calls, field (class attribute defaults, annotated flag), env (`os.getenv`, `environ.get`, `environ[...]`), dbop (`op.*`, `sa.Column/Table/...`). Paging via the shared cursor; `max_items` cap is partial.
- Masking: string VALUES through `mask_literal` / `mask_value(field name, value)`; identifier, key and env-variable names are never masked; `reveal_keys=<field>` reveals one.

## Tests (`tests/test_py_disasm.py`, in `run_all.py --fast`)
Fixtures generated at run time with CPython 3.13 (runtime), 3.12, 3.11; wheel (sourceless), zipapp with shebang, directory, hostile pycs (unknown magic, truncated, deep nesting, huge length). The secret-shaped default is generated at run time. 3.14 "newer magic" is synthetic (3.13 body, 3.14 magic number). Python 3.8-3.10 layouts are implemented but NOT tested here (no interpreter installed).
Real: `/home/user/eval/modern/delivered/app4/` `app.pyz` and `kycsvc-0.9.3-py3-none-any.whl` (sourceless, 11 modules each: 22 functions, 3 classes, 6 routes, 14 DB ops, 19 fields) analysed without errors; answer key not used.

## Limits
Call/decorator tracking is a small token tracker over `dis` output (no full stack simulation; computed names and `getattr` unresolved; bare-name decorators only for a known list). Python 3.14 real pycs untested (own reader assumes the 3.11+ layout; 3.14 may add marshal types, which then give a partial reason).
