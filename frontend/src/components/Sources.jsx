import { docTitle } from '@/lib/labels'
import { cn } from '@/lib/utils'

export function Sources({ passages, citedIds, activeChunk, searched, pending }) {
  const cited = new Set(citedIds)
  return (
    <section aria-labelledby="sources-heading">
      <h2 id="sources-heading" className="text-lg font-semibold">
        Sources
      </h2>
      <p className="mt-1 text-sm text-ink-soft">
        {pending
          ? 'Passages appear here when the copilot finishes.'
          : searched
            ? 'Help article passages the search returned, best match first.'
            : 'The search did not run for this ticket.'}
      </p>

      {passages.length > 0 && (
        <ol className="mt-4 grid gap-3">
          {passages.map((p, i) => {
            const isCited = cited.has(p.chunk_id)
            const active = activeChunk === p.chunk_id
            return (
              <li
                key={p.chunk_id}
                id={`source-${i + 1}`}
                className={cn(
                  'scroll-mt-6 rounded-md border bg-sheet p-4 transition-colors',
                  isCited && 'border-l-4 border-l-fern',
                  active && 'border-fern bg-fern-wash',
                )}
              >
                <div className="flex items-baseline gap-3">
                  <span
                    className={cn(
                      'grid h-6 min-w-6 shrink-0 place-items-center rounded-sm px-1.5 text-xs font-bold tabular-nums',
                      isCited ? 'bg-fern text-on-fern' : 'border border-rule-strong text-ink-soft',
                    )}
                  >
                    {i + 1}
                  </span>
                  <div className="min-w-0 flex-1">
                    <h3 className="font-semibold">{docTitle(p.doc_id)}</h3>
                    <p className="mt-0.5 flex flex-wrap gap-x-4 text-xs text-ink-soft">
                      <span>{isCited ? 'Cited in the draft' : 'Not cited'}</span>
                      <span className="tabular-nums">Similarity {p.score.toFixed(2)}</span>
                    </p>
                  </div>
                </div>
                <p className="mt-3 font-serif text-[0.9375rem] leading-relaxed whitespace-pre-wrap text-ink">{p.text}</p>
              </li>
            )
          })}
        </ol>
      )}
    </section>
  )
}
