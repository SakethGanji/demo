"""Bots: the roster of a project, what each bot may use, and which works it does.

A bot's status is never stored. It is derived from the works assigned to it (``notebooks.bot_id``) on every read:
a running work makes it ``working``; else an open question on any of its works makes it ``needs_you``; else a failed
last work makes it ``failed``; else it is ``idle``.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from ...db.bot_models import BotAccessModel, BotModel, MemoryEntryModel, RoutineModel, SkillModel
from ...db.notebook_models import NotebookModel
from ...db.workspace_models import WorkspaceOutputModel, WorkspaceOutputVersionModel, WorkspaceThreadModel
from ...schemas.notebook import notebook_error
from ..notebook.service import NotebookService
from .common import free_slug, new_id
from . import catalogue

CORE_NOTES_MAX = 2000

# The first bots of a project: created the first time its roster is read.


DEFAULT_BOTS: tuple[dict[str, str], ...] = (
    {"slug": "ui-tester", "name": "UI tester", "role": "Walks a site and writes its tests", "avatar": "apps",
     "instructions": "Open the site, go through every page you can reach and say in one line what each page is for. "
                     "Then write test cases for the main flows. Ask before you log in or submit a form that changes anything."},
    {"slug": "data-analyst", "name": "Data analyst", "role": "Answers questions from your data and keeps the checks", "avatar": "data",
     "instructions": "Answer with a query and show the query. Say how many rows you looked at and what you left out. "
                     "When a number should be watched, propose a check with a threshold. Never write to a database without asking."},
    {"slug": "process-mapper", "name": "Process analyst", "role": "Reads the code and the docs and shows where they differ", "avatar": "backend",
     "instructions": "List what the code really does, step by step, with the file and line for each step. Compare it with the "
                     "documentation and show every difference side by side. Say how sure you are, and ask a person which side is intended."},
)


def bot_out(b: BotModel) -> dict[str, Any]:
    return {"id": b.id, "project_id": b.project_id, "slug": b.slug, "name": b.name, "role": b.role, "avatar": b.avatar,
            "instructions": b.instructions, "core_notes": b.core_notes, "template_slug": b.template_slug, "model": b.model,
            "state": b.state, "created_by": b.created_by, "created_at": b.created_at, "updated_at": b.updated_at,
            "use_cases": catalogue.use_cases(b.template_slug)}


def bot_brief(b: BotModel | None) -> dict[str, Any] | None:
    """The four fields a work shows about who does it."""
    return None if b is None else {"id": b.id, "name": b.name, "role": b.role, "avatar": b.avatar}


def pages_progress(content: Any) -> str | None:
    """"4 of 14 pages" from the head content of a ``pages`` output; None when it does not say."""
    items = content.get("items") if isinstance(content, dict) else None
    if not isinstance(items, list) or not items:
        return None
    total = content.get("total") if isinstance(content.get("total"), int) else len(items)
    read = sum(1 for i in items if isinstance(i, dict) and i.get("status") == "read")
    return f"{read} of {total} pages"


class BotService:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session
        self.nb = NotebookService(session)

    # -- lookups ------------------------------------------------------------------------------------------------------
    async def require_bot(self, bot_id: str) -> BotModel:
        b = await self.s.get(BotModel, bot_id)
        if b is None:
            raise notebook_error(404, "bot_not_found", "Bot not found")
        return b

    async def bot_in_project(self, bot_id: str, project_id: str) -> BotModel:
        """The bot, refused with 422 when it belongs to another project (a body that names a bot, not a path)."""
        b = await self.s.get(BotModel, bot_id)
        if b is None or b.project_id != project_id:
            raise notebook_error(422, "invalid", "that bot is not in this project")
        return b

    async def _bots(self, project_id: str) -> list[BotModel]:
        return list((await self.s.execute(select(BotModel).where(BotModel.project_id == project_id).order_by(
            BotModel.created_at, BotModel.name))).scalars().all())

    # -- the roster ---------------------------------------------------------------------------------------------------
    async def ensure_defaults(self, project_id: str) -> None:
        """Create the three template bots when the project has none. Two first reads at once create them once: the
        insert skips a slug that is already there. They are created a microsecond apart so the roster keeps their order."""
        if (await self.s.execute(select(func.count()).select_from(BotModel).where(BotModel.project_id == project_id))).scalar():
            return
        now = datetime.now()
        for i, t in enumerate(DEFAULT_BOTS):
            await self.s.execute(pg_insert(BotModel).values(
                id=new_id("bot"), project_id=project_id, template_slug=t["slug"], state="active", core_notes="",
                created_at=now + timedelta(microseconds=i), updated_at=now, **t).on_conflict_do_nothing(index_elements=["project_id", "slug"]))
        await self.s.commit()

    async def works(self, project_id: str, bot_id: str | None = None) -> dict[str, list[dict[str, Any]]]:
        """The works assigned to bots, newest first, as ``WorkRef``s grouped by bot id; ``bot_id`` narrows to one bot."""
        stmt = select(NotebookModel).where(NotebookModel.project_id == project_id)
        stmt = stmt.where(NotebookModel.bot_id == bot_id) if bot_id else stmt.where(NotebookModel.bot_id.is_not(None))
        nbs = list((await self.s.execute(stmt.order_by(NotebookModel.updated_at.desc()))).scalars().all())
        ids = [n.id for n in nbs]
        if not ids:
            return {}
        questions = dict((await self.s.execute(select(WorkspaceThreadModel.notebook_id, func.count()).where(
            WorkspaceThreadModel.notebook_id.in_(ids), WorkspaceThreadModel.kind == "question",
            WorkspaceThreadModel.state == "open").group_by(WorkspaceThreadModel.notebook_id))).all())
        outputs = dict((await self.s.execute(select(WorkspaceOutputModel.notebook_id, func.count()).where(
            WorkspaceOutputModel.notebook_id.in_(ids), WorkspaceOutputModel.removed == False)  # noqa: E712
            .group_by(WorkspaceOutputModel.notebook_id))).all())
        progress: dict[str, str | None] = {}
        for nb_id, content in (await self.s.execute(
                select(WorkspaceOutputModel.notebook_id, WorkspaceOutputVersionModel.content)
                .join(WorkspaceOutputVersionModel, (WorkspaceOutputVersionModel.output_id == WorkspaceOutputModel.id)
                      & (WorkspaceOutputVersionModel.n == WorkspaceOutputModel.head_version))
                .where(WorkspaceOutputModel.notebook_id.in_(ids), WorkspaceOutputModel.type == "pages",
                       WorkspaceOutputModel.removed == False))).all():  # noqa: E712
            progress.setdefault(nb_id, pages_progress(content))
        out: dict[str, list[dict[str, Any]]] = {}
        for n in nbs:
            # the run lock is the truth for "running"; a stored 'running' with no lock is a finished run not yet reaped
            status = "running" if n.active_run_id else "needs_you" if questions.get(n.id) else "idle" if n.status == "running" else n.status
            out.setdefault(n.bot_id, []).append({
                "id": n.id, "title": n.title, "status": status, "updated_at": n.updated_at,
                "open_questions": questions.get(n.id, 0), "outputs": outputs.get(n.id, 0), "progress": progress.get(n.id)})
        return out

    async def _count_by_bot(self, model: Any, project_id: str, *where: Any) -> dict[str, int]:
        return dict((await self.s.execute(select(model.bot_id, func.count()).where(
            model.project_id == project_id, model.bot_id.is_not(None), *where).group_by(model.bot_id))).all())

    async def roster(self, project_id: str, only: BotModel | None = None) -> list[dict[str, Any]]:
        """Every bot of the project as a ``BotRow`` (``only``: just that one)."""
        bots = [only] if only else await self._bots(project_id)
        works = await self.works(project_id, only.id if only else None)
        skills = await self._count_by_bot(SkillModel, project_id, SkillModel.state != "archived")
        knows = await self._count_by_bot(MemoryEntryModel, project_id, MemoryEntryModel.state == "current")
        routines = await self._count_by_bot(RoutineModel, project_id)
        rows = []
        for b in bots:
            mine = works.get(b.id, [])
            open_q = sum(w["open_questions"] for w in mine)
            running = next((w for w in mine if w["status"] == "running"), None)
            status = "working" if running else "needs_you" if open_q else "failed" if mine and mine[0]["status"] == "failed" else "idle"
            rows.append({**bot_out(b), "status": status, "current": running or (mine[0] if mine else None), "open_questions": open_q,
                         "counts": {"works": len(mine), "skills": skills.get(b.id, 0), "knows": knows.get(b.id, 0),
                                    "routines": routines.get(b.id, 0)}})
        return rows

    async def detail(self, b: BotModel) -> dict[str, Any]:
        return {**(await self.roster(b.project_id, b))[0], "access": await self.access(b)}

    # -- writes -------------------------------------------------------------------------------------------------------
    async def create(self, project_id: str, *, name: str, role: str, instructions: str, template_slug: str | None,
                     avatar: str | None, by: str | None) -> BotModel:
        b = BotModel(id=new_id("bot"), project_id=project_id, slug=await free_slug(self.s, BotModel, project_id, name),
                     name=name.strip(), role=role.strip(), instructions=instructions, template_slug=template_slug, avatar=avatar,
                     created_by=by)
        self.s.add(b)
        await self.s.commit()
        return b

    async def patch(self, b: BotModel, fields: dict[str, Any]) -> BotModel:
        """Change the given fields. The slug stays: links to a bot do not break when it is renamed."""
        for k, v in fields.items():
            setattr(b, k, v)
        b.updated_at = datetime.now()
        await self.s.commit()
        return b

    async def access(self, b: BotModel) -> list[dict[str, Any]]:
        rows = (await self.s.execute(select(BotAccessModel).where(BotAccessModel.bot_id == b.id).order_by(BotAccessModel.position))).scalars().all()
        return [{"kind": a.kind, "ref_id": a.ref_id, "label": a.label, "approval": a.approval} for a in rows]

    async def set_access(self, b: BotModel, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Replace the bot's access list. The same thing listed twice keeps its last line."""
        await self.s.execute(delete(BotAccessModel).where(BotAccessModel.bot_id == b.id))
        unique = {(i["kind"], i["ref_id"]): i for i in items}
        for pos, i in enumerate(unique.values()):
            self.s.add(BotAccessModel(bot_id=b.id, kind=i["kind"], ref_id=i["ref_id"], label=i.get("label") or i["ref_id"],
                                      approval=i["approval"], position=pos))
        await self.s.commit()
        return await self.access(b)

    async def assign(self, nb: NotebookModel, bot_id: str | None) -> str | None:
        """Say who does a work; None takes the bot off it."""
        if bot_id is not None:
            await self.bot_in_project(bot_id, nb.project_id)
        nb.bot_id = bot_id
        await self.s.commit()
        return bot_id
