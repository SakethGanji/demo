"""Bots routes: the roster, what the project knows, skills, routines, what a work learned, search and ask.

The shapes are the contract in the studio's ``features/bots/types.ts``; every function of its ``botsApi`` is here.

GET/POST  /projects/{p}/bots                      the roster (the first read creates the three template bots)
GET/PATCH /bots/{id}                              PUT /bots/{id}/access      GET /bots/{id}/works
PUT       /notebooks/{id}/bot                     who does a work
POST      /bots/{id}/start                        start one of the bot's use cases as a work, and run it
GET/POST  /projects/{p}/memory                    PATCH /memory/{id}
POST      /memory/{id}/keep | discard | forget | undo | checked              GET /memory/{id}/versions
GET/POST  /projects/{p}/skills                    GET/PATCH /skills/{id}
POST      /skills/{id}/approve | lock | unlock | pin | unpin | archive | restore | revert
GET       /skills/{id}/versions | uses
GET/POST  /projects/{p}/routines                  PATCH /routines/{id}
POST      /routines/{id}/run                      GET/POST /routines/{id}/runs
GET       /notebooks/{id}/learned                 POST /notebooks/{id}/uses | proposals
POST      /learn-proposals/{id}/keep | discard | undo
POST      /workspace-outputs/{id}/remember        propose an output's content as knowledge
GET       /projects/{p}/search?q=                 POST /projects/{p}/ask

Not in the studio's contract, for an agent and the demo seed: POST /notebooks/{id}/uses, POST /notebooks/{id}/proposals,
POST /routines/{id}/runs, and the optional fields marked "beyond the contract" on the request bodies below.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, get_args

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.dependencies import get_db_session
from ..db import bot_models, notebook_models, workspace_models  # noqa: F401  (registers the tables on SQLModel.metadata)
from ..schemas.notebook import notebook_error
from ..services import authz
from ..services.bots import catalogue
from ..services.bots.learning import LearnService, proposal_out
from ..services.bots.memory import MemoryService
from ..services.bots.routines import RoutineService, run_out
from ..services.bots.search import SearchService
from ..services.bots.service import CORE_NOTES_MAX, BotService, bot_out
from ..services.bots.skills import SkillService

router = APIRouter()

Subject = Literal["site", "data", "code", "docs", "decision", "other"]
Origin = Literal["person", "project_system", "outside", "bot"]
EntryState = Literal["proposed", "current", "changed", "out_of_date", "forgotten"]
ByKind = Literal["person", "bot"]
Name = Field(..., min_length=1, max_length=120)
By = Field(None, max_length=120)


class _Req(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ByRequest(_Req):
    by: str | None = By


# -- bots -------------------------------------------------------------------------------------------------------------
class BotCreate(_Req):
    name: str = Name
    role: str = Field(..., max_length=300)
    instructions: str = Field("", max_length=20000)
    template_slug: str | None = Field(None, max_length=80)
    avatar: str | None = Field(None, max_length=40)
    by: str | None = By


class BotPatch(_Req):
    name: str | None = Field(None, min_length=1, max_length=120)
    role: str | None = Field(None, max_length=300)
    instructions: str | None = Field(None, max_length=20000)
    core_notes: str | None = Field(None, max_length=CORE_NOTES_MAX)
    state: Literal["active", "paused", "retired"] | None = None
    avatar: str | None = Field(None, max_length=40)
    model: str | None = Field(None, max_length=120)


class AccessItem(_Req):
    kind: Literal["connection", "secret", "login"]
    ref_id: str = Field(..., min_length=1, max_length=200)
    label: str = Field("", max_length=200)
    approval: Literal["never", "ask", "always_ask"] = "ask"


class AccessPut(_Req):
    items: list[AccessItem] = Field(..., max_length=100)


class AssignRequest(_Req):
    bot_id: str | None


@router.get("/projects/{project}/bots")
async def list_bots(project: str, session: AsyncSession = Depends(get_db_session)):
    svc = BotService(session)
    p = await svc.nb.require_project(project)
    await svc.ensure_defaults(p.id)
    return await svc.roster(p.id)


@router.get("/projects/{project}/chains")
async def list_chains(project: str, session: AsyncSession = Depends(get_db_session)):
    """Use cases done by several roles in turn (the platform catalogue), each step with the project's bot for that role."""
    svc = BotService(session)
    p = await svc.nb.require_project(project)
    await svc.ensure_defaults(p.id)
    by_slug = {b["template_slug"]: b for b in await svc.roster(p.id)}
    out = catalogue.chains()
    for c in out:
        for s in c["steps"]:
            b = by_slug.get(s["bot"])
            s["bot"] = {"id": b["id"], "name": b["name"], "avatar": b["avatar"]} if b else {"id": None, "name": s["bot"], "avatar": None}
    return out


