"""Which observed states does the map show as one screen?

`identity.fingerprint` stays exact: the crawler and `verify` use it to check they
are where they think. A matcher only decides what is recorded as one screen.

The approach follows Crawljax (github.com/crawljax/crawljax): strip volatile
parts, then call states within a similarity threshold near-duplicates.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from difflib import SequenceMatcher

from .identity import shape, template, title_template
from .model import Element, Screen
from .plugins import load


class Matcher:
    """Subclass and override `similarity` or `stripped` to match differently."""

    def __init__(self, threshold: float = 0.9):
        if not 0 < threshold <= 1:
            raise ValueError("the similarity threshold must be above 0 and at most 1")
        self.threshold = threshold

    def stripped(self, screen: Screen) -> list[str]:
        """The screen's shape without what open menus add."""
        kept, menu = [], None
        for element in screen.elements:
            if menu is not None and element.depth > menu:
                continue
            menu = element.depth if element.role == "menu" else None
            kept.append(element)
        return shape(Screen(screen.title, kept))

    def similarity(self, a: Screen, b: Screen) -> float:
        """0 to 1. Different windows (by title or kind) are never alike."""
        def window(screen):
            kind = screen.elements[0].role if screen.elements else ""
            return kind, title_template(screen.title).strip("*• ")   # "modified" markers

        if window(a) != window(b):
            return 0.0
        return SequenceMatcher(None, self.stripped(a), self.stripped(b), autojunk=False).ratio()


class ExactMatcher(Matcher):
    """Every distinct fingerprint is its own screen."""

    def similarity(self, a: Screen, b: Screen) -> float:
        return 0.0   # equal fingerprints are recognised before a matcher is asked


MATCHERS = {"near": "appmap.match:Matcher", "exact": "appmap.match:ExactMatcher"}


def create(name: str = "near", threshold: float = 0.9) -> Matcher:
    return load(name, MATCHERS, "matcher")(threshold)


def controls(screen: Screen) -> Iterator[tuple[tuple, Element]]:
    """Each element with an identity that holds across states of one screen: what
    contains it, its role and name, and which of those it is."""
    above: list[tuple[int, str, str]] = []
    seen: Counter = Counter()
    for element in screen.elements:
        while above and above[-1][0] >= element.depth:
            above.pop()
        name = "" if element.role == "listitem" else template(element.name)
        inside = (tuple((role, n) for depth, role, n in above if depth), element.role, name)
        yield (*inside, seen[inside]), element
        seen[inside] += 1
        above.append((element.depth, element.role, name))
