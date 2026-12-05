"""Workspace routes: a notebook seen as typed outputs (tabs) that update in place.

GET  /notebooks/{id}/workspace?viewer=            phases, outputs (head content, changed, stale), threads, activity
POST /notebooks/{id}/phases                       a new request on the same work opens a phase
POST /notebooks/{id}/outputs                      an output a caller writes itself (not projected from a cell)
PUT  /workspace-outputs/{id}/content              a new version of such an output
GET  /workspace-outputs/{id}/versions[/{n}]       history
POST /workspace-outputs/{id}/revert               undo: a new version with an old version's content
POST /workspace-outputs/{id}/seen                 "I have looked at this"
POST /notebooks/{id}/threads                      a question (from an agent) or a note (from a person); a note can be
                                                  handed to the agent with ``apply``: it plans cells and runs them
POST /workspace-threads/{id}/answer | /reassign    an answered question is also remembered as a decision, unless
                                                  ``remember`` is false or it was Apply / Discard of a change
GET  /projects/{project}/workspace/inbox          open questions across all work
"""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.dependencies import get_db_session
from ..db import bot_models, notebook_models, workspace_models  # noqa: F401  (registers the tables on SQLModel.metadata)
from ..schemas.notebook import notebook_error

router = APIRouter()

# The first six are projected from cells; the rest are written by a caller (an agent) through POST /outputs.
OutputType = Literal["table", "cases", "gallery", "text", "change", "data",
                     "pages", "chart", "check", "claims", "compare", "edits", "answers"]


