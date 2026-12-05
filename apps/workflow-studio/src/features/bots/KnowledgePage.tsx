/**
 * `/p/$project/bots/knowledge`: what the project knows. Subjects, states and bots on the left (the filters live in
 * the URL), the entries in the middle with what is waiting for a person first, and on the right either Ask or the
 * selected entry with its history. Built from the Work screen's pieces (nb-*, gl-*, wk-*).
 */
import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useSearch } from '@tanstack/react-router'
import { Plus, Search } from 'lucide-react'
import { errorMessage } from '@/shared/api/http'
import { useProjectCtx } from '@/features/project/ProjectContext'
import { myName } from '@/features/notebook/lib/identity'
import { botsApi, useBotAct, useBots, useEntries } from './api'
import { AskPanel } from './AskPanel'
import { KnowledgeEntry } from './KnowledgeEntry'
import { BotTile, OriginMark, StatePill } from './KnowledgeMarks'
import { STATES, SUBJECTS, dayText, usedText } from './known'
import type { Entry, EntryState, Subject } from './types'
import '@/features/notebook/notebook.css'
import '@/features/workspace/work.css'
import './known.css'

interface Filters { subject?: string; state?: string; bot?: string; q?: string }

function Line({ e, slug, cur, onOpen, children }: { e: Entry; slug: string; cur: boolean; onOpen: () => void; children?: React.ReactNode }) {
  return (
    <div className="kn-line" role="button" tabIndex={0} aria-current={cur || undefined} data-state={e.state} data-testid="kn-line"
      onClick={onOpen} onKeyDown={(ev) => { if (ev.target === ev.currentTarget && (ev.key === 'Enter' || ev.key === ' ')) { ev.preventDefault(); onOpen() } }}>
      <div className="kn-line-b">
        <span className="kn-line-t"><b>{e.title}</b>
          {e.state !== 'current' && e.state !== 'proposed' && <StatePill state={e.state} />}
          {e.origin === 'outside' && <span className="nb-st" data-tone="wait">outside content</span>}</span>
        <p>{e.text}</p>
        <span className="kn-meta" onClick={(ev) => ev.stopPropagation()}>
          <OriginMark origin={e.origin} />
          {e.from_work_id && <span>from <Link to="/p/$project/work/$notebookId" params={{ project: slug, notebookId: e.from_work_id }}>{e.from_work_title ?? 'a work'}</Link></span>}
          {e.bot_name && <span>{e.bot_name}</span>}
          {e.state !== 'proposed' && <span>{e.checked_at ? `checked ${dayText(e.checked_at)}` : 'never checked'}</span>}
          {e.state !== 'proposed' && <span>{usedText(e.uses)}</span>}
        </span>
      </div>
      {children && <div className="kn-line-a" onClick={(ev) => ev.stopPropagation()}>{children}</div>}
    </div>
  )
}

function AddForm({ pid, me, subject, onDone }: { pid: string; me: string; subject?: Subject; onDone: (e?: Entry) => void }) {
  const act = useBotAct()
  const [f, setF] = useState({ subject: subject ?? ('site' as Subject), title: '', text: '' })
  const [err, setErr] = useState<string | null>(null)
  const ok = !!f.title.trim() && !!f.text.trim()
  const save = () => act.mutate(
    () => botsApi.addEntry(pid, { subject: f.subject, kind: f.subject === 'decision' ? 'decision' : 'fact', title: f.title.trim(), text: f.text.trim(), by: me }),
    { onSuccess: (e) => onDone(e as Entry), onError: (e) => setErr(errorMessage(e)) },
  )
  return (
    <form className="nb-draft kn-add" onSubmit={(e) => { e.preventDefault(); if (ok) save() }} data-testid="kn-add-form">
      <div className="kn-add-row">
        <label className="nb-field">Subject
          <select className="nb-select" value={f.subject} onChange={(e) => setF({ ...f, subject: e.target.value as Subject })}>{SUBJECTS.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}</select>
        </label>
        <label className="nb-field">Title<input className="nb-input" autoFocus value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} placeholder="/account needs a login" data-testid="kn-add-title" /></label>
      </div>
      <label className="nb-field">What is known<textarea className="nb-textarea kn-text" rows={2} value={f.text} onChange={(e) => setF({ ...f, text: e.target.value })} placeholder="One or two sentences a colleague could act on." data-testid="kn-add-text" /></label>
      <div className="nb-row">
        <button className="gl-btn" data-size="sm" data-variant="primary" disabled={!ok || act.isPending} data-testid="kn-add-save">Add</button>
        <button type="button" className="gl-btn" data-size="sm" data-variant="ghost" onClick={() => onDone()}>Cancel</button>
        <span className="nb-faint">Added as from a person, current, checked today.</span>
        {err && <span className="nb-err">{err}</span>}
      </div>
    </form>
  )
}

