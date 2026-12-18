import type { TaskListParams, TaskListResponse } from '../types/tasks'

function toQuery(params: TaskListParams): string {
  const search = new URLSearchParams()
  search.set('limit', String(params.limit))
  search.set('offset', String(params.offset))
  if (params.q) search.set('q', params.q)
  if (params.lead) search.set('lead', params.lead)
  if (params.contributor) search.set('contributor', params.contributor)
  if (params.source) search.set('source', params.source)
  if (params.status) search.set('status', params.status)
  if (params.from) search.set('from', params.from)
  if (params.to) search.set('to', params.to)
  return search.toString()
}

export async function fetchTasks(
  params: TaskListParams,
  signal?: AbortSignal,
): Promise<TaskListResponse> {
  const query = toQuery(params)
  const response = await fetch(`/api/tasks?${query}`, {
    signal,
    headers: { Accept: 'application/json' },
  })
  if (!response.ok) {
    throw new Error(`Tasks request failed (${response.status})`)
  }
  return response.json() as Promise<TaskListResponse>
}