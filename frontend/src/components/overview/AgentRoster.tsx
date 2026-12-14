import { avatarForAgent, initialsForName } from '../../lib/avatars'
import type { RosterAgent } from '../../types/overview'
import type { AgentActivity } from '../../lib/agentActivity'

interface AgentRosterProps {
  agents: Array<RosterAgent & { activity: AgentActivity; configured?: boolean }>
  selectedAgentId: string | null
  onSelect: (agentId: string) => void
  snapshotCurrent: boolean
}

const ACTIVITY_LABEL: Record<AgentActivity, string> = {
  leading: 'Leading',
  contributing: 'Contributing',
  idle: 'Idle',
}

export function AgentRoster({
  agents,
  selectedAgentId,
  onSelect,
  snapshotCurrent,
}: AgentRosterProps) {
  return (
    <section aria-label="Agents" className="rounded-lg border border-border bg-panel p-4">
      <h2 className="mb-3 text-sm font-medium text-muted">Team</h2>
      <ul className="grid gap-2 sm:grid-cols-3">
        {agents.map((agent) => {
          const selected = selectedAgentId === agent.agent_id
          const avatar = avatarForAgent(agent.agent_id)
          const idleLabel =
            agent.activity === 'idle' && snapshotCurrent ? 'Idle' : ACTIVITY_LABEL[agent.activity]

          return (
            <li key={agent.agent_id}>
              <button
                type="button"
                onClick={() => onSelect(agent.agent_id)}
                className={`flex w-full items-center gap-3 rounded-md border px-3 py-3 text-left transition-colors ${
                  selected
                    ? 'border-accent bg-panel-muted ring-1 ring-accent/50'
                    : 'border-border hover:border-accent/40 hover:bg-panel-muted/60'
                }`}
                aria-pressed={selected}
              >
                <span className="relative flex size-10 shrink-0 items-center justify-center overflow-hidden rounded-full bg-panel-muted text-xs font-semibold">
                  {avatar ? (
                    <img src={avatar} alt="" className="size-full object-cover" />
                  ) : (
                    initialsForName(agent.name)
                  )}
                  <span
                    className={`absolute bottom-0 right-0 size-2.5 rounded-full border border-panel ${
                      agent.activity === 'idle' ? 'bg-border' : 'bg-success'
                    }`}
                    aria-hidden
                  />
                </span>
                <span className="min-w-0">
                  <span className="block truncate font-medium">{agent.name}</span>
                  <span className="block text-xs text-muted">
                    {idleLabel}
                    {!agent.enabled ? ' · disabled' : ''}
                    {agent.configured === false ? ' · former' : ''}
                  </span>
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}