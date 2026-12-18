import { CircleAlert, CircleCheck, Workflow, Zap, type LucideIcon } from 'lucide-react'
import type { TodayTotals } from '../../types/overview'

interface TodayStripProps {
  today: TodayTotals | undefined
}

export function TodayStrip({ today }: TodayStripProps) {
  if (!today) {
    return (
      <div className="metrics">
        {Array.from({ length: 4 }).map((_, index) => (
          <div key={index} className="h-10 animate-pulse rounded bg-panel-muted" />
        ))}
      </div>
    )
  }

  const tokenLabel =
    today.total_tokens == null ? '—' : today.total_tokens.toLocaleString()

  return (
    <section className="metrics" aria-label="Today">
      <Metric icon={Workflow} label="Started" value={today.roots_started} />
      <Metric icon={CircleCheck} label="Finished" value={today.roots_finished} />
      <Metric icon={CircleAlert} label="Failed / interrupted" value={today.roots_failed_or_interrupted} />
      <Metric
        icon={Zap}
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
  icon: Icon,
  label,
  value,
  hint,
}: {
  icon: LucideIcon
  label: string
  value: string | number
  hint?: string
}) {
  return (
    <div className="metric glass">
      <div className="flex items-center gap-2 text-[13px] text-muted">
        <Icon size={16} aria-hidden className="shrink-0 text-accent" />
        {label}
      </div>
      <div className="mt-3 flex flex-wrap items-baseline justify-between gap-x-2">
        <strong className="font-mono text-[1.7rem] font-medium tracking-tight">{value}</strong>
        <span className="text-[11px] text-muted">{hint ?? 'Today'}</span>
      </div>
    </div>
  )
}
