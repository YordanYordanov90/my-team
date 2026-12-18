import { useEffect, useMemo, useRef } from 'react'
import { Link } from 'react-router-dom'

import { sortActivityItems } from '../../lib/activitySequence'
import type { ActivityItem } from '../../types/activity'

interface ActivityFeedProps {
  title: string
  items: ActivityItem[]
  emptyMessage: string
  selectedActivityId?: string | null
  onSelectActivity?: (activityId: string) => void
  showTaskLinks?: boolean
  milestonesOnlyNote?: boolean
  newestFirst?: boolean
}

export function ActivityFeed({
  title,
  items,
  emptyMessage,
  selectedActivityId,
  onSelectActivity,
  showTaskLinks = true,
  milestonesOnlyNote = false,
  newestFirst = false,
}: ActivityFeedProps) {
  const ordered = useMemo(() => {
    const sorted = sortActivityItems(items)
    return newestFirst ? [...sorted].reverse() : sorted
  }, [items, newestFirst])

  const listRef = useRef<HTMLOListElement>(null)
  const selectedRef = useRef<HTMLLIElement>(null)

  useEffect(() => {
    if (!selectedActivityId || !selectedRef.current) {
      return
    }
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    selectedRef.current.scrollIntoView({ block: 'nearest', behavior: reduceMotion ? 'instant' : 'smooth' })
  }, [selectedActivityId, ordered.length])

  if (ordered.length === 0) {
    return (
      <section className="rounded-lg border border-border bg-panel p-4">
        <h2 className="mb-2 text-sm font-medium text-muted">{title}</h2>
        <p className="text-sm text-muted">{emptyMessage}</p>
      </section>
    )
  }

  return (
    <section className="rounded-lg border border-border bg-panel p-4">
      <h2 className="mb-3 text-sm font-medium text-muted">{title}</h2>
      {milestonesOnlyNote ? (
        <p className="mb-3 text-xs text-muted">
          Some tasks have only start and finish times.
        </p>
      ) : null}
      <ol ref={listRef} className="space-y-3">
        {ordered.map((entry, index) => {
          const selected = entry.activity_id === selectedActivityId
          return (
            <li
              key={entry.activity_id}
              ref={selected ? selectedRef : undefined}
              className="relative pl-4"
            >
              {index < ordered.length - 1 ? (
                <span
                  className="absolute bottom-0 left-1.5 top-6 w-px bg-border"
                  aria-hidden
                />
              ) : null}
              <span
                className={`absolute left-0 top-2 size-2 rounded-full ${
                  selected ? 'bg-accent ring-2 ring-accent/40' : 'bg-border'
                }`}
                aria-hidden
              />
              <ActivityRow
                entry={entry}
                selected={selected}
                onSelect={onSelectActivity}
                showTaskLink={showTaskLinks}
              />
            </li>
          )
        })}
      </ol>
    </section>
  )
}

function ActivityRow({
  entry,
  selected,
  onSelect,
  showTaskLink,
}: {
  entry: ActivityItem
  selected: boolean
  onSelect?: (activityId: string) => void
  showTaskLink: boolean
}) {
  const interactive = Boolean(onSelect)
  const content = (
    <>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="text-sm font-medium">{entry.title}</h3>
        <span className="text-xs text-muted">{formatKind(entry.kind)}</span>
      </div>
      <p className="mt-1 text-xs text-muted">
        {entry.agent_id} · {formatWhen(entry.occurred_at)}
      </p>
      {entry.description ? (
        <p className="mt-2 text-sm text-muted">{entry.description}</p>
      ) : null}
      {entry.outcome ? (
        <p className="mt-1 text-xs text-muted">Outcome: {entry.outcome}</p>
      ) : null}
      {showTaskLink ? (
        <Link
          to={`/tasks/${entry.task_id}?step=${encodeURIComponent(entry.activity_id)}`}
          className="mt-2 inline-block text-xs text-accent underline-offset-2 hover:underline"
        >
          Open task
        </Link>
      ) : null}
    </>
  )

  if (!interactive) {
    return (
      <article
        className={`rounded-md border px-3 py-2 ${
          selected
            ? 'border-accent bg-accent/10'
            : 'border-border bg-surface/40'
        }`}
      >
        {content}
      </article>
    )
  }

  return (
    <button
      type="button"
      className={`w-full rounded-md border px-3 py-2 text-left ${
        selected
          ? 'border-accent bg-accent/10'
          : 'border-border bg-surface/40 hover:border-border/80'
      }`}
      onClick={() => onSelect?.(entry.activity_id)}
    >
      {content}
    </button>
  )
}

function formatKind(kind: string): string {
  return kind.replaceAll('_', ' ')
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