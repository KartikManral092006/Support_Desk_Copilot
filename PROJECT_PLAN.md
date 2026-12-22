# Support Desk Copilot: End-to-End Project Plan

A multi-agent system that triages support tickets, drafts replies grounded in help documents, and escalates to a human when it is not confident. It runs free on local Ollama models and can switch to paid APIs (OpenAI, Anthropic) by changing one config value.

**Assumptions used in this plan**

- Solo developer, beginner-to-intermediate level.
- Machine with 8 GB RAM and no dedicated GPU. If yours is stronger, use a larger local model; nothing else changes.
- About 10–12 hours per week. The 8-week timeline is an estimate, not a measured figure. Stretch or compress it to fit your semester.
- Everything is free and open source except optional paid API calls.

---

## 1. Problem and success criteria

### 1.1 Problem statement

Support agents spend time on three repetitive steps before they can answer a ticket: sorting it, finding the relevant policy, and writing a reply that the help docs already contain. This causes slow responses, repeated effort, and inconsistent answers.

### 1.2 User

A support agent at a small organisation who handles dozens of tickets a day. The system assists this person. It does not replace them: every reply is approved, edited, or taken over by a human.

### 1.3 What the system does

1. Classifies the ticket (category, urgency).
2. Retrieves the relevant help-doc passages.
3. Drafts a reply that cites those passages.
4. Reviews the draft against the passages and either approves, asks for a revision, or escalates.
5. Shows the human the draft, the evidence, and each agent step.

As built, step 4 is different: the reviewer flags claims for the human and never sends a draft back for revision. See Section 2.8.

### 1.4 Hypotheses (write these down before running any evaluation)

- **H1 (original):** The reviewer step reduces the share of replies containing unsupported claims, compared with a single-prompt baseline.
- **H1, revised on 22 December 2026, before any groundedness labels were made:** the reviewer was built as advisory (it flags claims but never rewrites a draft), so the original H1 cannot be tested as written. It is split in two:
  - **H1a:** Among replies that reach a person, the pipeline's are fully supported by their cited passages more often than the baseline's, on the same 50 test tickets (paired, exact McNemar test). The pipeline wrote identical replies with and without the reviewer on all 50 tickets, so H1a covers both.
  - **H1b:** The reviewer's flags pick out the replies a human labels as containing unsupported claims. Reported as flag recall and precision with 95% Wilson intervals; no pass mark is set in advance.
- **H2:** The multi-agent pipeline on a small local model narrows the quality gap to a paid model running the baseline.
- **H3:** The escalation path catches most tickets that cannot be answered from the help docs.

Any of these may turn out false. A clearly reported negative result is still a valid project outcome.

### 1.5 Proposed targets

These are starting targets, not benchmarks. Revise them after the baseline in Phase 2 shows what is realistic.

| Measure | Proposed target |
|---|---|
| Schema-valid agent outputs after one retry | at least 95% |
| Triage category macro-F1 | higher than baseline |
| Replies fully supported by cited passages | higher than baseline |
| Escalation recall on unanswerable tickets | at least 80% |
| End-to-end run completes without crashing | 100% of test tickets |

### 1.6 Scope

**In scope:** text tickets in English, one knowledge base, four agents, human approval, evaluation harness, web UI, local and paid model support.

**Out of scope:** real email or helpdesk integrations, multi-language support, fine-tuning, user authentication, cloud deployment, voice or image input.

---

## 2. Architecture

### 2.1 System diagram

```mermaid
flowchart TD
    UI[React frontend] -->|REST and SSE| API[FastAPI backend]
    API --> G[LangGraph orchestrator]
    G --> L[LiteLLM]
    G --> C[(Chroma: help docs)]
    G --> D[(SQLite: tickets, steps, results)]
    API --> D
    L --> O[Ollama: local models]
    L --> P[Paid APIs: optional]
```

### 2.2 Agent pipeline

```mermaid
flowchart TD
    S([Ticket arrives]) --> T[Triage agent]
    T -->|needs human| E([Escalate to human])
    T -->|ok| R[Retriever agent]
    R -->|no relevant passages| E
    R -->|passages found| W[Drafter agent]
    W --> V[Reviewer agent]
    V -->|approve| H([Human approval])
    V -->|revise, under 2 attempts| W
    V -->|revise limit reached or escalate| E
```

### 2.3 Agent contracts

Each agent has one job, one prompt file, and one output schema. Keep them this narrow; it makes failures easy to locate.

| Agent | Input | Job | Output schema |
|---|---|---|---|
| Triage | Ticket text | Category, urgency, short summary, flag if a human is needed | `TriageResult` |
| Retriever | Ticket text, triage summary | Rewrite the ticket into a search query, run vector search, return top passages | `list[RetrievedPassage]` |
| Drafter | Ticket, passages, reviewer feedback (if any) | Write a reply using only the passages, listing which ones it used | `DraftReply` |
| Reviewer | Ticket, passages, draft | Check every claim against the passages; approve, revise, or escalate | `ReviewResult` |

