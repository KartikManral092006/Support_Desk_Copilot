import { Headset, Inbox, PenLine, Plus, Search, ShieldCheck, Signpost, UserCheck } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'
import { Link } from 'react-router'
import { EASE } from '@/lib/motion'
import { ACTIVE } from '@/lib/labels'
import { byNeed, needsYou, plural } from '@/lib/queue'
import { cn } from '@/lib/utils'
import { FluidCanvas } from '@/components/FluidCanvas'

const W = 600
const H = 230
const Y = 92
const LANE = 186

const NODES = [
  { key: 'new', x: 34, y: Y, label: 'New ticket', icon: Inbox },
  { key: 'triage', x: 150, y: Y, label: 'Triage', icon: Signpost, agent: true },
  { key: 'search', x: 260, y: Y, label: 'Search', icon: Search, agent: true },
  { key: 'draft', x: 370, y: Y, label: 'Draft', icon: PenLine, agent: true },
  { key: 'check', x: 480, y: Y, label: 'Check', icon: ShieldCheck, agent: true },
  { key: 'you', x: 568, y: Y, label: 'You review', icon: UserCheck, end: 'review' },
  { key: 'person', x: 568, y: LANE, label: 'A person answers', icon: Headset, end: 'escalated' },
]

const MAIN = `M34 ${Y} L568 ${Y}`
const ESCALATE = `M150 ${Y + 40} C150 ${LANE - 18} 160 ${LANE} 190 ${LANE} L568 ${LANE}`
const ESCALATE_FULL = `M34 ${Y} L150 ${Y} L150 ${Y + 40} C150 ${LANE - 18} 160 ${LANE} 190 ${LANE} L568 ${LANE}`

function greeting() {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  if (hour < 18) return 'Good afternoon'
  return 'Good evening'
}

function headline(tickets) {
  const review = tickets.filter((t) => t.status === 'awaiting_human').length
  const escalated = tickets.filter((t) => t.status === 'escalated').length
  const working = tickets.filter((t) => ACTIVE.has(t.status)).length
  if (review) return `${plural(review, 'draft')} ${review === 1 ? 'is' : 'are'} waiting for your review`
  if (escalated) return `${plural(escalated, 'escalated ticket')} ${escalated === 1 ? 'needs' : 'need'} a reply`
  if (working) return `The copilot is working on ${plural(working, 'ticket')}`
  return 'You are all caught up'
}

function Particle({ path, begin, dur, color, r = 3.5 }) {
  return (
    <circle r={r} fill={color} filter="url(#hero-glow)" opacity="0">
      <animateMotion
        dur={`${dur}s`}
        begin={`${begin}s`}
        repeatCount="indefinite"
        path={path}
        keyPoints="0;1"
        keyTimes="0;1"
        calcMode="spline"
        keySplines="0.45 0 0.25 1"
      />
      <animate
        attributeName="opacity"
        values="0;1;1;0"
        keyTimes="0;0.08;0.9;1"
        dur={`${dur}s`}
        begin={`${begin}s`}
        repeatCount="indefinite"
      />
    </circle>
  )
}

