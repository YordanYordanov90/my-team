import type { UsageDailyBucket } from '../../types/usage'

interface UsageDailyChartProps {
  buckets: UsageDailyBucket[]
}

export function UsageDailyChart({ buckets }: UsageDailyChartProps) {
  if (buckets.length <= 1) {
    return null
  }

  const maxStarted = Math.max(1, ...buckets.map((bucket) => bucket.roots_started))

  return (
    <section
      aria-label="Daily task volume"
      className="rounded-lg border border-border bg-panel p-4"
    >
      <h2 className="mb-4 font-semibold tracking-tight">Tasks started per day</h2>
      <div className="daily-chart flex items-end gap-1 overflow-x-auto pb-1">
        {buckets.map((bucket) => {
          const height = Math.round((bucket.roots_started / maxStarted) * 138)
          return (
            <div key={bucket.date} className="day flex min-w-10 flex-1 flex-col items-center gap-1">
              <span className="font-mono text-[11px] tabular-nums text-muted">{bucket.roots_started}</span>
              <span
                className="daily-bar w-full"
                style={{ height: `${Math.max(height, bucket.roots_started > 0 ? 4 : 0)}px` }}
                title={`${bucket.date}: ${bucket.roots_started} started`}
                aria-hidden
              />
              <span className="font-mono text-[11px] text-muted">{bucket.date.slice(5)}</span>
            </div>
          )
        })}
      </div>
    </section>
  )
}