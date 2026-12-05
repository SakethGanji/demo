"""Workspace service: keeps a notebook's outputs in step with its cell results, and stores what people add on top
(versions, undo, seen marks, questions, notes, phases, the activity trail).

``sync`` is the projection. It runs on every read of a workspace: each top-level cell becomes one output (http cells
share one "Test cases" output); when the projected content differs from the last projection a new version is written.
A person's own edit or an undo is also a version, and stays the head until the cell's result changes again.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...db.bot_models import BotModel
from ...db.notebook_models import NotebookModel
from ...db.workspace_models import (
    WorkspaceEventModel,
    WorkspaceOutputModel,
    WorkspaceOutputVersionModel,
    WorkspaceOutputViewModel,
    WorkspacePhaseModel,
    WorkspaceThreadModel,
)
from ...schemas.notebook import notebook_error
from ..bots.service import bot_brief
from ..notebook import refs
from ..notebook.service import NotebookService, notebook_base
from . import project as P

OUTPUT_TYPES = ("table", "cases", "gallery", "text", "change", "data", "pages", "chart", "check", "claims", "compare", "edits", "answers")
EVENTS_SHOWN = 60


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:16]}"


class WorkspaceService:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session
        self.nb = NotebookService(session)

    # -- lookups ------------------------------------------------------------------------------------------------------
    async def require_output(self, output_id: str) -> WorkspaceOutputModel:
        o = await self.s.get(WorkspaceOutputModel, output_id)
        if o is None:
            raise notebook_error(404, "output_not_found", "Output not found")
        return o

    async def require_thread(self, thread_id: str) -> WorkspaceThreadModel:
        t = await self.s.get(WorkspaceThreadModel, thread_id)
        if t is None:
            raise notebook_error(404, "thread_not_found", "Question or note not found")
        return t

    async def _phases(self, nb_id: str) -> list[WorkspacePhaseModel]:
        return list((await self.s.execute(select(WorkspacePhaseModel).where(
            WorkspacePhaseModel.notebook_id == nb_id).order_by(WorkspacePhaseModel.n))).scalars().all())

    async def _outputs(self, nb_id: str) -> list[WorkspaceOutputModel]:
        return list((await self.s.execute(select(WorkspaceOutputModel).where(
            WorkspaceOutputModel.notebook_id == nb_id).order_by(WorkspaceOutputModel.position, WorkspaceOutputModel.created_at))).scalars().all())

    async def _version(self, output_id: str, n: int) -> WorkspaceOutputVersionModel | None:
        return (await self.s.execute(select(WorkspaceOutputVersionModel).where(
            WorkspaceOutputVersionModel.output_id == output_id, WorkspaceOutputVersionModel.n == n))).scalars().first()

    def _event(self, nb_id: str, kind: str, text: str, *, detail: str | None = None, output_id: str | None = None,
               phase_id: str | None = None, by: str | None = None) -> None:
        self.s.add(WorkspaceEventModel(id=_id("wev"), notebook_id=nb_id, kind=kind, text=text[:300], detail=(detail or None) and detail[:500],
                                       output_id=output_id, phase_id=phase_id, by=by, at=datetime.now()))

    # -- phases -------------------------------------------------------------------------------------------------------
    async def current_phase(self, nb: NotebookModel) -> WorkspacePhaseModel:
        phases = await self._phases(nb.id)
        if phases:
            return phases[-1]
        ph = WorkspacePhaseModel(id=_id("wph"), notebook_id=nb.id, n=1, request=(nb.description or nb.title or "").strip() or "Untitled work",
                                 bench=nb.template_slug, created_by=nb.created_by, created_at=nb.created_at)
        self.s.add(ph)
        await self.s.flush()
        return ph

    async def add_phase(self, nb: NotebookModel, request: str, bench: str | None, by: str | None, *, bot_id: str | None = None,
                        title: str | None = None) -> WorkspacePhaseModel:
        prev = await self.current_phase(nb)
        ph = WorkspacePhaseModel(id=_id("wph"), notebook_id=nb.id, n=prev.n + 1, request=request.strip(), bench=bench, created_by=by,
                                 bot_id=bot_id, title=title)
        self.s.add(ph)
        self._event(nb.id, "phase", f"Phase {ph.n} started", detail=ph.request, phase_id=ph.id, by=by)
        await self.s.commit()
        return ph

    # -- versions -----------------------------------------------------------------------------------------------------
    async def _write_version(self, o: WorkspaceOutputModel, content: dict[str, Any], *, cause: str | None, by: str | None,
                             by_kind: str, sources: list[dict[str, Any]] | None = None, thread_id: str | None = None,
                             event: bool = True) -> WorkspaceOutputVersionModel:
        prev = await self._version(o.id, o.head_version) if o.head_version else None
        v = WorkspaceOutputVersionModel(id=_id("wver"), output_id=o.id, n=o.head_version + 1, content=content,
                                        change=P.describe_change(prev.content if prev else None, content), cause=cause, by=by,
                                        by_kind=by_kind, sources=sources or [], thread_id=thread_id)
        self.s.add(v)
        o.head_version = v.n
        o.updated_at = datetime.now()
        if event:
            self._event(o.notebook_id, "output", f"{o.title} · v{v.n}", detail=", ".join(x for x in (v.change, cause) if x),
                        output_id=o.id, phase_id=o.phase_id, by=by)
        return v

    # -- the projection -----------------------------------------------------------------------------------------------
    async def sync(self, nb: NotebookModel) -> dict[str, Any]:
        """Bring the outputs in step with the cells. Returns the notebook read model it worked from."""
        full = await self.nb.full(nb)
        phase = await self.current_phase(nb)
        running = bool(nb.active_run_id)
        outs = {o.key: o for o in await self._outputs(nb.id)}
        by_cell_name: dict[str, str] = {}  # cell name -> output key
        wanted: list[tuple[str, str, str, dict[str, Any] | None, str, list[dict[str, Any]], int]] = []
        http = [c for c in full["cells"] if c["kind"] == "http" and not c.get("removed")]
        for c in full["cells"]:
            if c["kind"] in P.SKIPPED_KINDS or c.get("removed"):
                continue
            if c["kind"] == "http":
                by_cell_name[c["name"]] = P.CASES_KEY
                continue
            by_cell_name[c["name"]] = f"cell:{c['id']}"
            typ, content = P.cell_content(c)
            wanted.append((f"cell:{c['id']}", typ, P.title_of(c), content, P.output_status(c, running), [c], c["position"]))
        if http:
            statuses = [P.output_status(c, running) for c in http]
            st = "failed" if "failed" in statuses else "building" if all(s == "building" for s in statuses) else "ready"
            content = P.cases_content(http) if any(c.get("latest") for c in http) else None
            wanted.append((P.CASES_KEY, "cases", "Test cases", content, st, http, http[0]["position"]))

        run_n = lambda cells: max((c["latest"]["run_n"] or 0 for c in cells if c.get("latest")), default=0)  # noqa: E731
        seen_keys = set()
        for key, typ, title, content, status, cells, position in sorted(wanted, key=lambda w: w[6]):
            seen_keys.add(key)
            o = outs.get(key)
            if o is None:
                o = WorkspaceOutputModel(id=_id("wout"), notebook_id=nb.id, phase_id=phase.id, key=key, type=typ, title=title,
                                         position=position, status=status, source_cells=[c["id"] for c in cells])
                self.s.add(o)
                await self.s.flush()
                outs[key] = o
            o.title, o.type, o.position, o.status, o.removed = title, typ, position, status, False
            o.source_cells = [c["id"] for c in cells]
            if content is None:
                continue
            d = P.digest(content)
            if d != o.projected_digest:
                names = set().union(*[refs.cell_names_in(c.get("spec") or {}) for c in cells]) if cells else set()
                sources = []
                for name in sorted(names):
                    src = outs.get(by_cell_name.get(name, ""))
                    if src is not None and src.id != o.id:
                        sources.append({"output_id": src.id, "version": src.head_version})
                await self._write_version(o, content, cause=f"run {run_n(cells)}" if run_n(cells) else None, by=None,
                                          by_kind="run", sources=sources)
                o.projected_digest = d
        for key, o in outs.items():  # a deleted cell's output is hidden, never deleted: its history stays
            if o.source_cells and key not in seen_keys:
                o.removed = True
        await self._sync_threads(nb, full, outs)
        await self.s.commit()
        return full

    async def _sync_threads(self, nb: NotebookModel, full: dict[str, Any], outs: dict[str, WorkspaceOutputModel]) -> None:
        """A change waiting for approval is a question on its output; it closes itself when the cell is no longer pending.
        A note that was handed to the agent is 'applied' once the run it started has ended."""
        threads = list((await self.s.execute(select(WorkspaceThreadModel).where(
            WorkspaceThreadModel.notebook_id == nb.id, WorkspaceThreadModel.state.in_(("open", "applying"))))).scalars().all())
        pending_q = {(t.action or {}).get("cell_id"): t for t in threads if t.kind == "question" and (t.action or {}).get("type") == "apply_cell"}
        for c in full["cells"]:
            latest = c.get("latest") or {}
            o = outs.get(f"cell:{c['id']}")
            if o is None:
                continue
            if latest.get("status") == "needs_approval" and c["id"] not in pending_q:
                n = (latest.get("output") or {}).get("row_count")
                rows = f"{n} row{'s' if n != 1 else ''}" if isinstance(n, int) else "these rows"
                self.s.add(WorkspaceThreadModel(id=_id("wth"), notebook_id=nb.id, output_id=o.id, kind="question",
                                                body=f"{P.title_of(c)}: change {rows}?", options=["Apply", "Discard"],
                                                action={"type": "apply_cell", "cell_id": c["id"]}, assignee=nb.created_by, by="agent"))
                self._event(nb.id, "question", f"Asked: apply {P.title_of(c)}?", output_id=o.id, phase_id=o.phase_id)
            t = pending_q.get(c["id"])
            if t is not None and latest.get("status") != "needs_approval":
                t.state, t.closed_at = "answered", datetime.now()
                t.answer = t.answer or {"applied": "Apply", "discarded": "Discard"}.get(latest.get("status"), "no longer pending")
        if not nb.active_run_id:
            for t in threads:
                if t.kind == "note" and t.state == "applying":
                    t.state, t.closed_at = "applied", datetime.now()
                    if t.output_id and (o := await self.s.get(WorkspaceOutputModel, t.output_id)) is not None:
                        t.applied_version = o.head_version

    # -- read model ---------------------------------------------------------------------------------------------------
    async def view(self, nb: NotebookModel, viewer: str | None) -> dict[str, Any]:
        full = await self.sync(nb)
        nb = await self.nb.require_notebook(nb.id)
        outputs = [o for o in await self._outputs(nb.id) if not o.removed]
        ids = [o.id for o in outputs]
        heads: dict[str, WorkspaceOutputVersionModel] = {}
        if ids:
            for v in (await self.s.execute(select(WorkspaceOutputVersionModel).where(WorkspaceOutputVersionModel.output_id.in_(ids)))).scalars().all():
                if v.n == next(o.head_version for o in outputs if o.id == v.output_id):
                    heads[v.output_id] = v
        seen: dict[str, int] = {}
        if viewer and ids:
            for r in (await self.s.execute(select(WorkspaceOutputViewModel).where(
                    WorkspaceOutputViewModel.output_id.in_(ids), WorkspaceOutputViewModel.user_id == viewer))).scalars().all():
                seen[r.output_id] = r.seen_version
        threads = list((await self.s.execute(select(WorkspaceThreadModel).where(
            WorkspaceThreadModel.notebook_id == nb.id).order_by(WorkspaceThreadModel.created_at.desc()).limit(200))).scalars().all())
        open_q: dict[str | None, int] = {}
        for t in threads:
            if t.kind == "question" and t.state == "open":
                open_q[t.output_id] = open_q.get(t.output_id, 0) + 1
        by_id = {o.id: o for o in outputs}
        cell_stale = {c["id"]: bool(c.get("stale")) for c in full["cells"]}
        out_list = []
        for o in outputs:
            head = heads.get(o.id)
            sources = []
            for sref in (head.sources if head else []):
                src = by_id.get(sref.get("output_id"))
                if src is not None:
                    sources.append({"output_id": src.id, "title": src.title, "version": sref.get("version"),
                                    "head_version": src.head_version, "stale": src.head_version > (sref.get("version") or 0)})
            stale = any(x["stale"] for x in sources) or any(cell_stale.get(cid) for cid in o.source_cells)
            out_list.append({
                "id": o.id, "key": o.key, "type": o.type, "title": o.title, "position": o.position, "phase_id": o.phase_id,
                "status": "waiting" if open_q.get(o.id) else o.status, "head_version": o.head_version,
                "content": head.content if head else None, "change": head.change if head else None,
                "updated_at": o.updated_at, "source_cells": o.source_cells, "sources": sources, "stale": stale,
                "changed": bool(viewer) and o.head_version > seen.get(o.id, 0), "seen_version": seen.get(o.id, 0),
                "open_questions": open_q.get(o.id, 0),
            })
        events = list((await self.s.execute(select(WorkspaceEventModel).where(
            WorkspaceEventModel.notebook_id == nb.id).order_by(WorkspaceEventModel.at.desc()).limit(EVENTS_SHOWN))).scalars().all())
        return {
            "notebook": notebook_base(nb),
            "bot": bot_brief(await self.s.get(BotModel, nb.bot_id) if nb.bot_id else None),  # who does this work, or None
            "phases": [{"id": p.id, "n": p.n, "request": p.request, "bench": p.bench, "bot_id": p.bot_id, "title": p.title,
                        "created_by": p.created_by, "created_at": p.created_at, "outputs": sum(1 for o in outputs if o.phase_id == p.id)} for p in await self._phases(nb.id)],
            "outputs": out_list,
            "threads": [self.thread_out(t) for t in threads],
            "events": [{"id": e.id, "kind": e.kind, "text": e.text, "detail": e.detail, "output_id": e.output_id, "phase_id": e.phase_id,
                        "by": e.by, "at": e.at} for e in events],
            "runs": full["runs"][:5],
            "cell_count": len(full["cells"]),
        }

    @staticmethod
    def thread_out(t: WorkspaceThreadModel) -> dict[str, Any]:
        return {"id": t.id, "notebook_id": t.notebook_id, "output_id": t.output_id, "item_key": t.item_key, "kind": t.kind,
                "body": t.body, "options": list(t.options or []), "assignee": t.assignee, "state": t.state, "answer": t.answer,
                "answered_by": t.answered_by, "applied_version": t.applied_version, "by": t.by, "created_at": t.created_at,
                "closed_at": t.closed_at, "action": (t.action or {}).get("type")}

    # -- outputs a caller writes itself (an agent's own summary, a person's edit) -------------------------------------
    async def create_output(self, nb: NotebookModel, *, type: str, title: str, content: dict[str, Any], key: str | None,
                            by: str | None, by_kind: str) -> WorkspaceOutputModel:
        key = key or f"own:{uuid.uuid4().hex[:10]}"
        if (await self.s.execute(select(WorkspaceOutputModel).where(
                WorkspaceOutputModel.notebook_id == nb.id, WorkspaceOutputModel.key == key))).scalars().first() is not None:
            raise notebook_error(409, "output_exists", f"this work already has an output with the key '{key}'")
        phase = await self.current_phase(nb)
        last = max((o.position for o in await self._outputs(nb.id)), default=0)
        o = WorkspaceOutputModel(id=_id("wout"), notebook_id=nb.id, phase_id=phase.id, key=key, type=type, title=title,
                                 position=last + 1, status="ready", source_cells=[])
        self.s.add(o)
        await self.s.flush()
        await self._write_version(o, content, cause=None, by=by, by_kind=by_kind)
        await self.s.commit()
        return o

    async def put_content(self, o: WorkspaceOutputModel, content: dict[str, Any], *, cause: str | None, by: str | None,
                          by_kind: str) -> WorkspaceOutputVersionModel:
        head = await self._version(o.id, o.head_version) if o.head_version else None
        if head is not None and P.digest(head.content) == P.digest(content):
            return head
        v = await self._write_version(o, content, cause=cause, by=by, by_kind=by_kind)
        await self.s.commit()
        return v

    async def versions(self, o: WorkspaceOutputModel) -> list[dict[str, Any]]:
        rows = (await self.s.execute(select(WorkspaceOutputVersionModel).where(
            WorkspaceOutputVersionModel.output_id == o.id).order_by(WorkspaceOutputVersionModel.n.desc()))).scalars().all()
        return [{"n": v.n, "change": v.change, "cause": v.cause, "by": v.by, "by_kind": v.by_kind, "created_at": v.created_at,
                 "thread_id": v.thread_id, "head": v.n == o.head_version} for v in rows]

    async def version(self, o: WorkspaceOutputModel, n: int) -> dict[str, Any]:
        v = await self._version(o.id, n)
        if v is None:
            raise notebook_error(404, "version_not_found", f"this output has no version {n}")
        return {"n": v.n, "content": v.content, "change": v.change, "cause": v.cause, "by": v.by, "by_kind": v.by_kind,
                "created_at": v.created_at, "sources": v.sources}

    async def revert(self, o: WorkspaceOutputModel, to: int, by: str | None) -> WorkspaceOutputVersionModel:
        """Undo is a new version with an old version's content, so nothing is ever lost. It changes what is shown,
        not what was written to a database: an applied change stays applied."""
        target = await self._version(o.id, to)
        if target is None:
            raise notebook_error(404, "version_not_found", f"this output has no version {to}")
        if to == o.head_version:
            raise notebook_error(409, "already_head", f"version {to} is already the current one")
        v = await self._write_version(o, target.content, cause=f"undo to v{to}", by=by, by_kind="user", event=False)
        self._event(o.notebook_id, "undo", f"{o.title} · back to v{to}", output_id=o.id, phase_id=o.phase_id, by=by)
        await self.s.commit()
        return v

    async def mark_seen(self, o: WorkspaceOutputModel, user: str) -> int:
        row = await self.s.get(WorkspaceOutputViewModel, (o.id, user))
        if row is None:
            self.s.add(WorkspaceOutputViewModel(output_id=o.id, user_id=user, seen_version=o.head_version))
        else:
            row.seen_version, row.seen_at = o.head_version, datetime.now()
        await self.s.commit()
        return o.head_version

    # -- questions and notes ------------------------------------------------------------------------------------------
    async def add_thread(self, nb: NotebookModel, *, kind: str, body: str, output_id: str | None, item_key: str | None,
                         options: list[str], assignee: str | None, by: str | None) -> WorkspaceThreadModel:
        o = None
        if output_id:
            o = await self.require_output(output_id)
            if o.notebook_id != nb.id:
                raise notebook_error(422, "invalid", "that output belongs to another piece of work")
        t = WorkspaceThreadModel(id=_id("wth"), notebook_id=nb.id, output_id=output_id, item_key=item_key, kind=kind, body=body.strip(),
                                 options=options, assignee=assignee or (nb.created_by if kind == "question" else None), by=by)
        self.s.add(t)
        where = f" on {o.title}" if o else ""
        self._event(nb.id, kind, ("Asked" if kind == "question" else "Note") + where, detail=t.body, output_id=output_id,
                    phase_id=o.phase_id if o else None, by=by)
        await self.s.commit()
        return t

    async def answer(self, t: WorkspaceThreadModel, answer: str, by: str | None) -> WorkspaceThreadModel:
        if t.kind != "question":
            raise notebook_error(422, "invalid", "only a question can be answered")
        if t.state != "open":
            raise notebook_error(409, "not_open", "this question was already answered")
        action = t.action or {}
        if action.get("type") == "apply_cell":
            from ...schemas.notebook import ApplyRequest
            from ..notebook import runner

            choice = answer.strip().lower()
            if choice not in ("apply", "discard"):
                raise notebook_error(422, "invalid", "answer 'Apply' or 'Discard'")
            cell = await self.nb.require_cell(action["cell_id"])
            if choice == "apply":
                if not by:
                    raise notebook_error(422, "invalid", "applying a change needs the name of the person who approves it")
                await runner.apply(self.s, cell, ApplyRequest(approved_by=by))
            else:
                await runner.discard(self.s, cell, by)
            t = await self.require_thread(t.id)
        t.state, t.answer, t.answered_by, t.closed_at = "answered", answer.strip(), by, datetime.now()
        self._event(t.notebook_id, "answer", f"{by or 'Someone'} answered: {answer.strip()[:80]}", detail=t.body, output_id=t.output_id, by=by)
        await self.s.commit()
        return t

    async def reassign(self, t: WorkspaceThreadModel, assignee: str, by: str | None) -> WorkspaceThreadModel:
        t.assignee = assignee
        self._event(t.notebook_id, "question", f"Question handed to {assignee}", detail=t.body, output_id=t.output_id, by=by)
        await self.s.commit()
        return t

    async def inbox(self, project_id: str, assignee: str | None) -> list[dict[str, Any]]:
        """Every open question in a project, newest first; with ``assignee`` only that person's."""
        stmt = (select(WorkspaceThreadModel, NotebookModel.title).join(NotebookModel, NotebookModel.id == WorkspaceThreadModel.notebook_id)
                .where(NotebookModel.project_id == project_id, WorkspaceThreadModel.kind == "question", WorkspaceThreadModel.state == "open"))
        if assignee:
            stmt = stmt.where(WorkspaceThreadModel.assignee == assignee)
        rows = (await self.s.execute(stmt.order_by(WorkspaceThreadModel.created_at.desc()).limit(200))).all()
        return [{**self.thread_out(t), "notebook_title": title} for t, title in rows]
