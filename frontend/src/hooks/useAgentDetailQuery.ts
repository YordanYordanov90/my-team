import { fetchAgentDetail } from '../api/agents'
import type { AgentDetailParams } from '../types/agents'
import { useDashboardQuery } from './useDashboardQuery'

export function useAgentDetailQuery(agentId: string, params: AgentDetailParams) {
  return useDashboardQuery(['agents', agentId, params], (signal) => fetchAgentDetail(agentId, params, signal), Boolean(agentId))
}
