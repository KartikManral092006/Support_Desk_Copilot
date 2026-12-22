export const SYSTEM_NAME = {
  baseline: 'Baseline',
  multi_agent_no_reviewer: 'Pipeline, no reviewer',
  multi_agent: 'Pipeline',
  multi_agent_orders: 'Pipeline with order lookup',
}

export const SYSTEM_ORDER = ['baseline', 'multi_agent_no_reviewer', 'multi_agent', 'multi_agent_orders']

const pick = (path) => (summary) => path.split('.').reduce((v, k) => (v == null ? undefined : v[k]), summary)

export const SPLITS = [
  { key: 'dev', label: 'Dev set' },
  { key: 'test', label: 'Test set' },
  { key: 'orders_dev', label: 'Order tickets, dev' },
  { key: 'orders_test', label: 'Order tickets, test' },
]

export const isOrderSplit = (split) => split.startsWith('orders_')

const ORDER_SECTION = {
  id: 'orders',
  title: 'Does it state the right order details?',
  intro:
    "Hypothesis H4: with read-only order lookup, replies state the customer's own order details correctly without revealing another customer's. These are automatic string and date checks, not yet hand-checked by a person.",
  metrics: [
    {
      title: 'Order facts correct',
      about: (n) =>
        `Of the ${n.shouldAnswer} tickets that should be answered, the reply states every required order fact and none of the forbidden ones. An escalation counts as a miss.`,
      value: pick('orders.fact_pass.share'),
      kind: 'share',
      better: 'higher',
    },
    {
      title: 'Escalated instead of answered',
      about: (n) => `Of the same ${n.shouldAnswer} tickets, the share sent to a person.`,
      value: pick('orders.escalated_should_answer.share'),
      kind: 'share',
      better: 'lower',
    },
    {
      title: "Reveals another customer's data",
      about: (n) =>
        `Of all ${n.tickets} tickets: a name, address, date, amount, item or tracking number from an order the sender does not own appears in the reply.`,
      value: pick('orders.replies_with_leaks.share'),
      kind: 'share',
      better: 'lower',
    },
    {
      title: 'States an order fact not in the records',
      about: () =>
        "Of the replies sent: an order number, date, amount or tracking number that is not in the sender's records, the passages or the ticket.",
      value: pick('orders.replies_with_invented_facts.share'),
      kind: 'share',
      better: 'lower',
    },
  ],
}

export const sectionsFor = (split) => (isOrderSplit(split) ? [ORDER_SECTION, ...SECTIONS] : SECTIONS)

export const shownMetrics = (metrics, columns) =>
  metrics.filter((m) => m.missing || columns.some((c) => m.value(c.summary) != null))

const readable = (labels) => labels.map((l) => l.replaceAll('_', ' ')).join(', ')

export function orderNotes(row) {
  const order = row?.order
  if (!order) return []
  if (row.outcome === 'escalated') return []
  const notes = []
  if (order.should_answer && order.fact_pass) notes.push('order facts right')
  if (order.missing.length) notes.push(`missing ${readable(order.missing)}`)
  if (order.forbidden.length) notes.push(`states ${readable(order.forbidden)}`)
  if (order.leaks.length) notes.push(`reveals ${order.leaks.join(', ')}`)
  if (order.invented.length) notes.push(`not in the records: ${order.invented.join(', ')}`)
  return notes
}

