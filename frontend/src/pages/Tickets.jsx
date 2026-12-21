import { ArrowDown, ArrowUp, Check, ChevronDown, Columns3, List, Search, X } from 'lucide-react'
import { AnimatePresence, LayoutGroup, motion } from 'motion/react'
import { DropdownMenu } from 'radix-ui'
import { useCallback, useEffect, useMemo } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { PageHeader } from '@/components/PageHeader'
import { StatusDot, StatusPill } from '@/components/StatusMark'
import { TicketPeek } from '@/components/TicketPeek'
import { Button } from '@/components/ui/button'
import { capitalize, fullTime, whenAgo } from '@/lib/labels'
import { BOARD_ORDER, CATEGORY_ORDER, LANES, URGENCY_ORDER, laneOf, queueSummary, rank, reasonOf } from '@/lib/queue'
import { useTickets } from '@/lib/tickets-context'
import { EASE, SPRING } from '@/lib/motion'
import { useMedia } from '@/lib/use-media'
import { cn } from '@/lib/utils'

const SORTS = {
  received: (a, b) => new Date(a.created_at) - new Date(b.created_at),
  state: (a, b) => LANES.indexOf(laneOf(a.status)) - LANES.indexOf(laneOf(b.status)),
  category: (a, b) => rank(CATEGORY_ORDER, a.category) - rank(CATEGORY_ORDER, b.category),
  urgency: (a, b) => rank(URGENCY_ORDER, a.urgency) - rank(URGENCY_ORDER, b.urgency),
}

const EMPTY_LANE = {
  review: 'No drafts are waiting for review.',
  escalated: 'Nothing has been escalated.',
  working: 'The copilot is not working on any ticket.',
  resolved: 'No replies have been sent yet.',
  failed: 'No runs have failed.',
}

function typing(target) {
  return (
    target instanceof Element &&
    target.closest('input, textarea, select, [contenteditable=true], [role=dialog], [role=menu]')
  )
}

