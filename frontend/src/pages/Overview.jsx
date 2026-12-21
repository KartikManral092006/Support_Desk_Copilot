import { ArrowUpRight } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { AnimatedNumber } from '@/components/MotionKit'
import { PageBody } from '@/components/PageHeader'
import { PipelineHero } from '@/components/PipelineHero'
import { StatusDot, StatusPill } from '@/components/StatusMark'
import { api } from '@/lib/api'
import { EASE, group, rise } from '@/lib/motion'
import { useShell } from '@/lib/shell-context'
import { SYSTEM_NAME, SYSTEM_ORDER } from '@/lib/evaluation'
import { capitalize, fullTime, whenAgo } from '@/lib/labels'
import { CATEGORY_ORDER, LANES, URGENCY_ORDER, byNeed, needsYou, rank, reasonOf } from '@/lib/queue'
import { useTickets } from '@/lib/tickets-context'
import { cn } from '@/lib/utils'

const LANE_HINT = {
  review: 'Drafts waiting for your decision',
  escalated: 'Tickets a person has to answer',
  working: 'The copilot is on these now',
}

const BAR_TONE = {
  review: 'bg-ochre',
  alert: 'bg-oxblood',
  live: 'bg-fern',
  done: 'bg-heat-3',
}

function countBy(list, key) {
  const counts = new Map()
  list.forEach((item) => {
    const k = key(item)
    if (k != null) counts.set(k, (counts.get(k) ?? 0) + 1)
  })
  return counts
}

const RING = {
  review: 'text-ochre',
  alert: 'text-oxblood',
  live: 'text-fern',
  done: 'text-fern',
}

export function Overview() {
  const { tickets, error } = useTickets()
  const { openNewTicket } = useShell()

  useEffect(() => {
    document.title = 'Overview | Fernleaf support desk'
  }, [])

  const list = tickets ?? []
  const loading = tickets === null

  return (
    <PageBody>
      <PipelineHero tickets={tickets} onNew={openNewTicket} />

      {error && (
        <p role="alert" className="mt-6 rounded-md border border-oxblood/30 bg-oxblood-wash px-4 py-3 text-oxblood">
          {error}
        </p>
      )}

      <motion.div variants={group(0.07, 0.25)} initial="hidden" animate="show">
        <div className="mt-5 grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
          {LANES.filter((l) => l.key !== 'failed').map((lane) => (
            <LaneTile key={lane.key} lane={lane} tickets={list} loading={loading} />
          ))}
        </div>

        <div className="mt-4 grid gap-4 xl:grid-cols-3">
          <NeedsYou tickets={list} loading={loading} className="xl:col-span-2" />
          <Tile title="Queue by state" note="Every ticket in the database, by where it is now.">
            <BarList
              total={list.length}
              rows={LANES.filter((l) => l.key !== 'failed' || list.some((t) => l.match(t.status))).map((l) => ({
                key: l.key,
                label: l.label,
                tone: l.tone,
                count: list.filter((t) => l.match(t.status)).length,
                to: `/tickets?state=${l.key}`,
              }))}
            />
          </Tile>
        </div>

        <div className="mt-4 grid gap-4 lg:grid-cols-3">
          <Tile title="By category" note="As triage labelled them.">
            <BarList
              total={list.length}
              rows={[...countBy(list, (t) => t.category ?? 'none')]
                .sort((a, b) => rank(CATEGORY_ORDER, a[0]) - rank(CATEGORY_ORDER, b[0]))
                .map(([k, count]) => ({
                  key: k,
                  label: k === 'none' ? 'Not triaged' : capitalize(k),
                  count,
                  to: k === 'none' ? null : `/tickets?category=${k}`,
                }))}
            />
          </Tile>
          <Tile title="By urgency" note="High means money, security, safety or a deadline is at stake.">
            <BarList
              total={list.length}
              rows={URGENCY_ORDER.map((u) => ({
                key: u,
                label: capitalize(u),
                count: list.filter((t) => t.urgency === u).length,
                to: `/tickets?urgency=${u}`,
              }))}
            />
          </Tile>
          <Tile title="Why tickets were escalated" note="The step that sent each ticket to a person.">
            {(() => {
              const reasons = [...countBy(list, reasonOf)].sort((a, b) => b[1] - a[1])
              if (!reasons.length) return <Empty>No ticket has been escalated.</Empty>
              return (
                <BarList
                  total={reasons.reduce((sum, r) => sum + r[1], 0)}
                  rows={reasons.map(([label, count]) => ({ key: label, label, count, tone: 'alert' }))}
                />
              )
            })()}
          </Tile>
        </div>

        <EvaluationTile />
      </motion.div>
    </PageBody>
  )
}

function Tile({ title, note, action, className, children }) {
  return (
    <motion.section variants={rise} className={cn('tile flex flex-col p-5', className)}>
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="font-semibold">{title}</h2>
          {note && <p className="mt-0.5 text-sm text-ink-soft">{note}</p>}
        </div>
        {action}
      </div>
      <div className="mt-4 flex-1">{children}</div>
    </motion.section>
  )
}

