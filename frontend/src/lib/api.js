export class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}

async function request(path, options = {}) {
  let response
  try {
    response = await fetch(path, {
      ...options,
      headers: { 'Content-Type': 'application/json', ...options.headers },
    })
  } catch {
    throw new ApiError(0, 'Could not reach the API. Start it with: uvicorn app.main:app --port 8000')
  }
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = body?.detail
    const message = Array.isArray(detail) ? detail.map((d) => d.msg).join('; ') : detail
    throw new ApiError(response.status, message || `The API answered ${response.status}`)
  }
  return body
}

export const api = {
  health: () => request('/api/health'),
  listTickets: () => request('/api/tickets').then((r) => r.tickets),
  getTicket: (id) => request(`/api/tickets/${encodeURIComponent(id)}`),
  createTicket: (subject, body, senderEmail) =>
    request('/api/tickets', {
      method: 'POST',
      body: JSON.stringify({ subject, body, sender_email: senderEmail || null }),
    }),
  config: () => request('/api/config'),
  models: () => request('/api/config/models'),
  switchModel: (chat) => request('/api/config/model', { method: 'PUT', body: JSON.stringify({ chat }) }),
  evalRuns: (split) => request(`/api/eval/summary?split=${encodeURIComponent(split)}`).then((r) => r.runs),
  evalTickets: (folder) => request(`/api/eval/runs/${encodeURIComponent(folder)}/tickets`).then((r) => r.tickets),
  decide: (runId, action, editedBody) =>
    request(`/api/runs/${encodeURIComponent(runId)}/decision`, {
      method: 'POST',
      body: JSON.stringify({ action, edited_body: editedBody ?? null }),
    }),
}

const FINAL_EVENTS = ['awaiting_human', 'run_finished']

export function followRun(runId, { onStep, onFinish, onLost }) {
  const source = new EventSource(`/api/runs/${encodeURIComponent(runId)}/events`)
  let done = false

  const finish = (event) => {
    done = true
    source.close()
    onFinish(JSON.parse(event.data))
  }

  source.addEventListener('step_finished', (event) => onStep(JSON.parse(event.data)))
  FINAL_EVENTS.forEach((name) => source.addEventListener(name, finish))
  source.addEventListener('error', (event) => {
    if (event.data) {
      finish(event)
    } else if (!done && source.readyState === EventSource.CLOSED) {
      onLost?.()
    }
  })

  return () => {
    done = true
    source.close()
  }
}
