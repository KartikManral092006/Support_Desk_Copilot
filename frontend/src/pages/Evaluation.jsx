import { motion } from 'motion/react'
import { useEffect, useMemo, useState } from 'react'
import { PageBody, PageHeader } from '@/components/PageHeader'
import { useSearchParams } from 'react-router'
import { ConfusionHeatmap } from '@/components/eval/ConfusionHeatmap'
import { MetricPanel } from '@/components/eval/MetricPanel'
import { OutcomeGrid, OutcomeLegend } from '@/components/eval/OutcomeGrid'
import { ResultsTable } from '@/components/eval/ResultsTable'
import { TicketTable } from '@/components/eval/TicketTable'
import { api } from '@/lib/api'
import {
  SPLITS,
  SYSTEM_NAME,
  SYSTEM_ORDER,
  counts,
  defaultSelection,
  isOrderSplit,
  runLabel,
  runTime,
  sectionsFor,
  shortModel,
  shownMetrics,
} from '@/lib/evaluation'
import { EASE, SPRING } from '@/lib/motion'
import { cn } from '@/lib/utils'

export function EvaluationRoute() {
  const [params, setParams] = useSearchParams()
  const asked = params.get('split')
  const split = SPLITS.some((s) => s.key === asked) ? asked : 'dev'
  return (
    <PageBody>
      <PageHeader
        title="Evaluation"
        description="How each system did on the labelled tickets, read from the saved runs in backend/eval/results."
      />
      <nav aria-label="Ticket split" className="mt-6 flex gap-1 overflow-x-auto border-b">
        {SPLITS.map((s) => (
          <button
            key={s.key}
            type="button"
            aria-current={s.key === split ? 'page' : undefined}
            onClick={() => setParams(s.key === 'dev' ? {} : { split: s.key }, { replace: true })}
            className={cn(
              'relative px-3 py-2.5 text-sm whitespace-nowrap transition-colors',
              s.key === split ? 'font-semibold text-ink' : 'text-ink-soft hover:text-ink',
            )}
          >
            {s.key === split && (
              <motion.span layoutId="split-tab" transition={SPRING} className="absolute inset-x-1 -bottom-px h-0.5 rounded-full bg-fern" />
            )}
            {s.label}
          </button>
        ))}
      </nav>
      <Evaluation key={split} split={split} />
    </PageBody>
  )
}

const REVEAL = {
  initial: { opacity: 0, y: 24 },
  whileInView: { opacity: 1, y: 0 },
  viewport: { once: true, margin: '0px 0px -10% 0px' },
  transition: { duration: 0.6, ease: EASE },
}

const JUMPS = [
  { id: 'runs', label: 'Runs' },
  { id: 'escalation', label: 'Escalation' },
  { id: 'triage', label: 'Triage' },
  { id: 'grounding', label: 'Grounding' },
  { id: 'cost', label: 'Cost' },
  { id: 'tickets', label: 'Ticket by ticket' },
  { id: 'numbers', label: 'All numbers' },
]

const ORDER_JUMPS = [JUMPS[0], { id: 'orders', label: 'Order facts' }, ...JUMPS.slice(1)]

function SectionNav({ jumps }) {
  const [current, setCurrent] = useState(jumps[0].id)

  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        const seen = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)
        if (seen[0]) setCurrent(seen[0].target.id.replace('sec-', ''))
      },
      { rootMargin: '-120px 0px -65% 0px' },
    )
    jumps.forEach((j) => {
      const el = document.getElementById(`sec-${j.id}`)
      if (el) observer.observe(el)
    })
    return () => observer.disconnect()
  }, [jumps])

  return (
    <nav
      aria-label="Sections"
      className="sticky top-14 z-20 -mx-4 border-b bg-sheet/70 px-4 backdrop-blur-xl backdrop-saturate-150 md:-mx-8 md:px-8"
    >
      <ol className="flex gap-1 overflow-x-auto py-2">
        {jumps.map((j) => (
          <li key={j.id}>
            <a
              href={`#sec-${j.id}`}
              aria-current={current === j.id ? 'location' : undefined}
              className={cn(
                'relative block rounded-lg px-3 py-1.5 text-sm whitespace-nowrap transition-colors',
                current === j.id ? 'font-semibold text-ink' : 'text-ink-soft hover:text-ink',
              )}
            >
              {current === j.id && (
                <motion.span
                  layoutId="section-pill"
                  transition={SPRING}
                  className="absolute inset-0 rounded-lg bg-sheet shadow-[0_0_0_1px_var(--rule),var(--shadow-tile)]"
                />
              )}
              <span className="relative">{j.label}</span>
            </a>
          </li>
        ))}
      </ol>
    </nav>
  )
}

