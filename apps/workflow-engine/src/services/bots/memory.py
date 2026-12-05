"""What the project knows: one entry per fact, each with where it came from.

Every edit and every state change writes a version, so the history can be shown and the last change undone. Undo is
itself a new version holding the previous one's title, text and state: nothing is ever lost, and undoing twice is a
redo. An entry is never deleted, only ``forgotten``; lists leave forgotten entries out unless they are asked for.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, literal_column, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ...db.bot_models import BotModel, KnowledgeUseModel, LearnProposalModel, MemoryEntryModel, MemoryEntryVersionModel
from ...db.notebook_models import NotebookModel
from ...schemas.notebook import notebook_error
from .common import new_id, ts_query

SUBJECTS = ("site", "data", "code", "docs", "decision", "other")
STATES = ("proposed", "current", "changed", "out_of_date", "forgotten")
TSV = literal_column("memory_entries.tsv")
_USES = (select(func.count()).select_from(KnowledgeUseModel).where(
    KnowledgeUseModel.ref_kind == "entry", KnowledgeUseModel.ref_id == MemoryEntryModel.id).correlate(MemoryEntryModel).scalar_subquery())


def entry_out(e: MemoryEntryModel, bot_name: str | None, work_title: str | None, uses: int) -> dict[str, Any]:
    return {"id": e.id, "project_id": e.project_id, "subject": e.subject, "kind": e.kind, "title": e.title, "text": e.text,
            "origin": e.origin, "state": e.state, "bot_id": e.bot_id, "bot_name": bot_name, "from_work_id": e.from_work_id,
            "from_work_title": work_title, "from_output_id": e.from_output_id, "from_thread_id": e.from_thread_id,
            "fingerprint": e.fingerprint, "checked_at": e.checked_at, "confirmed_by": e.confirmed_by, "version": e.version,
            "uses": uses, "created_by": e.created_by, "created_at": e.created_at, "updated_at": e.updated_at}


class MemoryService:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def require_entry(self, entry_id: str) -> MemoryEntryModel:
        e = await self.s.get(MemoryEntryModel, entry_id)
        if e is None:
            raise notebook_error(404, "entry_not_found", "Entry not found")
        return e

    # -- reads --------------------------------------------------------------------------------------------------------
    def _select(self) -> Any:
        return (select(MemoryEntryModel, BotModel.name, NotebookModel.title, _USES)
                .outerjoin(BotModel, BotModel.id == MemoryEntryModel.bot_id)
                .outerjoin(NotebookModel, NotebookModel.id == MemoryEntryModel.from_work_id))

    async def out(self, e: MemoryEntryModel) -> dict[str, Any]:
        return entry_out(*(await self.s.execute(self._select().where(MemoryEntryModel.id == e.id))).one())

    async def list(self, project_id: str, *, subject: str | None = None, state: str | None = None, bot: str | None = None,
                   q: str | None = None) -> list[dict[str, Any]]:
        """Entries of a project, newest change first. ``q`` searches the stored tsvector and, so that typing part of
        a word already finds something, the title and text as plain text; matches are then ordered by rank."""
        stmt = self._select().where(MemoryEntryModel.project_id == project_id)
        stmt = stmt.where(MemoryEntryModel.state == state) if state else stmt.where(MemoryEntryModel.state != "forgotten")
        if subject:
            stmt = stmt.where(MemoryEntryModel.subject == subject)
        if bot:
            stmt = stmt.where(MemoryEntryModel.bot_id == bot)
        if q and q.strip():
            query, like = ts_query(q.strip()), f"%{q.strip()}%"
            stmt = stmt.where(or_(TSV.op("@@")(query), MemoryEntryModel.title.ilike(like), MemoryEntryModel.text.ilike(like)))
            stmt = stmt.order_by(func.ts_rank(TSV, query).desc())
        rows = (await self.s.execute(stmt.order_by(MemoryEntryModel.updated_at.desc()).limit(500))).all()
        return [entry_out(*r) for r in rows]

    async def versions(self, e: MemoryEntryModel) -> list[dict[str, Any]]:
        rows = (await self.s.execute(select(MemoryEntryVersionModel).where(MemoryEntryVersionModel.entry_id == e.id).order_by(
            MemoryEntryVersionModel.n.desc()))).scalars().all()
        return [{"n": v.n, "title": v.title, "text": v.text, "state": v.state, "by": v.by, "by_kind": v.by_kind,
                 "created_at": v.created_at, "head": v.n == e.version} for v in rows]

    # -- writes -------------------------------------------------------------------------------------------------------
    def _snapshot(self, e: MemoryEntryModel, by: str | None, by_kind: str = "person") -> None:
        """Record the entry as it is now as its head version (call after changing it and bumping ``version``)."""
        self.s.add(MemoryEntryVersionModel(id=new_id("memv"), entry_id=e.id, n=e.version, title=e.title, text=e.text,
                                           state=e.state, by=by, by_kind=by_kind))
        e.updated_at = datetime.now()

    async def create(self, project_id: str, *, subject: str, kind: str, title: str, text: str, by: str | None,
                     by_kind: str = "person", state: str = "current", origin: str = "person", bot_id: str | None = None,
                     from_work_id: str | None = None, from_output_id: str | None = None, from_thread_id: str | None = None,
                     fingerprint: str | None = None, confirmed_by: str | None = None, commit: bool = True) -> MemoryEntryModel:
        e = MemoryEntryModel(id=new_id("mem"), project_id=project_id, subject=subject, kind=kind, title=title.strip(), text=text.strip(),
                             origin=origin, state=state, bot_id=bot_id, from_work_id=from_work_id, from_output_id=from_output_id,
                             from_thread_id=from_thread_id, fingerprint=fingerprint, confirmed_by=confirmed_by, version=1, created_by=by)
        self.s.add(e)
        await self.s.flush()
        self._snapshot(e, by, by_kind)
        if commit:
            await self.s.commit()
        return e

    async def edit(self, e: MemoryEntryModel, *, title: str | None, text: str | None, subject: str | None, state: str | None,
                   by: str | None, by_kind: str = "person") -> MemoryEntryModel:
        """Change the title, text, subject or state. A version is written only when one of them really changed."""
        new = {"title": title.strip() if title is not None else e.title, "text": text.strip() if text is not None else e.text,
               "subject": subject or e.subject, "state": state or e.state}
        if new == {"title": e.title, "text": e.text, "subject": e.subject, "state": e.state}:
            return e
        e.title, e.text, e.subject, e.state = new["title"], new["text"], new["subject"], new["state"]
        e.version += 1
        self._snapshot(e, by, by_kind)
        await self.s.commit()
        return e

    async def set_state(self, e: MemoryEntryModel, state: str, by: str | None, *, commit: bool = True) -> None:
        """Move the entry to ``state`` as a new version. Forgetting it also marks the proposal that produced it undone,
        so the work it was learned in does not go on saying it is kept."""
        e.state = state
        e.version += 1
        self._snapshot(e, by)
        if state == "forgotten":
            await self.s.execute(update(LearnProposalModel).where(
                LearnProposalModel.state == "kept", LearnProposalModel.applied_ref["kind"].astext == "entry",
                LearnProposalModel.applied_ref["id"].astext == e.id).values(state="undone", decided_by=by, decided_at=datetime.now()))
        if commit:
            await self.s.commit()

    async def act(self, e: MemoryEntryModel, act: str, by: str | None) -> MemoryEntryModel:
        """keep | discard (a proposed entry), forget, undo (the last change), checked (still true today)."""
        if act in ("keep", "discard"):
            if e.state != "proposed":
                raise notebook_error(409, "not_proposed", "only a proposed entry can be kept or discarded")
            if act == "keep":
                e.confirmed_by = by
            await self.set_state(e, "current" if act == "keep" else "forgotten", by)
        elif act == "forget":
            if e.state == "forgotten":
                raise notebook_error(409, "already_forgotten", "this entry is already forgotten")
            await self.set_state(e, "forgotten", by)
        elif act == "checked":
            e.checked_at = datetime.now()
            if e.state in ("changed", "out_of_date"):  # a person says it holds today, so it is current again
                await self.set_state(e, "current", by)
            else:
                e.updated_at = e.checked_at
                await self.s.commit()
        else:
            await self._undo(e, by)
        return e

    async def _undo(self, e: MemoryEntryModel, by: str | None) -> None:
        prev = (await self.s.execute(select(MemoryEntryVersionModel).where(
            MemoryEntryVersionModel.entry_id == e.id, MemoryEntryVersionModel.n == e.version - 1))).scalars().first()
        if prev is None:
            raise notebook_error(409, "nothing_to_undo", "this entry has no earlier version")
        e.title, e.text, e.state = prev.title, prev.text, prev.state
        e.version += 1
        self._snapshot(e, by)
        await self.s.commit()
