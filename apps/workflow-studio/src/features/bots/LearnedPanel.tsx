/**
 * The Work screen's Learned tab: what the work used that was already known, and what it learned this time. A
 * proposal is kept or discarded by a person; a kept one can be undone.
 */
import { useState } from 'react'
import { Link } from '@tanstack/react-router'
import { Check } from 'lucide-react'
import { errorMessage } from '@/shared/api/http'
import { botsApi, useBotAct } from './api'
import { OriginMark } from './KnowledgeMarks'
import { SUBJECT_TEXT, dayText } from './known'
import type { Learned, Proposal } from './types'
import './known.css'

const TARGET: Record<Proposal['target'], string> = { knowledge: 'knowledge', skill: 'skill', core_notes: 'bot note' }
/** a skill's text is markdown: on a two-line card show its words, not its marks */
const flat = (s: string) => s.replace(/^#+\s*(.+)$/gm, '$1:').replace(/[*_`]/g, '').replace(/\s+/g, ' ').trim()
const sourceText = (s: NonNullable<Proposal['source']>) => (s.kind === 'output' && !/^from /i.test(s.label) ? `from ${s.label}` : s.label)
const HOW: Record<string, string> = { loaded: 'read at the start', searched: 'found by search', followed: 'followed' }

function ProposalCard({ p, me, slug }: { p: Proposal; me: string; slug: string }) {
  const act = useBotAct()
  const [err, setErr] = useState<string | null>(null)
  const does = (a: 'keep' | 'discard' | 'undo') => () => { setErr(null); act.mutate(() => botsApi.proposalAct(p.id, a, me), { onError: (e) => setErr(errorMessage(e)) }) }
  const busy = act.isPending
  return (
    <div className="nb-card kn-prop" data-state={p.state} data-testid="ws-proposal">
      <b>{p.title}</b>
      <p>{flat(p.text)}</p>
      <span className="kn-meta">
        <OriginMark origin={p.origin} />
        {p.source?.label && <span>{sourceText(p.source)}</span>}
        <span>{p.target === 'knowledge' && p.subject ? SUBJECT_TEXT[p.subject] ?? p.subject : TARGET[p.target] ?? p.target}</span>
      </span>
      <div className="nb-row">
        {p.state === 'proposed' && (
          <>
            <button className="gl-btn" data-size="sm" disabled={busy} onClick={does('keep')} data-testid="ws-proposal-keep">Keep</button>
            <button className="gl-btn" data-size="sm" data-variant="ghost" disabled={busy} onClick={does('discard')} data-testid="ws-proposal-discard">Discard</button>
          </>
        )}
        {p.state === 'kept' && (
          <>
            <span className="kn-kept"><Check />Kept{p.decided_by ? ` by ${p.decided_by}` : ''}</span><span className="nb-sp" />
            {p.applied_ref?.kind === 'entry' && <Link className="nb-linkbtn" to="/p/$project/bots/knowledge" params={{ project: slug }}>In knowledge</Link>}
            <button className="nb-linkbtn" disabled={busy} onClick={does('undo')} data-testid="ws-proposal-undo">Undo</button>
          </>
        )}
        {p.state === 'discarded' && <span className="nb-faint">Discarded{p.decided_by ? ` by ${p.decided_by}` : ''}</span>}
        {p.state === 'undone' && <span className="nb-faint">Kept, then undone{p.decided_by ? ` by ${p.decided_by}` : ''}</span>}
        {err && <span className="nb-err">{err}</span>}
      </div>
    </div>
  )
}

export function LearnedPanel({ learned, me, slug }: { learned: Learned | undefined; me: string; slug: string }) {
  const used = learned?.used ?? []
  const proposals = learned?.proposals ?? []
  const order = { proposed: 0, kept: 1, undone: 2, discarded: 3 }
  const sorted = [...proposals].sort((a, b) => (order[a.state] ?? 9) - (order[b.state] ?? 9))
  return (
    <div className="kn-learned" data-testid="ws-learned">
      <h2 className="wk-h">Already knew ({used.length})</h2>
      {used.length === 0 && <p className="kn-hint">This work did not use anything the project already knew.</p>}
      <div className="kn-used">
        {used.map((u) => (
          <div key={u.id} title={HOW[u.how] ?? u.how}>
            <span>{u.title}</span><i data-k={u.ref_kind}>{u.ref_kind === 'skill' ? 'skill' : 'fact'}</i>
            <time>{u.since ? `known since ${dayText(u.since)}` : ''}</time>
          </div>
        ))}
      </div>
      <h2 className="wk-h">Learned this time ({proposals.length})</h2>
      {proposals.length === 0 && <p className="kn-hint">Nothing yet. What the work learns is listed here for you to keep or discard: answers you give, and outputs you choose to remember.</p>}
      {sorted.map((p) => <ProposalCard key={p.id} p={p} me={me} slug={slug} />)}
    </div>
  )
}
