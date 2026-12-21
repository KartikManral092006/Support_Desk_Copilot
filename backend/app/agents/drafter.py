from typing import Any

from app.llm import CompletionFn, call_structured
from app.prompt_loader import format_passages, format_ticket, load_prompt
from app.schemas import DraftReply, RetrievedPassage, ReviewResult, StepRecord


def draft(
    ticket: dict[str, Any],
    passages: list[RetrievedPassage],
    previous: DraftReply | None = None,
    review: ReviewResult | None = None,
    completion_fn: CompletionFn | None = None,
) -> tuple[DraftReply | None, StepRecord]:
    parts = [format_passages(passages), format_ticket(ticket["subject"], ticket["body"])]
    if previous is not None and review is not None:
        claims = "\n".join(f"- {c}" for c in review.unsupported_claims) or "- none listed"
        parts.append(
            f"Your previous draft:\n{previous.reply}\n\n"
            f"Reviewer found these unsupported claims:\n{claims}\n\n"
            f"Reviewer feedback: {review.feedback}"
        )
    messages = [
        {"role": "system", "content": load_prompt("drafter")},
        {"role": "user", "content": "\n\n".join(parts)},
    ]
    return call_structured(messages, DraftReply, agent="drafter", completion_fn=completion_fn)
