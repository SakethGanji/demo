/** Words, tones and small formatters shared by the roster, the bot page and the skill page. */
import type { BotRow, Routine, SkillState, WorkRef } from './types'

export const BOT_TABS = ['work', 'knows', 'skills', 'routines', 'access', 'settings'] as const
export type BotTab = (typeof BOT_TABS)[number]
export const botTabOf = (v: unknown): BotTab => ((BOT_TABS as readonly unknown[]).includes(v) ? (v as BotTab) : 'work')

/** The bot's state as a word and as an nb-dot colour. A paused or retired bot says so whatever its works are doing. */
export function botState(b: Pick<BotRow, 'state' | 'status'>): { s: string | undefined; text: string } {
  if (b.state === 'paused') return { s: undefined, text: 'Paused' }
  if (b.state === 'retired') return { s: undefined, text: 'Retired' }
  switch (b.status) {
    case 'working': return { s: 'running', text: 'Working' }
    case 'needs_you': return { s: 'needs_you', text: 'Needs you' }
    case 'failed': return { s: 'failed', text: 'Failed' }
    default: return { s: undefined, text: 'Idle' }
  }
}

export const WORK_GROUPS: [string, WorkRef['status']][] = [['Needs you', 'needs_you'], ['Running', 'running'], ['Failed', 'failed'], ['Done', 'done'], ['Not started', 'idle']]

type Tone = 'ok' | 'wait' | 'bad' | 'neutral'
export const SKILL_TONE: Record<SkillState, Tone> = { draft: 'wait', active: 'ok', stale: 'wait', archived: 'neutral' }
export const ENTRY_TONE: Record<string, Tone> = { proposed: 'wait', current: 'ok', changed: 'wait', out_of_date: 'bad', forgotten: 'neutral' }
export const RUN_TONE: Record<string, Tone> = { ok: 'ok', failed: 'bad', quiet: 'neutral', skipped: 'neutral', running: 'wait' }
export const OUTCOME_TONE: Record<string, Tone> = { finished: 'ok', failed: 'bad', corrected: 'wait' }
export const RUN_TEXT: Record<string, string> = { ok: 'ok', failed: 'failed', quiet: 'nothing to report', skipped: 'skipped', running: 'running' }
export const SUBJECT_TEXT: Record<string, string> = { site: 'Site', data: 'Data', code: 'Code', docs: 'Documentation', decision: 'Decision', other: 'Other' }
export const TARGET_TEXT: Record<Routine['target_kind'], string> = { workflow: 'a workflow', check: 'a check', notebook: 'a notebook', work_request: 'a new work' }
export const APPROVAL_TEXT: Record<string, string> = { never: 'Never ask', ask: 'Ask before changes', always_ask: 'Always ask' }

/** "3 Dec", with the year when it is not this one. */
export function fmtDay(iso: string | null | undefined): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const sameYear = d.getFullYear() === new Date().getFullYear()
  return d.toLocaleDateString('en-GB', sameYear ? { day: 'numeric', month: 'short' } : { day: 'numeric', month: 'short', year: 'numeric' })
}

/** A known hue key, else the AI hue: the tile colour comes from the `--hue-*` tokens. */
const HUES = ['ai', 'data', 'flow', 'backend', 'apps', 'release', 'runs', 'secrets', 'home']
export const hueVar = (avatar: string | null | undefined) => `var(--hue-${avatar && HUES.includes(avatar) ? avatar : 'ai'})`

export const SKILL_TEMPLATE = `## When to use\n\n\n## Steps\n\n1. \n\n## Pitfalls\n\n- \n\n## How to verify\n\n`

export const usesLine = (s: { uses: number; finished: number }) => (s.uses === 0 ? 'not used yet' : `${s.uses} ${s.uses === 1 ? 'use' : 'uses'} · ${s.finished} finished`)

/** `?bot=` preselects who does it on the New work screen. The work route declares no search of its own, so the typed Link needs the cast. */
export const workSearch = (botId: string) => ({ bot: botId }) as never
