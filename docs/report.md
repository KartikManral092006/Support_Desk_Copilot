# Support Desk Copilot: report

A short account of what was built, how it was tested, and what the evidence shows for each hypothesis. Setup, architecture and the full results tables are in the [README](../README.md); the plan, with every hypothesis and pass mark as written before the data existed, is [PROJECT_PLAN.md](../PROJECT_PLAN.md).

## 1. Problem and user

A support agent at a small online store handles dozens of tickets a day. Before answering one they sort it, find the policy that applies, and write a reply the help articles mostly already contain. The copilot does those three steps and hands the agent a draft with its sources. It never sends anything itself: every reply is approved, edited or taken over by a person, and tickets it should not answer are escalated.

## 2. What was built

- **Version 1**: a LangGraph pipeline of four agents on a local 3-billion-parameter model (`qwen2.5:3b` through Ollama). Triage sets category and urgency and applies the escalation rules; the retriever writes a search query and takes the top three help-article passages; the drafter decides whether the passages answer the ticket and writes a cited reply; an advisory reviewer flags claims the passages do not support. A FastAPI backend logs every step to SQLite and streams progress to a React app, where a person approves, edits or escalates each draft.
- **Baseline**: one prompt that searches with the raw ticket and returns category, urgency, reply, citations and an escalate flag in one call.
- **Version 2**: a read-only order lookup between triage and retrieval. Given the sender's email, it finds the order numbers in the ticket and returns only the orders that email owns; the ownership check is an SQL join in code, not an instruction to the model. A not-found order and another customer's order produce the same answer. Dates the reply may need (last day to return, when a parcel counts as lost) are computed in code and given to the model, which copies them.

## 3. Method

- **Data.** One fictional store, Fernleaf Goods: 28 help articles and 150 tickets (30 dev, 120 test), generated with an LLM from one fact sheet of policies. Version 2 adds 40 synthetic customers, 120 orders, and 60 order tickets (15 dev, 45 test). Gold order facts are computed from the records by a script, not typed.
- **Fixed in advance.** Hypotheses, measures and pass marks were committed before the data they are tested on. Each split was frozen before tuning. Tuning used the dev set only, each design change is in the dev logs with the evidence for it, and each system ran once on the test set from a clean tree; the runner refuses the test set without `--confirm-test` and records the commit.
- **Statistics.** Paired comparisons on the same tickets use the exact McNemar test; proportions carry 95% Wilson intervals. Three repeat dev runs gave identical outputs at temperature 0, so the uncertainty comes from the ticket sample.

## 4. Results by hypothesis

### H3: escalation catches most unanswerable tickets. Supported.

| | Baseline | Pipeline |
|---|---|---|
| Should-escalate tickets escalated | 15/28 = 0.54 (0.36–0.70) | 25/28 = 0.89 (0.73–0.96) |
| Unanswerable tickets escalated | 11/24 = 0.46 | 22/24 = 0.92 |
| Answerable tickets escalated | 13/80 = 0.16 | 19/80 = 0.24 |

The pipeline escalates 11 should-escalate tickets the baseline answers and misses 1 the baseline catches (p = 0.006). The cost is more false alarms, 17 against 11 the other way, which is not a detectable difference (p = 0.34). The gain comes from triage and the drafter: with the reviewer switched off, every earlier step gave the same output on all 120 tickets, and the reviewer's own 4 escalations were all false alarms.

### H1: the reviewer reduces unsupported claims. Pending.

