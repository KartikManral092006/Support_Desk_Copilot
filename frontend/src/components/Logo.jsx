import { motion, useReducedMotion } from 'motion/react'
import { useId } from 'react'
import { FIDDLEHEAD } from '@/lib/logo-path'

export function LogoMark({ size = 32, draw = true, className }) {
  const id = useId()
  const reduce = useReducedMotion()
  const animate = draw && !reduce
  return (
    <svg viewBox="0 0 100 100" width={size} height={size} className={className} aria-hidden="true">
      <defs>
        <linearGradient id={`${id}-bg`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#4a8a64" />
          <stop offset="1" stopColor="#1a3a31" />
        </linearGradient>
        <radialGradient id={`${id}-glow`} cx="0.3" cy="0.15" r="0.9">
          <stop offset="0" stopColor="#ffffff" stopOpacity="0.28" />
          <stop offset="0.6" stopColor="#ffffff" stopOpacity="0" />
        </radialGradient>
      </defs>
      <rect width="100" height="100" rx="26" fill={`url(#${id}-bg)`} />
      <rect width="100" height="100" rx="26" fill={`url(#${id}-glow)`} />
      <rect
        x="1"
        y="1"
        width="98"
        height="98"
        rx="25"
        fill="none"
        stroke="#ffffff"
        strokeOpacity="0.14"
        strokeWidth="2"
      />
      <g transform="translate(50 50) scale(0.8) translate(-54.5 -51.5)">
        <motion.path
          d={FIDDLEHEAD}
          fill="none"
          stroke="#d8f0e0"
          strokeWidth="8.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          initial={animate ? { pathLength: 0, pathOffset: 1 } : false}
          animate={{ pathLength: 1, pathOffset: 0 }}
          transition={{ duration: 1.4, ease: [0.65, 0, 0.35, 1], delay: 0.15 }}
        />
        <motion.circle
          cx="56"
          cy="38"
          r="5"
          fill="#f0be55"
          initial={animate ? { scale: 0, opacity: 0 } : false}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ type: 'spring', stiffness: 420, damping: 14, delay: 1.45 }}
          style={{ transformOrigin: '56px 38px', transformBox: 'view-box' }}
        />
      </g>
    </svg>
  )
}

export function Wordmark({ collapsed = false, tone = 'rail' }) {
  return (
    <span className="flex items-center gap-2.5">
      <LogoMark size={34} className="shrink-0 drop-shadow-[0_4px_10px_rgb(0_0_0/0.25)]" />
      {!collapsed && (
        <span className="leading-tight whitespace-nowrap">
          <span
            className={
              tone === 'rail'
                ? 'block font-serif text-[1.0625rem] font-semibold tracking-tight text-rail-ink'
                : 'block font-serif text-[1.0625rem] font-semibold tracking-tight text-ink'
            }
          >
            Fernleaf
          </span>
          <span className={tone === 'rail' ? 'block text-xs text-rail-soft' : 'block text-xs text-ink-soft'}>
            Support desk
          </span>
        </span>
      )}
    </span>
  )
}
