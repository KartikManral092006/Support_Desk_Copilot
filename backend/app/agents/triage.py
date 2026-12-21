from typing import Any

from app.llm import CompletionFn, call_structured
from app.prompt_loader import format_ticket, load_prompt
from app.schemas import StepRecord, TriageResult


def triage(ticket: dict[str, Any], completion_fn: CompletionFn | None = None) -> tuple[TriageResult | None, StepRecord]:
    messages = [
        {"role": "system", "content": load_prompt("triage")},
        {"role": "user", "content": format_ticket(ticket["subject"], ticket["body"])},
    ]
    return call_structured(messages, TriageResult, agent="triage", completion_fn=completion_fn)
