# The Freefall driver

On Windows, ordinary Win32 and WinForms buttons are clicked with a posted
message from appmap, not through Freefall, which would hang while a message box
the button opened stays up. Other controls go through Freefall, so a menu item
that opens a modal box can still hang.

`--driver freefall` reads and drives an app with the desktop client of
[Freefall](https://github.com/walidboulanouar/freefall) (MIT), built from
unmodified source. In Freefall the client talks to a "brain" that runs an AI
model. Here `appmap/drivers/freefall.py` is the brain: plain Python, no model,
nothing sent off the machine.

```
appmap (brain: ws://127.0.0.1:random)  <-->  freefall client  <-->  the app (accessibility API)
```

Tested on Linux with X11 (Xvfb). **The Windows code has not yet run on Windows.**

## Setup on Linux

```sh
sudo apt install git xvfb xauth dbus at-spi2-core xdotool strace imagemagick python3-gi gir1.2-gtk-3.0
# plus a Rust toolchain, 1.85 or newer (rustup.rs)
python3 scripts/build_freefall.py
python3 -m appmap explore --driver freefall -- /usr/bin/python3.12 demo_app/shop.py
```

The script fetches commit `07f946267b24154658c5506bef07ae13e83a074e` into
`build/freefall/`, checks that the checkout is clean, runs
`cargo build --locked --release -p freefall-linux` and prints the binary's
SHA-256. `--source` fetches from a mirror or a local clone instead of GitHub.
To use a binary built elsewhere, set `APPMAP_FREEFALL_BIN`.

ImageMagick is only needed for screenshots. `python3-gi` is only needed by the
demo app; the driver itself uses the Python standard library.

## Setup on Windows (not yet verified)

Needs git, Rust with the MSVC build tools, and Python 3.12.

```bat
python scripts\build_freefall.py
python -m appmap inspect -- powershell -NoProfile -ExecutionPolicy Bypass -File demo_app\shop.ps1
```

Do **not** install Freefall's MSI for this; build from source.

`tests/test_windows.py` and `.github/workflows/appmap-windows.yml` are meant to
check this on a `windows-latest` runner; no run has started yet.
`scripts/dump_elements.py` prints what the client reports for an app. Expected
gaps, from reading the source:

- The app runs on your real desktop.
- The client picks a window by program name, not process id. The driver refuses
  to start if that program is already running, but it cannot stop another copy
  appearing later. An app whose window belongs to a different process from the
  one started (a launcher or shim) is not found.
- Title-bar buttons (Minimize, Maximize, Close) may be listed as controls and
  pressed or skipped by the crawler.
- Invoking a button that opens a modal dialog may not return until the dialog
  closes.

## Limits (Linux)

The headless client only allows **background mode** on a private app: it acts
through accessibility actions and never moves the pointer or presses keys.

| What | Effect |
|---|---|
| GTK list box rows and notebook tabs have no accessibility action | Cannot be opened. The crawl records them as `failed`, and screens behind them are missed. |
| Tree view cells do have one | These can be pressed. |
| Text is inserted, never replaced | Typing into a non-empty field fails, unless it already holds that text. |
| Password fields | Never read or typed. |
| No checked state | `checked` is always unknown, so replay cannot verify a check box. |
| No window titles in the protocol | Taken from X11 with `xdotool`. |
| Flat element list | Maps and flows made with `atspi` and `freefall` are not interchangeable. |
| At most 150 elements; field values cut at 500 characters by the client | A warning is printed when the list is cut. |
| Images are not listed by the driver; combo boxes and sliders are read-only | |
| A new client per app restart, frames about once a second | Each read waits for a newer frame. |

### Is there another way to click rows and tabs?

Each option was checked in the source and, where possible, against the built
client:

| Route | Result |
|---|---|
| `press #N` | `Get failed`: the element has no action. |
| `focus #N`, then a key | `focus` is refused in background mode, and so are keys. |
| `click X Y`, `double`, `press Return`, `press ctrl+...` | Refused: "background mode on Linux acts on elements only". |
| `--mode drive` | Refused by the headless client ("needs the app's consent flow"). |
| `--mode guide`, `dry-run` | Never act. |

So there is no documented route on Linux. These refusals are Freefall's safety
checks, and this driver does not work around them. Use `--driver atspi` when an
app depends on such rows or tabs.

## For a security reviewer

**Do not use the Windows MSI.** It is unsigned, and it installs an AI brain next
to the client. If nothing answers at the `--brain` address, the installed client
starts that brain, which can send screen contents to a hosted model. A client
built by the script has no bundled brain. In every case the driver listens
before it starts the client.

**Loopback only.** The driver binds `127.0.0.1` on a random port. The client
itself refuses a brain that is not on loopback. The link is unencrypted `ws://`.

**Authentication** is Freefall's "owner proof" (`clients/core/src/owner.rs`), in
both directions. The driver creates a random 256-bit token per launch and gives
it to the client in `FREEFALL_OWNER_TOKEN`. The client sends
HMAC-SHA256(token, "freefall owner app\n" + nonce); the driver answers with the
"brain" form, and the client ignores everything until that checks out. A
connection without a valid proof is closed without a reply. The first verified
client gets the session and the port stops listening.

This protects against other users and against programs that only find the port.
It does not protect against a program running as the same user, which can read
the client's environment. The app under test is such a program: map only apps
you would run anyway, in a disposable machine or container with fake data.

**Consent.** The driver passes `--yes`, which accepts Freefall's question about
who receives the screen. The answer is stored in a temporary HOME made for that
one client, so your `~/.freefall` is not read or written. The client's
environment has no `*_API_KEY` variables.

**Stopping.** The driver stops only the app and client it started. Freefall's
own stops (Esc twice, `kill -USR1`) still work.

**What the client can see.** Private mode limits frames and elements to the one
app process. Frames stay in this process's memory, except screenshots saved into
the map, which show whatever the app shows.

**Trust in upstream.** The build pins the commit, and `Cargo.lock` pins every
dependency by checksum. That does not replace reviewing them.

## Tests

`make test` runs the protocol tests against a stand-in client over a real
socket. The integration test is skipped unless the client has been built.
