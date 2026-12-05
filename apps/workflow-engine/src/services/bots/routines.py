"""Routines: a schedule owned by a bot.

What is real today: a routine whose target is a notebook (a work) is fired by the engine's scheduler
(``engine/cron_scheduler.py`` calls ``tick``) and by "Run now"; both start a notebook run through the existing runner.
Routines with any other target are stored and shown but never started; their ``live`` flag says so, and running one
by hand records a ``skipped`` run that says why.

Times are the server's local time, like module schedules. ``next_run_at`` is moved on before the run starts, so a
crash can not fire the same slot twice.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from croniter import croniter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...db.bot_models import BotModel, RoutineModel, RoutineRunModel
from ...db.notebook_models import NotebookModel, NotebookRunModel
from ...schemas.notebook import notebook_error
from .common import new_id

logger = logging.getLogger(__name__)

MIN_EVERY_SECONDS = 60
SCHEDULER = "routine"  # recorded as the run's ``triggered_by`` when the scheduler fired it
_DAYS = ("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
# how a finished notebook run reads as a routine run: (status, summary)
_RUN_OUTCOME = {"done": ("ok", "Finished"), "stopped_at_write": ("ok", "Finished; a change is waiting to be applied"),
                "needs_you": ("ok", "Stopped: it is waiting for a person"), "failed": ("failed", "The run failed"),
                "cancelled": ("failed", "The run was cancelled"), "interrupted": ("failed", "The run was interrupted")}


# -- the schedule ------------------------------------------------------------------------------------------------------
def check_schedule(cron: str | None, every_seconds: int | None) -> None:
    """Refuse a schedule the scheduler could not follow. Having none is fine: the routine then only runs by hand."""
    if cron and every_seconds:
        raise notebook_error(422, "invalid", "give a cron expression or an interval, not both")
    if cron and (len(cron.split()) != 5 or not croniter.is_valid(cron)):
        raise notebook_error(422, "invalid", f"'{cron}' is not a five-field cron expression")
    if every_seconds is not None and every_seconds < MIN_EVERY_SECONDS:
        raise notebook_error(422, "invalid", f"the shortest interval is {MIN_EVERY_SECONDS} seconds")


def next_after(cron: str | None, every_seconds: int | None, base: datetime) -> datetime | None:
    if every_seconds:
        return base + timedelta(seconds=every_seconds)
    return croniter(cron, base).get_next(datetime) if cron else None


def _count(n: int, unit: str) -> str:
    return f"Every {unit}" if n == 1 else f"Every {n} {unit}s"


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def schedule_text(cron: str | None, every_seconds: int | None) -> str:
    """The schedule in words: "Every Monday at 09:00", "Every 2 hours". A cron expression this does not have words
    for is returned as it is."""
    if every_seconds:
        for size, unit in ((86400, "day"), (3600, "hour"), (60, "minute")):
            if every_seconds % size == 0:
                return _count(every_seconds // size, unit)
        return _count(every_seconds, "second")
    if not cron:
        return "Only when started by hand"
    parts = cron.split()
    if len(parts) != 5:
        return cron
    minute, hour, dom, month, dow = parts
    if month != "*":
        return cron
    if hour == dom == dow == "*" and minute.startswith("*/") and minute[2:].isdigit():
        return _count(int(minute[2:]), "minute")
    if not minute.isdigit():
        return cron
    if dom == dow == "*" and hour.startswith("*/") and hour[2:].isdigit() and minute == "0":
        return _count(int(hour[2:]), "hour")
    if dom == dow == "*" and hour == "*":
        return f"Every hour at :{int(minute):02d}"
    if not hour.isdigit():
        return cron
    at = f"at {int(hour):02d}:{int(minute):02d}"
    if dom == "*" and dow == "*":
        return f"Every day {at}"
    if dom == "*" and dow == "1-5":
        return f"Every weekday {at}"
    if dom == "*" and all(d.isdigit() and int(d) <= 7 for d in dow.split(",")):
        names = [_DAYS[int(d)] for d in dow.split(",")]
        return f"Every {' and '.join([', '.join(names[:-1]), names[-1]] if len(names) > 1 else names)} {at}"
    if dow == "*" and dom.isdigit():
        return f"On the {_ordinal(int(dom))} of every month {at}"
    return cron


def is_live(r: RoutineModel) -> bool:
    """Does the engine's scheduler really fire this routine? Only a scheduled routine that runs a notebook."""
    return r.target_kind == "notebook" and bool(r.target_ref) and bool(r.cron or r.every_seconds)


def run_out(x: RoutineRunModel) -> dict[str, Any]:
    return {"id": x.id, "started_at": x.started_at, "finished_at": x.finished_at, "status": x.status, "summary": x.summary,
            "work_id": x.work_id}


