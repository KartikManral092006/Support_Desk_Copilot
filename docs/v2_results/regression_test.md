# multi_agent against multi_agent_orders (test)

Runs: `20261221-171529_multi_agent_test_ollama-chat-qwen2.5-3b` (commit c5e778e) and `20261222-143349_multi_agent_orders_test_ollama-chat-qwen2.5-3b` (commit 9012430), 120 shared tickets. Intervals are 95% Wilson intervals; p is the exact McNemar test on the same tickets.

| Measure | multi_agent | multi_agent_orders | Only multi_agent | Only multi_agent_orders | p |
|---|---|---|---|---|---|
| Should-escalate tickets escalated | 25/28 = 0.89 (0.73-0.96) | 25/28 = 0.89 (0.73-0.96) | 0 | 0 | 1.000 |
| Answerable tickets escalated | 19/80 = 0.24 (0.16-0.34) | 19/80 = 0.24 (0.16-0.34) | 0 | 0 | 1.000 |
| Tickets that should be answered, escalated | 26/92 = 0.28 (0.20-0.38) | 26/92 = 0.28 (0.20-0.38) | 0 | 0 | 1.000 |
| Category correct | 81/120 = 0.68 (0.59-0.75) | 81/120 = 0.68 (0.59-0.75) | 0 | 0 | 1.000 |
| Urgency correct | 84/120 = 0.70 (0.61-0.77) | 84/120 = 0.70 (0.61-0.77) | 0 | 0 | 1.000 |

Tickets where the two runs differ:

| Output | Tickets that differ | Which |
|---|---|---|
| escalation decision | 0 of 120 | none |
| escalation reason | 0 of 120 | none |
| category | 0 of 120 | none |
| urgency | 0 of 120 | none |
| reply text | 0 of 120 | none |
| cited passages | 0 of 120 | none |

## Why every output is the same

The version 1 test tickets carry no sender email, so version 2's lookup step finds no records, and the drafter and reviewer get exactly the prompts version 1 gives them (`backend/tests/test_orders.py` checks this). At temperature 0 the same prompts give the same outputs. The check shows that adding the lookup changes nothing for a ticket without an email. It does not show how version 2 routes out-of-scope, safety or injection tickets that arrive with an email and records in the prompt; none were run.

The version 2 run stopped after 47 of the 120 tickets, when neither it nor the Ollama server was running any more, and was resumed from the same folder with `--resume`. Between its starting commit (9012430) and the resume, `backend/app` changed only in the API endpoint that serves results to the Evaluation page; the pipeline, prompts, config and articles were the same. Latency is not comparable between the two runs: the median was 22.6 s for version 1 and 25.2 s for version 2, with identical outputs.
