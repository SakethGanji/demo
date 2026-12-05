/**
 * Bots, what the project knows, skills and routines (PLAN-BOTS.md). This file is the contract between the studio and
 * the engine (routes/bots.py): the engine returns exactly these shapes.
 */

/** One thing a bot can be asked to do. The platform team defines the list; a project cannot add to it. */
export interface UseCase {
  key: string; title: string; description: string
  needs: 'connection' | 'site' | 'repository' | null
  /** it can propose a change to a real system (a person still applies it) */
  writes: boolean
  produces: string[]
  available: boolean; unavailable_reason: string | null
}

/** A use case done by several roles in turn: each step reads the output of the one before. */
export interface Chain {
  key: string; title: string; description: string
  steps: { bot: { id: string | null; name: string; avatar: string | null }; title: string; produces: string[] }[]
  available: boolean; unavailable_reason: string | null
}

export interface Bot {
  use_cases: UseCase[]
  id: string; project_id: string; slug: string; name: string; role: string
  /** a hue key: 'ai' | 'data' | 'flow' | 'backend' | 'apps' | 'release' | 'runs' | 'secrets' | 'home' */
  avatar: string | null
  instructions: string; core_notes: string; template_slug: string | null; model: string | null
  state: 'active' | 'paused' | 'retired'
  created_by: string | null; created_at: string; updated_at: string
}

export interface WorkRef { id: string; title: string; status: 'idle' | 'running' | 'needs_you' | 'failed' | 'done'; updated_at: string | null; open_questions: number; outputs: number; progress: string | null }

/** A bot on the roster: its derived status and what it is on. */
export interface BotRow extends Bot {
  status: 'idle' | 'working' | 'needs_you' | 'failed'
  /** the work it is on now, else the last one it touched */
  current: WorkRef | null
  open_questions: number
  counts: { works: number; skills: number; knows: number; routines: number }
}

export interface BotAccess { kind: 'connection' | 'secret' | 'login'; ref_id: string; label: string; approval: 'never' | 'ask' | 'always_ask' }
export interface BotDetail extends BotRow { access: BotAccess[] }

export type Subject = 'site' | 'data' | 'code' | 'docs' | 'decision' | 'other'
export type Origin = 'person' | 'project_system' | 'outside' | 'bot'
export type EntryState = 'proposed' | 'current' | 'changed' | 'out_of_date' | 'forgotten'

/** One thing the project knows, with where it came from. */
export interface Entry {
  id: string; project_id: string; subject: Subject
  /** fact | rule | page | metric | login_hint | decision */
  kind: string
  title: string; text: string; origin: Origin; state: EntryState
  bot_id: string | null; bot_name: string | null
  from_work_id: string | null; from_work_title: string | null; from_output_id: string | null; from_thread_id: string | null
  fingerprint: string | null; checked_at: string | null; confirmed_by: string | null
  version: number; uses: number; created_by: string | null; created_at: string; updated_at: string
}
export interface EntryVersion { n: number; title: string; text: string; state: EntryState; by: string | null; by_kind: 'person' | 'bot'; created_at: string; head: boolean }

export type SkillState = 'draft' | 'active' | 'stale' | 'archived'
export interface Skill {
  id: string; project_id: string; bot_id: string; bot_name: string; slug: string; name: string; description: string
  /** markdown with the sections: When to use, Steps, Pitfalls, How to verify */
  body: string
  /** a runnable version of the procedure, when it has one */
  notebook_id: string | null
  /** what it became once kept as something that runs without a model */
  kept_as: { kind: 'workflow' | 'check' | 'test_suite'; id: string; name: string } | null
  state: SkillState; locked: boolean; pinned: boolean; created_by_kind: 'person' | 'bot'; head_version: number
  uses: number; finished: number; failed: number; corrected: number; last_used_at: string | null
  created_at: string; updated_at: string
}
export interface SkillVersion { n: number; body: string; change: string | null; by: string | null; by_kind: 'person' | 'bot'; created_at: string; head: boolean }
export interface SkillUse { id: string; work_id: string | null; work_title: string | null; version: number; outcome: 'finished' | 'failed' | 'corrected' | null; created_at: string }

export interface Routine {
  id: string; project_id: string; bot_id: string | null; bot_name: string | null; name: string
  target_kind: 'workflow' | 'check' | 'notebook' | 'work_request'; target_ref: string | null; request: string | null
  cron: string | null; every_seconds: number | null
  /** the schedule in words, e.g. "Every Monday at 09:00" */
  schedule_text: string
  deliver: { to: 'inbox' | 'email' | 'webhook' | 'none'; address?: string }
  enabled: boolean
  /** true when the engine's scheduler really fires this routine; false when it is only stored */
  live: boolean
  next_run_at: string | null; last_run_at: string | null; last_status: 'ok' | 'failed' | 'quiet' | 'skipped' | null; last_summary: string | null
}
export interface RoutineRun { id: string; started_at: string; finished_at: string | null; status: 'ok' | 'failed' | 'quiet' | 'skipped' | 'running'; summary: string | null; work_id: string | null }

/** Something a work used that was already known. */
export interface Use { id: string; ref_kind: 'entry' | 'skill'; ref_id: string; title: string; how: 'loaded' | 'searched' | 'followed'; since: string | null; outcome: string | null }

/** Something learned in a work, waiting for a person or already decided. */
export interface Proposal {
  id: string; project_id: string; bot_id: string | null; work_id: string; phase_id: string | null
  target: 'knowledge' | 'skill' | 'core_notes'
  title: string; text: string; subject: Subject | null
  source: { kind: 'thread' | 'output' | 'step'; id: string; label: string } | null
  origin: Origin; state: 'proposed' | 'kept' | 'discarded' | 'undone'
  /** the entry or skill it produced once kept */
  applied_ref: { kind: 'entry' | 'skill'; id: string } | null
  decided_by: string | null; decided_at: string | null; created_at: string
}
/** GET /notebooks/{id}/learned */
export interface Learned { bot: Pick<Bot, 'id' | 'name' | 'role' | 'avatar'> | null; used: Use[]; proposals: Proposal[] }

export interface Hit {
  kind: 'entry' | 'output' | 'answer' | 'skill'
  id: string; title: string; snippet: string; rank: number
  work_id: string | null; work_title: string | null; output_id: string | null; bot_id: string | null; when: string | null
}
/** POST /projects/{p}/ask. `answer` is null when no AI is configured: the sources are still returned. */
export interface AskResult { status: 'answered' | 'partly' | 'unknown'; answer: string | null; ai: boolean; sources: Hit[]; suggest_bot_id: string | null }