export function KnowledgePage() {
  const { pid, slug, project } = useProjectCtx()
  const me = myName()
  const nav = useNavigate()
  const raw = useSearch({ strict: false }) as Filters
  const filters = useMemo(() => {
    const f: { subject?: Subject; state?: string; bot?: string; q?: string } = {}
    if (raw.subject) f.subject = raw.subject as Subject
    if (raw.state) f.state = raw.state
    if (raw.bot) f.bot = raw.bot
    if (raw.q) f.q = raw.q
    return f
  }, [raw.subject, raw.state, raw.bot, raw.q])
  const set = (patch: Filters) => void nav({ to: '/p/$project/bots/knowledge', params: { project: slug }, search: { ...filters, ...patch }, replace: true })

  const [text, setText] = useState(raw.q ?? '')
  // the search is server-side: the URL (and so the query) follows the box after a short pause
  useEffect(() => {
    const q = text.trim()
    if (q === (raw.q ?? '')) return
    const t = window.setTimeout(() => set({ q: q || undefined }), 250)
    return () => window.clearTimeout(t)
  }, [text]) // eslint-disable-line react-hooks/exhaustive-deps

  const all = useEntries(pid)
  const forgotten = useEntries(pid, { state: 'forgotten' })
  const list = useEntries(pid, filters)
  const bots = useBots(pid)
  const act = useBotAct()
  const [sel, setSel] = useState<string | null>(null)
  const [side, setSide] = useState<'ask' | 'entry'>('ask')
  const [adding, setAdding] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)

  const everything = all.data ?? []
  const count = (f: (e: Entry) => boolean) => everything.filter(f).length
  const live = (e: Entry) => e.state !== 'forgotten'
  const stateCount = (s: EntryState) => (s === 'forgotten' ? forgotten.data?.length ?? 0 : count((e) => e.state === s))

  const items = list.data ?? []
  const proposed = items.filter((e) => e.state === 'proposed')
  const rest = items.filter((e) => e.state !== 'proposed')
  const groups = SUBJECTS.map((s) => ({ ...s, list: rest.filter((e) => e.subject === s.key) })).filter((g) => g.list.length > 0)
  const stray = rest.filter((e) => !SUBJECTS.some((s) => s.key === e.subject))
  const selected = sel ? items.find((e) => e.id === sel) ?? everything.find((e) => e.id === sel) ?? forgotten.data?.find((e) => e.id === sel) : undefined
  const open = (e: Entry) => { setSel(e.id); setSide('entry') }
  const decide = (e: Entry, a: 'keep' | 'discard') => { setMsg(null); act.mutate(() => botsApi.entryAct(e.id, a, me), { onError: (x) => setMsg(errorMessage(x)) }) }
  const filtered = Object.keys(filters).length > 0
  const botName = (id: string) => bots.data?.find((b) => b.id === id)?.name ?? 'this bot'

  return (
    <div className="nb-scroll nb-fixed glass-page" data-testid="knowledge-page">
      <div className="nb-wrap">
        <div className="wk-grid kn-grid">
          <aside className="nb-outline" data-testid="kn-sidebar">
            <div className="nb-ol wk-ol kn-ol">
              <h6>Subject</h6>
              <ol>
                <li><button className={!filters.subject ? 'nb-cur' : undefined} onClick={() => set({ subject: undefined })}><span className="nb-ot">All</span><small>{count(live)}</small></button></li>
                {SUBJECTS.map((s) => (
                  <li key={s.key}><button className={filters.subject === s.key ? 'nb-cur' : undefined} onClick={() => set({ subject: filters.subject === s.key ? undefined : s.key })} data-testid="kn-subject" data-subject={s.key}>
                    <span className="nb-ot">{s.label}</span><small>{count((e) => live(e) && e.subject === s.key)}</small>
                  </button></li>
                ))}
              </ol>
            </div>
            <div className="nb-ol wk-ol">
              <h6>State</h6>
              <ol>
                {STATES.map((s) => (
                  <li key={s.key}><button className={filters.state === s.key ? 'nb-cur' : undefined} onClick={() => set({ state: filters.state === s.key ? undefined : s.key })} data-testid="kn-state" data-state={s.key}>
                    <span className="nb-dot" data-s={s.dot} /><span className="nb-ot">{s.label}</span><small>{stateCount(s.key)}</small>
                  </button></li>
                ))}
              </ol>
            </div>
            {(bots.data?.length ?? 0) > 0 && (
              <div className="nb-ol wk-ol kn-olb">
                <h6>Added by</h6>
                <ol>
                  {bots.data!.map((b) => (
                    <li key={b.id}><button className={filters.bot === b.id ? 'nb-cur' : undefined} onClick={() => set({ bot: filters.bot === b.id ? undefined : b.id })} data-testid="kn-bot">
                      <BotTile bot={b} /><span className="nb-ot">{b.name}</span><small>{count((e) => live(e) && e.bot_id === b.id)}</small>
                    </button></li>
                  ))}
                </ol>
              </div>
            )}
          </aside>

          <div className="wk-main kn-main">
            <nav className="nb-crumb">
              <Link to="/p/$project" params={{ project: slug }}>{project.name}</Link><span className="nb-sl">›</span>
              <Link to="/p/$project/bots" params={{ project: slug }}>Bots</Link><span className="nb-sl">›</span><b>Knowledge</b>
            </nav>
            <div className="wk-titlerow">
              <h1 className="nb-title">Knowledge</h1>
              <div className="nb-acts">
                <div className="gl-seg" role="radiogroup" aria-label="Bots or knowledge">
                  <button role="radio" aria-checked={false} onClick={() => void nav({ to: '/p/$project/bots', params: { project: slug } })}>Bots</button>
                  <button role="radio" aria-checked>Knowledge</button>
                </div>
                <button className="gl-btn" data-variant="ghost" onClick={() => setAdding(true)} data-testid="kn-add"><Plus size={13} />Add</button>
              </div>
            </div>
            <p className="kn-lede">What this project knows, where each thing came from, and when it was last checked.</p>

            <label className="kn-search">
              <Search />
              <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Search what is known…" aria-label="Search what is known" data-testid="kn-search" />
              {filtered && <button type="button" className="nb-linkbtn" onClick={() => { setText(''); void nav({ to: '/p/$project/bots/knowledge', params: { project: slug }, search: {}, replace: true }) }}>Clear filters</button>}
              <span className="nb-faint">{list.isFetching && !list.data ? 'Loading…' : `${items.length} ${items.length === 1 ? 'entry' : 'entries'}`}</span>
            </label>

            <div className="kn-scroll">
              {adding && <AddForm pid={pid} me={me} subject={filters.subject} onDone={(e) => { setAdding(false); if (e) open(e) }} />}
              {list.isError && <p className="nb-err">{errorMessage(list.error)}</p>}
              {msg && <p className="nb-err">{msg}</p>}

              {proposed.length > 0 && (
                <section data-testid="kn-waiting">
                  <div className="nb-well kn-well" data-tone="need">
                    <div className="nb-wh"><span className="nb-wh-t">Waiting for you ({proposed.length})</span><span className="nb-wh-s">Proposed in a work. Nothing uses these until you keep them.</span></div>
                    {proposed.map((e) => (
                      <Line key={e.id} e={e} slug={slug} cur={sel === e.id && side === 'entry'} onOpen={() => open(e)}>
                        <button className="gl-btn" data-size="sm" disabled={act.isPending} onClick={() => decide(e, 'keep')} data-testid="kn-line-keep">Keep</button>
                        <button className="gl-btn" data-size="sm" data-variant="ghost" disabled={act.isPending} onClick={() => decide(e, 'discard')} data-testid="kn-line-discard">Discard</button>
                      </Line>
                    ))}
                  </div>
                </section>
              )}

              {[...groups, ...(stray.length ? [{ key: 'stray', label: 'Other', list: stray }] : [])].map((g) => (
                <section key={g.key} data-testid="kn-group" data-subject={g.key}>
                  <h2 className="wk-h">{g.label}<span>{g.list.length}</span></h2>
                  <div className="nb-well kn-well">
                    {g.list.map((e) => <Line key={e.id} e={e} slug={slug} cur={sel === e.id && side === 'entry'} onOpen={() => open(e)} />)}
                  </div>
                </section>
              ))}

              {list.isSuccess && items.length === 0 && (
                <p className="wk-empty">
                  {filters.q ? `Nothing known matches “${filters.q}”.` : filters.bot && !filters.subject && !filters.state ? `${botName(filters.bot)} has not added anything yet.` : filtered ? 'Nothing here with these filters.' : 'Nothing is known yet. A bot proposes what it learns at the end of a work, or add a fact by hand.'}
                </p>
              )}
            </div>
          </div>

          <section className="nb-ws wk-side" aria-label="Ask and the selected entry" data-testid="kn-side">
            <div className="nb-ws-head" role="tablist">
              <button role="tab" className="nb-ws-tab" aria-selected={side === 'ask'} onClick={() => setSide('ask')}>Ask</button>
              <button role="tab" className="nb-ws-tab" aria-selected={side === 'entry'} onClick={() => setSide('entry')}>Selected</button>
            </div>
            <div className="nb-ws-body" role="tabpanel">
              <div hidden={side !== 'ask'}><AskPanel project={pid} /></div>
              {side === 'entry' && (selected
                ? <KnowledgeEntry key={selected.id} entry={selected} slug={slug} me={me} onClose={() => { setSel(null); setSide('ask') }} />
                : <p className="wk-empty">Select a line to read it in full, edit it or see its history.</p>)}
            </div>
          </section>
        </div>
      </div>
    </div>
  )
}
