import { useCallback, useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'

import { parseUsageParams, usageParamsToSearchParams } from '../lib/usageParams'
import type { UsageReportParams } from '../types/usage'

export function useUsageParams() {
  const [searchParams, setSearchParams] = useSearchParams()

  const params = useMemo(
    () => parseUsageParams(searchParams),
    [searchParams],
  )

  const setParams = useCallback(
    (patch: Partial<UsageReportParams>) => {
      const next = { ...params, ...patch }
      setSearchParams(usageParamsToSearchParams(next), { replace: true })
    },
    [params, setSearchParams],
  )

  return { params, setParams }
}