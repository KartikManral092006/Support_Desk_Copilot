# Support Desk Copilot

A multi-agent system that triages support tickets, drafts replies grounded in help documents, and escalates to a human when it is not confident. Runs free on local Ollama models; can switch to paid APIs by changing one value in `config.yaml`.

Full plan, hypotheses and evaluation design: [PROJECT_PLAN.md](PROJECT_PLAN.md).

## Status

| Phase | State |
|---|---|
| 0 - Setup | done: local model answers through LiteLLM |
| 1 - Data | done: 28 KB articles, 150 tickets (30 dev / 120 test, frozen); labels still need a human read-through, T084 and T119 especially |
| 2 - Baseline + eval harness | done: baseline run on dev and once on test |
| 3 - Multi-agent pipeline | done: triage, retriever, drafter, advisory reviewer; steps logged to SQLite; pauses for a human decision |
| 4 - Evaluation and failure analysis | in progress: baseline, pipeline and no-reviewer ablation run once each on test; variance check done (three dev runs identical); groundedness sheet and failure worksheet ready but not yet filled in; scoring script ready |
| 5 - Backend API | done: tickets, live step events (SSE), human decisions, config, eval summary |
| 6 - Frontend | done: inbox, ticket review, evaluation dashboard, settings (optional landing page not built) |
| 7 - Model comparison and delivery | not started: paid-model runs are optional and not done (no API key); results write-up, demo video and report to do |

Design changes made on the dev set, with evidence: [docs/dev_log.md](docs/dev_log.md).

Note from the dev set: top-1 retrieval scores for unanswerable tickets (0.66-0.76) overlap answerable ones (0.60-0.84), so `min_retrieval_score` alone cannot catch out-of-scope tickets.

## Setup (local, Ollama only)

