from typing import Any, Callable

from app.llm import CompletionFn, call_structured
from app.prompt_loader import format_ticket, load_prompt
from app.schemas import RetrievedPassage, SearchQuery, StepRecord

SearchFn = Callable[[str, int], list[RetrievedPassage]]


def rewrite_query(
    ticket: dict[str, Any], summary: str, completion_fn: CompletionFn | None = None
) -> tuple[SearchQuery | None, StepRecord]:
    messages = [
        {"role": "system", "content": load_prompt("retriever")},
        {"role": "user", "content": f"Triage summary: {summary}\n\n{format_ticket(ticket['subject'], ticket['body'])}"},
    ]
    return call_structured(messages, SearchQuery, agent="retriever", completion_fn=completion_fn)


def retrieve(query: str, k: int, search_fn: SearchFn | None = None) -> list[RetrievedPassage]:
    if search_fn is None:
        from app.kb.store import search as search_fn
    return search_fn(query, k)
