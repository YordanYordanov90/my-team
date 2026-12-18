import { Sheet, SheetContent, SheetTitle } from '../ui/sheet'
import { useNavigate } from 'react-router-dom'

import { useAgentDetailQuery } from '../../hooks/useAgentDetailQuery'
import { DEFAULT_TASK_LIST_PARAMS } from '../../types/tasks'
import { AgentProfileView } from './AgentProfileView'

interface AgentInspectorProps {
  agentId: string
  rosterNames: Record<string, string>
  fullPageHref: string
  onClose: () => void
}

const DEFAULT_PARAMS = {
  led_limit: 15,
  led_offset: 0,
  contribution_limit: 15,
  contribution_offset: 0,
}

export function AgentInspector({
  agentId,
  rosterNames,
  fullPageHref,
  onClose,
}: AgentInspectorProps) {
  const navigate = useNavigate()
  const query = useAgentDetailQuery(agentId, DEFAULT_PARAMS)


  return (
    <Sheet open onOpenChange={(open) => { if (!open) onClose() }}
    >
      <SheetContent aria-describedby={undefined} showCloseButton={false} className="w-full max-w-md gap-0 border-border bg-panel/95 p-0 text-foreground backdrop-blur-xl sm:max-w-lg">
        <SheetTitle className="sr-only">Agent inspector</SheetTitle>
      <div className="flex-1 overflow-auto p-4 md:p-6">
        {query.isLoading ? (
          <div
            className="h-40 animate-pulse rounded-lg border border-border bg-surface/40"
            aria-hidden
          />
        ) : null}
        {query.isError ? (
          <p className="text-sm text-danger">Could not load this agent.</p>
        ) : null}
        {query.data ? (
          <AgentProfileView
            profile={query.data}
            rosterNames={rosterNames}
            listParams={DEFAULT_TASK_LIST_PARAMS}
            fullPageHref={fullPageHref}
            onClose={onClose}
            onInspectTask={(taskId) => navigate(`/tasks/${taskId}`)}
          />
        ) : null}
      </div>
      </SheetContent>
    </Sheet>
  )
}