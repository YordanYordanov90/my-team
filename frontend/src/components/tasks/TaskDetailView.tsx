import { Link } from 'react-router-dom'

import { ActivityFeed } from '../activity/ActivityFeed'
import type { TaskDetailResponse } from '../../types/taskDetail'
import { HandoffTree } from './HandoffTree'
import { TaskRunTable } from './TaskRunTable'

interface TaskDetailViewProps {
  detail: TaskDetailResponse
  rosterNames: Record<string, string>
  fullPageHref?: string
  onClose?: () => void
  selectedActivityId?: string | null
  onSelectActivity?: (activityId: string) => void
}

export function TaskDetailView({
  detail,
  rosterNames,
  fullPageHref,
  onClose,
  selectedActivityId,
  onSelectActivity,
}: TaskDetailViewProps) {
  const lead = detail.runs[0]
  const leadLabel = lead?.label ?? detail.task_id

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">{leadLabel}</h2>
          <p className="mt-1 text-xs text-muted">Task ID {detail.task_id}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {fullPageHref ? (
            <Link
              to={fullPageHref}
              className="rounded-md border border-border bg-panel px-3 py-1.5 text-xs text-accent hover:bg-panel-muted"
            >
              Open full view
            </Link>
          ) : null}
          {onClose ? (
            <button
              type="button"
              className="rounded-md border border-border bg-panel px-3 py-1.5 text-xs text-muted hover:text-foreground"
              onClick={onClose}
            >
              Close
            </button>
          ) : null}
        </div>
      </div>

      {detail.root_usage ? (
        <p className="text-sm text-muted">
          Root usage{' '}
          {detail.root_usage.total_tokens != null
            ? `${detail.root_usage.total_tokens} tokens`
            : 'tokens unknown'}
          {detail.root_usage.requests != null
            ? ` · ${detail.root_usage.requests} model requests`
            : ''}
        </p>
      ) : (
        <p className="text-sm text-muted">Root usage not recorded.</p>
      )}

      {detail.slack_permalink ? (
        <a
          href={detail.slack_permalink}
          className="inline-flex text-sm text-accent underline-offset-2 hover:underline"
          target="_blank"
          rel="noreferrer noopener"
        >
          Open in Slack
        </a>
      ) : null}

      <ActivityFeed
        title="Activity"
        items={detail.activity}
        emptyMessage="No milestones recorded for this task."
        showTaskLinks={false}
        selectedActivityId={selectedActivityId}
        onSelectActivity={onSelectActivity}
        milestonesOnlyNote={detail.activity_milestones_only}
      />

      <HandoffTree runs={detail.runs} rosterNames={rosterNames} />

      <TaskRunTable runs={detail.runs} rosterNames={rosterNames} />
    </div>
  )
}