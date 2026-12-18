import type { ActivityFeedResponse, ActivityListParams } from '../types/activity'

function buildSearch(params: ActivityListParams): string {
  const query = new URLSearchParams()
  query.set('limit', String(params.limit))
  query.set('offset', String(params.offset))
  if (params.agent) {
    query.set('agent', params.agent)
  }
  if (params.task) {
    query.set('task', params.task)
  }
  if (params.type) {
    query.set('type', params.type)
  }
  return query.toString()
}

export async function fetchActivity(
  params: ActivityListParams,
  signal?: AbortSignal,
): Promise<ActivityFeedResponse> {
  const response = await fetch(`/api/activity?${buildSearch(params)}`, {
    signal,
    headers: { Accept: 'application/json' },
  })
  if (!response.ok) {
    throw new Error(`Activity request failed (${response.status})`)
  }
  return (await response.json()) as ActivityFeedResponse
}