@router.post("/projects/{project}/bots", status_code=201)
async def create_bot(project: str, body: BotCreate, request: Request, session: AsyncSession = Depends(get_db_session)):
    svc = BotService(session)
    p = await svc.nb.require_project(project)
    authz.authorize(request, "bot.manage", {"project_id": p.id})
    return bot_out(await svc.create(p.id, name=body.name, role=body.role, instructions=body.instructions,
                                    template_slug=body.template_slug, avatar=body.avatar, by=body.by))


@router.get("/bots/{bot_id}")
async def get_bot(bot_id: str, session: AsyncSession = Depends(get_db_session)):
    svc = BotService(session)
    return await svc.detail(await svc.require_bot(bot_id))


@router.patch("/bots/{bot_id}")
async def patch_bot(bot_id: str, body: BotPatch, request: Request, session: AsyncSession = Depends(get_db_session)):
    svc = BotService(session)
    b = await svc.require_bot(bot_id)
    authz.authorize(request, "bot.manage", {"project_id": b.project_id, "bot_id": b.id})
    fields = body.model_dump(exclude_unset=True)
    # avatar and model may be cleared with null; the text fields may not
    fields = {k: v for k, v in fields.items() if v is not None or k in ("avatar", "model")}
    return bot_out(await svc.patch(b, fields))


@router.put("/bots/{bot_id}/access")
async def set_bot_access(bot_id: str, body: AccessPut, request: Request, session: AsyncSession = Depends(get_db_session)):
    svc = BotService(session)
    b = await svc.require_bot(bot_id)
    authz.authorize(request, "bot.manage", {"project_id": b.project_id, "bot_id": b.id})
    return await svc.set_access(b, [i.model_dump() for i in body.items])


@router.get("/bots/{bot_id}/works")
async def bot_works(bot_id: str, session: AsyncSession = Depends(get_db_session)):
    svc = BotService(session)
    b = await svc.require_bot(bot_id)
    return (await svc.works(b.project_id, b.id)).get(b.id, [])

class StartRequest(_Req):
    use_case: str = Field(..., min_length=1, max_length=80)
    connection: str | None = Field(None, max_length=120)
    by: str | None = By


@router.post("/bots/{bot_id}/start", status_code=201)
async def start_use_case(bot_id: str, body: StartRequest, request: Request, session: AsyncSession = Depends(get_db_session)):
    """Start one of the bot's use cases: a work with that use case's steps, assigned to the bot, and its first run.

    The use case comes from the platform catalogue (``services/bots/catalogue.py``); a project cannot hand a bot
    anything else. One that changes a real system needs a writable connection, and still stops for a person to apply."""
    from ..db.connection_models import ProjectConnectionModel
    from ..db.models import ProjectModel
    from ..schemas.notebook import NotebookCreate, RunCreate
    from ..services.notebook import runner
    from ..services.notebook.service import NotebookService
    from sqlalchemy import select

    svc = BotService(session)
    b = await svc.require_bot(bot_id)
    authz.authorize(request, "work.start", {"project_id": b.project_id, "bot_id": b.id})
    if b.state != "active":
        raise notebook_error(409, "bot_paused", "this bot is paused in this project")
    uc = next((u for u in catalogue.use_cases(b.template_slug) if u["key"] == body.use_case), None)
    if uc is None:
        raise notebook_error(404, "use_case_not_found", f"{b.name} does not offer '{body.use_case}'")
    if not uc["available"]:
        raise notebook_error(409, "use_case_unavailable", uc["unavailable_reason"])
    if uc["needs"] == "connection":
        conn = (await session.execute(select(ProjectConnectionModel).where(
            ProjectConnectionModel.project_id == b.project_id, ProjectConnectionModel.name == (body.connection or "")))).scalars().first()
        if conn is None:
            raise notebook_error(422, "connection_required", "choose one of the project's connections")
        if uc["writes"] and conn.readonly:
            raise notebook_error(422, "connection_read_only", f"'{conn.name}' is read-only and this use case proposes a change")
    project = await session.get(ProjectModel, b.project_id)
    bot_name, project_id = b.name, b.project_id
    nb = await NotebookService(session).create(project, NotebookCreate(
        title=uc["title"], template=catalogue.find(b.template_slug, uc["key"])["template"], connection=body.connection,
        created_by=body.by, description=uc["description"], bot_id=b.id))
    run = await runner.start_run(session, nb, RunCreate(triggered_by=body.by, via_agent="bot", continue_on_fail=True))
    return {"notebook_id": nb.id, "run_id": run.id, "bot": bot_name, "project_id": project_id}


