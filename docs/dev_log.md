# Development log

This log records every change made while tuning on the **dev set**, what was observed, and why each change was made. It exists so that the final design can be traced back to evidence, and so that it is clear none of it came from the test set.

All numbers here are from the 30 dev tickets. They are optimistic, because the same tickets were used to make the changes. They are not results. Results come from a single run per system on the 120 held-out test tickets.

## Fixed setup

| Item | Value |
|---|---|
| Chat model | `qwen2.5:3b` via Ollama, temperature 0 |
| Embedding model | `nomic-embed-text` (with `search_document:` / `search_query:` prefixes) |
| Knowledge base | 28 articles, 87 chunks (split on `##` headings) |
| Retrieval | top 3 chunks, cosine similarity |
| Dev set | 30 tickets: 20 answerable, 6 unanswerable, 4 hard; **7 should escalate** |

With only 7 tickets that should escalate, a difference of one or two tickets between systems is within noise.

## Summary of versions

| Version | Code | Change | Escalation TP / FP / FN | Answerable escalated | Median latency |
|---|---|---|---|---|---|
| Baseline, first prompt | not saved | single prompt with retrieval | 7 / 19 / 0 | 80% | about 5 s |
| Baseline | `24c48e9` | escalation made the exception | 5 / 5 / 2 | 15% | 5.3 s |
| Pipeline v1 | not in git | 4 agents, reviewer as gate, up to 2 revisions | 7 / 21 / 0 | 90% | 38.9 s |
| Pipeline v2 | `4ffbe5a` | narrower reviewer prompt, "revise" must name a claim | 7 / 18 / 0 | 80% | 35.3 s |
| Pipeline v3 | `e16d301` | advisory reviewer, no loop, flags must quote the draft | 2 / 0 / 5 | 0% | 25.8 s |
| Pipeline v4 | `62f373a` | drafter decides whether the passages answer the ticket | 4 / 3 / 3 | 15% | 25.4 s |

The first baseline numbers were counted by hand from the printed output of `scripts/try_baseline.py`; that run was not saved. Pipeline v1 was replaced before it was committed. Its prompts survive only in the local results folder, inside each step's `input_messages`. Every other row comes from a saved `summary.json`.

Every dev run was made with uncommitted changes in the working tree (`git_dirty: true` in `run.json`). The "Code" column gives the commit that contains the version that was run.

## Phase 1: retrieval check

- Raw ticket text as the query: a gold document appeared in the top 3 for the first 10 dev tickets that have gold documents, and for 23 of 24 across the whole dev set.
- Top-1 similarity scores do not separate answerable from unanswerable tickets. Unanswerable tickets scored 0.66–0.76 and answerable ones 0.60–0.84. The `min_retrieval_score` threshold (0.35) therefore never triggers, and no threshold would work. Escalation has to come from the agents.
- Caveat: the tickets and the documents were generated from the same fact sheet, so they share vocabulary. Retrieval on real tickets is likely to be worse.

## Baseline

**First prompt.** The model escalated 26 of 30 tickets, including simple how-to questions it had answered correctly in the same reply, and ended almost every reply with "a team member will follow up". The prompt said that a human reviews every reply. The model read that as a reason to escalate.

**Change.** Added a section stating that escalation is the exception, that human review is not a reason to escalate, and that non-escalated replies must answer fully. This is a prompt misunderstanding, not a capability limit, so fixing it was needed to avoid a strawman baseline.

**After.** Category accuracy 0.67, escalation precision 0.50, recall 0.71. Remaining problems, kept as genuine weaknesses:

- **Invented facts:** T039 says the pans are "PTFE-free" with "plastic handles", and neither fact is in any passage. T058 says store credit survives account deletion, when the article says it is forfeited.
- **A citation to a chunk that does not exist:** T105 cites `order-processing-times#0`.
- **Missed escalation rules:** T052 ("I filed a chargeback") was answered as normal.

The baseline was tuned once. It was not changed again.

## Pipeline v1: reviewer as a gate

**Design.** Triage, then retriever (query rewrite plus vector search), then drafter, then reviewer. The reviewer could approve, ask for a revision (at most 2), or escalate.

**Observed.** The reviewer answered "revise" 76 times out of 80. 24 of 30 tickets hit the revision limit; 18 of the 20 answerable tickets were escalated. Reading the transcripts showed three problems:

1. It flagged facts the passages state almost word for word (T067, the E1 error code).
2. It asked for every retrieved passage to be covered: descaling and app pairing on a question about one error code.
3. Its feedback made the next draft worse. On T063 the redraft invented "create an account first". On T140 the reviewer's own feedback introduced a false claim about a verification link.

