import { AppShell } from '../components/layout/AppShell'
import { RefreshIndicator } from '../components/overview/RefreshIndicator'
import { ParticipationTable } from '../components/usage/ParticipationTable'
import { UsageDailyChart } from '../components/usage/UsageDailyChart'
import { UsageFilters } from '../components/usage/UsageFilters'
import { UsageSummary } from '../components/usage/UsageSummary'
import { useUsageParams } from '../hooks/useUsageParams'
import { useUsageQuery } from '../hooks/useUsageQuery'
import { resolveRefreshVisualState } from '../lib/refreshState'

export function UsagePage() {
  const { params, setParams } = useUsageParams()
  const query = useUsageQuery(params)
  const data = query.data

  const hasActivity = Boolean(
    data &&
      (data.volume.completed > 0 ||
        data.volume.failed > 0 ||
        data.volume.interrupted > 0 ||
        data.volume.running > 0),
  )

  const visualState = resolveRefreshVisualState({
    hasData: Boolean(data),
    isLoading: query.isLoading,
    isError: query.isError,
    storageAvailable: data?.storage_available ?? true,
    hasActivity,
  })

  return (
    <AppShell
      title="Usage"
      topBar={
        <RefreshIndicator state={visualState} lastSuccessfulAt={data?.snapshot_at} />
      }
    >
      <div className="mx-auto flex max-w-6xl flex-col gap-6">
        {!query.isLoading && !data?.storage_available ? (
          <p className="rounded-md border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">
            Run history is unavailable. Period filters stay in place until the database can be read
            again.
          </p>
        ) : null}

        <UsageFilters params={params} onChange={setParams} />

        {query.isLoading && !data ? (
          <div
            className="h-48 animate-pulse rounded-lg border border-border bg-panel"
            aria-hidden
          />
        ) : null}

        {data?.storage_available ? (
          <>
            <p className="text-xs text-muted">
              {data.date_from} – {data.date_to} · {data.timezone}
            </p>
            <UsageSummary report={data} />
            <UsageDailyChart buckets={data.daily} />
            <section>
              <h2 className="mb-3 text-sm font-medium text-muted">Agent participation</h2>
              <ParticipationTable rows={data.participation} />
            </section>
          </>
        ) : null}
      </div>
    </AppShell>
  )
}