class _Req(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PhaseCreate(_Req):
    request: str = Field(..., min_length=1, max_length=4000)
    bench: str | None = Field(None, max_length=80)
    by: str | None = None
    apply: bool = False  # hand the request to the agent: it plans cells and runs them
    bot_id: str | None = None  # the role that does this step, when the work is a chain of roles
    title: str | None = Field(None, max_length=120)


class PhasePatch(_Req):
    bot_id: str | None = None
    title: str | None = Field(None, max_length=120)


class OutputCreate(_Req):
    type: OutputType
    title: str = Field(..., min_length=1, max_length=120)
    content: dict[str, Any]
    key: str | None = Field(None, pattern=r"^[A-Za-z0-9_.\-]{1,60}$")
    by: str | None = None
    by_kind: Literal["agent", "user"] = "agent"


class ContentPut(_Req):
    content: dict[str, Any]
    cause: str | None = Field(None, max_length=300)
    by: str | None = None
    by_kind: Literal["agent", "user"] = "user"


class RevertRequest(_Req):
    to: int = Field(..., ge=1)
    by: str | None = None


class SeenRequest(_Req):
    user: str = Field(..., min_length=1, max_length=120)


class ThreadCreate(_Req):
    kind: Literal["question", "note"]
    body: str = Field(..., min_length=1, max_length=4000)
    output_id: str | None = None
    item_key: str | None = Field(None, max_length=200)
    options: list[str] = Field(default_factory=list, max_length=6)
    assignee: str | None = Field(None, max_length=120)
    by: str | None = None
    apply: bool = False  # notes only


class AnswerRequest(_Req):
    answer: str = Field(..., min_length=1, max_length=4000)
    by: str | None = None
    remember: bool = True  # an answered question becomes a decision the project knows (services/bots/learning.py)


class ReassignRequest(_Req):
    assignee: str = Field(..., min_length=1, max_length=120)
    by: str | None = None


def _svc(session: AsyncSession):
    from ..services.workspace.service import WorkspaceService

    return WorkspaceService(session)


async def _hand_to_agent(session: AsyncSession, notebook_id: str, text: str, by: str | None) -> dict[str, Any]:
    """Give a note or a new request to Ask. It plans cells; when it planned any, a run starts from the first new one.
    Returns ``{"planned": [names], "run_id", "reason"}``; ``reason`` says why nothing happened (e.g. no AI configured)."""
    from ..schemas.notebook import AskRequest, RunCreate
    from ..services.notebook import runner
    from .notebook_keep import ask

    res = await ask(notebook_id, AskRequest(text=text, by=by), session)
    planned = res.get("planned") or []
    if not planned:
        err = ((res.get("ask_cell") or {}).get("latest") or {}).get("error") or {}
        return {"planned": [], "run_id": None, "reason": err.get("message") or "the agent planned nothing"}
    svc = _svc(session)
    nb = await svc.nb.require_notebook(notebook_id)
    await svc.nb.reap(nb)
    if nb.active_run_id:
        return {"planned": [c["name"] for c in planned], "run_id": None, "reason": "a run is already in progress"}
    run = await runner.start_run(session, nb, RunCreate(from_cell_id=planned[0]["id"], triggered_by=by, via_agent="workspace"))
    return {"planned": [c["name"] for c in planned], "run_id": run.id, "reason": None}


@router.get("/notebooks/{notebook_id}/workspace")
async def get_workspace(notebook_id: str, viewer: str | None = Query(None, max_length=120),
                        session: AsyncSession = Depends(get_db_session)):
    svc = _svc(session)
    return await svc.view(await svc.nb.require_notebook(notebook_id), viewer)


@router.post("/notebooks/{notebook_id}/phases", status_code=201)
async def add_phase(notebook_id: str, body: PhaseCreate, session: AsyncSession = Depends(get_db_session)):
    svc = _svc(session)
    nb = await svc.nb.require_notebook(notebook_id)
    ph = await svc.add_phase(nb, body.request, body.bench, body.by, bot_id=body.bot_id, title=body.title)
    out: dict[str, Any] = {"id": ph.id, "n": ph.n, "request": ph.request, "bench": ph.bench, "bot_id": ph.bot_id, "title": ph.title}
    if body.apply:
        out["agent"] = await _hand_to_agent(session, notebook_id, body.request, body.by)
    return out


@router.patch("/workspace-phases/{phase_id}")
async def patch_phase(phase_id: str, body: PhasePatch, session: AsyncSession = Depends(get_db_session)):
    """Say which role does a step of a chain, and what the step is called."""
    from ..db.workspace_models import WorkspacePhaseModel

    ph = await session.get(WorkspacePhaseModel, phase_id)
    if ph is None:
        raise notebook_error(404, "phase_not_found", "no such phase")
    ph.bot_id, ph.title = body.bot_id, body.title
    await session.commit()
    return {"id": ph.id, "n": ph.n, "bot_id": ph.bot_id, "title": ph.title}


@router.post("/notebooks/{notebook_id}/outputs", status_code=201)
async def create_output(notebook_id: str, body: OutputCreate, session: AsyncSession = Depends(get_db_session)):
    svc = _svc(session)
    nb = await svc.nb.require_notebook(notebook_id)
    o = await svc.create_output(nb, type=body.type, title=body.title, content=body.content, key=body.key, by=body.by, by_kind=body.by_kind)
    return {"id": o.id, "key": o.key, "head_version": o.head_version}


@router.put("/workspace-outputs/{output_id}/content")
async def put_content(output_id: str, body: ContentPut, session: AsyncSession = Depends(get_db_session)):
    svc = _svc(session)
    o = await svc.require_output(output_id)
    v = await svc.put_content(o, body.content, cause=body.cause, by=body.by, by_kind=body.by_kind)
    return {"id": o.id, "head_version": v.n, "change": v.change}


@router.get("/workspace-outputs/{output_id}/versions")
async def list_versions(output_id: str, session: AsyncSession = Depends(get_db_session)):
    svc = _svc(session)
    return await svc.versions(await svc.require_output(output_id))


@router.get("/workspace-outputs/{output_id}/versions/{n}")
async def get_version(output_id: str, n: int, session: AsyncSession = Depends(get_db_session)):
    svc = _svc(session)
    return await svc.version(await svc.require_output(output_id), n)


@router.post("/workspace-outputs/{output_id}/revert")
async def revert(output_id: str, body: RevertRequest, session: AsyncSession = Depends(get_db_session)):
    svc = _svc(session)
    o = await svc.require_output(output_id)
    v = await svc.revert(o, body.to, body.by)
    return {"id": o.id, "head_version": v.n}


@router.post("/workspace-outputs/{output_id}/seen")
async def seen(output_id: str, body: SeenRequest, session: AsyncSession = Depends(get_db_session)):
    svc = _svc(session)
    return {"seen_version": await svc.mark_seen(await svc.require_output(output_id), body.user)}


@router.post("/notebooks/{notebook_id}/threads", status_code=201)
async def add_thread(notebook_id: str, body: ThreadCreate, session: AsyncSession = Depends(get_db_session)):
    svc = _svc(session)
    nb = await svc.nb.require_notebook(notebook_id)
    if body.apply and body.kind != "note":
        raise notebook_error(422, "invalid", "only a note can be handed to the agent")
    t = await svc.add_thread(nb, kind=body.kind, body=body.body, output_id=body.output_id, item_key=body.item_key,
                             options=body.options, assignee=body.assignee, by=body.by)
    out = svc.thread_out(t)
    if body.apply:
        text = body.body
        if body.output_id:
            o = await svc.require_output(body.output_id)
            text = f"About “{o.title}”" + (f", item {body.item_key}" if body.item_key else "") + f": {body.body}"
        tid = t.id
        agent = await _hand_to_agent(session, notebook_id, text, body.by)
        t = await _svc(session).require_thread(tid)
        if agent["run_id"]:
            t.state = "applying"
        else:
            t.answer = agent["reason"]
        await session.commit()
        out = {**_svc(session).thread_out(t), "agent": agent}
    return out


@router.post("/workspace-threads/{thread_id}/answer")
async def answer_thread(thread_id: str, body: AnswerRequest, session: AsyncSession = Depends(get_db_session)):
    svc = _svc(session)
    t = await svc.answer(await svc.require_thread(thread_id), body.answer, body.by)
    if body.remember:
        from ..services.bots.learning import LearnService

        await LearnService(session).learn_from_answer(t)
    return svc.thread_out(t)


@router.post("/workspace-threads/{thread_id}/reassign")
async def reassign_thread(thread_id: str, body: ReassignRequest, session: AsyncSession = Depends(get_db_session)):
    svc = _svc(session)
    return svc.thread_out(await svc.reassign(await svc.require_thread(thread_id), body.assignee, body.by))


@router.get("/projects/{project}/workspace/inbox")
async def inbox(project: str, assignee: str | None = Query(None, max_length=120), session: AsyncSession = Depends(get_db_session)):
    svc = _svc(session)
    p = await svc.nb.require_project(project)
    return await svc.inbox(p.id, assignee)
