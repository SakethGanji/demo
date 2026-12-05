/**
 * `/p/$project/bots/$botId/skills/$skillId`: one skill as a document. The procedure in the middle (read, edit, or a
 * version's changes), its versions and its uses on the right. Every edit is a new version and any version can be
 * restored.
 */
import { useMemo, useState } from 'react'
import { Link } from '@tanstack/react-router'
import { useQuery } from '@tanstack/react-query'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { FilePenLine, GitCompare, Lock, Pin, Text } from 'lucide-react'
import { errorMessage } from '@/shared/api/http'
import { DiffBlock, type DiffLine } from '@/shared/glass'
import { diffLines } from '@/shared/components/ui/diff-view'
import { useProjectCtx } from '@/features/project/ProjectContext'
import { myName } from '@/features/notebook/lib/identity'
import { fmtTime } from '@/features/notebook/lib/cells'
import { botKeys, botsApi, useBotAct, useBots, useSkill, useSkills } from './api'
import { BotFrame, BotLeftPanel, BotSt } from './BotBits'
import { fmtDay, OUTCOME_TONE, SKILL_TONE } from './botLib'
import type { Skill, SkillVersion } from './types'

type Act = ReturnType<typeof useBotAct>

/** Changed lines with one line of context either side; a gap between hunks shows as "…". */
function hunks(prev: string, next: string): DiffLine[] {
  const all = diffLines(prev, next)
  const changed = (i: number) => all[i] !== undefined && all[i].kind !== 'same'
  const keep = all.map((_, i) => changed(i) || changed(i - 1) || changed(i + 1))
  const out: DiffLine[] = []
  let gap = false
  all.forEach((l, i) => {
    if (!keep[i] || (l.kind === 'same' && !l.text.trim())) { gap = gap || !keep[i]; return }
    if (gap && out.length > 0) out.push({ kind: 'ctx', text: '…' })
    gap = false
    out.push({ kind: l.kind === 'same' ? 'ctx' : l.kind, text: l.text || ' ' })
  })
  return out
}

function SkillEdit({ skill, act, onDone }: { skill: Skill; act: Act; onDone: () => void }) {
  const [body, setBody] = useState(skill.body)
  const [change, setChange] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const dirty = body !== skill.body
  const save = () => {
    setErr(null)
    act.mutate(() => botsApi.editSkill(skill.id, { body, change: change.trim() || undefined, by: myName() }), { onSuccess: onDone, onError: (e) => setErr(errorMessage(e)) })
  }
  return (
    <form className="bt-edit" onSubmit={(e) => { e.preventDefault(); if (dirty) save() }} data-testid="skill-edit">
      <textarea className="nb-textarea" value={body} onChange={(e) => setBody(e.target.value)} aria-label="Procedure, in markdown" data-testid="skill-body" />
      {err && <p className="nb-err">{err}</p>}
      <div className="nb-row">
        <input className="nb-input nb-sp" value={change} onChange={(e) => setChange(e.target.value)} placeholder="What changed, in a few words" data-testid="skill-change" />
        <button className="gl-btn" data-size="sm" data-variant="primary" disabled={!dirty || act.isPending} data-testid="skill-save">Save as v{skill.head_version + 1}</button>
        <button type="button" className="gl-btn" data-size="sm" data-variant="ghost" onClick={onDone}>Cancel</button>
      </div>
    </form>
  )
}

