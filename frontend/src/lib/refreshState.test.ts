import { describe, expect, it } from 'vitest'

import { resolveRefreshVisualState } from './refreshState'

describe('resolveRefreshVisualState', () => {
  it('marks first load as loading', () => {
    expect(
      resolveRefreshVisualState({
        hasData: false,
        isLoading: true,
        isError: false,
        storageAvailable: true,
        hasActivity: false,
      }),
    ).toBe('loading')
  })

  it('keeps stale data visible on errors', () => {
    expect(
      resolveRefreshVisualState({
        hasData: true,
        isLoading: false,
        isError: true,
        storageAvailable: true,
        hasActivity: true,
      }),
    ).toBe('stale')
  })

  it('shows empty when storage is healthy but idle', () => {
    expect(
      resolveRefreshVisualState({
        hasData: true,
        isLoading: false,
        isError: false,
        storageAvailable: true,
        hasActivity: false,
      }),
    ).toBe('empty')
  })
})