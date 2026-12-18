import { keepPreviousData, useQuery, type QueryKey } from '@tanstack/react-query'

import { useDocumentVisible } from './useDocumentVisible'

export function useDashboardQuery<T extends { storage_available: boolean }>(
  queryKey: QueryKey,
  load: (signal: AbortSignal) => Promise<T>,
  enabled = true,
) {
  const visible = useDocumentVisible()

  return useQuery({
    queryKey,
    queryFn: async ({ client, signal }) => {
      const snapshot = await load(signal)
      // Allow the initial roster-only fallback, but never replace a good snapshot.
      if (!snapshot.storage_available && client.getQueryData<T>(queryKey)?.storage_available) {
        throw new Error('Storage unavailable')
      }
      return snapshot
    },
    enabled,
    refetchInterval: visible ? 5000 : false,
    refetchIntervalInBackground: false,
    placeholderData: keepPreviousData,
    retry: 1,
  })
}