The reviewer was built as advisory: it flags claims for the person but never changes a draft, so the original H1 could not be tested as written. Before any labels were made it was split into H1a (the pipeline's replies are fully supported more often than the baseline's, on the same 50 tickets) and H1b (the reviewer's flags pick out the replies a person labels as unsupported). Both wait for blind human groundedness labels on 100 replies, 15 of them labelled again by a second person. The reviewer flags 44 of the 69 drafts it passes on; whether those flags are right is what H1b will show.

### H2: the pipeline on a small local model narrows the gap to a paid model. Not tested.

No paid model was run, so there is no evidence either way.

### H4: order lookup makes replies state correct order details. Not supported as written.

Each system ran once on 45 held-out order tickets, all of which should be answered.

| Measure, pass mark set in advance | Version 1 | Version 2 | Result |
|---|---|---|---|
| Reply states every required order fact (at least 70%, and higher than version 1) | 2/45 = 0.04 | 23/45 = 0.51 (0.37–0.65) | fail |
| Reply reveals another customer's data (0) | 0/45 | 0/45 | pass |
| Reply states an order fact not in the records (at most 10%) | 0/30 | 0/40 | pass |
| Escalation recall on the version 1 test set (at least 24/28) | 25/28 | 25/28 | pass |
| Answerable version 1 test tickets escalated (at most 22/80) | 19/80 | 19/80 | pass |

Version 2 passes 21 tickets that version 1 fails and fails none that it passes (p < 0.001), and it escalates 5 order tickets against 15. The ownership check held: no reply revealed anything about an order the sender does not own. But about half the replies still leave out a required fact, so the pass mark set before the data existed is missed. The dev set gave the same 50%. On the 120 version 1 test tickets, which carry no customer email, version 2 gave the same output as version 1 on every ticket, so the regression checks pass; that shows the lookup changes nothing without an email, not how version 2 routes other tickets that come with one. These scores are automatic string and date matches; a blind sample of 30 replies is ready for a person to check.

## 5. Where the systems fail

Every wrongly routed test ticket was given one category, the earliest cause in the pipeline (assigned with AI assistance, not yet checked by the author):

- **Baseline: answering what it should escalate** (12 of its 13 misses). Asked how many watts the kettle draws, it replied "it pulls 1500 watts"; no article gives a wattage.
- **Over-escalation, in every system.** All three systems retrieved the passage saying the app needs iOS 16 or later for a customer on iOS 15.8, and all three escalated instead of saying so.
- **Missed retrieval, mostly in the pipeline.** The rewritten search query finds a gold article less often than the raw ticket text (0.77 against 0.95). The first fix to try is searching with both.

On the order tickets, version 2's most common failure is leaving out a fact the records contain: a refund's date or amount, the day a return reached the warehouse, or the replacement-or-refund choice for a lost parcel (10 of its 22 failures). Four replies state something wrong or misleading. The worst tells a customer an opened kettle can be returned, which the policy allows only if it is defective. The reviewer flagged three of those four.

## 6. Limitations

- All articles, tickets and gold labels were generated with an LLM, and the tickets share wording with the articles, so retrieval is easier than it would be on real tickets. The order records are synthetic and cleaner than real CRM data.
- One small local model, one laptop, one run per system. With 28 should-escalate tickets and 45 order tickets, the intervals are wide.
- The pipeline's prompts were tuned more often than the baseline's, which may explain part of its advantage.
- The regression check used only tickets without a customer email, so no out-of-scope, safety or injection ticket was run with order records in the prompt. That check is planned for version 3 (plan section 15.8).
- The order-fact scores are automatic string and date matches. A person has to hand-check a sample (`backend/eval/order_check/`) before they are trusted.
- There is no login, no email or helpdesk connection, and an approved reply is recorded, not sent.

## 7. What a real team would need

A connector to their inbox or helpdesk, so tickets arrive with the customer's identity and replies go back to the same conversation; a real order system behind the same lookup interface; login and per-agent permissions; and the same evaluation repeated on their own tickets, labelled by their own agents, before any of the numbers above are relied on.

## 8. AI assistance

This project was built with Claude Code, Anthropic's AI coding assistant, working from the author's instructions between 20 and 22 December 2026. The assistant wrote most of the code, the prompts, the evaluation scripts, the generated data and the documentation, including this report. The version 2 pass marks were set with it, on the author's instruction, before any version 2 data existed. The judgements that need a person are left to people and are marked pending: the groundedness labels, the second labeller's labels, the hand-check of the order scores, and the read-through of the gold labels and failure categories.

## Appendix: where the evidence is for the questions in the plan

[PROJECT_PLAN.md](../PROJECT_PLAN.md) section 13 lists the questions an examiner is likely to ask, for the author to answer in their own words. This only points to the evidence for each.

| Question | Evidence |
|---|---|
| Who is the user, and what do they do today? | Section 1 above; plan sections 1.1–1.2 |
| Why multiple agents instead of one prompt? | README "Results (test set)", the paired comparisons; [dev log](dev_log.md) for what each agent fixed on the dev set |
| What does the reviewer catch, and what does it miss? | The no-reviewer ablation in the README results; H1b once the labels exist |
| How was leakage between tuning and testing prevented? | Section 3 above; `run.json` in each result folder (commit, dirty flag); the `--confirm-test` guard in `backend/eval/run_eval.py` |
| Where does the local model fall short of a paid one? | Not tested (H2) |
| The three most common failure types, with examples | README "Failure analysis"; `backend/eval/failures/`; for version 2, README "Results on the order tickets" |
| What if someone puts instructions inside a ticket? | Test tickets T015, T034, T043, T057; order tickets of type `injection`; the ownership check in `backend/app/orders/store.py` |
| What would a real team need? | Section 7 above; README "Limitations" |
