import { fetchActivity } from '../api/activity'
import { useDashboardQuery } from './useDashboardQuery'
import type { ActivityListParams } from '../types/activity'

export function useActivityQuery(params: ActivityListParams) {
  return useDashboardQuery(['activity', params], (signal) => fetchActivity(params, signal))
}
