import { fetchAgents } from '../api/agents'
import { useDashboardQuery } from './useDashboardQuery'

export function useAgentsQuery() {
  return useDashboardQuery(['agents'], (signal) => fetchAgents(signal))
}
