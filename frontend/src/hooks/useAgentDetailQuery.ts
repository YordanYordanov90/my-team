import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { fetchAgentDetail } from '../api/agents'
import type { AgentDetailParams } from '../types/agents'
import { useDocumentVisible } from './useDocumentVisible'

const POLL_MS = 5000

export function useAgentDetailQuery(agentId: string, params: AgentDetailParams) {
  const visible = useDocumentVisible()

  return useQuery({
    queryKey: ['agents', agentId, params],
    queryFn: ({ signal }) => fetchAgentDetail(agentId, params, signal),
    enabled: Boolean(agentId),
    refetchInterval: visible ? POLL_MS : false,
    refetchIntervalInBackground: false,
    placeholderData: keepPreviousData,
    retry: 1,
  })
}