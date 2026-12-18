import { buildHandoffTree, type HandoffNode, type HandoffRun } from '../../lib/handoffTree'
import { AgentAvatar, agentName } from '../../lib/agentDisplay'

interface TreeOptions {
  rosterNames: Record<string, string>
  selection?: {
    agentId: string | null
    onSelect: (agentId: string) => void
  }
}

export function HandoffTree({ runs, ...options }: TreeOptions & { runs: HandoffRun[] }) {
  const roots = buildHandoffTree(runs)
  if (!roots.length) return null

  return (
    <section
      aria-label="Handoff tree"
      className={options.selection ? 'handoffs' : 'handoffs flow-panel rounded-lg border bg-panel p-5'}
    >
      {!options.selection && <h3 className="text-sm font-medium">Handoffs</h3>}
      <ul className="branches">
        {roots.map(node => <Branch key={node.run.run_id} node={node} {...options} />)}
      </ul>
    </section>
  )
}

function Branch({ node, ...options }: TreeOptions & { node: HandoffNode }) {
  const { run, children } = node
  const { rosterNames, selection } = options
  const name = agentName(rosterNames, run.agent_id)
  const issue = run.delivery_state === 'failed' || ['failed', 'interrupted'].includes(run.status)
  const content = (
    <>
      <span className="flex items-center gap-3">
        <AgentAvatar agentId={run.agent_id} name={name} />
        <span>
          <span className="block text-sm font-semibold">{name}</span>
          <span className="block text-xs text-muted">{run.parent_run_id ? 'Contributor' : 'Lead'}</span>
        </span>
      </span>
      <span className={`mt-3 block text-xs capitalize ${issue ? 'text-danger' : 'text-muted'}`}>
        {run.status}
        {run.delivery_state === 'failed' ? ' · delivery failed' : ''}
        {run.duration_seconds != null ? ` · ${formatDuration(run.duration_seconds)}` : ''}
      </span>
    </>
  )
  return (
    <li>
      {selection ? (
        <button
          type="button"
          className="run-card"
          aria-pressed={selection.agentId === run.agent_id}
          onClick={() => selection.onSelect(run.agent_id)}
        >
          {content}
        </button>
      ) : <div className="run-card">{content}</div>}
      {children.length > 0 && (
        <ul>
          {children.map(child => <Branch key={child.run.run_id} node={child} {...options} />)}
        </ul>
      )}
    </li>
  )
}

function formatDuration(seconds: number): string {
  if (seconds < 60) return `${seconds}s`
  const minutes = Math.floor(seconds / 60)
  const rem = seconds % 60
  return rem ? `${minutes}m ${rem}s` : `${minutes}m`
}
