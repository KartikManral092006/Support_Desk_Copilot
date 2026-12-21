import { Moon, PanelLeftClose, PanelLeftOpen, Plus, Search, Sun } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { Tooltip } from 'radix-ui'
import { useEffect, useMemo, useState } from 'react'
import { Link, NavLink, useLocation } from 'react-router'
import { Backdrop } from '@/components/Backdrop'
import { CommandPalette } from '@/components/CommandPalette'
import { HealthStatus } from '@/components/HealthStatus'
import { LogoMark, Wordmark } from '@/components/Logo'
import { SPRING } from '@/lib/motion'
import { NewTicketSheet } from '@/components/NewTicketSheet'
import { Toasts } from '@/components/Toasts'
import { NAV } from '@/lib/nav'
import { needsYou } from '@/lib/queue'
import { ShellContext } from '@/lib/shell-context'
import { useTheme } from '@/lib/theme'
import { useTickets } from '@/lib/tickets-context'
import { isMac } from '@/lib/use-media'
import { cn } from '@/lib/utils'

const RAIL_KEY = 'support-desk.rail'

export function AppShell({ children }) {
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem(RAIL_KEY) === 'collapsed')
  const [paletteOpen, setPaletteOpen] = useState(false)
  const [composing, setComposing] = useState(false)

  useEffect(() => {
    localStorage.setItem(RAIL_KEY, collapsed ? 'collapsed' : 'open')
  }, [collapsed])

  useEffect(() => {
    const onKey = (event) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setPaletteOpen((open) => !open)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const shell = useMemo(
    () => ({ openPalette: () => setPaletteOpen(true), openNewTicket: () => setComposing(true) }),
    [],
  )

  return (
    <ShellContext.Provider value={shell}>
      <Tooltip.Provider delayDuration={250}>
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-sheet focus:px-3 focus:py-2"
        >
          Skip to content
        </a>
        <Backdrop />
        <div className="flex min-h-dvh">
          <Rail collapsed={collapsed} onToggle={() => setCollapsed((c) => !c)} onNew={shell.openNewTicket} />
          <div className="flex min-w-0 flex-1 flex-col">
            <TopBar onSearch={shell.openPalette} onNew={shell.openNewTicket} />
            <main id="main" className="flex min-w-0 flex-1 flex-col">
              {children}
            </main>
          </div>
        </div>
        <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} />
        <NewTicketSheet open={composing} onOpenChange={setComposing} />
        <Toasts />
      </Tooltip.Provider>
    </ShellContext.Provider>
  )
}

function RailTip({ show, label, children }) {
  if (!show) return children
  return (
    <Tooltip.Root>
      <Tooltip.Trigger asChild>{children}</Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content
          side="right"
          sideOffset={10}
          className="pop-in z-50 rounded-md bg-ink px-2.5 py-1.5 text-xs font-semibold text-sheet"
        >
          {label}
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  )
}

