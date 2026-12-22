from typing import Any

from app.llm import CompletionFn, call_structured
from app.prompt_loader import format_passages, format_ticket, load_prompt
from app.schemas import DraftReply, RetrievedPassage, StepRecord


def draft(
    ticket: dict[str, Any],
    passages: list[RetrievedPassage],
    completion_fn: CompletionFn | None = None,
    records: str | None = None,
) -> tuple[DraftReply | None, StepRecord]:
    system = load_prompt("drafter")
    user = f"{format_passages(passages)}\n\n{format_ticket(ticket['subject'], ticket['body'])}"
    if records is not None:
        system = f"{system}\n\n{load_prompt('records')}"
        user = f"{format_passages(passages)}\n\n{records}\n\n{format_ticket(ticket['subject'], ticket['body'])}"
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    return call_structured(messages, DraftReply, agent="drafter", completion_fn=completion_fn)
