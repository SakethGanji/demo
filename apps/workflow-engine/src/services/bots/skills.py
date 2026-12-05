"""Skills: a procedure a bot follows (when to use it, the steps, the pitfalls, how to verify).

The body is versioned: a changed body is a new version, and going back is a new version with an old body. A locked
skill's body can not change. How often a skill was used and how that went is not stored on the skill; it is counted
from ``knowledge_uses`` on every read.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...db.bot_models import BotModel, KnowledgeUseModel, SkillModel, SkillVersionModel
from ...db.notebook_models import NotebookModel
from ...schemas.notebook import notebook_error
from .common import free_slug, new_id

# act -> (field, value, the state it must be in or None, why not)
_ACTS: dict[str, tuple[str, Any, tuple[str, ...] | None, str]] = {
    "approve": ("state", "active", ("draft",), "only a draft can be approved"),
    "archive": ("state", "archived", ("draft", "active", "stale"), "this skill is already archived"),
    "restore": ("state", "active", ("archived", "stale"), "only an archived or stale skill can be restored"),
    "lock": ("locked", True, None, ""),
    "unlock": ("locked", False, None, ""),
    "pin": ("pinned", True, None, ""),
    "unpin": ("pinned", False, None, ""),
}


class SkillService:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def require_skill(self, skill_id: str) -> SkillModel:
        sk = await self.s.get(SkillModel, skill_id)
        if sk is None:
            raise notebook_error(404, "skill_not_found", "Skill not found")
        return sk

    # -- reads --------------------------------------------------------------------------------------------------------
    async def _outs(self, skills: list[SkillModel]) -> list[dict[str, Any]]:
        ids = [sk.id for sk in skills]
        if not ids:
            return []
        n = lambda outcome: func.count(case((KnowledgeUseModel.outcome == outcome, 1)))  # noqa: E731
        stats = {r[0]: r[1:] for r in (await self.s.execute(
            select(KnowledgeUseModel.ref_id, func.count(), n("finished"), n("failed"), n("corrected"), func.max(KnowledgeUseModel.created_at))
            .where(KnowledgeUseModel.ref_kind == "skill", KnowledgeUseModel.ref_id.in_(ids)).group_by(KnowledgeUseModel.ref_id))).all()}
        names = dict((await self.s.execute(select(BotModel.id, BotModel.name).where(BotModel.id.in_({sk.bot_id for sk in skills})))).all())
        out = []
        for sk in skills:
            uses, finished, failed, corrected, last = stats.get(sk.id, (0, 0, 0, 0, None))
            out.append({"id": sk.id, "project_id": sk.project_id, "bot_id": sk.bot_id, "bot_name": names.get(sk.bot_id, ""), "slug": sk.slug,
                        "name": sk.name, "description": sk.description, "body": sk.body, "notebook_id": sk.notebook_id,
                        "kept_as": sk.kept_as, "state": sk.state, "locked": sk.locked, "pinned": sk.pinned,
                        "created_by_kind": sk.created_by_kind, "head_version": sk.head_version, "uses": uses, "finished": finished,
                        "failed": failed, "corrected": corrected, "last_used_at": last, "created_at": sk.created_at,
                        "updated_at": sk.updated_at})
        return out

    async def out(self, sk: SkillModel) -> dict[str, Any]:
        return (await self._outs([sk]))[0]

    async def list(self, project_id: str, bot: str | None) -> list[dict[str, Any]]:
        """Skills of a project (``bot``: of one bot), pinned first, then by name. Archived ones are included: the
        screen shows them apart."""
        stmt = select(SkillModel).where(SkillModel.project_id == project_id)
        if bot:
            stmt = stmt.where(SkillModel.bot_id == bot)
        return await self._outs(list((await self.s.execute(stmt.order_by(SkillModel.pinned.desc(), SkillModel.name))).scalars().all()))

    async def versions(self, sk: SkillModel) -> list[dict[str, Any]]:
        rows = (await self.s.execute(select(SkillVersionModel).where(SkillVersionModel.skill_id == sk.id).order_by(
            SkillVersionModel.n.desc()))).scalars().all()
        return [{"n": v.n, "body": v.body, "change": v.change, "by": v.by, "by_kind": v.by_kind, "created_at": v.created_at,
                 "head": v.n == sk.head_version} for v in rows]

    async def uses(self, sk: SkillModel) -> list[dict[str, Any]]:
        rows = (await self.s.execute(
            select(KnowledgeUseModel, NotebookModel.title).outerjoin(NotebookModel, NotebookModel.id == KnowledgeUseModel.work_id)
            .where(KnowledgeUseModel.ref_kind == "skill", KnowledgeUseModel.ref_id == sk.id)
            .order_by(KnowledgeUseModel.created_at.desc()).limit(200))).all()
        return [{"id": u.id, "work_id": u.work_id, "work_title": title, "version": u.ref_version, "outcome": u.outcome,
                 "created_at": u.created_at} for u, title in rows]

    # -- writes -------------------------------------------------------------------------------------------------------
    def _version(self, sk: SkillModel, change: str | None, by: str | None, by_kind: str) -> None:
        """Record the skill's body as its head version (call after changing it and bumping ``head_version``)."""
        self.s.add(SkillVersionModel(id=new_id("sklv"), skill_id=sk.id, n=sk.head_version, body=sk.body, change=change, by=by, by_kind=by_kind))
        sk.updated_at = datetime.now()

    async def create(self, bot: BotModel, *, name: str, description: str, body: str, notebook_id: str | None, by: str | None,
                     by_kind: str = "person", state: str | None = None, commit: bool = True) -> SkillModel:
        """A new skill at version 1. One a bot wrote starts as a draft that a person approves; a person's is active."""
        if notebook_id:
            nb = await self.s.get(NotebookModel, notebook_id)
            if nb is None or nb.project_id != bot.project_id:
                raise notebook_error(422, "invalid", "that work is not in this project")
        sk = SkillModel(id=new_id("skl"), project_id=bot.project_id, bot_id=bot.id, slug=await free_slug(self.s, SkillModel, bot.project_id, name),
                        name=name.strip(), description=description.strip(), body=body, notebook_id=notebook_id,
                        state=state or ("draft" if by_kind == "bot" else "active"), created_by_kind=by_kind, head_version=1, created_by=by)
        self.s.add(sk)
        await self.s.flush()
        self._version(sk, "first version", by, by_kind)
        if commit:
            await self.s.commit()
        return sk

    async def edit(self, sk: SkillModel, *, name: str | None, description: str | None, body: str | None, change: str | None,
                   by: str | None, by_kind: str = "person") -> SkillModel:
        """Rename, re-describe, or change the body. Only a changed body makes a version, and a locked skill refuses it."""
        if name is not None:
            sk.name = name.strip()
        if description is not None:
            sk.description = description.strip()
        if body is not None and body != sk.body:
            if sk.locked:
                raise notebook_error(409, "skill_locked", "this skill is locked; unlock it to change its steps")
            sk.body = body
            sk.head_version += 1
            self._version(sk, change, by, by_kind)
        sk.updated_at = datetime.now()
        await self.s.commit()
        return sk

    async def revert(self, sk: SkillModel, to: int, by: str | None) -> SkillModel:
        """Go back to version ``to``: a new version with that version's body."""
        target = (await self.s.execute(select(SkillVersionModel).where(SkillVersionModel.skill_id == sk.id, SkillVersionModel.n == to))).scalars().first()
        if target is None:
            raise notebook_error(404, "version_not_found", f"this skill has no version {to}")
        if to == sk.head_version:
            raise notebook_error(409, "already_head", f"version {to} is already the current one")
        if sk.locked:
            raise notebook_error(409, "skill_locked", "this skill is locked; unlock it to change its steps")
        sk.body = target.body
        sk.head_version += 1
        self._version(sk, f"back to v{to}", by, "person")
        await self.s.commit()
        return sk

    async def act(self, sk: SkillModel, act: str, *, commit: bool = True) -> SkillModel:
        """approve | archive | restore change the state; lock | unlock | pin | unpin set a flag (setting it twice is fine)."""
        field, value, allowed, why_not = _ACTS[act]
        if allowed is not None and sk.state not in allowed:
            raise notebook_error(409, "wrong_state", why_not)
        setattr(sk, field, value)
        sk.updated_at = datetime.now()
        if commit:
            await self.s.commit()
        return sk
