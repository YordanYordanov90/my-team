import { useMemo } from 'react'

import { TaskFilters } from '../components/tasks/TaskFilters'
import { TaskInspector } from '../components/tasks/TaskInspector'
import { TaskTable } from '../components/tasks/TaskTable'
import { AppShell } from '../components/layout/AppShell'
import { RefreshIndicator } from '../components/overview/RefreshIndicator'
import { useOverviewQuery } from '../hooks/useOverviewQuery'
import { useTaskListParams } from '../hooks/useTaskListParams'
import { useTasksQuery } from '../hooks/useTasksQuery'
import { listSearchFromParams } from '../lib/taskListParams'
import { resolveRefreshVisualState } from '../lib/refreshState'

export function TasksPage() {
  const { params, setParams } = useTaskListParams()
  const overviewQuery = useOverviewQuery()
  const tasksQuery = useTasksQuery(params)
  const data = tasksQuery.data
  const roster = overviewQuery.data?.roster ?? []
  const rosterNames = useMemo(() => {
    const map: Record<string, string> = {}
    for (const agent of overviewQuery.data?.roster ?? []) {
      map[agent.agent_id] = agent.name
    }
    return map
  }, [overviewQuery.data?.roster])
  const listSearch = listSearchFromParams(params)
  const fullPageHref = (taskId: string) => `/tasks/${taskId}${listSearch}`

  const hasActivity = Boolean(data && data.total > 0)

  const visualState = resolveRefreshVisualState({
    hasData: Boolean(data),
    isLoading: tasksQuery.isLoading,
    isError: tasksQuery.isError,
    storageAvailable: data?.storage_available ?? true,
    hasActivity,
  })

  const pageMeta = useMemo(() => {
    if (!data) {
      return null
    }
    const start = data.total === 0 ? 0 : data.offset + 1
    const end = Math.min(data.offset + data.items.length, data.total)
    return { start, end, total: data.total }
  }, [data])

  const canPrev = params.offset > 0
  const canNext = data ? data.offset + data.items.length < data.total : false

  return (
    <AppShell
      title="Tasks"
      topBar={
        <RefreshIndicator
          state={visualState}
          lastSuccessfulAt={data?.snapshot_at}
        />
      }
    >
      <div className="mx-auto flex max-w-6xl flex-col gap-6">
        {!data?.storage_available ? (
          <p className="rounded-md border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">
            Run history is unavailable. Filters stay in place until the database can be read again.
          </p>
        ) : null}

        <TaskFilters roster={roster} params={params} onChange={setParams} />

        {pageMeta ? (
          <p className="text-xs text-muted">
            Showing {pageMeta.start}–{pageMeta.end} of {pageMeta.total} tasks
          </p>
        ) : null}

        {tasksQuery.isLoading && !data ? (
          <div
            className="h-48 animate-pulse rounded-lg border border-border bg-panel"
            aria-hidden
          />
        ) : (
          <TaskTable
            items={data?.items ?? []}
            listParams={params}
            onInspect={(taskId) => setParams({ inspect: taskId })}
            emptyMessage={
              data?.storage_available
                ? 'No tasks match these filters.'
                : 'History is unavailable.'
            }
          />
        )}

        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            className="rounded-md border border-border bg-panel px-3 py-2 text-sm text-foreground disabled:opacity-40"
            disabled={!canPrev}
            onClick={() =>
              setParams({
                offset: Math.max(0, params.offset - params.limit),
              })
            }
          >
            Previous
          </button>
          <button
            type="button"
            className="rounded-md border border-border bg-panel px-3 py-2 text-sm text-foreground disabled:opacity-40"
            disabled={!canNext}
            onClick={() =>
              setParams({
                offset: params.offset + params.limit,
              })
            }
          >
            Next
          </button>
        </div>
        {params.inspect ? (
          <>
            <button
              type="button"
              className="fixed inset-0 z-30 bg-surface/60"
              aria-label="Close task inspector"
              onClick={() => setParams({ inspect: '' })}
            />
            <TaskInspector
              taskId={params.inspect}
              rosterNames={rosterNames}
              fullPageHref={fullPageHref(params.inspect)}
              onClose={() => setParams({ inspect: '' })}
            />
          </>
        ) : null}
      </div>
    </AppShell>
  )
}