"""The workspace layer on top of notebooks (migration 20261205120000).

A notebook's cells, runs and results stay the execution substrate. These tables hold what a person sees: typed
outputs (one tab each) with every version, the phases a piece of work went through, questions and notes attached to
an output, who has seen which version, and an activity trail. Imported by ``routes/workspace.py`` at module load.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Column as SAColumn
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


class WorkspacePhaseModel(SQLModel, table=True):
    __tablename__ = "workspace_phases"

    id: str = Field(primary_key=True)  # wph_<hex>
    notebook_id: str = Field(foreign_key="notebooks.id", index=True)
    n: int
    request: str
    bench: str | None = Field(default=None)
    bot_id: str | None = Field(default=None)  # the role that does this step, when the work is a chain (migration 20261205140000)
    title: str | None = Field(default=None)  # a short name for the step
    created_by: str | None = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.now)


class WorkspaceOutputModel(SQLModel, table=True):
    __tablename__ = "workspace_outputs"

    id: str = Field(primary_key=True)  # wout_<hex>
    notebook_id: str = Field(foreign_key="notebooks.id", index=True)
    phase_id: str | None = Field(default=None, foreign_key="workspace_phases.id")
    key: str  # "cell:<cell id>", "cases", or a caller's own key
    type: str  # table | cases | gallery | text | change | data
    title: str
    position: int = Field(default=0)
    status: str = Field(default="building")  # building | ready | waiting | failed
    head_version: int = Field(default=0)
    projected_digest: str | None = Field(default=None)  # digest of the last content projected from cell results
    source_cells: list[str] = Field(default_factory=list, sa_column=SAColumn(JSONB, nullable=False, server_default="[]"))
    removed: bool = Field(default=False)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


class WorkspaceOutputVersionModel(SQLModel, table=True):
    __tablename__ = "workspace_output_versions"

    id: str = Field(primary_key=True)  # wver_<hex>
    output_id: str = Field(foreign_key="workspace_outputs.id", index=True)
    n: int
    content: dict[str, Any] = Field(default_factory=dict, sa_column=SAColumn(JSONB, nullable=False))
    change: str | None = Field(default=None)  # one line: what is different from the version before
    cause: str | None = Field(default=None)  # "run 3", "your note: …", "undo to v2"
    by: str | None = Field(default=None)
    by_kind: str = Field(default="run")  # run | agent | user
    sources: list[dict[str, Any]] = Field(default_factory=list, sa_column=SAColumn(JSONB, nullable=False, server_default="[]"))
    thread_id: str | None = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.now)


class WorkspaceThreadModel(SQLModel, table=True):
    __tablename__ = "workspace_threads"

    id: str = Field(primary_key=True)  # wth_<hex>
    notebook_id: str = Field(foreign_key="notebooks.id", index=True)
    output_id: str | None = Field(default=None, foreign_key="workspace_outputs.id")
    item_key: str | None = Field(default=None)
    kind: str  # question | note
    body: str
    options: list[str] = Field(default_factory=list, sa_column=SAColumn(JSONB, nullable=False, server_default="[]"))
    action: dict[str, Any] | None = Field(default=None, sa_column=SAColumn(JSONB, nullable=True))
    assignee: str | None = Field(default=None)
    state: str = Field(default="open")  # open | applying | answered | applied | undone
    answer: str | None = Field(default=None)
    answered_by: str | None = Field(default=None)
    applied_version: int | None = Field(default=None)
    by: str | None = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.now)
    closed_at: datetime | None = Field(default=None)


class WorkspaceOutputViewModel(SQLModel, table=True):
    __tablename__ = "workspace_output_views"

    output_id: str = Field(primary_key=True, foreign_key="workspace_outputs.id")
    user_id: str = Field(primary_key=True)
    seen_version: int = Field(default=0)
    seen_at: datetime = Field(default_factory=datetime.now)


class WorkspaceEventModel(SQLModel, table=True):
    __tablename__ = "workspace_events"

    id: str = Field(primary_key=True)  # wev_<hex>
    notebook_id: str = Field(foreign_key="notebooks.id", index=True)
    phase_id: str | None = Field(default=None)
    output_id: str | None = Field(default=None)
    kind: str  # phase | output | question | answer | note | undo
    text: str
    detail: str | None = Field(default=None)
    by: str | None = Field(default=None)
    at: datetime = Field(default_factory=datetime.now)
