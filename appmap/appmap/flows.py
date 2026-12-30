"""A flow is a named list of steps with what was observed after each one.
Replaying it and comparing is how two copies of an app (say, the original and a
containerized one) are shown to behave the same."""
from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field

from .identity import fingerprint, key
from .model import TYPE, Effect, Screen, Target
from .session import OK, Outcome, Session
from .store import Store


@dataclass
class Step:
    action: str
    target: Target
    label: str
    text: str = ""
    screen: str = ""                                  # screen identity afterwards
    shows: list[str] = field(default_factory=list)    # the text on it
    effects: list[Effect] = field(default_factory=list)
    risky: bool = False                               # a person confirmed it while recording


@dataclass
class Flow:
    name: str
    start: str
    steps: list[Step] = field(default_factory=list)

    def __post_init__(self):
        if not re.fullmatch(r"[\w][\w.-]*", self.name):
            raise ValueError(f"flow names use letters, digits, - _ .  (got {self.name!r})")

    def save(self, directory: str) -> str:
        os.makedirs(directory, exist_ok=True)
        path = os.path.join(directory, f"{self.name}.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(asdict(self), handle, indent=2)
        return path

    @classmethod
    def load(cls, path: str) -> Flow:
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
            steps = [Step(**{**s, "target": Target(**s["target"]), "effects": [Effect(**e) for e in s["effects"]]})
                     for s in data["steps"]]
            return cls(data["name"], data["start"], steps)
        except (KeyError, TypeError) as error:
            raise ValueError(f"{path} is not a flow file: {error}") from error


def shown(screen: Screen) -> list[str]:
    """The text a user would read. Screen identity ignores it; verification must not."""
    text = [screen.title]
    text += [e.value if e.role == "textbox" else e.name for e in screen.elements if e.role in ("label", "textbox")]
    return [t for t in text if t]


def take_step(session: Session, store: Store | None, step: Step, allow_risky: bool = False) -> Outcome:
    """Perform one step and, if a store is given, add what happened to the map."""
    before = session.screen
    source = store.add_screen(before, session) if store else ""
    outcome = session.perform(step.target, step.action, step.text if step.action == TYPE else None, allow_risky)
    if store:
        after = (before, step.action, step.target.role, step.label)
        destination = store.add_screen(session.screen, session, after) if outcome.status == OK else source
        store.add_edge(source, destination, step.action, step.target.role, step.label,
                       outcome.status, outcome.note, outcome.effects)
    return outcome


def step_for(session: Session, element, action: str, text: str = "") -> Step:
    return Step(action, key(session.screen, element), element.name, text)


def replay(session: Session, flow: Flow, store: Store | None = None,
           allow_risky: bool = False, check_text: bool = True) -> list[str]:
    """Run a flow and return every difference from what was recorded."""
    session.restart()
    if store:
        store.add_screen(session.screen, session)
    if fingerprint(session.screen) != flow.start:
        return [f"start: a different first screen ({session.screen.title!r})"]
    differences = []
    for number, step in enumerate(flow.steps, 1):
        where = f"step {number} ({step.action} {step.label!r})"
        # Risky steps run only if recorded as confirmed AND allowed now.
        outcome = take_step(session, store, step, allow_risky and step.risky)
        if outcome.status != OK:
            return differences + [f"{where}: {outcome.status}: {outcome.note}"]
        if fingerprint(session.screen) != step.screen:
            differences.append(f"{where}: reached a different screen ({session.screen.title!r})")
        elif check_text and shown(session.screen) != step.shows:
            differences.append(f"{where}: shows {shown(session.screen)}, recorded {step.shows}")
        missing = [e for e in step.effects if e not in outcome.effects]
        extra = [e for e in outcome.effects if e not in step.effects]
        differences += [f"{where}: missing {e.kind} {e.target}" for e in missing]
        differences += [f"{where}: new {e.kind} {e.target}" for e in extra]
    return differences
