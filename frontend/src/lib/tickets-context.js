import { createContext, useContext } from 'react'

export const TicketsContext = createContext({
  tickets: null,
  error: '',
  reload: () => Promise.resolve(null),
  toasts: [],
  dismiss: () => {},
})

export function useTickets() {
  return useContext(TicketsContext)
}
