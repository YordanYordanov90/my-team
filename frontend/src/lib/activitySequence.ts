import type { ActivityItem } from '../types/activity'

/** Canonical order matches the server merge (oldest first). */
export function sortActivityItems(items: ActivityItem[]): ActivityItem[] {
  return [...items].sort((left, right) => {
    const byTime = left.occurred_at.localeCompare(right.occurred_at)
    if (byTime !== 0) {
      return byTime
    }
    return left.activity_id.localeCompare(right.activity_id)
  })
}

export function filterActivity(
  items: ActivityItem[],
  filters: { agentId?: string | null; taskId?: string | null; kind?: string | null },
): ActivityItem[] {
  return items.filter((item) => {
    if (filters.agentId && item.agent_id !== filters.agentId) {
      return false
    }
    if (filters.taskId && item.task_id !== filters.taskId) {
      return false
    }
    if (filters.kind && item.kind !== filters.kind) {
      return false
    }
    return true
  })
}