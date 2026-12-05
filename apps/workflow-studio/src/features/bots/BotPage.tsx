/**
 * `/p/$project/bots/$botId?tab=`: one bot. Its work, what it knows, its skills, routines, access and settings, as
 * tabs of one glass panel in the Work screen's frame. The tab is in the URL.
 */
import { useState } from 'react'
import { Link, useNavigate, useSearch } from '@tanstack/react-router'
import { BookOpen, CalendarClock, KeyRound, LayoutPanelLeft, ListChecks, Lock, Pin, Settings2, type LucideIcon } from 'lucide-react'
import { errorMessage } from '@/shared/api/http'
import { useProjectCtx } from '@/features/project/ProjectContext'
import { myName } from '@/features/notebook/lib/identity'
import { fmtTime, plural } from '@/features/notebook/lib/cells'
import { botsApi, useBot, useBotAct, useBots, useBotWorks, useEntries, useRoutines, useSkills } from './api'
import { BotAvatar, BotFrame, BotLeftPanel, BotSt, BotSwitch } from './BotBits'
import { APPROVAL_TEXT, botState, botTabOf, ENTRY_TONE, fmtDay, RUN_TEXT, RUN_TONE, SKILL_TEMPLATE, SKILL_TONE, SUBJECT_TEXT, TARGET_TEXT, usesLine, WORK_GROUPS, workSearch, type BotTab } from './botLib'
import type { Bot, BotAccess, BotDetail, Routine, Skill } from './types'

const TABS: [BotTab, string, LucideIcon][] = [
  ['work', 'Work', LayoutPanelLeft], ['knows', 'Knows', BookOpen], ['skills', 'Skills', ListChecks],
  ['routines', 'Routines', CalendarClock], ['access', 'Access', KeyRound], ['settings', 'Settings', Settings2],
]
type Act = ReturnType<typeof useBotAct>

