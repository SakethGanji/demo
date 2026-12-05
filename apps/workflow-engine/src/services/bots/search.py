"""Search over what the project knows and what its works produced, and "ask" on top of it.

Four sources, all Postgres full-text: knowledge entries (their stored tsvector), skills, answered questions, and the
head version of every output (its content JSON as text, which is good enough until outputs store their own
tsvector). When no source matches every word, the search is repeated for any of the words, so a question typed as a
sentence still finds its sources. ``ask`` calls no model: it returns the sources and says which bot to hand it to.
"""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy import Text, cast, func, literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...db.bot_models import BotModel, MemoryEntryModel, SkillModel
from ...db.notebook_models import NotebookModel
from ...db.workspace_models import WorkspaceOutputModel, WorkspaceOutputVersionModel, WorkspaceThreadModel
from .common import ENGLISH, searchable, ts_query

HITS_MAX = 30
PER_SOURCE = 15
SNIPPET_CHARS = 180
ASK_SOURCES = 8
_HEADLINE = "MaxWords=28, MinWords=10, StartSel='', StopSel=''"
# A fact someone confirmed outranks a mention inside an output of the same textual rank.
_BOOST = {"entry": 1.5, "skill": 1.2, "answer": 1.1, "output": 1.0}


def _cut(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= SNIPPET_CHARS else text[:SNIPPET_CHARS - 1].rstrip() + "…"


def _strings(value: Any) -> list[str]:
    """Every piece of text inside an output's content, in reading order."""
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


def output_snippet(content: Any, q: str) -> str:
    """The first piece of the content that has one of the words of ``q`` (else its first piece), cut around the word."""
    words = [w for w in re.findall(r"\w+", q.lower()) if len(w) > 2]
    strings = _strings(content)
    for s in strings:
        low = s.lower()
        at = min((low.find(w) for w in words if w in low), default=-1)
        if at >= 0:
            start = max(0, at - SNIPPET_CHARS // 3)
            return ("…" if start else "") + _cut(s[start:])
    return _cut(strings[0]) if strings else ""


class SearchService:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def search(self, project_id: str, q: str) -> list[dict[str, Any]]:
        """Ranked ``Hit``s for ``q``: all words first, any word when that finds nothing."""
        q = q.strip()
        if not q:
            return []
        return await self._search(project_id, q, any_word=False) or await self._search(project_id, q, any_word=True)

    async def _search(self, project_id: str, q: str, *, any_word: bool) -> list[dict[str, Any]]:
        query = ts_query(q, any_word=any_word)
        headline = lambda column: func.ts_headline(ENGLISH, column, query, _HEADLINE)  # noqa: E731
        hits: list[dict[str, Any]] = []

        def hit(kind: str, id_: str, title: str, snippet: str, rank: float, **where: Any) -> None:
            hits.append({"kind": kind, "id": id_, "title": title, "snippet": _cut(snippet or ""), "rank": round(float(rank) * _BOOST[kind], 4),
                         "work_id": None, "work_title": None, "output_id": None, "bot_id": None, "when": None, **where})

        tsv = literal_column("memory_entries.tsv")
        rank = func.ts_rank(tsv, query)
        for e, title, snippet, r in (await self.s.execute(
                select(MemoryEntryModel, NotebookModel.title, headline(MemoryEntryModel.text), rank)
                .outerjoin(NotebookModel, NotebookModel.id == MemoryEntryModel.from_work_id)
                .where(MemoryEntryModel.project_id == project_id, MemoryEntryModel.state != "forgotten", tsv.op("@@")(query))
                .order_by(rank.desc()).limit(PER_SOURCE))).all():
            hit("entry", e.id, e.title, snippet or e.text, r, work_id=e.from_work_id, work_title=title, output_id=e.from_output_id,
                bot_id=e.bot_id, when=e.updated_at)

        vec = searchable(SkillModel.name, SkillModel.description, SkillModel.body)
        rank = func.ts_rank(vec, query)
        for sk, snippet, r in (await self.s.execute(
                select(SkillModel, headline(SkillModel.description.op("||")(" ").op("||")(SkillModel.body)), rank)
                .where(SkillModel.project_id == project_id, SkillModel.state != "archived", vec.op("@@")(query))
                .order_by(rank.desc()).limit(PER_SOURCE))).all():
            hit("skill", sk.id, sk.name, snippet or sk.description, r, bot_id=sk.bot_id, when=sk.updated_at)

        vec = searchable(WorkspaceThreadModel.body, func.coalesce(WorkspaceThreadModel.answer, ""))
        rank = func.ts_rank(vec, query)
        for t, nb, r in (await self.s.execute(
                select(WorkspaceThreadModel, NotebookModel, rank).join(NotebookModel, NotebookModel.id == WorkspaceThreadModel.notebook_id)
                .where(NotebookModel.project_id == project_id, WorkspaceThreadModel.kind == "question",
                       WorkspaceThreadModel.state == "answered", func.coalesce(WorkspaceThreadModel.action["type"].astext, "") != "apply_cell",
                       vec.op("@@")(query))
                .order_by(rank.desc()).limit(PER_SOURCE))).all():
            hit("answer", t.id, t.body, t.answer or "", r, work_id=nb.id, work_title=nb.title, output_id=t.output_id, bot_id=nb.bot_id,
                when=t.closed_at)

        vec = searchable(WorkspaceOutputModel.title, cast(WorkspaceOutputVersionModel.content, Text))
        rank = func.ts_rank(vec, query)
        for o, content, nb, r in (await self.s.execute(
                select(WorkspaceOutputModel, WorkspaceOutputVersionModel.content, NotebookModel, rank)
                .join(WorkspaceOutputVersionModel, (WorkspaceOutputVersionModel.output_id == WorkspaceOutputModel.id)
                      & (WorkspaceOutputVersionModel.n == WorkspaceOutputModel.head_version))
                .join(NotebookModel, NotebookModel.id == WorkspaceOutputModel.notebook_id)
                .where(NotebookModel.project_id == project_id, WorkspaceOutputModel.removed == False, vec.op("@@")(query))  # noqa: E712
                .order_by(rank.desc()).limit(PER_SOURCE))).all():
            hit("output", o.id, o.title, output_snippet(content, q), r, work_id=nb.id, work_title=nb.title, output_id=o.id,
                bot_id=nb.bot_id, when=o.updated_at)

        return sorted(hits, key=lambda h: -h["rank"])[:HITS_MAX]

    async def ask(self, project_id: str, q: str) -> dict[str, Any]:
        """An ``AskResult`` without a model: the best sources, ``partly`` when there are any, and the bot to hand the
        question to (the bot behind the best source that has one, else the project's first bot)."""
        sources = (await self.search(project_id, q))[:ASK_SOURCES]
        bot_id = next((h["bot_id"] for h in sources if h["bot_id"]), None)
        if bot_id is None:
            bot_id = (await self.s.execute(select(BotModel.id).where(BotModel.project_id == project_id, BotModel.state == "active")
                                           .order_by(BotModel.created_at).limit(1))).scalar()
        return {"status": "partly" if sources else "unknown", "answer": None, "ai": False, "sources": sources, "suggest_bot_id": bot_id}
