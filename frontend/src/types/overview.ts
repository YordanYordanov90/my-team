import type { ActivityItem } from './activity'

export interface RosterAgent {
  agent_id: string
  name: string
  enabled: boolean
}

export interface UsageSummary {
  requests?: number | null
  total_tokens?: number | null
}

export interface OverviewRun {
  run_id: string
  root_run_id: string
  parent_run_id: string | null
  label: string
  agent_id: string
  source: string
  status: string
  delivery_state: string
  started_at: string
  ended_at: string | null
  failure_summary: string | null
  slack_permalink: string | null
  usage?: UsageSummary | null
}

export interface ActiveTask {
  root: OverviewRun
  descendants: OverviewRun[]
}

export interface TodayTotals {
  timezone: string
  period_start: string
  period_end: string
  roots_started: number
  roots_finished: number
  roots_failed_or_interrupted: number
  total_tokens: number | null
  model_requests: number | null
  usage_coverage_complete: boolean
}

export interface OverviewResponse {
  workspace_id: string
  snapshot_at: string
  roster: RosterAgent[]
  active: ActiveTask | null
  recent: OverviewRun[]
  today: TodayTotals
  activity: ActivityItem[]
  storage_available: boolean
}