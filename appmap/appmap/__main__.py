"""python3.12 -m appmap {inspect|explore} [options] -- command to start the app"""
from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile

VIRTUAL = "APPMAP_VIRTUAL"


def main() -> int:
    parser = argparse.ArgumentParser(prog="appmap", description="Map a Linux desktop app.")
    parser.add_argument("command", choices=["inspect", "explore"])
    parser.add_argument("--out", default="appmap-out")
    parser.add_argument("--max-actions", type=int, default=200)
    parser.add_argument("--rows", type=int, default=1, help="rows to open per list")
    parser.add_argument("--no-trace", action="store_true")
    parser.add_argument("--deny", help="regex of extra control names never to press")
    parser.epilog = "Put the app's command line after --"
    # Split by hand: argparse.REMAINDER would swallow our own options.
    argv = sys.argv[1:]
    cut = argv.index("--") if "--" in argv else len(argv)
    args, app = parser.parse_args(argv[:cut]), argv[cut + 1:]
    if not app:
        parser.error("give the app's command after --")

    from .explorer import isolated_env

    # Paths must survive the app starting in another directory.
    app = [os.path.abspath(a) if os.sep in a and os.path.exists(a) else a for a in app]
    args.out = os.path.abspath(args.out)

    # Always a private virtual display: the crawler must never touch your desktop.
    if not os.environ.get(VIRTUAL):
        missing = [tool for tool in ("xvfb-run", "dbus-run-session", "xdotool") if not shutil.which(tool)]
        if missing:
            parser.error(f"install {', '.join(missing)} (see README)")
        # The throwaway HOME is set before the session bus starts, so services
        # the bus starts for the app don't see your real one.
        with tempfile.TemporaryDirectory(prefix="appmap-session-") as home:
            env = {**isolated_env(home), VIRTUAL: "1", "GDK_BACKEND": "x11"}
            env.pop("WAYLAND_DISPLAY", None)
            return subprocess.call(["xvfb-run", "-a", "-s", "-screen 0 1280x800x24", "dbus-run-session", "--",
                                    sys.executable, "-m", "appmap", *sys.argv[1:]],
                                   env=env, stderr=None if os.environ.get("APPMAP_DEBUG") else subprocess.DEVNULL)

    from .drivers.atspi import AtspiDriver
    from .drivers.base import DriverError

    driver = AtspiDriver()
    try:
        if args.command == "inspect":
            driver.launch(app, dict(os.environ))  # already isolated by the outer run
            screen = driver.snapshot()
            print(screen.title)
            for element in screen.elements:
                print("  " * element.depth + f"{element.role} {element.name!r} {' '.join(element.actions)}")
            return 0

        from .explorer import Explorer, Limits
        from .graph import Graph
        tracer = None
        if not args.no_trace:
            from .trace import Tracer
            tracer = Tracer(os.path.join(args.out, "trace"))
            if not tracer.available():
                print("warning: strace unavailable, no effects will be recorded")
                tracer = None
        try:
            graph = Graph(args.out)
        except (ValueError, sqlite3.Error) as error:
            print(f"error: {error}")
            return 1
        result = Explorer(driver, app, graph, tracer,
                          Limits(actions=args.max_actions, rows=args.rows), deny=args.deny).run()
        print(f"screens={len(graph.screens())} actions={result.actions} restarts={result.restarts} "
              f"replay_failures={result.replay_failures} truncated={result.truncated or 'no'}")
        print(f"report: {os.path.join(args.out, 'report.md')}")
        return 0
    except DriverError as error:
        print(f"error: {error}")
        return 1
    finally:
        driver.close()


if __name__ == "__main__":
    sys.exit(main())
