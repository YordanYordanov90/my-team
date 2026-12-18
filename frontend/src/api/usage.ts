import type { UsageReportParams, UsageReportResponse } from '../types/usage'

export async function fetchUsageReport(
  params: UsageReportParams,
  signal?: AbortSignal,
): Promise<UsageReportResponse> {
  const search = new URLSearchParams()
  search.set('from', params.from)
  search.set('to', params.to)
  const response = await fetch(`/api/usage?${search.toString()}`, {
    signal,
    headers: { Accept: 'application/json' },
  })
  if (!response.ok) {
    throw new Error(`Usage report failed (${response.status})`)
  }
  return response.json() as Promise<UsageReportResponse>
}