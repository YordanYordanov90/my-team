import { useMemo, type ReactNode } from 'react'

import { AppShell } from '../components/layout/AppShell'
import { ActiveTaskPanel } from '../components/overview/ActiveTaskPanel'
import { RecentTasks } from '../components/overview/RecentTasks'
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
    data?.active || data?.recent.length || data?.activity.length,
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
    const items = (data?.activity ?? []).filter(item => item.task_id !== data?.active?.root.run_id)
    return filterActivity(items, { agentId: selectedAgentId })
  }, [data?.activity, data?.active, selectedAgentId])

  function selectAgent(id: string) {
    setSelectedAgentId(id === selectedAgentId ? null : id)
  }

  const selectedName = agents.find(agent => agent.agent_id === selectedAgentId)?.name
  let body: ReactNode
  if (query.isLoading && !data) {
    body = (
      <div className="grid gap-6 lg:grid-cols-2">
        <PanelSkeleton />
        <PanelSkeleton />
      </div>
    )
  } else if (!data?.storage_available) {
    body = null
  } else {
    body = (
      <>
        {data.active ? (
          <ActiveTaskPanel
            active={data.active}
            rosterNames={Object.fromEntries(data.roster.map((agent) => [agent.agent_id, agent.name]))}
            activity={data.activity}
            onSelect={selectAgent}
            selectedAgentId={selectedAgentId}
          />
        ) : (
          <RecentTasks tasks={data.recent} />
        )}
        {(!data.active || activityItems.length > 0) && (
          <ActivityFeed
            key={selectedAgentId}
            title={selectedAgentId ? `Recent activity · ${selectedName ?? selectedAgentId}` : 'Recent activity'}
            items={activityItems}
            emptyMessage={
              selectedAgentId
                ? 'No recorded activity for this agent in the latest snapshot.'
                : 'No recorded activity yet.'
            }
            newestFirst
            milestonesOnlyNote={activityItems.some(item => item.milestones_only)}
          />
        )}
      </>
    )
  }

  return (
    <AppShell
      title="Overview"
      topBar={
        <RefreshIndicator state={visualState} lastSuccessfulAt={data?.snapshot_at} />
      }
    >
      <div className="overview mx-auto flex max-w-[1440px] flex-col gap-4">
        {visualState === 'unavailable' ? (
          <p className="rounded-md border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">
            Run history is unavailable. Waiting for the next refresh.
          </p>
        ) : null}

        {data?.storage_available ? <TodayStrip today={data.today} /> : null}

        <AgentRoster
          agents={agents}
          recent={data?.recent ?? []}
          selectedAgentId={selectedAgentId}
          onSelect={selectAgent}
          snapshotCurrent={snapshotCurrent}
        />

        <div className="overview-panels">{body}</div>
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