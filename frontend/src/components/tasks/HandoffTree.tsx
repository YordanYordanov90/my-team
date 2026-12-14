import { buildHandoffTree } from '../../lib/handoffTree'
import type { TaskRunDetail } from '../../types/taskDetail'
import { AgentAvatar, agentName } from '../../lib/agentDisplay'

interface HandoffTreeProps {
  runs: TaskRunDetail[]
  rosterNames: Record<string, string>
}

export function HandoffTree({ runs, rosterNames }: HandoffTreeProps) {
  const roots = buildHandoffTree(runs)
  if (roots.length === 0) {
    return null
  }

  return (
    <section
      aria-label="Handoff tree"
      className="relative overflow-hidden rounded-lg border border-border bg-panel p-4"
    >
      <div
        className="pointer-events-none absolute inset-0 opacity-40"
        style={{
          backgroundImage:
            'radial-gradient(circle, oklch(40% 0.02 265) 1px, transparent 1px)',
          backgroundSize: '16px 16px',
        }}
        aria-hidden
      />
      <h3 className="relative mb-4 text-xs font-medium uppercase tracking-wide text-muted">
        Handoffs
      </h3>
      <ul className="relative space-y-4">
        {roots.map((node) => (
          <HandoffNode key={node.run.run_id} node={node} rosterNames={rosterNames} depth={0} />
        ))}
      </ul>
    </section>
  )
}

function HandoffNode({
  node,
  rosterNames,
  depth,
}: {
  node: ReturnType<typeof buildHandoffTree>[number]
  rosterNames: Record<string, string>
  depth: number
}) {
  const name = agentName(rosterNames, node.run.agent_id)
  const margin = depth * 1.25

  return (
    <li style={{ marginLeft: `${margin}rem` }}>
      <div className="relative flex items-center gap-3">
        {depth > 0 ? (
          <span
            className="absolute -left-4 top-1/2 h-px w-4 bg-border"
            aria-hidden
          />
        ) : null}
        <AgentAvatar agentId={node.run.agent_id} name={name} />
        <div className="min-w-0">
          <p className="text-sm font-medium">{name}</p>
          <p className="text-xs text-muted">
            {node.run.status}
            {node.run.delivery_state === 'failed' ? ' · delivery failed' : ''}
            {node.run.duration_seconds != null
              ? ` · ${formatDuration(node.run.duration_seconds)}`
              : ''}
          </p>
        </div>
      </div>
      {node.children.length > 0 ? (
        <ul className="mt-3 space-y-3 border-l border-border pl-4">
          {node.children.map((child) => (
            <HandoffNode
              key={child.run.run_id}
              node={child}
              rosterNames={rosterNames}
              depth={depth + 1}
            />
          ))}
        </ul>
      ) : null}
    </li>
  )
}

function formatDuration(seconds: number): string {
  if (seconds < 60) {
    return `${seconds}s`
  }
  const minutes = Math.floor(seconds / 60)
  const rem = seconds % 60
  return rem ? `${minutes}m ${rem}s` : `${minutes}m`
}