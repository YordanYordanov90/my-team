import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '../ui/table'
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
        <Table className="w-full min-w-[32rem] border-collapse text-left text-sm">
          <TableHeader className="border-b border-border bg-surface/50 text-xs uppercase tracking-wide text-muted">
            <TableRow>
              <TableHead scope="col" className="px-3 py-2 font-medium">
                Agent
              </TableHead>
              <TableHead scope="col" className="px-3 py-2 font-medium">
                Status
              </TableHead>
              <TableHead scope="col" className="px-3 py-2 font-medium">
                Delivery
              </TableHead>
              <TableHead scope="col" className="px-3 py-2 font-medium">
                Duration
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {runs.map((run) => (
              <TableRow key={run.run_id} className="border-b border-border/80 last:border-b-0">
                <TableCell className="px-3 py-2">{agentName(rosterNames, run.agent_id)}</TableCell>
                <TableCell className="px-3 py-2 text-xs">
                  <span className={statusClass(run)}>{run.status}</span>
                  {run.failure_summary ? (
                    <p className="mt-1 text-danger">{run.failure_summary}</p>
                  ) : null}
                </TableCell>
                <TableCell className="px-3 py-2 text-xs text-muted">{run.delivery_state}</TableCell>
                <TableCell className="px-3 py-2 text-xs text-muted">
                  {run.duration_seconds != null ? `${run.duration_seconds}s` : '—'}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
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