import { describe, expect, it } from 'vitest'
import { summaryOf } from './summary'
import type { Output } from './types'

const out = (o: Partial<Output>): Output => ({
  id: 'o1', key: 'k', type: 'table', title: 'T', position: 0, phase_id: null, status: 'ready', head_version: 1, content: null, change: null,
  updated_at: '', source_cells: [], sources: [], stale: false, changed: false, seen_version: 0, open_questions: 0, ...o,
})

describe('summaryOf', () => {
  it('says an output has not run when it has no content', () => {
    expect(summaryOf(out({ status: 'building' }))).toEqual({ small: 'not run yet' })
  })
  it('counts rows, singular and plural', () => {
    expect(summaryOf(out({ content: { row_count: 1 } }))).toEqual({ big: '1', small: 'row' })
    expect(summaryOf(out({ content: { row_count: 20000 } }))).toEqual({ big: '20,000', small: 'rows' })
  })
  it('counts passed and failed test cases', () => {
    const items = [{ key: 'a', title: 'A', status: 'passed' as const }, { key: 'b', title: 'B', status: 'failed' as const }, { key: 'c', title: 'C', status: 'not_run' as const }]
    expect(summaryOf(out({ type: 'cases', content: { items } }))).toEqual({ big: '3', small: '1 passed · 1 failed' })
  })
  it('shows the error of a failed step instead of a count', () => {
    expect(summaryOf(out({ content: { error: { message: 'relation does not exist' } } }))).toEqual({ small: 'relation does not exist' })
  })
  it('shows a change with its state', () => {
    expect(summaryOf(out({ type: 'change', content: { row_count: 2, state: 'pending' } }))).toEqual({ big: '2', small: 'rows · pending' })
  })
})
