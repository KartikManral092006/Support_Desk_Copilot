import { MotionConfig } from 'motion/react'
import { Link, NavLink, Route, Routes, useLocation } from 'react-router'
import { HealthProvider } from '@/components/HealthProvider'
import { HealthStatus } from '@/components/HealthStatus'
import { EvaluationRoute } from '@/pages/Evaluation'
import { Inbox } from '@/pages/Inbox'
import { Settings } from '@/pages/Settings'
import { TicketRoute } from '@/pages/TicketDetail'

function NotFound() {
  return (
    <div className="mx-auto w-full max-w-6xl px-5 py-10 md:px-8">
      <h1 className="text-3xl font-semibold tracking-tight">This page does not exist.</h1>
      <Link to="/" className="mt-4 inline-block text-fern-deep underline underline-offset-4">
        Go to the inbox
      </Link>
    </div>
  )
}

export default function App() {
  const { pathname } = useLocation()
  return (
    <HealthProvider>
      <MotionConfig reducedMotion="user">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-10 focus:rounded-md focus:bg-sheet focus:px-3 focus:py-2"
        >
          Skip to content
        </a>
        <header className="border-b bg-sheet">
          <div className="mx-auto flex w-full max-w-[90rem] flex-wrap items-center justify-between gap-x-8 gap-y-2 px-5 py-3 md:px-8">
            <div className="flex flex-wrap items-baseline gap-x-8 gap-y-2">
              <Link to="/" className="flex items-baseline gap-2.5">
                <span className="font-serif text-xl font-semibold tracking-tight text-fern-deep">Fernleaf</span>
                <span className="text-ink-soft">Support desk</span>
              </Link>
              <nav aria-label="Main" className="flex gap-5 text-sm">
                {[
                  ['/', 'Inbox'],
                  ['/evaluation', 'Evaluation'],
                  ['/settings', 'Settings'],
                ].map(([to, label]) => (
                  <NavLink
                    key={to}
                    to={to}
                    end={to === '/'}
                    className={({ isActive }) =>
                      isActive || (to === '/' && pathname.startsWith('/tickets/'))
                        ? 'font-semibold text-ink underline decoration-fern decoration-2 underline-offset-[6px]'
                        : 'text-ink-soft hover:text-ink'
                    }
                  >
                    {label}
                  </NavLink>
                ))}
              </nav>
            </div>
            <HealthStatus />
          </div>
        </header>
        <main id="main">
          <Routes>
            <Route path="/" element={<Inbox />} />
            <Route path="/tickets/:id" element={<TicketRoute />} />
            <Route path="/evaluation" element={<EvaluationRoute />} />
            <Route path="/settings" element={<Settings />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </main>
      </MotionConfig>
    </HealthProvider>
  )
}
