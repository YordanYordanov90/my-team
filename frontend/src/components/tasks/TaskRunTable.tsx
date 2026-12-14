import type { TaskRunDetail } from '../../types/taskDetail'
import { agentName } from '../../lib/agentDisplay'

interface TaskRunTableProps {
  runs: TaskRunDetail[]
  rosterNames: Record<string, string>
}

export function TaskRunTable({ runs, rosterNames }: TaskRunTableProps) {
  return (
    <section aria-label="Runs">
      <h3 className="mb-3 text-xs font-medium uppercase tracking-wide text-muted">Steps</h3>
      <div className="overflow-hidden rounded-lg border border-border bg-panel">
        <table className="w-full min-w-[32rem] border-collapse text-left text-sm">
          <thead className="border-b border-border bg-surface/50 text-xs uppercase tracking-wide text-muted">
            <tr>
              <th scope="col" className="px-3 py-2 font-medium">
                Agent
              </th>
              <th scope="col" className="px-3 py-2 font-medium">
                Status
              </th>
              <th scope="col" className="px-3 py-2 font-medium">
                Delivery
              </th>
              <th scope="col" className="px-3 py-2 font-medium">
                Duration
              </th>
            </tr>
          </thead>
          <tbody>
            {runs.map((run) => (
              <tr key={run.run_id} className="border-b border-border/80 last:border-b-0">
                <td className="px-3 py-2">{agentName(rosterNames, run.agent_id)}</td>
                <td className="px-3 py-2 text-xs">
                  <span className={statusClass(run)}>{run.status}</span>
                  {run.failure_summary ? (
                    <p className="mt-1 text-danger">{run.failure_summary}</p>
                  ) : null}
                </td>
                <td className="px-3 py-2 text-xs text-muted">{run.delivery_state}</td>
                <td className="px-3 py-2 text-xs text-muted">
                  {run.duration_seconds != null ? `${run.duration_seconds}s` : '—'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

function statusClass(run: TaskRunDetail): string {
  if (run.status === 'failed' || run.status === 'interrupted') {
    return 'text-danger'
  }
  if (run.status === 'running') {
    return 'text-accent'
  }
  if (run.status === 'completed') {
    return 'text-success'
  }
  return 'text-muted'
}