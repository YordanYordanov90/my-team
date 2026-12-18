import type { RefreshVisualState } from '../../lib/refreshState'

const LABELS: Record<RefreshVisualState, string> = {
  loading: 'Loading…',
  ready: 'Up to date',
  empty: 'Idle — no recorded tasks',
  stale: 'Stale — showing last good snapshot',
  unavailable: 'History unavailable',
}

const TONE: Record<RefreshVisualState, string> = {
  loading: 'text-muted',
  ready: 'text-muted',
  empty: 'text-muted',
  stale: 'text-accent',
  unavailable: 'text-danger',
}

interface RefreshIndicatorProps {
  state: RefreshVisualState
  lastSuccessfulAt?: string
}

export function RefreshIndicator({ state, lastSuccessfulAt }: RefreshIndicatorProps) {
  const timeLabel = state !== 'unavailable' && lastSuccessfulAt
    ? new Date(lastSuccessfulAt).toLocaleTimeString([], {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
      })
    : null

  return (
    <div className={`text-xs ${TONE[state]}`} role="status" aria-live="polite">
      <span className="font-medium">
        <span
          aria-hidden
          className={`mr-2 inline-block size-1.5 rounded-full ${state === 'ready' || state === 'empty' ? 'bg-success' : 'bg-current'}`}
        />
        {LABELS[state]}
      </span>
      {timeLabel ? <span className="text-muted"> · Last refresh {timeLabel}</span> : null}
    </div>
  )
}