import { AnimatePresence, motion } from 'motion/react'
import { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { NewTicketForm } from '@/components/NewTicketForm'
import { StatusMark } from '@/components/StatusMark'
import { Button } from '@/components/ui/button'
import { api } from '@/lib/api'
import { ACTIVE, capitalize, fullTime, whenAgo } from '@/lib/labels'
import { cn } from '@/lib/utils'

const VIEWS = [
  { key: 'all', label: 'All', match: () => true },
  { key: 'review', label: 'Ready for review', match: (s) => s === 'awaiting_human' },
  { key: 'escalated', label: 'Escalated', match: (s) => s === 'escalated' },
  { key: 'working', label: 'Working', match: (s) => ACTIVE.has(s) },
  { key: 'approved', label: 'Approved', match: (s) => s === 'approved' || s === 'edited' },
  { key: 'failed', label: 'Failed', match: (s) => s === 'error' },
]

const EMPTY_VIEW = {
  review: 'No drafts are waiting for review.',
  escalated: 'Nothing has been escalated.',
  working: 'The copilot is not working on any ticket right now.',
  approved: 'No replies have been approved yet.',
  failed: 'No runs have failed.',
}

const FAST_REFRESH_MS = 2500
const SLOW_REFRESH_MS = 20000

function plural(n, word) {
  return `${n} ${word}${n === 1 ? '' : 's'}`
}

function summary(tickets) {
  const review = tickets.filter((t) => t.status === 'awaiting_human').length
  const escalated = tickets.filter((t) => t.status === 'escalated').length
  const working = tickets.filter((t) => ACTIVE.has(t.status)).length
  const parts = []
  if (review) parts.push(`${plural(review, 'draft')} ready for review`)
  if (escalated) parts.push(`${escalated} escalated`)
  if (working) parts.push(`${working} in progress`)
  if (!parts.length) return 'Nothing needs you right now.'
  return `${capitalize(parts.join(', '))}.`
}

export function Inbox() {
  const [tickets, setTickets] = useState(null)
  const [error, setError] = useState('')
  const [composing, setComposing] = useState(false)
  const [params, setParams] = useSearchParams()
  const view = VIEWS.find((v) => v.key === params.get('show')) ?? VIEWS[0]

  const load = useCallback(
    () =>
      api
        .listTickets()
        .then((rows) => {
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

  useEffect(() => {
    let timer
    let alive = true
    const tick = async () => {
      const rows = await load()
      if (!alive) return
      const busy = rows?.some((t) => ACTIVE.has(t.status))
      timer = setTimeout(tick, busy ? FAST_REFRESH_MS : SLOW_REFRESH_MS)
    }
    tick()
    return () => {
      alive = false
      clearTimeout(timer)
    }
  }, [load])

  const empty = tickets?.length === 0
  const showForm = composing || empty
  const visible = tickets?.filter((t) => view.match(t.status)) ?? []

  return (
    <div className="mx-auto w-full max-w-[90rem] px-5 py-8 md:px-8 md:py-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">Inbox</h1>
          {tickets && !empty && <p className="mt-2 text-ink-soft">{summary(tickets)}</p>}
        </div>
        {!showForm && <Button onClick={() => setComposing(true)}>New ticket</Button>}
      </div>

      <AnimatePresence initial={false}>
        {showForm && (
          <motion.div
            key="composer"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.25, ease: [0.2, 0, 0, 1] }}
            className="overflow-hidden"
          >
            <div className="pt-6">
              <NewTicketForm onCancel={empty ? null : () => setComposing(false)} />
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {error && (
        <p role="alert" className="mt-6 rounded-md border border-oxblood/30 bg-oxblood-wash px-4 py-3 text-oxblood">
          {error}
        </p>
      )}

      {tickets && !empty && (
        <>
          <nav aria-label="Filter tickets" className="mt-8 flex gap-1 overflow-x-auto border-b">
            {VIEWS.map((v) => {
              const count = tickets.filter((t) => v.match(t.status)).length
              const current = v.key === view.key
              return (
                <button
                  key={v.key}
                  type="button"
                  aria-current={current ? 'page' : undefined}
                  onClick={() => setParams(v.key === 'all' ? {} : { show: v.key }, { replace: true })}
                  className={cn(
                    '-mb-px flex shrink-0 items-baseline gap-2 border-b-2 px-3 py-2.5 text-sm whitespace-nowrap',
                    current ? 'border-fern font-semibold text-ink' : 'border-transparent text-ink-soft hover:text-ink',
                  )}
                >
                  {v.label}
                  <span className={cn('text-xs tabular-nums', current ? 'text-fern-deep' : 'text-ink-soft')}>
                    {count}
                  </span>
                </button>
              )
            })}
          </nav>

          {visible.length === 0 ? (
            <p className="py-12 text-ink-soft">{EMPTY_VIEW[view.key]}</p>
          ) : (
            <ul className="divide-y border-b">
              {visible.map((t) => (
                <TicketRow key={t.id} ticket={t} />
              ))}
            </ul>
          )}
        </>
      )}

      {empty && (
        <p className="mt-8 text-ink-soft">
          No tickets yet. Add one above to see the copilot triage it and draft a reply.
        </p>
      )}
    </div>
  )
}

function TicketRow({ ticket }) {
  const high = ticket.urgency === 'high'
  return (
    <li>
      <Link
        to={`/tickets/${ticket.id}`}
        className="group grid gap-x-6 gap-y-1.5 py-4 md:grid-cols-[10.5rem_minmax(0,1fr)_7rem_6.5rem] md:items-baseline md:px-2"
      >
        <StatusMark status={ticket.status} className="md:order-none" />
        <span className="min-w-0">
          <span className="block font-semibold group-hover:underline group-hover:underline-offset-4">
            {ticket.subject || 'No subject'}
          </span>
          <span className="mt-0.5 block truncate font-serif text-[0.9375rem] text-ink-soft">{ticket.preview}</span>
        </span>
        <span className="flex gap-4 text-sm text-ink-soft md:block">
          <span className="text-ink">{ticket.category ? capitalize(ticket.category) : 'Not triaged'}</span>
          {ticket.urgency && (
            <span className={cn('md:mt-0.5 md:block', high && 'font-semibold text-oxblood')}>
              {capitalize(ticket.urgency)} urgency
            </span>
          )}
        </span>
        <time dateTime={ticket.created_at} title={fullTime(ticket.created_at)} className="text-sm text-ink-soft md:text-right">
          {whenAgo(ticket.created_at)}
        </time>
      </Link>
    </li>
  )
}
