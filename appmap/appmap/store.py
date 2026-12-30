"""The map: screens are nodes, actions are edges, effects hang off edges. SQLite."""
from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import asdict

from .identity import fingerprint
from .match import Matcher, controls
from .model import Effect, Element, Screen

APP_ID = 0x6170706D   # marks a database as ours
SCHEMA = """
create table if not exists screens(id text primary key, title text, elements text, screenshot text);
create table if not exists edges(
  source text, target text, action text, role text, name text,
  status text, note text, effects text,
  unique(source, target, action, role, name, status, note, effects));
-- other states of a screen, and the actions that lead to them from its first state
create table if not exists variants(id text primary key, screen text, elements text, via text);
"""
EDGE_FIELDS = ("source", "target", "action", "role", "name", "status", "note", "effects")


class Store:
    def __init__(self, directory: str, matcher: Matcher | None = None):
        """New observations are merged into any map already there."""
        os.makedirs(directory, exist_ok=True)
        self.directory, self.matcher = directory, matcher or Matcher()
        path = os.path.join(directory, "map.db")
        existed = os.path.exists(path)
        self.db = sqlite3.connect(path)
        if existed and self.db.execute("pragma application_id").fetchone()[0] != APP_ID:
            raise ValueError(f"{path} was not made by appmap; choose another --out")
        self.db.execute(f"pragma application_id = {APP_ID}")
        self.db.executescript(SCHEMA)

    def clear(self) -> None:
        self.db.executescript("delete from screens; delete from edges; delete from variants;")

    def match(self, screen: Screen) -> str | None:
        """The id of the recorded screen this is a state of, if any."""
        exact = fingerprint(screen)
        known = self.db.execute("select id from screens where id=? union all "
                                "select screen from variants where id=?", (exact, exact)).fetchone()
        if known:
            return known[0]
        best, found = 0.0, None
        # Compared with each screen's first state only, so matches cannot drift.
        for sid, title, elements in self.db.execute("select id, title, elements from screens order by rowid"):
            score = self.matcher.similarity(screen, Screen(title, [Element(**e) for e in json.loads(elements)]))
            if score >= self.matcher.threshold and score > best:
                best, found = score, sid
        return found

    def add_screen(self, screen: Screen, camera=None, after: tuple | None = None) -> str:
        """Returns the screen's id. `camera` is anything with screenshot(path), used for
        new screens. `after` is (screen before, action, role, name) that led here."""
        exact, sid = fingerprint(screen), self.match(screen)
        elements = json.dumps([asdict(e) for e in screen.elements])
        if sid is None:
            sid = exact
            shot = f"screen-{sid}.png"
            if camera is None or not camera.screenshot(os.path.join(self.directory, shot)):
                shot = ""
            self.db.execute("insert into screens values(?,?,?,?)", (sid, screen.title, elements, shot))
        elif sid != exact:
            via = []
            if after and self.match(after[0]) == sid:
                row = self.db.execute("select via from variants where id=?", (fingerprint(after[0]),)).fetchone()
                via = [*(json.loads(row[0]) if row else []), list(after[1:])]
            self.db.execute("insert or ignore into variants values(?,?,?,?)",
                            (exact, sid, elements, json.dumps(via)))
        self.db.commit()
        return sid

    def add_edge(self, source: str, target: str, action: str, role: str, name: str,
                 status: str, note: str = "", effects: list[Effect] = ()) -> None:
        packed = json.dumps([[e.kind, e.target] for e in effects])
        self.db.execute("insert or ignore into edges values(?,?,?,?,?,?,?,?)",
                        (source, target, action, role, name, status, note, packed))
        self.db.commit()

    def screens(self) -> list[dict]:
        """`elements` covers every state of a screen. `revealed` lists the controls the
        first state lacks, each with the actions that bring it up."""
        rows = self.db.execute("select id, title, screenshot, elements from screens order by rowid").fetchall()
        return [self._screen(*row) for row in rows]

    def _screen(self, sid: str, title: str, shot: str, packed: str) -> dict:
        def states(text):
            elements = json.loads(text)
            return zip(controls(Screen(title, [Element(**e) for e in elements])), elements, strict=True)

        known = {identity: element for (identity, _), element in states(packed)}
        elements, revealed = list(known.values()), []
        for text, via in self.db.execute("select elements, via from variants where screen=? order by rowid", (sid,)):
            for (identity, control), element in states(text):
                if identity not in known:
                    known[identity] = element
                    elements.append(element)
                    if control.actions:
                        revealed.append([control.role, control.name, json.loads(via)])
        return {"id": sid, "title": title, "screenshot": shot, "elements": elements, "revealed": revealed}

    def edges(self) -> list[dict]:
        rows = self.db.execute(f"select {','.join(EDGE_FIELDS)} from edges order by rowid")
        return [dict(zip(EDGE_FIELDS, (*row[:7], json.loads(row[7])), strict=True)) for row in rows]
