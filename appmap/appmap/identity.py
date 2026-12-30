"""When are two screens, or two controls, the same one?

Two customer records must map to one screen, so record data is left out: label
text, typed values, checked state, row names, and whatever follows ":" or " - "
in a title. Repeated rows collapse into one.
"""
from __future__ import annotations

import hashlib
import re

from .model import Element, Screen, Target


def template(text: str) -> str:
    return re.sub(r"\d+", "#", text).strip().casefold()


def title_template(title: str) -> str:
    return template(re.split(r":| [-–—] ", title, maxsplit=1)[0])


def shape(screen: Screen) -> list[str]:
    lines: list[str] = []
    skip_below: int | None = None
    for element in screen.elements:
        if skip_below is not None:
            if element.depth > skip_below:
                continue
            skip_below = None
        if element.role == "window":
            continue
        if element.role == "listitem":
            line = f"{element.depth} listitem"
            skip_below = element.depth
            if lines and lines[-1] == line:
                continue
        elif element.role in ("label", "textbox", "password", "group"):
            line = f"{element.depth} {element.role}"
        else:
            line = f"{element.depth} {element.role} {template(element.name)}"
        lines.append(line)
    return lines


def fingerprint(screen: Screen) -> str:
    text = "\n".join([title_template(screen.title), *shape(screen)])
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def _name(element: Element) -> str:
    return "" if element.role == "listitem" else template(element.name)  # rows go by position


def key(screen: Screen, element: Element) -> Target:
    """Role, name and position among the controls sharing both."""
    nth = 0
    for other in screen.elements:
        if other.id == element.id:
            break
        if other.role == element.role and _name(other) == _name(element):
            nth += 1
    return Target(element.role, _name(element), nth)


def find(screen: Screen, wanted: Target) -> Element | None:
    for element in screen.elements:
        if element.role == wanted.role and element.actions and key(screen, element) == wanted:
            return element
    return None
