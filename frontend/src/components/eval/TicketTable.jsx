import { useState } from 'react'
import { OutcomeMark } from '@/components/eval/OutcomeGrid'
import { REASON, orderNotes, verdict } from '@/lib/evaluation'
import { capitalize } from '@/lib/labels'
import { cn } from '@/lib/utils'

function OutcomeCell({ row }) {
  if (!row) return <td className="px-3 py-2.5 align-top text-ink-soft">Not in this run</td>
  const v = verdict(row)
  const details = []
  if (row.outcome === 'escalated' && row.escalation_reason) details.push(`by ${REASON[row.escalation_reason] ?? row.escalation_reason}`)
  if (row.outcome === 'flagged') details.push(`${row.flags} ${row.flags === 1 ? 'claim' : 'claims'}`)
  if (row.category && row.category !== row.gold_category) details.push(`triage said ${row.category}`)
  if (!row.category && row.gold_category) details.push('no category')
  details.push(...orderNotes(row))
  return (
    <td className="px-3 py-2.5 align-top">
      <span className="flex items-center gap-2">
        <OutcomeMark tone={v.tone} />
        <span className={cn(v.tone === 'error' && 'font-semibold text-oxblood')}>{v.label}</span>
      </span>
      {details.length > 0 && <span className="mt-0.5 block pl-4.5 text-xs text-ink-soft">{details.join(', ')}</span>}
    </td>
  )
}

export function TicketTable({ columns, rowsByFolder }) {
  const [onlyWrong, setOnlyWrong] = useState(false)
  const base = rowsByFolder[columns[0]?.folder] ?? []
  const lookup = Object.fromEntries(
    columns.map((c) => [c.folder, Object.fromEntries((rowsByFolder[c.folder] ?? []).map((r) => [r.id, r]))]),
  )
  const wrongSomewhere = (id) => columns.some((c) => {
    const row = lookup[c.folder][id]
    return row && verdict(row).tone === 'error'
  })
  const shown = onlyWrong ? base.filter((t) => wrongSomewhere(t.id)) : base

  return (
    <div>
      <label className="flex w-fit items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={onlyWrong}
          onChange={(e) => setOnlyWrong(e.target.checked)}
          className="size-4 accent-fern"
        />
        Only tickets routed wrongly in at least one run
      </label>
      <p className="mt-1 text-sm text-ink-soft" aria-live="polite">
        Showing {shown.length} of {base.length} tickets.
      </p>

      <div className="mt-4 overflow-x-auto rounded-md border bg-sheet">
        <table className="w-full min-w-[52rem] border-collapse text-sm">
          <thead>
            <tr className="border-b text-left">
              <th scope="col" className="px-3 py-2.5 font-semibold">Ticket</th>
              <th scope="col" className="px-3 py-2.5 font-semibold">Type</th>
              <th scope="col" className="px-3 py-2.5 font-semibold">Should escalate</th>
              {columns.map((c) => (
                <th key={c.folder} scope="col" className="px-3 py-2.5 font-semibold">
                  {c.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y">
            {shown.map((t) => (
              <tr key={t.id}>
                <th scope="row" className="px-3 py-2.5 text-left align-top font-normal">
                  <span className="font-semibold tabular-nums">{t.id}</span>
                  <span className="block font-serif text-ink-soft">{t.subject}</span>
                </th>
                <td className="px-3 py-2.5 align-top">{capitalize(t.type ?? '')}</td>
                <td className="px-3 py-2.5 align-top">{t.should_escalate ? 'Yes' : 'No'}</td>
                {columns.map((c) => (
                  <OutcomeCell key={c.folder} row={lookup[c.folder][t.id]} />
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
