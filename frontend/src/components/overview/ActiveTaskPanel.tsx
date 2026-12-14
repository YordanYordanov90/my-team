import { Link } from 'react-router-dom'

import type { ActivityItem } from '../../types/activity'
import type { ActiveTask, OverviewRun } from '../../types/overview'
import { filterActivity } from '../../lib/activitySequence'

import { ActivityFeed } from '../activity/ActivityFeed'

interface ActiveTaskPanelProps {
  active: ActiveTask | null | undefined
  activity: ActivityItem[]
  selectedAgentId: string | null
}

export function ActiveTaskPanel({
  active,
  activity,
  selectedAgentId,
}: ActiveTaskPanelProps) {
  if (!active) {
    return (
      <ActivityFeed
        title="Active task"
        items={[]}
        emptyMessage="No task is running. Team activity appears when work is in progress."
        showTaskLinks={false}
      />
    )
  }

  const taskActivity = filterActivity(activity, {
    taskId: active.root.run_id,
    agentId: selectedAgentId,
  })

  const title =
    selectedAgentId == null
      ? 'Active task activity'
      : 'Active task · selected agent'

  return (
    <div className="space-y-4">
      <Link
        to={`/tasks/${active.root.run_id}`}
        className="inline-flex text-xs text-accent underline-offset-2 hover:underline"
      >
        Open task detail
      </Link>
      <ActivityFeed
        title={title}
        items={taskActivity}
        emptyMessage="Selected agent has no recorded steps on this task yet."
        showTaskLinks={false}
        milestonesOnlyNote={taskActivity.some((item) => item.milestones_only)}
      />
      <HandoffSummary root={active.root} descendants={active.descendants} />
    </div>
  )
}

function HandoffSummary({
  root,
  descendants,
}: {
  root: OverviewRun
  descendants: OverviewRun[]
}) {
  const chain = [root, ...descendants]
  if (chain.length <= 1) {
    return null
  }

  return (
    <section
      className="rounded-lg border border-dashed border-border bg-panel/60 p-4"
      aria-label="Handoffs"
    >
      <h2 className="mb-2 text-xs font-medium uppercase tracking-wide text-muted">Handoffs</h2>
      <ol className="flex flex-col gap-2 md:flex-row md:flex-wrap md:items-center">
        {chain.map((run, index) => (
          <li key={run.run_id} className="flex items-center gap-2 text-sm">
            <span className="rounded-md border border-border px-2 py-1">{run.agent_id}</span>
            {index < chain.length - 1 ? (
              <span className="text-muted" aria-hidden>
                →
              </span>
            ) : null}
          </li>
        ))}
      </ol>
    </section>
  )
}