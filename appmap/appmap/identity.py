"""When are two screens the same screen?

Two customer records must map to one node, so record data is left out: label
text, typed values, checked state, row names, and whatever follows ":" or " - "
in a title. Repeated rows collapse into one.
"""
from __future__ import annotations

import hashlib
import re

from .model import Element, Screen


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


def key(screen: Screen, element: Element) -> tuple[str, str, int]:
    """Finds the same control again on a later visit: role, name and position
    among controls sharing both. Rows are found by position, not by record."""
    name = "" if element.role == "listitem" else template(element.name)
    nth = 0
    for other in screen.elements:
        if other.id == element.id:
            break
        other_name = "" if other.role == "listitem" else template(other.name)
        if other.role == element.role and other_name == name:
            nth += 1
    return element.role, name, nth


def find(screen: Screen, wanted: tuple[str, str, int]) -> Element | None:
    for element in screen.elements:
        if element.role == wanted[0] and element.actions and key(screen, element) == wanted:
            return element
    return None
