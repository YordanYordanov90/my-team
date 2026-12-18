import { Progress } from '../ui/progress'
import { avatarForAgent, initialsForName } from '../../lib/avatars'
import type { OverviewRun, RosterAgent } from '../../types/overview'
import type { AgentActivity } from '../../lib/agentActivity'

interface AgentRosterProps {
  recent?: OverviewRun[]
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
  recent = [],
  selectedAgentId,
  onSelect,
  snapshotCurrent,
}: AgentRosterProps) {
  return (
    <section aria-label="Agents" className="agent-roster">
      <h2 className="sr-only">Team</h2>
      <ul className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,11rem),1fr))] gap-2">
        {agents.map((agent) => {
          const led = recent.filter(task => task.agent_id === agent.agent_id).length
          const selected = selectedAgentId === agent.agent_id
          const avatar = avatarForAgent(agent.agent_id)
          const label = snapshotCurrent ? ACTIVITY_LABEL[agent.activity] : 'Status unknown'

          return (
            <li key={agent.agent_id}>
              <button
                type="button"
                onClick={() => onSelect(agent.agent_id)}
                className="glass flex w-full items-center gap-3 p-4 text-left"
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
                      !snapshotCurrent || agent.activity === 'idle' ? 'bg-border' : 'bg-success'
                    }`}
                    aria-hidden
                  />
                </span>
                <span className="min-w-0">
                  <span className="block truncate font-medium">{agent.name}</span>
                  <span className="block text-xs text-muted">
                    {label}
                    {!agent.enabled ? ' · disabled' : ''}
                    {agent.configured === false ? ' · former' : ''}
                  </span>
                </span>
                {recent.length > 0 && (
                  <span className="agent-share ml-auto text-right text-[11px] text-muted">
                    Led {led} of {recent.length} recent {recent.length === 1 ? 'task' : 'tasks'}
                    <Progress className="mt-2 h-1 bg-white/10" value={100 * led / recent.length} aria-label={`Share of recent tasks led by ${agent.name}`} />
                  </span>
                )}
              </button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}