function BotWorkTab({ bot, slug }: { bot: BotDetail; slug: string }) {
  const works = useBotWorks(bot.id)
  const list = works.data ?? []
  return (
    <div data-testid="bot-work">
      <div className="wk-sub">
        <span className="nb-ws-k">Work handed to {bot.name}</span><span className="nb-sp" />
        <Link className="gl-btn" data-size="sm" to="/p/$project/work" params={{ project: slug }} search={workSearch(bot.id)}>New work</Link>
      </div>
      {works.isSuccess && list.length === 0 && <p className="wk-empty">No work yet. Hand over the first one with New work.</p>}
      {WORK_GROUPS.map(([label, s]) => [label, list.filter((w) => w.status === s)] as const).filter(([, l]) => l.length > 0).map(([label, l]) => (
        <div key={label} className="bt-group">
          <h2 className="wk-h">{label} · {l.length}</h2>
          <div className="nb-well wk-lines">
            {l.map((w) => (
              <Link key={w.id} to="/p/$project/work/$notebookId" params={{ project: slug, notebookId: w.id }} data-testid="bot-work-item">
                <span className="nb-dot" data-s={w.status} />
                <span className="nb-sp bt-clip">{w.title}</span>
                {w.progress && <span className="bt-from">{w.progress}</span>}
                {w.open_questions > 0 && <span className="nb-chip" data-tone="warn">{plural(w.open_questions, 'question')}</span>}
                <span className="bt-counts">{plural(w.outputs, 'output')}</span>
                <span className="bt-counts bt-when">{fmtTime(w.updated_at)}</span>
              </Link>
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}

function BotKnowsTab({ bot, slug, pid, act }: { bot: BotDetail; slug: string; pid: string; act: Act }) {
  const entries = useEntries(pid, { bot: bot.id })
  const [draft, setDraft] = useState<string | null>(null)
  const notes = draft ?? bot.core_notes
  const dirty = draft !== null && draft !== bot.core_notes
  const list = (entries.data ?? []).filter((e) => e.state !== 'forgotten')
  return (
    <div data-testid="bot-knows">
      <div className="wk-sub"><span className="nb-ws-k">Core notes</span><span>Loaded every time {bot.name} works. Keep them short.</span></div>
      <textarea className="nb-textarea bt-text" rows={5} value={notes} onChange={(e) => setDraft(e.target.value)} placeholder="A few lines this bot should always have in mind." data-testid="bot-notes" />
      <div className="nb-row bt-save">
        <button className="gl-btn" data-size="sm" disabled={!dirty || act.isPending} data-testid="bot-notes-save"
          onClick={() => act.mutate(() => botsApi.patch(bot.id, { core_notes: notes }), { onSuccess: () => setDraft(null) })}>Save notes</button>
        {dirty && <button className="nb-linkbtn" onClick={() => setDraft(null)}>Discard</button>}
      </div>

      <div className="wk-sub bt-sub2">
        <span className="nb-ws-k">Added by {bot.name} · {list.length}</span><span className="nb-sp" />
        <Link className="nb-linkbtn" to="/p/$project/bots/knowledge" params={{ project: slug }} search={{ bot: bot.id }}>All project knowledge</Link>
      </div>
      {entries.isSuccess && list.length === 0 && <p className="bt-none">Nothing yet. What it learns in a work shows up here once someone keeps it.</p>}
      {list.length > 0 && (
        <div className="nb-well wk-lines bt-entries">
          {list.map((e) => (
            <div key={e.id} data-testid="bot-entry">
              <span className="nb-sp"><b>{e.title}</b><small>{e.text}</small></span>
              <span className="nb-wh-chip">{SUBJECT_TEXT[e.subject] ?? e.subject}</span>
              <BotSt tone={ENTRY_TONE[e.state] ?? 'neutral'}>{e.state.replaceAll('_', ' ')}</BotSt>
              <span className="bt-src">
                {e.from_work_id
                  ? <Link className="nb-linkbtn" to="/p/$project/work/$notebookId" params={{ project: slug, notebookId: e.from_work_id }}>{e.from_work_title ?? 'the work'}</Link>
                  : <span>{e.created_by ? `from ${e.created_by}` : e.origin.replace('_', ' ')}</span>}
                <small>{e.checked_at ? `checked ${fmtDay(e.checked_at)}` : 'not checked since'}</small>
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function BotNewSkill({ bot, pid, act, onDone }: { bot: Bot; pid: string; act: Act; onDone: (s?: Skill) => void }) {
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [body, setBody] = useState(SKILL_TEMPLATE)
  const [err, setErr] = useState<string | null>(null)
  const save = () => act.mutate(() => botsApi.addSkill(pid, { bot_id: bot.id, name: name.trim(), description: description.trim(), body, by: myName() }), {
    onSuccess: (s) => onDone(s as Skill), onError: (e) => setErr(errorMessage(e)),
  })
  return (
    <form className="nb-draft bt-form" onSubmit={(e) => { e.preventDefault(); if (name.trim()) save() }} data-testid="bot-skill-form">
      <div className="bt-form-row">
        <label className="nb-field">Name<input className="nb-input" autoFocus value={name} onChange={(e) => setName(e.target.value)} placeholder="Check a checkout flow" /></label>
        <label className="nb-field">When it applies, in one line<input className="nb-input" value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Any work that touches payment pages" /></label>
      </div>
      <label className="nb-field">Procedure<textarea className="nb-textarea" rows={12} value={body} onChange={(e) => setBody(e.target.value)} /></label>
      {err && <p className="nb-err">{err}</p>}
      <div className="nb-row">
        <button className="gl-btn" data-size="sm" data-variant="primary" disabled={!name.trim() || act.isPending}>Save as draft</button>
        <button type="button" className="gl-btn" data-size="sm" data-variant="ghost" onClick={() => onDone()}>Cancel</button>
      </div>
    </form>
  )
}

function BotSkillsTab({ bot, slug, pid, act }: { bot: BotDetail; slug: string; pid: string; act: Act }) {
  const nav = useNavigate()
  const skills = useSkills(pid, bot.id)
  const [adding, setAdding] = useState(false)
  const list = skills.data ?? []
  const open = (id: string) => void nav({ to: '/p/$project/bots/$botId/skills/$skillId', params: { project: slug, botId: bot.id, skillId: id } })
  return (
    <div data-testid="bot-skills">
      <div className="wk-sub">
        <span className="nb-ws-k">Procedures {bot.name} follows</span><span className="nb-sp" />
        <button className="gl-btn" data-size="sm" onClick={() => setAdding(true)} disabled={adding} data-testid="bot-skill-new">New skill</button>
      </div>
      {adding && <BotNewSkill bot={bot} pid={pid} act={act} onDone={(s) => { setAdding(false); if (s) open(s.id) }} />}
      {skills.isSuccess && list.length === 0 && !adding && <p className="wk-empty">No skills yet. Write one with New skill, or keep one it proposes at the end of a work.</p>}
      {list.length > 0 && (
        <div className="nb-well">
          <div className="gl-table gl-table-scroll">
            <table className="bt-table">
              <thead><tr><th>Skill</th><th>When it applies</th><th>State</th><th>Uses</th><th>Last used</th><th>Became</th></tr></thead>
              <tbody>
                {list.map((s) => (
                  <tr key={s.id} onClick={() => open(s.id)} data-testid="bot-skill-row">
                    <td className="bt-td-name">
                      <Link to="/p/$project/bots/$botId/skills/$skillId" params={{ project: slug, botId: bot.id, skillId: s.id }} onClick={(e) => e.stopPropagation()}>{s.name}</Link>
                      {s.locked && <span className="bt-mark" title="Locked: the bot cannot change it"><Lock /></span>}
                      {s.pinned && <span className="bt-mark" title="Pinned: always offered to the bot"><Pin /></span>}
                    </td>
                    <td className="bt-td-wide" title={s.description}>{s.description}</td>
                    <td><BotSt tone={SKILL_TONE[s.state]}>{s.state}</BotSt></td>
                    <td>{usesLine(s)}</td>
                    <td>{s.last_used_at ? fmtDay(s.last_used_at) : <span className="nb-faint">never</span>}</td>
                    <td>{s.kept_as ? <span className="nb-ver" title={s.kept_as.kind.replace('_', ' ')}>{s.kept_as.name}</span> : ''}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}

function BotRoutineRow({ r, act }: { r: Routine; act: Act }) {
  const [msg, setMsg] = useState<string | null>(null)
  const runs = r.request ? `“${r.request}”` : TARGET_TEXT[r.target_kind]
  return (
    <div data-testid="bot-routine" data-enabled={r.enabled}>
      <BotSwitch on={r.enabled} label={r.enabled ? 'On. Turn off' : 'Off. Turn on'} disabled={act.isPending} onChange={(on) => act.mutate(() => botsApi.editRoutine(r.id, { enabled: on }))} />
      <span className="nb-sp">
        <b>{r.name}</b>
        <small>{r.schedule_text} · runs {runs}</small>
      </span>
      <span className="bt-rt-last">
        {r.last_status ? <BotSt tone={RUN_TONE[r.last_status] ?? 'neutral'}>{RUN_TEXT[r.last_status] ?? r.last_status}</BotSt> : <span className="nb-faint">Not run yet</span>}
        {(msg ?? r.last_summary) && <small title={msg ?? r.last_summary ?? ''}>{msg ?? r.last_summary}</small>}
      </span>
      <span className="bt-rt-next">
        {!r.live ? <span className="nb-coming" title="The engine keeps this routine but does not fire it on its own yet. Run now works.">Stored, not scheduled yet</span>
          : r.enabled && r.next_run_at ? <>next {fmtTime(r.next_run_at)}</> : r.enabled ? '' : 'off'}
        {r.last_run_at && <small>last {fmtTime(r.last_run_at)}</small>}
      </span>
      <button className="gl-btn" data-size="sm" data-variant="ghost" disabled={act.isPending} data-testid="bot-routine-run"
        onClick={() => { setMsg(null); act.mutate(() => botsApi.runRoutine(r.id, myName()), { onError: (e) => setMsg(errorMessage(e)) }) }}>Run now</button>
    </div>
  )
}

function BotRoutinesTab({ bot, pid, act }: { bot: BotDetail; pid: string; act: Act }) {
  const routines = useRoutines(pid, bot.id)
  const list = routines.data ?? []
  return (
    <div data-testid="bot-routines">
      <div className="wk-sub"><span className="nb-ws-k">What {bot.name} does on a schedule</span></div>
      {routines.isSuccess && list.length === 0 && <p className="wk-empty">No routines yet. Keep a finished work as a check or a workflow to give it a schedule.</p>}
      {list.length > 0 && <div className="nb-well wk-lines bt-routines">{list.map((r) => <BotRoutineRow key={r.id} r={r} act={act} />)}</div>}
    </div>
  )
}

function BotAccessTab({ bot, act }: { bot: BotDetail; act: Act }) {
  const set = (i: number, approval: BotAccess['approval']) => act.mutate(() => botsApi.setAccess(bot.id, bot.access.map((a, j) => (j === i ? { ...a, approval } : a))))
  return (
    <div data-testid="bot-access">
      <div className="wk-sub"><span className="nb-ws-k">What {bot.name} may use</span><span>and when it has to ask a person first.</span></div>
      {bot.access.length === 0 && <p className="wk-empty">No access granted. This bot can read what the project knows and nothing else.</p>}
      {bot.access.length > 0 && (
        <div className="nb-well wk-lines bt-access">
          {bot.access.map((a, i) => (
            <div key={a.kind + a.ref_id} data-testid="bot-access-row">
              <span className="nb-sp"><b>{a.label}</b></span>
              <span className="nb-wh-chip">{a.kind}</span>
              <select className="nb-select" value={a.approval} disabled={act.isPending} aria-label={`Approval rule for ${a.label}`} onChange={(e) => set(i, e.target.value as BotAccess['approval'])}>
                {(['never', 'ask', 'always_ask'] as const).map((v) => <option key={v} value={v}>{APPROVAL_TEXT[v]}</option>)}
              </select>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function BotSettingsTab({ bot, act }: { bot: BotDetail; act: Act }) {
  const [d, setD] = useState<Partial<Pick<Bot, 'name' | 'role' | 'instructions' | 'state'>>>({})
  const [saved, setSaved] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const v = { name: bot.name, role: bot.role, instructions: bot.instructions, state: bot.state, ...d }
  const dirty = v.name !== bot.name || v.role !== bot.role || v.instructions !== bot.instructions || v.state !== bot.state
  const edit = (p: typeof d) => { setD({ ...d, ...p }); setSaved(false) }
  const save = () => {
    setErr(null)
    act.mutate(() => botsApi.patch(bot.id, { name: v.name.trim(), role: v.role.trim(), instructions: v.instructions, state: v.state }), {
      onSuccess: () => { setD({}); setSaved(true) }, onError: (e) => setErr(errorMessage(e)),
    })
  }
  return (
    <form className="bt-settings" onSubmit={(e) => { e.preventDefault(); if (dirty && v.name.trim()) save() }} data-testid="bot-settings">
      <div className="bt-form-row">
        <label className="nb-field">Name<input className="nb-input" value={v.name} onChange={(e) => edit({ name: e.target.value })} data-testid="bot-set-name" /></label>
        <label className="nb-field">Role<input className="nb-input" value={v.role} onChange={(e) => edit({ role: e.target.value })} data-testid="bot-set-role" /></label>
      </div>
      <label className="nb-field">Instructions<textarea className="nb-textarea bt-text" rows={9} value={v.instructions} onChange={(e) => edit({ instructions: e.target.value })} placeholder="How it should work, what to be careful with, when to ask." /></label>
      <div className="nb-field">State
        <div className="nb-row">
          <div className="gl-seg" role="radiogroup" aria-label="State">
            {(['active', 'paused', 'retired'] as const).map((s) => <button key={s} type="button" role="radio" aria-checked={v.state === s} onClick={() => edit({ state: s })}>{s.charAt(0).toUpperCase() + s.slice(1)}</button>)}
          </div>
          <span className="nb-faint">{v.state === 'active' ? 'Takes work and runs its routines.' : v.state === 'paused' ? 'Keeps everything, takes no new work.' : 'Off the roster. What it learned stays in the project.'}</span>
        </div>
      </div>
      {err && <p className="nb-err">{err}</p>}
      <div className="nb-row">
        <button className="gl-btn" data-variant="primary" data-size="sm" disabled={!dirty || !v.name.trim() || act.isPending} data-testid="bot-set-save">Save</button>
        {dirty && <button type="button" className="nb-linkbtn" onClick={() => setD({})}>Discard</button>}
        {saved && !dirty && <span className="nb-faint" data-testid="bot-set-saved">Saved</span>}
        <span className="nb-sp" />
        <span className="nb-faint">Created {fmtDay(bot.created_at)}{bot.created_by ? ` by ${bot.created_by}` : ''}{bot.model ? ` · model ${bot.model}` : ''}</span>
      </div>
    </form>
  )
}

export function BotPage({ botId }: { botId: string }) {
  const { pid, slug, project } = useProjectCtx()
  const nav = useNavigate()
  const tab = botTabOf((useSearch({ strict: false }) as { tab?: string }).tab)
  const bots = useBots(pid)
  const q = useBot(botId)
  const act = useBotAct()
  const bot = q.data
  const left = <BotLeftPanel slug={slug} bots={bots.data ?? []} bot={bot} />
  const crumb = (
    <nav className="nb-crumb">
      <Link to="/p/$project" params={{ project: slug }}>{project.name}</Link><span className="nb-sl">›</span>
      <Link to="/p/$project/bots" params={{ project: slug }}>Bots</Link><span className="nb-sl">›</span><b>{bot?.name ?? '…'}</b>
    </nav>
  )
  if (q.isError) return <BotFrame testId="bot-page" left={left}>{crumb}<p className="nb-err">{errorMessage(q.error)}</p></BotFrame>
  if (!bot) return <BotFrame testId="bot-page" left={left}>{crumb}<p className="nb-faint">Loading…</p></BotFrame>
  const st = botState(bot)
  const count: Partial<Record<BotTab, number>> = { work: bot.counts.works, knows: bot.counts.knows, skills: bot.counts.skills, routines: bot.counts.routines, access: bot.access.length }
  return (
    <BotFrame testId="bot-page" left={left}>
      {crumb}
      <div className="wk-titlerow bt-titlerow">
        <BotAvatar bot={bot} size="lg" />
        <h1 className="nb-title">{bot.name}</h1>
        <div className="nb-acts">
          <Link className="gl-btn" data-variant="ghost" to="/p/$project/work" params={{ project: slug }} search={workSearch(bot.id)}>Hand over work</Link>
        </div>
      </div>
      <div className="nb-status">
        {bot.role && <span>{bot.role}</span>}
        <span>{bot.role ? '· ' : ''}<span className="nb-dot" data-s={st.s} /><b>{st.text}</b></span>
        {bot.current && (
          <span className="bt-cur">· {bot.status === 'idle' ? 'last ' : 'on '}
            <Link className="nb-linkbtn" to="/p/$project/work/$notebookId" params={{ project: slug, notebookId: bot.current.id }}>{bot.current.title}</Link>
            {bot.current.progress ? ` · ${bot.current.progress}` : ''}
          </span>
        )}
        {bot.open_questions > 0 && <span className="nb-chip" data-tone="warn">{plural(bot.open_questions, 'question')} waiting</span>}
      </div>

      <section className="wk-ws bt-ws" aria-label={bot.name}>
        <div className="nb-ws-head" role="tablist">
          {TABS.map(([k, label, I]) => (
            <button key={k} role="tab" className="nb-ws-tab" aria-selected={tab === k} data-testid="bot-tab" data-tab={k}
              onClick={() => void nav({ to: '/p/$project/bots/$botId', params: { project: slug, botId }, search: { tab: k === 'work' ? undefined : k }, replace: true })}>
              <I />{label}{count[k] ? <span className="nb-ic">{count[k]}</span> : null}
            </button>
          ))}
        </div>
        <div className="nb-ws-body" role="tabpanel">
          {tab === 'work' && <BotWorkTab bot={bot} slug={slug} />}
          {tab === 'knows' && <BotKnowsTab key={bot.id} bot={bot} slug={slug} pid={pid} act={act} />}
          {tab === 'skills' && <BotSkillsTab bot={bot} slug={slug} pid={pid} act={act} />}
          {tab === 'routines' && <BotRoutinesTab bot={bot} pid={pid} act={act} />}
          {tab === 'access' && <BotAccessTab bot={bot} act={act} />}
          {tab === 'settings' && <BotSettingsTab key={bot.id} bot={bot} act={act} />}
        </div>
      </section>
    </BotFrame>
  )
}
