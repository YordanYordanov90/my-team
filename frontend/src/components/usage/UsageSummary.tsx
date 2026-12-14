import type { UsageReportResponse } from '../../types/usage'

interface UsageSummaryProps {
  report: UsageReportResponse
}

export function UsageSummary({ report }: UsageSummaryProps) {
  const started =
    report.volume.running +
    report.volume.completed +
    report.volume.failed +
    report.volume.interrupted

  const completionLabel =
    report.completion_rate == null
      ? '—'
      : `${Math.round(report.completion_rate * 100)}%`

  const durationLabel = formatDuration(report.average_finished_duration_seconds)
  const tokenLabel =
    report.total_tokens == null ? '—' : report.total_tokens.toLocaleString()
  const requestLabel =
    report.model_requests == null ? '—' : report.model_requests.toLocaleString()

  return (
    <section
      className="grid gap-3 rounded-lg border border-border bg-panel p-4 sm:grid-cols-2 lg:grid-cols-4"
      aria-label="Usage summary"
    >
      <Metric label="Tasks started" value={started} hint={`${report.timezone} · ${report.date_from} → ${report.date_to}`} />
      <Metric label="Completed" value={report.volume.completed} />
      <Metric label="Failed / interrupted" value={report.volume.failed + report.volume.interrupted} />
      <Metric label="Still running" value={report.volume.running} />
      <Metric label="Completion rate" value={completionLabel} hint="Among finished tasks in period" />
      <Metric label="Avg finished duration" value={durationLabel} />
      <Metric
        label="Tokens"
        value={tokenLabel}
        hint={
          report.usage_coverage_complete
            ? 'Root totals (each task counted once)'
            : `${report.usage_roots_missing} task(s) missing usage`
        }
      />
      <Metric label="Model requests" value={requestLabel} />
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

function formatDuration(seconds: number | null): string {
  if (seconds == null) {
    return '—'
  }
  if (seconds < 60) {
    return `${seconds}s`
  }
  const minutes = Math.floor(seconds / 60)
  const rem = seconds % 60
  if (minutes < 60) {
    return rem ? `${minutes}m ${rem}s` : `${minutes}m`
  }
  const hours = Math.floor(minutes / 60)
  const remMinutes = minutes % 60
  return remMinutes ? `${hours}h ${remMinutes}m` : `${hours}h`
}