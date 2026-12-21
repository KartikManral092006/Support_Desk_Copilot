import { createContext, useContext } from 'react'

export const HealthContext = createContext({ health: null, refresh: () => Promise.resolve() })

export function useHealth() {
  return useContext(HealthContext)
}
