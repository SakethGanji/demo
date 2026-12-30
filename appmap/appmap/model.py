"""The vocabulary shared by every part. Nothing here depends on a platform."""
from __future__ import annotations

from dataclasses import dataclass, field

CLICK, TYPE = "click", "type"


@dataclass(frozen=True)
class Element:
    id: int                  # valid for one snapshot only
    role: str                # window, dialog, group, label, button, checkbox, radio, tab, menu,
    name: str                # menuitem, listitem, link, textbox, password
    path: tuple[int, ...]    # child indexes from the window root
    depth: int
    enabled: bool = True
    checked: bool | None = None
    actions: tuple[str, ...] = ()   # CLICK, TYPE
    value: str = ""


@dataclass
class Screen:
    title: str
    elements: list[Element] = field(default_factory=list)
    truncated: bool = False   # too big to read completely


@dataclass(frozen=True)
class Effect:
    kind: str    # file_write | file_delete | exec | connect
    target: str


@dataclass(frozen=True)
class Target:
    """Finds the same control again on a later visit (see identity.key)."""
    role: str
    name: str
    nth: int = 0
