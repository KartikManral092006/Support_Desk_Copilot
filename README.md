# Support Desk Copilot

A multi-agent system that triages support tickets, drafts replies grounded in help documents, and escalates to a human when it is not confident. Runs free on local Ollama models; can switch to paid APIs by changing one value in `config.yaml`.

Full plan, hypotheses and evaluation design: [PROJECT_PLAN.md](PROJECT_PLAN.md).

## Status

| Phase | State |
|---|---|
| 0 - Setup | done: local model answers through LiteLLM |
| 1 - Data | done: 28 KB articles, 150 tickets (30 dev / 120 test, frozen); labels need a human read-through |
| 2 - Baseline + eval harness | done on dev; one test-set run pending after the label read-through |
| 3 - Multi-agent pipeline | done: triage, retriever, drafter, advisory reviewer; steps logged to SQLite; pauses for a human decision |
| 4 - Evaluation and failure analysis | not started |
| 5 - Backend API | health endpoint only |
| 6 - Frontend | not started |
| 7 - Model comparison and delivery | not started |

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

## Switching models

Edit `model.chat` in `config.yaml`, e.g. `openai/<model>` or `anthropic/<model>`, and put the matching key in `.env`. Keep the embedding model, prompts and temperature fixed across experiments.

## Layout

```
config.yaml          models, thresholds, paths
data/                knowledge base + ticket splits (see data/README.md)
backend/app/         FastAPI app, schemas, LLM wrapper, agents, graph, baseline, KB ingest
backend/eval/        metrics and experiment runner; results/ holds saved outputs
backend/tests/       unit tests (mock the model)
frontend/            React app (Phase 6)
storage/             local Chroma index and SQLite DB (git-ignored)
```

## Credits

Ollama, LiteLLM, LangGraph, Pydantic, Chroma, FastAPI, Uvicorn, pandas, scikit-learn, pytest. Frontend credits will be added in Phase 6.
