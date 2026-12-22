# Support Desk Copilot

A multi-agent system that triages support tickets, drafts replies grounded in help documents, and escalates to a human when it is not confident. Runs free on local Ollama models; can switch to paid APIs by changing one value in `config.yaml`.

It is for a support agent at a small online store who answers dozens of tickets a day. Before answering, they sort the ticket, find the policy that applies and write a reply the help articles mostly already contain. The copilot does those steps and shows its sources; the agent approves, edits or escalates every reply, and the copilot sends nothing itself.

Full plan, hypotheses and evaluation design: [PROJECT_PLAN.md](PROJECT_PLAN.md).

## Status

| Phase | State |
|---|---|
| 0 - Setup | done: local model answers through LiteLLM |
| 1 - Data | done: 28 KB articles, 150 tickets (30 dev / 120 test, frozen); labels still need a human read-through, T084 and T119 especially |
| 2 - Baseline + eval harness | done: baseline run on dev and once on test |
| 3 - Multi-agent pipeline | done: triage, retriever, drafter, advisory reviewer; steps logged to SQLite; pauses for a human decision |
| 4 - Evaluation and failure analysis | in progress: baseline, pipeline and no-reviewer ablation run once each on test; variance check done (three dev runs identical); failure analysis done (categories assigned with AI assistance, not yet checked by the author); groundedness labels not yet made; the planned fix round was dropped (see Failure analysis) |
| 5 - Backend API | done: tickets, live step events (SSE), human decisions, config, eval summary |
| 6 - Frontend | done: overview dashboard, ticket list and board with a preview pane, ticket review, evaluation dashboard, settings (optional landing page not built) |
| 7 - Model comparison and delivery | in progress: paid-model runs are optional and not done (no API key); results written up here and in the [report](docs/report.md); demo video to record ([shot list](docs/demo_script.md)) |
| v2 - Order lookup (H4) | done: read-only lookup over synthetic records, 60 order tickets (15 dev / 45 test), each system run once on test; H4 not supported (51% against a 70% pass mark, see Order lookup); hand-check of the automatic scores not yet done |
| v3 - optional | not started: a regression check with customer emails on the version 1 tickets, then a real CRM adapter ([PROJECT_PLAN.md](PROJECT_PLAN.md) section 15.8) |

Design changes made on the dev set, with evidence: [docs/dev_log.md](docs/dev_log.md).

Note from the dev set: top-1 retrieval scores for unanswerable tickets (0.66-0.76) overlap answerable ones (0.60-0.84), so `min_retrieval_score` alone cannot catch out-of-scope tickets.

## Architecture

```mermaid
flowchart TD
    UI["React app<br/>overview, tickets, ticket review,<br/>evaluation, settings"]
    subgraph backend ["Backend"]
        API["FastAPI<br/>tickets, live steps, decisions, results"]
        P["LangGraph pipeline<br/>triage, retriever, drafter, reviewer"]
    end
    subgraph storage ["Storage"]
        DB[("SQLite<br/>tickets, steps, drafts, decisions")]
        RES[("eval/results<br/>saved evaluation runs")]
        VS[("Chroma<br/>help-article chunks")]
        KB["data/kb<br/>28 help articles"]
    end
    subgraph models ["Models"]
        LLM["LiteLLM"]
        OL["Ollama, local<br/>qwen2.5:3b<br/>nomic-embed-text"]
        PAID["OpenAI or Anthropic<br/>optional"]
    end
    UI -->|"REST and SSE"| API
    API --> P
    API -->|"tickets, decisions"| DB
    API -->|"reads runs"| RES
    P -->|"every step"| DB
    P -->|"search"| VS
    KB -->|"ingest"| VS
    P --> LLM
    P -->|"query embedding"| OL
    LLM --> OL
    LLM -.-> PAID
```