**Also observed.** Query rewriting lowered the retrieval hit rate from 0.96 (raw ticket, baseline) to 0.88. On T063 the rewritten query missed the guest-returns article that the raw text found.

## Pipeline v2: narrower reviewer

**Changes.** Three were made at once, so their separate effects cannot be told apart:

1. The reviewer prompt was limited to checking facts against passages.
2. The drafter was told to answer only what was asked.
3. A "revise" verdict that names no unsupported claim is treated as "approve".

**Observed.** Almost no change: still "revise" on the first review for 26 of 28 drafts, and 80% of answerable tickets escalated. In the v2 transcripts, many of the reviewer's "unsupported claims" were not from the draft at all. They were copied from the ticket ("what does that mean") or from a passage.

## Pipeline v3: advisory reviewer

**Changes.**

- The reviewer runs once, with no revision loop. "Escalate" escalates. Otherwise the draft goes to the human agent with any flagged claims shown next to it.
- A flagged claim is kept only if it quotes the draft (normalised text, at least 80% overlap). Replaying this rule on the v2 reviews, it removed 15 of 28 claims. All 15 were text from the ticket or from a passage.

**Observed.**

- No answerable ticket was escalated, but escalation recall fell to 2 of 7, the same as the pipeline without a reviewer.
- The reviewer's own verdict was "revise" for all 28 drafts it saw. It never approved or escalated by itself. All 11 approvals came from the quote filter removing flags.
- Flags were kept on 61% of drafts, too many for an agent to take seriously.

**Diagnosis.** In the baseline, the model that decides about escalation can see the passages. In the pipeline, triage decides without passages, and the drafter sees them but was never asked whether they answer the question.

## Pipeline v4: drafter decides answerability

**Change.** A single change. `DraftReply` gained an `answerable` field, generated before the reply. If it is false, the ticket escalates without review.

**Observed.**

| | Baseline | Pipeline v4, no reviewer | Pipeline v4 |
|---|---|---|---|
| Category accuracy | 0.67 | 0.73 | 0.73 |
| Retrieval hit rate@3 | 0.96 | 0.88 | 0.88 |
| Escalation precision / recall | 0.50 / 0.71 | 0.50 / 0.43 | 0.57 / 0.57 |
| Escalated or flagged: recall | 0.71 | 0.43 | 0.86 |
| Answerable tickets escalated | 15% | 15% | 15% |
| Median latency | 5.3 s | 15.6 s | 25.4 s |
| Tokens per ticket | 991 | 1,401 | 2,079 |

The no-reviewer run produced identical drafts on all 30 tickets (temperature 0). Every difference between the last two columns therefore comes from the reviewer:

- **One extra correct escalation:** T112, a bank dispute already opened.
- **Flags on two should-escalate tickets** whose drafts contained invented facts: T036 (an invented cause for a hacked account) and T084 (an invented instruction to contact the carrier).
- **About 6 of the 10 flags were on facts the passages support:** T014, T105, T113, T121, T140, T141. This is a judgement from reading the transcripts, not a labelled measurement.
- **Cost:** one extra model call and about 10 seconds per ticket.

The reviewer's own verdict is still almost constant: "revise" on 23 drafts and "escalate" on 1, with no approvals. The 13 approvals in the summary all come from the quote filter removing flags that did not quote the draft. At this model size, the reviewer's verdict carries no information except its rare "escalate"; only its quoted flags do.

## Remaining errors in v4

| Ticket | Error | Cause |
|---|---|---|
| T036 hacked account | missed | triage did not apply the fraud rule |
| T052 chargeback filed | missed | triage did not apply the chargeback rule |
| T084 intercept a shipped package | missed | borderline gold label, flagged for review before the test run |
| T064 blender warranty | false alarm | the rewritten query did not retrieve the warranty article, so "unanswerable" was correct given the passages |
| T085 dead toaster | false alarm | the rewritten query retrieved SmartKettle passages instead of damaged items |
| T086 add to cart on Chrome | false alarm | the drafter was too cautious: the right article was retrieved |

## Threats to validity

- **Unequal tuning effort.** The baseline was tuned once and the pipeline four times, all on the same 30 tickets.
- **Small sample.** 7 should-escalate dev tickets; most differences above are one to three tickets.
- **One change at a time** was not followed in v2.
- **Generated data.** The knowledge base and all tickets were generated with an LLM (Claude) from one fact sheet. The tickets therefore share wording with the documents (see `data/README.md`).
- **Single runs.** Every number comes from one run at temperature 0. The variance check in PROJECT_PLAN.md Section 9.4 was done later; see "Variance check" below.
- **Unlabelled flag quality.** Flag precision above is an informal judgement; the blind groundedness labelling in Section 9.3 should replace it.

