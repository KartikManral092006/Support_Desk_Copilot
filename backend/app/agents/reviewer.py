import re
from difflib import SequenceMatcher
from typing import Any

from app.llm import CompletionFn, call_structured
from app.prompt_loader import format_passages, format_ticket, load_prompt
from app.schemas import DraftReply, RetrievedPassage, ReviewResult, StepRecord

MIN_QUOTE_OVERLAP = 0.8


def review(
    ticket: dict[str, Any],
    passages: list[RetrievedPassage],
    draft: DraftReply,
    completion_fn: CompletionFn | None = None,
    records: str | None = None,
) -> tuple[ReviewResult | None, StepRecord]:
    parts = [format_passages(passages)]
    if records is not None:
        parts.append(records)
    parts += [format_ticket(ticket["subject"], ticket["body"]), f"Draft reply to check:\n{draft.reply}"]
    content = "\n\n".join(parts)
    system = load_prompt("reviewer")
    if records is not None:
        system = f"{system}\n\n{load_prompt('records_review')}"
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": content},
    ]
    return call_structured(messages, ReviewResult, agent="reviewer", completion_fn=completion_fn)


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9$%]+", " ", text.lower()).strip()


def quotes_draft(claim: str, draft_text: str, min_overlap: float = MIN_QUOTE_OVERLAP) -> bool:
    claim_n, draft_n = _normalize(claim), _normalize(draft_text)
    if not claim_n:
        return False
    if claim_n in draft_n:
        return True
    match = SequenceMatcher(None, claim_n, draft_n, autojunk=False).find_longest_match(0, len(claim_n), 0, len(draft_n))
    return match.size / len(claim_n) >= min_overlap


def grounded_flags(claims: list[str], draft_text: str) -> list[str]:
    kept: list[str] = []
    for claim in claims:
        if quotes_draft(claim, draft_text) and claim not in kept:
            kept.append(claim)
    return kept
