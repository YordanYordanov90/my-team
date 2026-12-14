import { Link } from 'react-router-dom'

import type { ActiveTask, OverviewRun } from '../../types/overview'

import { RunMilestoneList } from './RunMilestoneList'

interface ActiveTaskPanelProps {
  active: ActiveTask | null | undefined
  selectedAgentId: string | null
}

export function ActiveTaskPanel({ active, selectedAgentId }: ActiveTaskPanelProps) {
  if (!active) {
    return (
      <RunMilestoneList
        title="Active task"
        runs={[]}
        emptyMessage="No task is running. Recent work appears below when idle."
      />
    )
  }

  const ordered: OverviewRun[] = [active.root, ...active.descendants]

  const filtered =
    selectedAgentId == null
      ? ordered
      : ordered.filter((run) => run.agent_id === selectedAgentId)

  const title =
    selectedAgentId == null
      ? 'Active task'
      : 'Active task · selected agent'

  return (
    <div className="space-y-4">
      <Link
        to={`/tasks/${active.root.run_id}`}
        className="inline-flex text-xs text-accent underline-offset-2 hover:underline"
      >
        Open task detail
      </Link>
      <RunMilestoneList
        title={title}
        runs={filtered.length > 0 ? filtered : ordered}
        emptyMessage="Selected agent is idle on this task."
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