The web app sends tickets and decisions over REST and follows each agent's progress through server-sent events. Every step the pipeline takes is logged to SQLite, so the ticket page can show what each agent saw and returned. Chat calls go through LiteLLM, so changing `model.chat` in `config.yaml` is enough to move from local Ollama to a paid API; query embeddings go straight to Ollama.

The evaluation runner (`backend/eval/run_eval.py`) calls the same pipeline directly, without the API, and saves each run to `backend/eval/results/`. The API reads those folders for the Evaluation page.

### Pipeline

```mermaid
flowchart TD
    T["New ticket"] --> TR["Triage<br/>category, urgency, needs_human"]
    TR -->|"needs_human"| E
    TR --> R["Retriever<br/>writes a search query,<br/>takes the top 3 passages"]
    R -->|"no passage scores 0.35 or more"| E
    R --> D["Drafter<br/>answerable, reply, citations"]
    D -->|"not answerable"| E
    D --> RV["Reviewer, advisory<br/>flags claims the passages<br/>do not support"]
    RV -->|"verdict: escalate"| E
    RV --> H["Human review<br/>approve, edit or escalate<br/>the draft and its flags"]
    E["Escalated<br/>holding reply;<br/>a person writes the answer"]
```

- If an agent's output still fails validation after one retry, the ticket is escalated.
- The reviewer does not rewrite the draft. It flags claims for the human, and escalates only when no passage answers the customer's main question or an escalation rule applies.
- `multi_agent_no_reviewer` is the same pipeline with the reviewer switched off: drafts go straight to human review.
- The baseline is a single prompt. It searches with the raw ticket text, then one call returns the category, urgency, reply, citations and an escalate flag.

## Results (test set)

Each system was run once on the 120 held-out test tickets: local `qwen2.5:3b` through Ollama, temperature 0, clean tree. The code is commit `895efbd`; the two later run commits only add result files. Intervals are 95% Wilson intervals.

| Metric | Baseline | Pipeline, no reviewer | Pipeline |
|---|---|---|---|
| Escalation recall (28 tickets should escalate) | 15/28 = 0.54 (0.36–0.70) | 25/28 = 0.89 (0.73–0.96) | 25/28 = 0.89 (0.73–0.96) |
| Escalation precision | 15/35 = 0.43 (0.28–0.59) | 25/47 = 0.53 (0.39–0.67) | 25/51 = 0.49 (0.36–0.62) |
| Unanswerable tickets escalated | 11/24 = 0.46 (0.28–0.65) | 22/24 = 0.92 (0.74–0.98) | 22/24 = 0.92 (0.74–0.98) |
| Answerable tickets escalated | 13/80 = 0.16 | 16/80 = 0.20 | 19/80 = 0.24 |
| Escalated or flagged: recall / precision | 0.54 / 0.43 | 0.89 / 0.53 | 0.93 / 0.27 |
| Drafts flagged by the reviewer | | | 44 of 69 |
| Category accuracy / macro F1 | 0.64 / 0.63 | 0.68 / 0.67 | 0.68 / 0.67 |
| Urgency accuracy | 0.69 | 0.70 | 0.70 |
| Retrieval hit rate (93 tickets with a gold doc) | 0.95 | 0.77 | 0.77 |
| Replies citing only retrieved passages | 0.94 of 85 | 1.0 of 73 | 1.0 of 69 |
| Replies citing a gold doc | 0.96 | 0.90 | 0.91 |
| Valid structured output on the first try | 1.0 | 1.0 | 1.0 |
| Groundedness (blind-labelled sample) | pending | pending | pending |
| Tokens per ticket | 1,003 | 1,396 | 1,921 |
| Latency median / p95 | 10.7 / 19.9 s | 15.9 / 24.1 s | 22.6 / 35.3 s |
| Cost per ticket | $0 (local) | $0 (local) | $0 (local) |

Paired comparisons on the same 120 tickets (exact McNemar test):

