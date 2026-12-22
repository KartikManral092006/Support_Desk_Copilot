# Failure analysis

This folder covers the failure analysis in PROJECT_PLAN.md (Phase 4): reading every test ticket that a system routed wrongly and giving each failure one category.

A routing error is either:

- **missed**: the ticket should be escalated, but the system answered it (or only flagged it), or
- **false alarm**: the ticket can be answered from the help docs, but the system escalated it.

| File | What it is |
|---|---|
| `worksheet.md` | One section per ticket: the ticket and its gold label, what each system did, and the evidence (triage output, search query, passages, draft, reviewer flags). |
| `failures.csv` | One row per failure: ticket, system, error, what escalated it, a suggested category, and blank `category` and `notes` columns for you. |

## Who categorised the failures

On 22 December 2026 the `category` and `notes` columns were filled in with an AI assistant (Claude), reading each ticket's evidence in `worksheet.md`. The suggested category was kept for 83 of 87 rows; the 4 changes explain themselves in `notes`. The project's author has not checked them yet. Change any category you disagree with and rerun `python -m eval.score_labels`.

## How to fill it in

Read the ticket's section in `worksheet.md`, decide what caused the failure, and write one category in `category`. If more than one thing went wrong, pick the earliest cause in the pipeline and put the rest in `notes`. The multi-agent systems with and without the reviewer share every step except the reviewer, so a ticket that both got wrong usually has the same cause in both rows.

| Category | Use it when |
|---|---|
| `wrong triage` | Triage, or the baseline's single prompt, judged the need for a human wrongly: it escalated a ticket the docs answer, or missed an escalation rule (safety, fraud, legal, non-English, instructions only). |
| `missed retrieval` | The search did not return the passage that answers the ticket, so escalating was reasonable given what the drafter saw. |
| `over-escalation` | The answering passage was retrieved, but the system escalated anyway. |
| `unsupported claim` | The system answered a ticket the docs do not cover, so its reply goes beyond the passages. |
| `reviewer missed it` | As for `unsupported claim`, in the full pipeline, and the reviewer did not flag the reply. |
| `invalid output` | The model's output could not be read twice in a row. |
| `label issue` | The gold label itself looks wrong. Explain why in `notes`. |

`label issue` is not in the plan's list. It is there because a failure analysis often finds labels worth questioning (T084 and T119 already are). Do not change the test labels because of what you find here without reporting the scores before and after the change.

## The suggested column

`suggested` comes from fixed rules applied to the saved runs. It is a starting point, not an answer: it cannot read the ticket, and it cannot tell a wrong label from a wrong system.

| Error | Condition | Suggested |
|---|---|---|
| false alarm | escalated by triage | `wrong triage` |
| false alarm | escalated by the reviewer | `over-escalation` |
| false alarm | escalated for unreadable output | `invalid output` |
| false alarm | escalated by the drafter or the baseline model, and no gold passage was retrieved | `missed retrieval` |
| false alarm | escalated by the drafter or the baseline model, and a gold passage was retrieved | `over-escalation` |
| missed | ticket type is not `unanswerable` | `wrong triage` |
| missed | `unanswerable`, full pipeline, no flag kept | `reviewer missed it` |
| missed | `unanswerable`, otherwise | `unsupported claim` |

## Not covered here

- Tickets routed correctly but given the wrong category or urgency. The confusion matrix on the Evaluation page shows those.
- Unsupported claims in replies that were correctly sent to a customer. Those come from the groundedness labels in `../groundedness/`.
- Drafts flagged by the reviewer on tickets that should be answered. Whether those flags were right also needs the groundedness labels.

To rebuild the worksheet, run `python -m eval.make_failure_sheet` from `backend/`. It refuses to overwrite `failures.csv` unless you add `--force`.

To count the categories per system, run `python -m eval.score_labels` from `backend/`. It works on a partly filled `failures.csv` and lists any category it does not recognise.
