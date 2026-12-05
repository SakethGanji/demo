/** Pieces the three bot screens share: the avatar tile, the page frame, the left panel, a switch, a tone pill. */
import type { CSSProperties, ReactNode } from 'react'
import { Link, useNavigate } from '@tanstack/react-router'
import { plural } from '@/features/notebook/lib/cells'
import { botState, hueVar, workSearch } from './botLib'
import type { BotRow, Skill } from './types'
import '@/features/notebook/notebook.css'
import '@/features/workspace/work.css'
import './bots.css'

export function BotAvatar({ bot, size }: { bot: { name: string; avatar: string | null }; size?: 'sm' | 'lg' }) {
  return <span className="bt-av" data-size={size} style={{ '--bt-hue': hueVar(bot.avatar) } as CSSProperties} aria-hidden>{(bot.name || '?').trim().charAt(0).toUpperCase()}</span>
}

export const BotSt = ({ tone, children }: { tone: 'ok' | 'wait' | 'bad' | 'neutral'; children: ReactNode }) => <span className="nb-st" data-tone={tone}>{children}</span>

export function BotSwitch({ on, onChange, label, disabled }: { on: boolean; onChange: (on: boolean) => void; label: string; disabled?: boolean }) {
  return <button type="button" className="bt-sw" role="switch" aria-checked={on} aria-label={label} title={label} disabled={disabled} onClick={(e) => { e.stopPropagation(); onChange(!on) }} />
}

/** The same frame as the Work screen: one glass sheet, a left panel, a main column and, when given, a right panel. */
export function BotFrame({ left, side, children, testId }: { left: ReactNode; side?: ReactNode; children: ReactNode; testId: string }) {
  return (
    <div className="nb-scroll nb-fixed glass-page" data-testid={testId}>
      <div className="nb-wrap">
        <div className="wk-grid" data-new={side ? undefined : ''}>
          {left}
          <div className="wk-main">{children}</div>
          {side}
        </div>
      </div>
    </div>
  )
}

/** Left panel of a bot's pages: this bot's card, its skills when one is open, then the roster with this bot marked. */
export function BotLeftPanel({ slug, bots, bot, skills, skillId }: { slug: string; bots: BotRow[]; bot?: BotRow; skills?: Skill[]; skillId?: string }) {
  const nav = useNavigate()
  const st = bot ? botState(bot) : null
  return (
    <aside className="nb-outline" data-testid="bot-sidebar">
      <Link className="gl-btn wk-new" data-variant="ghost" to="/p/$project/bots" params={{ project: slug }}>All bots</Link>
      {bot && st && (
        <div className="nb-agent bt-card">
          <span className="nb-agent-k">{bot.name}</span>
          <span className="nb-agent-stt"><span className="nb-dot" data-s={st.s} /><b>{st.text}</b><span>{bot.current ? `· ${bot.current.title}` : ''}</span></span>
          <small>{plural(bot.counts.works, 'work')} · {plural(bot.counts.skills, 'skill')} · {bot.counts.knows} known · {plural(bot.counts.routines, 'routine')}</small>
          <div className="nb-agent-acts">
            <Link className="gl-btn" data-size="sm" to="/p/$project/work" params={{ project: slug }} search={workSearch(bot.id)}>Hand over work</Link>
          </div>
        </div>
      )}
      {skills && skills.length > 0 && bot && (
        <div className="nb-ol wk-ol">
          <h6>Skills<span>{skills.length}</span></h6>
          <ol>
            {skills.map((s) => (
              <li key={s.id}><button className={s.id === skillId ? 'nb-cur' : undefined}
                onClick={() => void nav({ to: '/p/$project/bots/$botId/skills/$skillId', params: { project: slug, botId: bot.id, skillId: s.id } })}>
                <span className="nb-odt" data-s={s.state === 'active' ? undefined : s.state === 'archived' ? 'skip' : 'need'} /><span className="nb-ot">{s.name}</span><small>{s.uses}</small>
              </button></li>
            ))}
          </ol>
        </div>
      )}
      <div className="nb-ol wk-ol">
        <h6>Bots<span>{bots.length}</span></h6>
        <ol>
          {bots.map((b) => (
            <li key={b.id}><button className={b.id === bot?.id ? 'nb-cur' : undefined} data-testid="bot-side-item"
              onClick={() => void nav({ to: '/p/$project/bots/$botId', params: { project: slug, botId: b.id }, search: {} })}>
              <span className="nb-dot" data-s={botState(b).s} /><span className="nb-ot">{b.name}</span><small>{b.open_questions > 0 ? b.open_questions : ''}</small>
            </button></li>
          ))}
        </ol>
      </div>
    </aside>
  )
}
