import { useEffect, useState } from 'react'

const STORAGE_KEY = 'my-team.dashboard.selectedAgent'

export function usePersistedSelection() {
  const [selectedAgentId, setSelectedAgentId] = useState<string | null>(() => {
    if (typeof sessionStorage === 'undefined') {
      return null
    }
    return sessionStorage.getItem(STORAGE_KEY)
  })

  useEffect(() => {
    if (selectedAgentId) {
      sessionStorage.setItem(STORAGE_KEY, selectedAgentId)
    } else {
      sessionStorage.removeItem(STORAGE_KEY)
    }
  }, [selectedAgentId])

  return { selectedAgentId, setSelectedAgentId }
}