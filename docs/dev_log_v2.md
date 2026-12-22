# Development log, version 2 (order lookup)

Changes made on the 15 order dev tickets (`data/orders/tickets_dev.jsonl`) before any run on the 45 test tickets. The pass marks were committed first (`cb57187`), then the records and the frozen split (`59c0b38`), then the lookup code (`0f05378`). Every number below is from the dev tickets only.

## Fixed setup

| Item | Value |
|---|---|
| Model | `qwen2.5:3b` through Ollama, temperature 0, Apple M1 |
| Version 1 system | `multi_agent`: triage, retriever, drafter, reviewer; no records |
| Version 2 system | `multi_agent_orders`: the same, plus a lookup step after triage whose records go to the drafter and the reviewer |
| Shared | Triage prompt, retriever, help articles, embedding model and reviewer rules. Version 2 adds two prompt files (`records.md`, `records_review.md`), used only when a ticket has a sender email |
| Scoring | `eval/order_metrics.py`: automatic string checks against the gold facts and the records |

## Iteration 1: records as a plain list

The lookup rendered each order as a list of fields, including derived dates such as the last day to return and the date an order would count as lost.

| Measure (14 should-answer tickets) | Version 1 | Version 2 |
|---|---|---|
| Every required fact, no forbidden one | 1 | 4 |
| Escalated | 6 | 3 |
| Replies revealing another customer's data | 0 of 15 | 0 of 15 |
| Replies with an order fact not in the records | 0 of 8 | 0 of 11 |

What went wrong in version 2:

- **Dates the model could not interpret.** For an order in transit (O006) it gave the date the order would count as lost as the delivery date. For a delivered order whose return window had closed three days earlier (O028), it wrote "you have until Saturday, 12 December 2026 to return". A 3B model does not reliably compare dates with the store's clock.
- **An order that does not exist.** For an unknown sender asking about a non-existent order (O035), it wrote "I found your order FG-79990 in our system". The not-found notice was a single line near the top of the block.
- **Not-found orders escalated.** For two tickets about another customer's order (O038, O039), the drafter set `answerable` to false, so the ticket escalated, although the reply it wrote for O039 was correct.
- **Half answers.** For refunds (O019, O021, O058) it gave either the amount or the date, not both.
- **Triage.** O004 (an angry message about express shipping) was escalated by triage before the lookup ran. Triage is shared with version 1 and was not changed.

## Iteration 2: a summary line and explicit windows

One change, to how the records are written and to the instructions that go with them; no gold label and no shared prompt changed.

- Each order starts with a one-line summary in plain words: delivered on a date, expected between two dates, late by some business days and whether it now counts as lost, or processing and whether it can still be changed.
- The lookup says whether each window is open or closed (return, price adjustment, missing-package claim) instead of only giving its last day. The lost date appears only for an order that is already late.
- Each return is one line: received or not, refund amount, and the date it was issued or is due.
- An order number that is not on the sender's account gets its own entry, "Not found: no order with this number on this email address. Give no details about it."
- `records.md` tells the drafter to start from the summary, to give both the amount and the date for a refund, and that a not-found reply is a complete answer.