function Evaluation({ split }) {
  const [runs, setRuns] = useState(null)
  const [error, setError] = useState('')
  const [selection, setSelection] = useState([])
  const [rowsByFolder, setRowsByFolder] = useState({})

  useEffect(() => {
    let alive = true
    api
      .evalRuns(split)
      .then((list) => {
        if (!alive) return
        setRuns(list)
        setSelection(defaultSelection(list))
      })
      .catch((err) => alive && setError(err.message))
    return () => {
      alive = false
    }
  }, [split])

  useEffect(() => {
    const missing = selection.filter((folder) => !(folder in rowsByFolder))
    if (!missing.length) return
    let alive = true
    Promise.all(missing.map((folder) => api.evalTickets(folder).then((rows) => [folder, rows]).catch(() => [folder, []])))
      .then((pairs) => alive && setRowsByFolder((prev) => ({ ...prev, ...Object.fromEntries(pairs) })))
    return () => {
      alive = false
    }
  }, [selection, rowsByFolder])

  const columns = useMemo(() => {
    if (!runs) return []
    const chosen = selection.map((folder) => runs.find((r) => r.folder === folder)).filter(Boolean)
    const labels = chosen.map((run) => runLabel(run, chosen))
    return chosen.map((run, i) => {
      const duplicate = labels.filter((l) => l === labels[i]).length > 1
      return { ...run, label: duplicate ? `${labels[i]}, ${runTime(run)}` : labels[i] }
    })
  }, [runs, selection])

  if (error) {
    return <p role="alert" className="mt-8 rounded-md border border-oxblood/30 bg-oxblood-wash px-4 py-3 text-oxblood">{error}</p>
  }
  if (!runs) return <p className="mt-8 text-ink-soft">Loading runs…</p>
  if (!runs.length) return <NoRuns split={split} />

  const n = counts(columns[0]?.summary)
  const sections = sectionsFor(split)
  const loadingRows = columns.some((c) => !(c.folder in rowsByFolder))

  return (
    <>
    <SectionNav jumps={isOrderSplit(split) ? ORDER_JUMPS : JUMPS} />
    <div className="mt-6 grid grid-cols-1 gap-6">
      <motion.section id="sec-runs" aria-labelledby="runs-heading" className="tile scroll-mt-32 p-5 md:p-7" {...REVEAL}>
        <h2 id="runs-heading" className="text-xl font-semibold">Runs compared</h2>
        <Caution split={split} n={n} />
        <RunPicker runs={runs} selection={selection} onChange={setSelection} columns={columns} />
      </motion.section>

      {sections.map((section) => (
        <motion.section
          key={section.id}
          id={`sec-${section.id}`}
          aria-labelledby={`${section.id}-heading`}
          className="tile scroll-mt-32 p-5 md:p-7" {...REVEAL}
        >
          <h2 id={`${section.id}-heading`} className="text-xl font-semibold">{section.title}</h2>
          <p className="mt-1 max-w-[68ch] text-ink-soft">{section.intro}</p>

          {section.id === 'escalation' && (
            <div className={cn('mt-6', loadingRows && 'opacity-60')}>
              <OutcomeLegend />
              <div className="mt-5 grid gap-x-10 gap-y-8 md:grid-cols-2 xl:grid-cols-3">
                {columns.map((c) => (
                  <OutcomeGrid key={c.folder} label={c.label} rows={rowsByFolder[c.folder] ?? []} />
                ))}
              </div>
            </div>
          )}

          <div className="mt-8 grid gap-x-10 gap-y-8 md:grid-cols-2 xl:grid-cols-3">
            {shownMetrics(section.metrics, columns).map((metric) => (
              <MetricPanel key={metric.title} metric={metric} columns={columns} n={n} />
            ))}
          </div>

          {section.id === 'triage' && (
            <div className="mt-10">
              <h3 className="font-semibold">Where triage put each category</h3>
              <p className="mt-1 max-w-[68ch] text-sm text-ink-soft">
                Rows are the labelled category, columns are what triage chose. The diagonal is correct; darker cells hold more tickets.
              </p>
              <div className="mt-5 flex flex-wrap gap-x-12 gap-y-8">
                {columns.map((c) => (
                  <ConfusionHeatmap key={c.folder} label={c.label} confusion={c.summary.category?.confusion} />
                ))}
              </div>
            </div>
          )}
        </motion.section>
      ))}

      <motion.section id="sec-tickets" aria-labelledby="tickets-heading" className="tile scroll-mt-32 p-5 md:p-7" {...REVEAL}>
        <h2 id="tickets-heading" className="text-xl font-semibold">Ticket by ticket</h2>
        <p className="mt-1 mb-5 max-w-[68ch] text-ink-soft">
          Every ticket and what each run did with it. Use this to find the cause of each routing mistake.
        </p>
        <div className={cn(loadingRows && 'opacity-60')}>
          <TicketTable columns={columns} rowsByFolder={rowsByFolder} />
        </div>
      </motion.section>

      <motion.section id="sec-numbers" aria-labelledby="numbers-heading" className="tile scroll-mt-32 p-5 md:p-7" {...REVEAL}>
        <h2 id="numbers-heading" className="text-xl font-semibold">All numbers</h2>
        <p className="mt-1 mb-5 max-w-[68ch] text-ink-soft">The same results as a table, with the raw escalation counts.</p>
        <ResultsTable sections={sections} columns={columns} n={n} />
      </motion.section>
    </div>
    </>
  )
}

