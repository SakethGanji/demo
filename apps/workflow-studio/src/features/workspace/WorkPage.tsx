/**
 * `/p/$project/work[/$notebookId]`: all work on the left by state, one piece of work in the middle as a tall tabbed
 * panel (one tab per output, updated in place), and what needs you plus the activity trail on the right. It is
 * built from the notebook's own pieces (nb-*, gl-*), so the two screens read as one product. There is no thread:
 * a note ends as a change to an output or a line in Activity. The steps stay in the notebook view.
 */
import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useSearch } from '@tanstack/react-router'
import {
  AlertTriangle, BarChart3, BookmarkPlus, CalendarCheck, Code2, FilePenLine, GitCompare, History, Images, LayoutDashboard, ListChecks, MessageCircleQuestion,
  PencilLine, Table2, Text, Workflow, type LucideIcon,
} from 'lucide-react'
import { errorMessage } from '@/shared/api/http'
import { useProjectCtx } from '@/features/project/ProjectContext'
import { useCapabilities, useCreateNotebook, useNotebooks, useTemplates } from '@/features/notebook/hooks'
import { myName } from '@/features/notebook/lib/identity'
import { fmtTime, plural } from '@/features/notebook/lib/cells'
import type { NotebookListItem } from '@/features/notebook/types'
import { botsApi, useBots, useBotsRefresh, useLearned } from '@/features/bots/api'
import { BotTile } from '@/features/bots/KnowledgeMarks'
import { LearnedPanel } from '@/features/bots/LearnedPanel'
import { useInbox, useVersions, useWorkspace, useWorkspaceActions, wsApi } from './api'
import { OutputBody } from './outputs'
import { summaryOf } from './summary'
import type { Output, OutputType, Thread, WorkspaceView } from './types'
import '@/features/notebook/notebook.css'
import './work.css'

const ICON: Record<OutputType, LucideIcon> = {
  table: Table2, cases: ListChecks, gallery: Images, text: Text, change: PencilLine, data: Code2, pages: Images, chart: BarChart3, check: CalendarCheck,
  claims: Workflow, compare: GitCompare, edits: FilePenLine, answers: MessageCircleQuestion,
}
/** A work whose outputs were written straight in has no steps to run: it is ready, or waiting on an answer. */
const stateOf = (v: WorkspaceView) => {
  const s = v.notebook.status
  if (s !== 'idle' || v.cell_count > 0 || v.outputs.length === 0) return { s, text: STATE_TEXT[s] }
  return v.threads.some((t) => t.state === 'open' && t.kind === 'question') ? { s: 'needs_you', text: 'Needs you' } : { s: 'done', text: 'Ready' }
}
const STATE_TEXT: Record<string, string> = { idle: 'Not started', running: 'Working', needs_you: 'Needs you', failed: 'Failed', done: 'Done' }
const Who = ({ name }: { name: string | null | undefined }) => <span className="nb-avatar" title={name ?? ''}>{(name || '?').trim().charAt(0).toUpperCase()}</span>
/** Outputs whose content reads as facts about the subject, so it can be proposed as knowledge. */
const REMEMBERS: OutputType[] = ['pages', 'claims', 'check', 'chart', 'table', 'text']
const meterOf = (o: Output, running: boolean) => (o.open_questions ? 'need' : o.status === 'failed' ? 'fail' : o.head_version ? 'no' : running ? 'run' : undefined)