## Frozen for the test run

The pipeline is frozen at commit `62f373a`. Before any test-set run:

1. Read through all ticket labels; T084 and T119 especially.
2. Commit any label changes, then run each system once on the test set with `--confirm-test`.

No further changes should be made to prompts, routing or thresholds on the basis of test-set results.

Later commits add SQLite logging and the human-approval pause around the pipeline. To log each step as it finishes, the graph is now run with `stream` instead of `invoke`. Prompts, routing and thresholds are unchanged. Re-running T063 through the new code gave the same output from all four agents as the frozen dev run.

The baseline dev run (`20261221-140421`) was scored before the "escalated or flagged" metric existed. It was re-scored from its saved outputs with `run_eval --resume`; no model calls were made, the labels had not changed since they were written, and every existing number in its summary stayed the same. The new metric equals its escalation recall (0.71), since the baseline has no reviewer.

## Citation ids in brackets

The prompts show each passage as `[chunk_id]` and ask the model to copy the id "exactly as it appears in square brackets". The model sometimes copies the brackets too, so `cited_chunk_ids` holds `[refund-timing#0]` instead of `refund-timing#0`. The citation metrics compared ids exactly, so a bracketed id counted as a citation that was not retrieved and as not citing a gold document. In the baseline test run, 9 of the 85 answered replies had a bracketed id.

The metrics now strip brackets and spaces from cited ids before comparing. Prompts are unchanged, and no pipeline step reads the cited ids, so routing is not affected. Every run was re-scored from its saved outputs with `run_eval --resume`, with no model calls. Only the citation numbers changed:

| Run | Citations all retrieved | Cites a gold doc |
|---|---|---|
| Baseline, test | 0.8353 → 0.9412 | 0.8310 → 0.9577 |
| Multi-agent, test | 0.9275 → 1.0 | 0.8333 → 0.9091 |
| Multi-agent without reviewer, test | 0.9315 → 1.0 | 0.8286 → 0.9000 |
| Baseline, dev (`20261221-140421`) | 0.9000 → 0.9500 | 0.8333 → 0.8889 |

The other dev runs had no bracketed ids, so their numbers did not change. The no-reviewer dev run `20261221-144743` gained the "escalated or flagged" numbers it was scored without; its existing numbers stayed the same.

The two v1 runs (`20261221-141140`, `20261221-143102`) use the escalation reason `revision_limit`, which the schema dropped when the reviewer became advisory, so they stopped loading: they could not be re-scored, and the Evaluation page could not show them ticket by ticket. The schema accepts `revision_limit` again so old runs load; no current pipeline step produces it. Re-scoring them added the "escalated or flagged" numbers, which equal their escalation numbers because v1 never flagged a draft; no existing number changed. They contain no bracketed ids.

The ticket page matched cited ids exactly too, so the Sources panel showed a bracketed citation as "Not cited" and the citation list under the draft said the search did not return it. The page now strips the brackets the same way before matching. The stored outputs keep the ids as the model wrote them.

## Variance check

PROJECT_PLAN.md Section 9.4 asks for three runs of the full pipeline on a 30-ticket subset. The full pipeline (`multi_agent`) was run three times on the dev split, back to back, at commit `6027ff7` with a clean tree: runs `20261221-190120`, `20261221-191329` and `20261221-192618`. The v4 dev run `20261221-151052`, made earlier at commit `e16d301`, was compared as well. Setup: Ollama 0.32.5, `qwen2.5:3b` (digest `357c53fb659c`), `nomic-embed-text` (digest `0a109f422b47`), temperature 0, an Apple M1.

All four runs gave the same output on all 30 tickets at every step: triage, search query, retrieved passages, draft, citations, review verdict and flags. Every quality metric is therefore identical across the runs (escalation P / R 0.57 / 0.57, escalated-or-flagged recall 0.86). Only latency varied:

| Run | Latency median | Latency p95 |
|---|---|---|
| `20261221-190120` | 22.5 s | 35.1 s |
| `20261221-191329` | 25.2 s | 38.3 s |
| `20261221-192618` | 25.2 s | 39.4 s |
| `20261221-151052` (v4) | 25.4 s | 35.1 s |

At temperature 0 on this setup, run-to-run variation in quality is zero, so it is smaller than any gap between systems. The uncertainty that remains in a comparison comes from the ticket sample, which is why the test-set comparisons use confidence intervals and paired tests. Latency moved by up to about 13% between identical runs, with machine load, so latencies should only be compared between runs made back to back.

This holds for this machine, this Ollama version and these model builds; other hardware or versions may change the greedy output slightly. It also says nothing about how sensitive the pipeline is to the wording of a ticket.
