import { StatusDot } from '@/components/StatusMark'
import { useHealth } from '@/lib/health-context'

export function HealthStatus() {
  const { health } = useHealth()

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
