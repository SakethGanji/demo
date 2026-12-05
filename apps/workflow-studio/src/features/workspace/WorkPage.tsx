/**
 * `/p/$project/work[/$notebookId]`: all work on the left by state, one piece of work in the middle as tabs (one per
 * output, updated in place), and what needs you plus the activity trail on the right. There is no thread: a note
 * ends as a change to an output or a line in Activity. The steps that produced the outputs stay in the notebook view.
 */
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { Link, useNavigate } from '@tanstack/react-router'
import {
  AlertTriangle, ArrowUp, CalendarCheck, Code2, CornerDownRight, CornerLeftUp, History, Images, LayoutDashboard, ListChecks,
  Pause, PencilLine, Play, Plus, Table2, Text, type LucideIcon,
} from 'lucide-react'
import { errorMessage } from '@/shared/api/http'
import { useProjectCtx } from '@/features/project/ProjectContext'
import { useCapabilities, useCreateNotebook, useNotebooks, useTemplates } from '@/features/notebook/hooks'
import { myName } from '@/features/notebook/lib/identity'
import { fmtTime } from '@/features/notebook/lib/cells'
import type { NotebookListItem } from '@/features/notebook/types'
import { useInbox, useVersions, useWorkspace, useWorkspaceActions, wsApi } from './api'
import { Chip, OutputBody } from './outputs'
import { summaryOf } from './summary'
import type { Output, OutputContent, OutputType, Thread, WorkspaceView } from './types'
import './work.css'

const ICON: Record<OutputType, LucideIcon> = { table: Table2, cases: ListChecks, gallery: Images, text: Text, change: PencilLine, data: Code2 }
const STATE_TEXT: Record<string, string> = { idle: 'Idle', running: 'Working', needs_you: 'Needs you', failed: 'Failed', done: 'Done' }
const initial = (name: string | null | undefined) => (name || '?').trim().charAt(0).toUpperCase()
const Who = ({ name }: { name: string | null | undefined }) => <span className="wsx-who" title={name ?? ''}>{initial(name)}</span>

/** The left pane: every piece of work in the project, grouped by what state it is in. */
function Sidebar({ items, active, slug }: { items: NotebookListItem[]; active?: string; slug: string }) {
  const groups: [string, string, NotebookListItem[]][] = [
    ['Needs you', 'warn', items.filter((n) => n.status === 'needs_you')],
    ['Running', 'run', items.filter((n) => n.status === 'running')],
    ['Failed', 'bad', items.filter((n) => n.status === 'failed')],
    ['Done', 'ok', items.filter((n) => n.status === 'done')],
    ['Not started', '', items.filter((n) => n.status === 'idle')],
  ]
  const kept = items.filter((n) => n.kept.length > 0)
  return (
    <nav className="wsx-side" data-testid="ws-sidebar">
      <Link className="wsx-new" to="/p/$project/work" params={{ project: slug }}><Plus size={14} />New work</Link>
      {groups.filter(([, , list]) => list.length > 0).map(([label, tone, list]) => (
        <div key={label}>
          <h4>{label}<span>{list.length}</span></h4>
          {list.map((n) => (
            <Link key={n.id} className={`wsx-item ${n.id === active ? 'on' : ''}`} to="/p/$project/work/$notebookId" params={{ project: slug, notebookId: n.id }} data-testid="ws-side-item">
              <span className={`wsx-dot ${tone}`} /><b>{n.title}</b>
              <small>{n.cell_count} steps{n.last_run ? ` · ${fmtTime(n.last_run.at)}` : ''}</small>
            </Link>
          ))}
        </div>
      ))}
      {kept.length > 0 && (
        <div>
          <h4>Kept · runs on its own<span>{kept.length}</span></h4>
          {kept.map((n) => (
            <Link key={n.id} className="wsx-item" to="/p/$project/work/$notebookId" params={{ project: slug, notebookId: n.id }}>
              <CalendarCheck size={13} /><b>{n.title}</b>
              <small>{n.kept.map((k) => k.target.replace('_', ' ')).join(', ')}{n.check ? ` · ${n.check.fail ? `${n.check.fail} failing` : 'passing'}` : ''}</small>
            </Link>
          ))}
        </div>
      )}
    </nav>
  )
}

