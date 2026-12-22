import { formatValue, shownMetrics } from '@/lib/evaluation'

function confusionCounts(part) {
  if (!part) return null
  return `TP ${part.tp}, FP ${part.fp}, FN ${part.fn}, TN ${part.tn}`
}

export function ResultsTable({ sections, columns, n }) {
  const extra = [
    { title: 'Escalation counts', render: (s) => confusionCounts(s.escalation) },
    { title: 'Escalated or flagged counts', render: (s) => confusionCounts(s.needs_attention) },
    { title: 'Category macro-F1', render: (s) => (s.category?.macro_f1 != null ? s.category.macro_f1.toFixed(2) : null) },
    { title: 'Tickets', render: (s) => s.n_tickets },
  ]

  return (
    <div className="overflow-x-auto rounded-md border bg-sheet">
      <table className="w-full min-w-[40rem] border-collapse text-sm">
        <thead>
          <tr className="border-b text-left">
            <th scope="col" className="px-3 py-2.5 font-semibold">Metric</th>
            {columns.map((c) => (
              <th key={c.folder} scope="col" className="px-3 py-2.5 text-right font-semibold">
                {c.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y">
          {sections.flatMap((section) => shownMetrics(section.metrics, columns)).map((metric) => (
            <tr key={metric.title}>
              <th scope="row" className="px-3 py-2 text-left font-normal">
                {metric.title}
                <span className="block text-xs text-ink-soft">{metric.about(n)}</span>
              </th>
              {columns.map((c) => (
                <td key={c.folder} className="px-3 py-2 text-right align-top tabular-nums">
                  {formatValue(metric.value(c.summary), metric.kind) ?? (
                    <span className="text-ink-soft">{metric.missing ?? 'Not recorded'}</span>
                  )}
                </td>
              ))}
            </tr>
          ))}
          {extra.map((row) => (
            <tr key={row.title}>
              <th scope="row" className="px-3 py-2 text-left font-normal">{row.title}</th>
              {columns.map((c) => (
                <td key={c.folder} className="px-3 py-2 text-right tabular-nums">
                  {row.render(c.summary) ?? <span className="text-ink-soft">Not recorded</span>}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
