import { motion, useReducedMotion } from 'motion/react'
import { useState } from 'react'
import { cleanCitedIds } from '@/lib/citations'
import { EASE } from '@/lib/motion'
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
    case 'lookup': {
      if (!out.sender_email) return 'No customer email on this ticket, so no orders were looked up.'
      const found = out.customer_found ? `Found ${plural(out.order_ids.length, 'order')} for ${out.sender_email}.` : `No account uses ${out.sender_email}.`
      const missing = out.not_found.length ? ` No order ${out.not_found.join(', ')} for this email.` : ''
      return found + missing
    }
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

function Marker({ state, number, delay }) {
  const reduce = useReducedMotion()
  const base = 'grid size-7 shrink-0 place-items-center rounded-full text-xs font-bold tabular-nums'
  if (state === 'done' || state === 'failed')
    return (
      <motion.span
        className={cn(base, state === 'done' ? 'bg-fern text-on-fern' : 'bg-oxblood text-on-fern')}
        initial={reduce ? false : { scale: 0.4, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        transition={{ type: 'spring', stiffness: 520, damping: 18, delay }}
      >
        {number}
      </motion.span>
    )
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
  const [shown, setShown] = useState(null)
  const byAgent = Object.fromEntries(run.steps.map((s) => [s.agent, s]))
  const steps = STEPS.filter((s) => s.agent !== 'lookup' || run.system === 'multi_agent_orders' || byAgent.lookup)
  const active = ACTIVE.has(run.final_status)
  const nextIndex = steps.findIndex((s) => !byAgent[s.agent])
  const shownStep = shown && byAgent[shown]

  return (
    <section aria-labelledby="steps-heading" className="tile overflow-hidden">
      <div className="flex items-baseline justify-between gap-4 border-b px-5 py-3">
        <h2 id="steps-heading" className="font-semibold">
          What the copilot did
        </h2>
        <span className="text-sm text-ink-soft">
          {active ? 'Live: steps appear as they finish' : run.escalation_reason ? 'Stopped early and escalated' : 'All steps ran'}
        </span>
      </div>

      <ol className={cn('grid gap-px bg-rule sm:grid-cols-2', steps.length === 5 ? 'xl:grid-cols-5' : 'xl:grid-cols-4')} aria-live="polite">
        {steps.map((def, index) => {
          const step = byAgent[def.agent]
          let state = 'skipped'
          if (step) state = step.valid ? 'done' : 'failed'
          else if (active && index === nextIndex) state = run.final_status === 'running' ? 'running' : 'waiting'
          else if (active) state = 'waiting'
          const live = step && liveSeqs.has(step.seq)
          const delay = live ? 0 : 0.15 + index * 0.22

          return (
            <motion.li
              key={def.agent}
              className="relative min-w-0 bg-sheet px-5 pt-5 pb-4"
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45, ease: EASE, delay: live ? 0 : index * 0.08 }}
            >
              <span
                aria-hidden="true"
                className={cn('absolute inset-x-0 top-0 h-[3px] overflow-hidden', state !== 'skipped' && 'bg-rule/70')}
              >
                {(state === 'done' || state === 'failed') && (
                  <motion.span
                    className={cn('absolute inset-0 origin-left', state === 'done' ? 'bg-fern' : 'bg-oxblood')}
                    initial={{ scaleX: 0 }}
                    animate={{ scaleX: 1 }}
                    transition={{ duration: 0.6, ease: EASE, delay }}
                  />
                )}
                {state === 'running' && (
                  <span className="sweep absolute inset-0 bg-[linear-gradient(90deg,transparent,var(--fern-bright),transparent)]" />
                )}
              </span>
              <div className="flex items-center gap-3">
                <Marker state={state} number={index + 1} delay={delay + 0.3} />
                <h3 className={cn('font-semibold', state === 'skipped' || state === 'waiting' ? 'text-ink-soft' : 'text-ink')}>
                  {def.name}
                </h3>
                <span className="ml-auto shrink-0 text-sm text-ink-soft tabular-nums">
                  {step ? seconds(step.latency_ms) : state === 'running' ? 'Working…' : state === 'skipped' ? 'Skipped' : 'Waiting'}
                </span>
              </div>
              {state === 'skipped' && (
                <p className="mt-3 text-sm text-ink-soft">
                  {run.escalation_reason ? 'Not needed: the ticket was escalated before this step.' : 'This step is switched off.'}
                </p>
              )}
              {step && (
                <>
                  <p className="mt-3 text-sm text-ink-soft">{describe(step, run)}</p>
                  {step.valid && step.valid_first_try === false && (
                    <p className="mt-1 text-sm text-ochre-ink">The first answer was unreadable; the retry worked.</p>
                  )}
                  <button
                    type="button"
                    aria-expanded={shown === def.agent}
                    aria-controls="step-output"
                    onClick={() => setShown(shown === def.agent ? null : def.agent)}
                    className="mt-3 text-sm text-fern-deep underline-offset-4 hover:underline"
                  >
                    {def.agent === 'lookup'
                      ? shown === def.agent
                        ? 'Hide records'
                        : 'Show records'
                      : shown === def.agent
                        ? 'Hide model output'
                        : 'Show model output'}
                  </button>
                </>
              )}
            </motion.li>
          )
        })}
      </ol>

      {shownStep && (
        <motion.div
          id="step-output"
          key={shown}
          initial={{ opacity: 0, height: 0 }}
          animate={{ opacity: 1, height: 'auto' }}
          transition={{ duration: 0.3, ease: EASE }}
          className="overflow-hidden border-t bg-canvas/60 px-5 py-4"
        >
          <p className="text-sm font-semibold">
            {STEPS.find((d) => d.agent === shown)?.name}: {shown === 'lookup' ? 'records given to the drafter and reviewer (synthetic data)' : 'model output'}
          </p>
          <pre className="mt-2 max-h-80 overflow-auto rounded-md border bg-sheet p-3 font-mono text-xs leading-relaxed whitespace-pre-wrap text-ink">
            {shown === 'lookup'
              ? (shownStep.output?.records ?? 'No records: the ticket has no customer email.')
              : JSON.stringify(shownStep.output ?? shownStep.attempts, null, 2)}
          </pre>
        </motion.div>
      )}
    </section>
  )
}
