-- 20261205130000_bots
-- Bots that learn (PLAN-BOTS.md section 6): a bot is who does a work and where what it learned is kept.
--   bots, bot_access                       the roster and what each bot may use
--   memory_entries (+ _versions)           what the project knows: one fact per row, with where it came from; every
--                                          edit and state change is a version, so it can be undone
--   skills (+ skill_versions)              procedures a bot follows
--   knowledge_uses                         which entry or skill a work used, and how it went (the evidence)
--   learn_proposals                        what a work learned, waiting for a person or already decided
--   routines (+ routine_runs)              schedules owned by a bot
-- notebooks gains a nullable bot_id. Additive: `project_knowledge` (the builders' store) is left exactly as it is.

-- migrate:up
SET search_path TO "workflow-app";

CREATE TABLE IF NOT EXISTS bots (
    id TEXT PRIMARY KEY,                                  -- 'bot_' + 16 hex
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    slug TEXT NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT '',
    avatar TEXT,
    instructions TEXT NOT NULL DEFAULT '',                -- what a person wrote
    core_notes TEXT NOT NULL DEFAULT '',                  -- small, always loaded
    template_slug TEXT,
    model TEXT,
    budget JSONB,
    state TEXT NOT NULL DEFAULT 'active' CHECK (state IN ('active','paused','retired')),
    created_by TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    updated_at TIMESTAMP NOT NULL DEFAULT now(),
    UNIQUE (project_id, slug)
);

CREATE TABLE IF NOT EXISTS bot_access (
    bot_id TEXT NOT NULL REFERENCES bots(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('connection','secret','login')),
    ref_id TEXT NOT NULL,
    label TEXT NOT NULL DEFAULT '',
    approval TEXT NOT NULL DEFAULT 'ask' CHECK (approval IN ('never','ask','always_ask')),
    position INT NOT NULL DEFAULT 0,
    PRIMARY KEY (bot_id, kind, ref_id)
);

ALTER TABLE notebooks ADD COLUMN IF NOT EXISTS bot_id TEXT REFERENCES bots(id) ON DELETE SET NULL;
CREATE INDEX IF NOT EXISTS ix_notebooks_bot ON notebooks (bot_id) WHERE bot_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS memory_entries (
    id TEXT PRIMARY KEY,                                  -- 'mem_' + 16 hex
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    subject TEXT NOT NULL CHECK (subject IN ('site','data','code','docs','decision','other')),
    kind TEXT NOT NULL DEFAULT 'fact',                    -- fact | rule | page | metric | login_hint | decision
    title TEXT NOT NULL,
    text TEXT NOT NULL DEFAULT '',
    origin TEXT NOT NULL DEFAULT 'person' CHECK (origin IN ('person','project_system','outside','bot')),
    state TEXT NOT NULL DEFAULT 'current' CHECK (state IN ('proposed','current','changed','out_of_date','forgotten')),
    bot_id TEXT REFERENCES bots(id) ON DELETE SET NULL,
    from_work_id TEXT REFERENCES notebooks(id) ON DELETE SET NULL,
    from_output_id TEXT,
    from_thread_id TEXT,
    fingerprint TEXT,                                     -- hash of what it was learned from
    checked_at TIMESTAMP,
    confirmed_by TEXT,
    version INT NOT NULL DEFAULT 1,
    created_by TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    updated_at TIMESTAMP NOT NULL DEFAULT now(),
    -- Paths and file names ("/cart", "refunds/approve.py") are single tokens to the english parser, so the title and
    -- text are indexed twice: as written, and with their punctuation turned into spaces ("cart" then finds "/cart").
    tsv TSVECTOR GENERATED ALWAYS AS (
        setweight(to_tsvector('english', title || ' ' || translate(title, '/._:-', '     ')), 'A') ||
        setweight(to_tsvector('english', text || ' ' || translate(text, '/._:-', '     ')), 'B')) STORED
);
CREATE INDEX IF NOT EXISTS ix_memory_entries_tsv ON memory_entries USING GIN (tsv);
CREATE INDEX IF NOT EXISTS ix_memory_entries_project ON memory_entries (project_id, state);

CREATE TABLE IF NOT EXISTS memory_entry_versions (
    id TEXT PRIMARY KEY,                                  -- 'memv_' + 16 hex
    entry_id TEXT NOT NULL REFERENCES memory_entries(id) ON DELETE CASCADE,
    n INT NOT NULL,
    title TEXT NOT NULL,
    text TEXT NOT NULL,
    state TEXT NOT NULL,
    by TEXT,
    by_kind TEXT NOT NULL DEFAULT 'person',
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    UNIQUE (entry_id, n)
);

CREATE TABLE IF NOT EXISTS skills (
    id TEXT PRIMARY KEY,                                  -- 'skl_' + 16 hex
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    bot_id TEXT NOT NULL REFERENCES bots(id) ON DELETE CASCADE,
    slug TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',                        -- When to use / Steps / Pitfalls / How to verify
    notebook_id TEXT REFERENCES notebooks(id) ON DELETE SET NULL,
    kept_as JSONB,
    state TEXT NOT NULL DEFAULT 'draft' CHECK (state IN ('draft','active','stale','archived')),
    locked BOOLEAN NOT NULL DEFAULT FALSE,
    pinned BOOLEAN NOT NULL DEFAULT FALSE,
    created_by_kind TEXT NOT NULL DEFAULT 'person' CHECK (created_by_kind IN ('person','bot')),
    head_version INT NOT NULL DEFAULT 1,
    created_by TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    updated_at TIMESTAMP NOT NULL DEFAULT now(),
    UNIQUE (project_id, slug)
);
CREATE INDEX IF NOT EXISTS ix_skills_bot ON skills (bot_id);

CREATE TABLE IF NOT EXISTS skill_versions (
    id TEXT PRIMARY KEY,                                  -- 'sklv_' + 16 hex
    skill_id TEXT NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    n INT NOT NULL,
    body TEXT NOT NULL,
    change TEXT,
    by TEXT,
    by_kind TEXT NOT NULL DEFAULT 'person',
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    UNIQUE (skill_id, n)
);

CREATE TABLE IF NOT EXISTS knowledge_uses (
    id TEXT PRIMARY KEY,                                  -- 'use_' + 16 hex
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    bot_id TEXT REFERENCES bots(id) ON DELETE SET NULL,
    work_id TEXT REFERENCES notebooks(id) ON DELETE SET NULL,   -- the count outlives the work
    phase_id TEXT,
    ref_kind TEXT NOT NULL CHECK (ref_kind IN ('entry','skill')),
    ref_id TEXT NOT NULL,
    ref_version INT NOT NULL DEFAULT 1,
    how TEXT NOT NULL CHECK (how IN ('loaded','searched','followed')),
    outcome TEXT CHECK (outcome IN ('finished','failed','corrected')),
    created_at TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_knowledge_uses_ref ON knowledge_uses (ref_kind, ref_id);
CREATE INDEX IF NOT EXISTS ix_knowledge_uses_work ON knowledge_uses (work_id);

CREATE TABLE IF NOT EXISTS learn_proposals (
    id TEXT PRIMARY KEY,                                  -- 'lrn_' + 16 hex
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    bot_id TEXT REFERENCES bots(id) ON DELETE SET NULL,
    work_id TEXT NOT NULL REFERENCES notebooks(id) ON DELETE CASCADE,
    phase_id TEXT,
    target TEXT NOT NULL DEFAULT 'knowledge' CHECK (target IN ('knowledge','skill','core_notes')),
    title TEXT NOT NULL,
    text TEXT NOT NULL DEFAULT '',
    subject TEXT,
    entry_kind TEXT,                                      -- the kind of the entry it becomes (target 'knowledge')
    source JSONB,                                         -- {kind: thread | output | step, id, label}
    source_key TEXT,                                      -- '<output id>:<item key>': one proposal per item of an output
    origin TEXT NOT NULL DEFAULT 'bot' CHECK (origin IN ('person','project_system','outside','bot')),
    state TEXT NOT NULL DEFAULT 'proposed' CHECK (state IN ('proposed','kept','discarded','undone')),
    applied_ref JSONB,                                    -- {kind: entry | skill, id}
    decided_by TEXT,
    decided_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_learn_proposals_work ON learn_proposals (work_id, created_at DESC);

CREATE TABLE IF NOT EXISTS routines (
    id TEXT PRIMARY KEY,                                  -- 'rtn_' + 16 hex
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    bot_id TEXT REFERENCES bots(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    target_kind TEXT NOT NULL DEFAULT 'work_request' CHECK (target_kind IN ('workflow','check','notebook','work_request')),
    target_ref TEXT,
    request TEXT,
    cron TEXT,
    every_seconds INT,
    deliver JSONB NOT NULL DEFAULT '{"to": "inbox"}',
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    next_run_at TIMESTAMP,
    last_run_at TIMESTAMP,
    last_status TEXT,
    last_summary TEXT,
    created_by TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    updated_at TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_routines_project ON routines (project_id);
CREATE INDEX IF NOT EXISTS ix_routines_due ON routines (next_run_at) WHERE enabled;

CREATE TABLE IF NOT EXISTS routine_runs (
    id TEXT PRIMARY KEY,                                  -- 'rrun_' + 16 hex
    routine_id TEXT NOT NULL REFERENCES routines(id) ON DELETE CASCADE,
    started_at TIMESTAMP NOT NULL DEFAULT now(),
    finished_at TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'running' CHECK (status IN ('ok','failed','quiet','skipped','running')),
    summary TEXT,
    work_id TEXT,
    notebook_run_id TEXT,                                 -- the notebook run it started, while that is being watched
    triggered_by TEXT
);
CREATE INDEX IF NOT EXISTS ix_routine_runs_routine ON routine_runs (routine_id, started_at DESC);

-- migrate:down
SET search_path TO "workflow-app";

DROP TABLE IF EXISTS routine_runs;
DROP TABLE IF EXISTS routines;
DROP TABLE IF EXISTS learn_proposals;
DROP TABLE IF EXISTS knowledge_uses;
DROP TABLE IF EXISTS skill_versions;
DROP TABLE IF EXISTS skills;
DROP TABLE IF EXISTS memory_entry_versions;
DROP TABLE IF EXISTS memory_entries;
DROP INDEX IF EXISTS ix_notebooks_bot;
ALTER TABLE notebooks DROP COLUMN IF EXISTS bot_id;
DROP TABLE IF EXISTS bot_access;
DROP TABLE IF EXISTS bots;
