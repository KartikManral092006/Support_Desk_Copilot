import { AnimatePresence, MotionConfig, motion } from 'motion/react'
import { Link, Route, Routes, useLocation } from 'react-router'
import { AppShell } from '@/components/AppShell'
import { HealthProvider } from '@/components/HealthProvider'
import { EASE } from '@/lib/motion'
import { PageBody } from '@/components/PageHeader'
import { TicketsProvider } from '@/components/TicketsProvider'
import { EvaluationRoute } from '@/pages/Evaluation'
import { Overview } from '@/pages/Overview'
import { Settings } from '@/pages/Settings'
import { TicketRoute } from '@/pages/TicketDetail'
import { Tickets } from '@/pages/Tickets'

function NotFound() {
  return (
    <PageBody>
      <h1 className="text-2xl font-semibold tracking-tight">This page does not exist.</h1>
      <Link to="/" className="mt-4 inline-block text-fern-deep underline underline-offset-4">
        Go to the overview
      </Link>
    </PageBody>
  )
}

function AnimatedRoutes() {
  const location = useLocation()
  return (
    <AnimatePresence mode="wait" initial={false} onExitComplete={() => window.scrollTo(0, 0)}>
      <motion.div
        key={location.pathname}
        initial={{ opacity: 0, y: 12, filter: 'blur(6px)' }}
        animate={{ opacity: 1, y: 0, filter: 'blur(0px)', transitionEnd: { filter: 'none' } }}
        exit={{ opacity: 0, y: -8, filter: 'blur(4px)' }}
        transition={{ duration: 0.3, ease: EASE }}
        className="flex min-w-0 flex-1 flex-col"
      >
        <Routes location={location}>
          <Route path="/" element={<Overview />} />
          <Route path="/tickets" element={<Tickets />} />
          <Route path="/tickets/:id" element={<TicketRoute />} />
          <Route path="/evaluation" element={<EvaluationRoute />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </motion.div>
    </AnimatePresence>
  )
}

export default function App() {
  return (
    <HealthProvider>
      <TicketsProvider>
        <MotionConfig reducedMotion="user">
          <AppShell>
            <AnimatedRoutes />
          </AppShell>
        </MotionConfig>
      </TicketsProvider>
    </HealthProvider>
  )
}
