import { motion, useReducedMotion } from 'motion/react'
import { cleanCitedIds } from '@/lib/citations'
import { ACTIVE, STEPS, capitalize, seconds } from '@/lib/labels'
import { cn } from '@/lib/utils'

function plural(n, word) {
  return `${n} ${word}${n === 1 ? '' : 's'}`
}

function describe(step, run) {
  const out = step.output
  if (!step.valid || !out) return 'The model’s output could not be read, even after a retry.'
  switch (step.agent) {
    case 'triage':
      return (
        <>
          <span className="block text-ink">
            {capitalize(out.category)}, {out.urgency} urgency
            {out.needs_human ? '. Asked for a person.' : ''}
          </span>
          <span className="mt-1 block">{out.summary}</span>
        </>
      )
    case 'retriever': {
      const passages = run.passages ?? []
      const best = passages.length ? Math.max(...passages.map((p) => p.score)) : null
      return (
        <>
          <span className="block">
            Searched for <q className="font-serif text-ink">{out.query}</q>
          </span>
          {best !== null && (
            <span className="mt-1 block">
              Found {plural(passages.length, 'passage')}, best similarity {best.toFixed(2)}
            </span>
          )}
        </>
      )
    }
    case 'drafter':
      if (!out.answerable) return 'Decided the help articles do not answer this ticket.'
      return `Wrote a reply citing ${plural(cleanCitedIds(out.cited_chunk_ids).length, 'source')}.`
    case 'reviewer': {
      const raised = out.unsupported_claims.length
      const kept = run.draft?.flagged_claims.length
      if (out.verdict === 'escalate') return 'Asked for a person to take over.'
      if (raised === 0) return 'Found no claims missing from the sources.'
      if (kept === undefined || kept === raised) return `Flagged ${plural(raised, 'claim')}. See the marks in the draft.`
      const dropped = raised - kept
      return `Flagged ${plural(raised, 'claim')}; ${dropped} dropped because ${dropped === 1 ? 'it does' : 'they do'} not quote the draft.`
    }
    default:
      return null
  }
}

function Marker({ state, number }) {
  const reduce = useReducedMotion()
  const base = 'grid size-7 shrink-0 place-items-center rounded-full text-xs font-bold tabular-nums'
  if (state === 'done') return <span className={cn(base, 'bg-fern text-white')}>{number}</span>
  if (state === 'failed') return <span className={cn(base, 'bg-oxblood text-white')}>{number}</span>
  if (state === 'running')
    return (
      <motion.span
        className={cn(base, 'border-2 border-fern text-fern-deep')}
        animate={reduce ? undefined : { opacity: [1, 0.4, 1] }}
        transition={{ duration: 1.4, repeat: Infinity, ease: 'easeInOut' }}
      >
        {number}
      </motion.span>
    )
  return <span className={cn(base, 'border border-dashed border-rule-strong text-ink-soft')}>{number}</span>
}

export function PipelineSteps({ run, liveSeqs }) {
  const byAgent = Object.fromEntries(run.steps.map((s) => [s.agent, s]))
  const active = ACTIVE.has(run.final_status)
  const nextIndex = STEPS.findIndex((s) => !byAgent[s.agent])
  const total = run.steps.reduce((sum, s) => sum + s.latency_ms, 0)

  return (
    <section aria-labelledby="steps-heading">
      <div className="flex items-baseline justify-between gap-4">
        <h2 id="steps-heading" className="text-lg font-semibold">
          What the copilot did
        </h2>
        {total > 0 && <span className="text-sm text-ink-soft tabular-nums">{seconds(total)} in total</span>}
      </div>

      <ol className="mt-4 grid gap-0" aria-live="polite">
        {STEPS.map((def, index) => {
          const step = byAgent[def.agent]
          let state = 'skipped'
          if (step) state = step.valid ? 'done' : 'failed'
          else if (active && index === nextIndex) state = run.final_status === 'running' ? 'running' : 'waiting'
          else if (active) state = 'waiting'
          const last = index === STEPS.length - 1
          const Item = step && liveSeqs.has(step.seq) ? motion.li : 'li'
          const motionProps =
            Item === 'li'
              ? {}
              : { initial: { opacity: 0, y: 6 }, animate: { opacity: 1, y: 0 }, transition: { duration: 0.3 } }

          return (
            <Item key={def.agent} className="relative grid grid-cols-[1.75rem_minmax(0,1fr)] gap-x-3" {...motionProps}>
              <div className="flex flex-col items-center">
                <Marker state={state} number={index + 1} />
                {!last && <span aria-hidden="true" className="my-1 w-px flex-1 bg-rule" />}
              </div>
              <div className={cn('min-w-0', !last && 'pb-5')}>
                <div className="flex min-h-7 items-baseline justify-between gap-3 pt-0.5">
                  <h3 className={cn('font-semibold', state === 'skipped' || state === 'waiting' ? 'text-ink-soft' : 'text-ink')}>
                    {def.name}
                  </h3>
                  <span className="shrink-0 text-sm text-ink-soft tabular-nums">
                    {step ? seconds(step.latency_ms) : state === 'running' ? 'Working…' : state === 'skipped' ? 'Skipped' : ''}
                  </span>
                </div>
                {step && (
                  <>
                    <p className="mt-1 text-sm text-ink-soft">{describe(step, run)}</p>
                    {step.valid && step.valid_first_try === false && (
                      <p className="mt-1 text-sm text-ochre-ink">The first answer was unreadable; the retry worked.</p>
                    )}
                    <details className="step-detail mt-2 text-sm">
                      <summary className="inline-flex text-fern-deep underline-offset-4 hover:underline">
                        Show model output
                      </summary>
                      <pre className="mt-2 max-h-72 overflow-auto rounded-md border bg-sheet p-3 font-mono text-xs leading-relaxed whitespace-pre-wrap text-ink">
                        {JSON.stringify(step.output ?? step.attempts, null, 2)}
                      </pre>
                    </details>
                  </>
                )}
              </div>
            </Item>
          )
        })}
      </ol>
    </section>
  )
}
