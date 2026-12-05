/** Workspace read model (engine routes/workspace.py): a notebook seen as typed outputs that update in place. */
import type { Notebook, RunSummary } from '@/features/notebook/types'

export type OutputType = 'table' | 'cases' | 'gallery' | 'text' | 'change' | 'data'
export type OutputStatus = 'building' | 'ready' | 'waiting' | 'failed'

export interface CaseItem {
  key: string; cell_id?: string; title: string; status: 'passed' | 'failed' | 'not_run'; detail?: string | null
  method?: string | null; url?: string | null; http_status?: number | null; ms?: number | null
  checks?: { label: string; passed: boolean }[]
}
export interface StepItem { key: string; title: string; status: string; detail?: string | null }
export interface DiffRow { key: Record<string, unknown>; changes: { column: string; before: unknown; after: unknown }[] }

export interface OutputContent {
  // table
  columns?: string[]; rows?: Record<string, unknown>[]; row_count?: number; truncated?: boolean; cell_id?: string
  // cases / gallery
  items?: (CaseItem | StepItem)[]; artifacts?: { name: string; content_type?: string }[]; status?: string
  // change
  table?: string; diff?: DiffRow[]; state?: string
  // text / data / failed
  markdown?: string; value?: unknown; error?: { code?: string; message?: string } | string | null
}

export interface OutputSource { output_id: string; title: string; version: number; head_version: number; stale: boolean }

export interface Output {
  id: string; key: string; type: OutputType; title: string; position: number; phase_id: string | null
  status: OutputStatus; head_version: number; content: OutputContent | null; change: string | null; updated_at: string
  source_cells: string[]; sources: OutputSource[]; stale: boolean; changed: boolean; seen_version: number; open_questions: number
}

export interface Phase { id: string; n: number; request: string; bench: string | null; created_by: string | null; created_at: string; outputs: number }

export interface Thread {
  id: string; notebook_id: string; output_id: string | null; item_key: string | null; kind: 'question' | 'note'; body: string
  options: string[]; assignee: string | null; state: 'open' | 'applying' | 'answered' | 'applied' | 'undone'; answer: string | null
  answered_by: string | null; applied_version: number | null; by: string | null; created_at: string; closed_at: string | null
  action: string | null; notebook_title?: string
}

export interface WsEvent { id: string; kind: string; text: string; detail: string | null; output_id: string | null; phase_id: string | null; by: string | null; at: string }

export interface WorkspaceView {
  notebook: Omit<Notebook, 'cells' | 'runs'>
  phases: Phase[]; outputs: Output[]; threads: Thread[]; events: WsEvent[]; runs: RunSummary[]; cell_count: number
}

export interface VersionInfo { n: number; change: string | null; cause: string | null; by: string | null; by_kind: string; created_at: string; head: boolean }
export interface AgentResult { planned: string[]; run_id: string | null; reason: string | null }
