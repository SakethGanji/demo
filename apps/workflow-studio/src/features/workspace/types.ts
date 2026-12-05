/** Workspace read model (engine routes/workspace.py): a notebook seen as typed outputs that update in place. */
import type { Notebook, RunSummary } from '@/features/notebook/types'

export type OutputType = 'table' | 'cases' | 'gallery' | 'text' | 'change' | 'data' | 'pages' | 'chart' | 'check' | 'claims' | 'compare' | 'edits' | 'answers'
export type OutputStatus = 'building' | 'ready' | 'waiting' | 'failed'

export interface CaseItem {
  key: string; cell_id?: string; title: string; status: 'passed' | 'failed' | 'not_run'; detail?: string | null
  method?: string | null; url?: string | null; http_status?: number | null; ms?: number | null
  checks?: { label: string; passed: boolean }[]
}
export interface StepItem { key: string; title: string; status: string; detail?: string | null }
export interface DiffRow { key: Record<string, unknown>; changes: { column: string; before: unknown; after: unknown }[] }

/** Items of the outputs an agent writes itself. Every item has a stable `key`, so a question can sit on one item. */
export interface PageItem { key: string; title: string; summary?: string; status: 'read' | 'reading' | 'blocked' | 'todo' }
export interface ClaimItem { key: string; title: string; detail?: string; status: 'matches' | 'differs' | 'undocumented' | 'not_found'; source?: string; sure?: number }
export interface CompareItem { key: string; title: string; doc: string; doc_source?: string; code: string; code_source?: string; example?: string; sure?: number; ruling?: string; ruled_by?: string }
export interface EditItem { key: string; page: string; before?: string; after: string; source?: string; owner?: string; status?: string }
export interface AnswerItem { key: string; question: string; by?: string; on?: string; answer: string; sources?: string[]; sure?: number }
export interface Point { label: string; value: number; flag?: boolean; passed?: boolean }

export interface OutputContent {
  // pages / chart / check
  total?: number; unit?: string; note?: string; query?: string; series?: Point[]
  threshold?: string; schedule?: string; backtest?: Point[]
  // table
  columns?: string[]; rows?: Record<string, unknown>[]; row_count?: number; truncated?: boolean; cell_id?: string
  // cases / gallery
  items?: (CaseItem | StepItem | PageItem | ClaimItem | CompareItem | EditItem | AnswerItem)[]; artifacts?: { name: string; content_type?: string }[]; status?: string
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

export interface Phase { id: string; n: number; request: string; bench: string | null; bot_id: string | null; title: string | null; created_by: string | null; created_at: string; outputs: number }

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
