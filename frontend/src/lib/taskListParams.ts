import type { TaskListParams } from '../types/tasks'
import { DEFAULT_TASK_LIST_PARAMS } from '../types/tasks'

const STATUS_VALUES = new Set([
  '',
  'running',
  'completed',
  'failed',
  'interrupted',
])
const SOURCE_VALUES = new Set(['', 'dm', 'channel'])

export function parseTaskListParams(
  searchParams: URLSearchParams,
): TaskListParams {
  const limitRaw = Number(searchParams.get('limit') ?? DEFAULT_TASK_LIST_PARAMS.limit)
  const offsetRaw = Number(searchParams.get('offset') ?? DEFAULT_TASK_LIST_PARAMS.offset)
  const status = searchParams.get('status') ?? ''
  const source = searchParams.get('source') ?? ''
  return {
    q: searchParams.get('q') ?? '',
    lead: searchParams.get('lead') ?? '',
    contributor: searchParams.get('contributor') ?? '',
    source: SOURCE_VALUES.has(source) ? (source as TaskListParams['source']) : '',
    status: STATUS_VALUES.has(status)
      ? (status as TaskListParams['status'])
      : '',
    from: searchParams.get('from') ?? '',
    to: searchParams.get('to') ?? '',
    offset: Number.isFinite(offsetRaw) && offsetRaw >= 0 ? offsetRaw : 0,
    limit:
      Number.isFinite(limitRaw) && limitRaw >= 1 && limitRaw <= 100
        ? limitRaw
        : DEFAULT_TASK_LIST_PARAMS.limit,
    inspect: searchParams.get('inspect') ?? '',
  }
}

export function taskListParamsToSearchParams(
  params: TaskListParams,
): URLSearchParams {
  const next = new URLSearchParams()
  if (params.q) next.set('q', params.q)
  if (params.lead) next.set('lead', params.lead)
  if (params.contributor) next.set('contributor', params.contributor)
  if (params.source) next.set('source', params.source)
  if (params.status) next.set('status', params.status)
  if (params.from) next.set('from', params.from)
  if (params.to) next.set('to', params.to)
  if (params.offset > 0) next.set('offset', String(params.offset))
  if (params.limit !== DEFAULT_TASK_LIST_PARAMS.limit) {
    next.set('limit', String(params.limit))
  }
  if (params.inspect) next.set('inspect', params.inspect)
  return next
}

export function listSearchFromParams(params: TaskListParams): string {
  const encoded = taskListParamsToSearchParams(params).toString()
  return encoded ? `?${encoded}` : ''
}