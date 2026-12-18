import type { OverviewRun } from '../../types/overview'

interface RunMilestoneListProps {
  title: string
  runs: OverviewRun[]
  emptyMessage: string
}

export function RunMilestoneList({ title, runs, emptyMessage }: RunMilestoneListProps) {
  if (runs.length === 0) {
    return (
      <section className="rounded-lg border border-border bg-panel p-4">
        <h2 className="mb-2 text-sm font-medium text-muted">{title}</h2>
        <p className="text-sm text-muted">{emptyMessage}</p>
      </section>
    )
  }

  return (
    <section className="rounded-lg border border-border bg-panel p-4">
      <h2 className="mb-3 text-sm font-medium text-muted">{title}</h2>
      <ol className="space-y-3">
        {runs.map((run, index) => (
          <li key={run.run_id} className="relative pl-4">
            {index < runs.length - 1 ? (
              <span
                className="absolute bottom-0 left-1.5 top-6 w-px bg-border"
                aria-hidden
              />
            ) : null}
            <span className="absolute left-0 top-2 size-2 rounded-full bg-accent" aria-hidden />
            <RunRow run={run} />
          </li>
        ))}
      </ol>
    </section>
  )
}

function RunRow({ run }: { run: OverviewRun }) {
  const statusTone = statusClass(run.status, run.delivery_state)

  return (
    <article className="rounded-md border border-border bg-surface/40 px-3 py-2">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="text-sm font-medium">{run.label}</h3>
        <span className={`text-xs font-medium ${statusTone}`}>{statusLabel(run)}</span>
      </div>
      <p className="mt-1 text-xs text-muted">
        Started {formatWhen(run.started_at)}
        {run.ended_at ? ` · ended ${formatWhen(run.ended_at)}` : ' · in progress'}
      </p>
      {run.failure_summary ? (
        <p className="mt-2 text-sm text-danger">{run.failure_summary}</p>
      ) : null}
      {run.slack_permalink ? (
        <a
          href={run.slack_permalink}
          className="mt-2 inline-block text-xs text-accent underline-offset-2 hover:underline"
          target="_blank"
          rel="noreferrer noopener"
        >
          Open in Slack
        </a>
      ) : null}
    </article>
  )
}

function statusLabel(run: OverviewRun): string {
  if (run.delivery_state === 'failed') {
    return `${run.status} · delivery failed`
  }
  return run.status
}

function statusClass(status: string, delivery: string): string {
  if (delivery === 'failed' || status === 'failed' || status === 'interrupted') {
    return 'text-danger'
  }
  if (status === 'running') {
    return 'text-accent'
  }
  if (status === 'completed') {
    return 'text-success'
  }
  return 'text-muted'
}

function formatWhen(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) {
    return iso
  }
  return date.toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}