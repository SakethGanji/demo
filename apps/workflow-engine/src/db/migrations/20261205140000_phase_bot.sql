-- 20261205140000_phase_bot
-- A work can be a chain of roles: each phase names who does it (bots.id) and a short title for the step.
-- Both are nullable, so every existing phase is unchanged.

-- migrate:up
ALTER TABLE "workflow-app".workspace_phases ADD COLUMN IF NOT EXISTS bot_id text;
ALTER TABLE "workflow-app".workspace_phases ADD COLUMN IF NOT EXISTS title text;

-- migrate:down
ALTER TABLE "workflow-app".workspace_phases DROP COLUMN IF EXISTS title;
ALTER TABLE "workflow-app".workspace_phases DROP COLUMN IF EXISTS bot_id;
