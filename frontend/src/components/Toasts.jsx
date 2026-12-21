import { X } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useEffect } from 'react'
import { Link, useLocation } from 'react-router'
import { StatusDot } from '@/components/StatusMark'
import { STATUS } from '@/lib/labels'
import { useTickets } from '@/lib/tickets-context'
import { cn } from '@/lib/utils'

const TITLE = {
  awaiting_human: 'Draft ready for review',
  escalated: 'Escalated to a person',
  error: 'The run failed',
}

const EDGE = {
  review: 'before:bg-ochre',
  alert: 'before:bg-oxblood',
  done: 'before:bg-fern',
  live: 'before:bg-fern',
  quiet: 'before:bg-rule-strong',
}

const LIFETIME_MS = 8000

function Toast({ toast, dismiss }) {
  const { ticket, key } = toast
  const tone = STATUS[ticket.status]?.tone ?? 'quiet'
  const onDismiss = () => dismiss(key)

  useEffect(() => {
    const timer = setTimeout(() => dismiss(key), LIFETIME_MS)
    return () => clearTimeout(timer)
  }, [dismiss, key])

  return (
    <motion.li
      layout
      initial={{ opacity: 0, x: 48, scale: 0.96 }}
      animate={{ opacity: 1, x: 0, scale: 1 }}
      exit={{ opacity: 0, x: 48, scale: 0.96, transition: { duration: 0.2 } }}
      transition={{ type: 'spring', stiffness: 420, damping: 34 }}
      className={cn(
        'pointer-events-auto relative overflow-hidden rounded-xl border bg-sheet py-3 pr-3 pl-5 shadow-[var(--shadow-pop)] before:absolute before:inset-y-0 before:left-0 before:w-1',
        EDGE[tone],
      )}
    >
      <div className="flex items-start gap-3">
        <StatusDot tone={tone} className="mt-1.5" />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold">
            {TITLE[ticket.status] ?? STATUS[ticket.status]?.label ?? 'Ticket updated'}
          </p>
          <p className="mt-0.5 truncate text-sm text-ink-soft">{ticket.subject || 'No subject'}</p>
          <Link
            to={`/tickets/${ticket.id}`}
            onClick={onDismiss}
            className="mt-2 inline-block text-sm font-semibold text-fern-deep hover:underline hover:underline-offset-4"
          >
            Open ticket
          </Link>
        </div>
        <button
          type="button"
          onClick={onDismiss}
          className="grid size-7 shrink-0 place-items-center rounded-md text-ink-soft hover:bg-accent hover:text-ink"
        >
          <X className="size-4" />
          <span className="sr-only">Dismiss</span>
        </button>
      </div>
      <motion.span
        aria-hidden="true"
        className="absolute bottom-0 left-0 h-0.5 bg-fern/40"
        initial={{ width: '100%' }}
        animate={{ width: '0%' }}
        transition={{ duration: LIFETIME_MS / 1000, ease: 'linear' }}
      />
    </motion.li>
  )
}

export function Toasts() {
  const { toasts, dismiss } = useTickets()
  const { pathname } = useLocation()
  const shown = toasts.filter((t) => pathname !== `/tickets/${t.ticket.id}`)

  useEffect(() => {
    toasts.filter((t) => pathname === `/tickets/${t.ticket.id}`).forEach((t) => dismiss(t.key))
  }, [toasts, pathname, dismiss])

  return (
    <ol
      aria-live="polite"
      aria-label="Notifications"
      className="pointer-events-none fixed right-4 bottom-4 z-50 grid w-[min(22rem,calc(100vw-2rem))] gap-2"
    >
      <AnimatePresence initial={false}>
        {shown.map((t) => (
          <Toast key={t.key} toast={t} dismiss={dismiss} />
        ))}
      </AnimatePresence>
    </ol>
  )
}
