import { Maximize2, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { StatusPill } from '@/components/StatusMark'
import { Button } from '@/components/ui/button'
import { api } from '@/lib/api'
import { shortModel } from '@/lib/evaluation'
import { ACTIVE, STEPS, capitalize, fullTime, seconds } from '@/lib/labels'
import { plural, reasonOf } from '@/lib/queue'
import { cn } from '@/lib/utils'

function Field({ label, children }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-ink-soft">{label}</dt>
      <dd className="mt-0.5 truncate text-sm">{children}</dd>
    </div>
  )
}

const SHORT = { triage: 'Triage', retriever: 'Search', drafter: 'Draft', reviewer: 'Check' }

function StepStrip({ run }) {
  const byAgent = Object.fromEntries(run.steps.map((s) => [s.agent, s]))
  const active = ACTIVE.has(run.final_status)
  const next = STEPS.findIndex((s) => !byAgent[s.agent])
  return (
    <ol className="grid grid-cols-4 gap-1.5">
      {STEPS.map((def, i) => {
        const step = byAgent[def.agent]
        const state = step
          ? step.valid
            ? 'done'
            : 'failed'
          : active && i === next
            ? 'running'
            : active
              ? 'waiting'
              : 'skipped'
        return (
          <li key={def.agent} className="min-w-0">
            <span
              className={cn(
                'block h-1 rounded-full',
                state === 'done' && 'bg-fern',
                state === 'failed' && 'bg-oxblood',
                state === 'running' && 'animate-pulse bg-fern-bright',
                (state === 'waiting' || state === 'skipped') && 'bg-rule',
              )}
            />
            <span className={cn('mt-1.5 block truncate text-xs font-semibold', !step && 'text-ink-soft')}>
              {SHORT[def.agent]}
            </span>
            <span className="block text-xs text-ink-soft tabular-nums">
              {step
                ? seconds(step.latency_ms)
                : state === 'running'
                  ? 'Working…'
                  : state === 'skipped'
                    ? 'Skipped'
                    : 'Waiting'}
            </span>
          </li>
        )
      })}
    </ol>
  )
}

function cta(ticket) {
  const run = ticket.run
  if (ticket.status === 'awaiting_human') return 'Review and decide'
  if (ticket.status === 'escalated' && !run?.decision?.edited_body) return 'Write the reply'
  if (ACTIVE.has(ticket.status)) return 'Watch it live'
  return 'Open ticket'
}

export function TicketPeek({ id, status, onClose }) {
  const [ticket, setTicket] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    let alive = true
    api
      .getTicket(id)
      .then((t) => alive && setTicket(t))
      .catch((err) => alive && setError(err))
    return () => {
      alive = false
    }
  }, [id, status])

  const run = ticket?.run
  const draft = run?.draft
  const decision = run?.decision
  const flags = draft?.flagged_claims ?? []
  const reply = decision?.edited_body ?? draft?.body ?? null
  const reason = ticket ? reasonOf({ ...ticket, escalation_reason: run?.escalation_reason }) : null

  return (
    <aside aria-label="Ticket preview" className="flex h-full flex-col bg-sheet">
      <div className="flex h-12 shrink-0 items-center gap-2 border-b px-5">
        <span className="text-xs font-semibold text-ink-soft tabular-nums">{id}</span>
        <div className="ml-auto flex items-center gap-1">
          <Button asChild variant="ghost" size="sm" className="text-ink-soft">
            <Link to={`/tickets/${id}`}>
              <Maximize2 />
              Full page
            </Link>
          </Button>
          <Button variant="ghost" size="icon-sm" onClick={onClose} className="text-ink-soft">
            <X />
            <span className="sr-only">Close preview</span>
          </Button>
        </div>
      </div>

      {error ? (
        <p className="p-5 text-sm text-oxblood">{error.message}</p>
      ) : !ticket ? (
        <div className="grid gap-3 p-5" aria-hidden="true">
          <span className="shimmer h-6 w-28 rounded-full" />
          <span className="shimmer h-7 w-3/4 rounded" />
          <span className="shimmer h-24 rounded" />
        </div>
      ) : (
        <>
          <div className="flex-1 overflow-y-auto px-5 py-5">
            <StatusPill status={ticket.status} />
            <h2 className="mt-3 text-xl font-semibold tracking-tight text-balance">{ticket.subject || 'No subject'}</h2>

            <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-3 rounded-md border bg-canvas/60 p-3">
              <Field label="Category">{run?.category ? capitalize(run.category) : 'Not triaged'}</Field>
              <Field label="Urgency">
                {run?.urgency ? (
                  <span className={run.urgency === 'high' ? 'font-semibold text-oxblood' : undefined}>
                    {capitalize(run.urgency)}
                  </span>
                ) : (
                  'Not set'
                )}
              </Field>
              <Field label="Received">{fullTime(ticket.created_at)}</Field>
              <Field label="Model">{run?.model ? shortModel(run.model) : 'None'}</Field>
              {reason && (
                <div className="col-span-2">
                  <Field label="Escalated because">{reason}</Field>
                </div>
              )}
            </dl>

            <h3 className="mt-6 text-sm font-semibold">Customer message</h3>
            <p className="mt-2 font-serif text-[0.9375rem] leading-relaxed whitespace-pre-wrap">{ticket.body}</p>

            {run && (
              <>
                <h3 className="mt-6 text-sm font-semibold">Copilot steps</h3>
                <div className="mt-2.5">
                  <StepStrip run={run} />
                </div>
              </>
            )}

            {reply && (
              <>
                <div className="mt-6 flex items-baseline justify-between gap-3">
                  <h3 className="text-sm font-semibold">{decision?.edited_body ? 'Reply sent' : 'Draft reply'}</h3>
                  {!decision?.edited_body && flags.length > 0 && (
                    <span className="text-xs font-semibold text-ochre-ink">
                      {plural(flags.length, 'claim')} flagged
                    </span>
                  )}
                </div>
                <p className="mt-2 line-clamp-[12] rounded-md border px-4 py-3 font-serif text-[0.9375rem] leading-relaxed whitespace-pre-wrap">
                  {reply}
                </p>
              </>
            )}
          </div>

          <div className="shrink-0 border-t px-5 py-3">
            <Button asChild className="w-full">
              <Link to={`/tickets/${id}`}>{cta(ticket)}</Link>
            </Button>
          </div>
        </>
      )}
    </aside>
  )
}
