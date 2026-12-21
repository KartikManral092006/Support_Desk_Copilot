import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { DecisionPanel } from '@/components/DecisionPanel'
import { DraftProof } from '@/components/DraftProof'
import { PipelineSteps } from '@/components/PipelineSteps'
import { Sources } from '@/components/Sources'
import { StatusDot, StatusMark } from '@/components/StatusMark'
import { api, followRun } from '@/lib/api'
import { cleanCitedIds } from '@/lib/citations'
import { shortModel } from '@/lib/evaluation'
import { ACTIVE, ESCALATION_REASON, capitalize, fullTime } from '@/lib/labels'
import { cn } from '@/lib/utils'

function Fact({ label, children }) {
  return (
    <div>
      <dt className="text-xs text-ink-soft">{label}</dt>
      <dd className="mt-0.5">{children}</dd>
    </div>
  )
}

function Notice({ tone, title, children }) {
  return (
    <div
      className={cn(
        'rounded-md border px-4 py-3',
        tone === 'alert' && 'border-oxblood/30 bg-oxblood-wash',
        tone === 'done' && 'border-fern/30 bg-fern-wash',
        tone === 'quiet' && 'border-dashed border-rule-strong bg-transparent',
      )}
    >
      <p className={cn('font-semibold', tone === 'alert' && 'text-oxblood', tone === 'done' && 'text-fern-deep')}>
        {title}
      </p>
      {children && <div className="mt-1 text-sm text-ink">{children}</div>}
    </div>
  )
}

function stepOutput(run, agent) {
  return run.steps.find((s) => s.agent === agent)?.output ?? null
}

function plural(n, word) {
  return `${n} ${word}${n === 1 ? '' : 's'}`
}

export function TicketRoute() {
  const { id } = useParams()
  return <TicketDetail key={id} id={id} />
}

function TicketDetail({ id }) {
  const [ticket, setTicket] = useState(null)
  const [loadError, setLoadError] = useState(null)
  const [liveSeqs, setLiveSeqs] = useState(() => new Set())
  const [revealDraft, setRevealDraft] = useState(false)
  const [activeChunk, setActiveChunk] = useState(null)
  const [lost, setLost] = useState(false)
  const [announcement, setAnnouncement] = useState('')

  const load = useCallback(
    () =>
      api
        .getTicket(id)
        .then((t) => {
          setTicket(t)
          setLoadError(null)
        })
        .catch(setLoadError),
    [id],
  )

  useEffect(() => {
    load()
  }, [load])

  const afterDecision = useCallback(
    (message) => {
      setAnnouncement(message)
      return load()
    },
    [load],
  )

  const runId = ticket?.run?.id
  const runActive = Boolean(ticket && ACTIVE.has(ticket.run?.final_status))

  useEffect(() => {
    if (!runId || !runActive) return undefined
    return followRun(runId, {
      onStep: (step) => {
        setTicket((t) => {
          if (!t || t.run.id !== step.run_id || t.run.steps.some((s) => s.seq === step.seq)) return t
          return { ...t, status: 'running', run: { ...t.run, final_status: 'running', steps: [...t.run.steps, step] } }
        })
        setLiveSeqs((seqs) => new Set(seqs).add(step.seq))
      },
      onFinish: () => {
        setRevealDraft(true)
        load()
      },
      onLost: () => setLost(true),
    })
  }, [runId, runActive, load])

  useEffect(() => {
    document.title = ticket ? `${ticket.subject || 'No subject'} | Support desk` : 'Support desk'
  }, [ticket])

  if (loadError) {
    return (
      <Page>
        <Notice tone="alert" title={loadError.status === 404 ? `There is no ticket ${id}.` : 'The ticket could not be loaded.'}>
          {loadError.status === 404 ? 'It may have been added to a different database.' : loadError.message}
        </Notice>
      </Page>
    )
  }

  if (!ticket) {
    return (
      <Page>
        <p className="text-ink-soft">Loading ticket…</p>
      </Page>
    )
  }

  const run = ticket.run
  const passages = run?.passages ?? []
  const draft = run?.draft
  const citedIds = cleanCitedIds(draft?.cited_chunk_ids ?? stepOutput(run ?? { steps: [] }, 'drafter')?.cited_chunk_ids ?? [])

  return (
    <Page>
      <header>
        <h1 className="max-w-[40ch] text-3xl font-semibold tracking-tight text-balance">{ticket.subject || 'No subject'}</h1>
        <dl className="mt-4 flex flex-wrap gap-x-8 gap-y-3 text-[0.9375rem]">
          <Fact label="Status">
            <StatusMark status={ticket.status} className="text-[0.9375rem]" />
          </Fact>
          <Fact label="Category">{run?.category ? capitalize(run.category) : 'Not triaged yet'}</Fact>
          {run?.urgency && (
            <Fact label="Urgency">
              <span className={run.urgency === 'high' ? 'font-semibold text-oxblood' : undefined}>
                {capitalize(run.urgency)}
              </span>
            </Fact>
          )}
          {run?.model && <Fact label="Model">{shortModel(run.model)}</Fact>}
          <Fact label="Received">
            <time dateTime={ticket.created_at}>{fullTime(ticket.created_at)}</time>
          </Fact>
          <Fact label="Ticket">{ticket.id}</Fact>
        </dl>
      </header>

      {lost && (
        <div className="mt-6">
          <Notice tone="alert" title="Lost the live connection to this run.">
            Reload the page to see where it got to.
          </Notice>
        </div>
      )}

      <div className="mt-10 grid items-start gap-x-10 gap-y-12 lg:grid-cols-[19rem_minmax(0,1fr)] xl:grid-cols-[20rem_minmax(0,1fr)_21rem]">
        <div className="grid gap-12 lg:row-span-2">
          <section aria-labelledby="customer-heading">
            <h2 id="customer-heading" className="text-lg font-semibold">
              Customer message
            </h2>
            <p className="prose-customer mt-3">{ticket.body}</p>
          </section>
          {run && <PipelineSteps run={run} liveSeqs={liveSeqs} />}
        </div>

        <section aria-labelledby="reply-heading" className="min-w-0">
          {run ? (
            <ReplyColumn
              run={run}
              passages={passages}
              citedIds={citedIds}
              reveal={revealDraft}
              activeChunk={activeChunk}
              onActivate={setActiveChunk}
              onDecided={afterDecision}
            />
          ) : (
            <Notice tone="quiet" title="This ticket has no run." />
          )}
        </section>

        <div className="min-w-0 lg:col-start-2 xl:col-start-3 xl:row-start-1">
          <Sources
            passages={passages}
            citedIds={draft ? citedIds : []}
            activeChunk={activeChunk}
            searched={Boolean(run && run.steps.some((s) => s.agent === 'retriever'))}
            pending={runActive}
          />
        </div>
      </div>
      <p role="status" className="sr-only">
        {announcement}
      </p>
    </Page>
  )
}

