/** One renderer per output type, in the notebook's own pieces (nb-well, gl-table, nb-st). Only the gallery fetches. */
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { notebookApi } from '@/features/notebook/api'
import { plural } from '@/features/notebook/lib/cells'
import { errText } from './summary'
import type { CaseItem, Output, OutputContent, StepItem } from './types'

const show = (v: unknown) => (v === null || v === undefined ? '' : typeof v === 'object' ? JSON.stringify(v) : String(v))
const TONE: Record<string, 'ok' | 'bad' | 'wait' | 'neutral'> = { passed: 'ok', applied: 'ok', failed: 'bad', blocked: 'bad', pending: 'wait' }
const St = ({ s }: { s: string }) => <span className="nb-st" data-tone={TONE[s] ?? 'neutral'}>{s.replace('_', ' ')}</span>

function Table({ c, title }: { c: OutputContent; title: string }) {
  const cols = c.columns ?? []
  const rows = c.rows ?? []
  const total = c.row_count ?? rows.length
  return (
    <div className="nb-well">
      <div className="nb-wh">
        <span className="nb-wh-t">{plural(total, 'row')}{total > rows.length && <span className="nb-wh-cap">first {rows.length}</span>}</span>
        <span className="nb-wh-s">{title}</span>
      </div>
      <div className="gl-table gl-table-scroll">
        <table data-testid="ws-table">
          <thead><tr>{cols.map((k) => <th key={k}>{k}</th>)}</tr></thead>
          <tbody>
            {rows.map((r, i) => <tr key={i}>{cols.map((k) => <td key={k} data-num={typeof r[k] === 'number' ? '' : undefined} data-null={r[k] === null ? '' : undefined}>{r[k] === null ? 'null' : show(r[k])}</td>)}</tr>)}
            {rows.length === 0 && <tr><td colSpan={Math.max(cols.length, 1)} data-null="">No rows.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function Cases({ c }: { c: OutputContent }) {
  const items = (c.items ?? []) as CaseItem[]
  const n = (s: string) => items.filter((i) => i.status === s).length
  return (
    <div className="nb-well">
      <div className="nb-wh">
        <span className="nb-wh-t">{plural(items.length, 'test case')}</span>
        <span className="nb-wh-s">{n('passed')} passed · {n('failed')} failed · {n('not_run')} not run</span>
      </div>
      <div className="wk-lines" data-testid="ws-cases">
        {items.map((i) => (
          <div key={i.key} data-status={i.status}>
            <span className="nb-odt" data-s={i.status === 'passed' ? undefined : i.status === 'failed' ? 'fail' : 'pending'} />
            <span className="nb-sp">{i.title}{i.detail && <small>{i.detail}</small>}</span>
            {i.method && <span className="nb-mono nb-faint">{i.method} {i.http_status ?? ''}{i.ms != null ? ` · ${i.ms} ms` : ''}</span>}
            <St s={i.status} />
          </div>
        ))}
      </div>
    </div>
  )
}

function Gallery({ c }: { c: OutputContent }) {
  const steps = (c.items ?? []) as StepItem[]
  const shots = (c.artifacts ?? []).filter((a) => /\.(png|jpe?g|webp)$/i.test(a.name))
  return (
    <>
      {c.error && <div className="nb-card" data-tone="fail">{errText(c.error)}</div>}
      {shots.length > 0 && c.cell_id && (
        <div className="wk-shots">
          {shots.map((a) => (
            <a key={a.name} href={notebookApi.artifactUrl(c.cell_id!, a.name)} target="_blank" rel="noreferrer">
              <img src={notebookApi.artifactUrl(c.cell_id!, a.name)} alt={a.name} loading="lazy" />{a.name}
            </a>
          ))}
        </div>
      )}
      <div className="nb-well">
        <div className="nb-wh"><span className="nb-wh-t">{plural(steps.length, 'step')}</span><span className="nb-wh-s">{c.status}</span></div>
        <div className="wk-lines">
          {steps.map((s) => (
            <div key={s.key}><span className="nb-odt" data-s={s.status === 'passed' ? undefined : s.status === 'not_run' ? 'pending' : 'fail'} /><span className="nb-sp">{s.title}{s.detail && <small>{s.detail}</small>}</span><St s={s.status} /></div>
          ))}
        </div>
      </div>
    </>
  )
}

function Change({ c }: { c: OutputContent }) {
  return (
    <div className="gl-diff" data-testid="ws-change">
      <div className="gl-diff-head"><span>{plural(c.row_count ?? 0, 'row')} {c.state === 'applied' ? 'changed' : c.state === 'pending' ? 'would change' : c.state}</span><span>{c.table}</span></div>
      {(c.diff ?? []).map((d, i) => (
        <div key={i} className="wk-lines">
          <div><span className="nb-mono">{Object.entries(d.key).map(([k, v]) => `${k} ${show(v)}`).join(', ')}</span>
            <span className="nb-sp wk-diff">{d.changes.map((x) => <span key={x.column}><span className="nb-faint">{x.column} </span><del>{show(x.before)}</del><ins>{show(x.after)}</ins></span>)}</span></div>
        </div>
      ))}
    </div>
  )
}

export function OutputBody({ output }: { output: Output }) {
  const c = output.content
  if (!c) return <p className="wk-empty">{output.status === 'building' ? 'Nothing here yet. It fills in when this step has run.' : 'No content.'}</p>
  if (c.error && output.type !== 'gallery') return <div className="nb-card" data-tone="fail">{errText(c.error)}</div>
  switch (output.type) {
    case 'table': return <Table c={c} title={output.title} />
    case 'cases': return <Cases c={c} />
    case 'gallery': return <Gallery c={c} />
    case 'change': return <Change c={c} />
    case 'text': return <div className="wk-prose"><Markdown remarkPlugins={[remarkGfm]}>{c.markdown ?? ''}</Markdown></div>
    default: return <div className="nb-well"><pre className="wk-pre">{JSON.stringify(c.value ?? c, null, 2)}</pre></div>
  }
}
