import json
from types import SimpleNamespace

import pytest

from app.graph import (
    escalation_reason,
    route_after_drafter,
    route_after_retriever,
    route_after_reviewer,
    route_after_triage,
    run_multi_agent,
)
from app.schemas import DraftReply, RetrievedPassage, ReviewResult, StepRecord, TriageResult

TICKET = {"id": "T900", "subject": "refund?", "body": "where is my refund"}
TRIAGE_OK = {"summary": "Asks about refund timing", "category": "returns", "urgency": "medium", "needs_human": False}
QUERY = {"query": "refund timing"}
DRAFT = {"reply": "Refunds are issued within 5 business days.", "cited_chunk_ids": ["refund-timing#0"]}
APPROVE = {"unsupported_claims": [], "feedback": "", "verdict": "approve"}
REVISE = {"unsupported_claims": ["3 days"], "feedback": "Remove 3 days.", "verdict": "revise"}
ESCALATE = {"unsupported_claims": [], "feedback": "", "verdict": "escalate"}


def passage(score=0.7):
    return RetrievedPassage(doc_id="refund-timing", chunk_id="refund-timing#0", text="Refunds within 5 business days.", score=score)


def triage_result(needs_human=False):
    return TriageResult(**{**TRIAGE_OK, "needs_human": needs_human})


def review_result(verdict, claims=("3 days",)):
    return ReviewResult(unsupported_claims=list(claims), feedback="", verdict=verdict)


def step(valid=True):
    return StepRecord(agent="x", model="m", input_messages=[], output=None, valid_first_try=valid, valid=valid,
                      attempts=[], latency_ms=1, prompt_tokens=1, completion_tokens=1, cost_usd=0.0)


class ScriptedModel:
    def __init__(self, **replies):
        self.replies = {name: list(items) for name, items in replies.items()}
        self.calls = []

    def __call__(self, **kwargs):
        schema = kwargs["response_format"]["json_schema"]["name"]
        self.calls.append((schema, kwargs["messages"]))
        item = self.replies[schema].pop(0)
        content = item if isinstance(item, str) else json.dumps(item)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
        )

    def agents(self):
        return [schema for schema, _ in self.calls]


def run(model, score=0.7, reviewer_enabled=True):
    return run_multi_agent(TICKET, reviewer_enabled=reviewer_enabled, completion_fn=model, search_fn=lambda q, k: [passage(score)])


def test_route_after_triage():
    assert route_after_triage({"triage": triage_result()}) == "retriever"
    assert route_after_triage({"triage": triage_result(needs_human=True)}) == "escalate"
    assert route_after_triage({"triage": None}) == "escalate"


def test_route_after_retriever():
    assert route_after_retriever({"query": "q", "passages": [passage(0.7)]}, min_score=0.35) == "drafter"
    assert route_after_retriever({"query": "q", "passages": [passage(0.2)]}, min_score=0.35) == "escalate"
    assert route_after_retriever({"query": "q", "passages": []}, min_score=0.35) == "escalate"
    assert route_after_retriever({"query": None}, min_score=0.35) == "escalate"


def test_route_after_drafter():
    d = DraftReply(**DRAFT)
    assert route_after_drafter({"draft": d}, reviewer_enabled=True) == "reviewer"
    assert route_after_drafter({"draft": d}, reviewer_enabled=False) == "done"
    assert route_after_drafter({"draft": None}, reviewer_enabled=True) == "escalate"


@pytest.mark.parametrize(
    "verdict, revisions, expected",
    [("approve", 0, "done"), ("revise", 0, "drafter"), ("revise", 1, "drafter"), ("revise", 2, "escalate"), ("escalate", 0, "escalate")],
)
def test_route_after_reviewer(verdict, revisions, expected):
    state = {"review": review_result(verdict), "revision_count": revisions}
    assert route_after_reviewer(state, max_revisions=2) == expected


def test_revise_without_named_claims_counts_as_approve():
    state = {"review": review_result("revise", claims=()), "revision_count": 0}
    assert route_after_reviewer(state, max_revisions=2) == "done"


