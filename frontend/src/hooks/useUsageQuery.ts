import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { fetchUsageReport } from '../api/usage'
import type { UsageReportParams } from '../types/usage'
import { useDocumentVisible } from './useDocumentVisible'

const POLL_MS = 5000

export function useUsageQuery(params: UsageReportParams) {
  const visible = useDocumentVisible()

  return useQuery({
    queryKey: ['usage', params],
    queryFn: ({ signal }) => fetchUsageReport(params, signal),
    refetchInterval: visible ? POLL_MS : false,
    refetchIntervalInBackground: false,
    placeholderData: keepPreviousData,
    retry: 1,
  })
}