/** No start page: new work is an empty workspace in the same frame. */
function NewWork() {
  const { pid, slug } = useProjectCtx()
  const nav = useNavigate()
  const caps = useCapabilities()
  const templates = useTemplates()
  const create = useCreateNotebook(pid)
  const inbox = useInbox(pid)
  const [text, setText] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const ai = caps.data?.ai.available ?? false
  const start = async (template?: string, title?: string) => {
    const request = text.trim()
    if (!template && !request) return
    setErr(null)
    try {
      const nb = await create.mutateAsync({ title: (request || title || 'New work').slice(0, 80), description: request || null, template: template ?? null, created_by: myName() })
      if (request && ai) await wsApi.addThread(nb.id, { kind: 'note', body: request, by: myName(), apply: true })
      void nav({ to: '/p/$project/work/$notebookId', params: { project: slug, notebookId: nb.id } })
    } catch (e) {
      setErr(errorMessage(e))
    }
  }
  return (
    <main className="wsx-ws wsx-center" data-testid="ws-new">
      <div className="wsx-newbox">
        <h1>What do you want done?</h1>
        <form className="wsx-card wsx-ask" onSubmit={(e) => { e.preventDefault(); void start() }}>
          <input autoFocus value={text} onChange={(e) => setText(e.target.value)} placeholder="Describe the work…" data-testid="ws-new-input" />
          <button className="wsx-btn primary icon" disabled={!text.trim() || create.isPending} aria-label="Start"><ArrowUp size={14} /></button>
        </form>
        {caps.isSuccess && !ai && <p className="wsx-muted wsx-mt">No AI is configured here ({caps.data.ai.reason ?? 'unavailable'}), so the work starts empty: add its steps yourself, or start on a bench.</p>}
        {err && <p className="wsx-banner bad wsx-mt">{err}</p>}
        <h2>Or start on a bench</h2>
        <div className="wsx-benches">
          {(templates.data ?? []).map((t) => (
            <button key={t.slug} className="wsx-card wsx-bench" onClick={() => void start(t.slug, t.title)} data-testid="ws-bench">
              <b>{t.title}</b><span>{t.description}</span>
            </button>
          ))}
        </div>
        {(inbox.data?.length ?? 0) > 0 && (
          <>
            <h2>Waiting on someone</h2>
            <div className="wsx-card wsx-rows" data-testid="ws-inbox">
              {inbox.data!.map((t) => (
                <Link key={t.id} to="/p/$project/work/$notebookId" params={{ project: slug, notebookId: t.notebook_id }}>
                  <Who name={t.assignee} /><span className="wsx-grow">{t.body}</span><small>{t.notebook_title}</small>
                </Link>
              ))}
            </div>
          </>
        )}
      </div>
    </main>
  )
}

/** An output's history: every version, what changed and why, with undo to any earlier one. */
function HistoryPanel({ output, onRevert }: { output: Output; onRevert: (to: number) => void }) {
  const versions = useVersions(output.id, output.head_version, true)
  return (
    <div className="wsx-card wsx-hist wsx-mb" data-testid="ws-history">
      {(versions.data ?? []).map((v) => (
        <div key={v.n}>
          <span className="wsx-ver">v{v.n}</span>
          <span>{v.change ?? 'updated'}<small>{[v.by ?? (v.by_kind === 'run' ? 'from a run' : v.by_kind), v.cause, fmtTime(v.created_at)].filter(Boolean).join(' · ')}</small></span>
          {v.head ? <small>current</small> : <button className="wsx-link" onClick={() => onRevert(v.n)} data-testid="ws-undo">Back to this</button>}
        </div>
      ))}
    </div>
  )
}

function Question({ t, onAnswer, onReassign, where }: { t: Thread; onAnswer: (a: string) => void; onReassign: (who: string) => void; where?: string }) {
  const [own, setOwn] = useState('')
  const free = t.action !== 'apply_cell' // a change can only be applied or discarded
  return (
    <div className="wsx-need" data-testid="ws-question">
      <small><Who name={t.assignee} />for {t.assignee ?? 'anyone'}{where ? ` · on ${where}` : ''}
        <button className="wsx-link" onClick={() => { const who = window.prompt('Hand this question to', t.assignee ?? ''); if (who?.trim()) onReassign(who.trim()) }}>reassign</button></small>
      <p>{t.body}</p>
      <div className="wsx-row wsx-wrap">{t.options.map((o) => <button key={o} className="wsx-btn" onClick={() => onAnswer(o)} data-testid="ws-answer">{o}</button>)}</div>
      {free && (
        <form onSubmit={(e) => { e.preventDefault(); if (own.trim()) onAnswer(own.trim()) }}>
          <input className="wsx-input" value={own} onChange={(e) => setOwn(e.target.value)} placeholder="Or answer in your own words…" />
        </form>
      )}
    </div>
  )
}

