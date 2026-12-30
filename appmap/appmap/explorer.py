"""Breadth-first crawl. To reach a screen again: restart the app and replay the
actions that led there, checking the screen identity on arrival.

Restarting gives a fresh HOME, but anything the app keeps elsewhere (a server,
a database) is not reset. Use a VM snapshot for that.
"""
from __future__ import annotations

import os
import re
import shutil
import tempfile
from collections import deque
from dataclasses import dataclass, field

from .drivers.base import Driver, DriverError
from .graph import Graph
from .identity import find, fingerprint, key
from .model import Effect, Screen
from .safety import reason_to_block


@dataclass
class Limits:
    actions: int = 200
    screens: int = 50
    depth: int = 8
    rows: int = 1        # sample this many rows per list


@dataclass
class Result:
    actions: int = 0
    restarts: int = 0
    replay_failures: int = 0
    truncated: list[str] = field(default_factory=list)


SECRET = re.compile(r"TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|_KEY$|APIKEY|^AWS_|^SSH_|^GPG_|KUBECONFIG", re.I)


def isolated_env(home: str) -> dict[str, str]:
    """The app's environment: a throwaway HOME, no credentials, no system bus."""
    env = {k: v for k, v in os.environ.items() if not SECRET.search(k)}
    env["HOME"] = home
    for name in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME"):
        env.pop(name, None)
    env["DBUS_SYSTEM_BUS_ADDRESS"] = "unix:path=/nonexistent"
    # GSettings are stored by a background service outside HOME, so without
    # this a setting changed by one click survives the restart.
    env["GSETTINGS_BACKEND"] = "memory"
    # Keep file dialogs inside the app's own process, where we can see them.
    env["GTK_USE_PORTAL"] = "0"
    return env


class Explorer:
    def __init__(self, driver: Driver, argv: list[str], graph: Graph, tracer=None,
                 limits: Limits | None = None, test_text: str = "test", deny: str | None = None):
        self.driver, self.argv, self.graph, self.tracer = driver, argv, graph, tracer
        self.limits, self.test_text = limits or Limits(), test_text
        self.result = Result()
        self.home: str | None = None
        self.screen: Screen | None = None
        self.queue: deque = deque()
        self.paths: dict[str, list] = {}
        self.why = ""
        self.seen: dict[str, Screen] = {}
        self.deny = re.compile(deny, re.I) if deny else None

    def _restart(self) -> None:
        self.driver.close()
        self._drop_home()
        self.home = tempfile.mkdtemp(prefix="appmap-home-")
        env = isolated_env(self.home)
        if self.tracer:
            self.tracer.set_cwd(self.home)
        argv = self.tracer.wrap(self.argv) if self.tracer else self.argv
        self.driver.launch(argv, env)
        self.screen = self.driver.snapshot()
        self.result.restarts += 1

    def _drop_home(self) -> None:
        if self.home:
            shutil.rmtree(self.home, ignore_errors=True)
            self.home = None

    def _discover(self, screen: Screen, path: list) -> str:
        sid = fingerprint(screen)
        if sid in self.paths:
            return sid
        if len(self.paths) >= self.limits.screens:
            self.result.truncated.append("screen limit")
            return sid
        shot = f"screen-{sid}.png"
        if not self.driver.screenshot(os.path.join(self.graph.directory, shot)):
            shot = ""
        self.graph.add_screen(screen, shot)
        self.paths[sid] = path
        self.seen[sid] = screen
        rows = 0
        for element in screen.elements:
            for action in element.actions:
                blocked = reason_to_block(screen, element, self.deny)
                if element.role == "listitem" and not blocked:
                    rows += 1
                    if rows > self.limits.rows:
                        blocked = "row not sampled"
                if blocked:
                    self.graph.add_edge(sid, sid, action, element.role, element.name, "blocked", blocked)
                elif len(path) >= self.limits.depth:
                    self.result.truncated.append("depth limit")
                else:
                    self.queue.append((sid, action, key(screen, element), element.name))
        return sid

    def _perform(self, wanted, action) -> None:
        element = find(self.screen, wanted)
        if element is None:
            raise DriverError("control not found")
        # A replay or a changed record can put a different name in the same place.
        if reason_to_block(self.screen, element, self.deny):
            raise DriverError("control is now unsafe to press")
        self.driver.act(element, action, self.test_text)
        self.screen = self.driver.snapshot()

    def _go_to(self, sid: str) -> bool:
        self.why = ""
        if self.screen is not None and self.screen == self.seen.get(sid):
            return True
        try:
            self._restart()
            for wanted, action in self.paths[sid]:
                self._perform(wanted, action)
        except DriverError as error:
            self.screen, self.why = None, str(error)
            return False
        if fingerprint(self.screen) != sid:
            self.why = f"arrived on {self.screen.title!r} instead"
            return False
        return True

    def run(self) -> Result:
        try:
            self._restart()
            self._discover(self.screen, [])
            while self.queue:
                if self.result.actions >= self.limits.actions:
                    self.result.truncated.append("action limit")
                    break
                source, action, wanted, name = self.queue.popleft()
                if not self._go_to(source):
                    self.result.replay_failures += 1
                    self.graph.add_edge(source, source, action, wanted[0], name, "unreached", self.why)
                    continue
                self._step(source, action, wanted, name)
        finally:
            self.driver.close()
            self._drop_home()
            self.graph.export()
        self.result.truncated = sorted(set(self.result.truncated))
        return self.result

    def _step(self, source, action, wanted, name) -> None:
        element = find(self.screen, wanted)
        name = element.name if element else name
        mark = self.tracer.mark() if self.tracer else 0
        self.result.actions += 1
        status, note, target = "ok", "", source
        try:
            self._perform(wanted, action)
            target = self._discover(self.screen, self.paths[source] + [(wanted, action)])
            if target not in self.paths:
                status, note, target = "unexplored", "screen limit", source
        except DriverError as error:
            status, note = ("failed", str(error)) if self.driver.alive() else ("exited", "the app closed")
            self.screen = None
        effects = self.tracer.effects_since(mark) if self.tracer else []
        # Each restart has a new throwaway HOME; show it as ~ so runs compare.
        if self.home:
            effects = [Effect(e.kind, e.target.replace(self.home, "~")) for e in effects]
        self.graph.add_edge(source, target, action, wanted[0], name, status, note, effects)
