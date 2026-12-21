import { useEffect, useState } from 'react'
import { StatusDot } from '@/components/StatusMark'
import { api } from '@/lib/api'

const CHECK_EVERY_MS = 30000

export function HealthStatus() {
  const [health, setHealth] = useState(null)

  useEffect(() => {
    let alive = true
    const check = () =>
      api
        .health()
        .then((h) => alive && setHealth(h))
        .catch(() => alive && setHealth({ api: 'down' }))
    check()
    const timer = setInterval(check, CHECK_EVERY_MS)
    return () => {
      alive = false
      clearInterval(timer)
    }
  }, [])

  if (!health) return null

  if (health.api === 'down') {
    return (
      <p className="flex items-center gap-2 text-sm text-oxblood">
        <StatusDot tone="alert" />
        API not running
      </p>
    )
  }

  const model = health.model.split('/').slice(1).join('/') || health.model
  const ollamaOk = health.ollama === 'ok'
  return (
    <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-ink-soft">
      <span>
        Model <span className="font-semibold text-ink">{model}</span>
      </span>
      <span className={ollamaOk ? 'flex items-center gap-2' : 'flex items-center gap-2 text-oxblood'}>
        <StatusDot tone={ollamaOk ? 'done' : 'alert'} />
        {ollamaOk ? 'Ollama connected' : 'Ollama not reachable'}
      </span>
    </p>
  )
}
