import type { AgentDetailParams, AgentDetailResponse, AgentListResponse } from '../types/agents'

export async function fetchAgents(signal?: AbortSignal): Promise<AgentListResponse> {
  const response = await fetch('/api/agents', {
    signal,
    headers: { Accept: 'application/json' },
  })
  if (!response.ok) {
    throw new Error(`Agents request failed (${response.status})`)
  }
  return response.json() as Promise<AgentListResponse>
}

function detailQuery(params: AgentDetailParams): string {
  const search = new URLSearchParams()
  search.set('led_limit', String(params.led_limit))
  search.set('led_offset', String(params.led_offset))
  search.set('contribution_limit', String(params.contribution_limit))
  search.set('contribution_offset', String(params.contribution_offset))
  return search.toString()
}

export async function fetchAgentDetail(
  agentId: string,
  params: AgentDetailParams,
  signal?: AbortSignal,
): Promise<AgentDetailResponse> {
  const query = detailQuery(params)
  const response = await fetch(`/api/agents/${encodeURIComponent(agentId)}?${query}`, {
    signal,
    headers: { Accept: 'application/json' },
  })
  if (!response.ok) {
    throw new Error(`Agent detail request failed (${response.status})`)
  }
  return response.json() as Promise<AgentDetailResponse>
}