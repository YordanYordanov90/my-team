import { ArrowUpRight, CircleCheck, CircleAlert } from 'lucide-react'
import { Link } from 'react-router-dom'

import { AgentAvatar } from '../../lib/agentDisplay'
import type { OverviewRun } from '../../types/overview'

export function RecentTasks({ tasks }: { tasks: OverviewRun[] }) {
  return (
    <section className="rounded-lg border border-border bg-panel p-5">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-base font-semibold tracking-tight">Recent tasks</h2>
        <Link to="/tasks" className="text-xs text-accent">
          All tasks <ArrowUpRight aria-hidden className="inline size-4" />
        </Link>
      </div>
      {tasks.length === 0 ? <p className="text-sm text-muted">No recorded tasks yet.</p> : null}
      <ul className="divide-y divide-border">
        {tasks.map((task) => {
          const deliveryFailed = task.delivery_state === 'failed'
          const issue = deliveryFailed || task.status === 'failed' || task.status === 'interrupted'
          return (
            <li key={task.run_id}>
              <Link
                to={`/tasks/${task.run_id}`}
                className="group flex items-center gap-3 rounded-xl py-3 text-sm transition-colors hover:bg-white/5 sm:px-2"
              >
                <AgentAvatar agentId={task.agent_id} name={task.agent_id} />
                <div className="min-w-0 flex-1">
                  <span className="font-medium group-hover:text-accent">{task.label}</span>
                  <time dateTime={task.started_at} className="mt-1 block text-xs text-muted">
                    {new Date(task.started_at).toLocaleString([], {
                      month: 'short', day: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit',
                    })}
                  </time>
                  {task.failure_summary && <p className="text-xs text-danger">{task.failure_summary}</p>}
                </div>
                <span className={`flex max-w-[42%] items-center gap-1.5 text-xs capitalize ${issue ? 'text-danger' : 'text-muted'}`}>
                  {issue && <CircleAlert aria-hidden className="size-4 shrink-0" />}
                  {!issue && task.status === 'completed' && (
                    <CircleCheck aria-hidden className="size-4 shrink-0 text-success" />
                  )}
                  {task.status}{deliveryFailed ? ' · delivery failed' : ''}
                </span>
              </Link>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
