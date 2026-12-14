import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { fetchAgents } from '../api/agents'
import { useDocumentVisible } from './useDocumentVisible'

const POLL_MS = 5000

export function useAgentsQuery() {
  const visible = useDocumentVisible()

  return useQuery({
    queryKey: ['agents'],
    queryFn: ({ signal }) => fetchAgents(signal),
    refetchInterval: visible ? POLL_MS : false,
    refetchIntervalInBackground: false,
    placeholderData: keepPreviousData,
    retry: 1,
  })
}