/** The left panel: this work's status card, then every piece of work in the project grouped by state. */
function LeftPanel({ items, active, slug, view, onRun, onStop }: {
  items: NotebookListItem[]; active?: string; slug: string; view?: WorkspaceView; onRun?: () => void; onStop?: () => void
}) {
  const nav = useNavigate()
  const groups: [string, NotebookListItem[]][] = [
    ['Needs you', items.filter((n) => n.status === 'needs_you')],
    ['Running', items.filter((n) => n.status === 'running')],
    ['Failed', items.filter((n) => n.status === 'failed')],
    ['Done', items.filter((n) => n.status === 'done')],
    ['Not started', items.filter((n) => n.status === 'idle')],
  ]
  const kept = items.filter((n) => n.kept.length > 0)
  const open = (id: string) => void nav({ to: '/p/$project/work/$notebookId', params: { project: slug, notebookId: id } })
  const nb = view?.notebook
  const running = !!nb?.active_run_id
  const ready = view?.outputs.filter((o) => o.head_version > 0).length ?? 0
  return (
    <aside className="nb-outline" data-testid="ws-sidebar">
      <Link className="gl-btn wk-new" data-variant="ghost" to="/p/$project/work" params={{ project: slug }}>+ New work</Link>
      {nb && view && (
        <div className="nb-agent">
          <span className="nb-agent-k">{nb.title}</span>
          <span className="nb-agent-stt"><span className="nb-dot" data-s={stateOf(view).s} /><b>{stateOf(view).text}</b><span>{nb.updated_at ? `· ${fmtTime(nb.updated_at)}` : ''}</span></span>
          <div className="nb-meter">{view.outputs.map((o) => <i key={o.id} data-m={meterOf(o, running)} />)}</div>
          <small>{ready} of {view.outputs.length} outputs ready{view.cell_count > 0 ? ` · ${view.cell_count} steps` : ''}</small>
          <div className="nb-agent-acts">
            {running
              ? <button className="gl-btn" data-size="sm" onClick={onStop} data-testid="ws-stop">Stop</button>
              : <button className="gl-btn" data-size="sm" disabled={view.cell_count === 0} onClick={onRun} data-testid="ws-run">▶ Run</button>}
            <Link className="gl-btn" data-size="sm" to="/p/$project/notebooks/$notebookId" params={{ project: slug, notebookId: nb.id }}>Steps</Link>
          </div>
        </div>
      )}
      {groups.filter(([, list]) => list.length > 0).map(([label, list]) => (
        <div key={label} className="nb-ol wk-ol">
          <h6>{label}<span>{list.length}</span></h6>
          <ol>
            {list.map((n) => (
              <li key={n.id}><button className={n.id === active ? 'nb-cur' : undefined} onClick={() => open(n.id)} data-testid="ws-side-item">
                <span className="nb-dot" data-s={n.status} /><span className="nb-ot">{n.title}</span><small>{n.cell_count}</small>
              </button></li>
            ))}
          </ol>
        </div>
      ))}
      {kept.length > 0 && (
        <div className="nb-ol wk-ol">
          <h6>Kept · runs on its own<span>{kept.length}</span></h6>
          <ol>
            {kept.map((n) => (
              <li key={n.id}><button onClick={() => open(n.id)}>
                <span className="nb-odt" data-s={n.check?.fail ? 'fail' : undefined} /><span className="nb-ot">{n.title}</span><small>{n.kept[0].target.replace('_', ' ')}</small>
              </button></li>
            ))}
          </ol>
        </div>
      )}
    </aside>
  )
}

