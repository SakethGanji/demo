/**
 * `/p/$project/bots`: who works in this project. One line per bot (what it is on, what it waits for), the questions
 * waiting on people, and a box that asks what the project already knows without running anything.
 */
import { useState } from 'react'
import { Link, useNavigate } from '@tanstack/react-router'
import { errorMessage } from '@/shared/api/http'
import { useProjectCtx } from '@/features/project/ProjectContext'
import { useNotebooks } from '@/features/notebook/hooks'
import { myName } from '@/features/notebook/lib/identity'
import { plural } from '@/features/notebook/lib/cells'
import { useInbox } from '@/features/workspace/api'
import { botsApi, useBotAct, useBots } from './api'
import { BotAvatar, BotFrame } from './BotBits'
import { AskPanel } from './AskPanel'
import { botState, workSearch } from './botLib'
import type { Bot, BotRow } from './types'

/** All work in the project by state: the same list as the Work screen's left panel, so the two read as one place. */
function RosterLeftPanel({ slug, pid }: { slug: string; pid: string }) {
  const nav = useNavigate()
  const items = useNotebooks(pid).data ?? []
  const groups = ([['Needs you', 'needs_you'], ['Running', 'running'], ['Failed', 'failed'], ['Done', 'done'], ['Not started', 'idle']] as const)
    .map(([label, s]) => [label, items.filter((n) => n.status === s)] as const).filter(([, list]) => list.length > 0)
  return (
    <aside className="nb-outline" data-testid="roster-sidebar">
      <Link className="gl-btn wk-new" data-variant="ghost" to="/p/$project/work" params={{ project: slug }}>+ New work</Link>
      {groups.map(([label, list]) => (
        <div key={label} className="nb-ol wk-ol">
          <h6>{label}<span>{list.length}</span></h6>
          <ol>
            {list.map((n) => (
              <li key={n.id}><button onClick={() => void nav({ to: '/p/$project/work/$notebookId', params: { project: slug, notebookId: n.id } })}>
                <span className="nb-dot" data-s={n.status} /><span className="nb-ot">{n.title}</span><small>{n.cell_count}</small>
              </button></li>
            ))}
          </ol>
        </div>
      ))}
    </aside>
  )
}

function RosterNewBot({ pid, onDone }: { pid: string; onDone: (bot?: Bot) => void }) {
  const act = useBotAct()
  const [name, setName] = useState('')
  const [role, setRole] = useState('')
  const [instructions, setInstructions] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const create = () => {
    if (!name.trim()) return
    setErr(null)
    act.mutate(() => botsApi.create(pid, { name: name.trim(), role: role.trim(), instructions: instructions.trim(), by: myName() }), {
      onSuccess: (b) => onDone(b as Bot), onError: (e) => setErr(errorMessage(e)),
    })
  }
  return (
    <form className="nb-draft bt-form" onSubmit={(e) => { e.preventDefault(); create() }} data-testid="roster-new-form">
      <div className="bt-form-row">
        <label className="nb-field">Name<input className="nb-input" autoFocus value={name} onChange={(e) => setName(e.target.value)} placeholder="Billing checker" data-testid="roster-new-name" /></label>
        <label className="nb-field">Role<input className="nb-input" value={role} onChange={(e) => setRole(e.target.value)} placeholder="Checks invoices against the ledger" /></label>
      </div>
      <label className="nb-field">Instructions<textarea className="nb-textarea bt-text" rows={3} value={instructions} onChange={(e) => setInstructions(e.target.value)} placeholder="How it should work, what to be careful with, when to ask." /></label>
      {err && <p className="nb-err">{err}</p>}
      <div className="nb-row">
        <button className="gl-btn" data-size="sm" data-variant="primary" disabled={!name.trim() || act.isPending}>Create bot</button>
        <button type="button" className="gl-btn" data-size="sm" data-variant="ghost" onClick={() => onDone()}>Cancel</button>
      </div>
    </form>
  )
}

