"""What a work used and what it learned.

``knowledge_uses`` is the evidence: which entry or skill a work loaded, searched or followed, and how that went.
``learn_proposals`` is what a work learned, each grounded in a thread, an output or a step, and decided by a person
(keep / discard / undo). No model is involved here. Two rules write proposals:

* ``learn_from_answer``: an answered question is a decision. It is known at once (an entry in state ``current``,
  confirmed by whoever answered) and shown as already kept, with undo. Approving a pending change is not a question
  of this kind and teaches nothing.
* ``remember_output``: an output's content is proposed as knowledge, one proposal per item, and waits for a person.
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...db.bot_models import BotModel, KnowledgeUseModel, LearnProposalModel, MemoryEntryModel, SkillModel
from ...db.notebook_models import NotebookModel
from ...db.workspace_models import WorkspaceOutputModel, WorkspaceOutputVersionModel, WorkspaceThreadModel
from ...schemas.notebook import notebook_error
from .common import new_id
from .memory import MemoryService
from .service import CORE_NOTES_MAX, bot_brief
from .skills import SkillService

TITLE_MAX = 200
TABLE_ROWS_REMEMBERED = 5
_DONE = {"keep": "kept", "discard": "discarded", "undo": "undone"}


def proposal_out(p: LearnProposalModel) -> dict[str, Any]:
    return {"id": p.id, "project_id": p.project_id, "bot_id": p.bot_id, "work_id": p.work_id, "phase_id": p.phase_id,
            "target": p.target, "title": p.title, "text": p.text, "subject": p.subject, "source": p.source, "origin": p.origin,
            "state": p.state, "applied_ref": p.applied_ref, "decided_by": p.decided_by, "decided_at": p.decided_at,
            "created_at": p.created_at}


def _line(*parts: Any) -> str:
    """Join the parts that say something into one sentence-like line."""
    return ". ".join(str(p).strip().rstrip(".") for p in parts if p not in (None, "")) + "."


def items_to_remember(output_type: str, title: str, content: dict[str, Any]) -> list[dict[str, str]]:
    """What an output's head content holds that is worth knowing, as ``{key, subject, kind, title, text}`` items:
    pages -> one per page that was read; claims -> one per claim; check and chart -> the metric and how it is
    computed; table and text -> one fact. Other output types (test cases, pending changes, ...) hold nothing."""
    items = [i for i in (content.get("items") or []) if isinstance(i, dict)]
    if output_type == "pages":
        return [{"key": str(i.get("key") or i.get("title")), "subject": "site", "kind": "page",
                 "title": str(i.get("title") or i.get("key")), "text": str(i["summary"])}
                for i in items if i.get("status") == "read" and i.get("summary")]
    if output_type == "claims":
        return [{"key": str(i.get("key") or i.get("title")), "subject": "code", "kind": "fact", "title": str(i.get("title") or i.get("key")),
                 "text": _line(i.get("detail"), f"Against the docs: {str(i['status']).replace('_', ' ')}" if i.get("status") else None,
                               f"Source: {i['source']}" if i.get("source") else None)} for i in items]
    if output_type in ("check", "chart"):
        text = _line(content.get("note"), f"Alert when {content['threshold']}" if content.get("threshold") else None,
                     f"Checked: {content['schedule']}" if content.get("schedule") else None)
        if content.get("query"):
            text += f"\n\nQuery:\n{content['query']}"
        return [{"key": "metric", "subject": "data", "kind": "metric", "title": title, "text": text}]
    if output_type == "text":
        text = str(content.get("markdown") or content.get("text") or "").strip()
        return [{"key": "text", "subject": "other", "kind": "fact", "title": title, "text": text}] if text else []
    if output_type == "table":
        columns = [str(c) for c in content.get("columns") or []]
        rows = [r for r in (content.get("rows") or []) if isinstance(r, dict)]
        if not columns:
            return []
        shown = "\n".join(", ".join(f"{c}: {r.get(c)}" for c in columns) for r in rows[:TABLE_ROWS_REMEMBERED])
        text = f"{content.get('row_count', len(rows))} rows with the columns {', '.join(columns)}." + (f"\n\n{shown}" if shown else "")
        return [{"key": "table", "subject": "data", "kind": "fact", "title": title, "text": text}]
    return []


class LearnService:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session
        self.memory = MemoryService(session)
        self.skills = SkillService(session)

    async def require_proposal(self, proposal_id: str) -> LearnProposalModel:
        p = await self.s.get(LearnProposalModel, proposal_id)
        if p is None:
            raise notebook_error(404, "proposal_not_found", "Proposal not found")
        return p

    # -- uses ---------------------------------------------------------------------------------------------------------
    async def _ref(self, ref_kind: str, ref_id: str, project_id: str) -> tuple[str, int, datetime]:
        """(title, version, created_at) of the entry or skill a use points at; 422 when it is not in the project."""
        if ref_kind == "entry":
            e = await self.s.get(MemoryEntryModel, ref_id)
            if e is not None and e.project_id == project_id:
                return e.title, e.version, e.created_at
        else:
            sk = await self.s.get(SkillModel, ref_id)
            if sk is not None and sk.project_id == project_id:
                return sk.name, sk.head_version, sk.created_at
        raise notebook_error(422, "invalid", f"that {ref_kind} is not in this project")

    async def record_use(self, nb: NotebookModel, *, ref_kind: str, ref_id: str, how: str, outcome: str | None) -> dict[str, Any]:
        """Write down that this work used an entry or a skill, at the version it has now."""
        title, version, since = await self._ref(ref_kind, ref_id, nb.project_id)
        u = KnowledgeUseModel(id=new_id("use"), project_id=nb.project_id, bot_id=nb.bot_id, work_id=nb.id, ref_kind=ref_kind,
                              ref_id=ref_id, ref_version=version, how=how, outcome=outcome)
        self.s.add(u)
        await self.s.commit()
        return {"id": u.id, "ref_kind": ref_kind, "ref_id": ref_id, "title": title, "how": how, "since": since, "outcome": outcome}

    async def _used(self, nb: NotebookModel) -> list[dict[str, Any]]:
        """What the work used, newest first; something used several times is listed once, with its latest use."""
        rows = (await self.s.execute(
            select(KnowledgeUseModel, MemoryEntryModel.title, MemoryEntryModel.created_at, SkillModel.name, SkillModel.created_at)
            .outerjoin(MemoryEntryModel, (KnowledgeUseModel.ref_kind == "entry") & (MemoryEntryModel.id == KnowledgeUseModel.ref_id))
            .outerjoin(SkillModel, (KnowledgeUseModel.ref_kind == "skill") & (SkillModel.id == KnowledgeUseModel.ref_id))
            .where(KnowledgeUseModel.work_id == nb.id).order_by(KnowledgeUseModel.created_at.desc()))).all()
        seen: set[tuple[str, str]] = set()
        out = []
        for u, entry_title, entry_since, skill_name, skill_since in rows:
            title = entry_title if u.ref_kind == "entry" else skill_name
            if (u.ref_kind, u.ref_id) in seen or title is None:
                continue
            seen.add((u.ref_kind, u.ref_id))
            out.append({"id": u.id, "ref_kind": u.ref_kind, "ref_id": u.ref_id, "title": title, "how": u.how,
                        "since": entry_since if u.ref_kind == "entry" else skill_since, "outcome": u.outcome})
        return out

    async def learned(self, nb: NotebookModel) -> dict[str, Any]:
        """The ``Learned`` view of a work: who does it, what it used that was already known, and what it learned."""
        proposals = (await self.s.execute(select(LearnProposalModel).where(LearnProposalModel.work_id == nb.id).order_by(
            LearnProposalModel.created_at.desc()))).scalars().all()
        return {"bot": bot_brief(await self.s.get(BotModel, nb.bot_id) if nb.bot_id else None), "used": await self._used(nb),
                "proposals": [proposal_out(p) for p in proposals]}

    # -- proposals ----------------------------------------------------------------------------------------------------
    def _propose(self, nb: NotebookModel, *, title: str, text: str, target: str = "knowledge", subject: str | None = None,
                 entry_kind: str | None = None, source: dict[str, Any] | None = None, source_key: str | None = None,
                 origin: str = "bot", phase_id: str | None = None) -> LearnProposalModel:
        p = LearnProposalModel(id=new_id("lrn"), project_id=nb.project_id, bot_id=nb.bot_id, work_id=nb.id, phase_id=phase_id,
                               target=target, title=title.strip()[:TITLE_MAX], text=text.strip(), subject=subject, entry_kind=entry_kind,
                               source=source, source_key=source_key, origin=origin)
        self.s.add(p)
        return p

    async def propose(self, nb: NotebookModel, **fields: Any) -> LearnProposalModel:
        """A proposal written by a caller (the review pass of an agent). It needs a source: no source, no proposal."""
        p = self._propose(nb, **fields)
        await self.s.commit()
        return p

    async def _apply(self, p: LearnProposalModel, by: str | None) -> dict[str, Any] | None:
        """Make the proposal true and return what it produced: an entry, a skill, or (core notes) nothing to point at."""
        if p.target == "knowledge":
            e = await self.memory.create(
                p.project_id, subject=p.subject or "other", kind=p.entry_kind or "fact", title=p.title, text=p.text, by=by,
                origin=p.origin, bot_id=p.bot_id, from_work_id=p.work_id, confirmed_by=by,
                from_output_id=(p.source or {}).get("id") if (p.source or {}).get("kind") == "output" else None,
                from_thread_id=(p.source or {}).get("id") if (p.source or {}).get("kind") == "thread" else None,
                fingerprint=hashlib.sha256(f"{p.title}\n{p.text}".encode()).hexdigest()[:32], commit=False)
            return {"kind": "entry", "id": e.id}
        bot = await self.s.get(BotModel, p.bot_id) if p.bot_id else None
        if bot is None:
            raise notebook_error(409, "no_bot", "this work has no bot to keep that for; assign one first")
        if p.target == "skill":
            sk = await self.skills.create(bot, name=p.title, description=p.title, body=p.text, notebook_id=None, by=by,
                                          by_kind="bot", state="active", commit=False)
            return {"kind": "skill", "id": sk.id}
        if len(bot.core_notes) + len(p.text) + 1 > CORE_NOTES_MAX:
            raise notebook_error(409, "core_notes_full", f"the bot's core notes hold at most {CORE_NOTES_MAX} characters")
        bot.core_notes = f"{bot.core_notes}\n{p.text}".strip()
        return None

    async def _unapply(self, p: LearnProposalModel, by: str | None) -> None:
        """Take back what keeping the proposal did: forget the entry, archive the skill, or remove the note."""
        ref = p.applied_ref or {}
        if ref.get("kind") == "entry":
            e = await self.s.get(MemoryEntryModel, ref.get("id"))
            if e is not None and e.state != "forgotten":
                await self.memory.set_state(e, "forgotten", by, commit=False)
        elif ref.get("kind") == "skill":
            sk = await self.s.get(SkillModel, ref.get("id"))
            if sk is not None and sk.state != "archived":
                await self.skills.act(sk, "archive", commit=False)
        elif p.target == "core_notes" and p.bot_id and (bot := await self.s.get(BotModel, p.bot_id)) is not None:
            bot.core_notes = "\n".join(line for line in bot.core_notes.split("\n") if line.strip() != p.text.strip())

    async def act(self, p: LearnProposalModel, act: str, by: str | None) -> LearnProposalModel:
        """keep (a proposed one: it becomes an entry or a skill), discard (a proposed one), undo (a kept one)."""
        needs = "kept" if act == "undo" else "proposed"
        if p.state != needs:
            raise notebook_error(409, "wrong_state", f"only a {needs} proposal can be {_DONE[act]}")
        if act == "keep":
            p.applied_ref = await self._apply(p, by)
            p.state = "kept"
        elif act == "discard":
            p.state = "discarded"
        else:
            await self._unapply(p, by)
            p.state = "undone"
        p.decided_by, p.decided_at = by, datetime.now()
        await self.s.commit()
        return p

    # -- the rules that need no model ---------------------------------------------------------------------------------
    async def learn_from_answer(self, t: WorkspaceThreadModel) -> LearnProposalModel | None:
        """An answered question becomes a decision the project knows, shown in its work as learned and already kept.
        Returns None for anything that is not an answered question a person put into words (a note, an open thread,
        Apply / Discard of a pending change)."""
        if t.kind != "question" or t.state != "answered" or not (t.answer or "").strip() or (t.action or {}).get("type") == "apply_cell":
            return None
        nb = await self.s.get(NotebookModel, t.notebook_id)
        if nb is None:
            return None
        title = t.body.strip()[:TITLE_MAX]
        e = await self.memory.create(nb.project_id, subject="decision", kind="decision", title=title, text=t.answer, by=t.answered_by,
                                     origin="person", state="current", bot_id=nb.bot_id, from_work_id=nb.id, from_output_id=t.output_id,
                                     from_thread_id=t.id, confirmed_by=t.answered_by, commit=False)
        p = self._propose(nb, title=title, text=t.answer, subject="decision", entry_kind="decision", origin="person",
                          source={"kind": "thread", "id": t.id, "label": f"{t.answered_by or 'Someone'} answered a question"})
        p.state, p.applied_ref, p.decided_by, p.decided_at = "kept", {"kind": "entry", "id": e.id}, t.answered_by, datetime.now()
        await self.s.commit()
        return p

    async def remember_output(self, o: WorkspaceOutputModel) -> list[LearnProposalModel]:
        """Propose an output's head content as knowledge. An item that already has a proposal waiting or kept for this
        output is skipped, so asking twice proposes nothing new. Returns the proposals it created."""
        nb = await self.s.get(NotebookModel, o.notebook_id)
        head = (await self.s.execute(select(WorkspaceOutputVersionModel).where(
            WorkspaceOutputVersionModel.output_id == o.id, WorkspaceOutputVersionModel.n == o.head_version))).scalars().first()
        if nb is None or head is None:
            return []
        have = set((await self.s.execute(select(LearnProposalModel.source_key).where(
            LearnProposalModel.work_id == nb.id, LearnProposalModel.source_key.like(f"{o.id}:%"),
            LearnProposalModel.state.in_(("proposed", "kept"))))).scalars().all())
        source = {"kind": "output", "id": o.id, "label": f"{o.title} · v{o.head_version}"}
        made = []
        for item in items_to_remember(o.type, o.title, head.content or {}):
            key = f"{o.id}:{item['key']}"
            if key in have:
                continue
            have.add(key)
            made.append(self._propose(nb, title=item["title"], text=item["text"], subject=item["subject"], entry_kind=item["kind"],
                                      source=source, source_key=key, origin="project_system", phase_id=o.phase_id))
        await self.s.commit()
        return made