export function PipelineHero({ tickets, onNew }) {
  const reduce = useReducedMotion()
  const list = tickets ?? []
  const next = list.filter(needsYou).sort(byNeed)[0]
  const working = list.some((t) => ACTIVE.has(t.status))
  const counts = {
    review: list.filter((t) => t.status === 'awaiting_human').length,
    escalated: list.filter((t) => t.status === 'escalated').length,
  }
  const words = (tickets ? headline(list) : 'Loading the queue').split(' ')

  return (
    <section
      aria-label="Queue at a glance"
      className="relative isolate overflow-hidden rounded-2xl border border-white/5 bg-[#10241f] text-rail-ink shadow-[var(--shadow-lift)]"
    >
      <div aria-hidden="true" className="absolute inset-0 -z-10">
        <div className="absolute inset-0 bg-[radial-gradient(120%_120%_at_0%_0%,#2b5a49_0%,#16302a_45%,#0c1d18_100%)]" />
        <FluidCanvas className="absolute inset-0 size-full" />
        <div className="absolute inset-0 bg-[linear-gradient(90deg,rgb(10_25_21/0.55),rgb(10_25_21/0.15)_55%,transparent)]" />
      </div>

      <div className="grid items-center gap-8 p-6 md:p-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-6">
        <div>
          <motion.p
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, ease: EASE }}
            className="text-sm text-rail-soft"
          >
            {greeting()}
          </motion.p>
          <h1 className="mt-2 text-3xl leading-tight font-semibold tracking-tight text-white md:text-[2.5rem]">
            {words.map((word, i) => (
              <motion.span
                key={`${word}-${i}`}
                className="mr-[0.25em] inline-block"
                initial={{ opacity: 0, y: 18, filter: 'blur(8px)' }}
                animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
                transition={{ duration: 0.6, ease: EASE, delay: 0.08 + i * 0.06 }}
              >
                {word}
              </motion.span>
            ))}
          </h1>
          <motion.p
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.5, duration: 0.6 }}
            className="mt-3 max-w-[46ch] text-rail-soft"
          >
            {tickets
              ? `${plural(list.length, 'ticket')} on the desk. The copilot triages each one, searches the help articles, drafts a reply and checks it before a person decides.`
              : ' '}
          </motion.p>
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.65, duration: 0.5, ease: EASE }}
            className="mt-6 flex flex-wrap gap-3"
          >
            <motion.span whileHover={{ y: -2 }} whileTap={{ scale: 0.97 }}>
              <Link
                to={next ? `/tickets/${next.id}` : '/tickets'}
                className="inline-flex h-10 items-center gap-2 rounded-lg bg-fern-bright px-4 text-sm font-semibold text-rail shadow-[0_10px_30px_-10px_rgb(143_201_163/0.8)] transition-colors hover:bg-white"
              >
                {next
                  ? next.status === 'escalated'
                    ? 'Answer the next ticket'
                    : 'Review the next draft'
                  : 'Open the ticket list'}
              </Link>
            </motion.span>
            <motion.button
              type="button"
              onClick={onNew}
              whileHover={{ y: -2 }}
              whileTap={{ scale: 0.97 }}
              className="inline-flex h-10 items-center gap-2 rounded-lg border border-white/15 bg-white/5 px-4 text-sm font-semibold text-rail-ink backdrop-blur transition-colors hover:bg-white/10"
            >
              <Plus className="size-4" strokeWidth={2.5} />
              New ticket
            </motion.button>
          </motion.div>
        </div>

        <div className="relative hidden aspect-[600/230] w-full md:block" aria-hidden="true">
          <svg viewBox={`0 0 ${W} ${H}`} className="absolute inset-0 size-full overflow-visible">
            <defs>
              <filter id="hero-glow" x="-200%" y="-200%" width="500%" height="500%">
                <feGaussianBlur stdDeviation="3" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
              <linearGradient id="hero-line" gradientUnits="userSpaceOnUse" x1="34" y1="0" x2="568" y2="0">
                <stop offset="0" stopColor="#8fc9a3" stopOpacity="0.15" />
                <stop offset="0.5" stopColor="#8fc9a3" stopOpacity="0.6" />
                <stop offset="1" stopColor="#8fc9a3" stopOpacity="0.9" />
              </linearGradient>
            </defs>
            <motion.path
              d={MAIN}
              stroke="url(#hero-line)"
              strokeWidth="2"
              fill="none"
              initial={reduce ? false : { pathLength: 0 }}
              animate={{ pathLength: 1 }}
              transition={{ duration: 1.2, ease: EASE, delay: 0.2 }}
            />
            <motion.path
              d={ESCALATE}
              stroke="#e6be5f"
              strokeOpacity="0.55"
              strokeWidth="2"
              strokeDasharray="5 6"
              fill="none"
              initial={reduce ? false : { pathLength: 0 }}
              animate={{ pathLength: 1 }}
              transition={{ duration: 1.1, ease: EASE, delay: 0.7 }}
            />
            {[260, 370, 480].map((x, i) => (
              <motion.line
                key={x}
                x1={x}
                x2={x}
                y1={Y + 40}
                y2={LANE}
                stroke="#e6be5f"
                strokeOpacity="0.28"
                strokeWidth="1.5"
                strokeDasharray="3 5"
                initial={reduce ? false : { pathLength: 0 }}
                animate={{ pathLength: 1 }}
                transition={{ duration: 0.6, delay: 1 + i * 0.12 }}
              />
            ))}
            {!reduce && (
              <g>
                <Particle path={MAIN} begin={1.4} dur={5.2} color="#bfe8cd" />
                <Particle path={MAIN} begin={2.7} dur={5.2} color="#bfe8cd" r={3} />
                <Particle path={MAIN} begin={4.0} dur={5.2} color="#bfe8cd" r={4} />
                <Particle path={MAIN} begin={5.3} dur={5.2} color="#bfe8cd" r={3} />
                <Particle path={ESCALATE_FULL} begin={3.3} dur={6.4} color="#f0c867" />
                {working && <Particle path={MAIN} begin={1.9} dur={2.6} color="#ffffff" r={2.5} />}
              </g>
            )}
          </svg>

          {NODES.map((n, i) => {
            const Icon = n.icon
            const count = n.end ? counts[n.end] : null
            return (
              <motion.div
                key={n.key}
                className="absolute flex -translate-x-1/2 -translate-y-1/2 flex-col items-center"
                style={{ left: `${(n.x / W) * 100}%`, top: `${(n.y / H) * 100}%` }}
                initial={reduce ? false : { opacity: 0, scale: 0.6 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ type: 'spring', stiffness: 380, damping: 20, delay: 0.3 + i * 0.09 }}
              >
                <span
                  className={cn(
                    'relative grid size-11 place-items-center rounded-xl ring-1 backdrop-blur-md',
                    n.end === 'review' &&
                      'bg-fern-bright text-rail ring-white/40 shadow-[0_0_28px_rgb(143_201_163/0.55)]',
                    n.end === 'escalated' && 'bg-[#e6be5f]/15 text-[#f0c867] ring-[#e6be5f]/45',
                    !n.end && 'bg-white/[0.07] text-rail-ink ring-white/15',
                  )}
                >
                  {n.agent && working && (
                    <span className="absolute inset-0 animate-ping rounded-xl ring-2 ring-fern-bright/50 [animation-duration:2.2s]" />
                  )}
                  <Icon className="size-5" />
                  {count > 0 && (
                    <motion.span
                      key={count}
                      initial={{ scale: 0 }}
                      animate={{ scale: 1 }}
                      transition={{ type: 'spring', stiffness: 500, damping: 14, delay: 1.2 }}
                      className={cn(
                        'absolute -top-2 -right-2 grid h-5 min-w-5 place-items-center rounded-full px-1 text-[0.6875rem] font-bold tabular-nums',
                        n.end === 'review' ? 'bg-ochre-bright text-rail' : 'bg-[#f0c867] text-rail',
                      )}
                    >
                      {count}
                    </motion.span>
                  )}
                </span>
                <span className="mt-2 text-xs font-semibold whitespace-nowrap text-rail-soft">{n.label}</span>
              </motion.div>
            )
          })}
        </div>
      </div>
    </section>
  )
}