export function SkillPage({ botId, skillId }: { botId: string; skillId: string }) {
  const { pid, slug, project } = useProjectCtx()
  const me = myName()
  const bots = useBots(pid)
  const skills = useSkills(pid, botId)
  const q = useSkill(skillId)
  const versions = useQuery({ queryKey: botKeys.skillVersions(skillId), queryFn: () => botsApi.skillVersions(skillId) })
  const uses = useQuery({ queryKey: botKeys.skillUses(skillId), queryFn: () => botsApi.skillUses(skillId) })
  const act = useBotAct()
  const [view, setView] = useState<'read' | 'edit' | 'diff'>('read')
  const [side, setSide] = useState<'history' | 'uses'>('history')
  const [ver, setVer] = useState<number | null>(null)
  const [msg, setMsg] = useState<string | null>(null)

  const skill = q.data
  const bot = bots.data?.find((b) => b.id === botId)
  const vs = useMemo(() => [...(versions.data ?? [])].sort((a, b) => b.n - a.n), [versions.data])
  const picked: SkillVersion | undefined = vs.find((v) => v.n === ver)
  const before = picked ? vs.find((v) => v.n === picked.n - 1) : undefined
  const lines = useMemo(() => (picked ? hunks(before?.body ?? '', picked.body) : []), [picked, before])

  const left = <BotLeftPanel slug={slug} bots={bots.data ?? []} bot={bot} skills={skills.data} skillId={skillId} />
  const crumb = (
    <nav className="nb-crumb">
      <Link to="/p/$project" params={{ project: slug }}>{project.name}</Link><span className="nb-sl">›</span>
      <Link to="/p/$project/bots" params={{ project: slug }}>Bots</Link><span className="nb-sl">›</span>
      <Link to="/p/$project/bots/$botId" params={{ project: slug, botId }} search={{}}>{skill?.bot_name ?? bot?.name ?? '…'}</Link><span className="nb-sl">›</span>
      <Link to="/p/$project/bots/$botId" params={{ project: slug, botId }} search={{ tab: 'skills' }}>Skills</Link><span className="nb-sl">›</span><b>{skill?.name ?? '…'}</b>
    </nav>
  )
  if (q.isError) return <BotFrame testId="skill-page" left={left}>{crumb}<p className="nb-err">{errorMessage(q.error)}</p></BotFrame>
  if (!skill) return <BotFrame testId="skill-page" left={left}>{crumb}<p className="nb-faint">Loading…</p></BotFrame>

  const fail = (e: unknown) => setMsg(errorMessage(e))
  const run = (a: Parameters<typeof botsApi.skillAct>[1]) => { setMsg(null); act.mutate(() => botsApi.skillAct(skill.id, a, me), { onError: fail }) }
  const pick = (n: number) => { setVer(n); setView('diff') }
  const restore = (n: number) => { setMsg(null); act.mutate(() => botsApi.revertSkill(skill.id, n, me), { onSuccess: () => { setVer(null); setView('read') }, onError: fail }) }
  const archived = skill.state === 'archived'

  const sidePanel = (
    <section className="nb-ws wk-side" aria-label="History and uses" data-testid="skill-side">
      <div className="nb-ws-head" role="tablist">
        <button role="tab" className="nb-ws-tab" aria-selected={side === 'history'} onClick={() => setSide('history')} data-testid="skill-side-history">History<span className="nb-ic">{vs.length || ''}</span></button>
        <button role="tab" className="nb-ws-tab" aria-selected={side === 'uses'} onClick={() => setSide('uses')} data-testid="skill-side-uses">Uses<span className="nb-ic">{skill.uses || ''}</span></button>
      </div>
      <div className="nb-ws-body" role="tabpanel">
        {side === 'history' && (
          <div className="bt-vers" data-testid="skill-history">
            {versions.isSuccess && vs.length === 0 && <p className="wk-empty">No versions recorded.</p>}
            {vs.map((v) => (
              <button key={v.n} className={ver === v.n && view === 'diff' ? 'nb-cur' : undefined} onClick={() => pick(v.n)} data-testid="skill-version">
                <span className="wk-ver">v{v.n}</span>
                <span>{v.change ?? (v.n === 1 ? 'First version' : 'Edited')}<small>{[v.by ?? (v.by_kind === 'bot' ? 'the bot' : 'someone'), fmtTime(v.created_at)].filter(Boolean).join(' · ')}</small></span>
                {v.head && <em>current</em>}
              </button>
            ))}
            {vs.length > 0 && <p className="nb-gen">Pick a version to see what it changed.</p>}
          </div>
        )}
        {side === 'uses' && (
          <div className="wk-trail bt-uses" data-testid="skill-uses">
            {uses.isSuccess && uses.data.length === 0 && <p className="wk-empty">Not used in a work yet.</p>}
            {(uses.data ?? []).map((u) => (
              <div key={u.id}>
                <span className="nb-dot" data-s={u.outcome === 'finished' ? 'done' : u.outcome === 'failed' ? 'failed' : u.outcome === 'corrected' ? 'needs_you' : undefined} />
                <span>
                  {u.work_id ? <Link className="nb-linkbtn" to="/p/$project/work/$notebookId" params={{ project: slug, notebookId: u.work_id }}>{u.work_title ?? 'A work'}</Link> : (u.work_title ?? 'A work that is gone')}
                  <small>v{u.version} · {u.outcome ? <BotSt tone={OUTCOME_TONE[u.outcome] ?? 'neutral'}>{u.outcome}</BotSt> : 'still open'}</small>
                </span>
                <time>{fmtDay(u.created_at)}</time>
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  )

  return (
    <BotFrame testId="skill-page" left={left} side={sidePanel}>
      {crumb}
      <div className="wk-titlerow">
        <h1 className="nb-title">{skill.name}</h1>
        <div className="nb-acts">
          {skill.kept_as
            ? <span className="nb-via" data-testid="skill-kept"><span className="nb-ver">{skill.kept_as.kind.replace('_', ' ')}</span>Runs as <b>{skill.kept_as.name}</b></span>
            : skill.notebook_id
              ? <Link className="gl-btn" data-variant="ghost" to="/p/$project/notebooks/$notebookId" params={{ project: slug, notebookId: skill.notebook_id }} title="Open its runnable version, where Keep turns it into a workflow" data-testid="skill-keep">Turn into a workflow</Link>
              : <button className="gl-btn" data-variant="ghost" disabled title="This skill has no runnable version yet. It needs one before it can become a workflow." data-testid="skill-keep">Turn into a workflow</button>}
        </div>
      </div>
      {skill.description && <p className="bt-desc">{skill.description}</p>}
      <div className="nb-status">
        <BotSt tone={SKILL_TONE[skill.state]}>{skill.state}</BotSt>
        <span data-testid="skill-stats">
          {skill.uses === 0 ? 'Not used yet' : <>Used <b>{skill.uses}</b> {skill.uses === 1 ? 'time' : 'times'} · {skill.finished} finished{skill.corrected > 0 ? ` · ${skill.corrected} corrected` : ''}{skill.failed > 0 ? ` · ${skill.failed} failed` : ''}{skill.last_used_at ? ` · last used ${fmtDay(skill.last_used_at)}` : ''}</>}
        </span>
        <span>· v{skill.head_version} · written by {skill.created_by_kind === 'bot' ? skill.bot_name : 'a person'}</span>
        {skill.locked && <span className="nb-chip" data-testid="skill-locked"><Lock size={11} />Locked</span>}
        {skill.pinned && <span className="nb-chip"><Pin size={11} />Pinned</span>}
      </div>
      <div className="bt-actions" data-testid="skill-actions">
        {skill.state === 'draft' && <button className="gl-btn" data-size="sm" data-variant="primary" disabled={act.isPending} onClick={() => run('approve')} data-testid="skill-approve">Approve</button>}
        <button className="gl-btn" data-size="sm" data-variant="ghost" disabled={act.isPending} onClick={() => run(skill.locked ? 'unlock' : 'lock')} title={skill.locked ? 'Let it be edited again' : 'Nobody, the bot included, can change a locked skill'} data-testid="skill-lock">{skill.locked ? 'Unlock' : 'Lock'}</button>
        <button className="gl-btn" data-size="sm" data-variant="ghost" disabled={act.isPending} onClick={() => run(skill.pinned ? 'unpin' : 'pin')} title={skill.pinned ? 'Offer it only when it fits the work' : 'Always offer this skill to the bot'} data-testid="skill-pin">{skill.pinned ? 'Unpin' : 'Pin'}</button>
        <button className="gl-btn" data-size="sm" data-variant="ghost" disabled={act.isPending} onClick={() => run(archived ? 'restore' : 'archive')} data-testid="skill-archive">{archived ? 'Restore' : 'Archive'}</button>
        {msg && <span className="nb-err" data-testid="skill-msg">{msg}</span>}
      </div>

      <section className="wk-ws bt-ws" aria-label="Procedure">
        <div className="nb-ws-head" role="tablist">
          <button role="tab" className="nb-ws-tab" aria-selected={view === 'read'} onClick={() => setView('read')} data-testid="skill-tab-read"><Text />Procedure</button>
          <button role="tab" className="nb-ws-tab" aria-selected={view === 'edit'} disabled={skill.locked} onClick={() => setView('edit')}
            title={skill.locked ? 'Locked. Unlock it to edit.' : undefined} data-testid="skill-tab-edit"><FilePenLine />Edit</button>
          {picked && <button role="tab" className="nb-ws-tab" aria-selected={view === 'diff'} onClick={() => setView('diff')}><GitCompare />What v{picked.n} changed</button>}
        </div>
        <div className="nb-ws-body" role="tabpanel">
          {view === 'read' && (
            skill.body.trim()
              ? <div className="wk-prose bt-prose" data-testid="skill-prose"><Markdown remarkPlugins={[remarkGfm]}>{skill.body}</Markdown></div>
              : <p className="wk-empty">This skill has no procedure yet. Write it under Edit.</p>
          )}
          {view === 'edit' && !skill.locked && <SkillEdit key={skill.head_version} skill={skill} act={act} onDone={() => setView('read')} />}
          {view === 'edit' && skill.locked && <p className="wk-empty">Locked. Unlock it to edit.</p>}
          {view === 'diff' && picked && (
            <div data-testid="skill-diff">
              <div className="wk-sub">
                <span className="wk-ver">v{picked.n}</span>
                <span>{picked.change ?? (picked.n === 1 ? 'First version' : 'Edited')}</span>
                <span className="nb-faint">{[picked.by ?? (picked.by_kind === 'bot' ? 'the bot' : null), fmtTime(picked.created_at)].filter(Boolean).join(' · ')}</span>
                <span className="nb-sp" />
                {picked.head
                  ? <span className="nb-faint">This is the current version</span>
                  : <button className="gl-btn" data-size="sm" disabled={act.isPending || skill.locked} title={skill.locked ? 'Locked. Unlock it to restore a version.' : undefined} onClick={() => restore(picked.n)} data-testid="skill-restore">Restore this version</button>}
              </div>
              {lines.some((l) => l.kind !== 'ctx')
                ? <DiffBlock className="bt-diff" lines={lines} title={before ? `v${before.n} → v${picked.n}` : `v${picked.n}, the first version`} />
                : <p className="wk-empty">Same text as v{before?.n}. Only its name or description changed.</p>}
            </div>
          )}
        </div>
      </section>
    </BotFrame>
  )
}
