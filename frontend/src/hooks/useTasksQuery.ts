import { fetchTasks } from '../api/tasks'
import { useDashboardQuery } from './useDashboardQuery'
import type { TaskListParams } from '../types/tasks'

export function useTasksQuery(params: TaskListParams) {
  return useDashboardQuery(['tasks', params], (signal) => fetchTasks(params, signal))
}