class RoutineService:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def require_routine(self, routine_id: str) -> RoutineModel:
        r = await self.s.get(RoutineModel, routine_id)
        if r is None:
            raise notebook_error(404, "routine_not_found", "Routine not found")
        return r

    # -- reads --------------------------------------------------------------------------------------------------------
    async def out(self, r: RoutineModel) -> dict[str, Any]:
        bot = await self.s.get(BotModel, r.bot_id) if r.bot_id else None
        return self._out(r, bot.name if bot else None)

    @staticmethod
    def _out(r: RoutineModel, bot_name: str | None) -> dict[str, Any]:
        return {"id": r.id, "project_id": r.project_id, "bot_id": r.bot_id, "bot_name": bot_name, "name": r.name,
                "target_kind": r.target_kind, "target_ref": r.target_ref, "request": r.request, "cron": r.cron,
                "every_seconds": r.every_seconds, "schedule_text": schedule_text(r.cron, r.every_seconds), "deliver": r.deliver,
                "enabled": r.enabled, "live": is_live(r), "next_run_at": r.next_run_at if r.enabled else None,
                "last_run_at": r.last_run_at, "last_status": r.last_status, "last_summary": r.last_summary}

    async def list(self, project_id: str, bot: str | None) -> list[dict[str, Any]]:
        await self.settle(project_id=project_id)
        stmt = (select(RoutineModel, BotModel.name).outerjoin(BotModel, BotModel.id == RoutineModel.bot_id)
                .where(RoutineModel.project_id == project_id))
        if bot:
            stmt = stmt.where(RoutineModel.bot_id == bot)
        return [self._out(r, name) for r, name in (await self.s.execute(stmt.order_by(RoutineModel.created_at))).all()]

    async def runs(self, r: RoutineModel) -> list[dict[str, Any]]:
        await self.settle(routine_id=r.id)
        rows = (await self.s.execute(select(RoutineRunModel).where(RoutineRunModel.routine_id == r.id).order_by(
            RoutineRunModel.started_at.desc()).limit(100))).scalars().all()
        return [run_out(x) for x in rows]

    # -- writes -------------------------------------------------------------------------------------------------------
    async def create(self, project_id: str, fields: dict[str, Any], by: str | None) -> RoutineModel:
        check_schedule(fields.get("cron"), fields.get("every_seconds"))
        await self._check_target(project_id, fields.get("target_kind", "work_request"), fields.get("target_ref"))
        r = RoutineModel(id=new_id("rtn"), project_id=project_id, created_by=by, **fields)
        r.next_run_at = next_after(r.cron, r.every_seconds, datetime.now())
        self.s.add(r)
        await self.s.commit()
        return r

    async def _check_target(self, project_id: str, kind: str, ref: str | None) -> None:
        """A routine that runs a notebook must name one of this project. Other targets are stored as given."""
        if kind != "notebook":
            return
        nb = await self.s.get(NotebookModel, ref) if ref else None
        if nb is None or nb.project_id != project_id:
            raise notebook_error(422, "invalid", "a routine that runs a work needs target_ref: the id of a work in this project")

    async def patch(self, r: RoutineModel, fields: dict[str, Any]) -> RoutineModel:
        """Change the given fields. A new schedule, or switching it back on, counts the next run from now."""
        cron, every = fields.get("cron", r.cron), fields.get("every_seconds", r.every_seconds)
        if "cron" in fields and fields["cron"] and "every_seconds" not in fields:
            every = fields["every_seconds"] = None  # a routine has one schedule: setting one kind clears the other
        elif "every_seconds" in fields and fields["every_seconds"] and "cron" not in fields:
            cron = fields["cron"] = None
        check_schedule(cron, every)
        rescheduled = (cron, every) != (r.cron, r.every_seconds) or (fields.get("enabled") and not r.enabled)
        for k, v in fields.items():
            setattr(r, k, v)
        if rescheduled:
            r.next_run_at = next_after(r.cron, r.every_seconds, datetime.now())
        r.updated_at = datetime.now()
        await self.s.commit()
        return r

    async def record_run(self, r: RoutineModel, *, status: str, summary: str | None, work_id: str | None,
                         started_at: datetime | None, finished_at: datetime | None, by: str | None) -> RoutineRunModel:
        """Write down a run that something else did (a delivery step, an import of history). The routine's "last run"
        follows the newest one."""
        started = started_at or datetime.now()
        x = RoutineRunModel(id=new_id("rrun"), routine_id=r.id, started_at=started, finished_at=finished_at or started, status=status,
                            summary=summary, work_id=work_id, triggered_by=by)
        self.s.add(x)
        if r.last_run_at is None or started >= r.last_run_at:
            r.last_run_at, r.last_status, r.last_summary = started, status, summary
        await self.s.commit()
        return x

    # -- running ------------------------------------------------------------------------------------------------------
    async def run(self, r: RoutineModel, by: str | None) -> RoutineRunModel:
        """Start the routine now. A notebook target starts a real run of that notebook; the routine run stays
        ``running`` until ``settle`` sees the notebook run end. Anything that can not be started is a ``skipped`` run
        whose summary says why. Never raises for a reason of that kind."""
        from ...schemas.notebook import RunCreate
        from ..notebook import runner
        from ..notebook.service import NotebookService

        routine_id, kind, ref, now = r.id, r.target_kind, r.target_ref, datetime.now()  # plain values: a rollback expires r
        x = RoutineRunModel(id=new_id("rrun"), routine_id=routine_id, started_at=now, triggered_by=by)
        skipped: str | None = None
        if kind != "notebook":
            skipped = f"Not started: the engine only runs routines that point at a work, and this one is a {kind.replace('_', ' ')}."
        else:
            nb = await self.s.get(NotebookModel, ref or "")
            if nb is None:
                skipped = "Not started: the work this routine runs no longer exists."
            else:
                x.work_id = nb.id
                await NotebookService(self.s).reap(nb)
                if nb.active_run_id:
                    skipped = "Not started: that work was already running."
                else:
                    try:
                        x.notebook_run_id = (await runner.start_run(self.s, nb, RunCreate(triggered_by=by, via_agent="routine"))).id
                    except Exception as e:  # noqa: BLE001 - the reason is recorded on the run, e.g. another run took the lock first
                        await self.s.rollback()
                        detail = getattr(e, "detail", None)
                        skipped = f"Not started: {detail.get('message') if isinstance(detail, dict) else e}"
        if skipped:  # a started run reaches the routine's "last run" when it ends (settle)
            x.status, x.summary, x.finished_at = "skipped", skipped, now
            r = await self.s.get(RoutineModel, routine_id, populate_existing=True)
            r.last_run_at, r.last_status, r.last_summary = now, "skipped", skipped
        self.s.add(x)
        await self.s.commit()
        return x

    async def settle(self, *, project_id: str | None = None, routine_id: str | None = None) -> None:
        """Close the routine runs whose notebook run has ended, and copy the outcome to the routine."""
        stmt = (select(RoutineRunModel, RoutineModel, NotebookRunModel)
                .join(RoutineModel, RoutineModel.id == RoutineRunModel.routine_id)
                .outerjoin(NotebookRunModel, NotebookRunModel.id == RoutineRunModel.notebook_run_id)
                .where(RoutineRunModel.status == "running"))
        if project_id:
            stmt = stmt.where(RoutineModel.project_id == project_id)
        if routine_id:
            stmt = stmt.where(RoutineModel.id == routine_id)
        changed = False
        for x, r, nb_run in (await self.s.execute(stmt.order_by(RoutineRunModel.started_at))).all():
            if nb_run is not None and nb_run.status == "running":
                continue
            status, summary = _RUN_OUTCOME.get(nb_run.status, ("ok", "Finished")) if nb_run else ("failed", "The run it started is gone")
            x.status, x.summary = status, f"{summary} (run {nb_run.n})" if nb_run else summary
            x.finished_at = (nb_run.finished_at if nb_run else None) or datetime.now()
            r.last_run_at, r.last_status, r.last_summary = x.started_at, x.status, x.summary
            changed = True
        if changed:
            await self.s.commit()


async def tick(session_factory: Any) -> int:
    """One pass of the scheduler: settle finished runs, then start every due, enabled routine. Each due routine's
    ``next_run_at`` moves on first (in its own commit), whatever its target; only notebook targets are started.
    Returns how many runs it started. Never raises: a routine can not stop the scheduler."""
    started = 0
    try:
        async with session_factory() as session:
            svc = RoutineService(session)
            await svc.settle()
            now = datetime.now()
            due = (await session.execute(select(RoutineModel).where(
                RoutineModel.enabled == True, RoutineModel.next_run_at <= now).with_for_update(skip_locked=True))).scalars().all()  # noqa: E712
            for r in due:
                r.next_run_at = next_after(r.cron, r.every_seconds, now)
            live = [r.id for r in due if is_live(r)]
            await session.commit()
            for routine_id in live:
                run = await svc.run(await svc.require_routine(routine_id), SCHEDULER)
                started += run.status == "running"
    except Exception:  # noqa: BLE001
        logger.exception("routine tick failed")
    return started
