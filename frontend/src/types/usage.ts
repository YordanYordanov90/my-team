export interface OutcomeVolume {
  running: number
  completed: number
  failed: number
  interrupted: number
}

export interface AgentParticipation {
  agent_id: string
  name: string
  tasks_led: number
  contributions: number
}

export interface UsageDailyBucket {
  date: string
  roots_started: number
  completed: number
  failed: number
  interrupted: number
}

export interface UsageReportResponse {
  workspace_id: string
  snapshot_at: string
  timezone: string
  period_start: string
  period_end: string
  date_from: string
  date_to: string
  volume: OutcomeVolume
  finished_total: number
  completion_rate: number | null
  average_finished_duration_seconds: number | null
  total_tokens: number | null
  model_requests: number | null
  usage_coverage_complete: boolean
  usage_roots_missing: number
  participation: AgentParticipation[]
  daily: UsageDailyBucket[]
  storage_available: boolean
}

export interface UsageReportParams {
  from: string
  to: string
}