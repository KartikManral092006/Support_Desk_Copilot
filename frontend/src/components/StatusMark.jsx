import { motion, useReducedMotion } from 'motion/react'
import { STATUS } from '@/lib/labels'
import { cn } from '@/lib/utils'

const DOT = {
  quiet: 'border border-ink-soft bg-transparent',
  live: 'bg-fern',
  review: 'bg-ochre',
  alert: 'bg-oxblood',
  done: 'border-2 border-fern bg-transparent',
}

export function StatusDot({ tone, className }) {
  const reduce = useReducedMotion()
  const dot = cn('inline-block size-2.5 shrink-0 rounded-full', DOT[tone], className)
  if (tone !== 'live' || reduce) return <span aria-hidden="true" className={dot} />
  return (
    <motion.span
      aria-hidden="true"
      className={dot}
      animate={{ opacity: [1, 0.35, 1] }}
      transition={{ duration: 1.6, repeat: Infinity, ease: 'easeInOut' }}
    />
  )
}

export function StatusMark({ status, className }) {
  const info = STATUS[status] ?? { label: status, tone: 'quiet' }
  return (
    <span className={cn('inline-flex items-center gap-2 text-sm', className)}>
      <StatusDot tone={info.tone} />
      <span className={info.tone === 'alert' ? 'text-oxblood' : undefined}>{info.label}</span>
    </span>
  )
}
