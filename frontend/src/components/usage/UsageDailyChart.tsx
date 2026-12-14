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
      <h2 className="mb-3 text-sm font-medium text-muted">Tasks started per day</h2>
      <div className="flex items-end gap-2 overflow-x-auto pb-1">
        {buckets.map((bucket) => {
          const height = Math.round((bucket.roots_started / maxStarted) * 72)
          return (
            <div key={bucket.date} className="flex min-w-10 flex-col items-center gap-1">
              <span className="text-[10px] tabular-nums text-muted">{bucket.roots_started}</span>
              <span
                className="w-8 rounded-sm bg-accent/80"
                style={{ height: `${Math.max(height, bucket.roots_started > 0 ? 4 : 0)}px` }}
                title={`${bucket.date}: ${bucket.roots_started} started`}
                aria-hidden
              />
              <span className="text-[10px] text-muted">{bucket.date.slice(5)}</span>
            </div>
          )
        })}
      </div>
    </section>
  )
}