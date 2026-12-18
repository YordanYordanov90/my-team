import { Sheet, SheetContent, SheetTitle } from '../ui/sheet'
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


  return (
    <Sheet open onOpenChange={(open) => { if (!open) onClose() }}
    >
      <SheetContent aria-describedby={undefined} showCloseButton={false} className="w-full max-w-md gap-0 border-border bg-panel/95 p-0 text-foreground backdrop-blur-xl sm:max-w-lg">
        <SheetTitle className="sr-only">Task inspector</SheetTitle>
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
      </SheetContent>
    </Sheet>
  )
}