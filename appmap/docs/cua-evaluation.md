# cua-driver evaluation (Linux)

Version: `cua-driver==0.87.0` from PyPI (the source clone read alongside it declares 0.88.2).
Host: x86_64 Ubuntu container, Xvfb 1024x768, `dbus-run-session`, at-spi2 2.52, GTK3 apps run with `/usr/bin/python3.12`.

**Result: it works for listing windows, reading the tree, clicking and typing.** The trial driver was never connected to the crawler and was removed; it is in git history (commit 10209f9).

## Ran and worked

- `list_windows` by pid, including a modal dialog as a second window with a higher `z_index`.
- Element tree with role, name, enabled, value and nesting.
- Without a window manager: buttons, check box, radio, menu open and menu item, dialog, typing into an entry, window screenshot.
- With a window manager (matchbox): also notebook tabs, list box row, tree view cell and combo box, using `delivery_mode: "foreground"`.
- Refusals for a disabled button and for a stale element token.

## Did not work, or limits

- Without a window manager, tabs, list row, tree cell and combo box fail: background click returns `background_unavailable`, foreground returns `foreground_unavailable`.
- Check box checked state is not reported, so `Element.checked` is `None` for check boxes. Radio buttons report `selected`.
- `type_text` inserts at the caret (`XY` into `old` gave `XYold`). The driver uses `set_value`, which replaces.
- Many clicks report `effect: unverifiable`. Success has to be judged from the next snapshot.
- Anonymous containers are dropped, so `Element.path` is not the raw accessibility child path and will not match another driver's paths.
- Nesting is parsed from `tree_markdown`, a text format that cua says gets no new fields. A name containing a newline followed by `- ` would be misparsed.
- Finding child processes uses `/proc`, so apps that hand their window to a child are followed on Linux only.

## Not tested

Windows, macOS, Wayland, Qt, Electron, Java, password fields, multi-line text views, scrolling, large trees (the driver raises if the tree is truncated).

## Running it

    uv venv venv && uv pip install --python venv/bin/python cua-driver==0.87.0
    export CUA_DRIVER_BIN=venv/lib/python3.12/site-packages/cua_driver/bin/cua-driver

Telemetry is on by default. The driver sets `DO_NOT_TRACK=1`, `CUA_TELEMETRY=0` and `CUA_DRIVER_RS_TELEMETRY_ENABLED=0` for every process it starts; set them yourself before running the binary by hand. `cua-driver telemetry status` here reported `disabled (source: do_not_track)` and no installation ID.
