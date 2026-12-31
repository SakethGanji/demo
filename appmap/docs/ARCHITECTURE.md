# Architecture

```
                 cli
      ┌──────┬────┴─────┬──────────────┐
  explorer recorder  flows(replay)   query · report · containerize
      └──────┴────┬─────┘                    │
               session ──────────► store ◄───┘
        ┌─────────┼─────────┐        (SQLite map)
     driver     tracer    policy
```

- **model** holds the shared types and imports nothing else.
- **session** is the only code that acts on an app. Safety and tracing are applied
  there, so the crawler, recorder and replay cannot differ.
- **store** is the hand-off: the crawler and recorder write the map; query, report
  and containerize only read it.

## Extending it

| To add | Do this | Contract |
|---|---|---|
| A platform (Windows, macOS, web) | Subclass `Driver`, register in `drivers/__init__.py` or pass `--driver module:Class` | `drivers/base.py` |
| A tracer (Procmon, ETW, proxy) | Subclass `Tracer`, register in `tracing/__init__.py` or pass `--tracer module:Class` | `tracing/base.py` |
| Safety rules | Subclass `Policy`, override `reason_to_block`, pass `--policy module:Class` (or use `--deny`) | `safety.py` |
| Which states are one screen | Subclass `Matcher`, override `stripped` or `similarity`, pass `--matcher module:Class` | `match.py` |
| A report or analysis | Read `store.screens()` and `store.edges()` | `store.py` |

`tests/fakes.py` shows both interfaces implemented in about 60 lines. The driver
can be loaded with `--driver tests.fakes:FakeDriver`. The fake tracer is wired to
the fake driver by the tests; a real tracer is constructed with a log directory.

A new driver must: give each control a normalized role (listed in `model.py`),
report only visible controls, let `snapshot()` settle before returning, raise
`DriverError` on failure, and stop only processes it started.

## Not yet general

These are platform assumptions that a further port will have to move behind an
interface:

- `session.isolated_env` isolates through environment variables (one set for
  Windows, one for Linux).
- `cli.on_virtual_display` uses Xvfb and a private D-Bus session; Windows has no
  equivalent and runs on the real desktop.
- Tracers are per platform: `strace` on Linux; `etw` on Windows, which needs
  administrator rights and finds the app as its own child process.
- `containerize` uses `dpkg` and writes an Ubuntu Dockerfile.
- Effects cover files, processes and connections. Registry keys and database
  queries would be new effect kinds.
