import { animate, motion, useMotionValue, useReducedMotion, useTransform } from 'motion/react'
import { useEffect } from 'react'
import { EASE } from '@/lib/motion'

export function AnimatedNumber({ value, format = (n) => Math.round(n).toLocaleString('en'), className }) {
  const reduce = useReducedMotion()
  const count = useMotionValue(reduce ? value : 0)
  const text = useTransform(count, (n) => format(n))

  useEffect(() => {
    if (reduce) {
      count.set(value)
      return undefined
    }
    const controls = animate(count, value, { duration: 1.1, ease: EASE })
    return () => controls.stop()
  }, [value, reduce, count])

  return <motion.span className={className}>{text}</motion.span>
}
