import { useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { AgentProfileView } from '../components/agents/AgentProfileView'
import { AppShell } from '../components/layout/AppShell'
import { RefreshIndicator } from '../components/overview/RefreshIndicator'
import { useAgentDetailQuery } from '../hooks/useAgentDetailQuery'
import { useAgentsQuery } from '../hooks/useAgentsQuery'
import { resolveRefreshVisualState } from '../lib/refreshState'
import { DEFAULT_TASK_LIST_PARAMS } from '../types/tasks'

const PAGE_SIZE = 20

export function AgentDetailPage() {
  const { agentId = '' } = useParams()
  const navigate = useNavigate()
  const agentsQuery = useAgentsQuery()
  const [ledOffset, setLedOffset] = useState(0)
  const [contributionOffset, setContributionOffset] = useState(0)

  const detailQuery = useAgentDetailQuery(agentId, {
    led_limit: PAGE_SIZE,
    led_offset: ledOffset,
    contribution_limit: PAGE_SIZE,
    contribution_offset: contributionOffset,
  })

  const rosterNames = useMemo(() => {
    const map: Record<string, string> = {}
    for (const agent of agentsQuery.data?.agents ?? []) {
      map[agent.agent_id] = agent.name
    }
    return map
  }, [agentsQuery.data?.agents])

  const data = detailQuery.data
  const visualState = resolveRefreshVisualState({
    hasData: Boolean(data),
    isLoading: detailQuery.isLoading,
    isError: detailQuery.isError,
    storageAvailable: data ? true : agentsQuery.data?.storage_available ?? true,
    hasActivity: Boolean(data),
  })

  const ledCanPrev = ledOffset > 0
  const ledCanNext = data
    ? ledOffset + data.tasks_led.length < data.tasks_led_total
    : false
  const contribCanPrev = contributionOffset > 0
  const contribCanNext = data
    ? contributionOffset + data.contributions.length < data.contributions_total
    : false

  return (
    <AppShell
      title={data?.name ?? 'Agent profile'}
      topBar={
        <RefreshIndicator state={visualState} lastSuccessfulAt={data?.snapshot_at} />
      }
    >
      <div className="mx-auto flex max-w-3xl flex-col gap-6">
        <Link to="/agents" className="text-xs text-muted hover:text-foreground">
          ← All agents
        </Link>

        {detailQuery.isLoading && !data ? (
          <div
            className="h-48 animate-pulse rounded-lg border border-border bg-panel"
            aria-hidden
          />
        ) : null}
        {detailQuery.isError ? (
          <p className="text-sm text-danger">Could not load this agent profile.</p>
        ) : null}
        {data ? (
          <>
            <AgentProfileView
              profile={data}
              rosterNames={rosterNames}
              listParams={{ ...DEFAULT_TASK_LIST_PARAMS, limit: PAGE_SIZE }}
              onInspectTask={(taskId) => navigate(`/tasks/${taskId}`)}
            />
            <div className="flex flex-wrap gap-4">
              <PaginationControls
                label="Tasks led"
                canPrev={ledCanPrev}
                canNext={ledCanNext}
                onPrev={() => setLedOffset(Math.max(0, ledOffset - PAGE_SIZE))}
                onNext={() => setLedOffset(ledOffset + PAGE_SIZE)}
              />
              <PaginationControls
                label="Contributions"
                canPrev={contribCanPrev}
                canNext={contribCanNext}
                onPrev={() =>
                  setContributionOffset(Math.max(0, contributionOffset - PAGE_SIZE))
                }
                onNext={() => setContributionOffset(contributionOffset + PAGE_SIZE)}
              />
            </div>
          </>
        ) : null}
      </div>
    </AppShell>
  )
}

function PaginationControls({
  label,
  canPrev,
  canNext,
  onPrev,
  onNext,
}: {
  label: string
  canPrev: boolean
  canNext: boolean
  onPrev: () => void
  onNext: () => void
}) {
  return (
    <div className="flex items-center gap-2 text-xs text-muted">
      <span>{label}</span>
      <PaginationButtons canPrev={canPrev} canNext={canNext} onPrev={onPrev} onNext={onNext} />
    </div>
  )
}

function PaginationButtons({
  canPrev,
  canNext,
  onPrev,
  onNext,
}: {
  canPrev: boolean
  canNext: boolean
  onPrev: () => void
  onNext: () => void
}) {
  return (
    <div className="flex gap-2">
      <button
        type="button"
        className="rounded-md border border-border bg-panel px-2 py-1 disabled:opacity-40"
        disabled={!canPrev}
        onClick={onPrev}
      >
        Previous
      </button>
      <button
        type="button"
        className="rounded-md border border-border bg-panel px-2 py-1 disabled:opacity-40"
        disabled={!canNext}
        onClick={onNext}
      >
        Next
      </button>
    </div>
  )
}