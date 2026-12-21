"""Output schemas for every agent (PROJECT_PLAN.md, Section 2.4).

Keep the category Literal in sync with `categories` in config.yaml.
"""

from typing import Literal

from pydantic import BaseModel


class TriageResult(BaseModel):
    category: Literal["billing", "shipping", "returns", "account", "technical", "other"]
    urgency: Literal["low", "medium", "high"]
    summary: str
    needs_human: bool


class RetrievedPassage(BaseModel):
    doc_id: str
    chunk_id: str
    text: str
    score: float


class DraftReply(BaseModel):
    reply: str
    cited_chunk_ids: list[str]


class ReviewResult(BaseModel):
    verdict: Literal["approve", "revise", "escalate"]
    unsupported_claims: list[str]
    feedback: str
