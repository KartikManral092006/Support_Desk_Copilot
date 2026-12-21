import { useCallback, useState } from 'react'
import { flushSync } from 'react-dom'

const KEY = 'support-desk.theme'

function initial() {
  return document.documentElement.classList.contains('dark') ? 'dark' : 'light'
}

function apply(theme) {
  const dark = theme === 'dark'
  document.documentElement.classList.toggle('dark', dark)
  document.querySelector('meta[name=theme-color]')?.setAttribute('content', dark ? '#0e1714' : '#f2f4f3')
}

export function useTheme() {
  const [theme, setTheme] = useState(initial)

  const toggle = useCallback(
    (event) => {
      const next = theme === 'dark' ? 'light' : 'dark'
      const commit = () => {
        localStorage.setItem(KEY, next)
        apply(next)
        setTheme(next)
      }
      const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
      if (!document.startViewTransition || reduce) {
        commit()
        return
      }
      const x = event?.clientX ?? window.innerWidth - 40
      const y = event?.clientY ?? 28
      const radius = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y))
      const transition = document.startViewTransition(() => flushSync(commit))
      transition.ready.then(() => {
        document.documentElement.animate(
          { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
          { duration: 600, easing: 'cubic-bezier(0.65, 0, 0.35, 1)', pseudoElement: '::view-transition-new(root)' },
        )
      })
    },
    [theme],
  )

  return { theme, toggle }
}
