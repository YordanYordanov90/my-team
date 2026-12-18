import type { OverviewRun } from '../types/overview'

export type HandoffRun = OverviewRun & { duration_seconds?: number | null }

export interface HandoffNode {
  run: HandoffRun
  children: HandoffNode[]
}

export function buildHandoffTree(runs: HandoffRun[]): HandoffNode[] {
  const byParent = new Map<string | null, HandoffRun[]>()
  for (const run of runs) {
    const parentKey = run.parent_run_id
    const bucket = byParent.get(parentKey) ?? []
    bucket.push(run)
    byParent.set(parentKey, bucket)
  }
  for (const bucket of byParent.values()) {
    bucket.sort((a, b) => {
      if (a.started_at === b.started_at) {
        return a.run_id.localeCompare(b.run_id)
      }
      return a.started_at.localeCompare(b.started_at)
    })
  }

  function toNodes(parentId: string | null): HandoffNode[] {
    return (byParent.get(parentId) ?? []).map((run) => ({
      run,
      children: toNodes(run.run_id),
    }))
  }

  const roots = toNodes(null)
  if (roots.length > 0) {
    return roots
  }
  if (runs.length === 1) {
    return [{ run: runs[0], children: [] }]
  }
  return []
}

export function flattenHandoffTree(nodes: HandoffNode[]): HandoffRun[] {
  const ordered: HandoffRun[] = []
  function visit(node: HandoffNode) {
    ordered.push(node.run)
    for (const child of node.children) {
      visit(child)
    }
  }
  for (const root of nodes) {
    visit(root)
  }
  return ordered
}