import { motion, useReducedMotion } from 'motion/react'
import { useMemo } from 'react'
import { proofSegments } from '@/lib/proof'
import { cn } from '@/lib/utils'

function Mark({ children, flag, index, reveal }) {
  const reduce = useReducedMotion()
  const animated = reveal && !reduce
  return (
    <motion.mark
      id={`mark-${flag}`}
      className="proof-mark"
      initial={animated ? { '--mark-size': '0%' } : false}
      animate={{ '--mark-size': '100%' }}
      transition={{ duration: 0.55, delay: 0.35 + index * 0.25, ease: [0.3, 0, 0.2, 1] }}
    >
      {children}
      <a href={`#flag-${flag}`} className="proof-ref no-underline" aria-label={`Reviewer note ${flag}`}>
        {flag}
      </a>
    </motion.mark>
  )
}

export function CitationList({ citedIds, passages, activeChunk, onActivate }) {
  if (!citedIds.length) {
    return <p className="text-sm text-oxblood">The draft cites no sources.</p>
  }
  return (
    <p className="flex flex-wrap items-baseline gap-x-2 gap-y-2 text-sm text-ink-soft">
      <span>Cites</span>
      {citedIds.map((id) => {
        const number = passages.findIndex((p) => p.chunk_id === id) + 1
        if (!number) {
          return (
            <span key={id} className="rounded-sm bg-oxblood-wash px-1.5 py-0.5 text-oxblood">
              {id}, which the search did not return
            </span>
          )
        }
        return (
          <a
            key={id}
            href={`#source-${number}`}
            onMouseEnter={() => onActivate(id)}
            onMouseLeave={() => onActivate(null)}
            onFocus={() => onActivate(id)}
            onBlur={() => onActivate(null)}
            className={cn(
              'grid h-6 min-w-6 place-items-center rounded-sm border px-1.5 text-xs font-bold tabular-nums',
              activeChunk === id ? 'border-fern bg-fern text-on-fern' : 'border-fern/40 bg-fern-wash text-fern-deep',
            )}
            aria-label={`Source ${number}`}
          >
            {number}
          </a>
        )
      })}
    </p>
  )
}

export function DraftProof({ body, flags, feedback, citedIds, passages, reveal, activeChunk, onActivate, children }) {
  const { segments, placed } = useMemo(() => {
    const result = proofSegments(body, flags)
    let order = 0
    return { ...result, segments: result.segments.map((seg) => (seg.flag ? { ...seg, order: order++ } : seg)) }
  }, [body, flags])
  const reduce = useReducedMotion()

  return (
    <div>
      <motion.div
        className="rounded-md border bg-sheet px-5 py-6 md:px-9 md:py-8"
        initial={reveal && !reduce ? { opacity: 0 } : false}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.3 }}
      >
        <p className="prose-customer">
          {segments.map((seg, i) =>
            seg.flag ? (
              <Mark key={i} flag={seg.flag} index={seg.order} reveal={reveal}>
                {seg.text}
              </Mark>
            ) : (
              <span key={i}>{seg.text}</span>
            ),
          )}
        </p>
        <div className="mt-6 border-t pt-4">
          <CitationList citedIds={citedIds} passages={passages} activeChunk={activeChunk} onActivate={onActivate} />
        </div>
      </motion.div>

      {flags.length > 0 && (
        <div className="mt-5 grid gap-3">
          <ol className="grid gap-3">
            {flags.map((claim, i) => (
              <li key={i} id={`flag-${i + 1}`} className="grid grid-cols-[1.5rem_minmax(0,1fr)] gap-x-2 text-sm">
                <span className="pt-px font-bold text-ochre-ink tabular-nums">{i + 1}</span>
                <span>
                  <span className="text-ink">The reviewer could not find this in the sources:</span>{' '}
                  <q className="font-serif text-ink">{claim}</q>
                  {!placed.has(i + 1) && (
                    <span className="block text-ink-soft">It overlaps another flag, so it is not marked separately.</span>
                  )}
                </span>
              </li>
            ))}
          </ol>
          {feedback && (
            <p className="border-l-2 border-ochre pl-3 text-sm text-ink-soft">
              <span className="font-semibold text-ochre-ink">Reviewer’s note.</span> {feedback}
            </p>
          )}
        </div>
      )}

      {children}
    </div>
  )
}
