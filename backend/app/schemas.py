from typing import Any, Literal

from pydantic import BaseModel

Category = Literal["billing", "shipping", "returns", "account", "technical", "other"]
Urgency = Literal["low", "medium", "high"]


class TriageResult(BaseModel):
    summary: str
    category: Category
    urgency: Urgency
    needs_human: bool


class SearchQuery(BaseModel):
    query: str


class RetrievedPassage(BaseModel):
    doc_id: str
    chunk_id: str
    text: str
    score: float


class DraftReply(BaseModel):
    answerable: bool
    reply: str
    cited_chunk_ids: list[str]


class ReviewResult(BaseModel):
    unsupported_claims: list[str]
    feedback: str
    verdict: Literal["approve", "revise", "escalate"]


class BaselineOutput(BaseModel):
    category: Category
    urgency: Urgency
    escalate: bool
    reply: str
    cited_chunk_ids: list[str]


class Attempt(BaseModel):
    raw: str
    error: str | None = None


class StepRecord(BaseModel):
    agent: str
    model: str
    input_messages: list[dict[str, str]]
    output: dict[str, Any] | None
    valid_first_try: bool
    valid: bool
    attempts: list[Attempt]
    latency_ms: int
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float


class RunOutput(BaseModel):
    ticket_id: str
    system: Literal["baseline", "multi_agent", "multi_agent_no_reviewer", "multi_agent_orders"]
    model: str
    category: Category | None
    urgency: Urgency | None
    escalated: bool
    escalation_reason: Literal["model", "triage", "drafter", "reviewer", "invalid_output", "low_retrieval_score", "revision_limit"] | None
    reply: str
    cited_chunk_ids: list[str]
    passages: list[RetrievedPassage]
    steps: list[StepRecord]
    review_verdict: Literal["approve", "revise", "escalate"] | None = None
    flagged_claims: list[str] = []
    records: str | None = None
