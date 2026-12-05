/** One thing the project knows, opened in the right panel: the full text, what can be done to it, and its history. */
import { useState } from 'react'
import { Link } from '@tanstack/react-router'
import { useQuery } from '@tanstack/react-query'
import { errorMessage } from '@/shared/api/http'
import { botKeys, botsApi, useBotAct } from './api'
import { OriginMark, StatePill } from './KnowledgeMarks'
import { SUBJECT_TEXT, dayText, textDiff, timesText } from './known'
import type { Entry, EntryVersion } from './types'

function Versions({ entry }: { entry: Entry }) {
  const q = useQuery({ queryKey: [...botKeys.entryVersions(entry.id), entry.version, entry.updated_at], queryFn: () => botsApi.entryVersions(entry.id) })
  const list = [...(q.data ?? [])].sort((a, b) => b.n - a.n)
  const before = (v: EntryVersion) => list.find((x) => x.n === v.n - 1)
  if (q.isError) return <p className="nb-err">{errorMessage(q.error)}</p>
  return (
    <div className="kn-versions" data-testid="kn-versions">
      {list.map((v) => {
        const prev = before(v)
        const lines = prev ? textDiff(prev.text, v.text) : []
        const changed = lines.some((l) => l.kind !== 'ctx')
        return (
          <div key={v.n} className="kn-version">
            <div className="nb-row">
              <span className="wk-ver">v{v.n}</span>
              <span className="nb-sp kn-vby">{v.by ?? (v.by_kind === 'bot' ? 'a bot' : 'someone')}{v.by_kind === 'bot' && v.by ? ' (bot)' : ''} · {dayText(v.created_at)}</span>
              {v.head ? <span className="nb-faint">current</span> : v.state !== 'current' ? <span className="nb-faint">{v.state.replace(/_/g, ' ')}</span> : null}
            </div>
            {prev && prev.title !== v.title && <p className="kn-vnote">Title was “{prev.title}”</p>}
            {prev && changed && (
              <div className="gl-diff kn-diff" data-nokeys="">
                {lines.map((l, i) => (
                  <div key={i} className={`gl-diff-line${l.kind === 'add' ? ' diff-line-add' : l.kind === 'del' ? ' diff-line-del' : ''}`} data-kind={l.kind}>
                    <span aria-hidden>{l.kind === 'add' ? '+' : l.kind === 'del' ? '−' : ' '}</span><span>{l.text}</span>
                  </div>
                ))}
              </div>
            )}
            {prev && !changed && prev.title === v.title && prev.state !== v.state && <p className="kn-vnote">Marked {v.state.replace(/_/g, ' ')}; the text did not change.</p>}
            {!prev && <p className="kn-vnote">{v.text}</p>}
          </div>
        )
      })}
    </div>
  )
}