/** No start page: new work is the same frame with nothing open yet. */
function NewWork() {
  const { pid, slug } = useProjectCtx()
  const nav = useNavigate()
  const caps = useCapabilities()
  const templates = useTemplates()
  const create = useCreateNotebook(pid)
  const inbox = useInbox(pid)
  const bots = useBots(pid)
  const asked = (useSearch({ strict: false }) as { bot?: string }).bot
  const [picked, setPicked] = useState<string | null>(null)
  const roster = (bots.data ?? []).filter((b) => b.state !== 'retired')
  // `?bot=` preselects who does it (Hand over work on the roster); the select overrides it
  const botId = picked ?? (roster.some((b) => b.id === asked) ? asked! : '')
  const [text, setText] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const ai = caps.data?.ai.available ?? false
  const start = async (template?: string, title?: string) => {
    const request = text.trim()
    if (!template && !request) return
    setErr(null)
    try {
      const nb = await create.mutateAsync({ title: (request || title || 'New work').slice(0, 80), description: request || null, template: template ?? null, created_by: myName() })
      if (botId) await botsApi.assign(nb.id, botId)
      if (request && ai) await wsApi.addThread(nb.id, { kind: 'note', body: request, by: myName(), apply: true })
      void nav({ to: '/p/$project/work/$notebookId', params: { project: slug, notebookId: nb.id } })
    } catch (e) {
      setErr(errorMessage(e))
    }
  }
  return (
    <div className="wk-start" data-testid="ws-new">
      <h1 className="nb-title">What do you want done?</h1>
      <form className="nb-composer" onSubmit={(e) => { e.preventDefault(); void start() }}>
        <input autoFocus value={text} onChange={(e) => setText(e.target.value)} placeholder="Describe the work…" data-testid="ws-new-input" />
        {roster.length > 0 && (
          <select value={botId} onChange={(e) => setPicked(e.target.value)} aria-label="Which bot does it" data-testid="ws-new-bot">
            <option value="">No bot</option>
            {roster.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </select>
        )}
        <button className="wk-send" disabled={!text.trim() || create.isPending}>✦ Start <span className="nb-kbd">↵</span></button>
      </form>
      {caps.isSuccess && !ai && <p className="nb-gen">No AI is configured here ({caps.data.ai.reason ?? 'unavailable'}), so the work starts empty: add its steps yourself, or start on a bench.</p>}
      {err && <p className="nb-err">{err}</p>}
      <h2 className="wk-h">Or start on a bench</h2>
      <div className="wk-outs">
        {(templates.data ?? []).map((t) => (
          <button key={t.slug} className="wk-out" onClick={() => void start(t.slug, t.title)} data-testid="ws-bench">
            <span className="wk-out-t"><span>{t.title}</span></span>
            <p>{t.description}</p>
            <footer>{plural(t.cells.length, 'step')}{t.keeps_as ? ` · keeps as ${t.keeps_as.replace('_', ' ')}` : ''}</footer>
          </button>
        ))}
      </div>
      {(inbox.data?.length ?? 0) > 0 && (
        <>
          <h2 className="wk-h">Waiting on someone</h2>
          <div className="nb-well wk-lines" data-testid="ws-inbox">
            {inbox.data!.map((t) => (
              <Link key={t.id} to="/p/$project/work/$notebookId" params={{ project: slug, notebookId: t.notebook_id }}>
                <Who name={t.assignee} /><span className="nb-sp">{t.body}</span><span className="nb-faint">{t.notebook_title}</span>
              </Link>
            ))}
          </div>
        </>
      )}
    </div>
  )
}

/** An output's history: every version, what changed and why, with a way back to any earlier one. */
function HistoryPanel({ output, onRevert }: { output: Output; onRevert: (to: number) => void }) {
  const versions = useVersions(output.id, output.head_version, true)
  return (
    <div className="nb-well wk-lines" style={{ marginBottom: 12 }} data-testid="ws-history">
      {(versions.data ?? []).map((v) => (
        <div key={v.n}>
          <span className="wk-ver">v{v.n}</span>
          <span className="nb-sp">{v.change ?? 'updated'}<small>{[v.by ?? (v.by_kind === 'run' ? 'from a run' : v.by_kind), v.cause, fmtTime(v.created_at)].filter(Boolean).join(' · ')}</small></span>
          {v.head ? <span className="nb-faint">current</span> : <button className="nb-linkbtn" onClick={() => onRevert(v.n)} data-testid="ws-undo">Back to this</button>}
        </div>
      ))}
    </div>
  )
}

function Question({ t, onAnswer, onReassign, where }: { t: Thread; onAnswer: (a: string, remember?: boolean) => void; onReassign: (who: string) => void; where?: string }) {
  const [own, setOwn] = useState('')
  const free = t.action !== 'apply_cell' // a change can only be applied or discarded
  const [remember, setRemember] = useState(true)
  const give = (a: string) => onAnswer(a, free ? remember : undefined)
  return (
    <div className="nb-card wk-q" data-tone="need" data-testid="ws-question">
      <div className="nb-row nb-faint"><Who name={t.assignee} /><span>for <b>{t.assignee ?? 'anyone'}</b>{where ? ` · on ${where}` : ''}</span><span className="nb-sp" />
        <button className="nb-linkbtn" onClick={() => { const who = window.prompt('Hand this question to', t.assignee ?? ''); if (who?.trim()) onReassign(who.trim()) }}>Reassign</button></div>
      <p>{t.body}</p>
      <div className="nb-row">{t.options.map((o, i) => <button key={o} className="gl-btn" data-size="sm" data-variant={i === 0 ? 'primary' : 'ghost'} onClick={() => give(o)} data-testid="ws-answer">{o}</button>)}</div>
      {free && (
        <form onSubmit={(e) => { e.preventDefault(); if (own.trim()) give(own.trim()) }}>
          <input className="nb-input" value={own} onChange={(e) => setOwn(e.target.value)} placeholder="Or answer in your own words…" />
          <label className="wk-remember" title="The answer is kept as a project decision, so no bot asks this again">
            <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} data-testid="ws-remember" />Remember this for the project
          </label>
        </form>
      )}
    </div>
  )
}

