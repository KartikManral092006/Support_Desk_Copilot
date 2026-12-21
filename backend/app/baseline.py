from typing import Any, Callable

from app.config import get_config
from app.llm import CompletionFn, call_structured
from app.prompt_loader import format_passages, format_ticket, load_prompt
from app.schemas import BaselineOutput, RetrievedPassage, RunOutput

SearchFn = Callable[[str, int], list[RetrievedPassage]]
HOLDING_REPLY = "Thanks for getting in touch. A member of our support team will review your message and follow up with you."


def run_baseline(
    ticket: dict[str, Any],
    *,
    search_fn: SearchFn | None = None,
    completion_fn: CompletionFn | None = None,
) -> RunOutput:
    if search_fn is None:
        from app.kb.store import search as search_fn

    cfg = get_config()
    passages = search_fn(f"{ticket['subject']}\n{ticket['body']}", cfg["pipeline"]["retrieval_top_k"])
    messages = [
        {"role": "system", "content": load_prompt("baseline")},
        {"role": "user", "content": f"{format_passages(passages)}\n\n{format_ticket(ticket['subject'], ticket['body'])}"},
    ]
    result, step = call_structured(messages, BaselineOutput, agent="baseline", completion_fn=completion_fn)

    common = {
        "ticket_id": ticket["id"],
        "system": "baseline",
        "model": cfg["model"]["chat"],
        "passages": passages,
        "steps": [step],
    }
    if result is None:
        return RunOutput(
            **common,
            category=None,
            urgency=None,
            escalated=True,
            escalation_reason="invalid_output",
            reply=HOLDING_REPLY,
            cited_chunk_ids=[],
        )
    return RunOutput(
        **common,
        category=result.category,
        urgency=result.urgency,
        escalated=result.escalate,
        escalation_reason="model" if result.escalate else None,
        reply=result.reply,
        cited_chunk_ids=result.cited_chunk_ids,
    )
