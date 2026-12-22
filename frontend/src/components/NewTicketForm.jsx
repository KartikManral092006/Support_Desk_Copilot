import { useState } from 'react'
import { useNavigate } from 'react-router'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { api } from '@/lib/api'

const MAX_SUBJECT = 200
const MAX_BODY = 5000

export function NewTicketForm({ onCancel, onCreated, bare = false }) {
  const navigate = useNavigate()
  const [subject, setSubject] = useState('')
  const [email, setEmail] = useState('')
  const [body, setBody] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)

  async function submit(event) {
    event.preventDefault()
    if (!body.trim()) {
      setError('Paste the customer’s message before adding the ticket.')
      return
    }
    setSending(true)
    setError('')
    try {
      const created = await api.createTicket(subject.trim(), body.trim(), email.trim())
      onCreated?.(created)
      navigate(`/tickets/${created.ticket_id}`)
    } catch (err) {
      setError(err.message)
      setSending(false)
    }
  }

  return (
    <form onSubmit={submit} className={bare ? 'grid gap-5' : 'grid gap-5 rounded-md border bg-sheet p-5 md:p-6'} noValidate>
      {!bare && (
        <div>
          <h2 className="text-xl font-semibold">New ticket</h2>
          <p className="mt-1 text-sm text-ink-soft">
            Paste a customer message. The copilot will triage it, search the help articles and draft a reply for you to
            check.
          </p>
        </div>
      )}

      <div className="grid gap-2">
        <Label htmlFor="ticket-email">Customer email</Label>
        <Input
          id="ticket-email"
          type="email"
          autoComplete="off"
          value={email}
          maxLength={254}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="Optional. Lets the copilot look up this customer's orders"
          className="bg-sheet"
        />
      </div>

      <div className="grid gap-2">
        <Label htmlFor="ticket-subject">Subject</Label>
        <Input
          id="ticket-subject"
          value={subject}
          maxLength={MAX_SUBJECT}
          onChange={(e) => setSubject(e.target.value)}
          placeholder="Optional"
          className="bg-sheet"
        />
      </div>

      <div className="grid gap-2">
        <div className="flex items-baseline justify-between gap-4">
          <Label htmlFor="ticket-body">Customer message</Label>
          <span className="text-xs text-ink-soft" aria-live="polite">
            {body.length > MAX_BODY * 0.8 ? `${MAX_BODY - body.length} characters left` : ''}
          </span>
        </div>
        <Textarea
          id="ticket-body"
          value={body}
          maxLength={MAX_BODY}
          onChange={(e) => setBody(e.target.value)}
          rows={bare ? 10 : 7}
          aria-invalid={Boolean(error) && !body.trim()}
          aria-describedby={error ? 'ticket-error' : undefined}
          className={bare ? 'min-h-72 bg-sheet font-serif text-lg md:text-lg' : 'min-h-40 bg-sheet font-serif text-lg md:text-lg'}
        />
      </div>

      {error && (
        <p id="ticket-error" role="alert" className="text-sm text-oxblood">
          {error}
        </p>
      )}

      <div className="flex flex-wrap gap-3">
        <Button type="submit" disabled={sending}>
          {sending ? 'Adding ticket…' : 'Add ticket'}
        </Button>
        {onCancel && (
          <Button type="button" variant="ghost" onClick={onCancel}>
            Cancel
          </Button>
        )}
      </div>
    </form>
  )
}
