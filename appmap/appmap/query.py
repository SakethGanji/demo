"""Ask the map questions: where is something, and how do I get there."""
from __future__ import annotations

from collections import deque


def search(screens: list[dict], text: str) -> list[tuple[str, str]]:
    """(screen title, matching title or control name) pairs."""
    wanted = text.casefold()
    hits = []
    for screen in screens:
        names = [screen["title"], *(e["name"] for e in screen["elements"])]
        hits += [(screen["title"], name) for name in dict.fromkeys(names) if wanted in name.casefold()]
    return hits


def route(screens: list[dict], edges: list[dict], destination: str,
          start: str | None = None) -> list[dict] | None:
    """Fewest actions from the first screen (or one titled `start`) to a screen
    whose title contains `destination`. None if the map knows no way."""
    def titled(text):
        return [s["id"] for s in screens if text.casefold() in s["title"].casefold()]

    # Some controls only exist after another action on the same screen (a menu).
    opening = {(s["id"], role, name): [{"action": a, "role": r, "name": n} for a, r, n in via]
               for s in screens for role, name, via in s.get("revealed", [])}
    goals = set(titled(destination))
    origins = titled(start) if start else [s["id"] for s in screens[:1]]
    queue = deque((origin, []) for origin in origins)
    seen = set(origins)
    while queue:
        here, path = queue.popleft()
        if here in goals:
            return path
        for edge in edges:
            if edge["source"] == here and edge["status"] == "ok" and edge["target"] not in seen:
                seen.add(edge["target"])
                before = opening.get((here, edge["role"], edge["name"]), [])
                queue.append((edge["target"], path + before + [edge]))
    return None
