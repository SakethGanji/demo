"""The map: screens are nodes, actions are edges, effects hang off edges. SQLite."""
from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import asdict

from .identity import fingerprint
from .model import Effect, Screen

APP_ID = 0x6170706D   # marks a database as ours
SCHEMA = """
create table if not exists screens(id text primary key, title text, elements text, screenshot text);
create table if not exists edges(
  source text, target text, action text, role text, name text,
  status text, note text, effects text,
  unique(source, target, action, role, name, status, note, effects));
"""
EDGE_FIELDS = ("source", "target", "action", "role", "name", "status", "note", "effects")


class Store:
    def __init__(self, directory: str):
        """New observations are merged into any map already there."""
        os.makedirs(directory, exist_ok=True)
        self.directory = directory
        path = os.path.join(directory, "map.db")
        existed = os.path.exists(path)
        self.db = sqlite3.connect(path)
        if existed and self.db.execute("pragma application_id").fetchone()[0] != APP_ID:
            raise ValueError(f"{path} was not made by appmap; choose another --out")
        self.db.execute(f"pragma application_id = {APP_ID}")
        self.db.executescript(SCHEMA)

    def clear(self) -> None:
        self.db.executescript("delete from screens; delete from edges;")

    def add_screen(self, screen: Screen, camera=None) -> str:
        """`camera` is anything with screenshot(path); used for screens not seen before."""
        sid = fingerprint(screen)
        if self.db.execute("select 1 from screens where id=?", (sid,)).fetchone() is None:
            shot = f"screen-{sid}.png"
            if camera is None or not camera.screenshot(os.path.join(self.directory, shot)):
                shot = ""
            self.db.execute("insert into screens values(?,?,?,?)",
                            (sid, screen.title, json.dumps([asdict(e) for e in screen.elements]), shot))
            self.db.commit()
        return sid

    def add_edge(self, source: str, target: str, action: str, role: str, name: str,
                 status: str, note: str = "", effects: list[Effect] = ()) -> None:
        packed = json.dumps([[e.kind, e.target] for e in effects])
        self.db.execute("insert or ignore into edges values(?,?,?,?,?,?,?,?)",
                        (source, target, action, role, name, status, note, packed))
        self.db.commit()

    def screens(self) -> list[dict]:
        rows = self.db.execute("select id, title, screenshot, elements from screens order by rowid")
        return [{"id": i, "title": t, "screenshot": s, "elements": json.loads(e)} for i, t, s, e in rows]

    def edges(self) -> list[dict]:
        rows = self.db.execute(f"select {','.join(EDGE_FIELDS)} from edges order by rowid")
        return [dict(zip(EDGE_FIELDS, (*row[:7], json.loads(row[7])), strict=True)) for row in rows]