function Workspace({ id }: { id: string }) {
  const { pid, slug } = useProjectCtx()
  const me = myName()
  const ws = useWorkspace(id, me)
  const act = useWorkspaceActions(id, pid, me)
  const caps = useCapabilities()
  const ai = caps.data?.ai.available ?? false
  const [tab, setTab] = useState('overview')
  const [phaseId, setPhaseId] = useState<string | null>(null)
  const [history, setHistory] = useState(false)
  const [steer, setSteer] = useState('')
  const [target, setTarget] = useState<'job' | 'tab' | 'next'>('job')
  const [msg, setMsg] = useState<string | null>(null)
  const v: WorkspaceView | undefined = ws.data

  const phase = v?.phases.find((p) => p.id === phaseId) ?? v?.phases[v.phases.length - 1]
  const outputs = useMemo(() => (v?.outputs ?? []).filter((o) => !phase || o.phase_id === phase.id || (o.phase_id === null && phase.n === 1)), [v, phase])
  const current = outputs.find((o) => o.id === tab)
  const byId = useMemo(() => new Map((v?.outputs ?? []).map((o) => [o.id, o])), [v])
  // opening a tab is looking at it: the blue dot goes away for you, not for anyone else
  useEffect(() => { if (current?.changed) act.seen.mutate(current.id) }, [current?.id, current?.head_version]) // eslint-disable-line react-hooks/exhaustive-deps

  // the left list shows each work's state: refresh it when this one's state moves
  const status = v?.notebook.status
  useEffect(() => { if (status) act.refresh() }, [status]) // eslint-disable-line react-hooks/exhaustive-deps

  if (ws.isError) return <main className="wsx-ws wsx-center"><p className="wsx-banner bad">{errorMessage(ws.error)}</p></main>
  if (!v) return <main className="wsx-ws wsx-center"><p className="wsx-muted">Loading…</p></main>

  const nb = v.notebook
  const running = !!nb.active_run_id
  const questions = v.threads.filter((t) => t.kind === 'question' && t.state === 'open')
  const notes = v.threads.filter((t) => t.kind === 'note' && (t.state === 'open' || t.state === 'applying'))
  const fail = (e: unknown) => setMsg(errorMessage(e))

  const send = async () => {
    const body = steer.trim()
    if (!body) return
    setMsg(null)
    try {
      const res = target === 'next'
        ? await act.phase.mutateAsync({ request: body, apply: ai })
        : await act.note.mutateAsync({ body, output_id: target === 'tab' && current ? current.id : null, apply: ai })
      setSteer('')
      if (target === 'next') { setPhaseId(null); setTab('overview') }
      if (res.agent && !res.agent.run_id) setMsg(`Saved. The agent did not act on it: ${res.agent.reason}`)
      else if (!ai) setMsg('Saved as a note. No AI is configured, so nothing will act on it by itself.')
    } catch (e) { fail(e) }
  }

  const tabBtn = (key: string, label: ReactNode, o?: Output) => (
    <button key={key} className={`wsx-tab ${tab === key ? 'on' : ''}`} onClick={() => { setTab(key); setHistory(false) }} data-testid="ws-tab" data-tab={o ? o.type : key}>
      {label}
      {o && o.open_questions > 0 ? <span className="wsx-need-dot" title="Waiting on someone" /> : o?.changed ? <span className="wsx-new-dot" title="Changed since you looked" /> : null}
    </button>
  )

  return (
    <>
      <main className="wsx-ws" data-testid="ws-workspace" data-status={nb.status}>
        <div className="wsx-head">
          <h1>{nb.title}</h1>
          <Chip tone={nb.status === 'running' ? 'run' : nb.status === 'needs_you' ? 'warn' : nb.status === 'failed' ? 'bad' : nb.status === 'done' ? 'ok' : undefined}>{STATE_TEXT[nb.status]}</Chip>
          <span className="wsx-grow" />
          <Who name={nb.created_by} />
          <Link className="wsx-btn ghost" to="/p/$project/notebooks/$notebookId" params={{ project: slug, notebookId: id }} title="The steps that produce these outputs; keep it as a check, a suite or a workflow from there">
            {v.cell_count} steps · Keep
          </Link>
          {running
            ? <button className="wsx-btn" onClick={() => act.cancel.mutate(nb.active_run_id!, { onError: fail })} data-testid="ws-stop"><Pause size={13} />Stop</button>
            : <button className="wsx-btn primary" disabled={v.cell_count === 0} onClick={() => act.run.mutate(undefined, { onError: fail })} data-testid="ws-run"><Play size={13} />Run</button>}
        </div>

        <div className="wsx-phases" data-testid="ws-phases">
          {v.phases.map((p) => (
            <button key={p.id} className={`wsx-phase ${p.id === phase?.id ? 'on' : ''}`} onClick={() => { setPhaseId(p.id); setTab('overview') }} title={p.request}>
              <i>{p.n}</i><span>{p.request}</span><small>{p.outputs}</small>
            </button>
          ))}
          <button className="wsx-phase add" onClick={() => setTarget('next')}><Plus size={12} />Next request</button>
        </div>

        <div className="wsx-tabs">
          {tabBtn('overview', <><LayoutDashboard size={14} />Overview</>)}
          {outputs.map((o) => { const I = ICON[o.type]; return tabBtn(o.id, <><I size={14} />{o.title}{o.stale && <AlertTriangle size={12} className="wsx-warn" />}</>, o) })}
        </div>

        <div className="wsx-panels">
          {!current && (
            <section className="wsx-panel" data-testid="ws-overview">
              {outputs.length === 0 && (
                <p className="wsx-empty">
                  {v.cell_count === 0 ? 'This work has no steps yet.' : 'This phase has no outputs yet.'}{' '}
                  <Link className="wsx-link" to="/p/$project/notebooks/$notebookId" params={{ project: slug, notebookId: id }}>Add steps</Link>
                  {ai ? ', or say what you want in the box below.' : '.'}
                </p>
              )}
              <div className="wsx-outs">
                {outputs.map((o) => {
                  const s = summaryOf(o); const I = ICON[o.type]
                  return (
                    <button key={o.id} className="wsx-card wsx-out" onClick={() => setTab(o.id)} data-testid="ws-card" data-status={o.status}>
                      <span className="wsx-t"><I size={14} />{o.title}<span className="wsx-grow" />
                        {o.open_questions > 0 ? <Chip tone="warn">needs you</Chip> : o.stale ? <Chip tone="warn">stale</Chip> : o.status === 'failed' ? <Chip tone="bad">failed</Chip> : o.changed ? <Chip tone="run">updated</Chip> : null}</span>
                      {s.big ? <span className="wsx-big">{s.big}<small>{s.small}</small></span> : <span className="wsx-muted">{s.small}</span>}
                      <small className="wsx-muted">{o.head_version ? `v${o.head_version} · ${o.change ?? ''}` : 'not run yet'}</small>
                    </button>
                  )
                })}
              </div>
              {v.outputs.some((o) => o.sources.length > 0) && (
                <>
                  <h2>What depends on what</h2>
                  <div className="wsx-card wsx-rows">
                    {v.outputs.flatMap((o) => o.sources.map((s) => (
                      <div key={o.id + s.output_id}>
                        <span>{s.title} <span className="wsx-ver">v{s.head_version}</span></span><span className="wsx-muted">→</span>
                        <span className="wsx-grow">{o.title} {s.stale ? <Chip tone="warn">built on v{s.version} · stale</Chip> : <span className="wsx-ver">built on v{s.version}</span>}</span>
                        <button className="wsx-btn ghost" onClick={() => { setPhaseId(o.phase_id); setTab(o.id) }}>Open</button>
                      </div>
                    )))}
                  </div>
                </>
              )}
            </section>
          )}

          {current && (
            <section className="wsx-panel" data-testid="ws-panel" data-type={current.type}>
              {current.stale && (
                <p className="wsx-from stale"><AlertTriangle size={13} />
                  <span className="wsx-grow">Built before {current.sources.filter((s) => s.stale).map((s) => `${s.title} changed to v${s.head_version}`).join(', ') || 'an earlier step was edited'}. Run again to rebuild it.</span>
                  <button className="wsx-btn" onClick={() => act.run.mutate(undefined, { onError: fail })} disabled={running}>Rebuild</button></p>
              )}
              {!current.stale && current.sources.length > 0 && (
                <p className="wsx-from"><CornerLeftUp size={13} />from {current.sources.map((s) => <b key={s.output_id}>{s.title} <span className="wsx-ver">v{s.version}</span></b>)}</p>
              )}
              <div className="wsx-row wsx-mb">
                <span className="wsx-ver">v{current.head_version}</span>
                <span className="wsx-muted wsx-grow">{current.change}{current.head_version > 0 ? ` · ${fmtTime(current.updated_at)}` : ''}</span>
                {current.head_version > 0 && <button className="wsx-btn ghost" onClick={() => setHistory(!history)} data-testid="ws-history-btn"><History size={13} />History</button>}
              </div>
              {history && <HistoryPanel output={current} onRevert={(to) => act.revert.mutate({ outputId: current.id, to }, { onError: fail })} />}
              {questions.filter((t) => t.output_id === current.id).map((t) => (
                <Question key={t.id} t={t} onAnswer={(a) => act.answer.mutate({ threadId: t.id, answer: a }, { onError: fail })} onReassign={(who) => act.reassign.mutate({ threadId: t.id, assignee: who })} />
              ))}
              {notes.filter((t) => t.output_id === current.id).map((t) => (
                <p key={t.id} className="wsx-note"><Who name={t.by} />{t.body}<span className="wsx-grow" /><small>{t.state === 'applying' ? 'Applying…' : t.answer ?? 'saved'}</small></p>
              ))}
              <OutputBody output={current} content={current.content as OutputContent | null} />
            </section>
          )}
        </div>

        {msg && <p className="wsx-banner" onClick={() => setMsg(null)} data-testid="ws-msg">{msg}</p>}
        <form className="wsx-steer" onSubmit={(e) => { e.preventDefault(); void send() }}>
          <div className="wsx-box">
            <CornerDownRight size={14} />
            <input value={steer} onChange={(e) => setSteer(e.target.value)} data-testid="ws-steer"
              placeholder={target === 'next' ? 'The next request: it opens a new phase…' : target === 'tab' && current ? `A note on ${current.title}…` : 'Steer the whole job…'} />
            <select value={target} onChange={(e) => setTarget(e.target.value as typeof target)} aria-label="What this is about">
              <option value="job">Whole job</option>
              {current && <option value="tab">This tab</option>}
              <option value="next">Next request</option>
            </select>
            <button className="wsx-btn primary icon" disabled={!steer.trim() || act.note.isPending || act.phase.isPending} aria-label="Send"><ArrowUp size={14} /></button>
          </div>
        </form>
      </main>

      <aside className="wsx-act" data-testid="ws-activity">
        <section>
          <h3><span className="wsx-dot warn" />Needs you<span>{questions.length}</span></h3>
          {questions.length === 0 && <p className="wsx-muted wsx-pad">Nothing is waiting.</p>}
          {questions.map((t) => (
            <Question key={t.id} t={t} where={t.output_id ? byId.get(t.output_id)?.title : undefined}
              onAnswer={(a) => act.answer.mutate({ threadId: t.id, answer: a }, { onError: fail })} onReassign={(who) => act.reassign.mutate({ threadId: t.id, assignee: who })} />
          ))}
        </section>
        <section>
          <h3>Activity<span>newest first</span></h3>
          <div className="wsx-trail">
            {running && <div><span className="wsx-dot run" /><span>Working<small>run in progress</small></span><span className="wsx-time">now</span></div>}
            {v.events.map((e) => (
              <div key={e.id} data-kind={e.kind}>
                <span className={`wsx-dot ${e.kind === 'question' ? 'warn' : e.kind === 'answer' ? 'ok' : ''}`} />
                <span>{e.text}{e.detail && <small>{e.detail}</small>}</span><span className="wsx-time">{fmtTime(e.at)}</span>
              </div>
            ))}
            {v.events.length === 0 && !running && <p className="wsx-muted wsx-pad">Nothing has happened yet.</p>}
          </div>
        </section>
      </aside>
    </>
  )
}

export function WorkPage({ notebookId }: { notebookId?: string }) {
  const { pid, slug } = useProjectCtx()
  const list = useNotebooks(pid)
  return (
    <div className={`wsx ${notebookId ? '' : 'two'}`} data-testid="work-page">
      <Sidebar items={list.data ?? []} active={notebookId} slug={slug} />
      {notebookId ? <Workspace key={notebookId} id={notebookId} /> : <NewWork />}
    </div>
  )
}
