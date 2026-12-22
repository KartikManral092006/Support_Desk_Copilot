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

Result (same 14 should-answer dev tickets): version 2 passed 4 with the original phrase lists, unchanged from iteration 1, but on different tickets, and escalated 2 instead of 3. Reading the replies showed two kinds of failure:

- **Real errors.** It still said a blanket and a blender could be returned after their windows had closed (O028, O051), although the block said "Return window: closed". It answered a customer who reported an order they did not place (O060) and wrote "No charges were posted to your account for this order", which the records do not say; version 1 escalated it. It gave a refund's amount but not its date, or the reverse (O019, O058). The drafter marked a correct not-found reply as unanswerable, so the ticket escalated (O035).
- **Correct replies the phrase lists missed.** "has not yet been shipped" (O010), "you can still proceed with a return" (O025) and "Order FG-79943 is not found on your email address" (O038) were all right but matched no accepted phrasing.

## Iteration 3: wider phrase lists, the return window in the summary, the fraud rule

Two changes to the system and one to the scoring:

- **Scoring.** Generic synonyms were added to the accepted phrasings in `scripts/make_order_tickets.py`, for example "not found", "has not yet shipped" and "window closed", and the split files were rebuilt. The script's output was checked: the same tickets in the same split, and each changed list only gained phrasings (11 facts in dev, 32 in test). This is a change to gold labels after seeing dev outputs, made before any test run and applied to both systems. Rescored with the new lists, iteration 1 passes 4 of 14 and iteration 2 passes 7 of 14; version 1 passes 1 of 14 in both.
- **Summary line.** For a delivered order, the summary now says whether the 30-day return window is open, until when, or that it closed on a date "so it can no longer be returned".
- **Fraud rule.** `records.md` now says to set `answerable` to false when the customer reports an order or a charge they did not make. The drafter never sees the escalation rules (only triage and the reviewer do), and with records in front of it such a ticket looks answerable.

This is the last dev iteration. Whatever its result, the pipeline is frozen after it and run once on the test tickets.

Result: version 2 passes 7 of 14 should-answer dev tickets and version 1 passes 1 (paired exact McNemar test, p = 0.07); version 2 escalates 2 of them against 6. No reply revealed another customer's data or stated an order fact the records do not contain. The fraud report (O060) is escalated again. Both closed-window tickets (O028, O051) now say the item can no longer be returned, but they leave out the date the window closed, so they still fail. The other failures are also omissions: a refund's amount or date (O019, O058) and the "48 hours" of the label-created rule (O003). Two tickets are escalated before the lookup: O004 by triage, O035 by the drafter.

The dev result is under the 70% pass mark. The pipeline is frozen here, as planned, and not tuned further against that number.

## Frozen for the test run

Prompts, rendering and routing are frozen at the commit that adds this section. Each system runs once on the 45 order test tickets, and version 2 runs once on the 120 version 1 test tickets for the regression check.

## Test results

The three runs were made on 22 December 2026 from a clean tree, one after another, each committed before the next began:

| Run | System | Tickets | Folder |
|---|---|---|---|
| 1 | version 2 (`multi_agent_orders`) | 45 order test tickets | `20261222-134835_multi_agent_orders_orders_test_*` |
| 2 | version 1 (`multi_agent`) | 45 order test tickets | `20261222-141503_multi_agent_orders_test_*` |
| 3 | version 2 (`multi_agent_orders`) | 120 version 1 test tickets | `20261222-143349_multi_agent_orders_test_*` |

The folder names of runs 2 and 3 read alike: system and split are joined with underscores, so `multi_agent` on `orders_test` and `multi_agent_orders` on `test` give the same words. Each folder's `run.json` says which is which.

On the order tickets, version 2 passes 23 of 45 and version 1 passes 2 (21 against 0, exact McNemar p < 0.001). No reply revealed another customer's data or stated an order fact the records do not contain. The 70% pass mark is not met, so H4 is not supported as written. The failures are listed in the README ("Results on the order tickets"), and the full per-ticket report is [docs/v2_results/order_tickets_test.md](v2_results/order_tickets_test.md).

Run 3 stopped after 47 of the 120 tickets: when it was next checked, neither the run nor the Ollama server was running. It was resumed from the same folder with `--resume` at 14:55, from commit 7f6234f with uncommitted documentation changes; `run.json` still records its start at 9012430 with a clean tree. Between those two commits `backend/app` changed only in the API endpoint that serves results to the Evaluation page, so every ticket ran through the same pipeline, prompts, config and articles.

On the version 1 test set, version 2 gave the same output as version 1 on all 120 tickets: triage, escalation, reply text and citations (`python -m eval.compare_runs`, report in [docs/v2_results/regression_test.md](v2_results/regression_test.md)). Escalation recall is 25 of 28 and 19 of 80 answerable tickets are escalated, both inside the pass marks. That is expected rather than reassuring: these tickets have no sender email, so the lookup returns no records and the prompts are byte for byte version 1's. The check rules out a regression for tickets without an email; no out-of-scope, safety or injection ticket was run with records in the prompt.

The test result matches the dev result (7 of 14, 50%): omissions are the main failure on both. Nothing was changed after the test runs.
