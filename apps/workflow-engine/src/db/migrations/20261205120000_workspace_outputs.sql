-- 20261205120000_workspace_outputs
-- The workspace layer on top of notebooks: a notebook's work is shown as typed outputs (one tab each) that are
-- updated in place and keep every version; phases (one per request); questions and notes attached to an output;
-- per-person "seen" marks; and an activity trail. Additive: new tables only, nothing existing is read differently.

-- migrate:up
SET search_path TO "workflow-app";

CREATE TABLE IF NOT EXISTS workspace_phases (
    id TEXT PRIMARY KEY,
    notebook_id TEXT NOT NULL REFERENCES notebooks(id) ON DELETE CASCADE,
    n INT NOT NULL,
    request TEXT NOT NULL,
    bench TEXT,
    created_by TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    UNIQUE (notebook_id, n)
);

CREATE TABLE IF NOT EXISTS workspace_outputs (
    id TEXT PRIMARY KEY,
    notebook_id TEXT NOT NULL REFERENCES notebooks(id) ON DELETE CASCADE,
    phase_id TEXT REFERENCES workspace_phases(id) ON DELETE SET NULL,
    key TEXT NOT NULL,
    type TEXT NOT NULL,
    title TEXT NOT NULL,
    position INT NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'building',
    head_version INT NOT NULL DEFAULT 0,
    projected_digest TEXT,
    source_cells JSONB NOT NULL DEFAULT '[]',
    removed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    updated_at TIMESTAMP NOT NULL DEFAULT now(),
    UNIQUE (notebook_id, key)
);
CREATE INDEX IF NOT EXISTS ix_workspace_outputs_notebook ON workspace_outputs (notebook_id);

CREATE TABLE IF NOT EXISTS workspace_output_versions (
    id TEXT PRIMARY KEY,
    output_id TEXT NOT NULL REFERENCES workspace_outputs(id) ON DELETE CASCADE,
    n INT NOT NULL,
    content JSONB NOT NULL,
    change TEXT,
    cause TEXT,
    by TEXT,
    by_kind TEXT NOT NULL DEFAULT 'run',
    sources JSONB NOT NULL DEFAULT '[]',
    thread_id TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    UNIQUE (output_id, n)
);

CREATE TABLE IF NOT EXISTS workspace_threads (
    id TEXT PRIMARY KEY,
    notebook_id TEXT NOT NULL REFERENCES notebooks(id) ON DELETE CASCADE,
    output_id TEXT REFERENCES workspace_outputs(id) ON DELETE CASCADE,
    item_key TEXT,
    kind TEXT NOT NULL,
    body TEXT NOT NULL,
    options JSONB NOT NULL DEFAULT '[]',
    action JSONB,
    assignee TEXT,
    state TEXT NOT NULL DEFAULT 'open',
    answer TEXT,
    answered_by TEXT,
    applied_version INT,
    by TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    closed_at TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_workspace_threads_notebook ON workspace_threads (notebook_id, state);

CREATE TABLE IF NOT EXISTS workspace_output_views (
    output_id TEXT NOT NULL REFERENCES workspace_outputs(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL,
    seen_version INT NOT NULL DEFAULT 0,
    seen_at TIMESTAMP NOT NULL DEFAULT now(),
    PRIMARY KEY (output_id, user_id)
);

CREATE TABLE IF NOT EXISTS workspace_events (
    id TEXT PRIMARY KEY,
    notebook_id TEXT NOT NULL REFERENCES notebooks(id) ON DELETE CASCADE,
    phase_id TEXT,
    output_id TEXT,
    kind TEXT NOT NULL,
    text TEXT NOT NULL,
    detail TEXT,
    by TEXT,
    at TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_workspace_events_notebook ON workspace_events (notebook_id, at DESC);

-- migrate:down
SET search_path TO "workflow-app";

DROP TABLE IF EXISTS workspace_events;
DROP TABLE IF EXISTS workspace_output_views;
DROP TABLE IF EXISTS workspace_threads;
DROP TABLE IF EXISTS workspace_output_versions;
DROP TABLE IF EXISTS workspace_outputs;
DROP TABLE IF EXISTS workspace_phases;
