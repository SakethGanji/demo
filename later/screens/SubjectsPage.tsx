/**
 * The workplace screens, organised by session and by subject (see HANDOFF.md section 2). A subject is the
 * long-lived thing the work is about: one site, one dataset, one process. Its live outputs, variants, knowledge,
 * kept tests and run records all sit on it, so the workplace grows by subject instead of by a list of works.
 * Demo data only (`demo.ts`): the tables behind these screens are not built.
 */
import { useState, type CSSProperties, type ReactNode } from 'react'
import { CheckCheck, Database, Globe, LayoutDashboard, Lightbulb, Plus, Settings2, Shapes, Workflow } from 'lucide-react'
import { ACTIVITY, ASKS, BANK, CHECKS, CROSS, FINDINGS, GROWTH, LIVE, LOADABLE, PROOF, ROLES, SESSIONS, SITE, SOURCES, SUBJECTS, TABLES, TASKS, TEAM, type AskCard, type CrossAsk, type RoleName, type Session, type KeptTable, type Loadable, type Issue, type Basis, type Fact, type Subject, type Variant } from './demo'
import './workplace.css'

/* Local stand-ins so this file needs only react and lucide-react. In the real application, PROJECT comes from
 * the open project, and the frame is whatever page shell the application already has. */
const PROJECT = { name: 'Support operations' }
const HUES = ['ai', 'data', 'flow', 'backend', 'apps', 'release', 'runs', 'secrets', 'home'] as string[]
function BotAvatar({ bot, size }: { bot: { name: string; avatar: string | null }; size?: 'sm' | 'lg' }) {
  const hue = `var(--hue-${bot.avatar && HUES.includes(bot.avatar) ? bot.avatar : 'ai'})`
  return <span className="bt-av" data-size={size} style={{ '--bt-hue': hue } as CSSProperties} aria-hidden>{(bot.name || '?').trim().charAt(0).toUpperCase()}</span>
}
function BotFrame({ left, children, testId }: { left: ReactNode; children: ReactNode; testId: string }) {
  return <div className="sj-root nb-scroll nb-fixed glass-page" data-testid={testId}><div className="nb-wrap"><div className="wk-grid" data-new=""><>{left}</><div className="wk-main">{children}</div></div></div></div>
}

const ICON = { Site: Globe, Dataset: Database, Process: Workflow }
const BASIS: Record<Basis, { text: string; tone: string; tip: string }> = {
  observed: { text: 'Observed', tone: 'ok', tip: 'Read directly from the system. Re-checked on every run.' },
  stated: { text: 'Stated', tone: 'neutral', tip: 'A person said so. It has an owner and a date to ask again.' },
  assumed: { text: 'Assumed', tone: 'wait', tip: 'The bot’s own reading. Outputs built on it say so until an owner confirms.' },
}
const EXPECTED = { requirement: ['Requirement', 'ok'], decision: ['Decision', 'ok'], observed: ['Only observed', 'wait'] } as const
type Tab = 'live' | 'site' | 'activity' | 'issues' | 'now' | 'variants' | 'knowledge' | 'tests' | 'runs'

function St({ tone, children }: { tone: string; children: ReactNode }) { return <span className="nb-st" data-tone={tone}>{children}</span> }

const PLACES = [['workspace', 'Workspace', Shapes], ['findings', 'Findings', Lightbulb], ['checks', 'Workflows', Workflow], ['pages', 'Apps', LayoutDashboard], ['tasks', 'Tasks', CheckCheck], ['project', 'Project', Settings2]] as const
const COUNT: Record<string, number> = { workspace: SUBJECTS.length, findings: FINDINGS.length, checks: CHECKS.length, tasks: TASKS.length, pages: 1 }

const SES_DOT = { 'needs you': 'needs_you', running: 'running', done: 'done', draft: 'idle' } as const
function Left({ pick, open, extra }: { pick: string | null; open: (id: string | null) => void; extra: Session | null }) {
  const inSubject = SUBJECTS.some((s) => s.id === pick)
  const list = extra ? [extra, ...SESSIONS] : SESSIONS
  return (
    <aside className="nb-outline" data-testid="sj-left">
      <button className="sj-newbtn" data-on={pick === null || undefined} onClick={() => open(null)} data-testid="sj-new-btn"><Plus /><span>New session</span><span className="nb-kbd">N</span></button>
      {(['Today', 'Yesterday', 'Earlier'] as const).map((g) => (
        <div key={g} className="nb-ol wk-ol sj-sessions">
          <h6>{g}</h6>
          <ol>{list.filter((x) => x.group === g).map((x) => (
            <li key={x.id} data-on={pick === x.id || undefined}><button onClick={() => open(x.id)} data-testid="sj-session">
              <span className="nb-dot" data-s={SES_DOT[x.state]} /><span className="sj-ses-t"><span className="nb-ot">{x.title}</span><small>{x.roles.map((r) => r.split(' ')[0]).join(' + ')} · {x.note}</small></span><small>{x.when}</small>
            </button></li>
          ))}</ol>
        </div>
      ))}
      <div className="nb-ol wk-ol sj-places"><h6>Kept in this project</h6><ol>
        {PLACES.map(([k, label, I]) => (
          <li key={label} data-on={pick === k || (k === 'workspace' && inSubject) || undefined}><button onClick={() => open(k)} data-testid="sj-place" data-place={label}>
            <I className="sj-pi" /><span className="nb-ot">{label}</span><small>{COUNT[k] ?? ''}</small></button></li>
        ))}
      </ol></div>
    </aside>
  )
}

const ASK_KIND: Record<AskCard['kind'], [string, string]> = {
  open: ['Already kept', 'ok'], answer: ['Answer · nothing run or saved', 'neutral'], run: ['Run a check · confirm first', 'wait'],
  track: ['Track it · confirm first', 'wait'], build: ['Build · plan first', 'wait'], clarify: ['One question back', 'neutral'], refuse: ['Cannot do this', 'bad'],
}