function Caution({ split, n }) {
  if (!n) return null
  const swing = n.shouldEscalate ? Math.round(100 / n.shouldEscalate) : null
  return (
    <p className="mt-2 max-w-[72ch] text-ink-soft">
      {split.endsWith('dev')
        ? 'These are dev-set results. The systems were tuned on these same tickets (see docs/dev_log.md), so treat the numbers as optimistic. '
        : 'These are held-out test-set results. Each system should be run on this set once, with no tuning afterwards. '}
      {swing && `Only ${n.shouldEscalate} of ${n.tickets} tickets should escalate, so one ticket moves escalation recall by ${swing} points.`}
    </p>
  )
}

function RunPicker({ runs, selection, onChange, columns }) {
  const bySystem = SYSTEM_ORDER.map((system) => ({ system, runs: runs.filter((r) => r.system === system) })).filter((g) => g.runs.length)
  const others = runs.filter((r) => !SYSTEM_ORDER.includes(r.system))
  const groups = others.length ? [...bySystem, { system: 'other', runs: others }] : bySystem

  return (
    <ol className="mt-6 grid gap-x-10 gap-y-6 md:grid-cols-2 xl:grid-cols-3">
      {selection.map((folder, i) => {
        const run = columns.find((c) => c.folder === folder)
        return (
          <li key={i} className="border-t pt-4">
            <label htmlFor={`run-${i}`} className="text-sm text-ink-soft">
              Column {i + 1}
            </label>
            <select
              id={`run-${i}`}
              value={folder}
              onChange={(e) => onChange(selection.map((f, j) => (j === i ? e.target.value : f)))}
              className="mt-1 block w-full rounded-md border border-input bg-sheet px-3 py-2 text-[0.9375rem]"
            >
              {groups.map((g) => (
                <optgroup key={g.system} label={SYSTEM_NAME[g.system] ?? 'Other systems'}>
                  {g.runs.map((r) => (
                    <option key={r.folder} value={r.folder}>
                      {(SYSTEM_NAME[r.system] ?? r.system)}, {runTime(r)}, {r.git_commit}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
            {run && (
              <dl className="mt-3 grid grid-cols-[5rem_minmax(0,1fr)] gap-x-3 gap-y-1 text-sm">
                <dt className="text-ink-soft">Model</dt>
                <dd>{shortModel(run.model)}</dd>
                <dt className="text-ink-soft">Code</dt>
                <dd>
                  {run.git_commit}
                  {run.git_dirty && <span className="text-ochre-ink"> with uncommitted changes</span>}
                </dd>
                <dt className="text-ink-soft">Folder</dt>
                <dd className="truncate" title={run.folder}>{run.folder}</dd>
              </dl>
            )}
          </li>
        )
      })}
    </ol>
  )
}

function NoRuns({ split }) {
  const label = SPLITS.find((s) => s.key === split)?.label.toLowerCase()
  const systems = isOrderSplit(split) ? ['multi_agent', 'multi_agent_orders'] : SYSTEM_ORDER.filter((s) => s !== 'multi_agent_orders')
  const isTest = split.endsWith('test')
  return (
    <div className="mt-8">
      <p className="font-semibold">No runs on the {label} yet.</p>
      {isTest ? (
        <>
          <p className="mt-2 max-w-[68ch] text-ink-soft">Run each system once on these tickets, after tuning is finished. From backend/:</p>
          <pre className="mt-3 w-fit max-w-full overflow-x-auto rounded-md border bg-sheet p-4 font-mono text-sm">
            {systems.map((s) => `python -m eval.run_eval --system ${s} --split ${split} --confirm-test`).join('\n')}
          </pre>
        </>
      ) : (
        <p className="mt-2 text-ink-soft">
          From backend/, run:{' '}
          <code className="font-mono text-sm">python -m eval.run_eval --system {systems[systems.length - 1]} --split {split}</code>
        </p>
      )}
    </div>
  )
}