@router.put("/notebooks/{notebook_id}/bot")
async def assign_bot(notebook_id: str, body: AssignRequest, request: Request, session: AsyncSession = Depends(get_db_session)):
    svc = BotService(session)
    nb = await svc.nb.require_notebook(notebook_id)
    authz.authorize(request, "bot.manage", {"project_id": nb.project_id, "notebook_id": nb.id})
    return {"bot_id": await svc.assign(nb, body.bot_id)}


# -- what the project knows -------------------------------------------------------------------------------------------
class EntryCreate(_Req):
    subject: Subject
    kind: str = Field(..., min_length=1, max_length=40)
    title: str = Field(..., min_length=1, max_length=300)
    text: str = Field("", max_length=20000)
    bot_id: str | None = None
    by: str | None = By
    # beyond the contract (an agent, the seed): how it was learned and in which state it starts
    by_kind: ByKind = "person"
    state: Literal["proposed", "current", "changed", "out_of_date"] = "current"
    origin: Origin = "person"
    from_work_id: str | None = None
    from_output_id: str | None = None
    fingerprint: str | None = Field(None, max_length=120)


class EntryPatch(_Req):
    title: str | None = Field(None, min_length=1, max_length=300)
    text: str | None = Field(None, max_length=20000)
    subject: Subject | None = None
    by: str | None = By
    # beyond the contract: a staleness check marks an entry changed or out of date (forgetting has its own route)
    state: Literal["current", "changed", "out_of_date"] | None = None
    by_kind: ByKind = "person"


@router.get("/projects/{project}/memory")
async def list_entries(project: str, subject: str | None = Query(None), state: str | None = Query(None),
                       bot: str | None = Query(None, max_length=80), q: str | None = Query(None, max_length=300),
                       session: AsyncSession = Depends(get_db_session)):
    """Entries that are not forgotten, or those in ``state``. An empty filter (``?state=``) is the same as none."""
    if subject and subject not in get_args(Subject):
        raise notebook_error(422, "invalid", f"subject is one of: {', '.join(get_args(Subject))}")
    if state and state not in get_args(EntryState):
        raise notebook_error(422, "invalid", f"state is one of: {', '.join(get_args(EntryState))}")
    p = await BotService(session).nb.require_project(project)
    return await MemoryService(session).list(p.id, subject=subject or None, state=state or None, bot=bot or None, q=q)


@router.post("/projects/{project}/memory", status_code=201)
async def add_entry(project: str, body: EntryCreate, request: Request, session: AsyncSession = Depends(get_db_session)):
    bots = BotService(session)
    p = await bots.nb.require_project(project)
    authz.authorize(request, "knowledge.write", {"project_id": p.id})
    if body.bot_id:
        await bots.bot_in_project(body.bot_id, p.id)
    if body.from_work_id and (await bots.nb.require_notebook(body.from_work_id)).project_id != p.id:
        raise notebook_error(422, "invalid", "that work is not in this project")
    svc = MemoryService(session)
    e = await svc.create(p.id, subject=body.subject, kind=body.kind, title=body.title, text=body.text, by=body.by, by_kind=body.by_kind,
                         state=body.state, origin=body.origin, bot_id=body.bot_id, from_work_id=body.from_work_id,
                         from_output_id=body.from_output_id, fingerprint=body.fingerprint,
                         confirmed_by=body.by if body.by_kind == "person" and body.state == "current" else None)
    return await svc.out(e)


@router.patch("/memory/{entry_id}")
async def edit_entry(entry_id: str, body: EntryPatch, request: Request, session: AsyncSession = Depends(get_db_session)):
    svc = MemoryService(session)
    e = await svc.require_entry(entry_id)
    authz.authorize(request, "knowledge.write", {"project_id": e.project_id, "entry_id": e.id})
    return await svc.out(await svc.edit(e, title=body.title, text=body.text, subject=body.subject, state=body.state, by=body.by,
                                        by_kind=body.by_kind))


