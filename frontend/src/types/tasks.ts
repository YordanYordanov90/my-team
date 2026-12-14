import type { OverviewRun } from './overview'

export interface TaskListItem extends OverviewRun {
  participant_agent_ids: string[]
}

export interface TaskListResponse {
  workspace_id: string
  snapshot_at: string
  items: TaskListItem[]
  total: number
  limit: number
  offset: number
  storage_available: boolean
}

export interface TaskListParams {
  q: string
  lead: string
  contributor: string
  source: '' | 'dm' | 'channel'
  status: '' | 'running' | 'completed' | 'failed' | 'interrupted'
  from: string
  to: string
  offset: number
  limit: number
  inspect: string
}

export const DEFAULT_TASK_LIST_PARAMS: TaskListParams = {
  q: '',
  lead: '',
  contributor: '',
  source: '',
  status: '',
  from: '',
  to: '',
  offset: 0,
  limit: 20,
  inspect: '',
}