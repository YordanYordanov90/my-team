export type RefreshVisualState =
  | 'loading'
  | 'ready'
  | 'empty'
  | 'stale'
  | 'unavailable'

interface RefreshStateInput {
  hasData: boolean
  isLoading: boolean
  isError: boolean
  storageAvailable: boolean
  hasActivity: boolean
}

export function resolveRefreshVisualState({
  hasData,
  isLoading,
  isError,
  storageAvailable,
  hasActivity,
}: RefreshStateInput): RefreshVisualState {
  if (!storageAvailable && hasData) {
    return 'unavailable'
  }
  if (!hasData && isLoading) {
    return 'loading'
  }
  if (!hasData && isError) {
    return 'unavailable'
  }
  if (isError && hasData) {
    return 'stale'
  }
  if (hasData && !hasActivity && storageAvailable) {
    return 'empty'
  }
  return 'ready'
}

export function formatRefreshTime(iso: string | undefined): string {
  if (!iso) {
    return '—'
  }
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) {
    return '—'
  }
  return date.toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}