import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'

import type { OverviewRun } from '../types/overview'
import { OverviewPage } from './OverviewPage'

const root: OverviewRun = {
  run_id: 'root', root_run_id: 'root', parent_run_id: null,
  label: 'Product · Channel · #123456', agent_id: 'product', source: 'channel',
  started_at: '2026-03-29T01:00:00Z', ended_at: null, status: 'running',
  delivery_state: 'pending', failure_summary: null, slack_permalink: null,
}

const snapshot = {
  storage_available: true,
  snapshot_at: '2026-03-29T02:00:00Z',
  roster: [],
  active: null,
  recent: [{ ...root, status: 'completed', delivery_state: 'failed' }],
  activity: [],
}

function showOverview() {
  const client = new QueryClient({ defaultOptions: { queries: { retryDelay: 0 } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter><OverviewPage /></MemoryRouter>
    </QueryClientProvider>,
  )
  return client
}

afterEach(() => {
  cleanup()
  sessionStorage.clear()
  vi.unstubAllGlobals()
})

it('keeps independent contributors as siblings under the lead', async () => {
  const descendants = ['researcher', 'developer'].map((agent_id) => ({
    ...root, agent_id, run_id: agent_id, parent_run_id: root.run_id,
  }))
  vi.stubGlobal('fetch', async () => Response.json({ ...snapshot, active: { root, descendants } }))
  showOverview()
  const tree = await screen.findByRole('region', { name: 'Handoff tree' })
  const researcher = within(tree).getByText('researcher').closest('li')
  const developer = within(tree).getByText('developer').closest('li')
  expect(researcher?.parentElement).toBe(developer?.parentElement)
  expect(within(tree).getByText('product').closest('li')).toContainElement(developer)
  expect(screen.queryByText('Recent tasks')).toBeNull()
})

it('links idle tasks, retains their snapshot on storage errors and recovers', async () => {
  let payload = snapshot
  vi.stubGlobal('fetch', async () => Response.json(payload))
  const client = showOverview()
  expect(await screen.findByText('Recent tasks')).toBeVisible()
  expect(screen.getByText(root.label).closest('a')).toHaveAttribute('href', '/tasks/root')
  expect(screen.getByText('completed · delivery failed')).toBeVisible()
  const timestamp = screen.getByText(/Last refresh/).textContent

  payload = { ...snapshot, storage_available: false, snapshot_at: '2026-03-29T03:00:00Z', recent: [] }
  await client.invalidateQueries()
  expect(await screen.findByText(/Stale/)).toBeVisible()
  expect(screen.getByText(/Last refresh/).textContent).toBe(timestamp)
  expect(screen.getByText(root.label)).toBeVisible()

  payload = { ...snapshot, recent: [] }
  await client.invalidateQueries()
  expect(await screen.findByText('No recorded tasks yet.')).toBeVisible()
  expect(screen.queryByText(/Stale/)).toBeNull()
})

it('filters task steps from the graph and restores team activity on deselection', async () => {
  const child = {
    ...root, agent_id: 'developer', run_id: 'child', parent_run_id: root.run_id,
    status: 'completed', delivery_state: 'failed',
  }
  const activity = [root, child].map(run => ({
    task_id: root.run_id, run_id: run.run_id, activity_id: run.run_id,
    agent_id: run.agent_id, occurred_at: run.started_at, kind: 'run_started',
    title: run.agent_id + ' started', milestones_only: false,
  }))
  vi.stubGlobal('fetch', async () => Response.json({
    ...snapshot, active: { root, descendants: [child] }, activity,
  }))
  showOverview()
  const tree = await screen.findByRole('region', { name: 'Handoff tree' })
  const contributor = within(tree).getByRole('button', { name: /developer/ })
  expect(contributor).toHaveTextContent('completed · delivery failed')
  fireEvent.click(contributor)
  expect(contributor).toHaveAttribute('aria-pressed', 'true')
  expect(screen.queryByRole('heading', { name: 'product started' })).toBeNull()
  expect(screen.getByText('developer · Task steps')).toBeVisible()
  fireEvent.click(contributor)
  expect(screen.getByText('Active task activity')).toBeVisible()
  expect(screen.getAllByRole('heading', { name: 'product started' }).length).toBeGreaterThan(0)
})

it('counts recent leads independently of agent selection and remembers a collapsed sidebar', async () => {
  const roster = [
    { agent_id: 'product', name: 'Product', enabled: true },
    { agent_id: 'developer', name: 'Developer', enabled: true },
  ]
  const recent = [...snapshot.recent, { ...root, run_id: 'second', status: 'completed' }]
  vi.stubGlobal('fetch', async () => Response.json({ ...snapshot, roster, recent }))
  showOverview()
  fireEvent.click(await screen.findByRole('button', { name: /Developer/ }))
  expect(screen.getByText('Led 0 of 2 recent tasks')).toBeVisible()
  expect(screen.getByText('Led 2 of 2 recent tasks')).toBeVisible()

  fireEvent.click(screen.getByRole('button', { name: 'Collapse navigation' }))
  cleanup()
  showOverview()
  expect(screen.getByRole('button', { name: 'Expand navigation' })).toHaveAttribute('aria-expanded', 'false')
})
