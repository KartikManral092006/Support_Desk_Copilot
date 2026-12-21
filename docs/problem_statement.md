# Problem statement

> Draft for Phase 0. Rewrite it in your own words before submitting; you will be asked to defend every line.

## Domain

**Fernleaf Goods**, a fictional online-only store selling home and kitchen products in the US and Canada.
The 28 help articles in `data/kb/` define its policies. A fictional domain was chosen over real public FAQs (option A in PROJECT_PLAN.md Section 5.1). This gives full control of the ground truth and avoids licence and privacy issues. The cost is that the same author wrote the documents and the tickets, so the tickets may echo the documents' wording. Section 5.4 of the plan lists the mitigations.

Ticket categories: `billing`, `shipping`, `returns`, `account`, `technical`, `other`.

## User

A support agent at a small online store, answering a few dozen email or chat tickets a day, usually alone or in a team of two or three. They are not technical and work in a helpdesk inbox.

## Pain

Most tickets repeat questions the help centre already answers (refund timing, delivery times, return rules). For each one the agent has to:

1. work out what the customer is actually asking;
2. find the right policy, which is often spread across several articles;
3. write a polite reply with the correct numbers.

This takes minutes per ticket. It also produces inconsistent answers: two agents may quote different refund windows. And it is error-prone, since a wrong number in a reply becomes a promise the store has to keep or retract.

## Current alternatives and their gaps

| Alternative | Gap |
|---|---|
| Agent searches the help centre manually | Slow; relies on the agent knowing which article to open |
| Canned responses / macros | Must be picked by hand; do not adapt to tickets with two issues or unusual details |
| Customer-facing FAQ chatbot | Answers the customer directly, with no human check. Small stores cannot risk a bot inventing a policy |
| A general chatbot (paste the ticket in) | Not grounded in this store's policies; invents plausible numbers; no audit trail |

## Proposed solution

A copilot that sits *in front of* the agent, not in front of the customer. It classifies the ticket, retrieves the relevant policy passages, drafts a reply that cites them, and has a reviewer step check the draft against those passages. Tickets it cannot answer from the documents are escalated instead of answered. The human approves, edits or takes over every reply.

## How success is measured

Against a single-prompt baseline using the same retrieval and the same model (PROJECT_PLAN.md Sections 1.4 and 9):

- **Correctness of routing:** triage macro-F1, and escalation recall on the 24 unanswerable test tickets (target ≥ 80%).
- **Grounding:** share of replies whose every claim is supported by cited passages, hand-labelled blind on 50 test tickets.
- **Reliability:** schema-valid outputs after one retry (target ≥ 95%), and no crashed runs.
- **Cost of the extra agents:** median latency and tokens per ticket. The multi-agent pipeline has to justify being slower.

A negative result, for example that the reviewer does not reduce unsupported claims on a 3B model, is a valid outcome and will be reported as measured.
