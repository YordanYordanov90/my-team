import { describe, expect, it } from 'vitest'

import type { ActivityItem } from '../types/activity'
import { sortActivityItems } from './activitySequence'

function item(id: string, occurred_at: string): ActivityItem {
  return {
    activity_id: id,
    task_id: 'root',
    run_id: 'root',
    agent_id: 'product',
    kind: 'tool_started',
    occurred_at,
    title: id,
    milestones_only: false,
  }
}

describe('sortActivityItems', () => {
  it('orders equal timestamps by activity id', () => {
    const sorted = sortActivityItems([
      item('event:2', '2025-01-01T00:00:00+00:00'),
      item('event:1', '2025-01-01T00:00:00+00:00'),
    ])
    expect(sorted.map((row) => row.activity_id)).toEqual(['event:1', 'event:2'])
  })
})