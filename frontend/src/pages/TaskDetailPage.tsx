import { Link, useParams, useSearchParams } from 'react-router-dom'
import { useMemo } from 'react'

import { AppShell } from '../components/layout/AppShell'
import { RefreshIndicator } from '../components/overview/RefreshIndicator'
import { TaskDetailView } from '../components/tasks/TaskDetailView'
import { useOverviewQuery } from '../hooks/useOverviewQuery'
import { useTaskDetailQuery } from '../hooks/useTaskDetailQuery'
import { parseTaskListParams, taskListParamsToSearchParams } from '../lib/taskListParams'
import { resolveRefreshVisualState } from '../lib/refreshState'

export function TaskDetailPage() {
  const { taskId = '' } = useParams()
  const [searchParams, setSearchParams] = useSearchParams()
  const selectedStep = searchParams.get('step')
  const listParams = parseTaskListParams(searchParams)
  const detailQuery = useTaskDetailQuery(taskId)
  const overviewQuery = useOverviewQuery()
  const rosterNames = useMemo(() => {
    const map: Record<string, string> = {}
    for (const agent of overviewQuery.data?.roster ?? []) {
      map[agent.agent_id] = agent.name
    }
    return map
  }, [overviewQuery.data?.roster])

  const backSearch = taskListParamsToSearchParams(listParams).toString()
  const backTo = backSearch ? `/tasks?${backSearch}` : '/tasks'

  const visualState = resolveRefreshVisualState({
    hasData: Boolean(detailQuery.data),
    isLoading: detailQuery.isLoading,
    isError: detailQuery.isError,
    storageAvailable: true,
    hasActivity: Boolean(detailQuery.data),
  })

  const notFound =
    !detailQuery.isLoading &&
    detailQuery.isError &&
    detailQuery.error instanceof Error &&
    detailQuery.error.message === 'not_found'

  return (
    <AppShell
      title="Task"
      topBar={
        <RefreshIndicator
          state={visualState}
          lastSuccessfulAt={detailQuery.data?.snapshot_at}
        />
      }
    >
      <div className="mx-auto max-w-4xl space-y-4">
        <Link
          to={backTo}
          className="inline-flex text-sm text-accent underline-offset-2 hover:underline"
        >
          Back to task list
        </Link>

        {detailQuery.isLoading && !detailQuery.data ? (
          <div
            className="h-48 animate-pulse rounded-lg border border-border bg-panel"
            aria-hidden
          />
        ) : null}

        {detailQuery.data ? (
          <section className="rounded-lg border border-border bg-panel p-4 md:p-6">
            <TaskDetailView
              detail={detailQuery.data}
              rosterNames={rosterNames}
              selectedActivityId={selectedStep}
              onSelectActivity={(activityId) => {
                const next = new URLSearchParams(searchParams)
                next.set('step', activityId)
                setSearchParams(next, { replace: true })
              }}
            />
          </section>
        ) : null}

        {notFound ? (
          <p className="rounded-lg border border-border bg-panel px-4 py-6 text-sm text-muted">
            This task was not found in the configured workspace.
          </p>
        ) : null}
      </div>
    </AppShell>
  )
}