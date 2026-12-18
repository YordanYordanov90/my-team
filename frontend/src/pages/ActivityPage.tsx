import { useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { ActivityFeed } from '../components/activity/ActivityFeed'
import { ActivityFilters } from '../components/activity/ActivityFilters'
import { AppShell } from '../components/layout/AppShell'
import { RefreshIndicator } from '../components/overview/RefreshIndicator'
import { useActivityQuery } from '../hooks/useActivityQuery'
import { useOverviewQuery } from '../hooks/useOverviewQuery'
import { resolveRefreshVisualState } from '../lib/refreshState'

const PAGE_SIZE = 100

export function ActivityPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [selectedActivityId, setSelectedActivityId] = useState<string | null>(
  () => searchParams.get('step'),
  )

  const requestedOffset = Number(searchParams.get('offset'))
  const offset = Number.isSafeInteger(requestedOffset) && requestedOffset > 0 ? requestedOffset : 0
  const agent = searchParams.get('agent') ?? ''
  const task = searchParams.get('task') ?? ''
  const type = searchParams.get('type') ?? ''

  const params = useMemo(
    () => ({
      limit: PAGE_SIZE,
      offset,
      agent: agent || undefined,
      task: task || undefined,
      type: type || undefined,
    }),
    [agent, task, type, offset],
  )

  const activityQuery = useActivityQuery(params)
  const overviewQuery = useOverviewQuery()
  const roster = overviewQuery.data?.roster ?? []

  const visualState = resolveRefreshVisualState({
    hasData: Boolean(activityQuery.data),
    isLoading: activityQuery.isLoading,
    isError: activityQuery.isError,
    storageAvailable: activityQuery.data?.storage_available ?? true,
    hasActivity: (activityQuery.data?.items.length ?? 0) > 0,
  })

  function updateParam(key: string, value: string) {
    const next = new URLSearchParams(searchParams)
    if (key !== 'offset') next.delete('offset')
    if (value) {
      next.set(key, value)
    } else {
      next.delete(key)
    }
    setSearchParams(next, { replace: true })
  }

  return (
    <AppShell
      title="Activity"
      topBar={
        <RefreshIndicator
          state={visualState}
          lastSuccessfulAt={activityQuery.data?.snapshot_at}
        />
      }
    >
      <div className="mx-auto flex max-w-4xl flex-col gap-6">
        <ActivityFilters
          agentId={agent}
          taskId={task}
          type={type}
          agentOptions={roster.map((entry) => ({
            id: entry.agent_id,
            name: entry.name,
          }))}
          onAgentChange={(value) => updateParam('agent', value)}
          onTaskChange={(value) => updateParam('task', value)}
          onTypeChange={(value) => updateParam('type', value)}
        />

        <ActivityFeed
          title="Team activity"
          items={activityQuery.data?.items ?? []}
          emptyMessage="No recorded activity for this filter."
          selectedActivityId={selectedActivityId}
          onSelectActivity={setSelectedActivityId}
          newestFirst
          milestonesOnlyNote
        />
        {offset > 0 || (activityQuery.data?.total ?? 0) > PAGE_SIZE ? (
          <nav aria-label="Activity pages" className="flex justify-between text-sm">
            <button
              disabled={!offset || activityQuery.isPlaceholderData}
              onClick={() => updateParam('offset', offset > PAGE_SIZE ? String(offset - PAGE_SIZE) : '')}
              className="text-accent disabled:text-muted"
            >
              Newer activity
            </button>
            <button
              disabled={offset + PAGE_SIZE >= (activityQuery.data?.total ?? 0) || activityQuery.isPlaceholderData}
              onClick={() => updateParam('offset', String(offset + PAGE_SIZE))}
              className="text-accent disabled:text-muted"
            >
              Older activity
            </button>
          </nav>
        ) : null}
      </div>
    </AppShell>
  )
}