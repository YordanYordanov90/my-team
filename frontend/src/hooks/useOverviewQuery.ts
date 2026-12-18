import { fetchOverview } from '../api/overview'
import { useDashboardQuery } from './useDashboardQuery'

export function useOverviewQuery() {
  return useDashboardQuery(['overview'], (signal) => fetchOverview(signal))
}
