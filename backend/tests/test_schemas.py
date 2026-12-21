import pytest
from pydantic import ValidationError

from app.schemas import ReviewResult, RunOutput, TriageResult


def test_triage_accepts_valid_output():
    r = TriageResult.model_validate_json(
        '{"category": "returns", "urgency": "medium", "summary": "Refund missing", "needs_human": false}'
    )
    assert r.category == "returns"


def test_triage_rejects_unknown_category():
    with pytest.raises(ValidationError):
        TriageResult(category="weather", urgency="low", summary="", needs_human=False)


def test_review_rejects_unknown_verdict():
    with pytest.raises(ValidationError):
        ReviewResult(verdict="maybe", unsupported_claims=[], feedback="")


def test_run_output_from_the_v1_gate_reviewer_still_loads():
    old = {"ticket_id": "T001", "system": "multi_agent", "model": "m", "category": "returns", "urgency": "low",
           "escalated": True, "escalation_reason": "revision_limit", "reply": "", "cited_chunk_ids": [], "passages": [], "steps": []}
    output = RunOutput.model_validate(old)
    assert output.escalation_reason == "revision_limit"
    assert output.review_verdict is None and output.flagged_claims == []
