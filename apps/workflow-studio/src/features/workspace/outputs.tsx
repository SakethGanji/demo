/** One renderer per output type. Each takes the head content only; nothing here fetches except the gallery's images. */
import type { ReactNode } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { notebookApi } from '@/features/notebook/api'
import { plural } from '@/features/notebook/lib/cells'
import { errText } from './summary'
import type { CaseItem, Output, OutputContent, StepItem } from './types'

const show = (v: unknown) => (v === null || v === undefined ? '' : typeof v === 'object' ? JSON.stringify(v) : String(v))
const DOT: Record<string, string> = { passed: 'ok', failed: 'bad', blocked: 'bad', not_run: '', running: 'run' }

export function Chip({ tone, children }: { tone?: 'ok' | 'warn' | 'bad' | 'run'; children: ReactNode }) {
  return <span className={`wsx-chip ${tone ?? ''}`}>{children}</span>
}

function Table({ c }: { c: OutputContent }) {
  const cols = c.columns ?? []
  const rows = c.rows ?? []
  return (
    <>
      <div className="wsx-row wsx-mb">
        <b>{plural(c.row_count ?? rows.length, 'row')}</b>
        {(c.row_count ?? 0) > rows.length && <span className="wsx-muted">showing the first {rows.length}</span>}
      </div>
      <div className="wsx-card wsx-scrollx">
        <table className="wsx-table" data-testid="ws-table">
          <thead><tr>{cols.map((k) => <th key={k}>{k}</th>)}</tr></thead>
          <tbody>
            {rows.map((r, i) => <tr key={i}>{cols.map((k) => <td key={k}>{show(r[k])}</td>)}</tr>)}
            {rows.length === 0 && <tr><td colSpan={Math.max(cols.length, 1)} className="wsx-muted">No rows.</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  )
}

function Cases({ c }: { c: OutputContent }) {
  const items = (c.items ?? []) as CaseItem[]
  const n = (s: string) => items.filter((i) => i.status === s).length
  return (
    <>
      <div className="wsx-row wsx-mb"><b>{plural(items.length, 'test case')}</b><span className="wsx-muted">{n('passed')} passed · {n('failed')} failed · {n('not_run')} not run</span></div>
      <div className="wsx-card wsx-rows" data-testid="ws-cases">
        {items.map((i) => (
          <div key={i.key} data-status={i.status}>
            <span className={`wsx-dot ${DOT[i.status] ?? ''}`} />
            <span className="wsx-grow">{i.title}{i.detail && <small className="wsx-block">{i.detail}</small>}</span>
            {i.method && <small className="wsx-mono">{i.method} {i.http_status ?? ''}</small>}
            <Chip tone={i.status === 'passed' ? 'ok' : i.status === 'failed' ? 'bad' : undefined}>{i.status.replace('_', ' ')}</Chip>
          </div>
        ))}
      </div>
    </>
  )
}

function Gallery({ c }: { c: OutputContent }) {
  const steps = (c.items ?? []) as StepItem[]
  const shots = (c.artifacts ?? []).filter((a) => /\.(png|jpe?g|webp)$/i.test(a.name))
  return (
    <>
      {c.error && <p className="wsx-banner bad">{errText(c.error)}</p>}
      {shots.length > 0 && c.cell_id && (
        <div className="wsx-shots wsx-mb">
          {shots.map((a) => (
            <a key={a.name} className="wsx-card wsx-shot" href={notebookApi.artifactUrl(c.cell_id!, a.name)} target="_blank" rel="noreferrer">
              <img src={notebookApi.artifactUrl(c.cell_id!, a.name)} alt={a.name} loading="lazy" />
              <b>{a.name}</b>
            </a>
          ))}
        </div>
      )}
      <div className="wsx-card wsx-rows">
        {steps.map((s) => (
          <div key={s.key}><span className={`wsx-dot ${DOT[s.status] ?? ''}`} /><span className="wsx-grow">{s.title}{s.detail && <small className="wsx-block">{s.detail}</small>}</span><Chip>{s.status.replace('_', ' ')}</Chip></div>
        ))}
        {steps.length === 0 && <div className="wsx-muted">No steps recorded.</div>}
      </div>
    </>
  )
}

function Change({ c }: { c: OutputContent }) {
  const tone = c.state === 'applied' ? 'ok' : c.state === 'pending' ? 'warn' : undefined
  return (
    <>
      <div className="wsx-row wsx-mb"><b>{plural(c.row_count ?? 0, 'row')} in {c.table}</b><Chip tone={tone}>{c.state}</Chip></div>
      <div className="wsx-card wsx-rows" data-testid="ws-change">
        {(c.diff ?? []).map((d, i) => (
          <div key={i}>
            <span className="wsx-mono">{Object.values(d.key).map(show).join(', ')}</span>
            <span className="wsx-grow">{d.changes.map((x) => <span key={x.column} className="wsx-diff"><small>{x.column}</small> <del>{show(x.before)}</del> <ins>{show(x.after)}</ins></span>)}</span>
          </div>
        ))}
      </div>
    </>
  )
}

export function OutputBody({ output, content }: { output: Output; content?: OutputContent | null }) {
  const c = content === undefined ? output.content : content
  if (!c) return <p className="wsx-empty">{output.status === 'building' ? 'Nothing here yet. It fills in when this step has run.' : 'No content.'}</p>
  if (c.error && output.type !== 'gallery') return <p className="wsx-banner bad">{errText(c.error)}</p>
  switch (output.type) {
    case 'table': return <Table c={c} />
    case 'cases': return <Cases c={c} />
    case 'gallery': return <Gallery c={c} />
    case 'change': return <Change c={c} />
    case 'text': return <div className="wsx-prose"><Markdown remarkPlugins={[remarkGfm]}>{c.markdown ?? ''}</Markdown></div>
    default: return <pre className="wsx-card wsx-pre">{JSON.stringify(c.value ?? c, null, 2)}</pre>
  }
}
