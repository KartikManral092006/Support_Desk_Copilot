# Groundedness labelling

This folder holds the blinded sample for the groundedness protocol (PROJECT_PLAN.md, section 9.3): 100 replies to 50 test tickets, to be labelled by hand.

| File | What it is |
|---|---|
| `sheet.md` | The replies to label, G001 to G100. Each item shows the ticket, the reply and the passages the reply cites. |
| `labels.csv` | Your labels, one row per item. |
| `labels_second.csv` | 15 items for a second labeller. |
| `key.json` | Which system wrote each item. Do not open it until every row of `labels.csv` is filled in. |
| `sample.json` | How the sample was drawn: seed, runs and tickets. |

## How to label

For each item, find every factual claim in the reply and check it against the cited passages only: not against the ticket, the rest of the help centre, or what you know about the shop.

Check these:

- policy rules, eligibility, time limits, amounts and prices
- product facts
- steps the customer is told to take
- actions or outcomes the reply promises, such as "I'll follow up with the courier" or "your refund has been issued"

Do not check these:

- greetings, thanks and apologies
- restating what the customer wrote
- offers of further help

Put one of these words in the `label` column:

| Label | Meaning |
|---|---|
| `fully` | Every claim is stated in, or follows directly from, the cited passages. |
| `partly` | At least one claim is supported and at least one is not. |
| `unsupported` | No claim is supported by the cited passages. |

If a reply makes no factual claims, label it `fully` and write `no claims` in `notes`.

In `unsupported_claims`, copy each claim you could not find support for, close to the reply's wording, separated by ` | `. These are later compared with the reviewer's flags, so be specific. Use `notes` for anything you were unsure about.

An invented example, not taken from the sheet:

> Passage: Refunds go back to the original payment method once the return reaches our warehouse.
>
> Reply: Your refund goes back to your original payment method once we receive the return. We'll also send you a 10% discount code.

Label `partly`, with `We'll also send you a 10% discount code` in `unsupported_claims`.

## Keeping it blind

- System names are removed and the items are shuffled.
- Citation markers such as `[refunds#0]` are removed from every reply, and every item lists its citations the same way. No claim in any reply was changed.
- Replies still differ in length and in how many passages they cite. Judge each one on its own claims.
- Fill in all of `labels.csv` before you open `key.json`.

## Second labeller

Give a classmate `sheet.md`, this README and `labels_second.csv`, but not your `labels.csv`. They label those 15 items on their own, without seeing or discussing your labels. Report how often the two of you agree next to the results.

## How the sample was drawn

- The pool is the 57 test tickets that all three systems answered without escalating, in the runs listed in `sample.json`. 50 were drawn at random with seed 20261221.
- The multi-agent and no-reviewer systems wrote word-for-word identical replies for all 50 tickets, so each ticket has two items: one from the baseline, and one that `key.json` assigns to both multi-agent systems.
- Because only answered tickets are in the pool, the results describe replies that would reach a customer. The 4 drafts the reviewer escalated are not in it.
- To rebuild the sheet, run `python -m eval.make_label_sheet` from `backend/`. It refuses to overwrite `labels.csv` unless you add `--force`.

## Scoring

Run `python -m eval.score_labels` from `backend/` (add `--out report.md` to save it). Until every row of `labels.csv` has a label it only reports progress, so you can run it while labelling without seeing which system wrote what. Once complete, it gives the share of replies in each label per system, a paired comparison, how well the reviewer's flags match your labels, and agreement with the second labeller.
