import { ChartColumn, Inbox, LayoutDashboard, Settings } from 'lucide-react'

export const NAV = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/tickets', label: 'Tickets', icon: Inbox },
  { to: '/evaluation', label: 'Evaluation', icon: ChartColumn },
  { to: '/settings', label: 'Settings', icon: Settings },
]
