/** Bots API (engine routes/bots.py): one function per endpoint, and the TanStack Query hooks over it. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { request } from '@/shared/api/http'
import type { AskResult, Bot, Chain, BotAccess, BotDetail, BotRow, Entry, EntryVersion, Hit, Learned, Proposal, Routine, RoutineRun, Skill, SkillUse, SkillVersion, Subject, WorkRef } from './types'

const enc = encodeURIComponent
const post = <T,>(url: string, body: unknown = {}) => request<T>(url, { method: 'POST', body })

export const botsApi = {
  // bots
  list: (p: string) => request<BotRow[]>(`/projects/${enc(p)}/bots`),
  create: (p: string, body: { name: string; role: string; instructions?: string; template_slug?: string | null; avatar?: string | null; by: string }) => post<Bot>(`/projects/${enc(p)}/bots`, body),
  chains: (p: string) => request<Chain[]>(`/projects/${enc(p)}/chains`),
  get: (id: string) => request<BotDetail>(`/bots/${enc(id)}`),
  patch: (id: string, body: Partial<Pick<Bot, 'name' | 'role' | 'instructions' | 'core_notes' | 'state' | 'avatar' | 'model'>>) => request<Bot>(`/bots/${enc(id)}`, { method: 'PATCH', body }),
  setAccess: (id: string, items: BotAccess[]) => request<BotAccess[]>(`/bots/${enc(id)}/access`, { method: 'PUT', body: { items } }),
  /** start one of the bot's use cases as a work, and run it */
  start: (id: string, body: { use_case: string; connection?: string | null; by: string }) => post<{ notebook_id: string; run_id: string | null }>(`/bots/${enc(id)}/start`, body),
  works: (id: string) => request<WorkRef[]>(`/bots/${enc(id)}/works`),
  /** who does a work; null takes the bot off it */
  assign: (notebookId: string, botId: string | null) => request<{ bot_id: string | null }>(`/notebooks/${enc(notebookId)}/bot`, { method: 'PUT', body: { bot_id: botId } }),

  // what the project knows
  entries: (p: string, q: { subject?: Subject; state?: string; bot?: string; q?: string } = {}) => request<Entry[]>(`/projects/${enc(p)}/memory`, { query: q as Record<string, string> }),
  addEntry: (p: string, body: { subject: Subject; kind: string; title: string; text: string; bot_id?: string | null; by: string }) => post<Entry>(`/projects/${enc(p)}/memory`, body),
  editEntry: (id: string, body: { title?: string; text?: string; subject?: Subject; by: string }) => request<Entry>(`/memory/${enc(id)}`, { method: 'PATCH', body }),
  /** keep | discard (a proposed entry), forget (a current one), undo (the last change), checked (still true today) */
  entryAct: (id: string, act: 'keep' | 'discard' | 'forget' | 'undo' | 'checked', by: string) => post<Entry>(`/memory/${enc(id)}/${act}`, { by }),
  entryVersions: (id: string) => request<EntryVersion[]>(`/memory/${enc(id)}/versions`),

  // skills
  skills: (p: string, bot?: string) => request<Skill[]>(`/projects/${enc(p)}/skills`, { query: bot ? { bot } : {} }),
  addSkill: (p: string, body: { bot_id: string; name: string; description: string; body: string; notebook_id?: string | null; by: string }) => post<Skill>(`/projects/${enc(p)}/skills`, body),
  skill: (id: string) => request<Skill>(`/skills/${enc(id)}`),
  /** a changed body makes a new version; `change` says what changed in a few words */
  editSkill: (id: string, body: { name?: string; description?: string; body?: string; change?: string; by: string }) => request<Skill>(`/skills/${enc(id)}`, { method: 'PATCH', body }),
  skillAct: (id: string, act: 'approve' | 'lock' | 'unlock' | 'pin' | 'unpin' | 'archive' | 'restore', by: string) => post<Skill>(`/skills/${enc(id)}/${act}`, { by }),
  revertSkill: (id: string, to: number, by: string) => post<Skill>(`/skills/${enc(id)}/revert`, { to, by }),
  skillVersions: (id: string) => request<SkillVersion[]>(`/skills/${enc(id)}/versions`),
  skillUses: (id: string) => request<SkillUse[]>(`/skills/${enc(id)}/uses`),

  // routines
  routines: (p: string, bot?: string) => request<Routine[]>(`/projects/${enc(p)}/routines`, { query: bot ? { bot } : {} }),
  addRoutine: (p: string, body: Partial<Routine> & { name: string; by: string }) => post<Routine>(`/projects/${enc(p)}/routines`, body),
  editRoutine: (id: string, body: Partial<Pick<Routine, 'name' | 'cron' | 'every_seconds' | 'enabled' | 'deliver' | 'request'>>) => request<Routine>(`/routines/${enc(id)}`, { method: 'PATCH', body }),
  runRoutine: (id: string, by: string) => post<RoutineRun>(`/routines/${enc(id)}/run`, { by }),
  routineRuns: (id: string) => request<RoutineRun[]>(`/routines/${enc(id)}/runs`),

  // a work: what it used and what it learned
  learned: (notebookId: string) => request<Learned>(`/notebooks/${enc(notebookId)}/learned`),
  proposalAct: (id: string, act: 'keep' | 'discard' | 'undo', by: string) => post<Proposal>(`/learn-proposals/${enc(id)}/${act}`, { by }),
  /** propose an output's content as knowledge */
  rememberOutput: (outputId: string, by: string) => post<Proposal[]>(`/workspace-outputs/${enc(outputId)}/remember`, { by }),

  // search and ask
  search: (p: string, q: string) => request<Hit[]>(`/projects/${enc(p)}/search`, { query: { q } }),
  ask: (p: string, q: string, by: string) => post<AskResult>(`/projects/${enc(p)}/ask`, { q, by }),
}