/** The typed front door. Anything can be typed; what happens is always one of six outcomes, shown before it runs or is saved. */
const ROLE_OF: Record<Subject['kind'], string> = { Dataset: 'Data analyst', Site: 'UI tester', Process: 'Process analyst' }
function Ask({ s, goIssue, goLive, focus, setFocus, home, initial }: { s: Subject; goIssue: () => void; goLive: () => void; focus: Loadable | null; setFocus: (id: string | null) => void; home: () => void; initial?: string }) {
  const asks = focus?.asks ?? ASKS[s.id] ?? []
  const things = LOADABLE[s.id] ?? []
  const [picking, setPicking] = useState(false)
  const [showLoaded, setShowLoaded] = useState(true)
  const find = (t: string) => asks.find((a) => a.match.test(t)) ?? asks.find((a) => a.kind === 'clarify') ?? null
  const [text, setText] = useState(initial ?? '')
  const [card, setCard] = useState<AskCard | null>(initial ? find(initial) : null)
  const [done, setDone] = useState<string | null>(null)
  const ask = (t: string) => { setText(t); setDone(null); setCard(find(t)) }
  if (asks.length === 0) return null
  return (
    <div className="sj-ask" data-testid="sj-ask">
      <div className="sj-ctx" data-loaded={focus ? true : undefined} data-testid="sj-ctx">
        <span className="sj-ctx-k">Working on</span>
        {focus
          ? <><span className="nb-wh-chip">{focus.kind}</span><b>{focus.name}</b><span className="nb-faint">{focus.state}</span><span className="nb-sp" /><button className="nb-linkbtn" onClick={() => setShowLoaded(!showLoaded)}>{showLoaded ? 'Hide what is loaded' : 'What is loaded'}</button><button className="gl-btn" data-size="sm" onClick={() => { setFocus(null); setCard(null); setText('') }} data-testid="sj-ctx-new">Start something new</button></>
          : <><b>Nothing in particular</b><span className="nb-faint">the role knows this subject: {s.kind === 'Site' ? `${SITE.length} pages, 44 kept tests, ${s.facts.length} facts` : `${1 + (TABLES[s.id]?.length ?? 0)} tables, ${things.filter((t) => t.kind === 'Query').length + 3} saved queries, ${things.filter((t) => t.kind === 'Workflow').length} workflows, ${s.facts.length} facts`}</span><span className="nb-sp" />{things.length > 0 && <button className="gl-btn" data-size="sm" onClick={() => setPicking(!picking)} data-testid="sj-ctx-load">Load something</button>}</>}
      </div>
      {focus && showLoaded && <dl className="sj-manifest sj-slots sj-loaded" data-testid="sj-loaded">{focus.loaded.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}<div><dt>Always known</dt><dd>the subject’s schema, tables, saved queries and facts</dd></div></dl>}
      {!focus && picking && <div className="nb-well wk-lines sj-pick" data-testid="sj-pick">{things.map((t) => <button key={t.id} className="sj-line" onClick={() => { setFocus(t.id); setPicking(false); setCard(null); setText('') }}><span className="nb-wh-chip">{t.kind}</span><span className="nb-sp"><b>{t.name}</b></span><span className="bt-from">{t.state}</span></button>)}</div>}
      <form className="nb-composer sj-askbar" onSubmit={(e) => { e.preventDefault(); if (text.trim()) ask(text) }}>
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder={focus ? `Ask about “${focus.name}”, or say what to change…` : `Ask about ${s.name}, say what you saw, or describe a workflow or app…`} data-testid="sj-ask-input" />
        <button className="wk-send" disabled={!text.trim()}>Ask <span className="nb-kbd">↵</span></button>
      </form>
      <div className="sj-askrole" data-testid="sj-askrole"><BotAvatar bot={{ name: ROLE_OF[s.kind], avatar: ROLE_HUE[ROLE_OF[s.kind]] }} size="sm" /><span><b>{ROLE_OF[s.kind]}</b> answers here, because this is a {s.kind.toLowerCase()}.</span><button className="nb-linkbtn" onClick={home} data-testid="sj-askrole-more">Needs another role as well? Start a new session</button></div>
      {!card && <div className="sj-chips"><span>{focus ? `“It” now means this ${focus.kind.toLowerCase()}. Try:` : 'It can answer, track something, run a use case, or build a workflow or an app. Try:'}</span>{asks.map((a) => <button key={a.text} className="nb-chip" onClick={() => ask(a.text)} data-testid="sj-ask-chip" data-kind={a.kind}>{a.text}</button>)}</div>}
      {card && (
        <div className="nb-well sj-card" data-kind={card.kind} data-testid="sj-ask-card">
          <div className="sj-card-h"><St tone={ASK_KIND[card.kind][1]}>{ASK_KIND[card.kind][0]}</St><b>{card.title}</b><span className="nb-sp" /><button className="nb-linkbtn" onClick={() => { setCard(null); setText('') }}>Close</button></div>
          <p>{card.body}</p>
          {card.rows && <div className="sj-mini"><div className="sj-mini-h">{card.cols!.map((c) => <span key={c}>{c}</span>)}</div>{card.rows.map((r) => <div key={r[0]}>{r.map((c, i) => <span key={i}>{c}</span>)}</div>)}</div>}
          {card.steps && <ol className="sj-steps" data-makes={card.makes}>{card.steps.map(([n, does], i) => <li key={i} data-changed={card.changed?.includes(i) || undefined}><b>{n}</b><span>{does}</span></li>)}</ol>}
          {card.slots && <dl className="sj-manifest sj-slots">{card.slots.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>}
          {card.options && <div className="nb-row sj-acts">{card.options.map((o) => <button key={o} className="gl-btn" data-size="sm" onClick={() => setDone(`Set up “${o}” for you to confirm.`)}>{o}</button>)}</div>}
          <div className="nb-row sj-acts sj-card-a">
            {card.kind === 'answer' && <><button className="gl-btn" data-size="sm" onClick={() => setDone('Kept as a note on the issue, with the query version it used.')}>Keep as a note</button><button className="gl-btn" data-size="sm" onClick={() => setDone('Added to the issue list as a draft for you to confirm.')}>Track as an issue</button><button className="gl-btn" data-size="sm" data-variant="ghost">Show the query</button><span className="nb-faint">{card.foot} · expires in 7 days unless kept</span></>}
            {card.kind === 'open' && <><button className="gl-btn" data-size="sm" data-variant="primary" onClick={goIssue}>Open it</button><button className="gl-btn" data-size="sm" onClick={() => setDone('Your call was added to the issue as example 21.')}>Add my call as an example</button><button className="gl-btn" data-size="sm" data-variant="ghost">It is something different</button></>}
            {card.kind === 'run' && <><button className="gl-btn" data-size="sm" data-variant="primary" onClick={() => { if (s.kind === 'Site' && /walk/i.test(card.text)) goLive(); else setDone('Started as a draft. It appears under Now when it finishes.') }} data-testid="sj-run-go">Confirm and run</button><button className="gl-btn" data-size="sm">Change settings</button><button className="gl-btn" data-size="sm" data-variant="ghost">Not what I meant</button></>}
            {card.kind === 'track' && <><button className="gl-btn" data-size="sm" data-variant="primary" onClick={() => setDone('Tracked. You are its owner.')}>Confirm</button><button className="gl-btn" data-size="sm">Change</button><button className="gl-btn" data-size="sm" data-variant="ghost">Not what I meant</button></>}
            {card.kind === 'build' && <><button className="gl-btn" data-size="sm" data-variant="primary" onClick={() => setDone(card.changed ? 'Applied. The previous version is kept and can be restored from History.' : card.makes === 'app' ? 'Built as a draft app. Only you can open it until you share it. It is listed under Apps.' : 'Built as a draft workflow. Test run on yesterday’s data passed: rate 1.8%, 1 alert would be sent. It is off until you switch it on under Workflows.')}>{card.changed ? 'Apply to the live workflow' : 'Approve the plan and build'}</button><button className="gl-btn" data-size="sm">Change the plan</button><button className="gl-btn" data-size="sm" data-variant="ghost">{card.makes === 'app' ? 'Open in the app builder' : 'Open in the workflow editor'}</button></>}
            {card.kind === 'refuse' && <><button className="gl-btn" data-size="sm">Send a request</button><button className="gl-btn" data-size="sm" data-variant="ghost">Leave test calls out of counts instead</button></>}
          </div>
          {card.calls && (
            <details className="sj-calls" open data-testid="sj-calls"><summary>What the {ROLE_OF[s.kind]} did · {card.calls.length} tool calls</summary>
              {card.calls.map(([tool, arg, effect], i) => <div key={i}><code>{tool}</code><span>{arg}</span><em data-effect={effect}>{effect === 'read' ? 'read only' : effect === 'draft' ? 'draft, waits for you' : 'no data touched'}</em></div>)}
              {card.rows && <p>The query text was written by the role. The numbers were computed by the platform running it.</p>}
            </details>
          )}
          {done && <p className="sj-done">{done} <button className="nb-linkbtn" onClick={() => setDone(null)}>Undo</button></p>}
        </div>
      )}
    </div>
  )
}

function Activity({ s }: { s: Subject }) {
  const rows = ACTIVITY[s.id] ?? []
  return (
    <>
      <div className="wk-sub"><span className="nb-ws-k">{rows.length} asks</span><span>What was typed and what it became. A log, not a memory: roles read kept items and knowledge, never this list.</span></div>
      <div className="nb-well wk-lines">{rows.map(([who, when, text, became]) => <div key={when + text}><b>{who}</b><span className="nb-faint">{when}</span><span className="nb-sp">“{text}”</span><span className="bt-from">{became}</span></div>)}</div>
    </>
  )
}

function KeepAsCheck({ x, onClose }: { x: Issue; onClose: () => void }) {
  return (
    <form className="sj-form sj-issue-edit" onSubmit={(e) => { e.preventDefault(); onClose() }} data-testid="sj-check-form">
      <div className="sj-form-h"><b>Keep as a workflow</b><span>The quick way for the common case: a ready recipe (schedule, run the query, compare, tell, ask to approve). For anything else, describe it in the Ask bar.</span></div>
      <label><span>Counts with</span><input readOnly value={`query v${x.versions[0].v} · passes 20 of 20 examples`} /><small>pinned: a later version is offered, never applied silently</small></label>
      <label><span>Runs</span><select defaultValue={x.schedule}><option>{x.schedule}</option><option>Every hour</option><option>Every Monday 09:00</option></select><small>from the allowed list</small></label>
      <label><span>Tell</span><input defaultValue={`${x.owner}, voice-channel leads`} /><small>people in this project</small></label>
      <label><span>When</span><input defaultValue="above 0.5% for one day" /><small>allowed 0.1–10%</small></label>
      <label><span>Then ask to approve</span><select><option>Open a ticket for the prompt team</option><option>Nothing, only tell</option><option>Pause the prompt release (needs a second approver)</option></select><small>fixed choices</small></label>
      <label><span>Approver</span><input defaultValue="priya" /><small>not the person who set it up</small></label>
      <div className="nb-row sj-acts"><span className="nb-faint">It is built as a draft workflow and listed under Workflows.</span><span className="nb-sp" /><button type="button" className="gl-btn" data-size="sm" data-variant="ghost" onClick={onClose}>Cancel</button><button className="gl-btn" data-size="sm" data-variant="primary">Preview, then switch on</button></div>
    </form>
  )
}

const ROLE_HUE: Record<string, string> = { 'Data analyst': 'data', 'UI tester': 'ai', 'Process analyst': 'backend' }

function PlanCard({ job, roles, start = -1, onClose }: { job: CrossAsk; roles: RoleName[]; start?: number; onClose?: () => void }) {
  const [at, setAt] = useState(start)
  const steps = job.steps!
  const extra = roles.length > 0 ? steps.filter((x) => !roles.includes(x.role)).map((x) => x.role) : []
  const missing = job.terms?.filter((t) => t[2] === 'missing').length ?? 0
  const sub = (id: string) => SUBJECTS.find((x) => x.id === id)?.name ?? id
  return (
    <div className="nb-well sj-card" data-kind="build" data-testid="sj-plan">
      <div className="sj-card-h"><St tone={at >= steps.length ? 'ok' : 'wait'}>{at < 0 ? 'Plan · approve first' : at >= steps.length ? 'Done' : `Step ${at + 1} of ${steps.length}`}</St><b>{steps.length} roles, in order</b><span className="nb-sp" />{onClose && <button className="nb-linkbtn" onClick={onClose}>Close</button>}</div>
      <p>{job.why}</p>
      {extra.length > 0 && <div className="sj-changed" data-testid="sj-plan-extra"><b>{extra.join(' and ')} added.</b> You picked {roles.join(' and ')}, but {extra.length > 1 ? 'they need' : 'the next step needs'} a result only {extra.length > 1 ? 'those roles' : 'that role'} can produce. Remove the step if you already have it kept.</div>}
      <ol className="sj-plan">
        {steps.map((x, i) => (
          <li key={x.role} data-state={at > i ? 'done' : at === i ? 'now' : 'todo'} data-testid="sj-plan-step">
            <span className="sj-n">{i + 1}</span>
            <span className="sj-plan-who"><BotAvatar bot={{ name: x.role, avatar: ROLE_HUE[x.role] }} size="sm" /><span className="bt-bot-n"><b>{x.role}</b><small>on {sub(x.subject)}</small></span></span>
            <span className="sj-plan-does"><span>{x.does}</span><small>gets {i === 0 ? x.gets : <b>{x.gets}</b>}</small></span>
            <span className="sj-plan-makes"><span className="nb-wh-chip">{x.makes}</span><small>adds to the workspace: {x.adds}</small></span>
            <span className="sj-plan-a">{at > i ? <St tone="ok">kept</St> : at === i ? <button className="gl-btn" data-size="sm" data-variant="primary" onClick={() => setAt(i + 1)} data-testid="sj-plan-keep">Keep and {i + 1 < steps.length ? 'hand on' : 'finish'}</button> : <span className="nb-faint">waits</span>}</span>
          </li>
        ))}
      </ol>
      {job.terms && <>
        <h6 className="sj-h6">Same thing in each place · from this project’s business terms</h6>
        <div className="sj-terms">{job.terms.map(([t, where, state]) => <div key={t} data-state={state}><b>{t}</b><span>{where}</span>{state === 'known' ? <St tone="ok">known</St> : <button className="gl-btn" data-size="sm">Confirm the link</button>}</div>)}</div>
      </>}
      <div className="nb-row sj-acts sj-card-a">
        {at < 0 && <><button className="gl-btn" data-size="sm" data-variant="primary" onClick={() => setAt(0)} data-testid="sj-plan-go">Approve the plan</button><button className="gl-btn" data-size="sm">Change the plan</button><span className="nb-faint">{missing > 0 ? `${missing} link to confirm before step ${steps.length} · ` : ''}each step stops for you before the next one starts</span></>}
        {at >= 0 && at < steps.length && <span className="nb-faint">{steps[at].role} has finished a draft. Nothing is handed on until you keep it. You can leave and pick this session up later.</span>}
        {at >= steps.length && <span className="sj-done">All {steps.length} results are kept and linked to each other. If the rule, the table or the screen changes, all of them are flagged.</span>}
      </div>
    </div>
  )
}

/** The way in: one box. Say what you want; optionally pick what it is about and who works on it. */
function NewSession({ start }: { start: (subject: string, ask: string) => void }) {
  const [roles, setRoles] = useState<RoleName[]>([])
  const [on, setOn] = useState<string | null>(null)
  const [text, setText] = useState('')
  const [job, setJob] = useState<CrossAsk | null>(null)
  const subject = SUBJECTS.find((x) => x.id === on)
  const toggle = (r: RoleName) => { setRoles(roles.includes(r) ? roles.filter((x) => x !== r) : [...roles, r]); setJob(null) }
  const fits = (c: CrossAsk) => roles.length === 0 || (roles.length > 1 ? !!c.steps && roles.every((r) => c.roles.includes(r)) : !c.steps && c.roles[0] === roles[0])
  const ask = (t: string) => {
    if (on) return start(on, t)
    setText(t)
    setJob(CROSS.find((c) => c.match.test(t) && fits(c)) ?? CROSS.find((c) => c.match.test(t)) ?? [...CROSS].sort((a, b) => a.roles.length - b.roles.length).find(fits) ?? null)
  }
  const tries = on ? (ASKS[on] ?? []).slice(0, 4).map((a) => a.text) : CROSS.filter(fits).sort((a, b) => roles.length === 0 ? 0 : a.roles.length - b.roles.length).map((c) => c.text)
  const sub = (id: string) => SUBJECTS.find((x) => x.id === id)?.name ?? id
  return (
    <div className="sj-new" data-testid="sj-new">
      <h1>What should we work on?</h1>
      <p className="sj-new-sub">Support quality · {SUBJECTS.length} subjects · the roles already know {GROWTH.weeks[GROWTH.weeks.length - 1][1]} things about this project</p>
      <div className="sj-ask sj-pask" data-testid="sj-pask">
        <form className="nb-composer sj-askbar sj-askbar-lg" onSubmit={(e) => { e.preventDefault(); if (text.trim()) ask(text) }}>
          <input autoFocus value={text} onChange={(e) => setText(e.target.value)} placeholder={subject ? `Ask about ${subject.name}, say what you saw, or describe a workflow or app…` : 'Ask a question, say what you saw, or describe what to build…'} data-testid="sj-pask-input" />
          <button className="wk-send" disabled={!text.trim()}>Start <span className="nb-kbd">↵</span></button>
        </form>
        <div className="sj-pickrow" data-testid="sj-on">
          <span className="sj-ctx-k">About</span>
          <button className="nb-chip" data-on={on === null || undefined} onClick={() => { setOn(null); setJob(null) }}>Anything in this project</button>
          {SUBJECTS.map((s) => { const I = ICON[s.kind]; return <button key={s.id} className="nb-chip sj-rolechip" data-on={on === s.id || undefined} onClick={() => { setOn(s.id); setJob(null); setRoles([]) }} data-testid="sj-on-subject"><I className="sj-pi" />{s.name}</button> })}
        </div>
        <div className="sj-pickrow" data-testid="sj-who">
          <span className="sj-ctx-k">Who</span>
          {subject
            ? <span className="sj-who-fixed"><BotAvatar bot={{ name: ROLE_OF[subject.kind], avatar: ROLE_HUE[ROLE_OF[subject.kind]] }} size="sm" /><b>{ROLE_OF[subject.kind]}</b><span className="nb-faint">because {subject.name} is a {subject.kind.toLowerCase()}</span></span>
            : <><button className="nb-chip" data-on={roles.length === 0 || undefined} onClick={() => { setRoles([]); setJob(null) }} data-testid="sj-who-auto">Decide for me</button>
              {ROLES.map((r) => <button key={r.name} className="nb-chip sj-rolechip" data-on={roles.includes(r.name as RoleName) || undefined} onClick={() => toggle(r.name as RoleName)} data-testid="sj-who-role"><BotAvatar bot={{ name: r.name, avatar: r.hue }} size="sm" />{r.name}</button>)}
              {roles.length > 1 && <span className="nb-faint">they work in a planned order, each handing a kept result to the next</span>}</>}
        </div>
        {!job && <div className="sj-chips sj-tries"><span>Try</span>{tries.map((t) => <button key={t} className="nb-chip" onClick={() => ask(t)} data-testid="sj-pask-chip">{t}</button>)}</div>}
        {job && !job.steps && (
          <div className="nb-well sj-card" data-testid="sj-pask-card">
            <div className="sj-card-h"><St tone="neutral">One role</St><b>{job.roles[0]} on {sub(job.subject!)}</b><span className="nb-sp" /><button className="nb-linkbtn" onClick={() => { setJob(null); setText('') }}>Close</button></div>
            <p>{job.why}</p>
            <div className="nb-row sj-acts sj-card-a"><button className="gl-btn" data-size="sm" data-variant="primary" onClick={() => start(job.subject!, text)} data-testid="sj-pask-open">Start the session</button><button className="gl-btn" data-size="sm" data-variant="ghost" onClick={() => setJob(null)}>Pick roles myself</button></div>
          </div>
        )}
        {job?.steps && <PlanCard key={job.text} job={job} roles={roles} onClose={() => { setJob(null); setText('') }} />}
      </div>
    </div>
  )
}

/** One session: the request, what the role or roles did with it, and what it added to the workspace. */
function SessionView({ x, open, fresh }: { x: Session; open: (id: string | null, focus?: string | null) => void; fresh: () => void }) {
  const s = SUBJECTS.find((q) => q.id === x.subject)
  const [focusId, setFocus] = useState<string | null>(x.focus ?? null)
  const [live, setLive] = useState(!!x.live)
  const focus = s ? (LOADABLE[s.id] ?? []).find((t) => t.id === focusId) ?? null : null
  const job = x.cross !== undefined ? CROSS[x.cross] : null
  return (
    <div data-testid="sj-session-view">
      <nav className="nb-crumb"><span>Support quality</span><span className="nb-sl">›</span><span>Sessions</span><span className="nb-sl">›</span><b>{x.title}</b></nav>
      <div className="wk-titlerow"><h1 className="nb-title">{x.title}</h1></div>
      <div className="nb-status sj-ses-status">
        <St tone={x.state === 'done' ? 'ok' : x.state === 'draft' ? 'neutral' : 'wait'}>{x.state}</St>
        {x.roles.map((r) => <span key={r} className="sj-who-fixed"><BotAvatar bot={{ name: r, avatar: ROLE_HUE[r] }} size="sm" />{r}</span>)}
        {s && <span>· on <button className="nb-linkbtn" onClick={() => open(s.id)} data-testid="sj-ses-subject">{s.name}</button></span>}
        <span>· {x.group === 'Earlier' ? x.when : `${x.group.toLowerCase()} ${x.when}`}</span>
      </div>
      {job && <><blockquote className="sj-said">{job.text}</blockquote><PlanCard job={job} roles={[]} start={x.at} /></>}
      {s && <Ask key={focusId ?? 'none'} s={s} goIssue={() => open(s.id)} goLive={() => setLive(true)} focus={focus} setFocus={setFocus} home={fresh} initial={x.ask} />}
      {s && live && <section className="wk-ws bt-ws bt-ws-plain"><div className="nb-ws-body"><LiveRun /></div></section>}
      <h2 className="wk-h">Added to the workspace by this session</h2>
      <div className="nb-well wk-lines">{x.adds.length ? x.adds.map((a) => <div key={a}><span className="nb-dot" data-s="done" /><span className="nb-sp">{a}</span></div>) : <div><span className="nb-sp nb-faint">Nothing yet. An answer is a draft until you keep it.</span></div>}</div>
    </div>
  )
}

/** The workspace is the product: this shows what the roles have learned and kept here so far. */
function Growth({ open }: { open: (id: string) => void }) {
  const max = Math.max(...GROWTH.weeks.map((w) => w[1]))
  return (
    <div className="sj-grow" data-testid="sj-grow">
      <div className="nb-well sj-grow-chart"><h6>Things kept in this workspace</h6><div className="sj-grow-bars">{GROWTH.weeks.map(([w, n]) => <span key={w}><b>{n}</b><i style={{ height: `${(n / max) * 100}%` }} /><small>{w}</small></span>)}</div><p>Every kept thing is known to the roles next time, so nobody has to explain it again.</p></div>
      <div className="sj-grow-cols">
        {GROWTH.now.map(([who, hue, rows]) => (
          <div key={who} className="nb-well sj-grow-c"><header>{hue === 'neutral' ? <span className="sj-ico"><Shapes /></span> : <BotAvatar bot={{ name: who, avatar: hue }} size="sm" />}<b>{who}</b></header>
            {rows.map(([k, n, d]) => <div key={k}><span>{k}</span><b>{n}</b>{d > 0 ? <em>+{d} this week</em> : <em />}</div>)}</div>
        ))}
      </div>
      <div className="nb-well wk-lines sj-grow-recent">{GROWTH.recent.map(([when, who, what, where]) => <button key={what} className="sj-line" onClick={() => { const s = SUBJECTS.find((x) => x.name === where); if (s) open(s.id) }}><span className="nb-faint">{when}</span><span className="nb-sp"><b>{who}</b> {what}</span><span className="bt-from">{where}</span></button>)}</div>
    </div>
  )
}

function WorkspaceView({ open }: { open: (id: string, focus?: string | null) => void }) {
  const q = SUBJECTS.reduce((n, s) => n + s.questions, 0)
  return (
    <div data-testid="sj-ws">
      <nav className="nb-crumb"><span>Support quality</span><span className="nb-sl">›</span><b>Workspace</b></nav>
      <div className="wk-titlerow"><h1 className="nb-title">Workspace</h1></div>
      <div className="nb-status"><span>Everything sessions have kept in this project.</span><span>· <b>{SUBJECTS.length} subjects</b></span><span>· 3 schedules</span><span className="nb-chip" data-tone="warn">{q} questions waiting</span></div>
      <section className="wk-ws bt-ws bt-ws-plain"><div className="nb-ws-body">
        <h2 className="wk-h">Subjects</h2>
        <div className="nb-well sj-subjects" data-testid="sj-subjects">
          {SUBJECTS.map((s) => { const I = ICON[s.kind]; const assumed = s.facts.filter((f) => f.basis === 'assumed').length
            return (
              <button key={s.id} className="sj-subject" onClick={() => open(s.id)} data-testid="sj-subject">
                <span className="sj-ico"><I /></span>
                <span className="bt-bot-n"><b>{s.name}</b><small>{s.where}</small></span>
                <span className="nb-wh-chip" data-tone={s.env === 'prod' ? 'warn' : undefined}>{s.env}</span>
                <span className="bt-bot-w"><span>{s.summary}</span><small>{s.team}</small></span>
                {assumed > 0 ? <St tone="wait">{assumed} assumed</St> : <span />}
                {s.questions > 0 ? <span className="nb-chip" data-tone="warn">{s.questions} for you</span> : <span />}
              </button>
            ) })}
        </div>
        <h2 className="wk-h">What this workspace knows now</h2>
        <Growth open={open} />
        <h2 className="wk-h">Needs you · {q}</h2>
        <div className="nb-well wk-lines">
          <button className="sj-line" onClick={() => open('conversations')}><span className="nb-dot" data-s="needs_you" /><span className="nb-sp">Your correction on “Weeks over the limit” differs from the new result. Which one stands?</span><span className="bt-from">Support conversations</span></button>
          <button className="sj-line" onClick={() => open('conversations')}><span className="nb-dot" data-s="needs_you" /><span className="nb-sp">“other” counts as a filled code: is that right? 3 outputs say “assumed” until you answer.</span><span className="bt-from">Support conversations</span></button>
          <button className="sj-line" onClick={() => open('store')}><span className="nb-dot" data-s="needs_you" /><span className="nb-sp">Checkout step 2 now says “Shipping”, the kept test expects “Delivery”. Which is right?</span><span className="bt-from">Online store</span></button>
        </div>
        <h2 className="wk-h">Around this project</h2>
        <div className="nb-row sj-around">{([['roles', 'Roles here'], ['proof', 'Does it get better?'], ['team', TEAM.name], ['bank', 'The bank']] as const).map(([k, label]) => <button key={k} className="gl-btn" data-size="sm" onClick={() => open(k)}>{label}</button>)}</div>
      </div></section>
    </div>
  )
}

function Now({ s }: { s: Subject }) {
  const [choice, setChoice] = useState<string | null>(null)
  const flagged = s.tiles.find((t) => t.flag)
  return (
    <>
      {flagged && (
        <div className="nb-well sj-conflict" data-testid="sj-conflict">
          <div className="sj-conflict-h"><b>Your correction and the new result differ</b><span>on {flagged.title} · {flagged.variant}</span></div>
          <div className="sj-two">
            <div data-on={choice === 'mine' || undefined}><h6>Your correction · bea, 24 Nov</h6><p>Week of 9 Nov is <b>not</b> over the limit: the feed was down for three days.</p><small>Kept through runs 13 and 14</small></div>
            <div data-on={choice === 'new' || undefined}><h6>New result · run 14</h6><p>Week of 9 Nov is over the limit at <b>34%</b>, counting the days the feed was down.</p><small>The fact “feed was down 9–11 Nov” was not used by this step</small></div>
          </div>
          <div className="nb-row sj-acts">
            <button className="gl-btn" data-size="sm" data-variant={choice === 'mine' ? 'primary' : undefined} onClick={() => setChoice('mine')}>Keep mine</button>
            <button className="gl-btn" data-size="sm" data-variant={choice === 'new' ? 'primary' : undefined} onClick={() => setChoice('new')}>Take the new result</button>
            <span className="nb-faint">{choice === 'mine' ? 'Kept. Proposed to learn: “exclude days the feed was down” for this step.' : choice === 'new' ? 'Your correction is closed and stays in the history.' : 'Nothing is overwritten until you choose.'}</span>
          </div>
        </div>
      )}
      {[...new Set(s.tiles.map((t) => t.variant))].map((v) => (
        <div key={v}>
          <h2 className="wk-h">{v}</h2>
          <div className="wk-outs">{s.tiles.filter((t) => t.variant === v).map((t, i) => (
            <div key={i} className="wk-out sj-tile">
              <span className="wk-out-t"><span>{t.title}</span>{t.flag && <St tone="wait">{t.flag}</St>}</span>
              <span className="nb-count"><b>{t.big}</b>{t.small}</span>
              <footer>{t.foot}</footer>
            </div>
          ))}</div>
        </div>
      ))}
    </>
  )
}

function VariantForm({ v, onDone }: { v: Variant; onDone: () => void }) {
  return (
    <form className="sj-form" onSubmit={(e) => { e.preventDefault(); onDone() }} data-testid="sj-variant-form">
      <div className="sj-form-h"><b>New variant of {v.useCase}</b><span>The platform team sets which settings exist and their range. You choose the values.</span></div>
      <label><span>Name</span><input defaultValue="Email only, 20%" /></label>
      {v.params.map((p) => (
        <label key={p.key}><span>{p.label}</span>
          {p.choices ? <select defaultValue={p.key === 'channel' ? 'Email' : p.value}>{p.choices.map((c) => <option key={c}>{c}</option>)}</select> : <input defaultValue={p.key === 'limit' ? '20%' : p.value} />}
          <small>{p.choices ? 'fixed choices' : `allowed ${p.bounds}`}</small></label>
      ))}
      <label><span>Schedule</span><select defaultValue="none"><option value="none">Run when I ask</option><option>Every Monday 09:00</option><option>Every day 06:00</option></select><small>a schedule needs an owner</small></label>
      <div className="nb-row sj-acts"><span className="nb-faint">Need another step or another table? That is a request to the platform team.</span><span className="nb-sp" />
        <button type="button" className="gl-btn" data-size="sm" data-variant="ghost" onClick={onDone}>Cancel</button><button className="gl-btn" data-size="sm" data-variant="primary">Save and run</button></div>
    </form>
  )
}

function Variants({ s }: { s: Subject }) {
  const [adding, setAdding] = useState(false)
  return (
    <>
      <div className="wk-sub"><span className="nb-ws-k">{s.variants.length} live</span><span>Each variant keeps one set of outputs and updates it in place on every run.</span><span className="nb-sp" />
        {!adding && <button className="gl-btn" data-size="sm" onClick={() => setAdding(true)} data-testid="sj-new-variant">New variant</button>}</div>
      {adding && <VariantForm v={s.variants[0]} onDone={() => setAdding(false)} />}
      <div className="nb-well sj-variants">
        {s.variants.map((v) => (
          <div key={v.id} className="sj-variant" data-testid="sj-variant">
            <span className="bt-bot-n"><b>{v.name}</b><small>{v.useCase} · {v.version} · {v.role}</small></span>
            <span className="sj-params">{v.params.map((p) => <span key={p.key} className="nb-wh-chip">{p.label}: {p.value}</span>)}</span>
            <span className="bt-bot-w"><span>{v.schedule ?? 'Run when asked'}</span><small>{v.last}</small></span>
            <St tone={v.state}>{v.stateText}</St>
            <button className="gl-btn" data-size="sm">Run now</button>
            {v.upgrade && <div className="sj-upgrade"><b>{v.useCase} v3 is available.</b> {v.upgrade}. Runs stay on {v.version} until someone moves this variant. <button className="nb-linkbtn">See what changed</button> <button className="nb-linkbtn">Move to v3</button></div>}
          </div>
        ))}
      </div>
    </>
  )
}

function Impact({ f, onClose }: { f: Fact; onClose: () => void }) {
  return (
    <div className="sj-impact" data-testid="sj-impact">
      <b>Withdrawing this affects {f.usedBy + 2} things</b>
      <ul>
        <li><St tone="wait">output</St> Missing by week · All channels, 30% · versions 9–14 <small>flagged “built on a withdrawn fact”</small></li>
        <li><St tone="wait">output</St> Weeks over the limit · All channels, 30% · versions 4–6 <small>flagged</small></li>
        <li><St tone="wait">output</St> Missing by week · WhatsApp only, 25% · versions 1–3 <small>flagged</small></li>
        <li><St tone="bad">schedule</St> Every Monday 09:00 <small>paused until the next run without it · owner bea is told</small></li>
        <li><St tone="neutral">summary</St> “What this dataset is” <small>rewritten without it</small></li>
      </ul>
      <div className="nb-row sj-acts"><input className="sj-reason" placeholder="Why is it wrong? (kept with the record)" /><button className="gl-btn" data-size="sm" data-variant="ghost" onClick={onClose}>Cancel</button><button className="gl-btn" data-size="sm" data-variant="primary" onClick={onClose}>Withdraw and rerun</button></div>
    </div>
  )
}

function Knowledge({ s }: { s: Subject }) {
  const [open, setOpen] = useState<string | null>(null)
  const count = (b: Basis) => s.facts.filter((f) => f.basis === b).length
  return (
    <>
      <div className="wk-sub"><span className="nb-ws-k">{s.facts.length} facts</span>
        {(['observed', 'stated', 'assumed'] as const).map((b) => <span key={b} title={BASIS[b].tip}><St tone={BASIS[b].tone}>{count(b)} {BASIS[b].text.toLowerCase()}</St></span>)}
        <span className="nb-sp" /><span className="nb-faint">Only facts marked current are ever given to a role.</span></div>
      <div className="nb-well wk-lines bt-entries sj-facts">
        {s.facts.map((f) => (
          <div key={f.id} className="sj-fact" data-state={f.state} data-testid="sj-fact">
            <span className="nb-sp"><b>{f.title}</b><small>{f.text}</small>
              {f.state === 'disputed' && <small className="sj-warn">Not used by any run until one answer stands. <button className="nb-linkbtn">Settle it</button></small>}
            </span>
            <span title={BASIS[f.basis].tip}><St tone={f.state === 'disputed' ? 'bad' : BASIS[f.basis].tone}>{f.state === 'disputed' ? 'Disputed' : BASIS[f.basis].text}</St></span>
            <span className="nb-wh-chip">{f.scope}</span>
            <span className="bt-src"><span>{f.owner}</span><small>{f.review}</small></span>
            <span className="sj-used">{f.usedBy > 0 ? `used by ${f.usedBy}` : 'not used'}</span>
            <span className="sj-fact-a">
              {f.basis === 'assumed' && <button className="gl-btn" data-size="sm">Confirm</button>}
              <button className="gl-btn" data-size="sm" data-variant="ghost" onClick={() => setOpen(open === f.id ? null : f.id)} data-testid="sj-withdraw">It is wrong</button>
            </span>
            {open === f.id && <Impact f={f} onClose={() => setOpen(null)} />}
          </div>
        ))}
      </div>
    </>
  )
}

function Tests({ s }: { s: Subject }) {
  const counts = s.tests.filter((t) => t.expected !== 'observed').length
  return (
    <>
      <div className="wk-sub"><span className="nb-ws-k">{s.tests.length} of 44 shown</span><span><b>{counts}</b> count for sign-off</span><span>· {s.tests.length - counts} only describe what the site does today</span>
        <span className="nb-sp" /><span className="nb-faint">Kept tests are frozen scripts. No model runs them.</span></div>
      <div className="nb-well wk-lines sj-tests">
        {s.tests.map((t) => (
          <div key={t.id} data-testid="sj-test">
            <span className="nb-dot" data-s={t.status === 'passed' ? 'done' : t.status === 'failed' ? 'failed' : 'idle'} />
            <span className="nb-sp"><b>{t.title}</b>{t.note && <small>{t.note}</small>}</span>
            <span className="bt-from">{t.flow}</span>
            <span className="bt-src"><St tone={EXPECTED[t.expected][1]}>{EXPECTED[t.expected][0]}</St><small>{t.ref}</small></span>
            <St tone={t.status === 'passed' ? 'ok' : t.status === 'failed' ? 'bad' : 'neutral'}>{t.status}</St>
            <span className="sj-fact-a">{t.expected === 'observed' ? <button className="gl-btn" data-size="sm">Confirm expected</button> : t.status === 'failed' ? <button className="gl-btn" data-size="sm">See repair</button> : null}</span>
          </div>
        ))}
      </div>
    </>
  )
}

function Runs({ s }: { s: Subject }) {
  const [open, setOpen] = useState<number | null>(s.runs[0]?.n ?? null)
  return (
    <>
      <div className="wk-sub"><span className="nb-ws-k">{s.runs.length} of {s.runs[0]?.n ?? 0} shown</span><span>Every run keeps a record of exactly what it was given. Records are never deleted.</span></div>
      <div className="nb-well wk-lines sj-runs">
        {s.runs.map((r) => (
          <div key={`${r.variant}${r.n}`} className="sj-run" data-testid="sj-run">
            <button className="sj-run-h" onClick={() => setOpen(open === r.n ? null : r.n)}>
              <span className="nb-dot" data-s={r.tone === 'ok' ? 'done' : r.tone === 'bad' ? 'failed' : 'needs_you'} /><b>Run {r.n}</b><span className="nb-faint">{r.when}</span>
              <span className="nb-sp">{r.variant}</span><span className="bt-from">by {r.by}</span><span>{r.result}</span>
            </button>
            {open === r.n && <dl className="sj-manifest" data-testid="sj-manifest">{r.manifest.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>}
          </div>
        ))}
      </div>
    </>
  )
}

const ISSUE_TONE = { alert: 'bad', watching: 'neutral', fixed: 'ok', 'needs you': 'wait' } as const

function Spark({ data, tone }: { data: number[]; tone: string }) {
  const max = Math.max(...data, 1)
  return <span className="sj-spark" data-tone={tone}>{data.map((n, i) => <i key={i} style={{ height: `${Math.max(8, (n / max) * 100)}%` }} />)}</span>
}

function IssueDetail({ x }: { x: Issue }) {
  const [edit, setEdit] = useState(false)
  const [check, setCheck] = useState(false)
  return (
    <div className="sj-issue-d" data-testid="sj-issue-detail">
      {x.note && <div className="sj-changed"><b>The table changed.</b> {x.note} <button className="gl-btn" data-size="sm" data-variant="primary">Accept v2</button> <button className="gl-btn" data-size="sm">See the change</button></div>}
      <div className="sj-issue-cols">
        <div>
          <h6>What counts · query v{x.versions[0].v}</h6>
          <p className="sj-rule">{x.rule}</p>
          <pre className="sj-sql">{x.query}</pre>
          <div className="nb-row sj-acts">
            <button className="gl-btn" data-size="sm" onClick={() => setEdit(!edit)} data-testid="sj-issue-change">Change what counts</button>
            <button className="gl-btn" data-size="sm" onClick={() => setCheck(!check)} data-testid="sj-issue-check">Keep as a workflow</button>
            <button className="gl-btn" data-size="sm" data-variant="ghost">See 20 examples</button>
            <span className="nb-faint">{x.schedule} · {x.limit}</span>
          </div>
          {check && <KeepAsCheck x={x} onClose={() => setCheck(false)} />}
          {edit && (
            <div className="sj-form sj-issue-edit">
              <label className="sj-wide"><span>Say what should change</span><input defaultValue="Also count replies that round the amount up to the next dollar" /></label>
              <div className="sj-form-h"><span>Before it is saved you will see: the new query next to the old one, how the count changes over the whole history, and 20 examples that are newly counted or no longer counted. The old version is kept and the history is recounted under the new one.</span></div>
              <div className="nb-row sj-acts"><span className="nb-sp" /><button className="gl-btn" data-size="sm" data-variant="ghost" onClick={() => setEdit(false)}>Cancel</button><button className="gl-btn" data-size="sm" data-variant="primary">Preview the change</button></div>
            </div>
          )}
        </div>
        <div>
          <h6>How the query changed</h6>
          <ol className="sj-vers">{x.versions.map((v) => (
            <li key={v.v}><span className="nb-wh-chip">v{v.v}</span><span><b>{v.rule}</b><small>{v.when} · {v.by} · {v.why}</small><small className="sj-effect">{v.effect}</small></span></li>
          ))}</ol>
        </div>
      </div>
    </div>
  )
}

function Issues({ s }: { s: Subject }) {
  const list = s.issues ?? []
  const [open, setOpen] = useState<string | null>(list[0]?.id ?? null)
  const [adding, setAdding] = useState(false)
  return (
    <>
      <div className="wk-sub"><span className="nb-ws-k">{list.length} tracked</span><span>Each issue is one saved query with a history. The list is a table the Data analyst keeps for this subject.</span><span className="nb-sp" />
        {!adding && <button className="gl-btn" data-size="sm" onClick={() => setAdding(true)} data-testid="sj-report">I saw something</button>}</div>
      {adding && (
        <form className="sj-form" onSubmit={(e) => { e.preventDefault(); setAdding(false) }} data-testid="sj-report-form">
          <div className="sj-form-h"><b>Report something you saw</b><span>The Data analyst first checks it against the {list.length} issues already tracked, then counts how often it has happened.</span></div>
          <label className="sj-wide"><span>What did you see?</span><input defaultValue="The reply said “your balance is forty two dollars” but the balance was 42.17" /></label>
          <label><span>An example (optional)</span><input defaultValue="call 88213 · 4 Dec 14:02" /></label>
          <div className="sj-match"><St tone="wait">Looks like</St> <b>Amount is missing the cents</b> · 412 this week, tracked since 18 Nov. <button type="button" className="nb-linkbtn" onClick={() => { setAdding(false); setOpen('cents') }}>Open it</button> or continue if this is different.</div>
          <div className="nb-row sj-acts"><span className="nb-sp" /><button type="button" className="gl-btn" data-size="sm" data-variant="ghost" onClick={() => setAdding(false)}>Cancel</button><button className="gl-btn" data-size="sm" data-variant="primary">Count it as a new issue</button></div>
        </form>
      )}
      <div className="nb-well sj-issues" data-testid="sj-issues">
        <div className="sj-issues-h"><span>Issue</span><span>This week</span><span>Last 8 weeks</span><span>Query</span><span>Owner</span><span /></div>
        {list.map((x) => (
          <div key={x.id} className="sj-issue" data-open={open === x.id || undefined} data-testid="sj-issue">
            <button className="sj-issue-h" onClick={() => setOpen(open === x.id ? null : x.id)}>
              <span className="bt-bot-n"><b>{x.name}</b><small>{x.since}</small></span>
              <span className="bt-bot-n"><b>{x.rate}</b><small>{x.count}</small></span>
              <Spark data={x.trend} tone={ISSUE_TONE[x.state]} />
              <span className="nb-wh-chip">v{x.versions[0].v}</span>
              <span className="nb-faint">{x.owner}</span>
              <St tone={ISSUE_TONE[x.state]}>{x.state === 'alert' ? 'over its limit' : x.state}</St>
            </button>
            {open === x.id && <IssueDetail x={x} />}
          </div>
        ))}
      </div>
    </>
  )
}

/** Watching the UI tester drive a browser: its steps on the left, what it reads on the page on the right, what it learned underneath. */
function LiveRun() {
  const [at, setAt] = useState(LIVE.steps.length - 1)
  const st = LIVE.steps[at]
  return (
    <div data-testid="sj-live">
      <div className="wk-sub"><St tone="wait">running</St><b>{LIVE.title}</b><span className="nb-faint">{LIVE.by} · signed in as {LIVE.signedIn}</span><span className="nb-sp" /><button className="gl-btn" data-size="sm">Pause</button><button className="gl-btn" data-size="sm">Stop</button></div>
      <div className="sj-live">
        <ol className="sj-live-steps">
          {LIVE.steps.map((x, i) => <li key={i} data-on={at === i || undefined} data-now={i === LIVE.steps.length - 1 || undefined}><button onClick={() => setAt(i)} data-testid="sj-live-step"><span className="sj-n">{i + 1}</span><span><code>{x.tool}</code><b>{x.arg}</b><small>{x.found}</small></span></button></li>)}
          {LIVE.left.map((t, i) => <li key={t} data-todo><span className="sj-n">{LIVE.steps.length + i + 1}</span><span><small>{t}</small></span></li>)}
        </ol>
        <div className="sj-live-main">
          <div className="sj-browser">
            <header><i /><i /><i /><span>{st.url}</span><em>step {at + 1} · screenshot and video saved</em></header>
            <div className="sj-wire">{st.wire.map(([kind, label, hot], i) => <div key={i} data-kind={kind} data-hot={hot || undefined}>{label}</div>)}</div>
            <footer>This is what the tester reads: the page’s headings, fields, buttons and tables by name. The outlined item is what this step used.</footer>
          </div>
          <div className="nb-well wk-lines sj-learned"><div><b>Learned on this step</b><span className="nb-sp" /><span className="nb-faint">added to the site map as it goes</span></div>
            {st.learned.map(([t, basis]) => <div key={t}><span className="nb-sp">{t}</span><St tone={basis === 'observed' ? 'ok' : 'wait'}>{basis === 'observed' ? 'recorded by the platform' : 'the tester’s reading · assumed'}</St></div>)}</div>
        </div>
      </div>
    </div>
  )
}

const PAGE_TONE = { same: ['same as before', 'neutral'], changed: ['changed', 'wait'], new: ['new · this run', 'ok'], unreached: ['not reached', 'bad'] } as const
function SiteMap() {
  const [open, setOpen] = useState('/cart')
  const pg = SITE.find((p) => p.path === open)!
  const n = (k: string) => SITE.filter((p) => p.state === k).length
  return (
    <div data-testid="sj-site">
      <div className="wk-sub"><span className="nb-ws-k">{SITE.length} pages</span><span>{n('new')} new in the run going on now · {n('changed')} changed since the last read · {n('unreached')} not reached</span><span className="nb-sp" /><button className="gl-btn" data-size="sm">Read the whole site again</button></div>
      <div className="sj-site">
        <div className="nb-well sj-tree">
          {SITE.map((p) => <button key={p.path} className="sj-page-row" data-on={open === p.path || undefined} style={{ paddingLeft: 14 + p.depth * 22 }} onClick={() => setOpen(p.path)} data-testid="sj-site-page">
            <span className="bt-bot-n"><b>{p.path}</b><small>{p.title} · {p.via}</small></span><span className="nb-faint">{p.has}</span><span className="nb-faint">{p.tests} tests</span><St tone={PAGE_TONE[p.state][1]}>{PAGE_TONE[p.state][0]}</St></button>)}
        </div>
        <div className="nb-well sj-page-d" data-testid="sj-site-detail">
          <header><b>{pg.path}</b><span className="nb-faint">{pg.title} · last read {pg.read}</span></header>
          {pg.purpose && <p>{pg.purpose} <St tone="wait">assumed</St></p>}
          {pg.change && <div className="sj-changed"><b>Changed.</b> {pg.change}</div>}
          {pg.elements ? <>
            <h6>What is on it</h6>
            <div className="sj-grid" style={{ gridTemplateColumns: '1.1fr 1fr 1.6fr auto' }}>{['Name', 'Kind', 'Found by', 'Tests'].map((h) => <span key={h} className="sj-grid-h">{h}</span>)}{pg.elements.flatMap((r, i) => r.map((c, j) => <span key={`${i}-${j}`}>{c}</span>))}</div>
            <h6>Where it goes</h6>
            <div className="sj-grid" style={{ gridTemplateColumns: '1.4fr 1fr' }}>{pg.goes!.flatMap(([a, to], i) => [<span key={`a${i}`}>{a}</span>, <span key={`t${i}`}><button className="nb-linkbtn" onClick={() => setOpen(to)}>{to}</button></span>])}</div>
          </> : <p className="nb-faint">{pg.state === 'unreached' ? 'The link exists but test-customer is not allowed in. Give the tester a sign-in that can open it, or mark it out of scope.' : `Reached by: ${pg.via}. On it: ${pg.has}. Open /cart in this demo for the full detail.`}</p>}
        </div>
      </div>
      <p className="bt-none sj-hint">The map is built as the tester moves. The platform records each page the browser lands on, what is on it and how it got there. The tester only adds what a page is for, marked “assumed” until someone confirms. On every later run each page is compared with the map, so a change shows up here before a test fails.</p>
    </div>
  )
}

/** Any other table the subject keeps: same component, whatever the columns are. */
function TableCard({ t }: { t: KeptTable }) {
  const [adding, setAdding] = useState(false)
  return (
    <div className="nb-well sj-table" data-testid="sj-table">
      <header><b>{t.name}</b><span className="nb-faint">{t.by} · {t.note}</span><span className="nb-sp" /><button className="gl-btn" data-size="sm" onClick={() => setAdding(!adding)} data-testid="sj-add-col">Add a column</button><button className="gl-btn" data-size="sm" data-variant="ghost">History</button></header>
      {adding && t.draftCol && <div className="sj-changed"><b>Draft change.</b> Add column “{t.draftCol}”. The 3 existing rows stay as they are and the new column starts empty. Nothing that reads this table breaks. <button className="gl-btn" data-size="sm" data-variant="primary" onClick={() => setAdding(false)}>Apply</button> <button className="gl-btn" data-size="sm" onClick={() => setAdding(false)}>Discard</button></div>}
      <div className="sj-grid" style={{ gridTemplateColumns: `repeat(${t.cols.length}, minmax(0, 1fr))` }}>
        {t.cols.map(([n, type]) => <span key={n} className="sj-grid-h">{n}<small>{type}</small></span>)}
        {t.rows.flatMap((r, i) => r.map((c, j) => <span key={`${i}-${j}`}>{c}</span>))}
      </div>
    </div>
  )
}

function Tables({ s }: { s: Subject }) {
  const more = TABLES[s.id] ?? []
  const names = ['Issues', ...more.map((t) => t.name)]
  const [on, setOn] = useState('Issues')
  const t = more.find((x) => x.name === on)
  return (
    <>
      <div className="nb-row sj-tabs" data-testid="sj-tables">{names.map((n) => <button key={n} className="nb-chip" data-on={on === n || undefined} onClick={() => setOn(n)} data-testid="sj-table-pick">{n}</button>)}<button className="nb-chip sj-new">New table</button><span className="nb-sp" /><span className="nb-faint">A role creates a table when you ask it to keep a list of anything. Columns: text, number, date, person, status, query, trend.</span></div>
      {t ? <TableCard t={t} /> : <Issues s={s} />}
    </>
  )
}

function SubjectView({ s, back, fresh, focusId, setFocus }: { s: Subject; back: () => void; fresh: () => void; focusId: string | null; setFocus: (id: string | null) => void }) {
  const focus = (LOADABLE[s.id] ?? []).find((t) => t.id === focusId) ?? null
  const project = PROJECT
  const [tab, setTab] = useState<Tab>(s.issues ? 'issues' : 'now')
  const tabs: [Tab, string][] = [...(s.kind === 'Site' ? [['live', 'Live run'] as [Tab, string], ['site', `Site map · ${SITE.length}`] as [Tab, string]] : []), ...(s.issues ? [['issues', `Tables · ${1 + (TABLES[s.id]?.length ?? 0)}`] as [Tab, string]] : []), ['now', 'Now'], ['variants', `Variants · ${s.variants.length}`], ['knowledge', `Knowledge · ${s.facts.length}`], ...(s.tests.length ? [['tests', 'Tests · 44'] as [Tab, string]] : []), ['runs', 'Runs'], ...(ACTIVITY[s.id] ? [['activity', 'Activity'] as [Tab, string]] : [])]
  const I = ICON[s.kind]
  return (
    <>
      <nav className="nb-crumb"><a href="#">{project.name}</a><span className="nb-sl">›</span><button className="nb-linkbtn" onClick={back}>Workspace</button><span className="nb-sl">›</span><b>{s.name}</b></nav>
      <div className="wk-titlerow bt-titlerow"><span className="sj-ico" data-size="lg"><I /></span><h1 className="nb-title">{s.name}</h1><span className="nb-wh-chip" data-tone={s.env === 'prod' ? 'warn' : undefined}>{s.env}</span></div>
      <div className="nb-status"><span>{s.kind}</span><span>· {s.where}</span><span>· {s.team}</span><span>· {s.summary}</span>{s.questions > 0 && <span className="nb-chip" data-tone="warn">{s.questions} for you</span>}</div>
      <Ask key={focusId ?? 'none'} s={s} goIssue={() => setTab('issues')} goLive={() => setTab('live')} focus={focus} setFocus={setFocus} home={fresh} />
      <section className="wk-ws bt-ws">
        <div className="nb-ws-head" role="tablist">{tabs.map(([k, label]) => <button key={k} role="tab" className="nb-ws-tab" aria-selected={tab === k} onClick={() => setTab(k)} data-testid="sj-tab" data-tab={k}>{label}</button>)}</div>
        <div className="nb-ws-body" role="tabpanel">
          {tab === 'live' && <LiveRun />}
          {tab === 'site' && <SiteMap />}
          {tab === 'activity' && <Activity s={s} />}
          {tab === 'issues' && <Tables s={s} />}
          {tab === 'now' && <Now s={s} />}
          {tab === 'variants' && <Variants s={s} />}
          {tab === 'knowledge' && (s.facts.length ? <Knowledge s={s} /> : <p className="wk-empty">Nothing in the demo for this subject.</p>)}
          {tab === 'tests' && <Tests s={s} />}
          {tab === 'runs' && (s.runs.length ? <Runs s={s} /> : <p className="wk-empty">Nothing in the demo for this subject.</p>)}
        </div>
      </section>
    </>
  )
}

function Proof({ back }: { back: () => void }) {
  const project = PROJECT
  return (
    <>
      <nav className="nb-crumb"><a href="#">{project.name}</a><span className="nb-sl">›</span><button className="nb-linkbtn" onClick={back}>Workspace</button><span className="nb-sl">›</span><b>Proof</b></nav>
      <div className="wk-titlerow"><h1 className="nb-title">Does it get better?</h1></div>
      <div className="nb-status"><span>30 tasks with answers written by an analyst</span><span>· on a frozen copy of the data</span><span>· {PROOF.when}</span></div>
      <section className="wk-ws bt-ws bt-ws-plain"><div className="nb-ws-body" data-testid="sj-proof">
        <h2 className="wk-h">Share of tasks answered correctly</h2>
        <div className="nb-well sj-proof">
          <div className="sj-proof-h"><span /><span>10 repeated tasks</span><span>10 new questions</span><span>10 traps</span><span>Questions asked per task</span></div>
          {PROOF.rows.map((r) => (
            <div key={r.arm} data-us={r.arm === 'This workplace' || undefined}>
              <span className="bt-bot-n"><b>{r.arm}</b><small>{r.note}</small></span>
              {[r.repeats, r.fresh, r.traps].map((n, i) => <span key={i} className="sj-bar"><i style={{ width: `${n}%` }} /><b>{n}%</b></span>)}
              <span className="sj-q">{r.questions}</span>
            </div>
          ))}
        </div>
        <p className="bt-none sj-hint">Traps are tasks where something changed after it was learned: a renamed column, a withdrawn decision, a new definition.</p>
        <h2 className="wk-h">Pass marks</h2>
        <div className="nb-well wk-lines">{PROOF.marks.map(([t, v, ok]) => <div key={t}><span className="nb-dot" data-s={ok ? 'done' : 'failed'} /><span className="nb-sp">{t}</span><b>{v}</b><St tone={ok ? 'ok' : 'bad'}>{ok ? 'met' : 'not met'}</St></div>)}</div>
        <p className="bt-none sj-hint">One mark is not met, so nothing new is kept without a second approver until it is.</p>
      </div></section>
    </>
  )
}

function TeamView({ open }: { open: (id: string | null) => void }) {
  return (
    <>
      <nav className="nb-crumb"><button className="nb-linkbtn" onClick={() => open('bank')}>The bank</button><span className="nb-sl">›</span><b>{TEAM.name}</b></nav>
      <div className="wk-titlerow"><h1 className="nb-title">{TEAM.name}</h1></div>
      <div className="nb-status"><span><b>{TEAM.projects.length} projects</b></span><span>· {TEAM.people} people</span><span>· the same 3 roles work in every project</span></div>
      <section className="wk-ws bt-ws bt-ws-plain"><div className="nb-ws-body" data-testid="sj-team">
        <h2 className="wk-h">Projects</h2>
        <div className="nb-well sj-projects">
          {TEAM.projects.map((p) => (
            <button key={p.id} className="sj-subject" onClick={() => p.here && open('workspace')} data-here={p.here || undefined}>
              <span className="bt-bot-n"><b>{p.name}</b><small>{p.about}</small></span>
              <span>{p.subjects} subjects</span><span>{p.variants} variants · {p.schedules} schedules</span><span>{p.facts} facts</span><span className="nb-faint">{p.people} people</span>
              {p.questions > 0 ? <span className="nb-chip" data-tone="warn">{p.questions} waiting</span> : <span />}
            </button>
          ))}
        </div>
        <p className="bt-none sj-hint">A project is a wall. Its connections, facts, kept tests and run records are seen only by its members and are never used by a run in another project.</p>
        <h2 className="wk-h">When to open a new project</h2>
        <div className="nb-well wk-lines">
          <div><St tone="ok">New project</St><span className="nb-sp">Different data access, different people allowed to see it, or a different area of the business.</span></div>
          <div><St tone="neutral">New subject</St><span className="nb-sp">Another table, another site, or the same site in another environment. Stays in the project.</span></div>
          <div><St tone="neutral">New variant</St><span className="nb-sp">The same check with a different limit, channel or schedule. Stays on the subject.</span></div>
        </div>
      </div></section>
    </>
  )
}

function RolesView({ open }: { open: (id: string | null) => void }) {
  return (
    <>
      <nav className="nb-crumb"><button className="nb-linkbtn" onClick={() => open('team')}>{TEAM.name}</button><span className="nb-sl">›</span><button className="nb-linkbtn" onClick={() => open('workspace')}>Support quality</button><span className="nb-sl">›</span><b>Roles</b></nav>
      <div className="wk-titlerow"><h1 className="nb-title">Roles in this project</h1></div>
      <div className="nb-status"><span>The definition comes from the bank and is the same everywhere.</span><span>· What a role knows is this project’s and stays here.</span></div>
      <section className="wk-ws bt-ws bt-ws-plain"><div className="nb-ws-body" data-testid="sj-roles">
        <div className="sj-rolegrid">
          {ROLES.map((r) => (
            <div key={r.name} className="nb-well sj-role">
              <header><BotAvatar bot={{ name: r.name, avatar: r.hue }} size="lg" /><span className="bt-bot-n"><b>{r.name}</b><small>works in {r.projects} projects across the bank</small></span></header>
              <div className="sj-half"><h6>From the bank · same in every project</h6>
                <dl><div><dt>Definition</dt><dd>{r.def}</dd></div><div><dt>Use cases</dt><dd>{r.cases}</dd></div><div><dt>Tools and limits</dt><dd>set by platform</dd></div></dl></div>
              <div className="sj-half" data-mine><h6>Learned here · stays in this project</h6>
                <dl><div><dt>Works on</dt><dd>{r.here.subjects}</dd></div><div><dt>Facts</dt><dd>{r.here.facts}{r.here.assumed ? ` · ${r.here.assumed} assumed` : ''}</dd></div><div><dt>Procedures</dt><dd>{r.here.skills}</dd></div><div><dt>Runs</dt><dd>{r.here.runs}</dd></div></dl></div>
            </div>
          ))}
        </div>
        <h2 className="wk-h">How a role learns here</h2>
        <div className="nb-well wk-lines">
          <div><b className="sj-n">1</b><span className="nb-sp">Before a run it is given this subject’s current facts, and nothing from other projects.</span></div>
          <div><b className="sj-n">2</b><span className="nb-sp">During the run it notes what it had to find out, and asks a person when it cannot decide.</span></div>
          <div><b className="sj-n">3</b><span className="nb-sp">After the run it proposes what to keep. A person confirms, and the fact is saved on the subject.</span></div>
          <div><b className="sj-n">4</b><span className="nb-sp">The next run on that subject, by any role in this project, starts with it.</span></div>
        </div>
      </div></section>
    </>
  )
}

function BankView() {
  return (
    <>
      <nav className="nb-crumb"><b>The bank</b></nav>
      <div className="wk-titlerow"><h1 className="nb-title">What the platform team provides</h1></div>
      <div className="nb-status"><span><b>3 roles</b></span><span>· {BANK.cases.length} use cases</span><span>· used in 41 projects</span><span>· projects pick and set these; they cannot change them</span></div>
      <section className="wk-ws bt-ws bt-ws-plain"><div className="nb-ws-body" data-testid="sj-bank">
        <h2 className="wk-h">Use cases</h2>
        <div className="nb-well sj-cases">
          {BANK.cases.map((c) => (
            <div key={c.name}><span className="bt-bot-n"><b>{c.name}</b><small>{c.role}</small></span><span className="nb-wh-chip">{c.version}</span>
              <span className="nb-faint">settings: {c.settings}</span><span>{c.projects} projects</span>{c.onOld > 0 ? <St tone="wait">{c.onOld} still on the old version</St> : <St tone="ok">all current</St>}</div>
          ))}
        </div>
        <h2 className="wk-h">Known across the bank · {BANK.shared.length}</h2>
        <div className="nb-well wk-lines bt-entries">{BANK.shared.map((f) => <div key={f.title}><span className="nb-sp"><b>{f.title}</b><small>{f.from}</small></span><span className="sj-used">used by {f.used} projects</span></div>)}</div>
        <p className="bt-none sj-hint">Nothing reaches this list on its own. A project proposes a fact, the platform team removes any data from it and approves it. Projects can read these and cannot edit them.</p>
        <h2 className="wk-h">Requests from projects</h2>
        <div className="nb-well wk-lines">{BANK.requests.map((r) => <div key={r.title}><span className="nb-sp">{r.title}</span><span className="bt-from">{r.from}</span><St tone={r.state.startsWith('shipped') ? 'ok' : 'wait'}>{r.state}</St></div>)}</div>
      </div></section>
    </>
  )
}

function Place({ title, status, children, testId }: { title: string; status: ReactNode; children: ReactNode; testId: string }) {
  return (
    <>
      <nav className="nb-crumb"><span>Support quality</span><span className="nb-sl">›</span><b>{title}</b></nav>
      <div className="wk-titlerow"><h1 className="nb-title">{title}</h1></div>
      <div className="nb-status">{status}</div>
      <section className="wk-ws bt-ws bt-ws-plain"><div className="nb-ws-body" data-testid={testId}>{children}</div></section>
    </>
  )
}

function FindingsView() {
  return (
    <Place title="Findings" testId="sj-findings" status={<><span><b>{FINDINGS.length} since you last looked</b></span><span>· what the roles produced, across every subject</span><span>· drafts disappear unless kept</span></>}>
      <div className="nb-well wk-lines sj-find">
        {FINDINGS.map((f) => (
          <div key={f.title}><span className="nb-wh-chip">{f.kind}</span><span className="nb-sp"><b>{f.title}</b><small>{f.detail}</small></span><span className="bt-from">{f.subject}</span>
            <span className="bt-src"><span>{f.by}</span><small>{f.when}</small></span>{f.kept ? <St tone={f.state}>kept</St> : <button className="gl-btn" data-size="sm">Keep</button>}</div>
        ))}
      </div>
    </Place>
  )
}

function ChecksView({ open }: { open: (id: string, focus?: string | null) => void }) {
  return (
    <Place title="Workflows" testId="sj-checks" status={<><span><b>{CHECKS.length} workflows</b></span><span>· built by a role from a request, from steps the platform allows</span><span>· they run in the workflow engine, not in the model</span></>}>
      <div className="nb-well sj-checks">
        <div className="sj-issues-h"><span>Workflow</span><span>Steps</span><span>Runs</span><span>Last result</span><span /></div>
        {CHECKS.map((c) => (
          <div key={c.name} className="sj-check"><span className="bt-bot-n"><b>{c.name}</b><small>built by {c.by}</small><small><button className="nb-linkbtn" onClick={() => open(c.subject, c.focus)} data-testid="sj-wf-load">Load into Ask</button> · <button className="nb-linkbtn">Open in the workflow editor</button></small></span>
            <span className="bt-bot-n"><span className="sj-chain">{c.steps.map((n, i) => <i key={i}>{n}</i>)}</span><small>{c.from} · <span className="nb-wh-chip">{c.pin}</span>{c.newer && <> <span className="nb-wh-chip" data-tone="warn">{c.newer}</span> <button className="nb-linkbtn">See what changes</button></>}</small></span>
            <span>{c.schedule}</span><span className="nb-faint">{c.last}</span><St tone={c.state}>{c.stateText}</St></div>
        ))}
      </div>
      <p className="bt-none sj-hint">A workflow keeps using the exact query or test suite version it was built on. A newer version is offered here with what would change. Asking a role to change a workflow makes a draft copy; the live one keeps running until you apply it.</p>
      <h2 className="wk-h">Steps a role may use</h2>
      <div className="nb-well wk-lines">{[['Triggers', 'Schedule, Webhook, Form, Start'], ['Reads', 'Run saved query, Read table, Run kept tests'], ['Logic', 'If, Switch, Loop, Wait, Merge'], ['Writes inside the project', 'Add row, Update row'], ['Reaches people', 'Send email, Approval'], ['Reaches other systems', 'HTTP request, only to connections the project already has']].map(([t, d]) => <div key={t}><b>{t}</b><span className="nb-sp nb-faint">{d}</span></div>)}</div>
    </Place>
  )
}

function TasksView() {
  return (
    <Place title="Tasks" testId="sj-tasks" status={<><span><b>{TASKS.length} waiting on people</b></span><span>· approvals, questions from the roles, confirmations</span><span className="nb-chip" data-tone="warn">1 for you</span></>}>
      <div className="nb-well wk-lines sj-find">
        {TASKS.map((t) => <div key={t.what} data-mine={t.who === 'you' || undefined}><span className="nb-wh-chip" data-tone={t.kind.includes('pproval') ? 'warn' : undefined}>{t.kind}</span><span className="nb-sp"><b>{t.what}</b><small>{t.from}</small></span><span className="bt-src"><span>for {t.who}</span><small>{t.due}</small></span><button className="gl-btn" data-size="sm">Open</button></div>)}
      </div>
    </Place>
  )
}

function PagesView() {
  const issues = SUBJECTS[0].issues ?? []
  return (
    <Place title="Apps" testId="sj-pages" status={<><span><b>1 app</b></span><span>· built by a role from a request; an app reads tables and workflow results and never runs a query itself</span></>}>
      <div className="nb-well sj-page">
        <header><b>IVR quality</b><span className="nb-faint">built by the Data analyst from priya’s request · reads 2 workflows and the Issues table · updated today 07:00</span><span className="nb-sp" /><button className="gl-btn" data-size="sm">Share with the team</button><button className="gl-btn" data-size="sm" data-variant="ghost">Open in the app builder</button></header>
        <div className="wk-outs">
          <div className="wk-out sj-tile"><span className="wk-out-t"><span>Missing cents</span><St tone="bad">over its limit</St></span><span className="nb-count"><b>1.8%</b>limit 0.5%</span><footer>check on query v2 · v3 available</footer></div>
          <div className="wk-out sj-tile"><span className="wk-out-t"><span>Due date as a number</span></span><span className="nb-count"><b>0.3%</b>limit 1%</span><footer>check on query v1</footer></div>
          <div className="wk-out sj-tile"><span className="wk-out-t"><span>Open issues</span></span><span className="nb-count"><b>3</b>of 4 tracked</span><footer>1 needs a person</footer></div>
        </div>
        <div className="sj-page-list">{issues.map((x) => <div key={x.id}><span className="nb-sp">{x.name}</span><Spark data={x.trend} tone={ISSUE_TONE[x.state]} /><b>{x.rate}</b><St tone={ISSUE_TONE[x.state]}>{x.state === 'alert' ? 'over its limit' : x.state}</St></div>)}</div>
      </div>
      <p className="bt-none sj-hint">Ask on any subject: “make an app that shows…”. The role plans it from parts the app builder already has (tiles, table view, chart, form, button) and you approve the plan before it is built.</p>
    </Place>
  )
}

function ProjectView({ open }: { open: (id: string | null) => void }) {
  const group = (title: string, rows: string[][], add: string) => (
    <>
      <div className="wk-sub sj-src-h"><span className="nb-ws-k">{title}</span><span className="nb-sp" /><button className="gl-btn" data-size="sm">{add}</button></div>
      <div className="nb-well wk-lines">{rows.map(([n, d, sub]) => <div key={n}><b>{n}</b><span className="nb-sp nb-faint">{d}</span><span className="bt-from">used by {sub}</span></div>)}</div>
    </>
  )
  return (
    <Place title="Project" testId="sj-project" status={<><span><b>Support quality</b></span><span>· {TEAM.name}</span><span>· 6 members</span><button className="nb-linkbtn" onClick={() => open('roles')}>3 roles</button></>}>
      <h2 className="wk-h">Sources · what subjects are built on</h2>
      {group('Databases', SOURCES.databases, 'Add a connection')}
      {group('Sites', SOURCES.sites, 'Add a site')}
      {group('Repositories', SOURCES.repos, 'Add a folder')}
      {group('Files', SOURCES.files, 'Upload a file')}
      <p className="bt-none sj-hint">An uploaded file counts as “stated” by whoever uploaded it. Replacing a file flags everything that was built on the old one.</p>
      <h2 className="wk-h">Settings</h2>
      <div className="nb-well wk-lines">{[['Members', 'you, bea, priya, jon, maya, sam'], ['Second approver for rules and writes', 'required · anyone but the person who asked'], ['Drafts', 'removed after 7 days unless kept'], ['Limits', '40 facts and 20 tracked items per subject · set by the platform team']].map(([k, v]) => <div key={k}><b>{k}</b><span className="nb-sp nb-faint">{v}</span></div>)}</div>
    </Place>
  )
}

export function SubjectsPage() {
  const [pick, setPickRaw] = useState<string | null>(null)
  const [focusId, setFocus] = useState<string | null>(null)
  const [fresh, setFresh] = useState<Session | null>(null)
  const setPick = (id: string | null, focus: string | null = null) => { setPickRaw(id); setFocus(focus) }
  const start = (subject: string, ask: string) => {
    const sub = SUBJECTS.find((x) => x.id === subject)!
    setFresh({ id: 'ses-new', title: ask.length > 46 ? `${ask.slice(0, 46)}…` : ask, when: 'now', group: 'Today', roles: [ROLE_OF[sub.kind] as RoleName], state: 'draft', note: 'just started', subject, ask, adds: [] }); setPick('ses-new')
  }
  const s = SUBJECTS.find((x) => x.id === pick)
  const ses = pick === 'ses-new' ? fresh : SESSIONS.find((x) => x.id === pick)
  const toWs = () => setPick('workspace')
  return (
    <BotFrame testId="subjects-page" left={<Left pick={pick} open={setPick} extra={fresh} />}>
      <div className="sj-demo">Demo data. The tool calls, tables, workflows and apps shown here are not wired to the engine yet.</div>
      {ses ? <SessionView key={ses.id + ses.title} x={ses} open={setPick} fresh={() => setPick(null)} /> : pick === 'workspace' ? <WorkspaceView open={setPick} /> : pick === 'findings' ? <FindingsView /> : pick === 'checks' ? <ChecksView open={setPick} /> : pick === 'tasks' ? <TasksView /> : pick === 'pages' ? <PagesView /> : pick === 'project' ? <ProjectView open={setPick} /> : pick === 'bank' ? <BankView /> : pick === 'team' ? <TeamView open={setPick} /> : pick === 'roles' ? <RolesView open={setPick} /> : pick === 'proof' ? <Proof back={toWs} /> : s ? <SubjectView key={s.id} s={s} back={toWs} fresh={() => setPick(null)} focusId={focusId} setFocus={setFocus} /> : <NewSession start={start} />}
    </BotFrame>
  )
}
