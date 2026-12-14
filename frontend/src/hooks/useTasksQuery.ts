import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { fetchTasks } from '../api/tasks'
import { useDocumentVisible } from './useDocumentVisible'
import type { TaskListParams } from '../types/tasks'

const POLL_MS = 5000

export function useTasksQuery(params: TaskListParams) {
  const visible = useDocumentVisible()

  return useQuery({
    queryKey: ['tasks', params],
    queryFn: ({ signal }) => fetchTasks(params, signal),
    refetchInterval: visible ? POLL_MS : false,
    refetchIntervalInBackground: false,
    placeholderData: keepPreviousData,
    retry: 1,
  })
}