function Empty({ children }) {
  return <p className="grid h-full min-h-24 place-items-center text-center text-sm text-ink-soft">{children}</p>
}

function Ring({ share, tone }) {
  const reduce = useReducedMotion()
  const r = 22
  return (
    <svg viewBox="0 0 56 56" className={cn('size-14 shrink-0 -rotate-90', RING[tone])} aria-hidden="true">
      <circle cx="28" cy="28" r={r} fill="none" stroke="currentColor" strokeOpacity="0.14" strokeWidth="5" />
      <motion.circle
        cx="28"
        cy="28"
        r={r}
        fill="none"
        stroke="currentColor"
        strokeWidth="5"
        strokeLinecap="round"
        initial={reduce ? false : { pathLength: 0 }}
        animate={{ pathLength: share, opacity: share > 0 ? 1 : 0 }}
        transition={{ duration: 1.2, ease: EASE, delay: 0.35 }}
      />
    </svg>
  )
}

function LaneTile({ lane, tickets, loading }) {
  const inLane = tickets.filter((t) => lane.match(t.status))
  const share = tickets.length ? inLane.length / tickets.length : 0
  let hint = LANE_HINT[lane.key]
  if (lane.key === 'resolved') {
    const drafted = inLane.filter((t) => !t.escalation_reason)
    const unchanged = drafted.filter((t) => t.status === 'approved').length
    hint = drafted.length ? `${unchanged} of ${drafted.length} copilot drafts sent unchanged` : 'Nothing resolved yet'
  }
  return (
    <motion.div variants={rise} whileHover={{ y: -3 }} transition={{ type: 'spring', stiffness: 400, damping: 28 }}>
      <Link
        to={`/tickets?state=${lane.key}`}
        className="tile group flex h-full items-start gap-3 p-4 transition-shadow hover:shadow-[var(--shadow-lift)] sm:p-5"
      >
        <span className="min-w-0 flex-1">
          <span className="flex items-center gap-2 text-sm font-semibold text-ink">
            <StatusDot tone={lane.tone} />
            <span className="truncate">{lane.label}</span>
            <ArrowUpRight className="size-4 shrink-0 -translate-x-1 text-ink-soft opacity-0 transition-all group-hover:translate-x-0 group-hover:opacity-100 group-focus-visible:opacity-100" />
          </span>
          <span className="mt-3 block text-3xl font-semibold tracking-tight tabular-nums sm:text-4xl">
            {loading ? '–' : <AnimatedNumber value={inLane.length} />}
          </span>
          <span className="mt-1 block text-sm text-ink-soft">{hint}</span>
        </span>
        <span className="relative hidden sm:block">
          <Ring share={share} tone={lane.tone} />
          <span className="absolute inset-0 grid place-items-center text-[0.6875rem] font-semibold text-ink-soft tabular-nums">
            {loading ? '' : <AnimatedNumber value={share * 100} format={(n) => `${Math.round(n)}%`} />}
          </span>
        </span>
      </Link>
    </motion.div>
  )
}

function NeedsYou({ tickets, loading, className }) {
  const waiting = tickets.filter(needsYou).sort(byNeed)
  const shown = waiting.slice(0, 6)
  return (
    <Tile
      title="Needs you"
      note="Escalated tickets first, then by urgency and age."
      className={className}
      action={
        <Link to="/tickets" className="shrink-0 text-sm text-fern-deep hover:underline hover:underline-offset-4">
          All tickets
        </Link>
      }
    >
      {loading ? (
        <Empty>Loading…</Empty>
      ) : shown.length === 0 ? (
        <Empty>Nothing is waiting. Drafts show up here when the copilot finishes one.</Empty>
      ) : (
        <ul className="-mx-2 divide-y">
          {shown.map((t, i) => (
            <motion.li
              key={t.id}
              initial={{ opacity: 0, x: -12 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.45, ease: EASE, delay: 0.45 + i * 0.06 }}
            >
              <Link
                to={`/tickets/${t.id}`}
                className="group grid gap-x-4 gap-y-1 rounded-lg px-2 py-3 transition-[background-color,transform] duration-300 hover:translate-x-1 hover:bg-fern-hover sm:grid-cols-[9.5rem_minmax(0,1fr)_auto] sm:items-center"
              >
                <StatusPill status={t.status} className="justify-self-start" />
                <span className="min-w-0">
                  <span className="block truncate font-semibold">{t.subject || 'No subject'}</span>
                  <span className="block truncate font-serif text-sm text-ink-soft">{t.preview}</span>
                </span>
                <span className="flex items-center gap-3 text-sm text-ink-soft sm:justify-end">
                  {t.urgency === 'high' && <span className="font-semibold text-oxblood">High</span>}
                  <time dateTime={t.created_at} title={fullTime(t.created_at)} className="whitespace-nowrap">
                    {whenAgo(t.created_at)}
                  </time>
                </span>
              </Link>
            </motion.li>
          ))}
        </ul>
      )}
      {waiting.length > shown.length && (
        <Link to="/tickets?state=review" className="mt-3 inline-block text-sm text-fern-deep hover:underline">
          {waiting.length - shown.length} more waiting
        </Link>
      )}
    </Tile>
  )
}

