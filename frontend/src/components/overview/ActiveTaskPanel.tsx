import { Activity, ArrowUpRight } from 'lucide-react'
import { Link } from 'react-router-dom'

import { filterActivity, sortActivityItems } from '../../lib/activitySequence'
import { agentName } from '../../lib/agentDisplay'
import type { ActivityItem } from '../../types/activity'
import type { ActiveTask } from '../../types/overview'
import { ActivityFeed } from '../activity/ActivityFeed'
import { HandoffTree } from '../tasks/HandoffTree'

interface ActiveTaskPanelProps {
  active: ActiveTask
  rosterNames: Record<string, string>
  activity: ActivityItem[]
  selectedAgentId: string | null
  onSelect: (agentId: string) => void
}

export function ActiveTaskPanel({
  active,
  rosterNames,
  activity,
  selectedAgentId,
  onSelect,
}: ActiveTaskPanelProps) {
  const events = filterActivity(activity, { taskId: active.root.run_id })
  const latest = sortActivityItems(events).at(-1)
  const steps = filterActivity(events, { agentId: selectedAgentId })

  return (
    <>
      <section className="flow-panel flex flex-col gap-5 rounded-lg border bg-panel p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="mb-1 text-xs tracking-widest text-muted uppercase">Active task</h2>
            <Link
              to={`/tasks/${active.root.run_id}`}
              className="inline-flex max-w-full items-center gap-1 text-[15px] font-semibold tracking-tight hover:text-accent sm:text-lg"
            >
              <span>{active.root.label}</span>
              <ArrowUpRight className="size-4 shrink-0" aria-hidden />
            </Link>
          </div>
          <span className="rounded-full bg-accent/10 px-3 py-1 text-xs text-accent capitalize">
            {active.root.status}
          </span>
        </div>
        <HandoffTree
          runs={[active.root, ...active.descendants]}
          rosterNames={rosterNames}
          selection={{ agentId: selectedAgentId, onSelect }}
        />
        {latest && (
          <p className="flex items-center gap-2 text-xs text-muted">
            <Activity className="size-4 shrink-0 text-accent" aria-hidden />
            {agentName(rosterNames, latest.agent_id)} · {latest.title}
          </p>
        )}
      </section>
      <ActivityFeed
        key={selectedAgentId}
        title={selectedAgentId ? `${agentName(rosterNames, selectedAgentId)} · Task steps` : 'Active task activity'}
        items={steps}
        emptyMessage={selectedAgentId ? 'No recorded steps for this agent on this task.' : 'No recorded steps yet.'}
        showTaskLinks={false}
        newestFirst
        milestonesOnlyNote={steps.some(item => item.milestones_only)}
      />
    </>
  )
}