function RosterRow({ b, slug }: { b: BotRow; slug: string }) {
  const nav = useNavigate()
  const st = botState(b)
  const w = b.current
  const on = b.status === 'working' || b.status === 'needs_you'
  return (
    <div className="bt-bot" role="link" tabIndex={0} data-testid="roster-bot" data-state={b.state}
      onClick={() => void nav({ to: '/p/$project/bots/$botId', params: { project: slug, botId: b.id }, search: {} })}
      onKeyDown={(e) => { if (e.key === 'Enter' && e.target === e.currentTarget) void nav({ to: '/p/$project/bots/$botId', params: { project: slug, botId: b.id }, search: {} }) }}>
      <BotAvatar bot={b} />
      <span className="bt-bot-n"><b>{b.name}</b><small>{b.role}</small></span>
      <span className="bt-bot-s"><span className="nb-dot" data-s={st.s} />{st.text}</span>
      <span className="bt-bot-w">
        {w ? <><span>{on ? '' : 'Last: '}{w.title}</span>{w.progress && <small>{w.progress}</small>}</> : <small>No work yet</small>}
      </span>
      {b.open_questions > 0 ? <span className="nb-chip" data-tone="warn">{plural(b.open_questions, 'question')}</span> : <span />}
      <span className="bt-counts">{plural(b.counts.skills, 'skill')} · {b.counts.knows} known · {plural(b.counts.routines, 'routine')}</span>
      <Link className="gl-btn" data-size="sm" data-variant="ghost" to="/p/$project/work" params={{ project: slug }} search={workSearch(b.id)} onClick={(e) => e.stopPropagation()} data-testid="roster-hand-over">Hand over work</Link>
    </div>
  )
}

export function RosterPage() {
  const { pid, slug, project } = useProjectCtx()
  const nav = useNavigate()
  const bots = useBots(pid)
  const inbox = useInbox(pid)
  const [adding, setAdding] = useState(false)
  const list = bots.data ?? []
  const waiting = inbox.data ?? []
  const working = list.filter((b) => b.state === 'active' && b.status === 'working').length
  const needs = list.filter((b) => b.state === 'active' && b.status === 'needs_you').length
  return (
    <BotFrame testId="roster-page" left={<RosterLeftPanel slug={slug} pid={pid} />}>
      <nav className="nb-crumb">
        <Link to="/p/$project" params={{ project: slug }}>{project.name}</Link><span className="nb-sl">›</span><b>Bots</b>
      </nav>
      <div className="wk-titlerow">
        <h1 className="nb-title">Bots</h1>
        <div className="nb-acts">
          <div className="gl-seg" role="radiogroup" aria-label="Bots or knowledge">
            <button role="radio" aria-checked="true">Bots</button>
            <button role="radio" aria-checked="false" onClick={() => void nav({ to: '/p/$project/bots/knowledge', params: { project: slug }, search: {} })} data-testid="roster-to-knowledge">Knowledge</button>
          </div>
          <button className="gl-btn" data-variant="ghost" onClick={() => setAdding(true)} disabled={adding} data-testid="roster-new">+ New bot</button>
        </div>
      </div>
      <div className="nb-status">
        <span><b>{plural(list.length, 'bot')}</b></span>
        <span>· {working} working</span>
        <span>· {needs} waiting on someone</span>
        {waiting.length > 0 && <span className="nb-chip" data-tone="warn">{plural(waiting.length, 'question')} waiting</span>}
      </div>

      <section className="wk-ws bt-ws bt-ws-plain" aria-label="Bots">
        <div className="nb-ws-body">
          {adding && <RosterNewBot pid={pid} onDone={(b) => { setAdding(false); if (b) void nav({ to: '/p/$project/bots/$botId', params: { project: slug, botId: b.id }, search: { tab: 'settings' } }) }} />}
          {bots.isError && <p className="nb-err">{errorMessage(bots.error)}</p>}
          {bots.isSuccess && list.length === 0 && !adding && (
            <p className="wk-empty">No bots yet. <button className="nb-linkbtn" onClick={() => setAdding(true)}>Add one</button> and hand it its first work.</p>
          )}
          {list.length > 0 && <div className="nb-well bt-bots" data-testid="roster-bots">{list.map((b) => <RosterRow key={b.id} b={b} slug={slug} />)}</div>}

          <h2 className="wk-h">Needs you{waiting.length > 0 ? ` · ${waiting.length}` : ''}</h2>
          {waiting.length === 0
            ? <p className="bt-none">Nothing is waiting on anyone.</p>
            : (
              <div className="nb-well wk-lines" data-testid="roster-inbox">
                {waiting.map((t) => (
                  <Link key={t.id} to="/p/$project/work/$notebookId" params={{ project: slug, notebookId: t.notebook_id }}>
                    <span className="nb-dot" data-s="needs_you" />
                    <span className="nb-sp bt-clip">{t.body}</span>
                    <span className="bt-from">{t.notebook_title}</span>
                    <span className="nb-faint bt-for">for {t.assignee ?? 'anyone'}</span>
                  </Link>
                ))}
              </div>
            )}

          <h2 className="wk-h">Ask this project</h2>
          <AskPanel project={pid} />
        </div>
      </section>
    </BotFrame>
  )
}
