export interface ActivityItem {
  activity_id: string
  task_id: string
  run_id: string
  agent_id: string
  kind: string
  occurred_at: string
  title: string
  description?: string | null
  tool_id?: string | null
  invocation_id?: string | null
  outcome?: string | null
  delivery_state?: string | null
  run_status?: string | null
  milestones_only: boolean
}

export interface ActivityFeedResponse {
  workspace_id: string
  snapshot_at: string
  items: ActivityItem[]
  total: number
  limit: number
  offset: number
  storage_available: boolean
}

export const ACTIVITY_KIND_OPTIONS = [
  { value: '', label: 'All types' },
  { value: 'run_started', label: 'Run started' },
  { value: 'run_finished', label: 'Run finished' },
  { value: 'tool_started', label: 'Tool started' },
  { value: 'tool_completed', label: 'Tool completed' },
  { value: 'tool_failed', label: 'Tool failed' },
  { value: 'delivery_changed', label: 'Delivery update' },
] as const

export interface ActivityListParams {
  limit: number
  offset: number
  agent?: string
  task?: string
  type?: string
}