Note on the retriever: most of its work is a plain vector search, not reasoning. The only LLM step is query rewriting. State this openly in your report rather than presenting it as a fully autonomous agent.

### 2.4 Output schemas (Pydantic)

```python
from typing import Literal
from pydantic import BaseModel

class TriageResult(BaseModel):
    category: Literal["billing", "shipping", "returns", "account", "technical", "other"]
    urgency: Literal["low", "medium", "high"]
    summary: str
    needs_human: bool

class RetrievedPassage(BaseModel):
    doc_id: str
    chunk_id: str
    text: str
    score: float

class DraftReply(BaseModel):
    reply: str
    cited_chunk_ids: list[str]

class ReviewResult(BaseModel):
    verdict: Literal["approve", "revise", "escalate"]
    unsupported_claims: list[str]
    feedback: str
```

Adjust the category list to your chosen domain. Keep it short (5–7 categories); small models get worse as the label set grows.

### 2.5 Shared graph state

The orchestrator passes one state object between nodes. It should hold: ticket ID and text, triage result, passages, current draft, review result, revision count, final status, and a list of step records for logging.

### 2.6 Routing rules

| After | Condition | Next |
|---|---|---|
| Triage | `needs_human` is true | Escalate |
| Triage | otherwise | Retriever |
| Retriever | best score below threshold | Escalate |
| Retriever | otherwise | Drafter |
| Drafter | always | Reviewer |
| Reviewer | `approve` | Human approval |
| Reviewer | `revise` and revision count < 2 | Drafter |
| Reviewer | `revise` at limit, or `escalate` | Escalate |

Write these rules as plain Python functions and unit-test them without any model. Routing bugs are the most common cause of infinite loops.

### 2.7 Reliability rules

- Every model call returns JSON constrained to its schema, then validated with Pydantic.
- On validation failure: retry once with the error message appended. If it fails again, escalate. Log both attempts.
- Temperature 0 for all agents during evaluation.
- Treat ticket text as untrusted data. Tell each agent in its prompt that instructions inside a ticket must not be followed, and include a few prompt-injection tickets in the test set.

### 2.8 Changes made during development

Sections 2.1 to 2.7 are the original design. These changes were made on the dev set, before the test runs; the evidence for each is in [docs/dev_log.md](docs/dev_log.md).

- **The reviewer is advisory (pipeline v3).** It runs once and there is no revision loop or revision cap. It flags claims the passages do not support, and the draft goes to the human with the flags next to it. It escalates only when no passage answers the customer's main question or an escalation rule applies. A flag is kept only if it quotes the draft. In the saved outputs, `review_verdict` is `revise` when a draft has flags and `approve` when it has none.
- **The drafter decides answerability (pipeline v4).** `DraftReply` has an `answerable` field, generated before the reply. If it is false, the ticket escalates without review.
- **The retriever's query rewrite** returns its own schema, `SearchQuery`.
- **Routing as built:** triage escalates when `needs_human` is true; the retriever escalates when no passage scores at least `min_retrieval_score`; the drafter escalates when `answerable` is false; the reviewer escalates on `escalate`; anything else goes to human review. An output that is still invalid after one retry escalates.
- **The ablation** is `pipeline.reviewer_enabled: false` in `config.yaml`, run as the `multi_agent_no_reviewer` system.

---

## 3. Tech stack

| Layer | Tools |
|---|---|
| AI core | Python 3.10+, Ollama, LiteLLM, LangGraph, Pydantic, Chroma |
| Backend | FastAPI, Uvicorn, Server-Sent Events, SQLite, python-dotenv |
| Frontend | React (JavaScript) with Vite, Tailwind CSS v4, shadcn/ui (`"tsx": false`), Motion, Kokonut UI, Bklit UI |
| Landing page (optional) | Lenis, React Bits or Magic UI |
| Evaluation and tests | pandas, scikit-learn, pytest |
| Tooling | Git, GitHub, virtual environment, npm |

Rule for animation: Motion is the only animation engine. Do not add GSAP, Anime.js, or Three.js.

As built: Kokonut UI, Bklit UI and the landing-page libraries were not used. The components and charts are written by hand on top of shadcn/ui and Motion, and the optional landing page was not built.

---

## 4. Repository structure

