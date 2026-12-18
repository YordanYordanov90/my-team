import { SelectField } from '../SelectField'
import { Input } from '../ui/input'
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
    <div className="grid gap-3 sm:grid-cols-[1fr_2fr_1fr]">
      <SelectField
        label="Participant"
        value={agentId}
        onChange={onAgentChange}
        options={[
          { value: '', label: 'All agents' },
          ...agentOptions.map(agent => ({ value: agent.id, label: agent.name })),
        ]}
      />
      <label className="flex min-w-0 flex-col gap-1 text-xs text-muted">
        Task ID
        <Input
          type="search"
          className="rounded-md border border-border bg-surface px-2 py-1.5 text-sm text-foreground"
          placeholder="Root task UUID"
          value={taskId}
          onChange={(event) => onTaskChange(event.target.value)}
        />
      </label>
      <SelectField
        label="Event type"
        value={type}
        onChange={onTypeChange}
        options={ACTIVITY_KIND_OPTIONS}
      />
    </div>
  )
}