import { useCallback, useEffect, useMemo, useState } from 'react'
import { api } from '@/lib/api'
import { HealthContext } from '@/lib/health-context'

const CHECK_EVERY_MS = 30000

export function HealthProvider({ children }) {
  const [health, setHealth] = useState(null)

  const refresh = useCallback(
    () =>
      api
        .health()
        .then(setHealth)
        .catch(() => setHealth({ api: 'down' })),
    [],
  )

  useEffect(() => {
    refresh()
    const timer = setInterval(refresh, CHECK_EVERY_MS)
    return () => clearInterval(timer)
  }, [refresh])

  const value = useMemo(() => ({ health, refresh }), [health, refresh])
  return <HealthContext.Provider value={value}>{children}</HealthContext.Provider>
}
