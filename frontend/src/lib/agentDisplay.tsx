import { avatarForAgent, initialsForName } from './avatars'

export function agentName(
  rosterNames: Record<string, string>,
  agentId: string,
): string {
  return rosterNames[agentId] ?? agentId
}

export function AgentAvatar({
  agentId,
  name,
}: {
  agentId: string
  name: string
}) {
  const src = avatarForAgent(agentId)
  if (src) {
    return (
      <img
        src={src}
        alt=""
        className="size-8 rounded-full border border-border object-cover"
      />
    )
  }
  return (
    <span
      className="flex size-8 items-center justify-center rounded-full border border-border bg-panel-muted text-xs font-medium"
      aria-hidden
    >
      {initialsForName(name)}
    </span>
  )
}