import { useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'

import { useTaskDetailQuery } from '../../hooks/useTaskDetailQuery'
import { TaskDetailView } from './TaskDetailView'

interface TaskInspectorProps {
  taskId: string
  rosterNames: Record<string, string>
  fullPageHref: string
  onClose: () => void
}

export function TaskInspector({
  taskId,
  rosterNames,
  fullPageHref,
  onClose,
}: TaskInspectorProps) {
  const query = useTaskDetailQuery(taskId)
  const [searchParams, setSearchParams] = useSearchParams()
  const selectedStep = searchParams.get('step')

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        onClose()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  return (
    <aside
      className="fixed inset-y-0 right-0 z-40 flex w-full max-w-md flex-col border-l border-border bg-panel shadow-xl md:max-w-lg"
      role="dialog"
      aria-label="Task inspector"
    >
      <div className="flex-1 overflow-auto p-4 md:p-6">
        {query.isLoading ? (
          <div
            className="h-40 animate-pulse rounded-lg border border-border bg-surface/40"
            aria-hidden
          />
        ) : null}
        {query.isError ? (
          <p className="text-sm text-danger">Could not load this task.</p>
        ) : null}
        {query.data ? (
          <TaskDetailView
            detail={query.data}
            rosterNames={rosterNames}
            fullPageHref={fullPageHref}
            onClose={onClose}
            selectedActivityId={selectedStep}
            onSelectActivity={(activityId) => {
              const next = new URLSearchParams(searchParams)
              next.set('step', activityId)
              setSearchParams(next, { replace: true })
            }}
          />
        ) : null}
      </div>
    </aside>
  )
}