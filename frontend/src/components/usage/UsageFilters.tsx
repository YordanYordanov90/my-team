import type { UsageReportParams } from '../../types/usage'

interface UsageFiltersProps {
  params: UsageReportParams
  onChange: (patch: Partial<UsageReportParams>) => void
}

export function UsageFilters({ params, onChange }: UsageFiltersProps) {
  return (
    <div className="flex flex-wrap items-end gap-4 rounded-lg border border-border bg-panel p-4">
      <label className="flex flex-col gap-1 text-xs text-muted">
        From
        <input
          type="date"
          className="rounded-md border border-border bg-surface px-2 py-1.5 text-sm text-foreground"
          value={params.from}
          onChange={(event) => onChange({ from: event.target.value })}
        />
      </label>
      <label className="flex flex-col gap-1 text-xs text-muted">
        To
        <input
          type="date"
          className="rounded-md border border-border bg-surface px-2 py-1.5 text-sm text-foreground"
          value={params.to}
          onChange={(event) => onChange({ to: event.target.value })}
        />
      </label>
    </div>
  )
}