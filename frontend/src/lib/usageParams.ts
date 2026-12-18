import type { UsageReportParams } from '../types/usage'

export function localTodayIsoDate(): string {
  const parts = new Intl.DateTimeFormat('en-CA', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date())
  const year = parts.find((p) => p.type === 'year')?.value ?? '1970'
  const month = parts.find((p) => p.type === 'month')?.value ?? '01'
  const day = parts.find((p) => p.type === 'day')?.value ?? '01'
  return `${year}-${month}-${day}`
}

export const DEFAULT_USAGE_PARAMS: UsageReportParams = {
  from: localTodayIsoDate(),
  to: localTodayIsoDate(),
}

export function parseUsageParams(searchParams: URLSearchParams): UsageReportParams {
  const from = searchParams.get('from')?.trim() || DEFAULT_USAGE_PARAMS.from
  const to = searchParams.get('to')?.trim() || DEFAULT_USAGE_PARAMS.to
  return { from, to }
}

export function usageParamsToSearchParams(params: UsageReportParams): URLSearchParams {
  const next = new URLSearchParams()
  if (params.from) next.set('from', params.from)
  if (params.to) next.set('to', params.to)
  return next
}