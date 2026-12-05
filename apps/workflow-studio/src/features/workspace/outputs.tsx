/** One renderer per output type, in the notebook's own pieces (nb-well, gl-table, nb-st). Only the gallery fetches. */
import { Fragment } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { notebookApi } from '@/features/notebook/api'
import { plural } from '@/features/notebook/lib/cells'
import { errText } from './summary'
import type { ReactNode } from 'react'
import type { AnswerItem, CaseItem, ClaimItem, CompareItem, EditItem, Output, OutputContent, PageItem, Point, StepItem } from './types'

const show = (v: unknown) => (v === null || v === undefined ? '' : typeof v === 'object' ? JSON.stringify(v) : String(v))
const TONE: Record<string, 'ok' | 'bad' | 'wait' | 'neutral'> = {
  passed: 'ok', applied: 'ok', failed: 'bad', blocked: 'wait', pending: 'wait', read: 'ok', matches: 'ok', differs: 'wait', not_found: 'bad', on: 'ok', sent: 'ok',
}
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

/** How sure the agent is, out of 3. Shown wherever it states something a reader cannot check themselves. */
const Sure = ({ n }: { n?: number }) => (n == null ? null : <span className="wk-sure" title={`How sure: ${n} of 3`}>{[1, 2, 3].map((i) => <i key={i} data-y={i <= n ? '' : undefined} />)}</span>)
const Src = ({ s }: { s?: string }) => (s ? <span className="wk-src">{s}</span> : null)

/** A loop over pages: what has been read, what it is on now, what is blocked and why. */
function Pages({ c, slot }: { c: OutputContent; slot: Slot }) {
  const items = (c.items ?? []) as PageItem[]
  const read = items.filter((i) => i.status === 'read').length
  const total = c.total ?? items.length
  return (
    <>
      <div className="wk-sub"><span>For each page: open, take a screenshot, summarise</span><span className="nb-sp" /><b>{read} of {total}</b></div>
      <div className="nb-meter" style={{ marginBottom: 14 }}>{Array.from({ length: total }, (_, i) => <i key={i} data-m={i < read ? 'no' : items[i]?.status === 'reading' ? 'run' : items[i]?.status === 'blocked' ? 'need' : undefined} />)}</div>
      <div className="wk-pages" data-testid="ws-pages">
        {items.map((i) => (
          <div key={i.key} className="wk-page" data-s={i.status}>
            <div className="wk-thumb" />
            <b>{i.title}</b>
            <span>{i.status === 'reading' ? 'Reading now…' : i.summary ?? (i.status === 'todo' ? 'Waiting' : '')}</span>
          </div>
        ))}
        {total > items.length && <div className="wk-page" data-s="todo"><div className="wk-thumb" /><span>+ {total - items.length} more</span></div>}
      </div>
      {items.map((i) => <Fragment key={i.key}>{slot(i.key)}</Fragment>)}
    </>
  )
}

function Bars({ points, unit }: { points: Point[]; unit?: string }) {
  const max = Math.max(...points.map((p) => p.value), 1)
  return (
    <div className="wk-bars">
      {points.map((p) => (
        <div key={p.label} data-flag={p.flag || p.passed === false ? '' : undefined} title={`${p.label}: ${p.value}${unit ?? ''}`}>
          <small>{p.value}{unit}</small><i style={{ height: `${Math.max(4, (p.value / max) * 100)}%` }} /><span>{p.label}</span>
        </div>
      ))}
    </div>
  )
}

function Chart({ c }: { c: OutputContent }) {
  return (
    <>
      <div className="nb-well">
        <div className="nb-wh"><span className="nb-wh-t">{c.note}</span></div>
        <Bars points={c.series ?? []} unit={c.unit} />
      </div>
      {c.query && <details className="nb-codeb" style={{ marginTop: 12 }}><summary className="wk-summary"><code>How this was calculated</code></summary><pre className="nb-sql">{c.query}</pre></details>}
    </>
  )
}

/** One query, one threshold, one schedule, tried on past weeks before anyone turns it on. */
function Check({ c }: { c: OutputContent }) {
  const bt = c.backtest ?? []
  const fired = bt.filter((p) => p.passed === false).length
  return (
    <div className="nb-well" data-testid="ws-check">
      <div className="nb-wh"><span className="nb-wh-t">{c.schedule}<St s={c.state ?? 'off'} /></span><span className="nb-wh-s">alerts when {c.threshold}</span></div>
      <div className="wk-lines">
        <div><span className="nb-sp">On the last {bt.length} weeks it would have alerted <b>{fired}</b> {fired === 1 ? 'time' : 'times'}</span></div>
      </div>
      {bt.length > 0 && <Bars points={bt} unit={c.unit} />}
      {c.query && <pre className="nb-sql">{c.query}</pre>}
    </div>
  )
}

const CLAIM_TEXT: Record<string, string> = { matches: 'matches the docs', differs: 'differs', undocumented: 'not in the docs', not_found: 'in the docs, not found in code' }

