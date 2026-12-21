import pytest
from pydantic import ValidationError

from app.schemas import ReviewResult, TriageResult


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
