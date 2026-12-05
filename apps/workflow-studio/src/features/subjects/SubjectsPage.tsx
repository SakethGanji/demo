/**
 * `/p/$project/workplace`: the workplace organised by subject (PLAN-BOTS-REVIEW.md section 3). A subject is the
 * long-lived thing the work is about: one site, one dataset, one process. Its live outputs, variants, knowledge,
 * kept tests and run records all sit on it, so the workplace grows by subject instead of by a list of works.
 * Demo data only (`demo.ts`): the tables behind these screens are not built.
 */
import { useState } from 'react'
import { Link } from '@tanstack/react-router'
import { Database, Globe, Workflow } from 'lucide-react'
import { useProjectCtx } from '@/features/project/ProjectContext'
import { BotFrame } from '@/features/bots/BotBits'
import { PROOF, SUBJECTS, type Basis, type Fact, type Subject, type Variant } from './demo'
import '@/features/notebook/notebook.css'
import '@/features/workspace/work.css'
import '@/features/bots/bots.css'
import './subjects.css'

const ICON = { Site: Globe, Dataset: Database, Process: Workflow }
const BASIS: Record<Basis, { text: string; tone: string; tip: string }> = {
  observed: { text: 'Observed', tone: 'ok', tip: 'Read directly from the system. Re-checked on every run.' },
  stated: { text: 'Stated', tone: 'neutral', tip: 'A person said so. It has an owner and a date to ask again.' },
  assumed: { text: 'Assumed', tone: 'wait', tip: 'The bot’s own reading. Outputs built on it say so until an owner confirms.' },
}
const EXPECTED = { requirement: ['Requirement', 'ok'], decision: ['Decision', 'ok'], observed: ['Only observed', 'wait'] } as const
type Tab = 'now' | 'variants' | 'knowledge' | 'tests' | 'runs'

function St({ tone, children }: { tone: string; children: React.ReactNode }) { return <span className="nb-st" data-tone={tone}>{children}</span> }

function Left({ pick, open }: { pick: string | null; open: (id: string | null) => void }) {
  return (
    <aside className="nb-outline" data-testid="sj-left">
      <button className="gl-btn wk-new" data-variant="ghost" onClick={() => open(null)}>Workplace</button>
      {(['Dataset', 'Site', 'Process'] as const).map((k) => (
        <div key={k} className="nb-ol wk-ol">
          <h6>{k === 'Process' ? 'Processes' : `${k}s`}<span>{SUBJECTS.filter((s) => s.kind === k).length}</span></h6>
          <ol>{SUBJECTS.filter((s) => s.kind === k).map((s) => (
            <li key={s.id} data-on={pick === s.id || undefined}><button onClick={() => open(s.id)}>
              <span className="nb-dot" data-s={s.questions ? 'needs_you' : 'done'} /><span className="nb-ot">{s.name}</span><small>{s.env}</small>
            </button></li>
          ))}</ol>
        </div>
      ))}
      <div className="nb-ol wk-ol"><h6>Proof</h6><ol><li data-on={pick === 'proof' || undefined}><button onClick={() => open('proof')}><span className="nb-dot" data-s="done" /><span className="nb-ot">Does it get better?</span></button></li></ol></div>
    </aside>
  )
}

