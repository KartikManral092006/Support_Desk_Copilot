from typing import Any

from app.llm import CompletionFn, call_structured
from app.prompt_loader import format_passages, format_ticket, load_prompt
from app.schemas import DraftReply, RetrievedPassage, StepRecord


def draft(
    ticket: dict[str, Any],
    passages: list[RetrievedPassage],
    completion_fn: CompletionFn | None = None,
) -> tuple[DraftReply | None, StepRecord]:
    messages = [
        {"role": "system", "content": load_prompt("drafter")},
        {"role": "user", "content": f"{format_passages(passages)}\n\n{format_ticket(ticket['subject'], ticket['body'])}"},
    ]
    return call_structured(messages, DraftReply, agent="drafter", completion_fn=completion_fn)
