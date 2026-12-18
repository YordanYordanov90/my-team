import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '../ui/table'
import { Link } from 'react-router-dom'

import { listSearchFromParams } from '../../lib/taskListParams'
import type { TaskListItem } from '../../types/tasks'
import type { TaskListParams } from '../../types/tasks'

interface TaskTableProps {
  items: TaskListItem[]
  listParams: TaskListParams
  emptyMessage: string
  onInspect: (taskId: string) => void
}

export function TaskTable({ items, listParams, emptyMessage, onInspect }: TaskTableProps) {
  if (items.length === 0) {
    return (
      <p className="rounded-lg border border-border bg-panel px-4 py-8 text-center text-sm text-muted">
        {emptyMessage}
      </p>
    )
  }

  const listSearch = listSearchFromParams(listParams)

  return (
    <div className="overflow-hidden rounded-lg border border-border bg-panel">
      <Table className="w-full min-w-[36rem] border-collapse text-left text-sm">
        <TableHeader className="border-b border-border bg-surface/50 text-xs uppercase tracking-wide text-muted">
          <TableRow>
            <TableHead scope="col" className="px-4 py-3 font-medium">
              Task
            </TableHead>
            <TableHead scope="col" className="px-4 py-3 font-medium">
              Participants
            </TableHead>
            <TableHead scope="col" className="px-4 py-3 font-medium">
              Status
            </TableHead>
            <TableHead scope="col" className="px-4 py-3 font-medium">
              Started
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {items.map((task) => (
            <TableRow
              key={task.run_id}
              className="cursor-pointer border-b border-border/80 last:border-b-0 hover:bg-panel-muted/40"
              onClick={() => onInspect(task.run_id)}
            >
              <TableCell className="px-4 py-3">
                <Link
                  to={`/tasks/${task.run_id}${listSearch}`}
                  className="font-medium text-accent underline-offset-2 hover:underline"
                  onClick={(event) => event.stopPropagation()}
                >
                  {task.label}
                </Link>
                <p className="mt-1 text-xs text-muted">
                  {task.source === 'dm' ? 'DM' : 'Channel'}
                </p>
              </TableCell>
              <TableCell className="px-4 py-3 text-xs text-muted">
                {task.participant_agent_ids.join(', ')}
              </TableCell>
              <TableCell className={`px-4 py-3 text-xs font-medium ${statusClass(task)}`}>
                {statusLabel(task)}
              </TableCell>
              <TableCell className="px-4 py-3 text-xs text-muted">
                {formatWhen(task.started_at)}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}

function statusLabel(task: TaskListItem): string {
  if (task.delivery_state === 'failed') {
    return `${task.status} · delivery failed`
  }
  return task.status
}

function statusClass(task: TaskListItem): string {
  if (
    task.delivery_state === 'failed' ||
    task.status === 'failed' ||
    task.status === 'interrupted'
  ) {
    return 'text-danger'
  }
  if (task.status === 'running') {
    return 'text-accent'
  }
  if (task.status === 'completed') {
    return 'text-success'
  }
  return 'text-muted'
}

function formatWhen(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) {
    return iso
  }
  return date.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}