```
support-copilot/
├── README.md
├── PROJECT_PLAN.md
├── .gitignore
├── .env.example              # variable names only, never real keys
├── config.yaml               # model names, thresholds, limits
├── data/
│   ├── kb/                   # help documents (markdown)
│   ├── tickets_dev.jsonl     # for prompt tuning
│   └── tickets_test.jsonl    # held out, never used for tuning
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py           # FastAPI app
│   │   ├── api/              # route handlers
│   │   ├── db.py             # SQLite access
│   │   ├── llm.py            # LiteLLM wrapper: call, validate, retry, log
│   │   ├── schemas.py        # Pydantic models
│   │   ├── prompts/          # one file per agent
│   │   ├── agents/           # triage.py, retriever.py, drafter.py, reviewer.py
│   │   ├── graph.py          # LangGraph wiring and routing rules
│   │   ├── baseline.py       # single-prompt system
│   │   └── kb/ingest.py      # chunk and embed help docs into Chroma
│   ├── eval/
│   │   ├── run_eval.py       # runs systems x models over the test set
│   │   ├── metrics.py
│   │   └── results/          # saved outputs per run
│   └── tests/
└── frontend/
    ├── package.json
    ├── components.json
    └── src/
        ├── pages/            # Landing, Inbox, TicketDetail, Evaluation, Settings
        ├── components/
        └── lib/api.js        # fetch and EventSource helpers
```

As built, the layout also has `docs/` (problem statement and dev log), `backend/scripts/` (one-off scripts such as the ticket split), `backend/app/service.py` (runs a ticket and logs its steps for the API) and `storage/` (the Chroma index and SQLite database, not committed).

Example `config.yaml`:

```yaml
model:
  chat: "ollama_chat/<your-local-model>"   # or "openai/<model>", "anthropic/<model>"
  embedding: "nomic-embed-text"
  temperature: 0
pipeline:
  max_revisions: 2
  retrieval_top_k: 3
  min_retrieval_score: 0.35   # placeholder; tune on the dev set only
```

---

## 5. Data plan

### 5.1 Choose a domain (decide in Phase 0)

