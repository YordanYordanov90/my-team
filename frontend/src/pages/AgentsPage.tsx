import { useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'

import { AgentInspector } from '../components/agents/AgentInspector'
import { AgentRoster } from '../components/overview/AgentRoster'
import { AppShell } from '../components/layout/AppShell'
import { RefreshIndicator } from '../components/overview/RefreshIndicator'
import { useAgentsQuery } from '../hooks/useAgentsQuery'
import { useOverviewQuery } from '../hooks/useOverviewQuery'
import { rosterWithActivity } from '../lib/agentActivity'
import { resolveRefreshVisualState } from '../lib/refreshState'

export function AgentsPage() {
  const agentsQuery = useAgentsQuery()
  const overviewQuery = useOverviewQuery()
  const [searchParams, setSearchParams] = useSearchParams()
  const inspectId = searchParams.get('inspect') ?? ''

  const data = agentsQuery.data
  const active = overviewQuery.data?.active

  const agents = useMemo(() => {
    if (!data) {
      return []
    }
    return data.agents.map((agent) => ({
      agent_id: agent.agent_id,
      name: agent.name,
      enabled: agent.enabled,
      activity: agent.activity,
      configured: agent.configured,
    }))
  }, [data])

  const rosterAgents = useMemo(
    () => rosterWithActivity(agents, active),
    [active, agents],
  )

  const rosterNames = useMemo(() => {
    const map: Record<string, string> = {}
    for (const agent of data?.agents ?? []) {
      map[agent.agent_id] = agent.name
    }
    return map
  }, [data?.agents])

  const visualState = resolveRefreshVisualState({
    hasData: Boolean(data),
    isLoading: agentsQuery.isLoading,
    isError: agentsQuery.isError,
    storageAvailable: data?.storage_available ?? true,
    hasActivity: Boolean(data && data.agents.length > 0),
  })

  const snapshotCurrent =
    visualState !== 'stale' &&
    visualState !== 'unavailable' &&
    Boolean(data?.storage_available)

  return (
    <AppShell
      title="Agents"
      topBar={
        <RefreshIndicator state={visualState} lastSuccessfulAt={data?.snapshot_at} />
      }
    >
      <div className="mx-auto flex max-w-6xl flex-col gap-6">
        {!data?.storage_available ? (
          <p className="rounded-md border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">
            Run history is unavailable. Profiles show configuration only until the database can be
            read again.
          </p>
        ) : null}

        {agentsQuery.isLoading && !data ? (
          <div
            className="h-40 animate-pulse rounded-lg border border-border bg-panel"
            aria-hidden
          />
        ) : (
          <AgentRoster
            agents={rosterAgents}
            selectedAgentId={inspectId || null}
            onSelect={(agentId) => {
              const next = new URLSearchParams(searchParams)
              next.set('inspect', agentId)
              setSearchParams(next, { replace: true })
            }}
            snapshotCurrent={snapshotCurrent}
          />
        )}

        {inspectId ? (
          <>
            <button
              type="button"
              className="fixed inset-0 z-30 bg-surface/60"
              aria-label="Close agent inspector"
              onClick={() => {
                const next = new URLSearchParams(searchParams)
                next.delete('inspect')
                setSearchParams(next, { replace: true })
              }}
            />
            <AgentInspector
              agentId={inspectId}
              rosterNames={rosterNames}
              fullPageHref={`/agents/${encodeURIComponent(inspectId)}`}
              onClose={() => {
                const next = new URLSearchParams(searchParams)
                next.delete('inspect')
                setSearchParams(next, { replace: true })
              }}
            />
          </>
        ) : null}
      </div>
    </AppShell>
  )
}