function Home({ open }: { open: (id: string) => void }) {
  const { project, slug } = useProjectCtx()
  const q = SUBJECTS.reduce((n, s) => n + s.questions, 0)
  return (
    <>
      <nav className="nb-crumb"><Link to="/p/$project" params={{ project: slug }}>{project.name}</Link><span className="nb-sl">›</span><b>Workplace</b></nav>
      <div className="wk-titlerow"><h1 className="nb-title">Workplace</h1></div>
      <div className="nb-status"><span><b>{SUBJECTS.length} subjects</b></span><span>· 4 variants live</span><span>· 3 schedules</span><span className="nb-chip" data-tone="warn">{q} questions waiting</span></div>
      <section className="wk-ws bt-ws bt-ws-plain"><div className="nb-ws-body">
        <h2 className="wk-h">What you look after</h2>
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
        <p className="bt-none sj-hint">A subject is one site, one dataset or one process in one environment. The platform team adds them; you choose what runs on them and with which settings.</p>

        <h2 className="wk-h">Needs you · {q}</h2>
        <div className="nb-well wk-lines">
          <button className="sj-line" onClick={() => open('conversations')}><span className="nb-dot" data-s="needs_you" /><span className="nb-sp">Your correction on “Weeks over the limit” differs from the new result. Which one stands?</span><span className="bt-from">Support conversations</span></button>
          <button className="sj-line" onClick={() => open('conversations')}><span className="nb-dot" data-s="needs_you" /><span className="nb-sp">“other” counts as a filled code: is that right? 3 outputs say “assumed” until you answer.</span><span className="bt-from">Support conversations</span></button>
          <button className="sj-line" onClick={() => open('store')}><span className="nb-dot" data-s="needs_you" /><span className="nb-sp">Checkout step 2 now says “Shipping”, the kept test expects “Delivery”. Which is right?</span><span className="bt-from">Online store</span></button>
        </div>
      </div></section>
    </>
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

function SubjectView({ s, back }: { s: Subject; back: () => void }) {
  const { project, slug } = useProjectCtx()
  const [tab, setTab] = useState<Tab>('now')
  const tabs: [Tab, string][] = [['now', 'Now'], ['variants', `Variants · ${s.variants.length}`], ['knowledge', `Knowledge · ${s.facts.length}`], ...(s.tests.length ? [['tests', 'Tests · 44'] as [Tab, string]] : []), ['runs', 'Runs']]
  const I = ICON[s.kind]
  return (
    <>
      <nav className="nb-crumb"><Link to="/p/$project" params={{ project: slug }}>{project.name}</Link><span className="nb-sl">›</span><button className="nb-linkbtn" onClick={back}>Workplace</button><span className="nb-sl">›</span><b>{s.name}</b></nav>
      <div className="wk-titlerow bt-titlerow"><span className="sj-ico" data-size="lg"><I /></span><h1 className="nb-title">{s.name}</h1><span className="nb-wh-chip" data-tone={s.env === 'prod' ? 'warn' : undefined}>{s.env}</span></div>
      <div className="nb-status"><span>{s.kind}</span><span>· {s.where}</span><span>· {s.team}</span><span>· {s.summary}</span>{s.questions > 0 && <span className="nb-chip" data-tone="warn">{s.questions} for you</span>}</div>
      <section className="wk-ws bt-ws">
        <div className="nb-ws-head" role="tablist">{tabs.map(([k, label]) => <button key={k} role="tab" className="nb-ws-tab" aria-selected={tab === k} onClick={() => setTab(k)} data-testid="sj-tab" data-tab={k}>{label}</button>)}</div>
        <div className="nb-ws-body" role="tabpanel">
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
  const { project, slug } = useProjectCtx()
  return (
    <>
      <nav className="nb-crumb"><Link to="/p/$project" params={{ project: slug }}>{project.name}</Link><span className="nb-sl">›</span><button className="nb-linkbtn" onClick={back}>Workplace</button><span className="nb-sl">›</span><b>Proof</b></nav>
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

export function SubjectsPage() {
  const [pick, setPick] = useState<string | null>(null)
  const s = SUBJECTS.find((x) => x.id === pick)
  return (
    <BotFrame testId="subjects-page" left={<Left pick={pick} open={setPick} />}>
      <div className="sj-demo">Demo data. This is the flow the review recommends; the tables behind it are not built.</div>
      {pick === 'proof' ? <Proof back={() => setPick(null)} /> : s ? <SubjectView key={s.id} s={s} back={() => setPick(null)} /> : <Home open={setPick} />}
    </BotFrame>
  )
}
