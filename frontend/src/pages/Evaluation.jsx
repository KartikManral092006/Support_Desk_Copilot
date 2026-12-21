import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router'
import { ConfusionHeatmap } from '@/components/eval/ConfusionHeatmap'
import { MetricPanel } from '@/components/eval/MetricPanel'
import { OutcomeGrid, OutcomeLegend } from '@/components/eval/OutcomeGrid'
import { ResultsTable } from '@/components/eval/ResultsTable'
import { TicketTable } from '@/components/eval/TicketTable'
import { api } from '@/lib/api'
import { SECTIONS, SYSTEM_NAME, SYSTEM_ORDER, counts, defaultSelection, runLabel, runTime, shortModel } from '@/lib/evaluation'
import { cn } from '@/lib/utils'

const SPLITS = [
  { key: 'dev', label: 'Dev set' },
  { key: 'test', label: 'Test set' },
]

export function EvaluationRoute() {
  const [params, setParams] = useSearchParams()
  const split = params.get('split') === 'test' ? 'test' : 'dev'
  return (
    <div className="mx-auto w-full max-w-[90rem] px-5 py-8 md:px-8 md:py-10">
      <h1 className="text-3xl font-semibold tracking-tight">Evaluation</h1>
      <p className="mt-2 max-w-[68ch] text-ink-soft">
        How each system did on the labelled tickets, read from the saved runs in backend/eval/results.
      </p>
      <nav aria-label="Ticket split" className="mt-6 flex gap-1 border-b">
        {SPLITS.map((s) => (
          <button
            key={s.key}
            type="button"
            aria-current={s.key === split ? 'page' : undefined}
            onClick={() => setParams(s.key === 'dev' ? {} : { split: s.key }, { replace: true })}
            className={cn(
              '-mb-px border-b-2 px-3 py-2.5 text-sm',
              s.key === split ? 'border-fern font-semibold text-ink' : 'border-transparent text-ink-soft hover:text-ink',
            )}
          >
            {s.label}
          </button>
        ))}
      </nav>
      <Evaluation key={split} split={split} />
    </div>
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
  const loadingRows = columns.some((c) => !(c.folder in rowsByFolder))

  return (
    <div className="mt-8 grid grid-cols-1 gap-14">
      <section aria-labelledby="runs-heading">
        <h2 id="runs-heading" className="text-xl font-semibold">Runs compared</h2>
        <Caution split={split} n={n} />
        <RunPicker runs={runs} selection={selection} onChange={setSelection} columns={columns} />
      </section>

      {SECTIONS.map((section) => (
        <section key={section.id} aria-labelledby={`${section.id}-heading`}>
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
            {section.metrics.map((metric) => (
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
        </section>
      ))}

      <section aria-labelledby="tickets-heading">
        <h2 id="tickets-heading" className="text-xl font-semibold">Ticket by ticket</h2>
        <p className="mt-1 mb-5 max-w-[68ch] text-ink-soft">
          Every ticket and what each run did with it. Use this to find the cause of each routing mistake.
        </p>
        <div className={cn(loadingRows && 'opacity-60')}>
          <TicketTable columns={columns} rowsByFolder={rowsByFolder} />
        </div>
      </section>

      <section aria-labelledby="numbers-heading">
        <h2 id="numbers-heading" className="text-xl font-semibold">All numbers</h2>
        <p className="mt-1 mb-5 max-w-[68ch] text-ink-soft">The same results as a table, with the raw escalation counts.</p>
        <ResultsTable columns={columns} n={n} />
      </section>
    </div>
  )
}

function Caution({ split, n }) {
  if (!n) return null
  const swing = n.shouldEscalate ? Math.round(100 / n.shouldEscalate) : null
  return (
    <p className="mt-2 max-w-[72ch] text-ink-soft">
      {split === 'dev'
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
  return (
    <div className="mt-8">
      <p className="font-semibold">No {split === 'test' ? 'test-set' : 'dev-set'} runs yet.</p>
      {split === 'test' ? (
        <>
          <p className="mt-2 max-w-[68ch] text-ink-soft">
            Run each system once on the test set, after the label read-through. From backend/:
          </p>
          <pre className="mt-3 w-fit max-w-full overflow-x-auto rounded-md border bg-sheet p-4 font-mono text-sm">
            {SYSTEM_ORDER.map((s) => `python -m eval.run_eval --system ${s} --split test --confirm-test`).join('\n')}
          </pre>
        </>
      ) : (
        <p className="mt-2 text-ink-soft">
          From backend/, run: <code className="font-mono text-sm">python -m eval.run_eval --system baseline --split dev</code>
        </p>
      )}
    </div>
  )
}
