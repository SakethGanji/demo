# Python (source, .pyc only, or frozen)

Tools: `py_disasm` (bytecode; stdlib `marshal`/`dis`), `config_read`, `script_outline`, `script_secrets`, `sql_outline`, `unit_planner` (ast-based graph).
```
lite unit_planner SRC --out plan.json
lite py_disasm app/module.cpython-312.pyc        # needs the matching minor version to read; see below
lite script_secrets SRC
```
## Traps
- **.pyc needs the matching interpreter**: a 3.12 `.pyc` magic cannot be loaded by 3.11/3.13; use the exact minor version to `marshal.load`/`dis`. `py_disasm` reports the magic; do not "decompile" with a wrong version and trust it.
- **Decimal / float**: `round()` is banker's (half-even) and works on the binary float (`round(2.675, 2) == 2.67`). Java `HALF_UP` is not it. `Decimal` context precision (28) and `ROUND_HALF_EVEN` default; check `getcontext()` changes at import time. `int / int` is float in Py3, floor `//` for negatives differs from Java/C.
- **Dates**: naive vs aware `datetime`, `utcnow()` (naive!), `strftime('%Z')` empty for naive, `time.mktime` uses TZ env, `%d/%m` locale-free but `%c %x` locale-dependent.
- **Encodings**: `open()` uses `locale.getpreferredencoding()` (Py3.15+ default UTF-8 mode); `errors='replace'`, `surrogateescape`, `bytes` vs `str` in `json.dumps(ensure_ascii=True)`; `sys.stdout` encoding when piped.
- **Config vs code**: `os.environ.get('X', default)` default wins when unset; `argparse` defaults; settings modules overridden by env at import time; hardcoded constants shadowing config files.
- **Silent errors**: bare `except:`, `except Exception: pass`, `subprocess.run` without `check=True` (exit codes masked), pipelines `a | b` (exit code of b only; `set -o pipefail` absent).
- **Dict/set order**: dict insertion order is stable (3.7+) but sets of str are hash-randomised per process (`PYTHONHASHSEED`): output order in the original may be nondeterministic -> flaky in difftest, flag it.
- **Dynamic**: `getattr`, `importlib`, `exec`, decorators registering routes: import graph misses them; read `entry_points`, route decorators, `urlpatterns`.
## Target notes
Python -> Java/.NET: Decimal -> BigDecimal/decimal with explicit scale and rounding mode; `str.format`/f-string float formatting (`%.2f` rounds the binary value) differs from `String.format`/`ToString("F2")` in rare ties.
## Verify
cli adapter (argv, stdin, files) and http adapter (WSGI/ASGI served inside the sandbox). Record with the original's own interpreter and `PYTHONHASHSEED=0`, `TZ=UTC`, `LC_ALL=C.UTF-8`; replay with the same.
