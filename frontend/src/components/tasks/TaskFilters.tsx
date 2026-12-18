import { SelectField } from '../SelectField'
import { Input } from '../ui/input'
import type { RosterAgent } from '../../types/overview'
import type { TaskListParams } from '../../types/tasks'

interface TaskFiltersProps {
  roster: RosterAgent[]
  params: TaskListParams
  onChange: (patch: Partial<TaskListParams>) => void
}

export function TaskFilters({ roster, params, onChange }: TaskFiltersProps) {
  return (
    <div className="flex flex-col gap-3 rounded-lg border border-border bg-panel p-4">
      <label className="flex flex-col gap-1 text-xs text-muted">
        <span>Search</span>
        <Input
          type="search"
          value={params.q}
          onChange={(event) => onChange({ q: event.target.value })}
          placeholder="Label, agent, or run ID"
          className="rounded-md border border-border bg-surface px-3 py-2 text-sm text-foreground"
        />
      </label>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <SelectField
          label="Lead"
          value={params.lead}
          onChange={(value) => onChange({ lead: value })}
          options={roster.map((agent) => ({
            value: agent.agent_id,
            label: agent.name,
          }))}
        />
        <SelectField
          label="Contributor"
          value={params.contributor}
          onChange={(value) => onChange({ contributor: value })}
          options={roster.map((agent) => ({
            value: agent.agent_id,
            label: agent.name,
          }))}
        />
        <SelectField
          label="Source"
          value={params.source}
          onChange={(value) =>
            onChange({ source: value as TaskListParams['source'] })
          }
          options={[
            { value: 'dm', label: 'DM' },
            { value: 'channel', label: 'Channel' },
          ]}
        />
        <SelectField
          label="Status"
          value={params.status}
          onChange={(value) =>
            onChange({ status: value as TaskListParams['status'] })
          }
          options={[
            { value: 'running', label: 'Running' },
            { value: 'completed', label: 'Completed' },
            { value: 'failed', label: 'Failed' },
            { value: 'interrupted', label: 'Interrupted' },
          ]}
        />
        <label className="flex flex-col gap-1 text-xs text-muted">
          <span>From</span>
          <Input
            type="date"
            value={params.from}
            onChange={(event) => onChange({ from: event.target.value })}
            className="rounded-md border border-border bg-surface px-3 py-2 text-sm text-foreground"
          />
        </label>
        <label className="flex flex-col gap-1 text-xs text-muted">
          <span>To</span>
          <Input
            type="date"
            value={params.to}
            onChange={(event) => onChange({ to: event.target.value })}
            className="rounded-md border border-border bg-surface px-3 py-2 text-sm text-foreground"
          />
        </label>
      </div>
    </div>
  )
}