export function Tickets() {
  const { tickets, error } = useTickets()
  const navigate = useNavigate()
  const wide = useMedia('(min-width: 1024px)')
  const [params, setParams] = useSearchParams()

  const view = params.get('view') === 'board' ? 'board' : 'list'
  const state = params.get('state') ?? 'all'
  const category = params.get('category') ?? ''
  const urgency = params.get('urgency') ?? ''
  const query = params.get('q') ?? ''
  const sortKey = SORTS[params.get('sort')] ? params.get('sort') : 'received'
  const ascending = params.get('dir') ? params.get('dir') === 'asc' : sortKey !== 'received'
  const openId = wide ? params.get('open') : null

  const update = useCallback(
    (changes) => {
      setParams(
        (current) => {
          const next = new URLSearchParams(current)
          Object.entries(changes).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)))
          return next
        },
        { replace: true },
      )
    },
    [setParams],
  )

  useEffect(() => {
    document.title = 'Tickets | Fernleaf support desk'
  }, [])

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    return (tickets ?? []).filter(
      (t) =>
        (!category || t.category === category) &&
        (!urgency || t.urgency === urgency) &&
        (!q || `${t.id} ${t.subject} ${t.preview}`.toLowerCase().includes(q)),
    )
  }, [tickets, category, urgency, query])

  const visible = useMemo(() => {
    const lane = LANES.find((l) => l.key === state)
    const rows = filtered.filter((t) => view === 'board' || !lane || lane.match(t.status))
    const compare = SORTS[sortKey]
    const sorted = [...rows].sort((a, b) => compare(a, b) || SORTS.received(b, a))
    return ascending ? sorted : sorted.reverse()
  }, [filtered, state, view, sortKey, ascending])

  const order = useMemo(() => {
    if (view === 'list') return visible
    return BOARD_ORDER.flatMap((key) => visible.filter((t) => laneOf(t.status)?.key === key))
  }, [view, visible])

  const select = useCallback(
    (id) => {
      if (wide) update({ open: id })
      else navigate(`/tickets/${id}`)
    },
    [wide, update, navigate],
  )

  useEffect(() => {
    const onKey = (event) => {
      if (event.metaKey || event.ctrlKey || event.altKey || typing(event.target)) return
      const at = order.findIndex((t) => t.id === openId)
      if (event.key === 'j' || event.key === 'k') {
        event.preventDefault()
        const step = event.key === 'j' ? 1 : -1
        const next = order[Math.min(Math.max(at + step, 0), order.length - 1)]
        if (next) {
          select(next.id)
          document.getElementById(`row-${next.id}`)?.scrollIntoView({ block: 'nearest' })
        }
      } else if (event.key === 'Escape' && openId) {
        update({ open: null })
      } else if (event.key === 'o' && openId) {
        navigate(`/tickets/${openId}`)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [order, openId, select, update, navigate])

  const filtersOn = Boolean(category || urgency || query)
  const openTicket = tickets?.find((t) => t.id === openId)
  const lanes = LANES.filter((l) => l.key !== 'failed' || (tickets ?? []).some((t) => l.match(t.status)))

  return (
    <div className="flex min-h-0 flex-1">
      <div className="min-w-0 flex-1 px-4 py-6 md:px-8 md:py-8">
        <PageHeader
          title="Tickets"
          description={tickets ? (tickets.length ? queueSummary(tickets) : 'No tickets yet.') : 'Loading the queue…'}
        />

        {error && (
          <p role="alert" className="mt-6 rounded-md border border-oxblood/30 bg-oxblood-wash px-4 py-3 text-oxblood">
            {error}
          </p>
        )}

        {view === 'list' && tickets && (
          <nav aria-label="Ticket state" className="mt-6 flex gap-1 overflow-x-auto border-b">
            {[{ key: 'all', label: 'All', match: () => true }, ...lanes].map((l) => {
              const current = l.key === state
              return (
                <button
                  key={l.key}
                  type="button"
                  aria-current={current ? 'page' : undefined}
                  onClick={() => update({ state: l.key === 'all' ? null : l.key })}
                  className={cn(
                    'relative flex shrink-0 items-center gap-2 px-3 py-2.5 text-sm whitespace-nowrap transition-colors',
                    current ? 'font-semibold text-ink' : 'text-ink-soft hover:text-ink',
                  )}
                >
                  {current && (
                    <motion.span
                      layoutId="tickets-tab"
                      transition={SPRING}
                      className="absolute inset-x-1 -bottom-px h-0.5 rounded-full bg-fern"
                    />
                  )}
                  {l.tone && <StatusDot tone={l.tone} className="size-2" />}
                  {l.label}
                  <span
                    className={cn(
                      'rounded-full px-1.5 text-xs tabular-nums',
                      current ? 'bg-fern-wash text-fern-deep' : 'bg-canvas text-ink-soft',
                    )}
                  >
                    {filtered.filter((t) => l.match(t.status)).length}
                  </span>
                </button>
              )
            })}
          </nav>
        )}

        <div className={cn('flex flex-wrap items-center gap-2', view === 'list' ? 'mt-4' : 'mt-6')}>
          <label className="relative flex min-w-0 flex-1 items-center sm:max-w-xs">
            <Search className="pointer-events-none absolute left-3 size-4 text-ink-soft" />
            <span className="sr-only">Filter tickets</span>
            <input
              type="search"
              value={query}
              onChange={(e) => update({ q: e.target.value })}
              placeholder="Filter by subject, text or ID"
              className="h-9 w-full rounded-md border border-input bg-sheet pr-3 pl-9 text-sm outline-none placeholder:text-ink-soft focus-visible:border-fern focus-visible:ring-[3px] focus-visible:ring-fern/20"
            />
          </label>
          <FilterMenu
            label="Category"
            value={category}
            options={CATEGORY_ORDER}
            onChange={(v) => update({ category: v })}
          />
          <FilterMenu
            label="Urgency"
            value={urgency}
            options={URGENCY_ORDER}
            onChange={(v) => update({ urgency: v })}
          />
          {filtersOn && (
            <Button variant="ghost" size="sm" onClick={() => update({ category: null, urgency: null, q: null })}>
              <X />
              Clear
            </Button>
          )}
          <div role="group" aria-label="Layout" className="ml-auto flex rounded-lg border bg-sheet p-0.5">
            {[
              ['list', 'List', List],
              ['board', 'Board', Columns3],
            ].map(([key, label, Icon]) => (
              <button
                key={key}
                type="button"
                aria-pressed={view === key}
                onClick={() => update({ view: key === 'list' ? null : key })}
                className={cn(
                  'relative flex h-7 items-center gap-1.5 rounded-md px-2.5 text-sm transition-colors',
                  view === key ? 'font-semibold text-fern-deep' : 'text-ink-soft hover:text-ink',
                )}
              >
                {view === key && (
                  <motion.span
                    layoutId="view-pill"
                    transition={SPRING}
                    className="absolute inset-0 rounded-md bg-fern-wash"
                  />
                )}
                <Icon className="relative size-4" />
                <span className="relative">{label}</span>
              </button>
            ))}
          </div>
        </div>

        <div className="mt-4">
          {!tickets ? (
            <div className="tile grid gap-px overflow-hidden" aria-hidden="true">
              {[0, 1, 2, 3].map((i) => (
                <span key={i} className="shimmer h-14" />
              ))}
            </div>
          ) : (
            <AnimatePresence mode="wait" initial={false}>
              <motion.div
                key={view}
                initial={{ opacity: 0, y: 10, scale: 0.99 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -6, scale: 0.99 }}
                transition={{ duration: 0.25, ease: EASE }}
              >
                {view === 'list' ? (
                  <TicketTable
                    rows={visible}
                    openId={openId}
                    onSelect={select}
                    sortKey={sortKey}
                    ascending={ascending}
                    onSort={(key) =>
                      update(
                        key === sortKey
                          ? { dir: ascending ? 'desc' : 'asc' }
                          : { sort: key === 'received' ? null : key, dir: null },
                      )
                    }
                    empty={
                      tickets.length === 0
                        ? 'No tickets yet. Add one to watch the copilot triage it and draft a reply.'
                        : filtersOn
                          ? 'No tickets match these filters.'
                          : (EMPTY_LANE[state] ?? 'No tickets.')
                    }
                  />
                ) : (
                  <Board rows={visible} openId={openId} onSelect={select} />
                )}
              </motion.div>
            </AnimatePresence>
          )}
        </div>

        {wide && tickets?.length > 0 && (
          <p className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-soft">
            <span className="flex items-center gap-1.5">
              <span className="kbd">J</span>
              <span className="kbd">K</span>
              move between tickets
            </span>
            <span className="flex items-center gap-1.5">
              <span className="kbd">O</span>
              open the full page
            </span>
            <span className="flex items-center gap-1.5">
              <span className="kbd">Esc</span>
              close the preview
            </span>
          </p>
        )}
      </div>

      <AnimatePresence initial={false}>
        {openId && (
          <motion.div
            key="peek"
            initial={{ width: 0, opacity: 0 }}
            animate={{ width: 'auto', opacity: 1 }}
            exit={{ width: 0, opacity: 0 }}
            transition={{ type: 'spring', stiffness: 320, damping: 34 }}
            className="sticky top-14 h-[calc(100dvh-3.5rem)] shrink-0 overflow-hidden border-l bg-sheet shadow-[-20px_0_40px_-32px_rgb(0_0_0/0.45)]"
          >
            <div className="h-full w-[26rem] xl:w-[28rem]">
              <AnimatePresence mode="popLayout" initial={false}>
                <motion.div
                  key={openId}
                  className="h-full"
                  initial={{ opacity: 0, x: 24 }}
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0, x: -24 }}
                  transition={{ duration: 0.22, ease: EASE }}
                >
                  <TicketPeek id={openId} status={openTicket?.status} onClose={() => update({ open: null })} />
                </motion.div>
              </AnimatePresence>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

function FilterMenu({ label, value, options, onChange }) {
  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger asChild>
        <button
          type="button"
          className={cn(
            'flex h-9 items-center gap-1.5 rounded-md border px-3 text-sm transition-colors hover:border-rule-strong',
            value ? 'border-fern/40 bg-fern-wash text-fern-deep' : 'border-input bg-sheet text-ink',
          )}
        >
          {label}
          {value && <span className="font-semibold">{capitalize(value)}</span>}
          <ChevronDown className="size-4 text-ink-soft" />
        </button>
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align="start"
          sideOffset={6}
          className="pop-in z-50 min-w-44 rounded-lg border bg-sheet p-1 shadow-[var(--shadow-pop)]"
        >
          <DropdownMenu.RadioGroup value={value} onValueChange={onChange}>
            {['', ...options].map((o) => (
              <DropdownMenu.RadioItem
                key={o || 'any'}
                value={o}
                className="flex cursor-pointer items-center gap-2 rounded-sm px-2 py-1.5 text-sm outline-none data-highlighted:bg-fern-wash"
              >
                <span className="grid size-4 place-items-center">
                  <DropdownMenu.ItemIndicator>
                    <Check className="size-4 text-fern-deep" />
                  </DropdownMenu.ItemIndicator>
                </span>
                {o ? capitalize(o) : `Any ${label.toLowerCase()}`}
              </DropdownMenu.RadioItem>
            ))}
          </DropdownMenu.RadioGroup>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  )
}

const COLUMNS = [
  { key: 'id', label: 'ID', className: 'hidden w-32 @4xl:table-cell' },
  { key: 'title', label: 'Ticket', className: '' },
  { key: 'state', label: 'State', sort: 'state', className: 'w-[11.5rem]' },
  { key: 'category', label: 'Category', sort: 'category', className: 'hidden w-28 @2xl:table-cell' },
  { key: 'urgency', label: 'Urgency', sort: 'urgency', className: 'hidden w-24 @xl:table-cell' },
  { key: 'reason', label: 'Escalated because', className: 'hidden w-52 @5xl:table-cell' },
  { key: 'received', label: 'Received', sort: 'received', className: 'hidden w-32 text-right @lg:table-cell' },
]

function TicketTable({ rows, openId, onSelect, sortKey, ascending, onSort, empty }) {
  if (!rows.length) {
    return <p className="tile px-6 py-14 text-center text-ink-soft">{empty}</p>
  }
  return (
    <div className="tile @container overflow-hidden">
      <table className="w-full table-fixed border-collapse text-sm">
        <thead>
          <tr className="border-b bg-canvas/60 text-left text-xs text-ink-soft">
            {COLUMNS.map((c) => (
              <th
                key={c.key}
                scope="col"
                aria-sort={c.sort === sortKey ? (ascending ? 'ascending' : 'descending') : undefined}
                className={cn('h-10 px-4 font-semibold', c.className)}
              >
                {c.sort ? (
                  <button
                    type="button"
                    onClick={() => onSort(c.sort)}
                    className={cn(
                      'inline-flex items-center gap-1 hover:text-ink',
                      c.key === 'received' && 'flex-row-reverse',
                      c.sort === sortKey && 'text-ink',
                    )}
                  >
                    {c.label}
                    {c.sort === sortKey &&
                      (ascending ? <ArrowUp className="size-3.5" /> : <ArrowDown className="size-3.5" />)}
                  </button>
                ) : (
                  c.label
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((t, index) => {
            const selected = t.id === openId
            return (
              <motion.tr
                key={t.id}
                id={`row-${t.id}`}
                layout="position"
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{
                  ...SPRING,
                  opacity: { duration: 0.3, delay: Math.min(index, 12) * 0.035 },
                  y: { duration: 0.4, ease: EASE, delay: Math.min(index, 12) * 0.035 },
                }}
                onClick={() => onSelect(t.id)}
                className={cn(
                  'group cursor-pointer border-b transition-colors last:border-b-0',
                  selected ? 'bg-fern-wash' : 'hover:bg-fern-hover',
                )}
              >
                <td className="hidden px-4 py-3 text-xs text-ink-soft tabular-nums @4xl:table-cell">
                  <span className={cn('relative', selected && 'font-semibold text-fern-deep')}>{t.id}</span>
                </td>
                <td className="relative min-w-0 px-4 py-3">
                  {selected && (
                    <motion.span
                      layoutId="row-marker"
                      transition={SPRING}
                      aria-hidden="true"
                      className="absolute inset-y-1.5 left-0 w-1 rounded-r-full bg-fern"
                    />
                  )}
                  <button
                    type="button"
                    aria-current={selected ? 'true' : undefined}
                    onClick={(e) => {
                      e.stopPropagation()
                      onSelect(t.id)
                    }}
                    className="block w-full min-w-0 text-left outline-none focus-visible:underline"
                  >
                    <span className="block truncate font-semibold text-ink">{t.subject || 'No subject'}</span>
                    <span className="mt-0.5 block truncate font-serif text-[0.875rem] text-ink-soft">{t.preview}</span>
                  </button>
                </td>
                <td className="px-4 py-3">
                  <StatusPill status={t.status} />
                </td>
                <td className="hidden px-4 py-3 @2xl:table-cell">{t.category ? capitalize(t.category) : '–'}</td>
                <td className="hidden px-4 py-3 @xl:table-cell">
                  {t.urgency ? (
                    <span className={t.urgency === 'high' ? 'font-semibold text-oxblood' : undefined}>
                      {capitalize(t.urgency)}
                    </span>
                  ) : (
                    '–'
                  )}
                </td>
                <td className="hidden truncate px-4 py-3 text-ink-soft @5xl:table-cell">{reasonOf(t) ?? ''}</td>
                <td className="hidden px-4 py-3 text-right whitespace-nowrap text-ink-soft @lg:table-cell">
                  <time dateTime={t.created_at} title={fullTime(t.created_at)}>
                    {whenAgo(t.created_at)}
                  </time>
                </td>
              </motion.tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function Board({ rows, openId, onSelect }) {
  const lanes = BOARD_ORDER.map((key) => LANES.find((l) => l.key === key)).filter(
    (l) => l.key !== 'failed' || rows.some((t) => l.match(t.status)),
  )
  return (
    <LayoutGroup id="board">
      <div className="-mx-4 overflow-x-auto px-4 pb-2 md:-mx-8 md:px-8">
        <div className="grid min-w-[56rem] auto-cols-fr grid-flow-col gap-3">
          {lanes.map((lane) => {
            const cards = rows.filter((t) => lane.match(t.status))
            return (
              <motion.section
                key={lane.key}
                aria-label={lane.label}
                initial={{ opacity: 0, y: 16 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.45, ease: EASE, delay: lanes.indexOf(lane) * 0.07 }}
                className="glass-lane flex min-w-0 flex-col rounded-xl p-2"
              >
                <h2 className="flex items-center gap-2 px-2 pt-1 pb-2.5 text-sm font-semibold">
                  <StatusDot tone={lane.tone} />
                  {lane.label}
                  <motion.span
                    key={cards.length}
                    initial={{ scale: 1.5 }}
                    animate={{ scale: 1 }}
                    transition={{ type: 'spring', stiffness: 500, damping: 16 }}
                    className="ml-auto rounded-full bg-sheet px-2 text-xs text-ink-soft tabular-nums"
                  >
                    {cards.length}
                  </motion.span>
                </h2>
                <motion.ul layout className="grid gap-2">
                  {cards.length === 0 && (
                    <li className="rounded-md border border-dashed border-rule-strong px-3 py-6 text-center text-xs text-ink-soft">
                      {EMPTY_LANE[lane.key]}
                    </li>
                  )}
                  <AnimatePresence initial={false} mode="popLayout">
                    {cards.map((t, index) => {
                      const selected = t.id === openId
                      return (
                        <motion.li
                          key={t.id}
                          id={`row-${t.id}`}
                          layoutId={`card-${t.id}`}
                          initial={{ opacity: 0, y: 16, scale: 0.97 }}
                          animate={{ opacity: 1, y: 0, scale: 1 }}
                          exit={{ opacity: 0, scale: 0.95 }}
                          whileHover={{ y: -3 }}
                          transition={{ ...SPRING, opacity: { duration: 0.3, delay: Math.min(index, 8) * 0.05 } }}
                        >
                          <button
                            type="button"
                            aria-current={selected ? 'true' : undefined}
                            onClick={() => onSelect(t.id)}
                            className={cn(
                              'block w-full rounded-lg border bg-sheet p-3 text-left shadow-[var(--shadow-tile)] transition-[border-color,box-shadow]',
                              selected
                                ? 'border-fern shadow-[0_0_0_1px_var(--fern),var(--shadow-lift)]'
                                : 'hover:border-rule-strong hover:shadow-[var(--shadow-lift)]',
                            )}
                          >
                            <span className="flex items-center justify-between gap-2 text-xs text-ink-soft tabular-nums">
                              {t.id}
                              <time dateTime={t.created_at}>{whenAgo(t.created_at)}</time>
                            </span>
                            <span className="mt-1.5 block font-semibold">{t.subject || 'No subject'}</span>
                            <span className="mt-1 line-clamp-2 font-serif text-sm text-ink-soft">{t.preview}</span>
                            <span className="mt-2.5 flex flex-wrap items-center gap-1.5 text-xs">
                              {t.category && (
                                <span className="rounded-sm bg-canvas px-1.5 py-0.5 text-ink">
                                  {capitalize(t.category)}
                                </span>
                              )}
                              {t.urgency === 'high' && (
                                <span className="rounded-sm bg-oxblood-wash px-1.5 py-0.5 font-semibold text-oxblood">
                                  High
                                </span>
                              )}
                              {lane.key === 'escalated' && reasonOf(t) && (
                                <span className="truncate text-ink-soft">{reasonOf(t)}</span>
                              )}
                            </span>
                          </button>
                        </motion.li>
                      )
                    })}
                  </AnimatePresence>
                </motion.ul>
              </motion.section>
            )
          })}
        </div>
      </div>
    </LayoutGroup>
  )
}
