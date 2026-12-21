export const EASE = [0.16, 1, 0.3, 1]

export const SPRING = { type: 'spring', stiffness: 380, damping: 32, mass: 0.8 }

export const group = (stagger = 0.06, delay = 0) => ({
  hidden: {},
  show: { transition: { staggerChildren: stagger, delayChildren: delay } },
})

export const rise = {
  hidden: { opacity: 0, y: 14, scale: 0.985 },
  show: { opacity: 1, y: 0, scale: 1, transition: { duration: 0.55, ease: EASE } },
}