@router.get("/memory/{entry_id}/versions")
async def entry_versions(entry_id: str, session: AsyncSession = Depends(get_db_session)):
    svc = MemoryService(session)
    return await svc.versions(await svc.require_entry(entry_id))


@router.post("/memory/{entry_id}/{act}")
async def entry_act(entry_id: str, act: Literal["keep", "discard", "forget", "undo", "checked"], body: ByRequest, request: Request,
                    session: AsyncSession = Depends(get_db_session)):
    svc = MemoryService(session)
    e = await svc.require_entry(entry_id)
    authz.authorize(request, "knowledge.write", {"project_id": e.project_id, "entry_id": e.id})
    return await svc.out(await svc.act(e, act, body.by))


# -- skills -----------------------------------------------------------------------------------------------------------
class SkillCreate(_Req):
    bot_id: str
    name: str = Name
    description: str = Field("", max_length=1024)
    body: str = Field("", max_length=60000)
    notebook_id: str | None = None
    by: str | None = By
    # beyond the contract: a skill a bot wrote starts as a draft; ``state`` sets it outright (the seed's stale one)
    by_kind: ByKind = "person"
    state: Literal["draft", "active", "stale"] | None = None


class SkillPatch(_Req):
    name: str | None = Field(None, min_length=1, max_length=120)
    description: str | None = Field(None, max_length=1024)
    body: str | None = Field(None, max_length=60000)
    change: str | None = Field(None, max_length=300)
    by: str | None = By
    by_kind: ByKind = "person"  # beyond the contract


class SkillRevert(_Req):
    to: int = Field(..., ge=1)
    by: str | None = By


@router.get("/projects/{project}/skills")
async def list_skills(project: str, bot: str | None = Query(None, max_length=80), session: AsyncSession = Depends(get_db_session)):
    p = await BotService(session).nb.require_project(project)
    return await SkillService(session).list(p.id, bot)


@router.post("/projects/{project}/skills", status_code=201)
async def add_skill(project: str, body: SkillCreate, request: Request, session: AsyncSession = Depends(get_db_session)):
    bots = BotService(session)
    p = await bots.nb.require_project(project)
    authz.authorize(request, "skill.approve", {"project_id": p.id})
    svc = SkillService(session)
    sk = await svc.create(await bots.bot_in_project(body.bot_id, p.id), name=body.name, description=body.description, body=body.body,
                          notebook_id=body.notebook_id, by=body.by, by_kind=body.by_kind, state=body.state)
    return await svc.out(sk)


@router.get("/skills/{skill_id}")
async def get_skill(skill_id: str, session: AsyncSession = Depends(get_db_session)):
    svc = SkillService(session)
    return await svc.out(await svc.require_skill(skill_id))


@router.patch("/skills/{skill_id}")
async def edit_skill(skill_id: str, body: SkillPatch, request: Request, session: AsyncSession = Depends(get_db_session)):
    svc = SkillService(session)
    sk = await svc.require_skill(skill_id)
    authz.authorize(request, "skill.approve", {"project_id": sk.project_id, "skill_id": sk.id})
    return await svc.out(await svc.edit(sk, name=body.name, description=body.description, body=body.body, change=body.change,
                                        by=body.by, by_kind=body.by_kind))


@router.get("/skills/{skill_id}/versions")
async def skill_versions(skill_id: str, session: AsyncSession = Depends(get_db_session)):
    svc = SkillService(session)
    return await svc.versions(await svc.require_skill(skill_id))


@router.get("/skills/{skill_id}/uses")
async def skill_uses(skill_id: str, session: AsyncSession = Depends(get_db_session)):
    svc = SkillService(session)
    return await svc.uses(await svc.require_skill(skill_id))


@router.post("/skills/{skill_id}/revert")
async def revert_skill(skill_id: str, body: SkillRevert, request: Request, session: AsyncSession = Depends(get_db_session)):
    svc = SkillService(session)
    sk = await svc.require_skill(skill_id)
    authz.authorize(request, "skill.approve", {"project_id": sk.project_id, "skill_id": sk.id})
    return await svc.out(await svc.revert(sk, body.to, body.by))


