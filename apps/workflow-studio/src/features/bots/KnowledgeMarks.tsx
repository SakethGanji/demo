/** The small marks every knowledge line carries: where it came from, its state, and the bot's round tile. */
import { Bot as BotIcon, Globe, Server, User, type LucideIcon } from 'lucide-react'
import { ORIGIN_TEXT, STATE_TEXT, STATE_TONE } from './known'
import type { Bot, EntryState, Origin } from './types'
import './known.css'

const ORIGIN_ICON: Record<Origin, LucideIcon> = { person: User, project_system: Server, outside: Globe, bot: BotIcon }

/** Where a fact came from. Outside content is the one that must stand out: it is never trusted without a person. */
export function OriginMark({ origin, text = true }: { origin: Origin; text?: boolean }) {
  const I = ORIGIN_ICON[origin] ?? User
  return <span className="kn-origin" data-o={origin} title={ORIGIN_TEXT[origin]}><I />{text && ORIGIN_TEXT[origin]}</span>
}

export const StatePill = ({ state }: { state: EntryState }) => <span className="nb-st" data-tone={STATE_TONE[state] ?? 'neutral'}>{STATE_TEXT[state] ?? state}</span>

/** A bot's round initial tile, tinted with its hue. */
export function BotTile({ bot }: { bot: Pick<Bot, 'name' | 'avatar'> }) {
  return <span className="kn-bot" style={bot.avatar ? { ['--kn-hue' as string]: `var(--hue-${bot.avatar})` } : undefined} title={bot.name} aria-hidden>{bot.name.trim().charAt(0).toUpperCase() || '?'}</span>
}
