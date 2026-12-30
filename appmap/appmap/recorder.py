"""Guided recording: the app's controls are listed, you choose, it acts and
records. (Watching someone use the app with the mouse is not built yet.)"""
from __future__ import annotations

from collections.abc import Callable

from .flows import Flow, shown, step_for, take_step
from .identity import fingerprint
from .model import TYPE
from .session import OK, Session
from .store import Store

HELP = "number = press it, number text = type text, q = save and stop"


def record(session: Session, store: Store, name: str,
           ask: Callable[[str], str] = input, say: Callable[[str], None] = print) -> Flow:
    flow = Flow(name, "")   # rejects a bad name before any work is done
    session.restart()
    flow.start = store.add_screen(session.screen, session)
    say(HELP)
    while session.screen is not None:
        controls = [e for e in session.screen.elements if e.actions]
        say(f"\n== {session.screen.title}")
        for number, element in enumerate(controls, 1):
            risk = session.policy.reason_to_block(session.screen, element)
            say(f"{number:3}  {element.role} {element.name!r}" + (f"   ! {risk}" if risk else ""))
        try:
            choice, _, text = ask("> ").strip().partition(" ")
        except EOFError:
            break
        if choice == "q":
            break
        if not choice.isdigit() or not 1 <= int(choice) <= len(controls):
            say(HELP)
            continue
        element = controls[int(choice) - 1]
        action = element.actions[0]
        if action == TYPE and not text:
            say("add the text after the number")
            continue
        step = step_for(session, element, action, text)
        if session.policy.reason_to_block(session.screen, element):
            if ask(f"{element.name!r} looks risky. Type yes to press it: ").strip() != "yes":
                continue
            step.risky = True
        outcome = take_step(session, store, step, allow_risky=step.risky)
        for effect in outcome.effects:
            say(f"     {effect.kind}: {effect.target}")
        if outcome.status != OK:
            say(f"     {outcome.status}: {outcome.note}")
            break   # a step that did not work is not part of the flow
        step.screen, step.effects = fingerprint(session.screen), outcome.effects
        step.shows = shown(session.screen)
        flow.steps.append(step)
    return flow
