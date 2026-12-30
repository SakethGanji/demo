"""Shared types. Drivers produce Screens; the explorer and graph consume them."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Element:
    id: int                  # valid for one snapshot only
    role: str                # normalized: button, checkbox, textbox, tab, menuitem, listitem, label, window, dialog, group...
    name: str
    path: tuple[int, ...]    # child indexes from the window root
    depth: int
    enabled: bool = True
    checked: bool | None = None
    actions: tuple[str, ...] = ()   # "click", "type"
    value: str = ""


@dataclass
class Screen:
    title: str
    elements: list[Element] = field(default_factory=list)


@dataclass(frozen=True)
class Effect:
    kind: str    # file_write | file_delete | exec | connect
    target: str
