"""Readable exports of a map: map.json and a Markdown report with a diagram."""
from __future__ import annotations

import json
import os

from .store import Store


def _clean(text: str) -> str:
    return (text or "(untitled)").replace('"', "'").replace("|", "/").replace("\n", " ")


def markdown(screens: list[dict], edges: list[dict]) -> str:
    titles = {s["id"]: s["title"] for s in screens}
    lines = ["# Application map", "", f"{len(screens)} screens, {len(edges)} actions.", "",
             "```mermaid", "flowchart LR"]
    lines += [f'  s{s["id"]}["{_clean(s["title"])}"]' for s in screens]
    lines += [f'  s{e["source"]} -->|"{_clean(e["name"])}"| s{e["target"]}'
              for e in edges if e["status"] == "ok" and e["source"] != e["target"]]
    lines += ["```", "", "## Screens", ""]
    for screen in screens:
        lines.append(f"### {screen['title'] or '(untitled)'} (`{screen['id']}`)")
        if screen["screenshot"]:
            lines.append(f"![{_clean(screen['title'])}]({screen['screenshot']})")
        for edge in (e for e in edges if e["source"] == screen["id"]):
            line = f"- {edge['action']} {edge['role']} **{edge['name']}**"
            if edge["status"] != "ok":
                line += f" [{edge['status']}{': ' + edge['note'] if edge['note'] else ''}]"
            elif edge["target"] != screen["id"]:
                line += f" -> {titles.get(edge['target'], '?')}"
            lines.append(line)
            lines += [f"  - {kind}: `{target}`" for kind, target in edge["effects"]]
        lines.append("")
    return "\n".join(lines)


def export(store: Store) -> str:
    screens, edges = store.screens(), store.edges()
    brief = [{k: v for k, v in s.items() if k not in ("elements", "revealed")} for s in screens]
    with open(os.path.join(store.directory, "map.json"), "w", encoding="utf-8") as handle:
        json.dump({"screens": brief, "edges": edges}, handle, indent=2)
    path = os.path.join(store.directory, "report.md")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(markdown(screens, edges))
    return path
