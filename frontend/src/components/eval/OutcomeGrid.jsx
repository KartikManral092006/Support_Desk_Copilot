import { verdict } from '@/lib/evaluation'
import { cn } from '@/lib/utils'

const MARK = {
  correct: 'border-[1.5px] border-ink-soft bg-transparent',
  flagged: 'bg-ochre',
  error: 'bg-oxblood',
}

export function OutcomeMark({ tone, className }) {
  return <span aria-hidden="true" className={cn('inline-block size-2.5 shrink-0 rounded-full', MARK[tone], className)} />
}

export function OutcomeLegend() {
  return (
    <ul className="flex flex-wrap gap-x-6 gap-y-2 text-sm text-ink-soft">
      <li className="flex items-center gap-2">
        <OutcomeMark tone="correct" />
        Routed correctly
      </li>
      <li className="flex items-center gap-2">
        <OutcomeMark tone="flagged" />
        Answered, but the reviewer flagged it for a person
      </li>
      <li className="flex items-center gap-2">
        <OutcomeMark tone="error" />
        Routed wrongly: missed, or a false alarm
      </li>
    </ul>
  )
}

const OUTCOMES = [
  { key: 'escalated', label: 'Escalated' },
  { key: 'flagged', label: 'Answered, flagged' },
  { key: 'answered', label: 'Answered' },
]

const GROUPS = [
  { key: true, label: 'Should escalate' },
  { key: false, label: 'Should be answered' },
]

export function OutcomeGrid({ label, rows }) {
  return (
    <table className="w-full table-fixed border-collapse text-sm">
      <caption className="mb-3 text-left font-semibold">{label}</caption>
      <thead>
        <tr>
          <td className="w-[7.5rem]" />
          {OUTCOMES.map((o) => (
            <th key={o.key} scope="col" className="px-2 pb-2 text-left align-bottom text-xs font-normal text-ink-soft">
              {o.label}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {GROUPS.map((g) => {
          const group = rows.filter((r) => r.should_escalate === g.key)
          return (
            <tr key={String(g.key)} className="border-t">
              <th scope="row" className="py-3 pr-2 text-left align-top font-normal">
                {g.label}
                <span className="block text-xs text-ink-soft tabular-nums">{group.length} tickets</span>
              </th>
              {OUTCOMES.map((o) => {
                const cell = group.filter((r) => r.outcome === o.key)
                return (
                  <td key={o.key} className="px-2 py-3 align-top">
                    <span className={cn('block font-semibold tabular-nums', cell.length === 0 && 'text-ink-soft')}>
                      {cell.length}
                    </span>
                    {cell.length > 0 && (
                      <span className="mt-1.5 flex flex-wrap gap-1">
                        {cell.map((r) => (
                          <span key={r.id} title={`${r.id} ${r.subject}`} className="grid size-3.5 place-items-center">
                            <OutcomeMark tone={verdict(r).tone} />
                          </span>
                        ))}
                      </span>
                    )}
                  </td>
                )
              })}
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}
