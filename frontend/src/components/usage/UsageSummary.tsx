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
      className="usage-summary glass"
      aria-label="Usage summary"
    >
      <div className="flex flex-col items-center justify-center gap-3">
        <h2 className="text-sm font-medium">Completion rate</h2>
        <div
          className="completion-ring"
          style={{ backgroundImage: `conic-gradient(#ffb36b, #ff853d ${(report.completion_rate ?? 0) * 100}%, #ffffff12 0)` }}
        >
          <div className="grid size-full place-items-center rounded-full bg-panel font-mono text-2xl">
            {completionLabel}
          </div>
        </div>
        <span className="text-xs text-muted">Among finished tasks</span>
      </div>
      <div className="grid grid-cols-2 gap-5">
        <Metric label="Tasks started" value={started} />
        <Metric label="Completed" value={report.volume.completed} />
        <Metric label="Failed / interrupted" value={report.volume.failed + report.volume.interrupted} />
        <Metric label="Still running" value={report.volume.running} />
      </div>
      <div className="grid gap-4">
        <Metric label="Tokens" value={tokenLabel} hint={
          report.usage_coverage_complete
            ? 'Root totals · each task counted once'
            : `${report.usage_roots_missing} ${report.usage_roots_missing === 1 ? 'task' : 'tasks'} missing usage`
        } />
        <div className="grid grid-cols-2 gap-4">
          <Metric label="Model requests" value={requestLabel} />
          <Metric label="Avg. finished duration" value={durationLabel} />
        </div>
      </div>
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
      <div className="text-xs text-muted">{label}</div>
      <div className="mt-1 text-xl font-medium tabular-nums">{value}</div>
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