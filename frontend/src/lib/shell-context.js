import { createContext, useContext } from 'react'

export const ShellContext = createContext({ openPalette: () => {}, openNewTicket: () => {} })

export function useShell() {
  return useContext(ShellContext)
}
