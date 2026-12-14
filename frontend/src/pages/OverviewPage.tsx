import { useMemo, type ReactNode } from 'react'

import { AppShell } from '../components/layout/AppShell'
import { ActiveTaskPanel } from '../components/overview/ActiveTaskPanel'
import { AgentRoster } from '../components/overview/AgentRoster'
import { RefreshIndicator } from '../components/overview/RefreshIndicator'
import { ActivityFeed } from '../components/activity/ActivityFeed'
import { filterActivity } from '../lib/activitySequence'
import { TodayStrip } from '../components/overview/TodayStrip'
import { useOverviewQuery } from '../hooks/useOverviewQuery'
import { usePersistedSelection } from '../hooks/usePersistedSelection'
import { rosterWithActivity } from '../lib/agentActivity'
import { resolveRefreshVisualState } from '../lib/refreshState'

export function OverviewPage() {
  const query = useOverviewQuery()
  const { selectedAgentId, setSelectedAgentId } = usePersistedSelection()
  const data = query.data

  const agents = useMemo(
    () => rosterWithActivity(data?.roster ?? [], data?.active),
    [data?.active, data?.roster],
  )

  const hasActivity = Boolean(
    data?.active || (data?.activity && data.activity.length > 0),
  )

  const visualState = resolveRefreshVisualState({
    hasData: Boolean(data),
    isLoading: query.isLoading,
    isError: query.isError,
    storageAvailable: data?.storage_available ?? true,
    hasActivity,
  })

  const snapshotCurrent =
    visualState !== 'stale' &&
    visualState !== 'unavailable' &&
    Boolean(data?.storage_available)

  const activityItems = useMemo(() => {
    const items = data?.activity ?? []
    return filterActivity(items, { agentId: selectedAgentId })
  }, [data?.activity, selectedAgentId])

  let body: ReactNode
  if (query.isLoading && !data) {
    body = (
      <div className="grid gap-6 lg:grid-cols-2">
        <PanelSkeleton />
        <PanelSkeleton />
      </div>
    )
  } else {
    body = (
      <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <ActiveTaskPanel
          active={data?.active}
          activity={data?.activity ?? []}
          selectedAgentId={selectedAgentId}
        />
        <ActivityFeed
          title={selectedAgentId ? 'Recent activity · selected agent' : 'Recent activity'}
          items={activityItems}
          emptyMessage={
            selectedAgentId
              ? 'No recorded activity for this agent in the latest snapshot.'
              : 'No recorded activity yet.'
          }
          newestFirst
          milestonesOnlyNote
        />
      </div>
    )
  }

  return (
    <AppShell
      title="Overview"
      topBar={
        <RefreshIndicator state={visualState} lastSuccessfulAt={data?.snapshot_at} />
      }
    >
      <div className="mx-auto flex max-w-6xl flex-col gap-6">
        {!data?.storage_available ? (
          <p className="rounded-md border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">
            Run history is unavailable. Showing roster only until the database can be read again.
          </p>
        ) : null}

        <TodayStrip today={data?.today} />

        <AgentRoster
          agents={agents}
          selectedAgentId={selectedAgentId}
          onSelect={setSelectedAgentId}
          snapshotCurrent={snapshotCurrent}
        />

        {body}
      </div>
    </AppShell>
  )
}

function PanelSkeleton() {
  return (
    <div
      className="h-48 animate-pulse rounded-lg border border-border bg-panel"
      aria-hidden
    />
  )
}