function Workspace({ id, items }: { id: string; items: NotebookListItem[] }) {
  const { pid, slug, project } = useProjectCtx()
  const me = myName()
  const ws = useWorkspace(id, me)
  const act = useWorkspaceActions(id, pid, me)
  // what the work used and learned; the query fails on an engine without bots, and then there is simply nothing to show
  const learnedQ = useLearned(id)
  const learned = learnedQ.isError ? undefined : learnedQ.data
  const refreshLearned = useBotsRefresh()
  const caps = useCapabilities()
  const ai = caps.data?.ai.available ?? false
  const [tab, setTab] = useState('overview')
  const [phaseId, setPhaseId] = useState<string | null>(null)
  const [history, setHistory] = useState(false)
  const [side, setSide] = useState<'needs' | 'activity' | 'learned'>('needs')
  const [steer, setSteer] = useState('')
  const [target, setTarget] = useState<'job' | 'tab' | 'next'>('job')
  const [msg, setMsg] = useState<string | null>(null)
  const v: WorkspaceView | undefined = ws.data

  const phase = v?.phases.find((p) => p.id === phaseId) ?? v?.phases[v.phases.length - 1]
  const outputs = useMemo(() => (v?.outputs ?? []).filter((o) => !phase || o.phase_id === phase.id || (o.phase_id === null && phase.n === 1)), [v, phase])
  const current = outputs.find((o) => o.id === tab)
  const byId = useMemo(() => new Map((v?.outputs ?? []).map((o) => [o.id, o])), [v])
  // opening a tab is looking at it: the dot goes away for you, not for anyone else
  useEffect(() => { if (current?.changed) act.seen.mutate(current.id) }, [current?.id, current?.head_version]) // eslint-disable-line react-hooks/exhaustive-deps
  // the left list shows each work's state: refresh it when this one's state moves
  const status = v?.notebook.status
  useEffect(() => { if (status) { act.refresh(); refreshLearned() } }, [status]) // eslint-disable-line react-hooks/exhaustive-deps

  const fail = (e: unknown) => setMsg(errorMessage(e))
  const run = () => act.run.mutate(undefined, { onError: fail })
  const left = <LeftPanel items={items} active={id} slug={slug} view={v} onRun={run} onStop={() => v?.notebook.active_run_id && act.cancel.mutate(v.notebook.active_run_id, { onError: fail })} />

  if (ws.isError) return <>{left}<div className="wk-main"><p className="nb-err">{errorMessage(ws.error)}</p></div></>
  if (!v) return <>{left}<div className="wk-main"><p className="nb-faint">Loading…</p></div></>

  const nb = v.notebook
  const running = !!nb.active_run_id
  const questions = v.threads.filter((t) => t.kind === 'question' && t.state === 'open')
  const notes = v.threads.filter((t) => t.kind === 'note' && (t.state === 'open' || t.state === 'applying'))
  const answer = (t: Thread) => (a: string, remember?: boolean) => act.answer.mutate({ threadId: t.id, answer: a, remember }, { onError: fail, onSettled: refreshLearned })
  const used = learned?.used ?? []
  const waiting = (learned?.proposals ?? []).filter((p) => p.state === 'proposed').length
  const remember = async (o: Output) => {
    setMsg(null)
    try {
      const made = await botsApi.rememberOutput(o.id, me)
      refreshLearned()
      setSide('learned')
      if (made.length === 0) setMsg(`Nothing new to remember from ${o.title}: it is already known or proposed.`)
    } catch (e) { fail(e) }
  }
  const reassign = (t: Thread) => (who: string) => act.reassign.mutate({ threadId: t.id, assignee: who })

  const send = async () => {
    const body = steer.trim()
    if (!body) return
    setMsg(null)
    try {
      const res = target === 'next'
        ? await act.phase.mutateAsync({ request: body, apply: ai })
        : await act.note.mutateAsync({ body, output_id: target === 'tab' && current ? current.id : null, apply: ai })
      setSteer('')
      if (target === 'next') { setPhaseId(null); setTab('overview'); setTarget('job') }
      if (res.agent && !res.agent.run_id) setMsg(`Saved. The agent did not act on it: ${res.agent.reason}`)
      else if (!ai) setMsg('Saved as a note. No AI is configured, so nothing will act on it by itself.')
    } catch (e) { fail(e) }
  }

  return (
    <>
      {left}
      <div className="wk-main" data-testid="ws-workspace" data-status={nb.status}>
        <nav className="nb-crumb">
          <Link to="/p/$project" params={{ project: slug }}>{project.name}</Link><span className="nb-sl">›</span>
          <Link to="/p/$project/work" params={{ project: slug }}>Work</Link><span className="nb-sl">›</span><b>{nb.title}</b>
        </nav>
        <div className="wk-titlerow">
          <h1 className="nb-title">{nb.title}</h1>
          <div className="nb-acts">
            <Link className="gl-btn" data-variant="ghost" to="/p/$project/notebooks/$notebookId" params={{ project: slug, notebookId: id }} title="Keep this as a check, a test suite or a workflow">Keep…</Link>
          </div>
        </div>
        <div className="nb-status">
          <span className="nb-by"><Who name={nb.created_by} /><b>{nb.created_by ?? 'someone'}</b> started it</span>
          {learned?.bot && (
            <span>· <Link className="nb-by wk-botby" to="/p/$project/bots/$botId" params={{ project: slug, botId: learned.bot.id }} title={learned.bot.role} data-testid="ws-bot">
              <BotTile bot={learned.bot} /><b>{learned.bot.name}</b> is on it</Link></span>
          )}
          <span>· <span className="nb-dot" data-s={stateOf(v).s} /><b>{stateOf(v).text}</b></span>
          <span>· {plural(v.outputs.length, 'output')}{v.cell_count > 0 ? ` from ${plural(v.cell_count, 'step')}` : ''}</span>
          {questions.length > 0 && <span className="nb-chip" data-tone="warn">{plural(questions.length, 'question')} waiting</span>}
        </div>
        <div className="wk-phases" data-testid="ws-phases">
          <div className="gl-seg" data-size="sm" role="radiogroup" aria-label="Phases">
            {v.phases.map((p) => (
              <button key={p.id} role="radio" aria-checked={p.id === phase?.id} onClick={() => { setPhaseId(p.id); setTab('overview') }} title={p.request}>
                <i>{p.n}</i><span>{p.request}</span>
              </button>
            ))}
          </div>
          <button className="nb-linkbtn" onClick={() => setTarget('next')}>+ Next request</button>
          {used.length > 0 && (
            <button className="nb-chip wk-used" onClick={() => setSide('learned')} title="See what it used" data-testid="ws-used">Used {plural(used.length, 'thing')} it already knew</button>
          )}
        </div>

        <section className="wk-ws" aria-label="Outputs">
          <div className="nb-ws-head" role="tablist">
            <button role="tab" className="nb-ws-tab" aria-selected={!current} onClick={() => { setTab('overview'); setHistory(false) }} data-testid="ws-tab" data-tab="overview"><LayoutDashboard />Overview</button>
            {outputs.map((o) => {
              const I = ICON[o.type]
              return (
                <button key={o.id} role="tab" className="nb-ws-tab" aria-selected={current?.id === o.id} onClick={() => { setTab(o.id); setHistory(false) }} data-testid="ws-tab" data-tab={o.type}>
                  <I />{o.title}
                  {o.stale && <AlertTriangle style={{ color: 'var(--warning)', opacity: 1 }} />}
                  {o.open_questions > 0 ? <span className="wk-dot" data-need="" title="Waiting on someone" /> : o.changed ? <span className="wk-dot" title="Changed since you looked" /> : null}
                </button>
              )
            })}
          </div>
          <div className="nb-ws-body" role="tabpanel">
            {!current && (
              <div data-testid="ws-overview">
                {outputs.length === 0 && (
                  <p className="wk-empty">
                    {v.cell_count === 0 ? 'This work has no steps yet.' : 'This phase has no outputs yet.'}{' '}
                    <Link className="nb-linkbtn" to="/p/$project/notebooks/$notebookId" params={{ project: slug, notebookId: id }}>Add steps</Link>
                    {ai ? ', or say what you want below.' : '.'}
                  </p>
                )}
                <div className="wk-outs">
                  {outputs.map((o) => {
                    const s = summaryOf(o); const I = ICON[o.type]
                    return (
                      <button key={o.id} className="wk-out" onClick={() => setTab(o.id)} data-testid="ws-card" data-status={o.status}>
                        <span className="wk-out-t"><I /><span>{o.title}</span>
                          {o.open_questions > 0 ? <span className="nb-st" data-tone="wait">needs you</span> : o.stale ? <span className="nb-st" data-tone="wait">stale</span>
                            : o.status === 'failed' ? <span className="nb-st" data-tone="bad">failed</span> : o.changed ? <span className="wk-dot" title="Changed since you looked" /> : null}</span>
                        {s.big ? <span className="nb-count"><b>{s.big}</b>{s.small}</span> : <p>{s.small}</p>}
                        <footer>{o.head_version ? `v${o.head_version} · ${o.change ?? ''}` : 'not run yet'}</footer>
                      </button>
                    )
                  })}
                </div>
                {outputs.some((o) => o.sources.length > 0) && (
                  <>
                    <h2 className="wk-h">What depends on what</h2>
                    <div className="nb-well wk-lines">
                      {outputs.flatMap((o) => o.sources.map((s) => (
                        <div key={o.id + s.output_id}>
                          <span>{s.title}</span><span className="wk-ver">v{s.head_version}</span><span className="nb-faint">→</span>
                          <span className="nb-sp">{o.title}</span>
                          {s.stale ? <span className="nb-st" data-tone="wait">built on v{s.version} · stale</span> : <span className="wk-ver">built on v{s.version}</span>}
                          <button className="nb-linkbtn" onClick={() => setTab(o.id)}>Open</button>
                        </div>
                      )))}
                    </div>
                  </>
                )}
              </div>
            )}

            {current && (
              <div data-testid="ws-panel" data-type={current.type}>
                <div className="wk-sub">
                  <span className="nb-ws-k">{current.type} · {current.title}</span>
                  <span className="wk-ver">v{current.head_version}</span>
                  {current.change && <span>{current.change}</span>}
                  {current.sources.map((s) => <span key={s.output_id} className="nb-pill">from {s.title} v{s.version}</span>)}
                  <span className="nb-sp" />
                  {current.head_version > 0 && <span className="nb-faint">{fmtTime(current.updated_at)}</span>}
                  {current.head_version > 0 && <button className="gl-btn" data-size="sm" data-variant="ghost" onClick={() => setHistory(!history)} data-testid="ws-history-btn"><History size={12} />History</button>}
                  {current.head_version > 0 && REMEMBERS.includes(current.type) && (
                    <button className="gl-btn" data-size="sm" data-variant="ghost" onClick={() => void remember(current)} title="Propose what this output says as project knowledge" data-testid="ws-remember-output"><BookmarkPlus size={12} />Remember</button>
                  )}
                </div>
                {current.stale && (
                  <div className="nb-card nb-row" data-tone="need" style={{ marginBottom: 12 }}>
                    <span className="nb-sp">Built before {current.sources.filter((s) => s.stale).map((s) => `${s.title} moved to v${s.head_version}`).join(', ') || 'an earlier step was edited'}.</span>
                    <button className="gl-btn" data-size="sm" onClick={run} disabled={running}>Rebuild</button>
                  </div>
                )}
                {history && <HistoryPanel output={current} onRevert={(to) => act.revert.mutate({ outputId: current.id, to }, { onError: fail })} />}
                {questions.filter((t) => t.output_id === current.id && !t.item_key).map((t) => <div key={t.id} style={{ marginBottom: 12 }}><Question t={t} onAnswer={answer(t)} onReassign={reassign(t)} /></div>)}
                {notes.filter((t) => t.output_id === current.id).map((t) => (
                  <div key={t.id} className="nb-card nb-row" style={{ marginBottom: 12 }}><Who name={t.by} /><span className="nb-sp">{t.body}</span><span className="nb-faint">{t.state === 'applying' ? 'Applying…' : t.answer ?? 'saved'}</span></div>
                ))}
                <OutputBody output={current} slot={(key) => questions.filter((t) => t.output_id === current.id && t.item_key === key)
                  .map((t) => <div key={t.id} className="wk-slot"><Question t={t} onAnswer={answer(t)} onReassign={reassign(t)} /></div>)} />
              </div>
            )}
          </div>
        </section>

        {msg && <div className="nb-card wk-msg" onClick={() => setMsg(null)} data-testid="ws-msg">{msg}</div>}
        <form className="nb-composer wk-steer" onSubmit={(e) => { e.preventDefault(); void send() }}>
          <input value={steer} onChange={(e) => setSteer(e.target.value)} data-testid="ws-steer"
            placeholder={target === 'next' ? 'The next request: it opens a new phase…' : target === 'tab' && current ? `A note on ${current.title}…` : 'Steer the whole job…'} />
          <select value={target} onChange={(e) => setTarget(e.target.value as typeof target)} aria-label="What this is about">
            <option value="job">Whole job</option>
            {current && <option value="tab">This tab</option>}
            <option value="next">Next request</option>
          </select>
          <button className="wk-send" disabled={!steer.trim() || act.note.isPending || act.phase.isPending}>✦ {target === 'next' ? 'Start' : 'Steer'} <span className="nb-kbd">↵</span></button>
        </form>
      </div>

      <section className="nb-ws wk-side" aria-label="Needs you, activity and what was learned" data-testid="ws-activity">
        <div className="nb-ws-head" role="tablist">
          <button role="tab" className="nb-ws-tab" aria-selected={side === 'needs'} onClick={() => setSide('needs')}>Needs you{questions.length > 0 && <span className="wk-dot" data-need="" />}</button>
          <button role="tab" className="nb-ws-tab" aria-selected={side === 'activity'} onClick={() => setSide('activity')}>Activity</button>
          <button role="tab" className="nb-ws-tab" aria-selected={side === 'learned'} onClick={() => setSide('learned')} data-testid="ws-learned-tab">Learned{waiting > 0 && <span className="wk-dot" data-need="" />}</button>
        </div>
        <div className="nb-ws-body" role="tabpanel">
          {side === 'needs' && (
            <>
              {questions.length === 0 && <p className="wk-empty">Nothing is waiting on anyone.</p>}
              {questions.map((t) => <Question key={t.id} t={t} where={t.output_id ? byId.get(t.output_id)?.title : undefined} onAnswer={answer(t)} onReassign={reassign(t)} />)}
              {questions.length > 0 && <h2 className="wk-h">Latest</h2>}
              {questions.length > 0 && <Trail view={v} running={running} limit={6} />}
            </>
          )}
          {side === 'activity' && <Trail view={v} running={running} />}
          {side === 'learned' && <LearnedPanel learned={learned} me={me} slug={slug} />}
        </div>
      </section>
    </>
  )
}