function Page({ children }) {
  return (
    <div className="mx-auto w-full max-w-[90rem] px-5 py-8 md:px-8 md:py-10">
      <Link to="/" className="text-sm text-fern-deep underline-offset-4 hover:underline">
        Back to inbox
      </Link>
      <div className="mt-4">{children}</div>
    </div>
  )
}

function ReplyColumn({ run, passages, citedIds, reveal, activeChunk, onActivate, onDecided }) {
  const draft = run.draft
  const review = stepOutput(run, 'reviewer')
  const drafterReply = stepOutput(run, 'drafter')?.reply?.trim() || null
  const decision = run.decision
  const flags = draft?.flagged_claims ?? []

  const heading = (
    <div className="mb-4 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
      <h2 id="reply-heading" className="text-lg font-semibold">
        {decision?.action === 'edit' || (run.final_status === 'escalated' && !decision) ? 'Reply' : 'Draft reply'}
      </h2>
      {draft && review && decision?.action !== 'edit' && (
        <p className="flex items-center gap-2 text-sm">
          {flags.length ? (
            <>
              <StatusDot tone="review" />
              <span className="text-ochre-ink">{plural(flags.length, 'claim')} to check against the sources</span>
            </>
          ) : (
            <span className="text-ink-soft">The reviewer flagged nothing. Still read it before approving.</span>
          )}
        </p>
      )}
    </div>
  )

  const proof = draft && (
    <DraftProof
      body={draft.body}
      flags={flags}
      feedback={flags.length ? review?.feedback : null}
      citedIds={citedIds}
      passages={passages}
      reveal={reveal}
      activeChunk={activeChunk}
      onActivate={onActivate}
    />
  )

  if (ACTIVE.has(run.final_status)) {
    return (
      <>
        {heading}
        <Notice tone="quiet" title={run.final_status === 'queued' ? 'Waiting for the copilot to start.' : 'The copilot is working on this ticket.'}>
          The draft appears here when it finishes. Steps show on the left as they complete.
        </Notice>
      </>
    )
  }

  if (run.final_status === 'error') {
    return (
      <>
        {heading}
        <Notice tone="alert" title="This run failed.">
          <p>{run.error || 'No error message was saved.'}</p>
          <p className="mt-2">Check that Ollama is running, then add the ticket again.</p>
        </Notice>
      </>
    )
  }

  if (decision?.action === 'edit') {
    return (
      <>
        {heading}
        <div className="rounded-md border bg-sheet px-5 py-6 md:px-9 md:py-8">
          <p className="prose-customer">{decision.edited_body}</p>
        </div>
        <div className="mt-5">
          <Notice
            tone="done"
            title={
              draft
                ? `Approved with your edits on ${fullTime(decision.decided_at)}.`
                : `You wrote this reply on ${fullTime(decision.decided_at)}.`
            }
          >
            {run.escalation_reason && `The copilot escalated this ticket. ${ESCALATION_REASON[run.escalation_reason] ?? ''}`}
          </Notice>
        </div>
        {(draft || drafterReply) && (
          <details className="step-detail mt-6">
            <summary className="text-sm text-fern-deep underline-offset-4 hover:underline">
              Show the copilot’s draft
            </summary>
            <div className="mt-4">
              {proof || (
                <div className="rounded-md border border-dashed bg-sheet px-5 py-6 md:px-9">
                  <p className="prose-customer text-ink-soft">{drafterReply}</p>
                </div>
              )}
            </div>
          </details>
        )}
      </>
    )
  }

  if (run.final_status === 'escalated' && !decision) {
    return (
      <>
        {heading}
        <Notice tone="alert" title="Escalated to a person.">
          {ESCALATION_REASON[run.escalation_reason] ?? 'The copilot did not say why.'} Write the reply yourself below.
        </Notice>
        <DecisionPanel run={run} draftText={drafterReply} onDecided={onDecided} />
      </>
    )
  }

  return (
    <>
      {heading}
      {proof}
      {decision ? (
        <div className="mt-6">
          <Notice
            tone={decision.action === 'approve' ? 'done' : 'alert'}
            title={
              decision.action === 'approve'
                ? `You approved this reply on ${fullTime(decision.decided_at)}.`
                : `You escalated this ticket on ${fullTime(decision.decided_at)}.`
            }
          />
        </div>
      ) : (
        <DecisionPanel run={run} draftText={draft?.body ?? ''} onDecided={onDecided} />
      )}
    </>
  )
}
