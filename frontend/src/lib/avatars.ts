import developerAvatar from '../../../assets/slack-avatars/developer.png'
import productAvatar from '../../../assets/slack-avatars/product.png'
import researcherAvatar from '../../../assets/slack-avatars/researcher.png'

const AVATARS: Record<string, string> = {
  product: productAvatar,
  researcher: researcherAvatar,
  developer: developerAvatar,
}

export function avatarForAgent(agentId: string): string | undefined {
  return AVATARS[agentId]
}

export function initialsForName(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  if (parts.length === 0) {
    return '?'
  }
  if (parts.length === 1) {
    return parts[0].slice(0, 2).toUpperCase()
  }
  return `${parts[0][0]}${parts[1][0]}`.toUpperCase()
}