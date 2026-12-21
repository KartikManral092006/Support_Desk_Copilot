import { formatValue } from '@/lib/evaluation'

const BETTER = { higher: 'Higher is better', lower: 'Lower is better' }

export function MetricPanel({ metric, columns, n }) {
  const values = columns.map((c) => metric.value(c.summary))
  const present = values.filter((v) => v != null)
  const scaleMax = metric.kind === 'share' ? 1 : Math.max(...present, 0)

  return (
    <figure className="border-t pt-4">
      <figcaption>
        <div className="flex flex-wrap items-baseline justify-between gap-x-4">
          <h3 className="font-semibold">{metric.title}</h3>
          {metric.better && <span className="text-xs text-ink-soft">{BETTER[metric.better]}</span>}
        </div>
        <p className="mt-1 max-w-[52ch] text-sm text-ink-soft">{metric.about(n)}</p>
      </figcaption>

      <dl className="mt-4 grid gap-3">
        {columns.map((column, i) => {
          const value = values[i]
          const shown = formatValue(value, metric.kind)
          const width = value != null && scaleMax > 0 ? Math.max((value / scaleMax) * 100, 0) : 0
          return (
            <div
              key={column.folder}
              className="grid grid-cols-[minmax(6.5rem,9.5rem)_minmax(0,1fr)_3.75rem] items-center gap-x-3"
            >
              <dt className="truncate text-sm" title={column.label}>
                {column.label}
              </dt>
              {shown == null ? (
                <dd className="col-span-2 text-sm text-ink-soft">{metric.missing ?? 'Not recorded in this run'}</dd>
              ) : (
                <>
                  <dd className={metric.kind === 'share' ? 'h-3 bg-fern-wash' : 'h-3 border-l border-rule-strong'}>
                    <span
                      className="block h-full rounded-r-[4px] bg-fern"
                      style={{ width: `${width}%` }}
                      aria-hidden="true"
                    />
                  </dd>
                  <dd className="text-right text-sm font-semibold tabular-nums">{shown}</dd>
                </>
              )}
            </div>
          )
        })}
      </dl>
    </figure>
  )
}
