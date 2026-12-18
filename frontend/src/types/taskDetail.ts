import type { ActivityItem } from './activity'
import type { OverviewRun, UsageSummary } from './overview'

export interface TaskRunDetail extends OverviewRun {
  duration_seconds: number | null
}

export interface TaskDetailResponse {
  workspace_id: string
  snapshot_at: string
  task_id: string
  root_usage: UsageSummary | null
  slack_permalink: string | null
  runs: TaskRunDetail[]
  activity: ActivityItem[]
  activity_milestones_only: boolean
}