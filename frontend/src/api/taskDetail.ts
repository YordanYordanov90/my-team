import type { TaskDetailResponse } from '../types/taskDetail'

export async function fetchTaskDetail(
  taskId: string,
  signal?: AbortSignal,
): Promise<TaskDetailResponse> {
  const response = await fetch(`/api/tasks/${encodeURIComponent(taskId)}`, {
    signal,
    headers: { Accept: 'application/json' },
  })
  if (response.status === 404) {
    throw new Error('not_found')
  }
  if (!response.ok) {
    throw new Error(`Task detail request failed (${response.status})`)
  }
  return response.json() as Promise<TaskDetailResponse>
}