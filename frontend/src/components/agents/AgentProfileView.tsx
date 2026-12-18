import { Link } from 'react-router-dom'

import { TaskTable } from '../tasks/TaskTable'
import { avatarForAgent, initialsForName } from '../../lib/avatars'
import type { AgentDetailResponse } from '../../types/agents'
import type { TaskListParams } from '../../types/tasks'

const ACTIVITY_LABEL = {
  leading: 'Leading a task',
  contributing: 'Contributing',
  idle: 'Idle',
} as const

interface AgentProfileViewProps {
  profile: AgentDetailResponse
  rosterNames: Record<string, string>
  listParams: TaskListParams
  onInspectTask: (taskId: string) => void
  onClose?: () => void
  fullPageHref?: string
}

export function AgentProfileView({
  profile,
  rosterNames,
  listParams,
  onInspectTask,
  onClose,
  fullPageHref,
}: AgentProfileViewProps) {
  const avatar = avatarForAgent(profile.agent_id)
  const statusBits = [
    ACTIVITY_LABEL[profile.activity],
    !profile.enabled ? 'Disabled' : null,
    !profile.configured ? 'No longer configured' : null,
  ].filter(Boolean)

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3">
          <span className="flex size-12 shrink-0 items-center justify-center overflow-hidden rounded-full bg-panel-muted text-sm font-semibold">
            {avatar ? (
              <img src={avatar} alt="" className="size-full object-cover" />
            ) : (
              initialsForName(profile.name)
            )}
          </span>
          <div className="min-w-0">
            <h2 className="text-lg font-semibold">{profile.name}</h2>
            <p className="text-xs text-muted">{statusBits.join(' · ')}</p>
          </div>
        </div>
        {onClose ? (
          <button
            type="button"
            className="rounded-md border border-border px-2 py-1 text-xs text-muted hover:text-foreground"
            onClick={onClose}
          >
            Close
          </button>
        ) : null}
      </div>

      {fullPageHref ? (
        <Link
          to={fullPageHref}
          className="text-xs text-accent underline-offset-2 hover:underline"
        >
          Open full profile
        </Link>
      ) : null}

      <section>
        <h3 className="mb-2 text-xs font-medium uppercase tracking-wide text-muted">
          Configured tools
        </h3>
        {profile.tools.length === 0 ? (
          <p className="text-sm text-muted">No tools configured.</p>
        ) : (
          <ul className="space-y-2">
            {profile.tools.map((tool) => (
              <li
                key={tool.tool_id}
                className="rounded-md border border-border bg-surface/40 px-3 py-2 text-sm"
              >
                <span className="font-medium text-foreground">{tool.tool_id}</span>
                <span className="mt-0.5 block text-xs text-muted">{tool.description}</span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section>
        <h3 className="mb-2 text-xs font-medium uppercase tracking-wide text-muted">
          Delegation targets
        </h3>
        {profile.delegation_targets.length === 0 ? (
          <p className="text-sm text-muted">This agent cannot delegate to peers.</p>
        ) : (
          <ul className="flex flex-wrap gap-2">
            {profile.delegation_targets.map((target) => (
              <li
                key={target.agent_id}
                className="rounded-full border border-border px-3 py-1 text-xs text-foreground"
              >
                {rosterNames[target.agent_id] ?? target.name}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section>
        <h3 className="mb-2 text-sm font-medium">
          Tasks led ({profile.tasks_led_total})
        </h3>
        <TaskTable
          items={profile.tasks_led}
          listParams={listParams}
          emptyMessage="No tasks led yet."
          onInspect={onInspectTask}
        />
      </section>

      <section>
        <h3 className="mb-2 text-sm font-medium">
          Contributions ({profile.contributions_total})
        </h3>
        <TaskTable
          items={profile.contributions}
          listParams={listParams}
          emptyMessage="No contributions recorded yet."
          onInspect={onInspectTask}
        />
      </section>
    </div>
  )
}