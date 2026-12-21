import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api } from '@/lib/api'
import { ACTIVE } from '@/lib/labels'
import { TicketsContext } from '@/lib/tickets-context'

const FAST_REFRESH_MS = 2500
const SLOW_REFRESH_MS = 20000

export function TicketsProvider({ children }) {
  const [tickets, setTickets] = useState(null)
  const [error, setError] = useState('')
  const [toasts, setToasts] = useState([])
  const previous = useRef(null)

  const dismiss = useCallback((key) => setToasts((list) => list.filter((t) => t.key !== key)), [])

  const reload = useCallback(
    () =>
      api
        .listTickets()
        .then((rows) => {
          const before = previous.current
          if (before) {
            const finished = rows.filter((t) => ACTIVE.has(before.get(t.id)) && !ACTIVE.has(t.status))
            if (finished.length) {
              setToasts((list) =>
                [...list, ...finished.map((t) => ({ key: `${t.id}-${t.status}`, ticket: t }))]
                  .filter((t, i, all) => all.findIndex((o) => o.key === t.key) === i)
                  .slice(-4),
              )
            }
          }
          previous.current = new Map(rows.map((t) => [t.id, t.status]))
          setTickets(rows)
          setError('')
          return rows
        })
        .catch((err) => {
          setError(err.message)
          return null
        }),
    [],
  )

  const busy = Boolean(tickets?.some((t) => ACTIVE.has(t.status)))

  useEffect(() => {
    reload()
  }, [reload])

  useEffect(() => {
    const timer = setInterval(reload, busy ? FAST_REFRESH_MS : SLOW_REFRESH_MS)
    return () => clearInterval(timer)
  }, [busy, reload])

  const value = useMemo(() => ({ tickets, error, reload, toasts, dismiss }), [tickets, error, reload, toasts, dismiss])
  return <TicketsContext.Provider value={value}>{children}</TicketsContext.Provider>
}
