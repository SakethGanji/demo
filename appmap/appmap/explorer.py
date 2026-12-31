"""Breadth-first crawl, restarting as little as it can, since starting the app is
usually the slow part. It first tries the controls of the screen it is on, then
walks to the next screen by clicks it has already seen work, and only otherwise
restarts the app and replays the actions that led there. Every arrival is checked.

States the store counts as one screen (an open menu, say) are still told apart
here, and any control not yet seen on that screen is queued.

Restarting gives a fresh HOME, but anything the app keeps elsewhere (a server,
a database) is not reset. Use a VM snapshot for that.
"""
from __future__ import annotations

import os
import sys
import time
from collections import Counter, deque
from dataclasses import dataclass, field

from .drivers.base import DriverError
from .identity import fingerprint, key
from .match import controls
from .model import CLICK, Screen, Target
from .session import BLOCKED, OK, Session
from .store import Store


def _progress(*what) -> None:
    """With APPMAP_DEBUG set, say what is being done, to find where a crawl stalls."""
    if os.environ.get("APPMAP_DEBUG"):
        print(time.strftime("%H:%M:%S"), *what, file=sys.stderr, flush=True)


@dataclass
class Limits:
    actions: int = 200
    screens: int = 50
    depth: int = 8
    rows: int = 1        # how many rows to open per list
    reuse: bool = True   # False: restart before every action on a changed screen


@dataclass
class Result:
    actions: int = 0
    restarts: int = 0
    replay_failures: int = 0
    truncated: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Pending:
    source: str
    target: Target
    action: str
    label: str
    state: str = ""   # fingerprint of the exact state the control was seen in


class Explorer:
    def __init__(self, session: Session, store: Store, limits: Limits | None = None):
        self.session, self.store, self.limits = session, store, limits or Limits()
        self.result = Result()
        self.queue: deque[Pending] = deque()
        self.paths: dict[str, list[Pending]] = {}   # how to get to each state
        self.first_seen: dict[str, Screen] = {}
        self.seen: dict[str, set] = {}               # screen -> controls already handled
        self.moves: dict[str, list] = {}             # state -> [(click, state it led to)]

    def run(self) -> Result:
        try:
            self._restart()
            self.store.clear()   # only once the app has actually started
            self._discover(self.session.screen, [])
            while self.queue:
                if self.result.actions >= self.limits.actions:
                    self.result.truncated.append("action limit")
                    break
                self._try(self._next())
        finally:
            self.session.close()
        self.result.truncated = sorted(set(self.result.truncated))
        return self.result

    def _restart(self) -> None:
        self.session.restart()
        self.result.restarts += 1

    def _next(self) -> Pending:
        """A control of the screen we are on, else the oldest one waiting."""
        if self.limits.reuse and self.session.screen is not None:
            for index, step in enumerate(self.queue):
                if self.session.screen == self.first_seen[step.state]:
                    del self.queue[index]
                    return step
        return self.queue.popleft()

    def _walk_to(self, state: str) -> bool:
        """Get there by known clicks, without restarting. False if that did not work."""
        if not self.limits.reuse or self.session.screen is None:
            return False
        start = fingerprint(self.session.screen)
        if self.session.screen != self.first_seen.get(start):
            return False   # typed or toggled since: not a screen we know the way from
        routes, found = deque([(start, [])]), {start}
        while routes:
            here, route = routes.popleft()
            for step, there in self.moves.get(here, []):
                if there in found:
                    continue
                if there != state:
                    found.add(there)
                    routes.append((there, [*route, (step, there)]))
                    continue
                for click, arrives in [*route, (step, there)]:
                    _progress("walk", click.target.role, click.target.name)
                    outcome = self.session.perform(click.target, click.action)
                    if outcome.status != OK or self.session.screen != self.first_seen[arrives]:
                        return False
                return True
        return False

    def _discover(self, screen: Screen, path: list[Pending], after: tuple | None = None) -> str | None:
        """Record a state and queue its new controls. None once over the screen limit."""
        if self.session.screen.truncated:
            self.result.truncated.append("screen too large")
        state, sid = fingerprint(screen), self.store.match(screen)
        if state in self.paths:
            return sid
        if sid not in self.seen and len(self.seen) >= self.limits.screens:
            self.result.truncated.append("screen limit")
            return None
        sid = self.store.add_screen(screen, self.session, after)
        self.paths[state], self.first_seen[state] = path, screen
        seen = self.seen.setdefault(sid, set())
        rows: Counter = Counter()   # per list
        for identity, element in controls(screen):
            for action in element.actions:
                blocked = self.session.policy.reason_to_block(screen, element)
                if element.role == "listitem" and not blocked:
                    rows[element.path[:-1]] += 1
                    if rows[element.path[:-1]] > self.limits.rows:
                        blocked = "row not sampled"
                if (identity, action) in seen:
                    continue
                if not (len(path) >= self.limits.depth and not blocked):
                    seen.add((identity, action))   # past the depth limit, a shorter way may turn up
                if blocked:
                    self.store.add_edge(sid, sid, action, element.role, element.name, BLOCKED, blocked)
                elif len(path) >= self.limits.depth:
                    self.result.truncated.append("depth limit")
                else:
                    self.queue.append(Pending(sid, key(screen, element), action, element.name, state))
        return sid

    def _go_to(self, state: str) -> str:
        """Returns why it failed, or "" on success."""
        # Skip the restart only if nothing at all differs, typed values and toggles included.
        if self.session.screen is not None and self.session.screen == self.first_seen[state]:
            return ""
        if self._walk_to(state):
            return ""
        try:
            self._restart()
        except DriverError as error:
            return str(error)
        for step in self.paths[state]:
            _progress("replay", step.action, step.target)
            outcome = self.session.perform(step.target, step.action)
            if outcome.status != OK:
                return f"{step.label!r}: {outcome.note}"
        if fingerprint(self.session.screen) != state:
            return f"arrived on {self.session.screen.title!r} instead"
        return ""

    def _try(self, step: Pending) -> None:
        why = self._go_to(step.state)
        if why:
            self.result.replay_failures += 1
            self.store.add_edge(step.source, step.source, step.action, step.target.role, step.label,
                                "unreached", why)
            return
        self.result.actions += 1
        before = self.session.screen
        _progress("try", step.action, step.target.role, step.target.name)
        outcome = self.session.perform(step.target, step.action)
        destination, status, note = step.source, outcome.status, outcome.note
        if status == OK:
            found = self._discover(self.session.screen, self.paths[step.state] + [step],
                                   (before, step.action, step.target.role, step.label))
            if found is None:
                status, note = "unexplored", "screen limit"
            else:
                destination = found
                after = fingerprint(self.session.screen)
                if step.action == CLICK and after != step.state:
                    self.moves.setdefault(step.state, []).append((step, after))
        label = outcome.element.name if outcome.element else step.label
        self.store.add_edge(step.source, destination, step.action, step.target.role, label,
                            status, note, outcome.effects)
