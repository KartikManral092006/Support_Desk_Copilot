import { CornerDownLeft, Plus, Search } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { Dialog } from 'radix-ui'
import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router'
import { StatusDot } from '@/components/StatusMark'
import { STATUS } from '@/lib/labels'
import { NAV } from '@/lib/nav'
import { useShell } from '@/lib/shell-context'
import { useTickets } from '@/lib/tickets-context'

const SHORTCUTS = [
  { label: 'Tickets ready for review', to: '/tickets?state=review' },
  { label: 'Escalated tickets', to: '/tickets?state=escalated' },
  { label: 'Ticket board', to: '/tickets?view=board' },
]

export function CommandPalette({ open, onOpenChange }) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <AnimatePresence>
        {open && (
          <Dialog.Portal forceMount>
            <Dialog.Overlay asChild forceMount>
              <motion.div
                className="fixed inset-0 z-40 bg-ink/30 backdrop-blur-[2px]"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 0.18 }}
              />
            </Dialog.Overlay>
            <Dialog.Content asChild forceMount aria-describedby={undefined}>
              <motion.div
                initial={{ opacity: 0, scale: 0.94, y: -12 }}
                animate={{ opacity: 1, scale: 1, y: 0 }}
                exit={{ opacity: 0, scale: 0.97, y: -6, transition: { duration: 0.14 } }}
                transition={{ type: 'spring', stiffness: 460, damping: 32 }}
                className="fixed top-[12vh] left-1/2 z-50 w-[min(38rem,calc(100vw-2rem))] -translate-x-1/2 overflow-hidden rounded-xl border bg-sheet shadow-[var(--shadow-pop)]"
              >
                <Dialog.Title className="sr-only">Search tickets or go to a page</Dialog.Title>
                <Palette onClose={() => onOpenChange(false)} />
              </motion.div>
            </Dialog.Content>
          </Dialog.Portal>
        )}
      </AnimatePresence>
    </Dialog.Root>
  )
}

function Palette({ onClose }) {
  const navigate = useNavigate()
  const { tickets } = useTickets()
  const { openNewTicket } = useShell()
  const [query, setQuery] = useState('')
  const [active, setActive] = useState(0)

  const groups = useMemo(() => {
    const q = query.trim().toLowerCase()
    const hit = (text) => !q || text.toLowerCase().includes(q)
    const actions = [
      { id: 'new', label: 'New ticket', icon: Plus, run: openNewTicket },
      ...NAV.map((n) => ({ id: n.to, label: `Go to ${n.label}`, icon: n.icon, run: () => navigate(n.to) })),
      ...SHORTCUTS.map((s) => ({ id: s.to, label: s.label, icon: Search, run: () => navigate(s.to) })),
    ].filter((a) => hit(a.label))
    const found = (tickets ?? [])
      .filter((t) => hit(`${t.id} ${t.subject} ${t.preview}`))
      .slice(0, q ? 12 : 5)
      .map((t) => ({ id: t.id, label: t.subject || 'No subject', ticket: t, run: () => navigate(`/tickets/${t.id}`) }))
    return [
      { name: q ? 'Matching tickets' : 'Recent tickets', items: found },
      { name: 'Actions', items: actions },
    ].filter((g) => g.items.length)
  }, [query, tickets, navigate, openNewTicket])

  const flat = groups.flatMap((g) => g.items)
  const current = Math.min(active, Math.max(flat.length - 1, 0))

  const choose = (item) => {
    onClose()
    item.run()
  }

  const onKeyDown = (event) => {
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setActive((current + 1) % Math.max(flat.length, 1))
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      setActive((current - 1 + flat.length) % Math.max(flat.length, 1))
    } else if (event.key === 'Enter' && flat[current]) {
      event.preventDefault()
      choose(flat[current])
    }
  }

  let index = -1
  return (
    <>
      <div className="flex items-center gap-3 border-b px-4">
        <Search className="size-4 shrink-0 text-ink-soft" />
        <input
          autoFocus
          role="combobox"
          aria-expanded="true"
          aria-controls="palette-list"
          aria-activedescendant={flat[current] ? `palette-${current}` : undefined}
          aria-label="Search tickets or go to a page"
          placeholder="Search tickets by subject, text or ID"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value)
            setActive(0)
          }}
          onKeyDown={onKeyDown}
          className="h-13 min-w-0 flex-1 bg-transparent text-base outline-none placeholder:text-ink-soft"
        />
        <span className="kbd">Esc</span>
      </div>

      <div
        id="palette-list"
        role="listbox"
        aria-label="Results"
        className="max-h-[min(26rem,60vh)] overflow-y-auto p-2"
      >
        {flat.length === 0 && <p className="px-3 py-8 text-center text-sm text-ink-soft">Nothing matches “{query}”.</p>}
        {groups.map((group) => (
          <div key={group.name} role="group" aria-label={group.name} className="pb-1">
            <p className="px-3 pt-2 pb-1 text-xs font-semibold text-ink-soft">{group.name}</p>
            {group.items.map((item) => {
              index += 1
              const i = index
              const Icon = item.icon
              const selected = i === current
              return (
                <div
                  key={item.id}
                  id={`palette-${i}`}
                  role="option"
                  aria-selected={selected}
                  onMouseMove={() => setActive(i)}
                  onClick={() => choose(item)}
                  className="relative flex cursor-pointer items-center gap-3 rounded-lg px-3 py-2 text-sm text-ink"
                >
                  {selected && (
                    <motion.span
                      layoutId="palette-highlight"
                      transition={{ type: 'spring', stiffness: 600, damping: 40 }}
                      className="absolute inset-0 rounded-lg bg-fern-wash"
                    />
                  )}
                  {item.ticket ? (
                    <StatusDot tone={STATUS[item.ticket.status]?.tone ?? 'quiet'} className="relative" />
                  ) : (
                    <Icon className="relative size-4 shrink-0 text-ink-soft" />
                  )}
                  <span className="relative min-w-0 flex-1 truncate">
                    {item.label}
                    {item.ticket && <span className="ml-2 font-serif text-ink-soft">{item.ticket.preview}</span>}
                  </span>
                  {item.ticket && (
                    <span className="relative shrink-0 text-xs text-ink-soft tabular-nums">{item.ticket.id}</span>
                  )}
                  {selected && <CornerDownLeft className="relative size-3.5 shrink-0 text-ink-soft" />}
                </div>
              )
            })}
          </div>
        ))}
      </div>
    </>
  )
}
