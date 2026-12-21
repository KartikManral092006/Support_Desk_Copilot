import pytest

import eval.make_failure_sheet as failures


def row(should_escalate, outcome, reason=None, type_="answerable", retrieval_hit=True, searched=True, flags=0):
    return {"should_escalate": should_escalate, "outcome": outcome, "escalation_reason": reason, "type": type_,
            "retrieval_hit": retrieval_hit, "searched": searched, "flags": flags}


@pytest.mark.parametrize("r, error", [
    (row(True, "answered"), "missed"),
    (row(True, "flagged"), "missed"),
    (row(False, "escalated", "drafter"), "false alarm"),
    (row(True, "escalated", "triage"), None),
    (row(False, "flagged", flags=1), None),
])
def test_routing_error(r, error):
    assert failures.routing_error(r) == error


@pytest.mark.parametrize("r, system, expected", [
    (row(False, "escalated", "triage"), "multi_agent", "wrong triage"),
    (row(False, "escalated", "invalid_output"), "multi_agent", "invalid output"),
    (row(False, "escalated", "reviewer"), "multi_agent", "over-escalation"),
    (row(False, "escalated", "drafter", retrieval_hit=False), "multi_agent", "missed retrieval"),
    (row(False, "escalated", "drafter", searched=False, retrieval_hit=None), "multi_agent", "missed retrieval"),
    (row(False, "escalated", "drafter"), "multi_agent", "over-escalation"),
    (row(False, "escalated", "model", retrieval_hit=False), "baseline", "missed retrieval"),
    (row(True, "answered", type_="hard"), "multi_agent", "wrong triage"),
    (row(True, "answered", type_="unanswerable", retrieval_hit=None), "multi_agent", "reviewer missed it"),
    (row(True, "flagged", type_="unanswerable", retrieval_hit=None, flags=1), "multi_agent", "unsupported claim"),
    (row(True, "answered", type_="unanswerable", retrieval_hit=None), "multi_agent_no_reviewer", "unsupported claim"),
    (row(True, "answered", type_="unanswerable", retrieval_hit=None), "baseline", "unsupported claim"),
])
def test_suggested_category(r, system, expected):
    assert failures.suggest(r, system) == expected


def test_existing_categories_are_not_overwritten(tmp_path):
    (tmp_path / "failures.csv").write_text("ticket,system,error,escalated_by,suggested,category,notes\nT1,baseline,missed,,,wrong triage,\n")
    with pytest.raises(SystemExit, match="already exists"):
        failures.main(["--out", str(tmp_path)])
    assert "wrong triage" in (tmp_path / "failures.csv").read_text()
