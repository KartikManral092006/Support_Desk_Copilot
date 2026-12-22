export const STATUS = {
  queued: { label: 'Waiting', tone: 'quiet' },
  running: { label: 'Working', tone: 'live' },
  awaiting_human: { label: 'Ready for review', tone: 'review' },
  escalated: { label: 'Escalated', tone: 'alert' },
  error: { label: 'Failed', tone: 'alert' },
  approved: { label: 'Approved', tone: 'done' },
  edited: { label: 'Approved with edits', tone: 'done' },
}

export const ACTIVE = new Set(['queued', 'running'])

export const ESCALATION_REASON = {
  triage: 'Triage judged that a person should handle this.',
  low_retrieval_score: 'No help article matched the question closely enough.',
  drafter: 'The drafter found that the help articles do not answer this.',
  reviewer: 'The reviewer asked for a person to take over.',
  invalid_output: 'The model returned unreadable output twice in a row.',
  model: 'The model chose to escalate.',
}

export const STEPS = [
  { agent: 'triage', name: 'Triage' },
  { agent: 'lookup', name: 'Look up orders' },
  { agent: 'retriever', name: 'Search help articles' },
  { agent: 'drafter', name: 'Draft reply' },
  { agent: 'reviewer', name: 'Check against sources' },
]

export function capitalize(text) {
  return text ? text[0].toUpperCase() + text.slice(1) : ''
}

export function docTitle(docId) {
  return capitalize(docId.replaceAll('-', ' '))
}

export function seconds(ms) {
  return `${(ms / 1000).toFixed(1)} s`
}

const relative = new Intl.RelativeTimeFormat('en', { numeric: 'auto' })
const clock = new Intl.DateTimeFormat('en', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })

export function whenAgo(iso, now = Date.now()) {
  const diff = (new Date(iso).getTime() - now) / 1000
  if (Math.abs(diff) < 45) return 'just now'
  if (Math.abs(diff) < 3600) return relative.format(Math.round(diff / 60), 'minute')
  if (Math.abs(diff) < 86400) return relative.format(Math.round(diff / 3600), 'hour')
  return clock.format(new Date(iso))
}

export function fullTime(iso) {
  return clock.format(new Date(iso))
}
