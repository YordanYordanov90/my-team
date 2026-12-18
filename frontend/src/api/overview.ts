import type { OverviewResponse } from '../types/overview'

export async function fetchOverview(signal?: AbortSignal): Promise<OverviewResponse> {
  const response = await fetch('/api/overview', {
    signal,
    headers: { Accept: 'application/json' },
  })
  if (!response.ok) {
    throw new Error(`Overview request failed (${response.status})`)
  }
  return (await response.json()) as OverviewResponse
}