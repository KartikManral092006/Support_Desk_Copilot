import { capitalize } from '@/lib/labels'
import { cn } from '@/lib/utils'

const STEPS = [
  'bg-heat-1 text-ink',
  'bg-heat-2 text-ink',
  'bg-heat-3 text-on-heat',
  'bg-heat-4 text-on-heat',
  'bg-heat-5 text-on-heat',
]

function step(count, max) {
  return STEPS[Math.min(STEPS.length - 1, Math.ceil((count / max) * STEPS.length) - 1)]
}

export function ConfusionHeatmap({ label, confusion }) {
  if (!confusion) {
    return (
      <div>
        <p className="font-semibold">{label}</p>
        <p className="mt-2 text-sm text-ink-soft">No category results in this run.</p>
      </div>
    )
  }
  const max = Math.max(1, ...confusion.matrix.flat())
  const columns = confusion.predicted_labels.map((c) => (c === 'none' ? 'No category' : capitalize(c)))

  return (
    <table className="border-separate border-spacing-0.5 text-sm">
      <caption className="mb-2 text-left font-semibold">{label}</caption>
      <thead>
        <tr>
          <td />
          {columns.map((c) => (
            <th key={c} scope="col" className="h-24 w-9 px-0 pb-1 align-bottom font-normal text-ink-soft">
              <span className="inline-block rotate-180 text-xs whitespace-nowrap [writing-mode:vertical-rl]">{c}</span>
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {confusion.matrix.map((row, i) => {
          const gold = capitalize(confusion.labels[i])
          return (
            <tr key={gold}>
              <th scope="row" className="pr-2 text-right text-xs font-normal whitespace-nowrap text-ink-soft">
                {gold}
              </th>
              {row.map((count, j) => (
                <td
                  key={j}
                  title={`Labelled ${gold.toLowerCase()}, triage chose ${columns[j].toLowerCase()}: ${count}`}
                  className={cn(
                    'size-9 rounded-sm text-center text-xs font-bold tabular-nums',
                    count ? step(count, max) : 'bg-paper',
                    i === j && !count && 'outline outline-1 -outline-offset-1 outline-rule-strong',
                  )}
                >
                  {count || <span className="sr-only">0</span>}
                </td>
              ))}
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}
