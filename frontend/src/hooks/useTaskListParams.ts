import { useCallback, useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'

import { parseTaskListParams, taskListParamsToSearchParams } from '../lib/taskListParams'
import type { TaskListParams } from '../types/tasks'

export function useTaskListParams() {
  const [searchParams, setSearchParams] = useSearchParams()

  const params = useMemo(
    () => parseTaskListParams(searchParams),
    [searchParams],
  )

  const setParams = useCallback(
    (patch: Partial<TaskListParams>) => {
      const next = { ...params, ...patch }
      const filterChanged =
        patch.q !== undefined ||
        patch.lead !== undefined ||
        patch.contributor !== undefined ||
        patch.source !== undefined ||
        patch.status !== undefined ||
        patch.from !== undefined ||
        patch.to !== undefined
      if (filterChanged) {
        next.offset = patch.offset ?? 0
      }
      setSearchParams(taskListParamsToSearchParams(next), { replace: true })
    },
    [params, setSearchParams],
  )

  return { params, setParams }
}