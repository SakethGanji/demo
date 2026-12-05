/**
 * Ask: a question over everything the project knows. Nothing runs and nothing is written; the answer is a short
 * text (when an AI is configured) and the numbered sources it rests on. Self-contained: mount it anywhere inside a
 * project route.
 */
import { useState } from 'react'
import { Link } from '@tanstack/react-router'
import { useMutation } from '@tanstack/react-query'
import { errorMessage } from '@/shared/api/http'
import { useProjectCtx } from '@/features/project/ProjectContext'
import { myName } from '@/features/notebook/lib/identity'
import { botsApi } from './api'
import { dayText } from './known'
import type { Hit } from './types'
import '@/features/notebook/notebook.css'
import './known.css'

const KIND: Record<Hit['kind'], string> = { entry: 'known', output: 'output', answer: 'answer', skill: 'skill' }
const STATUS: Record<string, { tone: 'ok' | 'wait' | 'neutral'; text: string }> = {
  answered: { tone: 'ok', text: 'answered' }, partly: { tone: 'wait', text: 'partly known' }, unknown: { tone: 'neutral', text: 'not known' },
}
/** the search marks its matches with <b> or ** **: show the words, not the markup */
/** `?bot=` preselects the bot on the New work screen; the work route declares no search of its own */
const startSearch = (bot: string | null) => (bot ? { bot } : {}) as never
const plain = (s: string) => s.replace(/<\/?[a-z][^>]*>/gi, '').replace(/(^|\s)#+\s/g, '$1').replace(/\*\*|`/g, '').trim()

export function AskPanel({ project }: { project: string }) {
  const { slug } = useProjectCtx()
  const [q, setQ] = useState('')
  const ask = useMutation({ mutationFn: (text: string) => botsApi.ask(project, text, myName()) })
  const r = ask.data
  const asked = ask.variables
  return (
    <div className="kn-ask" data-testid="kn-ask">
      <form className="kn-askbar" onSubmit={(e) => { e.preventDefault(); if (q.trim()) ask.mutate(q.trim()) }}>
        <input className="nb-input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask what this project knows…" aria-label="Ask this project" data-testid="kn-ask-input" />
        <button className="gl-btn" data-size="sm" disabled={!q.trim() || ask.isPending} data-testid="kn-ask-go">{ask.isPending ? 'Looking…' : 'Ask'}</button>
      </form>
      {!r && !ask.isError && <p className="kn-hint">Answered from what is already known, with its sources. Nothing runs and nothing is written.</p>}
      {ask.isError && <p className="nb-err">{errorMessage(ask.error)}</p>}
      {r && (
        <div className="kn-answer" data-testid="kn-ask-result" data-status={r.status}>
          <div className="nb-row kn-asked"><span className="nb-sp">{asked}</span>{r.sources.length > 0 && <span className="nb-st" data-tone={STATUS[r.status]?.tone ?? 'neutral'}>{STATUS[r.status]?.text ?? r.status}</span>}</div>
          {r.answer && <p className="kn-answer-t">{r.answer}</p>}
          {r.sources.length === 0 ? (
            <p className="kn-none">Nothing known about this yet. <Link className="nb-linkbtn" to="/p/$project/work" params={{ project: slug }} search={startSearch(r.suggest_bot_id)}>Start a work to find out</Link></p>
          ) : (
            <>
              {!r.ai && <p className="kn-hint">No AI is configured here, so this is a search of what the project knows.</p>}
              <ol className="kn-sources">
                {r.sources.map((h, i) => (
                  <li key={h.kind + h.id}>
                    <span className="wk-ver">{i + 1}</span>
                    <div>
                      <span className="kn-src-t"><b>{h.title}</b><i>{KIND[h.kind] ?? h.kind}</i></span>
                      {h.snippet && <p>{plain(h.snippet)}</p>}
                      <small>
                        {h.work_id && <>from <Link className="nb-linkbtn" to="/p/$project/work/$notebookId" params={{ project: slug, notebookId: h.work_id }}>{h.work_title ?? 'a work'}</Link></>}
                        {h.work_id && h.when ? ' · ' : ''}{dayText(h.when)}
                      </small>
                    </div>
                  </li>
                ))}
              </ol>
              {r.status !== 'answered' && (
                <p className="kn-hint">Not the whole answer? <Link className="nb-linkbtn" to="/p/$project/work" params={{ project: slug }} search={startSearch(r.suggest_bot_id)}>Start a work to find out</Link></p>
              )}
            </>
          )}
        </div>
      )}
    </div>
  )
}