function Rail({ collapsed, onToggle, onNew }) {
  const { pathname } = useLocation()
  const { tickets } = useTickets()
  const waiting = tickets?.filter(needsYou).length ?? 0

  return (
    <motion.aside
      aria-label="Main"
      initial={false}
      animate={{ width: collapsed ? 64 : 240 }}
      transition={SPRING}
      className="sticky top-0 hidden h-dvh shrink-0 flex-col overflow-hidden bg-rail text-rail-ink md:flex"
      style={{ backgroundImage: 'linear-gradient(180deg, transparent 0%, rgb(0 0 0 / 0.22) 100%)' }}
    >
      <span
        aria-hidden="true"
        className="aurora pointer-events-none absolute -top-28 -left-20 size-72 rounded-full bg-fern-bright/15 blur-3xl"
      />
      <span
        aria-hidden="true"
        className="aurora pointer-events-none absolute -bottom-32 -right-24 size-64 rounded-full bg-ochre-bright/10 blur-3xl [animation-delay:-7s]"
      />

      <Link to="/" className={cn('relative flex h-16 shrink-0 items-center', collapsed ? 'justify-center' : 'px-4')}>
        <Wordmark collapsed={collapsed} />
        {collapsed && <span className="sr-only">Fernleaf support desk</span>}
      </Link>

      <div className={cn('relative pt-2 pb-4', collapsed ? 'px-3' : 'px-4')}>
        <RailTip show={collapsed} label="New ticket">
          <motion.button
            type="button"
            onClick={onNew}
            whileHover={{ y: -1 }}
            whileTap={{ scale: 0.97 }}
            className={cn(
              'group relative flex h-10 w-full items-center gap-2 overflow-hidden rounded-lg bg-fern-bright text-sm font-semibold text-rail shadow-[0_8px_20px_-10px_rgb(143_201_163/0.8)]',
              collapsed ? 'justify-center' : 'px-3',
            )}
          >
            <span
              aria-hidden="true"
              className="sweep pointer-events-none absolute inset-0 bg-[linear-gradient(100deg,transparent_30%,rgb(255_255_255/0.55)_50%,transparent_70%)] opacity-0 transition-opacity group-hover:opacity-100"
            />
            <Plus
              className="relative size-4 transition-transform duration-300 group-hover:rotate-90"
              strokeWidth={2.5}
            />
            {collapsed ? <span className="sr-only">New ticket</span> : <span className="relative">New ticket</span>}
          </motion.button>
        </RailTip>
      </div>

      <nav className="relative grid gap-1 px-3">
        {NAV.map(({ to, label, icon: Icon, end }) => {
          const active = end ? pathname === to : pathname === to || pathname.startsWith(`${to}/`)
          return (
            <RailTip
              key={to}
              show={collapsed}
              label={waiting && to === '/tickets' ? `${label}, ${waiting} need you` : label}
            >
              <Link
                to={to}
                aria-current={active ? 'page' : undefined}
                className={cn(
                  'group relative flex h-10 items-center gap-3 rounded-lg text-sm transition-colors',
                  collapsed ? 'justify-center' : 'px-3',
                  active ? 'font-semibold text-white' : 'text-rail-soft hover:bg-rail-hover hover:text-rail-ink',
                )}
              >
                {active && (
                  <>
                    <motion.span
                      layoutId="rail-active"
                      transition={SPRING}
                      className="absolute inset-0 rounded-lg bg-rail-active shadow-[inset_0_0_0_1px_rgb(143_201_163/0.14)]"
                    />
                    <motion.span
                      layoutId="rail-bar"
                      transition={SPRING}
                      className="absolute top-2 bottom-2 -left-3 w-1 rounded-r-full bg-fern-bright shadow-[0_0_12px_rgb(143_201_163/0.8)]"
                    />
                  </>
                )}
                <Icon className="relative size-[1.125rem] shrink-0 transition-transform duration-300 group-hover:scale-110" />
                {collapsed ? (
                  <span className="sr-only">{label}</span>
                ) : (
                  <span className="relative flex-1">{label}</span>
                )}
                {to === '/tickets' && waiting > 0 && (
                  <motion.span
                    key={waiting}
                    initial={{ scale: 1.6 }}
                    animate={{ scale: 1 }}
                    transition={{ type: 'spring', stiffness: 500, damping: 15 }}
                    className={cn(
                      'relative grid h-5 min-w-5 place-items-center rounded-full bg-ochre-bright px-1.5 text-[0.6875rem] font-bold text-rail tabular-nums',
                      collapsed && 'absolute top-1 right-1 h-4 min-w-4 px-1 text-[0.625rem]',
                    )}
                  >
                    {waiting}
                    <span className="sr-only"> need you</span>
                  </motion.span>
                )}
              </Link>
            </RailTip>
          )
        })}
      </nav>

      <div className={cn('relative mt-auto grid gap-3 pb-4', collapsed ? 'px-3' : 'px-4')}>
        {!collapsed && (
          <p className="flex items-center gap-1.5 text-xs whitespace-nowrap text-rail-soft">
            <span className="kbd border-rail-active bg-rail-hover text-rail-ink">{isMac ? '⌘' : 'Ctrl'}</span>
            <span className="kbd border-rail-active bg-rail-hover text-rail-ink">K</span>
            to search anywhere
          </p>
        )}
        <RailTip show={collapsed} label="Expand menu">
          <button
            type="button"
            onClick={onToggle}
            aria-expanded={!collapsed}
            className={cn(
              'flex h-9 items-center gap-2 rounded-lg text-sm whitespace-nowrap text-rail-soft transition-colors hover:bg-rail-hover hover:text-rail-ink',
              collapsed ? 'justify-center' : 'px-3',
            )}
          >
            {collapsed ? <PanelLeftOpen className="size-[1.125rem]" /> : <PanelLeftClose className="size-[1.125rem]" />}
            {collapsed ? <span className="sr-only">Expand menu</span> : 'Collapse menu'}
          </button>
        </RailTip>
      </div>
    </motion.aside>
  )
}

