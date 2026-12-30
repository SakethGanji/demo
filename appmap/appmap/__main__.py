"""python3.12 -m appmap {inspect|explore} [options] -- command to start the app"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys

VIRTUAL = "APPMAP_VIRTUAL"


def main() -> int:
    parser = argparse.ArgumentParser(prog="appmap", description="Map a Linux desktop app.")
    parser.add_argument("command", choices=["inspect", "explore"])
    parser.add_argument("--out", default="appmap-out")
    parser.add_argument("--max-actions", type=int, default=200)
    parser.add_argument("--rows", type=int, default=1, help="rows to open per list")
    parser.add_argument("--no-trace", action="store_true")
    parser.add_argument("--show", action="store_true", help="use your own display instead of a hidden one")
    parser.epilog = "Put the app's command line after --"
    # Split by hand: argparse.REMAINDER would swallow our own options.
    argv = sys.argv[1:]
    cut = argv.index("--") if "--" in argv else len(argv)
    args, app = parser.parse_args(argv[:cut]), argv[cut + 1:]
    if not app:
        parser.error("give the app's command after --")

    # Default to a private virtual display, so the crawler never touches your desktop.
    if not args.show and not os.environ.get(VIRTUAL):
        missing = [tool for tool in ("xvfb-run", "dbus-run-session") if not shutil.which(tool)]
        if missing:
            parser.error(f"install {', '.join(missing)} (see README), or pass --show")
        env = {**os.environ, VIRTUAL: "1", "GDK_BACKEND": "x11"}
        env.pop("WAYLAND_DISPLAY", None)
        return subprocess.call(["xvfb-run", "-a", "-s", "-screen 0 1280x800x24", "dbus-run-session", "--",
                                sys.executable, "-m", "appmap", *sys.argv[1:]],
                               env=env, stderr=subprocess.DEVNULL if not os.environ.get("APPMAP_DEBUG") else None)

    from .drivers.atspi import AtspiDriver
    from .drivers.base import DriverError

    driver = AtspiDriver()
    try:
        if args.command == "inspect":
            driver.launch(app, dict(os.environ))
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
        graph = Graph(args.out)
        result = Explorer(driver, app, graph, tracer,
                          Limits(actions=args.max_actions, rows=args.rows)).run()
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
