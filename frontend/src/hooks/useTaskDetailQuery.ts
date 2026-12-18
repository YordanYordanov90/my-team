import { useQuery } from '@tanstack/react-query'

import { fetchTaskDetail } from '../api/taskDetail'
import { useDocumentVisible } from './useDocumentVisible'

const POLL_MS = 5000

export function useTaskDetailQuery(taskId: string | null) {
  const visible = useDocumentVisible()

  return useQuery({
    queryKey: ['task-detail', taskId],
    queryFn: ({ signal }) => {
      if (!taskId) {
        throw new Error('missing_task')
      }
      return fetchTaskDetail(taskId, signal)
    },
    enabled: Boolean(taskId),
    refetchInterval: visible ? POLL_MS : false,
    refetchIntervalInBackground: false,
    retry: (failureCount, error) => {
      if (error instanceof Error && error.message === 'not_found') {
        return false
      }
      return failureCount < 1
    },
  })
}