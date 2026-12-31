# appmap

Maps a desktop app (which screens exist, which controls lead where, what each
action does underneath), records and replays flows, and drafts a container for
it. See [PLAN.md](PLAN.md) for where this is going and
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for how to extend it.

**Status:** small prototype, tested on Linux and, with a small test app only, on
Windows (see [Windows](#windows)).
No AI model and no API key needed.

## Setup (Ubuntu 24.04)

```bash
sudo apt install python3-gi gir1.2-atspi-2.0 gir1.2-gtk-3.0 at-spi2-core \
                 xvfb xauth dbus-x11 xdotool strace imagemagick
```

Use the system Python (the one `python3-gi` is installed for). Apps run on a
hidden virtual display, so the tool never touches your own desktop.

**Reused driver (optional):** `--driver freefall` controls apps through
[Freefall](https://github.com/walidboulanouar/freefall)'s client, built
unmodified by `scripts/build_freefall.py`. It is the default on Windows. On Linux it currently finds less than the default driver,
which has taken over its careful password handling and press actions. See
[docs/freefall-driver.md](docs/freefall-driver.md).

## Windows

Needs git, Python 3.12 and Rust with the MSVC build tools.

```bat
python scripts\build_freefall.py
python -m appmap explore -- powershell -NoProfile -ExecutionPolicy Bypass -File demo_app\shop.ps1
```

On Windows the driver is `freefall`, the tracer is `etw` and there is no virtual
display: **the app opens on your real desktop**. `containerize` drafts no
container there; it writes `manifest.json`, a list of the files, programs and
connections that were observed. The app gets a throwaway `USERPROFILE`, `APPDATA`,
`LOCALAPPDATA` and `TEMP`, but the registry, and programs that ask Windows for
known folders instead of reading those variables, may still reach your real
ones. Use a disposable machine.

**Effects need an administrator prompt.** The tracer uses Event Tracing for
Windows, which ships with Windows; nothing is downloaded. Without administrator
rights it says so, nothing is recorded, and `verify` refuses a flow that has
effects (`--tracer none` checks screens and text only, and says effects were not
checked). Its session is named `appmap-etw-<pid>` (`logman query -ets`) and is
stopped on exit, also by a small watcher process if appmap is killed.

`.github/workflows/appmap-windows.yml` builds the client and runs inspect,
explore, record and verify against `demo_app/shop.ps1` on a `windows-latest`
runner, and passes, including file, child process and connection effects on the
right actions (the runner is elevated; the non-administrator path is only
covered by a unit test). No real application has been tried. Known limits:

- Effects are those of the process appmap starts and its children. Work done by
  a service, or handed to an already running program, is not seen. Writes through
  memory-mapped files, UDP and registry changes are not recorded.
- A control other than a plain button that opens a modal box can hang the client.
- Title bar buttons are recognized by their English names.

## The loop

Run from this folder. `APP` here is the bundled test app.

```bash
appmap() { /usr/bin/python3.12 -m appmap "$@"; }
APP="/usr/bin/python3.12 demo_app/shop.py"

appmap explore -- $APP                       # crawl: writes appmap-out/report.md
appmap record export-report -- $APP          # you pick each step from a list
appmap verify appmap-out/flows/export-report.json -- $APP    # PASS, or what changed
appmap route Alice                           # how to get to a screen
appmap search delete                         # where is something
appmap containerize -- $APP                  # manifest, Dockerfile, start.sh
```

Then check the container behaves the same:

```bash
docker build --target verify -t shop-verify appmap-out/container
docker run -v "$PWD":/opt/appmap:ro -w /opt/appmap shop-verify python3 -m appmap \
  verify appmap-out/flows/export-report.json --out /tmp/out -- /usr/bin/python3.12 /app/shop.py

docker build --target runtime -t shop appmap-out/container
docker run -p 127.0.0.1:6080:6080 shop       # open http://127.0.0.1:6080/vnc.html
```

The VNC view has no password, so keep it bound to `127.0.0.1`.

`appmap inspect -- some-app` shows what can be read from an app. Run it first: if
it lists little, this tool cannot do much with that app.

`verify` compares screens, on-screen text and effects (`--ignore-text` for apps
with clocks or other changing content). The app receives only a few environment
variables; pass others with `--env NAME`.
`--help` on any command lists its options.

## Safety: read before pointing it at a real app

For a POC on a test copy, `--allow-all` (or `export APPMAP_ALLOW_ALL=1`) turns the
name-based rules off: Delete, Send and Pay get pressed for real. Only your own
`--deny` list still applies.

**It presses buttons.** Controls with names like Delete, Discard, Replace, Send,
Pay, Run or Quit are skipped, but a name is a weak guard: **Save** and anything
called something unexpected will be pressed. The app gets a throwaway `HOME` and
working directory and only a short list of environment variables, but
**this is not a sandbox**: it can still reach your files by absolute path, the
network, and any server or database it is configured for. Only run it in a
throwaway VM or container, with a test account and fake data.

The trace and screenshots can contain sensitive data. They stay on your disk.

## What has been checked

`make test` and `make lint` (ruff).

| App | Result |
|---|---|
| `demo_app/shop.py` (ours, known answers) | All 5 screens, Delete never pressed, effects on the right actions, two crawls give the same map |
| The same, containerized | A recorded 7-step flow passes inside the generated image; noVNC page served |
| Mousepad (GTK 3) | Menus and the Open and Save As dialogs found; capped at 30 actions |
| GNOME Calculator (GTK 4) | Keys work; two header buttons cannot be pressed |

## Known limits

- **Only GTK apps on Linux have been tried.** Qt, Java, Electron and Wine are untested.
- Custom-drawn or remote-desktop screens expose nothing to read.
- Screen matching is structural. States of one window (same title and kind) that
  are alike once open menus are ignored count as one screen (`--similarity`,
  default 0.9; `--matcher exact` turns this off). Large pages that share a title
  and differ in a control or two will be merged, though new controls are still
  tried. Screens that differ only in text are merged too (`verify` does compare
  the text).
- Recording is guided (you choose from a list). Watching someone use the app with
  a mouse is not built.
- `containerize` is a heuristic draft. It misses files the app imports or reads
  that are not on its command line, and has only been run on the test app.
- Effects are matched to actions by time. Background work can land on the wrong
  one, and writes to files opened earlier (databases, logs) are missed.
- Restarting resets `HOME` only, not server or database state.
- `explore` restarts only when it has to, so what the app saved earlier in a crawl
  can carry over and change later effects. Use `--always-restart` to avoid that.
- A click can go astray if something inside the app's own window covers a control.
- Processes that detach into their own session are not stopped.
- Windows: passes with the test app only. macOS: not started. A trial of cua is noted in
  [docs/cua-evaluation.md](docs/cua-evaluation.md).

## Goal-driven runs (experimental, Linux)

`scripts/agent_skydive.py` runs Freefall's AI loop (copied unchanged into
`vendor/freefall`) and stands in as its model: each request is written to a
folder, and an outside agent reads the prompt and screenshot and writes the
reply. No API key is needed. The script's docstring has the commands.

    pip install ./vendor/freefall      # in a virtual environment
    python scripts/build_freefall.py   # the desktop client

- Whatever answers the requests sees the screen. Use fake data.
- Freefall's Linux background mode only presses named controls. Some, such as
  GTK list rows, cannot be pressed, and a pointer click stops the task.
- `--pointer` allows clicks and keys anywhere in the app, on a virtual screen the
  run starts for itself. It needs a second client build
  (`python scripts/build_freefall.py --pointer`), which switches on a mode
  Freefall's authors keep disabled because it has not been tried on a real
  desktop. Do not use that build on your own screen.
- The offline checker cannot confirm that a finished task really is finished.
- The map that `explore` builds is not yet given to the model.
