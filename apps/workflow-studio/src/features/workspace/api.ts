/** Workspace API (engine routes/workspace.py), one function per endpoint, and the TanStack Query hooks over it. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { request } from '@/shared/api/http'
import { nbKeys } from '@/features/notebook/hooks'
import { notebookApi } from '@/features/notebook/api'
import type { AgentResult, OutputContent, Phase, Thread, VersionInfo, WorkspaceView } from './types'

const enc = encodeURIComponent

export const wsApi = {
  view: (id: string, viewer: string) => request<WorkspaceView>(`/notebooks/${enc(id)}/workspace`, { query: { viewer } }),
  addPhase: (id: string, body: { request: string; by: string; apply: boolean }) =>
    request<Phase & { agent?: AgentResult }>(`/notebooks/${enc(id)}/phases`, { method: 'POST', body }),
  addThread: (id: string, body: { kind: 'note' | 'question'; body: string; output_id?: string | null; item_key?: string | null; by: string; apply?: boolean }) =>
    request<Thread & { agent?: AgentResult }>(`/notebooks/${enc(id)}/threads`, { method: 'POST', body }),
  /** `remember` keeps the answer as a project decision, so it is not asked again; left out, the engine decides */
  answer: (threadId: string, answer: string, by: string, remember?: boolean) =>
    request<Thread>(`/workspace-threads/${enc(threadId)}/answer`, { method: 'POST', body: remember === undefined ? { answer, by } : { answer, by, remember } }),
  reassign: (threadId: string, assignee: string, by: string) => request<Thread>(`/workspace-threads/${enc(threadId)}/reassign`, { method: 'POST', body: { assignee, by } }),
  seen: (outputId: string, user: string) => request<{ seen_version: number }>(`/workspace-outputs/${enc(outputId)}/seen`, { method: 'POST', body: { user } }),
  versions: (outputId: string) => request<VersionInfo[]>(`/workspace-outputs/${enc(outputId)}/versions`),
  version: (outputId: string, n: number) => request<VersionInfo & { content: OutputContent }>(`/workspace-outputs/${enc(outputId)}/versions/${n}`),
  revert: (outputId: string, to: number, by: string) => request<{ head_version: number }>(`/workspace-outputs/${enc(outputId)}/revert`, { method: 'POST', body: { to, by } }),
  inbox: (project: string, assignee?: string) => request<Thread[]>(`/projects/${enc(project)}/workspace/inbox`, { query: assignee ? { assignee } : {} }),
}

export const wsKeys = {
  view: (id: string) => ['workspace', id] as const,
  versions: (outputId: string) => ['workspace-versions', outputId] as const,
  inbox: (pid: string) => ['workspace-inbox', pid] as const,
}

/** The workspace polls while a run holds the notebook, so outputs fill in as cells finish. */
export function useWorkspace(id: string, viewer: string) {
  return useQuery({
    queryKey: wsKeys.view(id),
    queryFn: () => wsApi.view(id, viewer),
    refetchInterval: (q) => (q.state.data?.notebook.active_run_id || q.state.data?.threads.some((t) => t.state === 'applying') ? 1000 : false),
  })
}

export function useVersions(outputId: string, head: number, enabled: boolean) {
  return useQuery({ queryKey: [...wsKeys.versions(outputId), head], queryFn: () => wsApi.versions(outputId), enabled })
}

export function useInbox(pid: string) {
  return useQuery({ queryKey: wsKeys.inbox(pid), queryFn: () => wsApi.inbox(pid), refetchInterval: 5000 })
}

export function useWorkspaceActions(id: string, pid: string, me: string) {
  const qc = useQueryClient()
  const refresh = () => {
    void qc.invalidateQueries({ queryKey: wsKeys.view(id) })
    void qc.invalidateQueries({ queryKey: wsKeys.inbox(pid) })
    void qc.invalidateQueries({ queryKey: nbKeys.list(pid) })
  }
  const m = <A, R>(fn: (a: A) => Promise<R>) => ({ mutationFn: fn, onSettled: refresh })
  return {
    refresh,
    run: useMutation({ mutationFn: () => notebookApi.run(id, { triggered_by: me, continue_on_fail: true }), onSettled: refresh }),
    cancel: useMutation(m((runId: string) => notebookApi.cancel(runId))),
    note: useMutation(m((a: { body: string; output_id?: string | null; apply: boolean }) => wsApi.addThread(id, { kind: 'note', by: me, ...a }))),
    phase: useMutation(m((a: { request: string; apply: boolean }) => wsApi.addPhase(id, { by: me, ...a }))),
    answer: useMutation(m((a: { threadId: string; answer: string; remember?: boolean }) => wsApi.answer(a.threadId, a.answer, me, a.remember))),
    reassign: useMutation(m((a: { threadId: string; assignee: string }) => wsApi.reassign(a.threadId, a.assignee, me))),
    seen: useMutation({ mutationFn: (outputId: string) => wsApi.seen(outputId, me), onSuccess: () => qc.invalidateQueries({ queryKey: wsKeys.view(id) }) }),
    revert: useMutation(m((a: { outputId: string; to: number }) => wsApi.revert(a.outputId, a.to, me))),
  }
}