function Trail({ view, running, limit }: { view: WorkspaceView; running: boolean; limit?: number }) {
  const events = limit ? view.events.slice(0, limit) : view.events
  return (
    <div className="wk-trail">
      {running && <div><span className="nb-dot" data-s="running" /><span>Working<small>a run is in progress</small></span><time>now</time></div>}
      {events.map((e) => (
        <div key={e.id} data-kind={e.kind}>
          <span className="nb-dot" data-s={e.kind === 'question' ? 'needs_you' : e.kind === 'answer' ? 'done' : undefined} />
          <span>{e.text}{e.detail && <small>{e.detail}</small>}</span><time>{fmtTime(e.at)}</time>
        </div>
      ))}
      {events.length === 0 && !running && <p className="wk-empty">Nothing has happened yet.</p>}
    </div>
  )
}

export function WorkPage({ notebookId }: { notebookId?: string }) {
  const { pid, slug } = useProjectCtx()
  const list = useNotebooks(pid)
  const items = list.data ?? []
  return (
    <div className="nb-scroll nb-fixed glass-page" data-testid="work-page">
      <div className="nb-wrap">
        <div className="wk-grid" data-new={notebookId ? undefined : ''}>
          {notebookId ? <Workspace key={notebookId} id={notebookId} items={items} /> : <><LeftPanel items={items} slug={slug} /><NewWork /></>}
        </div>
      </div>
    </div>
  )
}
