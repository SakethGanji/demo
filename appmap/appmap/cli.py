"""Command line. Commands that run the app re-run themselves on a private virtual
display first, so your own desktop is never driven."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from . import containerize, drivers, match, query, report, tracing
from .drivers import DriverError
from .explorer import Explorer, Limits
from .flows import Flow, replay
from .plugins import load
from .recorder import record
from .session import Session, isolated_env
from .store import Store

VIRTUAL = "APPMAP_VIRTUAL"
WINDOWS = sys.platform == "win32"   # no virtual display there
POLICIES = {"default": "appmap.safety:Policy"}


def parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--out", default="appmap-out", help="where the map is kept")
    running = argparse.ArgumentParser(add_help=False, parents=[common])
    running.add_argument("--driver", default="freefall" if WINDOWS else "atspi", help="name or module:Class")
    running.add_argument("--tracer", default="etw" if WINDOWS else "strace", help="name, module:Class, or none")
    running.add_argument("--deny", help="regex of extra control names never to press")
    running.add_argument("--allow-all", action="store_true", default=os.environ.get("APPMAP_ALLOW_ALL") == "1",
                         help="press everything, including Delete, Send and Pay (or set APPMAP_ALLOW_ALL=1)")
    running.add_argument("--policy", default="default", help="module:Class replacing the safety rules")
    running.add_argument("--env", action="append", default=[], metavar="NAME",
                         help="pass this environment variable to the app (repeatable)")

    main = argparse.ArgumentParser(prog="appmap", description="Map, record, verify and containerize apps.",
                                   epilog="Commands that start the app take its command line after --")
    commands = main.add_subparsers(dest="command", required=True)

    def add(name, parent, help):
        return commands.add_parser(name, parents=[parent], help=help)

    add("inspect", running, "print what can be read from the app's first screen")
    explore = add("explore", running, "crawl the app and write a new map")
    explore.add_argument("--max-actions", type=int, default=200)
    explore.add_argument("--rows", type=int, default=1, help="rows to open per list")
    explore.add_argument("--always-restart", action="store_true",
                         help="restart before each action on a changed screen: slower, nothing carries over")
    add("record", running, "record a named flow, choosing each step").add_argument("name")
    verify = add("verify", running, "replay a flow and report any difference")
    verify.add_argument("flow", help="path to the flow file")
    verify.add_argument("--ignore-text", action="store_true",
                        help="don't compare on-screen text (for clocks and other changing content)")
    verify.add_argument("--allow-risky", action="store_true", help="also press steps confirmed when recorded")
    add("containerize", common, "write a manifest and draft Dockerfile from the map")
    add("search", common, "find screens and controls by name").add_argument("text")
    route = add("route", common, "show how to get to a screen")
    route.add_argument("destination")
    route.add_argument("--from", dest="start")
    for name in ("explore", "record"):
        sub = commands.choices[name]
        sub.add_argument("--matcher", default="near", help="near, exact, or module:Class")
        sub.add_argument("--similarity", type=float, default=0.9,
                         help="how alike (0-1) two states of a window must be to count as one screen")
    return main


RUNS_APP = {"inspect", "explore", "record", "verify"}
TAKES_APP = RUNS_APP | {"containerize"}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    # Split by hand: argparse.REMAINDER would swallow our own options.
    cut = argv.index("--") if "--" in argv else len(argv)
    args, app = parser().parse_args(argv[:cut]), argv[cut + 1:]
    if args.command in TAKES_APP and not app:
        parser().error("give the app's command after --")
    # Paths must survive the app starting in another directory.
    app = [os.path.abspath(a) if (os.sep in a or "/" in a) and os.path.exists(a) else a for a in app]
    if WINDOWS:
        for stream in (sys.stdout, sys.stderr):   # control names can be outside the console's code page
            stream.reconfigure(errors="replace")
    elif args.command in RUNS_APP and not os.environ.get(VIRTUAL):
        return on_virtual_display(argv, tuple(args.env))
    try:
        return run(args, app)
    except (DriverError, ValueError, OSError, sqlite3.Error, re.error) as error:
        print(f"error: {error}")
        return 1


def on_virtual_display(argv: list[str], extra_env: tuple[str, ...]) -> int:
    missing = [tool for tool in ("xvfb-run", "dbus-run-session", "xdotool") if not shutil.which(tool)]
    if missing:
        print(f"error: install {', '.join(missing)} (see README)")
        return 1
    command = ["dbus-run-session", "--", sys.executable, "-m", "appmap", *argv]
    if not os.environ.get("APPMAP_DEBUG"):
        # The message bus is very chatty. Silence it, but keep our own errors.
        command = ["sh", "-c", 'exec 3>&2 2>/dev/null; exec dbus-run-session -- sh -c \'exec "$@" 2>&3\' sh "$@"',
                   "sh", *command[2:]]
    # The throwaway HOME is set before the session bus starts, so services the
    # bus starts for the app don't see your real one.
    with tempfile.TemporaryDirectory(prefix="appmap-session-") as home:
        passed = (*extra_env, "APPMAP_DEBUG", "APPMAP_FREEFALL_BIN", "APPMAP_ALLOW_ALL")
        env = {**isolated_env(home, passed), VIRTUAL: "1", "GDK_BACKEND": "x11"}
        return subprocess.call(["xvfb-run", "-a", "-s", "-screen 0 1280x800x24", *command], env=env)


def session_for(args, app: list[str]) -> Session:
    tracer = tracing.create(args.tracer, os.path.join(os.path.abspath(args.out), "trace"))
    if tracer is None and args.tracer != "none":
        print(f"warning: {args.tracer} cannot run here, no effects will be recorded")
    policy = load(args.policy, POLICIES, "policy")(args.deny)
    if args.allow_all:
        policy.allow_all = True
        print("allow-all: risky buttons WILL be pressed, for real")
    return Session(drivers.create(args.driver), app, tracer, policy, env=tuple(args.env))


def existing_map(directory: str) -> Store:
    if not os.path.exists(os.path.join(directory, "map.db")):
        raise ValueError(f"no map in {directory}; run explore or record first")
    return Store(directory)


def verify(args, app: list[str]) -> int:
    flow = Flow.load(args.flow)
    with session_for(args, app) as session:
        unchecked = session.tracer is None and any(step.effects for step in flow.steps)
        if unchecked and args.tracer != "none":
            print("error: the flow records effects but they cannot be traced here (--tracer none to skip)")
            return 2
        if unchecked:
            for step in flow.steps:
                step.effects = []
        differences = replay(session, flow, allow_risky=args.allow_risky, check_text=not args.ignore_text)
    for line in differences:
        print(f"DIFF {line}")
    # On Windows tracing needs administrator rights, so say when nothing was checked.
    untraced = unchecked or (WINDOWS and session.tracer is None)
    skipped = [what for what, off in (("effects", untraced), ("text", args.ignore_text)) if off]
    note = f", {' and '.join(skipped)} NOT checked" if skipped else ""
    print(f"{flow.name}: {'FAIL' if differences else 'PASS'} ({len(flow.steps)} steps{note})")
    return 1 if differences else 0


def run(args, app: list[str]) -> int:
    if args.command == "inspect":
        with session_for(args, app) as session:
            screen = session.restart()
            print(screen.title)
            for element in screen.elements:
                print("  " * element.depth + f"{element.role} {element.name!r} {' '.join(element.actions)}")
        return 0

    if args.command == "explore":
        store = Store(args.out, match.create(args.matcher, args.similarity))
        with session_for(args, app) as session:
            limits = Limits(actions=args.max_actions, rows=args.rows, reuse=not args.always_restart)
            result = Explorer(session, store, limits).run()
        print(f"screens={len(store.screens())} actions={result.actions} restarts={result.restarts} "
              f"replay_failures={result.replay_failures} truncated={result.truncated or 'no'}")
        print(f"report: {report.export(store)}")
        return 0

    if args.command == "record":
        store = Store(args.out, match.create(args.matcher, args.similarity))
        with session_for(args, app) as session:
            flow = record(session, store, args.name)
        report.export(store)
        if not flow.steps:
            print("nothing recorded")
            return 1
        print(f"saved {len(flow.steps)} steps to {flow.save(os.path.join(args.out, 'flows'))}")
        return 0

    if args.command == "verify":
        return verify(args, app)

    store = existing_map(args.out)
    if args.command == "containerize":
        if WINDOWS:   # no container to draft, but what was observed is still worth listing
            target = os.path.join(args.out, "manifest.json")
            with open(target, "w", encoding="utf-8") as handle:
                json.dump(containerize.observed(store.edges(), app), handle, indent=2)
            print(f"no container is drafted for a Windows app; observed dependencies are in {target}")
            return 0
        target = os.path.join(args.out, "container")
        found = containerize.write_bundle(store.edges(), app, target)
        print("\n".join(f"- {note}" for note in found["advice"]))
        print(f"wrote {target}/ (manifest.json, Dockerfile, start.sh)")
    elif args.command == "search":
        for screen, name in query.search(store.screens(), args.text):
            print(f"{screen}: {name}")
    else:
        path = query.route(store.screens(), store.edges(), args.destination, args.start)
        if path is None:
            print("no known way there")
            return 1
        for number, edge in enumerate(path, 1):
            print(f"{number}. {edge['action']} {edge['role']} {edge['name']!r}")
        print(f"{len(path)} steps")
    return 0
