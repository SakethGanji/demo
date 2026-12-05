/**
 * What a bot can be asked to do. The list is fixed by the platform team (engine `services/bots/catalogue.py`): a person
 * picks one, says which of the project's connections it runs on, and it starts as a work. There is no free-text request.
 */
import { useState } from 'react'
import { useNavigate } from '@tanstack/react-router'
import { errorMessage } from '@/shared/api/http'
import { useConnections } from '@/features/connections/useConnections'
import { myName } from '@/features/notebook/lib/identity'
import { botsApi, useBotsRefresh, useChains } from './api'
import { BotAvatar } from './BotBits'
import type { Bot, UseCase } from './types'

const NEEDS: Record<string, string> = { connection: 'a database', site: 'a site', repository: 'a repository' }

function Option({ bot, u, pid, slug }: { bot: Bot; u: UseCase; pid: string; slug: string }) {
  const nav = useNavigate()
  const refresh = useBotsRefresh()
  const conns = useConnections(pid)
  const [open, setOpen] = useState(false)
  const [conn, setConn] = useState('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  // a use case that proposes a change only runs on a connection that allows writing
  const usable = (conns.data ?? []).filter((c) => !u.writes || !c.readonly)
  const chosen = conn || usable[0]?.key || ''
  const paused = bot.state !== 'active'
  const go = async () => {
    setBusy(true); setErr(null)
    try {
      const r = await botsApi.start(bot.id, { use_case: u.key, connection: u.needs === 'connection' ? chosen : null, by: myName() })
      refresh()
      void nav({ to: '/p/$project/work/$notebookId', params: { project: slug, notebookId: r.notebook_id } })
    } catch (e) {
      setErr(errorMessage(e)); setBusy(false)
    }
  }
  return (
    <div className="bt-opt" data-off={!u.available || undefined} data-open={open || undefined} data-testid="bot-option" data-key={u.key}>
      <div className="bt-opt-m">
        <b>{u.title}</b>
        <p>{u.description}</p>
        <small>Gives you {u.produces.join(' · ')}</small>
      </div>
      <div className="bt-opt-a">
        {u.writes && <span className="nb-chip" data-tone="warn">Can propose a change</span>}
        {!u.available
          ? <span className="bt-opt-no">{u.unavailable_reason}</span>
          : !open && <button className="gl-btn" data-size="sm" disabled={paused} title={paused ? `${bot.name} is paused` : undefined} onClick={() => (u.needs ? setOpen(true) : void go())} data-testid="bot-option-start">Start</button>}
      </div>
      {open && (
        <form className="bt-opt-f" onSubmit={(e) => { e.preventDefault(); void go() }}>
          <label>
            <span>Run it on</span>
            <select value={chosen} onChange={(e) => setConn(e.target.value)} data-testid="bot-option-conn">
              {usable.map((c) => <option key={c.id} value={c.key}>{c.name}{c.readonly ? ' (read only)' : ' (can write)'}</option>)}
            </select>
          </label>
          {usable.length === 0 && <span className="nb-err">{u.writes ? 'This project has no connection that allows writing.' : `This project has no ${NEEDS[u.needs ?? ''] ?? 'connection'} set up.`}</span>}
          <span className="nb-sp" />
          <button type="button" className="gl-btn" data-size="sm" data-variant="ghost" onClick={() => setOpen(false)}>Cancel</button>
          <button className="gl-btn" data-size="sm" data-variant="primary" disabled={busy || !chosen} data-testid="bot-option-go">{busy ? 'Starting…' : 'Start'}</button>
          {err && <p className="nb-err">{err}</p>}
        </form>
      )}
    </div>
  )
}

export function BotOptions({ bot, pid, slug }: { bot: Bot; pid: string; slug: string }) {
  if (bot.use_cases.length === 0) return <p className="bt-none">The platform team has not given this bot anything to do yet.</p>
  return <div className="bt-opts" data-testid="bot-options">{bot.use_cases.map((u) => <Option key={u.key} bot={bot} u={u} pid={pid} slug={slug} />)}</div>
}

/** Use cases that several roles do in turn. Each step shows who does it and what it hands to the next. */
export function Chains({ pid }: { pid: string }) {
  const chains = useChains(pid).data ?? []
  if (chains.length === 0) return null
  return (
    <div className="nb-well bt-opts" data-testid="bot-chains">
      {chains.map((c) => (
        <div key={c.key} className="bt-opt bt-chain" data-off={!c.available || undefined} data-testid="bot-chain">
          <div className="bt-opt-m">
            <b>{c.title}</b>
            <p>{c.description}</p>
            <ol className="bt-steps">
              {c.steps.map((s, i) => (
                <li key={i}>
                  <BotAvatar bot={s.bot} size="sm" />
                  <span><b>{s.bot.name}</b>{s.title}<small>gives {s.produces.join(' · ')}</small></span>
                </li>
              ))}
            </ol>
          </div>
          <div className="bt-opt-a">
            {c.available ? <button className="gl-btn" data-size="sm">Start</button> : <span className="bt-opt-no">{c.unavailable_reason}</span>}
          </div>
        </div>
      ))}
    </div>
  )
}
