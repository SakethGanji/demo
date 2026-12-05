/** Words, dates and the small text diff shared by the Knowledge page, the Ask panel and the Work screen's Learned tab. */
import type { EntryState, Origin, Subject } from './types'

export const SUBJECTS: { key: Subject; label: string }[] = [
  { key: 'site', label: 'Site' }, { key: 'data', label: 'Data' }, { key: 'code', label: 'Code' },
  { key: 'docs', label: 'Documentation' }, { key: 'decision', label: 'Decisions' }, { key: 'other', label: 'Other' },
]
export const SUBJECT_TEXT = Object.fromEntries(SUBJECTS.map((s) => [s.key, s.label])) as Record<Subject, string>

export const STATES: { key: EntryState; label: string; dot?: string }[] = [
  { key: 'proposed', label: 'Proposed', dot: 'needs_you' }, { key: 'changed', label: 'Changed', dot: 'needs_you' },
  { key: 'out_of_date', label: 'Out of date', dot: 'failed' }, { key: 'forgotten', label: 'Forgotten' },
]
export const STATE_TEXT: Record<EntryState, string> = { proposed: 'proposed', current: 'current', changed: 'changed', out_of_date: 'out of date', forgotten: 'forgotten' }
export const STATE_TONE: Record<EntryState, 'ok' | 'wait' | 'bad' | 'neutral'> = { proposed: 'wait', current: 'ok', changed: 'wait', out_of_date: 'bad', forgotten: 'neutral' }

export const ORIGIN_TEXT: Record<Origin, string> = {
  person: 'from a person', project_system: "from the project's own systems", outside: 'from outside content', bot: 'proposed by a bot',
}

/** "3 Dec" (with the year when it is not this one). */
export function dayText(iso: string | null | undefined): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const sameYear = d.getFullYear() === new Date().getFullYear()
  return d.toLocaleDateString('en-GB', sameYear ? { day: 'numeric', month: 'short' } : { day: 'numeric', month: 'short', year: 'numeric' })
}

/** the same count after a "Used" label */
export const timesText = (n: number) => (n === 0 ? 'not yet' : n === 1 ? 'once' : `${n} times`)
export const usedText = (n: number) => (n === 0 ? 'not used yet' : n === 1 ? 'used once' : `used ${n} times`)

export interface TextDiffLine { kind: 'add' | 'del' | 'ctx'; text: string }

/** Facts are a sentence or two, so the diff is by sentence (and by line): what was removed, what was added. */
export function textDiff(prev: string, next: string): TextDiffLine[] {
  const split = (s: string) => s.split(/\n+|(?<=[.!?])\s+/).map((x) => x.trim()).filter(Boolean)
  const a = split(prev), b = split(next)
  const dp = Array.from({ length: a.length + 1 }, () => new Array<number>(b.length + 1).fill(0))
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1])
  const out: TextDiffLine[] = []
  let i = 0, j = 0
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { out.push({ kind: 'ctx', text: a[i] }); i++; j++ }
    else if (i < a.length && (j >= b.length || dp[i + 1][j] >= dp[i][j + 1])) out.push({ kind: 'del', text: a[i++] })
    else out.push({ kind: 'add', text: b[j++] })
  }
  return out
}