/** What the code really does, one row per workflow, each with where it comes from and how sure the reading is. */
function Claims({ c, slot }: { c: OutputContent; slot: Slot }) {
  const items = (c.items ?? []) as ClaimItem[]
  const n = (s: string) => items.filter((i) => i.status === s).length
  return (
    <div className="nb-well">
      <div className="nb-wh"><span className="nb-wh-t">{plural(items.length, 'workflow')}</span><span className="nb-wh-s">{n('matches')} match · {n('differs')} differ · {n('undocumented')} undocumented · {n('not_found')} not found</span></div>
      <div className="wk-lines" data-testid="ws-claims">
        {items.map((i) => (
          <Fragment key={i.key}>
            <div data-status={i.status}>
              <span className="nb-sp"><b>{i.title}</b>{i.detail && <small>{i.detail}</small>}</span>
              <Src s={i.source} /><Sure n={i.sure} />
              <span className="nb-st" data-tone={TONE[i.status] ?? 'neutral'}>{CLAIM_TEXT[i.status] ?? i.status}</span>
            </div>
            {slot(i.key)}
          </Fragment>
        ))}
      </div>
    </div>
  )
}

/** The doc says / the code does, side by side. Either side can be the one that is wrong; a person rules. */
function Compare({ c, slot }: { c: OutputContent; slot: Slot }) {
  const items = (c.items ?? []) as CompareItem[]
  return (
    <div className="wk-stack" data-testid="ws-compare">
      {items.map((i) => (
        <div key={i.key} className="nb-well">
          <div className="nb-wh"><span className="nb-wh-t">{i.title}</span><Sure n={i.sure} /></div>
          <div className="wk-vs">
            <div><h5>The doc says</h5><p>{i.doc}</p><Src s={i.doc_source} /></div>
            <div><h5>The code does</h5><p>{i.code}</p><Src s={i.code_source} />{i.example && <small>{i.example}</small>}</div>
          </div>
          {i.ruling
            ? <div className="wk-lines"><div><span className="nb-st" data-tone="ok">ruled</span><span className="nb-sp">{i.ruling}</span><span className="nb-faint">{i.ruled_by}</span></div></div>
            : slot(i.key)}
        </div>
      ))}
    </div>
  )
}

/** Suggested changes to a document. Nothing is published from here: each goes to the page's owner. */
function Edits({ c }: { c: OutputContent }) {
  const items = (c.items ?? []) as EditItem[]
  return (
    <div className="wk-stack" data-testid="ws-edits">
      {items.map((i) => (
        <div key={i.key} className="nb-well">
          <div className="nb-wh"><span className="nb-wh-t">{i.page}</span><span className="nb-wh-s">{i.owner ? `page owner: ${i.owner}` : ''}</span></div>
          <div className="wk-edit">
            {i.before && <del>{i.before}</del>}<ins>{i.after}</ins>
            <div className="nb-row"><Src s={i.source} /><span className="nb-sp" /><St s={i.status ?? 'draft'} /></div>
          </div>
        </div>
      ))}
    </div>
  )
}

/** Questions asked about the work, answered with evidence and kept. Not a thread: each answer stands alone. */
function Answers({ c }: { c: OutputContent }) {
  const items = (c.items ?? []) as AnswerItem[]
  return (
    <div className="wk-stack" data-testid="ws-answers">
      {items.map((i) => (
        <div key={i.key} className="nb-well wk-answer">
          <div className="nb-row"><span className="nb-avatar">{(i.by ?? '?').charAt(0).toUpperCase()}</span><b className="nb-sp">{i.question}</b>{i.on && <span className="nb-faint">on {i.on}</span>}</div>
          <p>{i.answer} <Sure n={i.sure} /></p>
          <div className="nb-row">{(i.sources ?? []).map((s) => <Src key={s} s={s} />)}</div>
        </div>
      ))}
    </div>
  )
}

/** Renders whatever belongs on one item of an output (an open question about it). */
export type Slot = (itemKey: string) => ReactNode

export function OutputBody({ output, slot = () => null }: { output: Output; slot?: Slot }) {
  const c = output.content
  if (!c) return <p className="wk-empty">{output.status === 'building' ? 'Nothing here yet. It fills in when this step has run.' : 'No content.'}</p>
  if (c.error && output.type !== 'gallery') return <div className="nb-card" data-tone="fail">{errText(c.error)}</div>
  switch (output.type) {
    case 'table': return <Table c={c} title={output.title} />
    case 'cases': return <Cases c={c} />
    case 'gallery': return <Gallery c={c} />
    case 'change': return <Change c={c} />
    case 'pages': return <Pages c={c} slot={slot} />
    case 'chart': return <Chart c={c} />
    case 'check': return <Check c={c} />
    case 'claims': return <Claims c={c} slot={slot} />
    case 'compare': return <Compare c={c} slot={slot} />
    case 'edits': return <Edits c={c} />
    case 'answers': return <Answers c={c} />
    case 'text': return <div className="wk-prose"><Markdown remarkPlugins={[remarkGfm]}>{c.markdown ?? ''}</Markdown></div>
    default: return <div className="nb-well"><pre className="wk-pre">{JSON.stringify(c.value ?? c, null, 2)}</pre></div>
  }
}