@router.post("/skills/{skill_id}/{act}")
async def skill_act(skill_id: str, act: Literal["approve", "lock", "unlock", "pin", "unpin", "archive", "restore"], body: ByRequest,
                    request: Request, session: AsyncSession = Depends(get_db_session)):
    svc = SkillService(session)
    sk = await svc.require_skill(skill_id)
    authz.authorize(request, "skill.approve", {"project_id": sk.project_id, "skill_id": sk.id})
    return await svc.out(await svc.act(sk, act))


# -- routines ---------------------------------------------------------------------------------------------------------
class Deliver(_Req):
    to: Literal["inbox", "email", "webhook", "none"]
    address: str | None = Field(None, max_length=500)


class RoutineCreate(BaseModel):
    """The studio sends ``Partial<Routine> & {name, by}``, so fields the engine derives (id, schedule_text, live,
    next_run_at, last_*, bot_name, project_id) may come along; they are ignored rather than refused."""

    model_config = ConfigDict(extra="ignore")

    name: str = Name
    by: str | None = By
    bot_id: str | None = None
    target_kind: Literal["workflow", "check", "notebook", "work_request"] = "work_request"
    target_ref: str | None = Field(None, max_length=200)
    request: str | None = Field(None, max_length=4000)
    cron: str | None = Field(None, max_length=120)
    every_seconds: int | None = Field(None, ge=1)
    deliver: Deliver = Deliver(to="inbox")
    enabled: bool = True


class RoutinePatch(_Req):
    name: str | None = Field(None, min_length=1, max_length=120)
    cron: str | None = Field(None, max_length=120)
    every_seconds: int | None = Field(None, ge=1)
    enabled: bool | None = None
    deliver: Deliver | None = None
    request: str | None = Field(None, max_length=4000)


class RoutineRunRecord(_Req):
    status: Literal["ok", "failed", "quiet", "skipped"]
    summary: str | None = Field(None, max_length=2000)
    work_id: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    by: str | None = By


def _naive(t: datetime | None) -> datetime | None:
    """Server-local time without a zone, which is how every timestamp of the engine is stored."""
    return t.astimezone().replace(tzinfo=None) if t is not None and t.tzinfo is not None else t


@router.get("/projects/{project}/routines")
async def list_routines(project: str, bot: str | None = Query(None, max_length=80), session: AsyncSession = Depends(get_db_session)):
    p = await BotService(session).nb.require_project(project)
    return await RoutineService(session).list(p.id, bot)


@router.post("/projects/{project}/routines", status_code=201)
async def add_routine(project: str, body: RoutineCreate, request: Request, session: AsyncSession = Depends(get_db_session)):
    bots = BotService(session)
    p = await bots.nb.require_project(project)
    authz.authorize(request, "routine.manage", {"project_id": p.id})
    if body.bot_id:
        await bots.bot_in_project(body.bot_id, p.id)
    svc = RoutineService(session)
    fields = body.model_dump(exclude={"by", "deliver"}) | {"deliver": body.deliver.model_dump(exclude_none=True)}
    return await svc.out(await svc.create(p.id, fields, body.by))


@router.patch("/routines/{routine_id}")
async def edit_routine(routine_id: str, body: RoutinePatch, request: Request, session: AsyncSession = Depends(get_db_session)):
    svc = RoutineService(session)
    r = await svc.require_routine(routine_id)
    authz.authorize(request, "routine.manage", {"project_id": r.project_id, "routine_id": r.id})
    fields = body.model_dump(exclude_unset=True, exclude={"deliver"})
    # the schedule and the request may be cleared with null; the rest may not
    fields = {k: v for k, v in fields.items() if v is not None or k in ("cron", "every_seconds", "request")}
    if body.deliver is not None:
        fields["deliver"] = body.deliver.model_dump(exclude_none=True)
    return await svc.out(await svc.patch(r, fields))


@router.post("/routines/{routine_id}/run")
async def run_routine(routine_id: str, body: ByRequest, request: Request, session: AsyncSession = Depends(get_db_session)):
    svc = RoutineService(session)
    r = await svc.require_routine(routine_id)
    authz.authorize(request, "routine.manage", {"project_id": r.project_id, "routine_id": r.id})
    return run_out(await svc.run(r, body.by))


@router.get("/routines/{routine_id}/runs")
async def routine_runs(routine_id: str, session: AsyncSession = Depends(get_db_session)):
    svc = RoutineService(session)
    return await svc.runs(await svc.require_routine(routine_id))


