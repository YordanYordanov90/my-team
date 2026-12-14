import { ACTIVITY_KIND_OPTIONS } from '../../types/activity'

interface ActivityFiltersProps {
  agentId: string
  taskId: string
  type: string
  agentOptions: Array<{ id: string; name: string }>
  onAgentChange: (value: string) => void
  onTaskChange: (value: string) => void
  onTypeChange: (value: string) => void
}

export function ActivityFilters({
  agentId,
  taskId,
  type,
  agentOptions,
  onAgentChange,
  onTaskChange,
  onTypeChange,
}: ActivityFiltersProps) {
  return (
    <div className="flex flex-wrap gap-3">
      <label className="flex flex-col gap-1 text-xs text-muted">
        Participant
        <select
          className="rounded-md border border-border bg-surface px-2 py-1.5 text-sm text-foreground"
          value={agentId}
          onChange={(event) => onAgentChange(event.target.value)}
        >
          <option value="">All agents</option>
          {agentOptions.map((agent) => (
            <option key={agent.id} value={agent.id}>
              {agent.name}
            </option>
          ))}
        </select>
      </label>
      <label className="flex min-w-[12rem] flex-1 flex-col gap-1 text-xs text-muted">
        Task ID
        <input
          type="search"
          className="rounded-md border border-border bg-surface px-2 py-1.5 text-sm text-foreground"
          placeholder="Root task UUID"
          value={taskId}
          onChange={(event) => onTaskChange(event.target.value)}
        />
      </label>
      <label className="flex flex-col gap-1 text-xs text-muted">
        Event type
        <select
          className="rounded-md border border-border bg-surface px-2 py-1.5 text-sm text-foreground"
          value={type}
          onChange={(event) => onTypeChange(event.target.value)}
        >
          {ACTIVITY_KIND_OPTIONS.map((option) => (
            <option key={option.value || 'all'} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </label>
    </div>
  )
}