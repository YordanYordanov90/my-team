import { Link, useParams, useSearchParams } from 'react-router-dom'

import { AppShell } from '../components/layout/AppShell'
import { parseTaskListParams, taskListParamsToSearchParams } from '../lib/taskListParams'
import { useTasksQuery } from '../hooks/useTasksQuery'

export function TaskDetailPage() {
  const { taskId = '' } = useParams()
  const [searchParams] = useSearchParams()
  const listParams = parseTaskListParams(searchParams)
  const tasksQuery = useTasksQuery(listParams)
  const task =
    tasksQuery.data?.items.find((item) => item.run_id === taskId) ?? null

  const backSearch = taskListParamsToSearchParams(listParams).toString()
  const backTo = backSearch ? `/tasks?${backSearch}` : '/tasks'

  return (
    <AppShell title="Task" topBar={null}>
      <div className="mx-auto max-w-3xl space-y-4">
        <Link
          to={backTo}
          className="inline-flex text-sm text-accent underline-offset-2 hover:underline"
        >
          Back to task list
        </Link>

        {!tasksQuery.data && tasksQuery.isLoading ? (
          <div
            className="h-32 animate-pulse rounded-lg border border-border bg-panel"
            aria-hidden
          />
        ) : null}

        {task ? (
          <section className="rounded-lg border border-border bg-panel p-4">
            <h2 className="text-lg font-semibold">{task.label}</h2>
            <p className="mt-2 text-sm text-muted">Run ID {task.run_id}</p>
            <p className="mt-1 text-sm text-muted">
              Status {task.status}
              {task.delivery_state === 'failed' ? ' · delivery failed' : ''}
            </p>
            {task.participant_agent_ids.length > 0 ? (
              <p className="mt-1 text-sm text-muted">
                Participants {task.participant_agent_ids.join(', ')}
              </p>
            ) : null}
            <p className="mt-4 text-sm text-muted">
              Full handoff and delivery detail arrives in the next dashboard step. List filters
              and pagination are preserved when you return.
            </p>
          </section>
        ) : null}

        {!tasksQuery.isLoading && tasksQuery.data && !task ? (
          <p className="rounded-lg border border-border bg-panel px-4 py-6 text-sm text-muted">
            This task is not on the current list page. Use the list filters or pagination, or
            return to browse all tasks.
          </p>
        ) : null}
      </div>
    </AppShell>
  )
}