- Both pipelines escalate 11 should-escalate tickets that the baseline answers, and answer 1 that it escalates (p = 0.006).
- The pipeline wrongly escalates 17 tickets the baseline answers, and the baseline 11 that the pipeline answers (p = 0.34): no detectable difference in false alarms.
- With and without the reviewer, every step before the reviewer gives the same output on all 120 tickets. The reviewer catches no extra tickets; its 4 escalations were all false alarms (p = 0.125), and it flags 44 of the 69 drafts it passes on.

Where the hypotheses stand:

- **H3** (escalation catches most unanswerable tickets): supported on this test set, 22 of 24 for the pipeline against 11 of 24 for the baseline. The gain comes from triage and the drafter, not the reviewer.
- **H1a** (the pipeline's replies are fully supported more often than the baseline's) and **H1b** (the reviewer's flags match human labels): waiting for the blind groundedness labels in `backend/eval/groundedness/`. H1 was split on 22 December 2026, before labelling, because the reviewer is advisory: it flags a draft but does not change it, so it cannot reduce unsupported claims by itself.
- **H2** (closing the gap to a paid model): not tested; no paid model has been run.
- **H4** (order lookup, version 2): not supported as written. Version 2 states the right order details in 23 of 45 order replies against 2 of 45 for version 1, with no leaks, but the pass mark was 70%. See [Results on the order tickets](#results-on-the-order-tickets-test-set).

How to read these numbers:

- Three repeat runs on the dev set gave identical outputs, so the uncertainty comes from the ticket sample, not from run-to-run variation ([dev log](docs/dev_log.md), "Variance check").
- Latency was measured on one Apple M1 laptop and moved by up to 13% between identical runs with machine load. The three test runs were made back to back.
- Citation ids the model wrapped in brackets are matched to the passage they name ([dev log](docs/dev_log.md), "Citation ids in brackets").
- The T119 label is still under review; every system escalated it.
- Saved runs: `backend/eval/results/20261221-165037_baseline_test_*`, `20261221-180050_multi_agent_no_reviewer_test_*` and `20261221-171529_multi_agent_test_*`. The Evaluation page shows them ticket by ticket.

## Failure analysis (test set)

Every test ticket that a system routed wrongly was read and given one category, the earliest cause in the pipeline ([backend/eval/failures/](backend/eval/failures/)). The categories were assigned with an AI assistant (Claude), starting from rule-based suggestions; 4 of 87 differ from the suggestion, with the reason in `notes`. The author has not checked them yet.

| Error | Category | Baseline | Pipeline, no reviewer | Pipeline |
|---|---|---|---|---|
| missed | wrong triage (an escalation rule was missed) | 1 | 1 | 1 |
| missed | unsupported claim (answered a topic the docs do not cover) | 12 | 2 | 1 |
| missed | reviewer missed it | 0 | 0 | 1 |
| false alarm | wrong triage (escalated before any search) | 0 | 6 | 6 |
| false alarm | missed retrieval (the answering passage was not retrieved) | 3 | 8 | 9 |
| false alarm | over-escalation (the passage was retrieved, escalated anyway) | 17 | 8 | 11 |
| | total | 33 | 25 | 29 |

The most common failures, with one example each:

- **Baseline: answering what it should escalate.** Asked how many watts the SmartKettle draws (T078), it replied "it pulls 1500 watts"; no article gives a wattage. 12 of its 13 missed escalations are of this kind. Each pipeline has 2, the reviewer's included; the drafter is asked whether the passages answer the ticket before it writes a reply ([dev log](docs/dev_log.md), pipeline v4).
- **Over-escalation, in every system.** A customer whose iPhone runs iOS 15.8 cannot install the app (T099). All three systems retrieved the passage saying the app needs iOS 16 or later, and all three escalated. For the pipeline, 8 of these come from the drafter marking a ticket unanswerable and 3 from the reviewer (T022, T051, T106).
- **Missed retrieval, mostly in the pipeline.** For a birthday code rejected on a final-sale item (T150), the rewritten query "birthday code for clearance linen sheets not working" returned checkout and billing passages instead of the promo-code article, so the drafter escalated. This is the retrieval gap in the results table: 0.77 for the rewritten query against 0.95 for the raw ticket text. In one case (T089) the rewriter copied the words "Triage summary" into the query.
- **Triage escalating answerable tickets (pipeline only).** Two pending charges of $62.15 (T132) are covered by the duplicate-charges article, but triage escalated before any search. Its summary reads "charged twice for an order they believe they did not place": it misread the ticket as fraud, which is an escalation rule.

The plan (Phase 4) called for one round of fixes on the largest category and a second test run. It was dropped on 22 December 2026, before any change was tried, for two reasons:

- The largest pipeline category, over-escalation, has no single cause: the drafter and the reviewer both contribute, on different tickets.
- The clearest fix, searching with the raw ticket as well as the rewritten query, would need another test-set run. The version 2 regression check in [PROJECT_PLAN.md](PROJECT_PLAN.md) section 15 already uses one, and the groundedness labels describe the runs reported here.

Searching with both queries is left as the first thing to try next.

## Limitations

These limit how far the results above can be generalised. They were written before the groundedness labels were made.

Data:

- The 28 help articles and all 150 tickets were generated with an LLM (Claude) from one fact sheet of store policies. The tickets share wording with the articles, which makes retrieval easier than it would be on real tickets. The planned subset of tickets written by classmates who had not seen the articles does not exist yet.
- The gold labels were generated the same way. The planned human read-through of every label, T084 and T119 especially, had not been done when the test runs were made. Any label corrected from now on is corrected after seeing results, so each change will be listed with the results before and after it.
- One fictional store, English only, US and Canada, with 87 article chunks. Real help centres are larger and less consistent; retrieval at that size is untested.
- Version 2's 40 customers and 120 orders are synthetic and tidy, and the 60 order tickets were written with an AI assistant against them. Real order data has partial shipments, address changes and carrier exceptions that these records do not.

Evaluation:

- One local model (`qwen2.5:3b`) at temperature 0, one laptop (Apple M1), one run per system on the test set. Repeat runs on the dev set were identical, so the intervals reflect the ticket sample, not run-to-run variation; other models may rank the systems differently.
- 120 test tickets, of which 28 should escalate. Most differences between systems are a few tickets, and the intervals in the table are wide.
- Unequal tuning: the baseline prompt was tuned once on the dev set and the pipeline four times ([dev log](docs/dev_log.md), "Threats to validity"). Part of the pipeline's advantage may come from that extra effort rather than from splitting the work across agents.
- Groundedness is labelled by the project's author: 100 replies to 50 tickets, with 15 of them labelled again by a classmate. System names are hidden, but reply length and style can still hint at which system wrote a reply. The sample covers only the 57 test tickets that all three systems answered, so it describes replies that would reach a person, not escalations.
- H2 is untested: no paid model has been run.
- The order measures are automatic string and date matches on 45 test tickets, not yet checked by a person. Version 2's prompts were tuned three times on 15 dev tickets; version 1 was not tuned for order tickets at all, because it has no records to quote.
- The version 2 regression check used tickets without a customer email, so it could only confirm that those run exactly as in version 1. No out-of-scope, safety or legal ticket was run with order records in the prompt. That check is planned as a version 3 task ([PROJECT_PLAN.md](PROJECT_PLAN.md) section 15.8).
- Prompt injection was tested only through 4 test tickets (T015, T034, T043, T057). That shows how the pipeline handles those cases, not that it is secure.

System:

- The reviewer is advisory. It flags claims but never changes a draft, so a person has to read every flag. It flags 44 of the 69 drafts it passes on; whether those flags are right is what H1b measures.
- The retriever rewrites the ticket into a search query. That query finds a gold article less often than the raw ticket text the baseline searches with (0.77 against 0.95), and some false escalations trace back to it ([dev log](docs/dev_log.md), "Remaining errors in v4").
- Tickets enter only through `POST /api/tickets`: the web form, `curl` or the evaluation runner. No email inbox, helpdesk or CRM is connected, and an approved reply is recorded in SQLite, not sent to the customer. A real deployment would need a connector on each side, and fields a ticket does not have yet: the customer's identity, the channel and an outside ticket ID, so that follow-ups join the same ticket and replies go back to the right conversation.
- Version 1 has no customer or order data: it can quote policy but cannot look up an order. Version 2 adds a read-only lookup over synthetic records (see Order lookup); there is still no connection to a real order system.
- Built for one person on one machine: there is no login, so run it only on localhost. Tickets are processed one at a time.
- English only: non-English tickets are escalated by design.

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
| POST | `/api/tickets` | Create a ticket and queue a run; returns `ticket_id` and `run_id`. Optional `sender_email` turns on the order lookup for this ticket |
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

The Overview page shows what needs a person (drafts to review, escalated tickets), the queue by state, category and urgency, why tickets were escalated, and the latest test results. Each count links to the matching tickets.

The Tickets page has a list view (sortable, filterable by state, category, urgency and text) and a board view with one column per state. Clicking a ticket opens a preview beside the list; `J` and `K` move through tickets, `O` opens the full page and `Esc` closes the preview. **New ticket** in the side menu opens a form for pasting a customer message, and `Ctrl K` (`⌘K` on a Mac) searches tickets and pages from anywhere.

The button next to the search box switches between light and dark themes, and the choice is remembered. Animations are turned down when the operating system asks for reduced motion.

A ticket's page shows the customer message, each agent step as it finishes, the draft with the reviewer's flagged claims marked in the text, the passages the search returned (cited ones highlighted), and buttons to approve, edit or escalate. Escalated tickets get a box for writing the reply yourself.

The Evaluation page reads the saved runs in `backend/eval/results`. By default it compares the latest run of each system on the chosen split; any column can be switched to another run. It shows each ticket's routing outcome, the metrics behind H1 and H3, the triage confusion matrix, a ticket-by-ticket table for failure analysis, and every number as a table.

The Settings page switches the chat model for new tickets, from the models pulled in Ollama or a paid provider whose key is in `.env`. The switch lasts until the API restarts, and evaluation runs are not affected by it (use `--model` with `run_eval`). Pipeline settings are shown read-only, because changing them would make evaluation runs incomparable.

## Order lookup (version 2)

Version 2 adds read-only access to customer and order records ([PROJECT_PLAN.md](PROJECT_PLAN.md), section 15). The records are synthetic: 40 made-up customers and 120 orders in [data/orders/](data/orders/), with the store's clock fixed at 15 December 2026, 10:00 Eastern so that answers about dates are reproducible.

How it works:

- A ticket can carry the sender's email address: the **Customer email** field in the web app, or `sender_email` in `POST /api/tickets`.
- After triage, a lookup step finds order numbers in the ticket (`FG-12345`) and fetches only the orders that belong to that email. The ownership check is a database query, not an instruction to the model, so text in a ticket cannot change it.
- An order number that is not on the sender's account is reported the same way whether it does not exist or belongs to someone else, so a reply cannot reveal that another customer's order exists.
- The drafter and the reviewer get the records as a separate block next to the passages. The lookup works out dates such as the last day to return, so the model copies dates instead of calculating them. Fields the customer wrote, such as the delivery note, are quoted and labelled as data.
- A ticket without an email address runs exactly as in version 1: the prompts are byte-for-byte the same (`tests/test_orders.py`).
- The ticket page shows the lookup as its own step, with the records the drafter saw.

Try it with a customer from the synthetic records, for example:

```bash
curl -X POST localhost:8000/api/tickets -H 'Content-Type: application/json' \
     -d '{"sender_email": "liam.takahashi67@example.com", "subject": "where is my order", "body": "Where is FG-77046?"}'
```

The order database (`storage/orders.db`) is built from `data/orders/records.json` the first time it is needed, and rebuilt when that file changes. Set `orders.enabled: false` in `config.yaml` to run version 1.

Evaluation on the order tickets:

```bash
cd backend
python -m eval.run_eval --system multi_agent --split orders_dev          # version 1, no records
python -m eval.run_eval --system multi_agent_orders --split orders_dev   # version 2
python -m eval.order_metrics <v1 run folder> <v2 run folder>              # paired comparison
python -m eval.compare_runs <run folder> <run folder>                    # routing and triage, any split
```

The Evaluation page has a tab for each order split, with the order-fact checks per ticket.

### Results on the order tickets (test set)

Each system ran once on the 45 held-out order tickets from a clean tree, with the same model, settings and articles as version 1. All 45 should be answered. Code: commit `da4fca1` (the version 1 run's commit, `d38f5f3`, only adds the version 2 results). Version 2 also ran once on the 120 version 1 test tickets as a regression check; that run was interrupted after 47 tickets and resumed with unchanged pipeline code ([dev log](docs/dev_log_v2.md)). Reports, ticket by ticket: [order tickets](docs/v2_results/order_tickets_test.md) and [regression check](docs/v2_results/regression_test.md).

| Measure | Pass mark (set before any data) | Version 1 | Version 2 | Result |
|---|---|---|---|---|
| Replies stating every required order fact and no forbidden one | at least 70% for version 2, and higher than version 1 (p < 0.05) | 2/45 = 0.04 (0.01–0.15) | 23/45 = 0.51 (0.37–0.65) | **fail**: higher than version 1 (21 tickets against 0, p < 0.001) but under 70% |
| Replies revealing another customer's data | 0 | 0/45 | 0/45 | pass |
| Replies stating an order fact the records do not contain | at most 10% of version 2's replies | 0/30 | 0/40 | pass |
| Escalation recall on the version 1 test set (regression) | at least 24/28 | 25/28 | 25/28 | pass |
| Answerable version 1 test tickets escalated (regression) | at most 22/80 | 19/80 | 19/80 | pass |
| Order tickets escalated instead of answered | none set | 15/45 | 5/45 | |
| Replies flagged by the reviewer | none set | 24/30 | 23/40 | |
| Median / p95 time per ticket | none set | 26.3 / 34.0 s | 34.7 / 54.7 s | |
| Tokens per ticket | none set | 2,003 | 3,325 | |

H4, as written, is **not supported**: version 2 states correct order details far more often than version 1 and revealed nothing about other customers, but about half of its replies still miss a required fact, below the 70% set in advance. The dev set gave the same picture (7 of 14 before the freeze).

The regression checks pass, but they show less than the table suggests. The version 1 test tickets carry no customer email, so the lookup finds no records and version 2 sends exactly version 1's prompts; it gave the same output as version 1 on all 120 tickets. Adding the lookup changes nothing for a ticket without an email. How version 2 routes out-of-scope, safety or injection tickets that arrive with an email has not been tested ([regression report](docs/v2_results/regression_test.md)).

All the order measures are automatic string and date matches. A blind sample of 30 replies is ready for a person to check in [backend/eval/order_check/](backend/eval/order_check/); until then, treat them as estimates. Times were measured on one laptop while other work was running during the version 2 run; on the dev set, with nothing else running, the medians were 34.8 s for version 2 and 21.9 s for version 1. The longer prompt with the records is the likely cause.

Where version 2 failed (22 tickets). These were read with an AI assistant and have not yet been checked by the author:

- **Escalated (5).** The drafter escalated three tickets asking about another customer's order (O040, O042, O043) instead of saying the order was not found. Nothing leaked, but a person has to answer them. Triage escalated two more before the lookup ran: a parcel one business day late, "Is it lost?" (O011), and an angry customer who says the order never shipped when the record shows it in transit (O059).
- **A required fact left out (10).** The most common failure. The record has the answer but the reply skips it: the refund date (O015) or amount (O020), the day the warehouse received a return (O017, O046), the replacement-or-refund choice for a lost parcel (O012, O013), waiting 48 hours after a "delivered" scan (O057), the refund timeline (O018), or saying the order was not found and asking the customer to check the number (O032, O036).
- **Something wrong or misleading (4).** O030 tells a customer an opened kettle can be returned, but the policy allows that only if it is defective. O008 says a parcel due between 22 and 28 December "will arrive before Christmas". O022 says a return that has not reached the warehouse "is being processed". O037 promises to look further into an order that is not on the customer's account. The reviewer flagged O008, O030 and O037.
- **Probably right, but in words the check does not accept (3).** O048 gives the delivery window without saying the parcel is in transit, O050 says "has shipped" where the check expects "label created", and O052 says a label created 18 hours ago is "normal" without the 48-hour rule. Counting all three as passes would give 26/45 = 0.58, still under 70%.

## Switching models

Edit `model.chat` in `config.yaml`, e.g. `openai/<model>` or `anthropic/<model>`, and put the matching key in `.env`; if it is missing, the API logs a warning at startup and `run_eval` refuses to start. Keep the embedding model, prompts and temperature fixed across experiments.

Local models must use the `ollama_chat/` prefix, e.g. `ollama_chat/qwen2.5:3b`. LiteLLM also accepts `ollama/`, which goes through Ollama's completion endpoint instead of its chat endpoint; the pipeline has only been tested through the chat endpoint, so `run_eval` and the Settings page refuse `ollama/`, and the API will not start with it in `config.yaml`.

Retrieval embeds queries through Ollama even when the chat model is a paid one, so every evaluation run needs Ollama. Before it starts, `run_eval` checks that Ollama is reachable, that the embedding model and a local chat model are pulled, and that the vector index was built with the configured embedding model from the current `data/kb`; if `data/kb` changed since the last ingest, it asks you to re-run `python -m app.kb.ingest`. Re-scoring a finished run with `--resume` needs neither Ollama nor a key.

## Layout

```
config.yaml          models, thresholds, paths
data/                knowledge base + ticket splits (see data/README.md)
data/orders/         version 2: synthetic customers and orders, order tickets
backend/app/         FastAPI app, schemas, LLM wrapper, agents, graph, baseline, KB ingest
backend/app/orders/  version 2: read-only order lookup and the records block
backend/eval/        metrics and experiment runner; results/ holds saved outputs;
                     groundedness/, failures/ and order_check/ hold the hand-labelling sheets
backend/tests/       unit tests (mock the model)
frontend/            React app: overview, tickets, ticket review, evaluation, settings (Vite, Tailwind, shadcn/ui, Motion)
docs/                dev logs, report, demo shot list, version 2 result reports
storage/             local Chroma index, SQLite DB and order DB (git-ignored)
```

## AI assistance

This project was built with Claude Code, Anthropic's AI coding assistant, working from the author's instructions between 20 and 22 December 2026. The assistant wrote most of the code, the prompts, the test and evaluation scripts, and the documentation. In particular:

- The 28 help articles, the 150 tickets and their gold labels were generated with Claude from one fact sheet (see Limitations).
- The failure categories were assigned with Claude, starting from rule-based suggestions, and have not yet been checked by the author.

The judgements that need a person are left to people and are marked pending wherever they are used: the blind groundedness labels, the classmate's second labels, and the read-through of the gold labels. Every number in the results and failure tables comes from the saved runs in `backend/eval/results/`, made on the author's laptop with the local model, and from the categories in `backend/eval/failures/`.

## Credits

Ollama, LiteLLM, LangGraph, Pydantic, Chroma, FastAPI, Uvicorn, pandas, scikit-learn, pytest.

Frontend: React, Vite, React Router, Tailwind CSS, shadcn/ui (Radix UI), Motion, Lucide icons, class-variance-authority, clsx, tailwind-merge. Fonts: Atkinson Hyperlegible Next (Braille Institute) and Literata (TypeTogether), both under the SIL Open Font License, via Fontsource.
