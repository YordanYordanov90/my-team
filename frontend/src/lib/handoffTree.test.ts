import { describe, expect, it } from 'vitest'

import { buildHandoffTree, flattenHandoffTree } from './handoffTree'
import type { TaskRunDetail } from '../types/taskDetail'

function run(
  partial: Partial<TaskRunDetail> & Pick<TaskRunDetail, 'run_id' | 'agent_id'>,
): TaskRunDetail {
  return {
    root_run_id: 'root',
    parent_run_id: null,
    label: partial.agent_id,
    source: 'channel',
    status: 'completed',
    delivery_state: 'delivered',
    started_at: '2026-01-01T00:00:00+00:00',
    ended_at: '2026-01-01T00:01:00+00:00',
    failure_summary: null,
    slack_permalink: null,
    usage: null,
    duration_seconds: 60,
    ...partial,
  }
}

describe('handoffTree', () => {
  it('orders nested handoffs depth-first', () => {
    const runs = [
      run({ run_id: 'root', agent_id: 'product', parent_run_id: null }),
      run({
        run_id: 'r1',
        agent_id: 'researcher',
        parent_run_id: 'root',
        started_at: '2026-01-01T00:00:10+00:00',
      }),
      run({
        run_id: 'd1',
        agent_id: 'developer',
        parent_run_id: 'r1',
        started_at: '2026-01-01T00:00:20+00:00',
      }),
    ]
    const tree = buildHandoffTree(runs)
    const flat = flattenHandoffTree(tree)
    expect(flat.map((item) => item.agent_id)).toEqual([
      'product',
      'researcher',
      'developer',
    ])
  })
})