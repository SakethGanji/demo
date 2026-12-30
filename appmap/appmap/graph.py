"""The map: screens are nodes, actions are edges, effects hang off edges. SQLite."""
from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import asdict

from .identity import fingerprint
from .model import Effect, Screen

APP_ID = 0x6170706D
SCHEMA = """
create table if not exists screens(id text primary key, title text, elements text, screenshot text);
create table if not exists edges(
  source text, target text, action text, role text, name text,
  status text, note text, effects text);
"""


class Graph:
    def __init__(self, directory: str):
        os.makedirs(directory, exist_ok=True)
        self.directory = directory
        path = os.path.join(directory, "map.db")
        existed = os.path.exists(path)
        self.db = sqlite3.connect(path)
        if existed and self.db.execute("pragma application_id").fetchone()[0] != APP_ID:
            raise ValueError(f"{path} was not made by appmap; choose another --out")
        self.db.execute(f"pragma application_id = {APP_ID}")
        self.db.executescript("drop table if exists screens; drop table if exists edges;" + SCHEMA)

    def add_screen(self, screen: Screen, screenshot: str = "") -> str:
        sid = fingerprint(screen)
        self.db.execute("insert or ignore into screens values(?,?,?,?)",
                        (sid, screen.title, json.dumps([asdict(e) for e in screen.elements]), screenshot))
        self.db.commit()
        return sid

    def add_edge(self, source, target, action, role, name, status, note="", effects: list[Effect] = ()):
        self.db.execute("insert into edges values(?,?,?,?,?,?,?,?)",
                        (source, target, action, role, name, status, note,
                         json.dumps([[e.kind, e.target] for e in effects])))
        self.db.commit()

    def screens(self):
        return self.db.execute("select id, title, screenshot from screens").fetchall()

    def edges(self):
        rows = self.db.execute("select source,target,action,role,name,status,note,effects from edges").fetchall()
        keys = ("source", "target", "action", "role", "name", "status", "note", "effects")
        return [dict(zip(keys, row[:7] + (json.loads(row[7]),))) for row in rows]

    def export(self) -> None:
        screens, edges = self.screens(), self.edges()
        with open(os.path.join(self.directory, "map.json"), "w") as handle:
            json.dump({"screens": [{"id": s, "title": t, "screenshot": p} for s, t, p in screens],
                       "edges": edges}, handle, indent=2)
        titles = {s: t for s, t, _ in screens}
        clean = lambda text: (text or "(untitled)").replace('"', "'").replace("|", "/").replace("\n", " ")
        lines = ["# Application map", "", f"{len(screens)} screens, {len(edges)} actions.", "",
                 "```mermaid", "flowchart LR"]
        lines += [f'  s{sid}["{clean(title)}"]' for sid, title, _ in screens]
        lines += [f'  s{e["source"]} -->|"{clean(e["name"])}"| s{e["target"]}'
                  for e in edges if e["status"] == "ok" and e["source"] != e["target"]]
        lines += ["```", "", "## Screens", ""]
        for sid, title, shot in screens:
            lines.append(f"### {title or '(untitled)'} (`{sid}`)")
            if shot:
                lines.append(f"![{clean(title)}]({shot})")
            for e in (e for e in edges if e["source"] == sid):
                where = titles.get(e["target"], "")
                tail = f" -> {where}" if e["status"] == "ok" and e["target"] != sid else ""
                note = f" [{e['status']}{': ' + e['note'] if e['note'] else ''}]" if e["status"] != "ok" else ""
                lines.append(f"- {e['action']} {e['role']} **{e['name']}**{tail}{note}")
                lines += [f"  - {kind}: `{target}`" for kind, target in e["effects"]]
            lines.append("")
        with open(os.path.join(self.directory, "report.md"), "w") as handle:
            handle.write("\n".join(lines))
