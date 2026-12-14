import { describe, expect, it } from 'vitest'

import {
  parseTaskListParams,
  taskListParamsToSearchParams,
} from './taskListParams'

describe('taskListParams', () => {
  it('round-trips filters and pagination', () => {
    const params = parseTaskListParams(
      new URLSearchParams(
        'q=product&lead=product&contributor=researcher&source=channel&status=completed&from=2026-01-01&offset=20',
      ),
    )
    expect(params.limit).toBe(20)
    expect(params.offset).toBe(20)
    expect(params.source).toBe('channel')
    const encoded = taskListParamsToSearchParams(params).toString()
    expect(encoded).toContain('q=product')
    expect(encoded).toContain('offset=20')
  })
})