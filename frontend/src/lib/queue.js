import { ACTIVE } from '@/lib/labels'

export const LANES = [
  { key: 'review', label: 'Ready for review', tone: 'review', match: (s) => s === 'awaiting_human' },
  { key: 'escalated', label: 'Escalated', tone: 'alert', match: (s) => s === 'escalated' },
  { key: 'working', label: 'Working', tone: 'live', match: (s) => ACTIVE.has(s) },
  { key: 'resolved', label: 'Resolved', tone: 'done', match: (s) => s === 'approved' || s === 'edited' },
  { key: 'failed', label: 'Failed', tone: 'alert', match: (s) => s === 'error' },
]

export const BOARD_ORDER = ['working', 'review', 'escalated', 'resolved', 'failed']

export function laneOf(status) {
  return LANES.find((l) => l.match(status))
}

export function needsYou(ticket) {
  return ticket.status === 'awaiting_human' || ticket.status === 'escalated'
}

export const REASON_SHORT = {
  triage: 'Triage asked for a person',
  low_retrieval_score: 'No close help article',
  drafter: 'Articles do not answer it',
  reviewer: 'Reviewer asked for a person',
  invalid_output: 'Unreadable model output',
  model: 'Model chose to escalate',
}

export function reasonOf(ticket) {
  if (ticket.escalation_reason) return REASON_SHORT[ticket.escalation_reason] ?? ticket.escalation_reason
  if (ticket.status === 'escalated') return 'Escalated by a person'
  return null
}

export const CATEGORY_ORDER = ['billing', 'shipping', 'returns', 'account', 'technical', 'other']
export const URGENCY_ORDER = ['high', 'medium', 'low']

export function rank(list, value) {
  const i = list.indexOf(value)
  return i === -1 ? list.length : i
}

export function plural(n, word) {
  return `${n} ${word}${n === 1 ? '' : 's'}`
}

export function queueSummary(tickets) {
  const review = tickets.filter((t) => t.status === 'awaiting_human').length
  const escalated = tickets.filter((t) => t.status === 'escalated').length
  const working = tickets.filter((t) => ACTIVE.has(t.status)).length
  const parts = []
  if (review) parts.push(`${plural(review, 'draft')} ready for review`)
  if (escalated) parts.push(`${escalated} escalated`)
  if (working) parts.push(`${working} in progress`)
  if (!parts.length) return 'Nothing needs you right now.'
  const text = parts.join(', ')
  return `${text[0].toUpperCase()}${text.slice(1)}.`
}

export function byNeed(a, b) {
  const lane = (t) => (t.status === 'escalated' ? 0 : 1)
  return (
    lane(a) - lane(b) ||
    rank(URGENCY_ORDER, a.urgency) - rank(URGENCY_ORDER, b.urgency) ||
    new Date(a.created_at) - new Date(b.created_at)
  )
}
