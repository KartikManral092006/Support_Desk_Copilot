# Frontend

React app for the support agent: an inbox and a ticket review page. It talks to the FastAPI backend through the Vite dev proxy (`/api` goes to `localhost:8000`), so no CORS setup is needed.

```bash
npm install
npm run dev      # http://localhost:5173
npm run build    # production build in dist/
npm run lint
```

Start the API first (`uvicorn app.main:app` from `backend/`).

## Pages

- `/` inbox: tickets filtered by status, and a form to add a new ticket.
- `/tickets/:id` review: customer message, agent steps (live while the run is going), draft with flagged claims marked, sources, and the approve / edit / escalate decision.
- `/evaluation` dashboard: saved evaluation runs compared side by side, per split.
- `/settings`: switch the chat model for new tickets; pipeline settings shown read-only.

## Charts

The evaluation charts are plain HTML and SVG, not a chart library. There are three forms: bars on one shared scale per metric, a heatmap built as an HTML table, and one dot per ticket. Each is small, and building them directly keeps them accessible as tables and on the same tokens as the rest of the app.

- Bars: every system in fern, with rows named directly, so no colour key is needed. Shares sit on a 0-100% track; times and tokens are scaled to the largest value.
- Confusion heatmap: one-hue fern ramp `#93B59D` to `#214D32`, checked with an ordinal-ramp validator (monotone lightness, steps at least 0.06 apart, light end at least 2:1 on white). Counts use ink on the two light steps and white on the three dark ones, all at least 4.5:1.
- Ticket outcomes: one dot per ticket. Routed correctly is a hollow ring, flagged is ochre, routed wrongly is oxblood. Ochre and oxblood pass the colour-vision checks as a pair; the ring's shape, the cell position and the row and column labels carry the meaning as well, so colour is never the only cue.
- Every chart has a table equivalent on the same page (the ticket-by-ticket table and the all-numbers table).

## Stack

Vite, React (JavaScript), React Router, Tailwind CSS v4, shadcn/ui with `"tsx": false` (button, input, textarea, label), Motion as the only animation library. UI library versions are pinned in `package.json`.

## Design

- Palette: ink `#1F2A2E`, paper `#F6F8F7`, fern `#3F6B4E` for actions, ochre `#A87B12` for reviewer flags, oxblood `#8C2F39` for escalations and errors.
- Type: Atkinson Hyperlegible Next for the interface, Literata for anything the customer reads or wrote (ticket text, drafts, help passages).
- A flagged claim gets an ochre highlight and wavy underline with a numbered note under the draft, like a proofreader's mark. Flags are placed with the same matching rule the backend uses to keep them (normalised text, at least 80% overlap).
- The draft cites passages as a whole, not per sentence, so citations are shown as a list of source numbers rather than inline markers.
- Motion is limited to live step arrival, the flag highlights drawing in when a run finishes, and the composer opening. It follows the system's reduced-motion setting.
