import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { fetchActivity } from '../api/activity'
import { useDocumentVisible } from './useDocumentVisible'
import type { ActivityListParams } from '../types/activity'

const POLL_MS = 5000

export function useActivityQuery(params: ActivityListParams) {
  const visible = useDocumentVisible()

  return useQuery({
    queryKey: ['activity', params],
    queryFn: ({ signal }) => fetchActivity(params, signal),
    refetchInterval: visible ? POLL_MS : false,
    refetchIntervalInBackground: false,
    placeholderData: keepPreviousData,
    retry: 1,
  })
}