@router.post("/routines/{routine_id}/runs", status_code=201)
async def record_routine_run(routine_id: str, body: RoutineRunRecord, request: Request, session: AsyncSession = Depends(get_db_session)):
    svc = RoutineService(session)
    r = await svc.require_routine(routine_id)
    authz.authorize(request, "routine.manage", {"project_id": r.project_id, "routine_id": r.id})
    return run_out(await svc.record_run(r, status=body.status, summary=body.summary, work_id=body.work_id,
                                        started_at=_naive(body.started_at), finished_at=_naive(body.finished_at), by=body.by))


# -- a work: what it used and what it learned -------------------------------------------------------------------------
class UseCreate(_Req):
    ref_kind: Literal["entry", "skill"]
    ref_id: str
    how: Literal["loaded", "searched", "followed"]
    outcome: Literal["finished", "failed", "corrected"] | None = None


class ProposalSource(_Req):
    kind: Literal["thread", "output", "step"]
    id: str = Field(..., min_length=1, max_length=120)
    label: str = Field(..., min_length=1, max_length=200)


class ProposalCreate(_Req):
    title: str = Field(..., min_length=1, max_length=200)
    text: str = Field(..., min_length=1, max_length=60000)
    target: Literal["knowledge", "skill", "core_notes"] = "knowledge"
    subject: Subject | None = None
    kind: str | None = Field(None, max_length=40)  # the kind of the entry it becomes
    source: ProposalSource  # grounded only: no source, no proposal
    origin: Origin = "bot"
    phase_id: str | None = None


@router.get("/notebooks/{notebook_id}/learned")
async def learned(notebook_id: str, session: AsyncSession = Depends(get_db_session)):
    nb = await BotService(session).nb.require_notebook(notebook_id)
    return await LearnService(session).learned(nb)


@router.post("/notebooks/{notebook_id}/uses", status_code=201)
async def record_use(notebook_id: str, body: UseCreate, session: AsyncSession = Depends(get_db_session)):
    nb = await BotService(session).nb.require_notebook(notebook_id)
    return await LearnService(session).record_use(nb, ref_kind=body.ref_kind, ref_id=body.ref_id, how=body.how, outcome=body.outcome)


@router.post("/notebooks/{notebook_id}/proposals", status_code=201)
async def propose(notebook_id: str, body: ProposalCreate, session: AsyncSession = Depends(get_db_session)):
    nb = await BotService(session).nb.require_notebook(notebook_id)
    return proposal_out(await LearnService(session).propose(
        nb, title=body.title, text=body.text, target=body.target, subject=body.subject, entry_kind=body.kind,
        source=body.source.model_dump(), origin=body.origin, phase_id=body.phase_id))


@router.post("/learn-proposals/{proposal_id}/{act}")
async def proposal_act(proposal_id: str, act: Literal["keep", "discard", "undo"], body: ByRequest, request: Request,
                       session: AsyncSession = Depends(get_db_session)):
    svc = LearnService(session)
    p = await svc.require_proposal(proposal_id)
    authz.authorize(request, "skill.approve" if p.target == "skill" else "knowledge.write", {"project_id": p.project_id, "proposal_id": p.id})
    return proposal_out(await svc.act(p, act, body.by))


@router.post("/workspace-outputs/{output_id}/remember")
async def remember_output(output_id: str, body: ByRequest, request: Request, session: AsyncSession = Depends(get_db_session)):
    from ..services.workspace.service import WorkspaceService

    o = await WorkspaceService(session).require_output(output_id)
    authz.authorize(request, "knowledge.write", {"output_id": o.id})
    return [proposal_out(p) for p in await LearnService(session).remember_output(o)]


# -- search and ask ---------------------------------------------------------------------------------------------------
class AskRequest(_Req):
    q: str = Field(..., min_length=1, max_length=1000)
    by: str | None = By


@router.get("/projects/{project}/search")
async def search(project: str, q: str = Query("", max_length=300), session: AsyncSession = Depends(get_db_session)):
    p = await BotService(session).nb.require_project(project)
    return await SearchService(session).search(p.id, q)


@router.post("/projects/{project}/ask")
async def ask(project: str, body: AskRequest, session: AsyncSession = Depends(get_db_session)):
    p = await BotService(session).nb.require_project(project)
    return await SearchService(session).ask(p.id, body.q)
