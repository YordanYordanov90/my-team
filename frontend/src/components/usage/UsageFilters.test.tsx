import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import { UsageFilters } from './UsageFilters'

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

it('selects seven local calendar dates including today across a year boundary', () => {
  vi.useFakeTimers()
  vi.setSystemTime(new Date(2026, 0, 3, 0, 15))
  const onChange = vi.fn()
  render(<UsageFilters params={{ from: '2025-11-02', to: '2025-11-03' }} onChange={onChange} />)
  fireEvent.click(screen.getByRole('button', { name: 'Last 7 days' }))
  expect(onChange).toHaveBeenCalledWith({ from: '2025-12-28', to: '2026-01-03' })
})

it('accepts a valid leap day through the picker and keeps invalid edits out of the report', () => {
  const onChange = vi.fn()
  render(<UsageFilters params={{ from: '2024-02-01', to: '2024-03-01' }} onChange={onChange} />)
  fireEvent.click(screen.getByRole('button', { name: 'Choose from date' }))
  const field = screen.getByRole('textbox', { name: /Enter from date/ })
  const apply = screen.getByRole('button', { name: 'Apply from date' })
  fireEvent.change(field, { target: { value: '2025-02-29' } })
  expect(apply).toBeDisabled()
  expect(onChange).not.toHaveBeenCalled()
  fireEvent.change(field, { target: { value: '2024-02-29' } })
  fireEvent.click(apply)
  expect(onChange).toHaveBeenCalledWith({ from: '2024-02-29' })
  expect(screen.queryByRole('dialog')).toBeNull()
})
