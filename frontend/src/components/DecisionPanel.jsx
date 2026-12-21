import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { api } from '@/lib/api'

const DONE_MESSAGE = {
  approve: 'Reply approved.',
  edit: 'Your reply was saved and approved.',
  escalate: 'Ticket escalated.',
}

function ReplyEditor({ id, label, initial, submitLabel, busy, onSubmit, onCancel, note, focus = false }) {
  const [text, setText] = useState(initial)
  return (
    <form
      className="grid gap-3"
      onSubmit={(e) => {
        e.preventDefault()
        onSubmit(text)
      }}
    >
      <Label htmlFor={id}>{label}</Label>
      {note && <p className="-mt-1 text-sm text-ink-soft">{note}</p>}
      <Textarea
        id={id}
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={8}
        autoFocus={focus}
        className="min-h-48 bg-sheet font-serif text-lg md:text-lg"
      />
      <div className="flex flex-wrap gap-3">
        <Button type="submit" disabled={busy || !text.trim()}>
          {submitLabel}
        </Button>
        {onCancel && (
          <Button type="button" variant="ghost" onClick={onCancel} disabled={busy}>
            Cancel
          </Button>
        )}
      </div>
    </form>
  )
}

export function DecisionPanel({ run, draftText, onDecided }) {
  const [mode, setMode] = useState('choose')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function decide(action, editedBody) {
    setBusy(true)
    setError('')
    try {
      await api.decide(run.id, action, editedBody)
      await onDecided(DONE_MESSAGE[action])
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const failure = error && (
    <p role="alert" className="text-sm text-oxblood">
      {error}
    </p>
  )

  if (run.final_status === 'escalated' && !run.decision) {
    return (
      <div className="mt-6 grid gap-3">
        <ReplyEditor
          id="human-reply"
          label="Your reply to the customer"
          note={draftText ? 'Started from the copilot’s unapproved draft. Check every fact before saving.' : null}
          initial={draftText ?? ''}
          submitLabel={busy ? 'Saving…' : 'Save and approve reply'}
          busy={busy}
          onSubmit={(text) => decide('edit', text)}
        />
        {failure}
      </div>
    )
  }

  if (run.final_status !== 'awaiting_human' || run.decision) return null

  return (
    <div className="mt-6 grid gap-3">
      {mode === 'choose' && (
        <div className="flex flex-wrap gap-3">
          <Button onClick={() => decide('approve')} disabled={busy}>
            {busy ? 'Approving…' : 'Approve reply'}
          </Button>
          <Button variant="outline" onClick={() => setMode('edit')} disabled={busy}>
            Edit reply
          </Button>
          <Button
            variant="outline"
            onClick={() => setMode('escalate')}
            disabled={busy}
            className="border-oxblood/40 text-oxblood hover:bg-oxblood-wash hover:text-oxblood"
          >
            Escalate
          </Button>
        </div>
      )}

      {mode === 'edit' && (
        <ReplyEditor
          id="edited-reply"
          label="Edit the reply"
          focus
          initial={draftText}
          submitLabel={busy ? 'Saving…' : 'Save and approve reply'}
          busy={busy}
          onSubmit={(text) => decide('edit', text)}
          onCancel={() => setMode('choose')}
        />
      )}

      {mode === 'escalate' && (
        <div className="grid gap-3 rounded-md border border-oxblood/30 bg-oxblood-wash p-4">
          <p className="text-ink">Escalate this ticket to a person? The draft will not be used, and this cannot be undone.</p>
          <div className="flex flex-wrap gap-3">
            <Button variant="destructive" onClick={() => decide('escalate')} disabled={busy}>
              {busy ? 'Escalating…' : 'Escalate ticket'}
            </Button>
            <Button variant="ghost" onClick={() => setMode('choose')} disabled={busy}>
              Cancel
            </Button>
          </div>
        </div>
      )}

      {failure}
    </div>
  )
}
