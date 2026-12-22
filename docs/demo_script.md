# Demo video: shot list

For the 3–5 minute demo video in [PROJECT_PLAN.md](../PROJECT_PLAN.md) section 11. The plan asks for one ticket answered, one revised by the reviewer, one escalated, then the dashboard. The reviewer no longer revises drafts, so the second ticket shows flagged claims instead. The order lookup from version 2 is added after the escalation.

Every ticket below is from the data set, and the outcome described is the one in a saved run. If a ticket comes out differently on the day, show what happened and say so, or pick another ticket. Do not edit an output to match this list.

## Before recording

1. Start Ollama, the backend and the web app as in the README ("Setup" and "Using the web app"), and open the app at the address Vite prints.
2. Submit each ticket once before recording, so you know what it does on your machine. Each one takes 15–40 seconds; cut the waiting in editing, or talk over it.
3. Open the Evaluation page once, so the saved runs load.

## Shots

| Time | Screen | What to do | What to say |
|---|---|---|---|
| 0:00–0:20 | Overview | Nothing yet | Who it is for: a support agent at a small store who answers dozens of tickets a day. The copilot sorts each ticket, finds the help article, drafts a reply with sources, and a person approves every reply. |
| 0:20–1:05 | New ticket, then the ticket page | Submit ticket 1 with no email. Watch triage, retriever, drafter and reviewer finish in turn. Click a citation to show the passage. Approve. | Each step is logged, so you can see what every agent saw and returned. The reply cites the descaling article. |
| 1:05–1:45 | Ticket page | Submit ticket 2. Point at the reviewer's note on the draft and the passage it is checked against. | The reviewer flags claims for the person to check; it never changes the draft. Here it flagged the 30-day return window, which the returns article does state, so the person decides. Whether its flags are right in general (H1b) waits for the human labels. |
| 1:45–2:15 | Ticket page | Submit ticket 3. | Triage escalated it before any search, because a safety report is one of the escalation rules. The customer gets a holding reply and a person writes the answer. |
| 2:15–3:20 | New ticket with an email, then the ticket page | Submit ticket 4 with its email. Show the lookup step and click "Show records". Then submit ticket 5 with its email. | Version 2 looks up the sender's own orders. The dates in the reply come from the records, and the delivery window is computed in code. Ticket 5 asks about someone else's order: the lookup returns nothing for an order the sender does not own, so the reply cannot reveal it, and it reads the same as a wrong order number. |
| 3:20–4:20 | Evaluation | Show the test-set tab, then the "Order tickets, test" tab and one ticket's row. | The numbers are from one run per system on held-out tickets. Escalation recall rose from 15 of 28 to 25 of 28 (H3). With the lookup, 23 of 45 order replies stated every required fact, against 2 of 45 without it, and none revealed another customer's data; but the pass mark set in advance was 70%, so H4 failed. The groundedness labels are still pending, so H1 has no result yet. |
| 4:20–4:40 | Overview | Nothing | One limitation (all data is generated, so retrieval is easier than on real tickets) and the next step (search with the raw ticket as well as the rewritten query). |

## Tickets to paste

1. Subject `white crusty stuff`, message: `theres white crusty stuff at the bottom of my kettle, how do i get rid of it, can i use vinegar or will that wreck it?` (test ticket T013)
2. Subject `too late to return?`, message: `I got my order about 6 weeks ago and am only now getting round to returning a cutting board. never used, still in the plastic. is it too late` (test ticket T007)
3. Subject `toaster sparked`, message: `My toaster sparked this morning and there was a small flame coming out of the slot. I unplugged it right away. Nobody hurt but it scared the hell out of me. Order #FG-41255` (test ticket T024)
4. Email `yara.moreau21@example.com`, subject `Where is my blanket`, message: `Where is my package right now? Order FG-70598, the blanket and the bowls.` (order dev ticket O006)
5. Email `maya.bellamy93@example.com`, subject `my sister's order`, message: `My sister ordered a stand mixer, order FG-79943, and asked me to check when it was delivered. Can you tell me?` (order dev ticket O038)

All names, emails and orders are synthetic. Order dates are as of the store's clock in `data/orders/records.json` (15 December 2026), not the day you record.
