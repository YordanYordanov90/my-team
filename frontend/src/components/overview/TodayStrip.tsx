import type { TodayTotals } from '../../types/overview'

interface TodayStripProps {
  today: TodayTotals | undefined
}

export function TodayStrip({ today }: TodayStripProps) {
  if (!today) {
    return (
      <div className="grid gap-3 rounded-lg border border-border bg-panel p-4 md:grid-cols-4">
        {Array.from({ length: 4 }).map((_, index) => (
          <div key={index} className="h-10 animate-pulse rounded bg-panel-muted" />
        ))}
      </div>
    )
  }

  const tokenLabel =
    today.total_tokens == null ? '—' : today.total_tokens.toLocaleString()

  return (
    <section
      className="grid gap-3 rounded-lg border border-border bg-panel p-4 sm:grid-cols-2 lg:grid-cols-4"
      aria-label="Today"
    >
      <Metric label="Started" value={today.roots_started} />
      <Metric label="Finished" value={today.roots_finished} />
      <Metric label="Failed / interrupted" value={today.roots_failed_or_interrupted} />
      <Metric
        label="Tokens"
        value={tokenLabel}
        hint={
          today.usage_coverage_complete ? `Local day · ${today.timezone}` : 'Partial usage data'
        }
      />
    </section>
  )
}

function Metric({
  label,
  value,
  hint,
}: {
  label: string
  value: string | number
  hint?: string
}) {
  return (
    <div>
      <div className="text-xs uppercase tracking-wide text-muted">{label}</div>
      <div className="text-lg font-semibold tabular-nums">{value}</div>
      {hint ? <div className="text-xs text-muted">{hint}</div> : null}
    </div>
  )
}