export function KnowledgeEntry({ entry, slug, me, onClose }: { entry: Entry; slug: string; me: string; onClose: () => void }) {
  const act = useBotAct()
  const [edit, setEdit] = useState<{ title: string; text: string } | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const go = (fn: () => Promise<unknown>, then?: () => void) => { setErr(null); act.mutate(fn, { onError: (e) => setErr(errorMessage(e)), onSuccess: then }) }
  const does = (a: Parameters<typeof botsApi.entryAct>[1]) => () => go(() => botsApi.entryAct(entry.id, a, me))
  const dirty = !!edit && (edit.title.trim() !== entry.title || edit.text.trim() !== entry.text) && !!edit.title.trim() && !!edit.text.trim()
  const busy = act.isPending
  return (
    <div className="kn-entry" data-testid="kn-entry" data-state={entry.state}>
      <div className="nb-ws-sub">
        <span className="nb-ws-k">{SUBJECT_TEXT[entry.subject] ?? entry.subject} · {entry.kind.replace(/_/g, ' ')}</span>
        <span className="wk-ver">v{entry.version}</span>
        {entry.state !== 'current' && <StatePill state={entry.state} />}
        <span className="nb-sp" />
        <button className="nb-linkbtn" onClick={onClose}>Close</button>
      </div>

      {edit ? (
        <form className="kn-form" onSubmit={(e) => { e.preventDefault(); if (dirty) go(() => botsApi.editEntry(entry.id, { title: edit.title.trim(), text: edit.text.trim(), by: me }), () => setEdit(null)) }}>
          <label className="nb-field">Title<input className="nb-input" value={edit.title} onChange={(e) => setEdit({ ...edit, title: e.target.value })} data-testid="kn-edit-title" /></label>
          <label className="nb-field">What is known<textarea className="nb-textarea kn-text" rows={5} value={edit.text} onChange={(e) => setEdit({ ...edit, text: e.target.value })} data-testid="kn-edit-text" /></label>
          <div className="nb-row">
            <button className="gl-btn" data-size="sm" data-variant="primary" disabled={!dirty || busy} data-testid="kn-save">Save as v{entry.version + 1}</button>
            <button type="button" className="gl-btn" data-size="sm" data-variant="ghost" onClick={() => setEdit(null)}>Cancel</button>
          </div>
        </form>
      ) : (
        <>
          <h2 className="kn-entry-t">{entry.title}</h2>
          <p className="kn-entry-x">{entry.text}</p>
        </>
      )}

      <dl className="kn-facts">
        <dt>Origin</dt><dd><OriginMark origin={entry.origin} /></dd>
        {entry.from_work_id && <><dt>Work</dt><dd><Link className="nb-linkbtn" to="/p/$project/work/$notebookId" params={{ project: slug, notebookId: entry.from_work_id }}>{entry.from_work_title ?? 'Open the work'}</Link></dd></>}
        {entry.bot_id && <><dt>Bot</dt><dd><Link className="nb-linkbtn" to="/p/$project/bots/$botId" params={{ project: slug, botId: entry.bot_id }}>{entry.bot_name ?? 'Open the bot'}</Link></dd></>}
        {!entry.bot_id && entry.created_by && <><dt>Added by</dt><dd>{entry.created_by}</dd></>}
        {entry.confirmed_by && <><dt>Confirmed by</dt><dd>{entry.confirmed_by}</dd></>}
        <dt>Checked</dt><dd>{entry.checked_at ? dayText(entry.checked_at) : 'never'}</dd>
        <dt>Used</dt><dd>{timesText(entry.uses)}</dd>
      </dl>

      {!edit && (
        <div className="nb-row kn-acts">
          {entry.state === 'proposed' ? (
            <>
              <button className="gl-btn" data-size="sm" data-variant="primary" disabled={busy} onClick={does('keep')} data-testid="kn-keep">Keep</button>
              <button className="gl-btn" data-size="sm" data-variant="ghost" disabled={busy} onClick={does('discard')}>Discard</button>
              <button className="gl-btn" data-size="sm" data-variant="ghost" onClick={() => setEdit({ title: entry.title, text: entry.text })}>Edit</button>
            </>
          ) : entry.state === 'forgotten' ? (
            <button className="gl-btn" data-size="sm" data-variant="ghost" disabled={busy || entry.version < 2} onClick={does('undo')} data-testid="kn-undo">Undo forget</button>
          ) : (
            <>
              <button className="gl-btn" data-size="sm" data-variant="ghost" onClick={() => setEdit({ title: entry.title, text: entry.text })} data-testid="kn-edit">Edit</button>
              <button className="gl-btn" data-size="sm" data-variant="ghost" disabled={busy} onClick={does('checked')} title="Mark it as checked today" data-testid="kn-checked">Still true</button>
              <button className="gl-btn" data-size="sm" data-variant="ghost" disabled={busy} onClick={does('forget')} data-testid="kn-forget">Forget</button>
            </>
          )}
        </div>
      )}
      {err && <p className="nb-err">{err}</p>}

      <div className="nb-row kn-hh">
        <h3 className="wk-h">History</h3><span className="nb-sp" />
        {entry.version > 1 && entry.state !== 'forgotten' && <button className="nb-linkbtn" disabled={busy} onClick={does('undo')} data-testid="kn-undo">Undo last change</button>}
      </div>
      <Versions entry={entry} />
    </div>
  )
}
