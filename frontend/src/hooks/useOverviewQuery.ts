import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { fetchOverview } from '../api/overview'
import { useDocumentVisible } from './useDocumentVisible'

const POLL_MS = 5000

export function useOverviewQuery() {
  const visible = useDocumentVisible()

  return useQuery({
    queryKey: ['overview'],
    queryFn: ({ signal }) => fetchOverview(signal),
    refetchInterval: visible ? POLL_MS : false,
    refetchIntervalInBackground: false,
    placeholderData: keepPreviousData,
    retry: 1,
  })
}