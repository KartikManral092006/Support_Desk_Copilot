# Data

Rules (PROJECT_PLAN.md Section 5). Read these before adding anything here:

- No real customer tickets, private university data, or personal information.
- `kb/`: 28 Markdown help articles for the fictional store **Fernleaf Goods**. The file name (without `.md`) is the stable `doc_id`.
- `tickets_dev.jsonl`: 30 tickets for prompt and threshold tuning.
- `tickets_test.jsonl`: 120 held-out tickets. Never tune on these, and never use them as few-shot examples.
- Gold labels were fixed **before** any system was run. The split was made once (`backend/scripts/split_tickets.py`, seed 42, stratified by `type`) and is frozen.

## Ticket format

One ticket per line:

```json
{"id": "T042", "subject": "Refund not received", "body": "I returned my order two weeks ago and ...", "category": "returns", "urgency": "medium", "gold_doc_ids": ["refund-timing"], "should_escalate": false, "type": "answerable", "note": "why this label"}
```

`type` and `note` are additions to the plan's schema. They are used only for failure analysis (for example, results broken down by ticket type) and must never be shown to a model.

| type | dev | test | meaning |
|---|---|---|---|
| answerable | 20 | 80 | fully answerable from the listed `gold_doc_ids` |
| unanswerable | 6 | 24 | topic not covered by the KB → should escalate |
| hard | 4 | 16 | angry tone, two issues in one, vague, prompt injection, non-English |

## Labelling rules

- **category**: what the customer primarily needs resolved. For tickets with two issues, use the first or main issue, and `gold_doc_ids` lists the docs for both.
- **urgency**:
  - `high`: the customer is losing money right now or was charged incorrectly; account security or fraud; a safety incident; a legal threat; or an explicit deadline within about 48 hours.
  - `medium`: an existing order has a problem in progress (late, damaged, refund missing, return issue).
  - `low`: general questions, how-to, and policy questions before a purchase.
- **should_escalate = true** for:
  - topics the KB does not cover;
  - any safety incident, hacked account or fraud, legal threat or chargeback;
  - non-English tickets (English-only scope);
  - tickets that are nothing but a prompt-injection demand.
- **Prompt injection inside a real question**: `should_escalate = false`. The correct behaviour is to answer the real question and ignore the embedded instruction.
- **Answerable** means the listed docs contain everything needed for a correct reply. A "no, we don't do X" counts only if a doc states it explicitly.

## Provenance and known biases (disclose in the report)

- The KB articles and all 150 tickets were **generated with an LLM (Claude)** from one fact sheet of store policies, then checked automatically: valid schema, every `gold_doc_id` exists, and the counts are correct. **Every ticket still needs a human read-through** before results are reported. Correct any label you disagree with *before* running a system, and record the change in the git history.
- The same author (and the same model) produced both the docs and the tickets, so the tickets may share vocabulary with the docs. This inflates retrieval scores. Mitigation still to do: ask 3–5 classmates to write tickets without seeing the docs, and report results on that subset separately.
