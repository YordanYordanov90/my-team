import type { ActiveTask, OverviewRun, RosterAgent } from '../types/overview'

export type AgentActivity = 'leading' | 'contributing' | 'idle'

export function agentActivity(
  agentId: string,
  active: ActiveTask | null | undefined,
): AgentActivity {
  if (!active) {
    return 'idle'
  }
  if (active.root.agent_id === agentId) {
    return 'leading'
  }
  if (active.descendants.some((run) => run.agent_id === agentId)) {
    return 'contributing'
  }
  return 'idle'
}

export function runsForAgent(agentId: string, active: ActiveTask | null): OverviewRun[] {
  if (!active) {
    return []
  }
  const runs: OverviewRun[] = [active.root]
  runs.push(...active.descendants.filter((run) => run.agent_id === agentId))
  return runs
}

export function rosterWithActivity(
  roster: RosterAgent[],
  active: ActiveTask | null | undefined,
): Array<RosterAgent & { activity: AgentActivity }> {
  return roster.map((agent) => ({
    ...agent,
    activity: agentActivity(agent.agent_id, active),
  }))
}