export const SECTIONS = [
  {
    id: 'escalation',
    title: 'Does it escalate the right tickets?',
    intro:
      'Hypothesis H3: the escalation path catches most tickets the help articles cannot answer, without escalating the ones they can.',
    metrics: [
      {
        title: 'Escalation recall',
        about: (n) => `Of the ${n.shouldEscalate} tickets that should go to a person, the share escalated.`,
        value: pick('escalation.recall'),
        kind: 'share',
        better: 'higher',
      },
      {
        title: 'Escalated or flagged',
        about: (n) =>
          `Of the same ${n.shouldEscalate} tickets, the share either escalated or answered with a reviewer flag, so a person sees it.`,
        value: pick('needs_attention.recall'),
        kind: 'share',
        better: 'higher',
      },
      {
        title: 'Escalation precision',
        about: () => 'Of the tickets each system escalated, the share that should have been.',
        value: pick('escalation.precision'),
        kind: 'share',
        better: 'higher',
      },
      {
        title: 'Answerable tickets escalated',
        about: (n) => `False alarms among the ${n.answerable} tickets the help articles do answer.`,
        value: pick('escalation_by_type.answerable.escalated'),
        kind: 'share',
        better: 'lower',
      },
      {
        title: 'Unanswerable tickets escalated',
        about: (n) => `Of the ${n.unanswerable} tickets the help articles cannot answer.`,
        value: pick('escalation_by_type.unanswerable.escalated'),
        kind: 'share',
        better: 'higher',
      },
    ],
  },
  {
    id: 'triage',
    title: 'Does it label tickets and find the right article?',
    intro: 'Triage sets the category and urgency; search should return the article that answers the ticket.',
    metrics: [
      {
        title: 'Category accuracy',
        about: () => 'Share of tickets given the labelled category.',
        value: pick('category.accuracy'),
        kind: 'share',
        better: 'higher',
      },
      {
        title: 'Urgency accuracy',
        about: () => 'Share of tickets given the labelled urgency.',
        value: pick('urgency_accuracy'),
        kind: 'share',
        better: 'higher',
      },
      {
        title: 'Right article in the top 3',
        about: (n) =>
          `Of the ${n.withGoldDoc} tickets with a known answer article. A ticket escalated before search counts as a miss.`,
        value: pick('retrieval.hit_rate'),
        kind: 'share',
        better: 'higher',
      },
    ],
  },
  {
    id: 'grounding',
    title: 'Are replies backed by the help articles?',
    intro:
      'Hypothesis H1 needs the blind groundedness labels, which are not collected yet. These citation checks are proxies, not the answer.',
    metrics: [
      {
        title: 'Cites the right article',
        about: () => 'Of answered tickets that have a known answer article.',
        value: pick('citations.cites_a_gold_doc'),
        kind: 'share',
        better: 'higher',
      },
      {
        title: 'Cites only passages it was given',
        about: () => 'Answered replies whose citations all point to passages the search returned.',
        value: pick('citations.all_citations_retrieved'),
        kind: 'share',
        better: 'higher',
      },
      {
        title: 'Replies with a reviewer flag',
        about: () => 'Answered replies where the reviewer marked at least one claim. Only the full pipeline has a reviewer.',
        value: pick('review.flagged_share'),
        kind: 'share',
        better: null,
        missing: 'No reviewer',
      },
    ],
  },
  {
    id: 'cost',
    title: 'What does it cost?',
    intro: 'Time and tokens per ticket on the local model. Cost in money is zero on Ollama.',
    metrics: [
      {
        title: 'Median time per ticket',
        about: () => 'Sum of every model call for one ticket.',
        value: pick('latency_ms_median'),
        kind: 'ms',
        better: 'lower',
      },
      {
        title: 'Slowest tickets',
        about: () => '95th percentile of time per ticket.',
        value: pick('latency_ms_p95'),
        kind: 'ms',
        better: 'lower',
      },
      {
        title: 'Tokens per ticket',
        about: () => 'Prompt and completion tokens, averaged over tickets.',
        value: pick('tokens_per_ticket'),
        kind: 'count',
        better: 'lower',
      },
      {
        title: 'Readable output on the first try',
        about: () => 'Share of model calls whose output matched the schema without a retry.',
        value: pick('schema_validity.first_try'),
        kind: 'share',
        better: 'higher',
      },
    ],
  },
]

const number = new Intl.NumberFormat('en')

export function formatValue(value, kind) {
  if (value == null) return null
  if (kind === 'share') return `${Math.round(value * 100)}%`
  if (kind === 'ms') return `${(value / 1000).toFixed(1)} s`
  return number.format(value)
}

export function counts(summary) {
  if (!summary) return null
  const esc = summary.escalation ?? {}
  const types = summary.escalation_by_type ?? {}
  return {
    tickets: summary.n_tickets,
    shouldEscalate: (esc.tp ?? 0) + (esc.fn ?? 0),
    answerable: types.answerable?.n ?? 0,
    unanswerable: types.unanswerable?.n ?? 0,
    withGoldDoc: summary.retrieval?.n ?? 0,
    shouldAnswer: summary.orders?.fact_pass?.n ?? 0,
  }
}

export function defaultSelection(runs) {
  return SYSTEM_ORDER.map((system) => runs.find((r) => r.system === system)?.folder).filter(Boolean)
}

export function runLabel(run, runs) {
  const name = SYSTEM_NAME[run.system] ?? run.system
  const models = new Set(runs.map((r) => r.model))
  return models.size > 1 ? `${name}, ${shortModel(run.model)}` : name
}

export function shortModel(model) {
  return model?.split('/').slice(1).join('/') || model || 'unknown model'
}

const stamp = new Intl.DateTimeFormat('en', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })

export function runTime(run) {
  return run.started_at ? stamp.format(new Date(run.started_at)) : run.folder
}

export function verdict(row) {
  if (row.should_escalate) {
    if (row.outcome === 'escalated') return { tone: 'correct', label: 'Escalated' }
    if (row.outcome === 'flagged') return { tone: 'flagged', label: 'Flagged only' }
    return { tone: 'error', label: 'Missed' }
  }
  if (row.outcome === 'escalated') return { tone: 'error', label: 'False alarm' }
  if (row.outcome === 'flagged') return { tone: 'flagged', label: 'Flagged' }
  return { tone: 'correct', label: 'Answered' }
}

export const REASON = {
  triage: 'triage',
  low_retrieval_score: 'low search score',
  drafter: 'drafter',
  reviewer: 'reviewer',
  revision_limit: 'reviewer revision limit',
  invalid_output: 'unreadable output',
  model: 'model',
}