Requirements: Python 3.10-3.12, [Ollama](https://ollama.com), Git. ([uv](https://docs.astral.sh/uv/) recommended.)

```bash
git clone https://github.com/KartikManral092006/Support_Desk_Copilot.git
cd Support_Desk_Copilot

# Python environment
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install -r backend/requirements.txt     # or: pip install -r backend/requirements.txt

# Local models (match config.yaml)
ollama pull qwen2.5:3b
ollama pull nomic-embed-text

cp .env.example .env    # only needed for paid APIs
```

Check it works (from `backend/`):

```bash
python scripts/hello_llm.py      # one call to the local model through LiteLLM
pytest                           # unit tests, no model needed
uvicorn app.main:app --reload    # then open http://localhost:8000/api/health
```

Build the help-doc index and check retrieval (from `backend/`):

```bash
python -m app.kb.ingest          # chunk + embed data/kb into storage/chroma (safe to re-run)
python scripts/check_retrieval.py 10   # top-3 passages for 10 dev tickets
```

Domain and user: [docs/problem_statement.md](docs/problem_statement.md). Data rules and labelling guide: [data/README.md](data/README.md).

## Using the API

Start the server from `backend/` with `uvicorn app.main:app`. The interactive docs are at http://localhost:8000/docs.

```bash
# submit a ticket; the pipeline runs in the background
curl -X POST localhost:8000/api/tickets -H 'Content-Type: application/json' \
     -d '{"subject": "kettle E1", "body": "my smartkettle shows E1, what does that mean?"}'

# watch each agent finish, then the pause for a human decision
curl -N localhost:8000/api/runs/<run_id>/events

# approve, edit (with "edited_body") or escalate the draft
curl -X POST localhost:8000/api/runs/<run_id>/decision -H 'Content-Type: application/json' -d '{"action": "approve"}'
```

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/tickets` | Create a ticket and queue a run; returns `ticket_id` and `run_id` |
| GET | `/api/tickets` | List tickets with status, category and urgency |
| GET | `/api/tickets/{ticket_id}` | Ticket with its latest run, steps, draft, flags and decision |
| GET | `/api/runs/{run_id}/events` | Server-sent events: `step_finished`, then `awaiting_human`, `run_finished` or `error` |
| POST | `/api/runs/{run_id}/decision` | `approve`, `edit` or `escalate`; one decision per run |
| GET | `/api/eval/summary` | Saved evaluation runs and their metrics (`?split=dev` or `test`) |
| GET | `/api/eval/runs/{folder}/tickets` | One saved run, ticket by ticket, joined with the gold labels |
| GET | `/api/config` | Current model and pipeline settings, plus the default model from `config.yaml` |
| GET | `/api/config/models` | Local Ollama chat models, and whether each paid provider's key is set (never the key itself) |
| PUT | `/api/config/model` | Switch the chat model until the server restarts |
| GET | `/api/health` | API and Ollama status |

Runs execute one at a time, because Ollama on a CPU serves one request at a time. The event stream replays finished steps, so it can be opened at any point, and it resumes from `Last-Event-ID` after a reconnect. The browser's `EventSource` reconnects automatically when a stream ends, so close it after the final event.

## Using the web app

Start the API (above), then in another terminal:

```bash
cd frontend
npm install
npm run dev      # http://localhost:5173, proxies /api to localhost:8000
```

The inbox lists tickets by status and has a form for pasting a new customer message. A ticket's page shows the customer message, each agent step as it finishes, the draft with the reviewer's flagged claims marked in the text, the passages the search returned (cited ones highlighted), and buttons to approve, edit or escalate. Escalated tickets get a box for writing the reply yourself.

The Evaluation page reads the saved runs in `backend/eval/results`. By default it compares the latest run of each system on the chosen split; any column can be switched to another run. It shows each ticket's routing outcome, the metrics behind H1 and H3, the triage confusion matrix, a ticket-by-ticket table for failure analysis, and every number as a table.

The Settings page switches the chat model for new tickets, from the models pulled in Ollama or a paid provider whose key is in `.env`. The switch lasts until the API restarts, and evaluation runs are not affected by it (use `--model` with `run_eval`). Pipeline settings are shown read-only, because changing them would make evaluation runs incomparable.

## Switching models

Edit `model.chat` in `config.yaml`, e.g. `openai/<model>` or `anthropic/<model>`, and put the matching key in `.env`; if it is missing, the API logs a warning at startup and `run_eval` refuses to start. Keep the embedding model, prompts and temperature fixed across experiments.

Local models must use the `ollama_chat/` prefix, e.g. `ollama_chat/qwen2.5:3b`. LiteLLM also accepts `ollama/`, which goes through Ollama's completion endpoint instead of its chat endpoint; the pipeline has only been tested through the chat endpoint, so `run_eval` and the Settings page refuse `ollama/`, and the API will not start with it in `config.yaml`.

Retrieval embeds queries through Ollama even when the chat model is a paid one, so every evaluation run needs Ollama. Before it starts, `run_eval` checks that Ollama is reachable, that the embedding model and a local chat model are pulled, and that the vector index was built with the configured embedding model from the current `data/kb`; if `data/kb` changed since the last ingest, it asks you to re-run `python -m app.kb.ingest`. Re-scoring a finished run with `--resume` needs neither Ollama nor a key.

## Layout

```
config.yaml          models, thresholds, paths
data/                knowledge base + ticket splits (see data/README.md)
backend/app/         FastAPI app, schemas, LLM wrapper, agents, graph, baseline, KB ingest
backend/eval/        metrics and experiment runner; results/ holds saved outputs
backend/tests/       unit tests (mock the model)
frontend/            React app: inbox, ticket review, evaluation (Vite, Tailwind, shadcn/ui, Motion)
storage/             local Chroma index and SQLite DB (git-ignored)
```

## Credits

Ollama, LiteLLM, LangGraph, Pydantic, Chroma, FastAPI, Uvicorn, pandas, scikit-learn, pytest.

Frontend: React, Vite, React Router, Tailwind CSS, shadcn/ui (Radix UI), Motion, class-variance-authority, clsx, tailwind-merge. Fonts: Atkinson Hyperlegible Next (Braille Institute) and Literata (TypeTogether), both under the SIL Open Font License, via Fontsource.
