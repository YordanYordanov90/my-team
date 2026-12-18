import { fetchUsageReport } from '../api/usage'
import type { UsageReportParams } from '../types/usage'
import { useDashboardQuery } from './useDashboardQuery'

export function useUsageQuery(params: UsageReportParams) {
  return useDashboardQuery(['usage', params], (signal) => fetchUsageReport(params, signal))
}
