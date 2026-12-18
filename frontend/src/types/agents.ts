import type { TaskListItem } from './tasks'
import type { AgentActivity } from '../lib/agentActivity'

export interface ConfiguredTool {
  tool_id: string
  description: string
}

export interface DelegationTarget {
  agent_id: string
  name: string
}

export interface AgentProfileSummary {
  agent_id: string
  name: string
  enabled: boolean
  configured: boolean
  activity: AgentActivity
  tools: ConfiguredTool[]
  delegation_targets: DelegationTarget[]
  tasks_led_total: number
  contributions_total: number
}

export interface AgentListResponse {
  workspace_id: string
  snapshot_at: string
  agents: AgentProfileSummary[]
  storage_available: boolean
}

export interface AgentDetailResponse extends AgentProfileSummary {
  storage_available: boolean
  workspace_id: string
  snapshot_at: string
  tasks_led: TaskListItem[]
  tasks_led_limit: number
  tasks_led_offset: number
  contributions: TaskListItem[]
  contributions_limit: number
  contributions_offset: number
}

export interface AgentDetailParams {
  led_limit: number
  led_offset: number
  contribution_limit: number
  contribution_offset: number
}