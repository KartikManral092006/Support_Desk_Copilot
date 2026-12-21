from typing import Any

from app.llm import CompletionFn, call_structured
from app.prompt_loader import format_passages, format_ticket, load_prompt
from app.schemas import DraftReply, RetrievedPassage, ReviewResult, StepRecord


def review(
    ticket: dict[str, Any],
    passages: list[RetrievedPassage],
    draft: DraftReply,
    completion_fn: CompletionFn | None = None,
) -> tuple[ReviewResult | None, StepRecord]:
    content = "\n\n".join(
        [
            format_passages(passages),
            format_ticket(ticket["subject"], ticket["body"]),
            f"Draft reply to check:\n{draft.reply}",
        ]
    )
    messages = [
        {"role": "system", "content": load_prompt("reviewer")},
        {"role": "user", "content": content},
    ]
    return call_structured(messages, ReviewResult, agent="reviewer", completion_fn=completion_fn)