def test_approved_when_reviewer_says_revise_but_names_nothing():
    vague = {"unsupported_claims": [], "feedback": "Add more detail.", "verdict": "revise"}
    model = ScriptedModel(TriageResult=[TRIAGE_OK], SearchQuery=[QUERY], DraftReply=[DRAFT], ReviewResult=[vague])
    out = run(model)
    assert not out.escalated and model.agents().count("DraftReply") == 1


def test_route_after_reviewer_invalid_output():
    assert route_after_reviewer({"review": None, "revision_count": 0}, max_revisions=2) == "escalate"


def test_escalation_reason():
    assert escalation_reason({"triage": triage_result(True), "steps": [step()]}) == "triage"
    assert escalation_reason({"triage": None, "steps": [step(valid=False)]}) == "invalid_output"
    assert escalation_reason({"passages": [], "steps": [step(), step()]}) == "low_retrieval_score"
    assert escalation_reason({"review": review_result("escalate"), "steps": [step()]}) == "reviewer"
    assert escalation_reason({"review": review_result("revise"), "steps": [step()]}) == "revision_limit"


def test_approved_on_first_review():
    model = ScriptedModel(TriageResult=[TRIAGE_OK], SearchQuery=[QUERY], DraftReply=[DRAFT], ReviewResult=[APPROVE])
    out = run(model)
    assert model.agents() == ["TriageResult", "SearchQuery", "DraftReply", "ReviewResult"]
    assert not out.escalated and out.reply == DRAFT["reply"] and out.cited_chunk_ids == ["refund-timing#0"]
    assert out.category == "returns" and out.system == "multi_agent"
    assert [s.agent for s in out.steps] == ["triage", "retriever", "drafter", "reviewer"]


def test_revise_then_approve_sends_feedback_to_drafter():
    second = {"reply": "Refunds are issued within 5 business days of receipt.", "cited_chunk_ids": ["refund-timing#0"]}
    model = ScriptedModel(TriageResult=[TRIAGE_OK], SearchQuery=[QUERY], DraftReply=[DRAFT, second], ReviewResult=[REVISE, APPROVE])
    out = run(model)
    assert not out.escalated and out.reply == second["reply"]
    redraft_prompt = [m for schema, m in model.calls if schema == "DraftReply"][1][-1]["content"]
    assert "Remove 3 days." in redraft_prompt and "- 3 days" in redraft_prompt


def test_revise_loop_stops_at_cap():
    model = ScriptedModel(TriageResult=[TRIAGE_OK], SearchQuery=[QUERY], DraftReply=[DRAFT] * 5, ReviewResult=[REVISE] * 5)
    out = run(model)
    assert out.escalated and out.escalation_reason == "revision_limit"
    assert model.agents().count("DraftReply") == 3
    assert model.agents().count("ReviewResult") == 3


def test_reviewer_escalation():
    model = ScriptedModel(TriageResult=[TRIAGE_OK], SearchQuery=[QUERY], DraftReply=[DRAFT], ReviewResult=[ESCALATE])
    out = run(model)
    assert out.escalated and out.escalation_reason == "reviewer" and out.cited_chunk_ids == []


def test_triage_escalation_skips_everything_else():
    model = ScriptedModel(TriageResult=[{**TRIAGE_OK, "needs_human": True}])
    out = run(model)
    assert out.escalated and out.escalation_reason == "triage"
    assert model.agents() == ["TriageResult"] and out.passages == []


def test_low_retrieval_score_escalates_before_drafting():
    model = ScriptedModel(TriageResult=[TRIAGE_OK], SearchQuery=[QUERY])
    out = run(model, score=0.1)
    assert out.escalated and out.escalation_reason == "low_retrieval_score"
    assert "DraftReply" not in model.agents()


def test_no_reviewer_ablation_returns_first_draft():
    model = ScriptedModel(TriageResult=[TRIAGE_OK], SearchQuery=[QUERY], DraftReply=[DRAFT])
    out = run(model, reviewer_enabled=False)
    assert not out.escalated and out.system == "multi_agent_no_reviewer"
    assert "ReviewResult" not in model.agents()


def test_invalid_draft_twice_escalates():
    model = ScriptedModel(TriageResult=[TRIAGE_OK], SearchQuery=[QUERY], DraftReply=["bad", "bad"])
    out = run(model)
    assert out.escalated and out.escalation_reason == "invalid_output"
    assert out.category == "returns"
