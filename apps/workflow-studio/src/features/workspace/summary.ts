import type { CaseItem, Output, OutputContent } from './types'

export const errText = (e: OutputContent['error']) => (typeof e === 'string' ? e : e?.message ?? 'This step failed')

/** The one-line summary an output shows on its Overview card. */
export function summaryOf(o: Output): { big?: string; small: string } {
  const c = o.content
  if (!c) return { small: o.status === 'building' ? 'not run yet' : 'empty' }
  if (c.error && o.type !== 'gallery') return { small: errText(c.error) }
  if (o.type === 'table') return { big: (c.row_count ?? 0).toLocaleString('en-US'), small: c.row_count === 1 ? 'row' : 'rows' }
  if (o.type === 'cases') {
    const items = (c.items ?? []) as CaseItem[]
    return { big: String(items.length), small: `${items.filter((i) => i.status === 'passed').length} passed · ${items.filter((i) => i.status === 'failed').length} failed` }
  }
  if (o.type === 'gallery') return { big: String((c.items ?? []).length), small: `steps · ${c.status ?? ''}` }
  if (o.type === 'change') return { big: String(c.row_count ?? 0), small: `${c.row_count === 1 ? 'row' : 'rows'} · ${c.state}` }
  if (o.type === 'text') return { small: (c.markdown ?? '').replace(/[#*_`>]/g, '').slice(0, 140) }
  return { small: 'result' }
}
