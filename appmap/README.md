# appmap

Crawls a desktop app and records a map: which screens exist, which controls lead
where, and what each action does underneath (files written, programs started,
network connections). The full plan is in [PLAN.md](PLAN.md).

**Status:** small prototype. **Linux only.** No AI model and no API key needed.

## Run it

Ubuntu 24.04:

```bash
sudo apt install python3-gi gir1.2-atspi-2.0 gir1.2-gtk-3.0 at-spi2-core \
                 xvfb xauth dbus-x11 xdotool strace imagemagick

/usr/bin/python3.12 -m appmap explore --out appmap-out -- /usr/bin/python3.12 demo_app/shop.py
/usr/bin/python3.12 -m appmap inspect -- mousepad      # just print what it can see
```

Use the system Python (the one `python3-gi` is installed for). The app runs on a
hidden virtual display, so the crawler never touches your own desktop.

Output in `appmap-out/`: `report.md` (diagram and per-screen actions),
`map.json`, `map.db` (SQLite), a screenshot per screen, and the raw trace.

Options: `--max-actions N`, `--rows N` (rows opened per list), `--no-trace`,
`--deny REGEX` (extra names never to press).

## Safety: read before pointing it at a real app

**It presses buttons.** Controls with names like Delete, Discard, Replace, Send,
Pay, Run or Quit are skipped, but a name is a weak guard: **Save** and anything
called something unexpected will be pressed. The app gets a throwaway `HOME` and
working directory, and credential-looking environment variables are removed, but
**this is not a sandbox**: it can still reach your files by absolute path, the
network, and any server or database it is configured for. Only run it in a
throwaway VM or container, with a test account and fake data.

The trace and screenshots can contain sensitive data. They stay on your disk.

## What has been checked

`/usr/bin/python3.12 -m unittest discover -s tests -t .` (the whole suite)

| App | Result |
|---|---|
| `demo_app/shop.py` (ours, known answers) | All 5 screens, Delete never pressed, effects on the right actions, two runs give the same map |
| Mousepad (GTK 3) | Menus and the Open and Save As dialogs found; capped at 30 actions |
| GNOME Calculator (GTK 4) | Keys work; two header buttons cannot be pressed |

## Known limits

- Only GTK apps have been tried. Qt, Java, Electron and Wine are untested.
- Custom-drawn or remote-desktop screens expose nothing to read.
- Screen matching is structural. It can split one screen into several (Mousepad
  shows this: menu states become separate screens) or merge two that differ
  only in text.
- Effects are matched to actions by time. Background work can land on the wrong
  one, and writes to files opened earlier (databases, logs) are missed.
- Restarting resets `HOME` only, not server or database state.
- A click can still go astray if something inside the app's own window covers a control.
- Processes that detach into their own session are not stopped.
- `appmap/drivers/cua.py` is an experiment toward Windows and macOS. It is not
  connected to the crawler. See [docs/cua-evaluation.md](docs/cua-evaluation.md).

## Layout

| File | Job |
|---|---|
| `appmap/drivers/base.py` | What any platform driver must do |
| `appmap/drivers/atspi.py` | Linux driver |
| `appmap/explorer.py` | Crawl, restart and replay |
| `appmap/identity.py` | Are two screens the same? |
| `appmap/safety.py` | What not to press |
| `appmap/trace.py` | What an action did (strace) |
| `appmap/graph.py` | SQLite storage and report |
