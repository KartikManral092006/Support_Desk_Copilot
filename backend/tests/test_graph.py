import json
from types import SimpleNamespace

import pytest

from app.agents.reviewer import grounded_flags, quotes_draft
from app.graph import (
    escalation_reason,
    review_verdict,
    route_after_drafter,
    route_after_retriever,
    route_after_reviewer,
    route_after_triage,
    run_multi_agent,
)
from app.schemas import DraftReply, RetrievedPassage, ReviewResult, StepRecord, TriageResult

TICKET = {"id": "T900", "subject": "refund?", "body": "where is my refund, what does that mean"}
TRIAGE_OK = {"summary": "Asks about refund timing", "category": "returns", "urgency": "medium", "needs_human": False}
QUERY = {"query": "refund timing"}
DRAFT_TEXT = "Refunds are issued within 5 business days. Your bank may take 3 days to show it."
DRAFT = {"answerable": True, "reply": DRAFT_TEXT, "cited_chunk_ids": ["refund-timing#0"]}
CANNOT_ANSWER = {"answerable": False, "reply": "A team member will follow up.", "cited_chunk_ids": []}
APPROVE = {"unsupported_claims": [], "feedback": "", "verdict": "approve"}
FLAGGED = {"unsupported_claims": ["Your bank may take 3 days to show it."], "feedback": "3 days is not stated.", "verdict": "revise"}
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


def full_model(review):
    return ScriptedModel(TriageResult=[TRIAGE_OK], SearchQuery=[QUERY], DraftReply=[DRAFT], ReviewResult=[review])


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
    unanswerable = DraftReply(**CANNOT_ANSWER)
    assert route_after_drafter({"draft": unanswerable}, reviewer_enabled=True) == "escalate"
    assert route_after_drafter({"draft": unanswerable}, reviewer_enabled=False) == "escalate"


@pytest.mark.parametrize("verdict, expected", [("approve", "done"), ("revise", "done"), ("escalate", "escalate")])
def test_route_after_reviewer_never_loops(verdict, expected):
    assert route_after_reviewer({"review": review_result(verdict)}) == expected


def test_route_after_reviewer_invalid_output():
    assert route_after_reviewer({"review": None}) == "escalate"


def test_review_verdict_follows_kept_flags():
    assert review_verdict(review_result("revise"), flags=["3 days"]) == "revise"
    assert review_verdict(review_result("revise"), flags=[]) == "approve"
    assert review_verdict(review_result("approve", claims=()), flags=[]) == "approve"
    assert review_verdict(review_result("escalate", claims=()), flags=[]) == "escalate"
    assert review_verdict(None, flags=[]) is None


def test_escalation_reason():
    assert escalation_reason({"triage": triage_result(True), "steps": [step()]}) == "triage"
    assert escalation_reason({"triage": None, "steps": [step(valid=False)]}) == "invalid_output"
    assert escalation_reason({"passages": [], "steps": [step(), step()]}) == "low_retrieval_score"
    assert escalation_reason({"review": review_result("escalate"), "steps": [step()]}) == "reviewer"
    assert escalation_reason({"passages": [], "draft": DraftReply(**CANNOT_ANSWER), "steps": [step()]}) == "drafter"


def test_quotes_draft_accepts_exact_and_lightly_changed_quotes():
    assert quotes_draft("Your bank may take 3 days to show it.", DRAFT_TEXT)
    assert quotes_draft("your bank may take 3 days to show it", DRAFT_TEXT)
    assert quotes_draft("bank may take 3 days to show", DRAFT_TEXT)


def test_quotes_draft_rejects_text_from_ticket_or_passages():
    assert not quotes_draft("what does that mean", DRAFT_TEXT)
    assert not quotes_draft("Refunds go to the original payment method.", DRAFT_TEXT)
    assert not quotes_draft("", DRAFT_TEXT)


def test_grounded_flags_keeps_only_draft_quotes_once():
    claims = ["Your bank may take 3 days to show it.", "what does that mean", "Your bank may take 3 days to show it."]
    assert grounded_flags(claims, DRAFT_TEXT) == ["Your bank may take 3 days to show it."]


def test_clean_draft_is_delivered():
    model = full_model(APPROVE)
    out = run(model)
    assert model.agents() == ["TriageResult", "SearchQuery", "DraftReply", "ReviewResult"]
    assert not out.escalated and out.reply == DRAFT_TEXT and out.cited_chunk_ids == ["refund-timing#0"]
    assert out.review_verdict == "approve" and out.flagged_claims == []
    assert [s.agent for s in out.steps] == ["triage", "retriever", "drafter", "reviewer"]


def test_flagged_draft_is_delivered_with_flags_and_not_redrafted():
    model = full_model(FLAGGED)
    out = run(model)
    assert not out.escalated and out.reply == DRAFT_TEXT
    assert out.review_verdict == "revise" and out.flagged_claims == ["Your bank may take 3 days to show it."]
    assert model.agents().count("DraftReply") == 1


def test_flags_that_do_not_quote_the_draft_are_dropped():
    misquoted = {"unsupported_claims": ["what does that mean"], "feedback": "", "verdict": "revise"}
    out = run(full_model(misquoted))
    assert not out.escalated and out.flagged_claims == [] and out.review_verdict == "approve"
    assert out.steps[-1].output["unsupported_claims"] == ["what does that mean"]


def test_reviewer_escalation():
    out = run(full_model(ESCALATE))
    assert out.escalated and out.escalation_reason == "reviewer" and out.cited_chunk_ids == []
    assert out.review_verdict == "escalate" and out.reply != DRAFT_TEXT


def test_invalid_review_twice_escalates():
    model = ScriptedModel(TriageResult=[TRIAGE_OK], SearchQuery=[QUERY], DraftReply=[DRAFT], ReviewResult=["bad", "bad"])
    out = run(model)
    assert out.escalated and out.escalation_reason == "invalid_output" and out.review_verdict is None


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
    assert "ReviewResult" not in model.agents() and out.review_verdict is None


def test_invalid_draft_twice_escalates():
    model = ScriptedModel(TriageResult=[TRIAGE_OK], SearchQuery=[QUERY], DraftReply=["bad", "bad"])
    out = run(model)
    assert out.escalated and out.escalation_reason == "invalid_output"
    assert out.category == "returns"


def test_unanswerable_draft_escalates_without_review():
    model = ScriptedModel(TriageResult=[TRIAGE_OK], SearchQuery=[QUERY], DraftReply=[CANNOT_ANSWER])
    out = run(model)
    assert out.escalated and out.escalation_reason == "drafter"
    assert "ReviewResult" not in model.agents()
    assert out.reply != CANNOT_ANSWER["reply"] and out.cited_chunk_ids == [] and out.review_verdict is None


def test_unanswerable_draft_escalates_in_no_reviewer_ablation():
    model = ScriptedModel(TriageResult=[TRIAGE_OK], SearchQuery=[QUERY], DraftReply=[CANNOT_ANSWER])
    out = run(model, reviewer_enabled=False)
    assert out.escalated and out.escalation_reason == "drafter"


def test_drafter_decides_answerable_before_writing_reply():
    assert list(DraftReply.model_json_schema()["properties"])[:2] == ["answerable", "reply"]