function crumbs(pathname) {
  const ticket = pathname.match(/^\/tickets\/([^/]+)/)
  if (ticket) return [{ label: 'Tickets', to: '/tickets' }, { label: decodeURIComponent(ticket[1]) }]
  const page = NAV.find((n) => (n.end ? pathname === n.to : pathname.startsWith(n.to)))
  return page ? [{ label: page.label }] : []
}

function ThemeToggle() {
  const { theme, toggle } = useTheme()
  const dark = theme === 'dark'
  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={dark ? 'Switch to the light theme' : 'Switch to the dark theme'}
      className="relative grid size-9 shrink-0 place-items-center overflow-hidden rounded-lg border bg-sheet text-ink-soft transition-colors hover:border-rule-strong hover:text-ink"
    >
      <AnimatePresence mode="wait" initial={false}>
        <motion.span
          key={theme}
          initial={{ y: 16, rotate: -90, opacity: 0 }}
          animate={{ y: 0, rotate: 0, opacity: 1 }}
          exit={{ y: -16, rotate: 90, opacity: 0 }}
          transition={{ duration: 0.25, ease: [0.16, 1, 0.3, 1] }}
        >
          {dark ? <Moon className="size-4" /> : <Sun className="size-4" />}
        </motion.span>
      </AnimatePresence>
    </button>
  )
}

function TopBar({ onSearch, onNew }) {
  const { pathname } = useLocation()
  const trail = crumbs(pathname)

  return (
    <header className="sticky top-0 z-30 border-b bg-sheet/80 backdrop-blur-xl backdrop-saturate-150">
      <div className="flex h-14 items-center gap-3 px-4 md:gap-4 md:px-6">
        <Link to="/" className="md:hidden" aria-label="Fernleaf support desk">
          <LogoMark size={32} />
        </Link>

        <nav aria-label="Breadcrumb" className="hidden min-w-0 sm:block">
          <AnimatePresence mode="popLayout" initial={false}>
            <motion.ol
              key={pathname}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.2 }}
              className="flex items-center gap-2 text-sm"
            >
              {trail.map((c, i) => (
                <li key={c.label} className="flex min-w-0 items-center gap-2">
                  {i > 0 && (
                    <span aria-hidden="true" className="text-rule-strong">
                      /
                    </span>
                  )}
                  {c.to ? (
                    <Link to={c.to} className="text-ink-soft hover:text-ink hover:underline hover:underline-offset-4">
                      {c.label}
                    </Link>
                  ) : (
                    <span aria-current="page" className="truncate font-semibold text-ink">
                      {c.label}
                    </span>
                  )}
                </li>
              ))}
            </motion.ol>
          </AnimatePresence>
        </nav>

        <button
          type="button"
          onClick={onSearch}
          className="group ml-auto flex h-9 min-w-0 flex-1 items-center sm:w-full sm:max-w-sm sm:flex-none gap-2 rounded-lg border bg-canvas/70 px-3 text-sm text-ink-soft transition-[border-color,background-color,box-shadow] hover:border-rule-strong hover:bg-sheet hover:shadow-[var(--shadow-tile)] lg:max-w-md"
        >
          <Search className="size-4 shrink-0 transition-transform group-hover:scale-110" />
          <span className="truncate">Search tickets or go to a page</span>
          <span className="ml-auto hidden shrink-0 gap-1 sm:flex">
            <span className="kbd">{isMac ? '⌘' : 'Ctrl'}</span>
            <span className="kbd">K</span>
          </span>
        </button>

        <button
          type="button"
          onClick={onNew}
          className="grid size-9 shrink-0 place-items-center rounded-lg bg-fern text-on-fern md:hidden"
        >
          <Plus className="size-4" strokeWidth={2.5} />
          <span className="sr-only">New ticket</span>
        </button>

        <ThemeToggle />

        <div className="hidden shrink-0 xl:block">
          <HealthStatus />
        </div>
      </div>

      <nav aria-label="Pages" className="flex gap-1 overflow-x-auto border-t px-3 md:hidden">
        {NAV.map(({ to, label, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              cn(
                '-mb-px border-b-2 px-3 py-2.5 text-sm whitespace-nowrap',
                isActive ? 'border-fern font-semibold text-ink' : 'border-transparent text-ink-soft',
              )
            }
          >
            {label}
          </NavLink>
        ))}
      </nav>
    </header>
  )
}
