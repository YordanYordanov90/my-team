import { Link } from 'react-router-dom'

import type { AgentParticipation } from '../../types/usage'

interface ParticipationTableProps {
  rows: AgentParticipation[]
}

export function ParticipationTable({ rows }: ParticipationTableProps) {
  if (rows.length === 0) {
    return (
      <p className="rounded-lg border border-border bg-panel px-4 py-8 text-center text-sm text-muted">
        No agent participation in this period.
      </p>
    )
  }

  return (
    <div className="overflow-hidden rounded-lg border border-border bg-panel">
      <table className="w-full min-w-[28rem] border-collapse text-left text-sm">
        <thead className="border-b border-border bg-surface/50 text-xs uppercase tracking-wide text-muted">
          <tr>
            <th scope="col" className="px-4 py-3 font-medium">
              Agent
            </th>
            <th scope="col" className="px-4 py-3 font-medium">
              Tasks led
            </th>
            <th scope="col" className="px-4 py-3 font-medium">
              Contributions
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.agent_id} className="border-b border-border/80 last:border-b-0">
              <td className="px-4 py-3">
                <Link
                  to={`/agents/${encodeURIComponent(row.agent_id)}`}
                  className="font-medium text-accent underline-offset-2 hover:underline"
                >
                  {row.name}
                </Link>
              </td>
              <td className="px-4 py-3 tabular-nums">{row.tasks_led}</td>
              <td className="px-4 py-3 tabular-nums">{row.contributions}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}