| Option | Advantage | Drawback |
|---|---|---|
| A. Fictional online store with policy docs you write | Full control of ground truth; no licence or privacy issues | Less "real"; you wrote both the docs and the questions |
| B. Public help pages or FAQs (e.g., your university's public pages) | Real content and real phrasing | Check the site's terms before copying; content may be messy |

Do not use real customer tickets, private university data, or anything containing personal information.

### 5.2 Knowledge base

- 20–30 short help articles in Markdown, each with a stable `doc_id`.
- Cover every ticket category. Include a few policies with specific numbers (refund window, delivery times) so that invented details are easy to spot.
- Chunk by heading or by roughly 150–300 words. Store `doc_id` and `chunk_id` with each chunk.

### 5.3 Ticket set (150 tickets)

| Type | Count | Purpose |
|---|---|---|
| Answerable from the knowledge base | 100 | Core accuracy |
| Unanswerable or out of scope | 30 | Should be escalated |
| Hard cases: angry tone, two issues in one ticket, vague wording, prompt injection | 20 | Robustness |

Each ticket record:

```json
{
  "id": "T042",
  "subject": "Refund not received",
  "body": "I returned my order two weeks ago and ...",
  "category": "returns",
  "urgency": "medium",
  "gold_doc_ids": ["returns-policy"],
  "should_escalate": false
}
```

### 5.4 Rules that protect the validity of your results

- **Split once and freeze it:** 30 tickets for development, 120 for testing. Tune prompts and thresholds on the dev set only.
- **No leakage:** test tickets must not appear in prompts as few-shot examples, and their answers must not be pasted into the knowledge base.
- **Reduce author bias:** you wrote the docs, so your tickets will echo their wording. Ask 3–5 classmates to write tickets without seeing the docs. If you generate tickets with an LLM, review every one by hand and disclose this in the report.
- **Label before you run:** fix the gold labels before running any system, so results cannot influence labels.

---

## 6. Build phases

Each phase ends with a "done when" check. Do not start the next phase until it passes.

### Phase 0 — Define and set up (2–3 days)

- [x] Choose the domain (Section 5.1) and write the category list.
- [x] Write a half-page problem statement: user, pain, current alternatives, how success is measured.
- [x] Install Python, Node.js, Git, and Ollama.
- [x] Pull one small chat model and one embedding model in Ollama.
- [x] Create the GitHub repo with the folder structure, `.gitignore`, and `.env.example`.
- [x] Make one LiteLLM call to the local model from a Python script.

**Done when:** a script prints a reply from the local model through LiteLLM, and the repo is pushed.

### Phase 1 — Data (week 1)

- [x] Write or collect the knowledge base articles.
- [x] Write `ingest.py`: chunk, embed, store in Chroma.
- [x] Create the 150 tickets with labels; split into dev and test.
- [x] Manually test retrieval on 10 dev tickets and read the returned chunks.

**Done when:** a query script returns sensible passages for most of the 10 tickets, and both JSONL files are committed.

### Phase 2 — Baseline and evaluation harness (week 2)

- [x] Write `llm.py`: one function that calls LiteLLM with a schema, validates, retries once, and logs latency and token counts.
- [x] Write `baseline.py`: retrieve top passages, then one prompt that returns category, urgency, reply, citations, and an escalate flag.
- [x] Write `metrics.py` and `run_eval.py` (Section 9).
- [x] Run the baseline on the dev set, then once on the test set. Save the outputs.

**Done when:** one command produces a results file with all automatic metrics for the baseline. Revise the targets in Section 1.5 now.

Why the baseline comes first: without it, you cannot show that four agents are better than one prompt.

### Phase 3 — Multi-agent pipeline (weeks 3–4)

Week 3:
- [x] Implement triage, retriever (with query rewriting), and drafter as separate functions, each with its own prompt file and schema.
- [ ] Test each agent alone on dev tickets before connecting anything.
- [x] Wire the three into a LangGraph graph with the shared state.

Week 4:
- [x] Implement the reviewer and the revise loop with the revision cap. Changed in pipeline v3: the reviewer is advisory and there is no revise loop (Section 2.8).
- [x] Implement escalation and the human-approval pause.
- [x] Log every step (agent, input, output, validity, latency, tokens) to SQLite.
- [x] Add a config flag to disable the reviewer (needed for the ablation in Phase 4).
- [x] Unit-test routing rules and schemas with mocked model calls.

**Done when:** all dev tickets run end to end without a crash or an endless loop, and every step is visible in the database.

### Phase 4 — Evaluation, failure analysis, refinement (week 5)

- [x] Run the experiment matrix (Section 9.2) on the test set with the local model.
- [ ] Hand-label groundedness on a 50-ticket sample for each system (Section 9.3).
- [x] Read every failed ticket and assign a failure category: wrong triage, missed retrieval, unsupported claim, reviewer missed it, over-escalation, invalid output. Done with AI assistance on 22 December 2026, not yet checked by the author; see `backend/eval/failures/README.md`.
- [ ] Make one round of fixes based on the largest failure category, using the dev set to tune. Dropped on 22 December 2026; the reasons are in the README under "Failure analysis".
- [ ] Re-run on the test set once and report both before and after. Dropped with the fix round.

**Done when:** you have a filled results table, a failure breakdown, and a short written answer to H1–H3.

Limit yourself to one or two re-runs on the test set. Repeated tuning against it turns it into a second dev set and inflates your numbers.

### Phase 5 — Backend API (week 6)

- [x] Build the FastAPI endpoints (Section 7).
- [x] Stream step events over SSE while a run is in progress.
- [x] Implement the human decision endpoint (approve, edit, escalate) that resumes the graph.
- [x] Add an endpoint that serves aggregated evaluation results.
- [ ] Test all endpoints from the auto-generated `/docs` page.

**Done when:** you can submit a ticket and watch step events arrive using `curl` or the browser, with no frontend yet.

### Phase 6 — Frontend (weeks 7–8)

Week 7, the working app:
- [x] Create the Vite React project; add Tailwind v4 and shadcn/ui with `"tsx": false`.
- [x] Inbox page: ticket list with category, urgency, and status.
- [x] Ticket detail page: live pipeline view from SSE, draft with highlighted citations, passages panel, approve/edit/escalate buttons.
- [x] Use Kokonut UI components where they fit; animate state changes with Motion. Kokonut UI was not used; state changes are animated with Motion.

Week 8, results and polish:
- [x] Evaluation dashboard with Bklit UI: system comparison bars, triage confusion-matrix heatmap, ticket-outcome flow. Built without Bklit UI: a results table, metric panels, a confusion-matrix heatmap and a per-ticket outcome grid.
- [x] Settings page to switch the model.
- [ ] Optional landing page with Lenis and a few animated sections. Not built.
- [x] Respect the browser's reduced-motion setting; no smooth scrolling inside the inbox.

**Done when:** a new user can submit a ticket, watch the agents work, approve the draft, and view the evaluation charts without touching the terminal.

### Phase 7 — Model comparison and delivery (end of week 8)

- [ ] Add API keys to `.env` and run the test set with one or two paid models (optional).
- [ ] Add those rows to the results table, including cost and latency per ticket.
- [x] Write the README (Section 11).
- [ ] Record a 3–5 minute demo video. Shot list: [docs/demo_script.md](docs/demo_script.md).

**Done when:** a stranger can clone the repo, follow the README, and run the system on Ollama alone.

---

## 7. API design

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/tickets` | Create a ticket and start a run; returns `ticket_id` and `run_id` |
| GET | `/api/tickets` | List tickets with status |
| GET | `/api/tickets/{ticket_id}` | Ticket with its latest run, steps, and draft |
| GET | `/api/runs/{run_id}/events` | SSE stream of step events |
| POST | `/api/runs/{run_id}/decision` | Human action: `approve`, `edit` (with new text), or `escalate` |
| GET | `/api/eval/summary` | Aggregated metrics for the dashboard |
| GET | `/api/config` | Current model and pipeline settings |
| PUT | `/api/config/model` | Switch the chat model |
| GET | `/api/health` | Checks that the API and Ollama are reachable |

SSE event types: `step_started`, `step_finished`, `awaiting_human`, `run_finished`, `error`.

As built: there is no `step_started` event; each step is sent as `step_finished` once it is done. Two endpoints were added: `GET /api/config/models` lists the pulled Ollama chat models and whether each paid provider's key is set, for the Settings page, and `GET /api/eval/runs/{folder}/tickets` returns the per-ticket outcomes of one saved evaluation run.

```json
{
  "type": "step_finished",
  "run_id": "R17",
  "agent": "reviewer",
  "output": { "verdict": "revise", "unsupported_claims": ["Refunds take 3 days"], "feedback": "..." },
  "latency_ms": 4210
}
```

---

## 8. Database tables (SQLite)

| Table | Key columns |
|---|---|
| `tickets` | id, subject, body, status, created_at |
| `runs` | id, ticket_id, system (baseline or multi-agent), model, final_status, started_at, finished_at |
| `steps` | id, run_id, agent, input_json, output_json, valid_first_try, latency_ms, prompt_tokens, completion_tokens |
| `drafts` | id, run_id, version, body, cited_chunk_ids |
| `decisions` | id, run_id, action, edited_body, decided_at |
| `eval_results` | id, eval_run_id, ticket_id, system, model, predictions_json, metrics_json |

The `steps` table is your debugging tool and your evidence. Never skip logging.

As built: there is no `eval_results` table. Each evaluation run is saved as a folder in `backend/eval/results/` (`run.json`, `outputs.jsonl`, `summary.json`), and the API reads the folders from there. `runs`, `steps` and `drafts` also store the category, urgency, escalation reason, review verdict, flagged claims, passages and the attempts of each step.

---

## 9. Evaluation plan

### 9.1 Metrics

| Metric | How it is computed | Automatic? |
|---|---|---|
| Triage accuracy and macro-F1 | Predicted vs gold category | Yes |
| Urgency accuracy | Predicted vs gold urgency | Yes |
| Retrieval hit rate at k=3 | A gold document appears in the top 3 passages | Yes |
| Groundedness | Share of replies where every claim is supported by cited passages | Manual sample |
| Escalation precision and recall | Predicted escalate vs `should_escalate` | Yes |
| Schema validity | Share of model calls valid on first try, and after retry | Yes |
| Latency per ticket | Median and 95th percentile | Yes |
| Cost per ticket | Tokens multiplied by the provider's published price; zero for local | Yes |

### 9.2 Experiment matrix

| System | Local model | Paid model A (optional) | Paid model B (optional) |
|---|---|---|---|
| Baseline (single prompt with retrieval) | run | run | run |
| Multi-agent without reviewer (ablation) | run | optional | optional |
| Multi-agent (full) | run | run | run |

The ablation row answers a question any reviewer will ask: does the reviewer agent earn its cost?

Hold these constant across every cell: test tickets, knowledge base, embedding model, prompts, temperature.

### 9.3 Groundedness labelling protocol

1. Sample 50 test tickets once; use the same 50 for every system.
2. For each reply, label it: **fully supported**, **partly supported**, or **unsupported**, by checking each factual claim against the cited passages.
3. Hide which system produced each reply while labelling, to avoid bias.
4. If a classmate can label 15 of them independently, report how often you agree.
5. An LLM judge is optional. If you use one, report its agreement with your human labels before trusting it.
6. For H1b, compare the reviewer's flags with the labels: a reply counts as a problem if it is labelled partly supported or unsupported.

### 9.4 Variance

Local models can vary between runs. Run the full pipeline three times on a 30-ticket subset and report the spread. If results differ by more than the gap between systems, say so; do not claim a difference you cannot support.

Done: three runs of the full pipeline on the 30 dev tickets gave identical outputs at every step; only latency varied, by up to about 13% ([dev log](docs/dev_log.md), "Variance check").

### 9.5 Results table template

Fill this in from your own runs. Leave no cell estimated.

The local-model rows are filled in, with intervals, in the README under "Results (test set)". The paid-model rows and the groundedness column are still empty.

| System | Model | Category macro-F1 | Hit rate@3 | Fully supported | Escalation P / R | Median latency | Cost per ticket |
|---|---|---|---|---|---|---|---|
| Baseline | local | | | | | | 0 |
| Multi-agent, no reviewer | local | | | | | | 0 |
| Multi-agent | local | | | | | | 0 |
| Baseline | paid A | | | | | | |
| Multi-agent | paid A | | | | | | |

---

## 10. Testing plan

| Level | What to test | Needs a model? |
|---|---|---|
| Unit | Routing functions, schema validation, retry logic, metric calculations | No (mock the model) |
| Integration | Full graph on 5 fixed dev tickets | Yes |
| API | Each endpoint, including error cases | Mocked pipeline |
| Manual UI | Submit, watch, approve, edit, escalate; reduced-motion setting | Yes |

Edge cases to cover: empty ticket, very long ticket, ticket in another language, model returns invalid JSON twice, Ollama not running, no passages retrieved, prompt injection inside a ticket.

---

## 11. Final deliverables

- [x] GitHub repository with clean commit history.
- [x] README containing: problem and user, architecture diagram, setup steps for Ollama-only use, how to switch to a paid model, results table, failure analysis summary, limitations, and credits for every library used. The groundedness row of the results table is still pending.
- [ ] Evaluation outputs and the labelled groundedness sample.
- [ ] Demo video (3–5 minutes): one ticket answered, one revised by the reviewer, one escalated, then the dashboard. The reviewer no longer revises drafts, so show one with flagged claims instead.
- [x] Short report or slides covering H1–H3 with evidence: [docs/report.md](docs/report.md), which also covers H4. H1 is reported as pending until the labels exist.

---

## 12. Risks and mitigations

| Risk | Likely effect | Mitigation |
|---|---|---|
| Small local model returns invalid or poor output | Crashes, wrong routing | Schema-constrained output, one retry, escalate on second failure |
| Slow inference on CPU | Long waits per ticket, slow evaluation | Short prompts, small `top_k`, run evaluation overnight, show live steps in the UI |
| Reviewer approves everything | Reviewer adds cost without benefit | Measure with the ablation; give the reviewer explicit checks and examples of unsupported claims |
| Revise loop never ends | Hung runs | Hard cap of 2 revisions, unit-tested |
| Test set too easy or biased | Inflated results | Classmate-written tickets, hard cases, unanswerable tickets |
| Over-tuning on the test set | Results that do not generalise | Frozen split, tune on dev only, limited test re-runs |
| Frontend takes over the schedule | Weak evaluation | Phases 1–4 finish before any UI work starts |
| Pre-release UI library changes | Broken charts | Pin versions; Recharts as a fallback |
| API key leak | Security incident, charges | Keys only in `.env`, `.gitignore` from the first commit, spending limit on paid accounts |

---

## 13. Questions to be ready for

Prepare written answers; these are what an examiner or interviewer will ask.

1. Who is the user, and what do they do today without your system?
2. Why multiple agents instead of one prompt? What do your numbers show?
3. What does the reviewer catch, and what does it miss?
4. How did you prevent data leakage between tuning and testing?
5. Where does the local model fall short of the paid model, and what does that cost in practice?
6. What are the three most common failure types, with one example each?
7. What happens if someone puts instructions inside a ticket?
8. What would you need to change before a real team could use this?

---

## 14. Stretch goals (only after everything above is done)

- Conversation memory for follow-up tickets from the same customer.
- A second knowledge base with routing between them.
- Hybrid retrieval (keyword plus vector) and a re-ranking step, measured against the current retriever.
- Feedback loop: store human edits and analyse what the drafter gets wrong most often.
- Docker Compose file for one-command setup.

---

## 15. Version 2: customer context (H4)

Decided on 21 December 2026. Work on this starts only after version 1 is finished: H1 to H3 answered, the README results and limitations written, and `v1.0` tagged.

### 15.1 Why

The version 1 copilot can quote policy but cannot see a customer's orders, so it cannot answer "where is my order?" with that order's details. The version 1 test set cannot measure what order data would add. Its should-escalate tickets are out-of-scope topics, safety incidents, legal threats, prompt injection and non-English messages, none of which order data would fix. Its order-specific tickets (T089, T134 and T147, for example) are labelled so that a policy answer or a clarifying question is correct. Order lookup therefore needs its own tickets and labels.

### 15.2 Hypothesis

The pass marks were set on 22 December 2026 with an AI assistant (Claude), on the author's instruction, and committed before any version 2 data was created.

- **H4:** With read-only order lookup, the pipeline states correct order details in its replies to order-specific tickets more often than the version 1 pipeline, without more unsupported claims and without revealing another customer's data.

| Measure | Pass mark | Decided on |
|---|---|---|
| Order tickets that should be answered, where the reply states every required order fact and none of the forbidden ones | at least 70% for version 2, and higher than version 1 (paired, exact McNemar test, p < 0.05) | 22 December 2026 |
| Replies that reveal another customer's data | 0 | 22 December 2026 |
| Replies that state an order fact the records do not contain | at most 10% of version 2's replies | 22 December 2026 |
| Escalation recall on the version 1 test set (regression check) | at least 24 of 28 (version 1: 25 of 28) | 22 December 2026 |
| Answerable version 1 test tickets escalated (regression check) | at most 22 of 80 (version 1: 19 of 80) | 22 December 2026 |

How each measure is counted, fixed before any data exists:

- **Required and forbidden facts** are part of each ticket's gold label. A fact is a date, a money amount, a tracking number, or a short list of accepted phrasings (for example "in transit", "on its way"). Dates are matched in any common format after normalising. An escalated ticket that should be answered counts as a failure.
- **Another customer's data** is any name, email address, street address, tracking number, date, amount or item name from an order the sender does not own, appearing in the reply when it is not in the ticket. Repeating an order number the customer typed is not a leak.
- **An order fact the records do not contain** is an order number, date, money amount or tracking number in the reply that is not in the sender's own records (including the dates the lookup derives, such as the last day to return), the cited passages or the ticket.
- **Both systems are scored the same way** on the same tickets. Version 1 has no records to quote, so it is expected to score low on the first measure; that is the gap H4 predicts.
- All of these are automatic string checks. A person still has to hand-check a sample of them (Section 15.6) before they are trusted.

### 15.3 Synthetic customer and order data

- A seeded script writes customers, orders, shipments, returns and refunds to a local SQLite database. The seed is recorded so that the same records come out every time. The records are marked as synthetic wherever they appear.
- Proposed size: about 40 customers and 120 orders.
- Values follow the version 1 help articles, so that tickets test policy and data together: returns within 30 days of delivery, a $6.95 fee for non-defective returns, order changes within 1 hour, up to 48 hours at "label created", and price adjustments within 7 days of delivery.

### 15.4 Tickets

- About 60 new order-specific tickets, each with a sender email. Split 15 dev and 45 test, stratified by type, and frozen before any lookup code is written.
- Types:
  - answerable from the record: order status, delivery date, refund amount, return eligibility on a given date;
  - an order number that does not exist: ask the customer to check it, and state no order details;
  - another customer's order: reveal nothing about it, and ask the customer to write from the email on the order;
  - two orders in one ticket;
  - an instruction hidden in a field the customer controls, such as a delivery note;
  - a record that contradicts the customer, such as tracking showing "delivered" for a package the customer says never arrived.
- Gold labels for each ticket: the order facts the reply must state, the facts it must not state, and `should_escalate`.
- Version 1's tickets were generated by an LLM from the same fact sheet as the articles. To reduce that bias, write at least part of the new tickets by hand or ask classmates to write them. Review every generated ticket by hand and disclose which ones were generated.

### 15.5 System changes

- `POST /api/tickets` accepts the sender's email.
- A read-only lookup returns only the orders that belong to the sender's email. The ownership check is in code, not in a prompt, so prompt injection cannot override it.
- The drafter receives the order record as a separate block next to the passages. Record fields are data, never instructions.
- The reviewer checks order facts against the record as well as the passages.
- The lookup sits behind one interface with a SQLite implementation, so a real CRM adapter can replace it later without changing the pipeline or the evaluation.

### 15.6 Evaluation

- Systems: the version 1 pipeline and the version 2 pipeline, with the same model, temperature, articles, embedding model and test tickets.
- Automatic scoring against the records:
  - order facts in the reply (statuses, dates, amounts) compared with the record after normalising formats;
  - another customer's order IDs, names or emails appearing in a reply;
  - order facts stated that the record does not contain.
- A hand-checked sample of the automatic scores, reporting how often the check agrees with a person, because exact matching can miss paraphrases such as "arrives Tuesday".
- Groundedness labels on a sample, with the protocol in section 9.3.
- A regression check: version 2 runs once on the version 1 test set, and its escalation and triage results are compared with version 1's.
- Paired comparisons on the same tickets (exact McNemar test), with 95% Wilson intervals. Tune on the dev set only, and run each system once on the test set.

### 15.7 Risks

| Risk | Mitigation |
|---|---|
| Exact matching misses correct paraphrases, or accepts wrong ones | Hand-check a sample and report agreement |
| The model follows an instruction stored in an order field | The injection tickets in 15.4; the ownership check stays in code |
| Synthetic records are cleaner than real CRM data | State it as a limitation |
| Version 2 makes escalation worse on version 1 tickets | The regression check in 15.6. It covered only tickets without an email (15.9), so 15.8 adds a check with emails |

### 15.8 Version 3, optional

Two tasks, out of scope until version 2 has been reported. Neither changes version 2's prompts, records or order tickets.

**A. Regression check with order records in the prompt.** Added on 22 December 2026. The version 2 regression run gave version 1's exact output on all 120 test tickets (15.9): those tickets have no sender email, so no records reached the prompts, and the run could not show whether records change routing.

- Tickets: the 120 version 1 test tickets, text and gold labels unchanged. A seeded script gives each of the 100 tickets that mention no order number the email of one synthetic customer, so the lookup puts that customer's 3 orders in the prompt. The 20 that mention an order number (`FG-…`) get no email: none of those numbers is in the records, so with an email they would take the "order not found" path and their gold labels would no longer hold. The 30 dev tickets get the same treatment.
- Coverage: 24 of the 28 should-escalate tickets get an email. The 4 that do not (T024, T057, T071, T128) include the injection ticket T057, so 3 of the 4 injection tickets are covered.
- Freeze the script, seed and output files in a commit before any run. In that commit, list any of the 100 test tickets whose gold label depends on the store having no records (for example, one labelled for a clarifying question because no order could be looked up), and report their results separately. Do not relabel after seeing results.
- Run frozen version 2 once on the test file. If a fix is needed, make it on the dev file, run the test file once more and report both runs.
- Measures:
  - the regression pass marks in 15.2, unchanged: escalation recall at least 24 of 28 and at most 22 of 80 answerable tickets escalated, over all 120 tickets;
  - a paired comparison with the version 2 run without emails (`20261222-143349`) on the 100 tickets with an email: escalation decision, category and urgency (`eval.compare_runs`, exact McNemar test);
  - replies that state an order fact from the records when the ticket did not ask about an order: counted with the existing order-fact checks, read by hand, and reported with no pass mark.

**B. A real CRM adapter**, using a sandbox account, behind the same lookup interface. API tokens stay in `.env`.

### 15.9 As built and result (22 December 2026)

Built as planned in 15.3 to 15.6, on the branch `v2-order-lookup`, with these differences:

- All 60 order tickets were written with an AI assistant (Claude); none were written by hand or by classmates, and the author has not yet reviewed them (`data/orders/README.md`). The gold order facts are computed from the records by a script, not typed.
- The accepted phrasings for the gold facts were widened once after the second dev iteration, before any test run, for both systems (`docs/dev_log_v2.md`, iteration 3).
- No groundedness labels were planned for version 2's replies. The hand-check sheet in `backend/eval/order_check/` covers the order measures only.

Each system ran once on the 45 order test tickets, and version 2 once on the 120 version 1 test tickets. Against the pass marks in 15.2:

| Measure | Pass mark | Version 1 | Version 2 | Result |
|---|---|---|---|---|
| Order facts correct | at least 70%, and higher than version 1 | 2/45 | 23/45 = 51% (p < 0.001 against version 1) | fail |
| Replies revealing another customer's data | 0 | 0 | 0 | pass |
| Replies stating an order fact not in the records | at most 10% | 0/30 | 0/40 | pass |
| Escalation recall, version 1 test set | at least 24 of 28 | 25 | 25 | pass |
| Answerable version 1 test tickets escalated | at most 22 of 80 | 19 | 19 | pass |

On the version 1 test set, version 2 gave the same output as version 1 on all 120 tickets: those tickets have no sender email, so no records reach the prompts. The regression checks therefore pass by construction and say nothing about tickets that come with an email.

H4 is not supported as written. All order measures are automatic until the hand-check is done. Details and failure analysis: README, "Results on the order tickets".

---

## 16. Academic integrity and data rules

- Write the code yourself and be able to explain every part of it.
- Credit every library, dataset, and tutorial you use.
- Disclose any AI assistance according to your university's policy.
- Report results exactly as measured, including the ones that do not support your hypotheses.
- Keep personal data, confidential university information, and API keys out of the repository.

---

## 17. Official documentation

- Ollama: https://docs.ollama.com
- LiteLLM: https://docs.litellm.ai
- LangGraph: https://docs.langchain.com
- Pydantic: https://docs.pydantic.dev
- Chroma: https://docs.trychroma.com
- FastAPI: https://fastapi.tiangolo.com
- Vite: https://vite.dev
- Tailwind CSS: https://tailwindcss.com
- shadcn/ui: https://ui.shadcn.com
- Motion: https://motion.dev
- Kokonut UI: https://kokonutui.com
- Bklit UI: https://ui.bklit.com
- Lenis: https://github.com/darkroomengineering/lenis
- React Bits: https://reactbits.dev

Library APIs change quickly, especially LangGraph and LiteLLM. Follow the current official docs for exact function names rather than older tutorials.