function BarList({ rows, total }) {
  const reduce = useReducedMotion()
  const max = Math.max(1, ...rows.map((r) => r.count))
  if (!rows.length) return <Empty>No tickets yet.</Empty>
  return (
    <ul className="grid gap-1">
      {rows.map((r, index) => {
        const share = total ? Math.round((r.count / total) * 100) : 0
        const body = (
          <>
            <span className="flex items-baseline justify-between gap-3 text-sm">
              <span className="flex min-w-0 items-center gap-2">
                {r.tone && <StatusDot tone={r.tone} />}
                <span className="truncate">{r.label}</span>
              </span>
              <span className="shrink-0 tabular-nums">
                <AnimatedNumber value={r.count} className="font-semibold" />
                <span className="ml-2 inline-block w-9 text-right text-ink-soft">{share}%</span>
              </span>
            </span>
            <span className="mt-1.5 block h-1.5 overflow-hidden rounded-full bg-canvas">
              <motion.span
                className={cn('block h-full rounded-full', BAR_TONE[r.tone] ?? 'bg-fern')}
                initial={reduce ? false : { width: 0 }}
                animate={{ width: `${(r.count / max) * 100}%` }}
                transition={{ duration: 0.9, ease: EASE, delay: 0.35 + index * 0.07 }}
              />
            </span>
          </>
        )
        return (
          <li key={r.key}>
            {r.to ? (
              <Link to={r.to} className="block rounded-lg px-2 py-1.5 transition-colors hover:bg-fern-hover">
                {body}
              </Link>
            ) : (
              <div className="px-2 py-1.5">{body}</div>
            )}
          </li>
        )
      })}
    </ul>
  )
}

const EVAL_METRICS = [
  { title: 'Escalation recall', note: 'Higher is better', value: (s) => s.escalation?.recall, share: true },
  { title: 'Escalation precision', note: 'Higher is better', value: (s) => s.escalation?.precision, share: true },
  { title: 'Category accuracy', note: 'Higher is better', value: (s) => s.category?.accuracy, share: true },
  { title: 'Median time per ticket', note: 'Lower is better', value: (s) => s.latency_ms_median, share: false },
]

function EvaluationTile() {
  const [runs, setRuns] = useState(null)

  useEffect(() => {
    api
      .evalRuns('test')
      .then(setRuns)
      .catch(() => setRuns([]))
  }, [])

  const latest = SYSTEM_ORDER.map(
    (system) =>
      (runs ?? []).filter((r) => r.system === system).sort((a, b) => b.started_at.localeCompare(a.started_at))[0],
  ).filter(Boolean)

  return (
    <Tile
      className="mt-4"
      title="Latest test results"
      note={
        latest.length
          ? `Each system run once on the ${latest[0].summary.n_tickets} held-out test tickets with ${latest[0].model.split('/').pop()}.`
          : 'Saved evaluation runs on the held-out test tickets.'
      }
      action={
        <Link to="/evaluation" className="shrink-0 text-sm text-fern-deep hover:underline hover:underline-offset-4">
          Open evaluation
        </Link>
      }
    >
      {runs === null ? (
        <Empty>Loading…</Empty>
      ) : latest.length === 0 ? (
        <Empty>No test runs saved yet.</Empty>
      ) : (
        <div className="grid gap-x-8 gap-y-6 sm:grid-cols-2 xl:grid-cols-4">
          {EVAL_METRICS.map((m) => {
            const values = latest.map((r) => m.value(r.summary) ?? 0)
            const max = Math.max(...values, m.share ? 1 : 0)
            return (
              <div key={m.title}>
                <h3 className="text-sm font-semibold">{m.title}</h3>
                <p className="text-xs text-ink-soft">{m.note}</p>
                <ul className="mt-3 grid gap-2.5">
                  {latest.map((r, i) => (
                    <li key={r.folder} className="text-sm">
                      <span className="flex items-baseline justify-between gap-3">
                        <span className="truncate text-ink-soft">{SYSTEM_NAME[r.system]}</span>
                        <AnimatedNumber
                          value={m.share ? values[i] * 100 : values[i] / 1000}
                          format={(n) => (m.share ? `${Math.round(n)}%` : `${n.toFixed(1)} s`)}
                          className="font-semibold tabular-nums"
                        />
                      </span>
                      <span className="mt-1 block h-1.5 overflow-hidden rounded-full bg-canvas">
                        <motion.span
                          className={cn(
                            'block h-full rounded-full',
                            r.system === 'multi_agent' ? 'bg-fern' : 'bg-heat-2',
                          )}
                          initial={{ width: 0 }}
                          whileInView={{ width: `${(values[i] / max) * 100}%` }}
                          viewport={{ once: true }}
                          transition={{ duration: 1, ease: EASE, delay: i * 0.1 }}
                        />
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )
          })}
        </div>
      )}
    </Tile>
  )
}