export const botKeys = {
  list: (p: string) => ['bots', p] as const,
  bot: (id: string) => ['bot', id] as const,
  /** start one of the bot's use cases as a work, and run it */
  start: (id: string, body: { use_case: string; connection?: string | null; by: string }) => post<{ notebook_id: string; run_id: string | null }>(`/bots/${enc(id)}/start`, body),
  works: (id: string) => ['bot-works', id] as const,
  entries: (p: string, q: object = {}) => ['memory', p, q] as const,
  entryVersions: (id: string) => ['memory-versions', id] as const,
  skills: (p: string, bot?: string) => ['skills', p, bot ?? ''] as const,
  skill: (id: string) => ['skill', id] as const,
  skillVersions: (id: string) => ['skill-versions', id] as const,
  skillUses: (id: string) => ['skill-uses', id] as const,
  routines: (p: string, bot?: string) => ['routines', p, bot ?? ''] as const,
  learned: (notebookId: string) => ['learned', notebookId] as const,
}

export const useBots = (p: string) => useQuery({ queryKey: botKeys.list(p), queryFn: () => botsApi.list(p), refetchInterval: 5000 })
export const useBot = (id: string) => useQuery({ queryKey: botKeys.bot(id), queryFn: () => botsApi.get(id) })
export const useBotWorks = (id: string) => useQuery({ queryKey: botKeys.works(id), queryFn: () => botsApi.works(id) })
export const useEntries = (p: string, q: Parameters<typeof botsApi.entries>[1] = {}) => useQuery({ queryKey: botKeys.entries(p, q), queryFn: () => botsApi.entries(p, q) })
export const useSkills = (p: string, bot?: string) => useQuery({ queryKey: botKeys.skills(p, bot), queryFn: () => botsApi.skills(p, bot) })
export const useSkill = (id: string) => useQuery({ queryKey: botKeys.skill(id), queryFn: () => botsApi.skill(id) })
export const useRoutines = (p: string, bot?: string) => useQuery({ queryKey: botKeys.routines(p, bot), queryFn: () => botsApi.routines(p, bot) })
export const useLearned = (notebookId: string) => useQuery({ queryKey: botKeys.learned(notebookId), queryFn: () => botsApi.learned(notebookId) })

/** Any change to bots, knowledge, skills or routines refreshes all of them: the lists are small and cross-linked. */
export const useChains = (p: string) => useQuery({ queryKey: ['bots', p, 'chains'], queryFn: () => botsApi.chains(p), staleTime: 60_000 })

export function useBotsRefresh() {
  const qc = useQueryClient()
  return () => {
    for (const k of ['bots', 'bot', 'bot-works', 'memory', 'memory-versions', 'skills', 'skill', 'skill-versions', 'skill-uses', 'routines', 'learned'])
      void qc.invalidateQueries({ queryKey: [k] })
  }
}

/** A mutation over any botsApi call that refreshes on settle: `const act = useBotAct(); act.mutate(() => botsApi.skillAct(id, 'lock', me))`. */
export function useBotAct() {
  const refresh = useBotsRefresh()
  return useMutation({ mutationFn: (fn: () => Promise<unknown>) => fn(), onSettled: refresh })
}
