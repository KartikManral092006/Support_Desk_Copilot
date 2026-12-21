import pytest

from app.schemas import RetrievedPassage, RunOutput, StepRecord
from eval.metrics import (
    category_metrics,
    citation_metrics,
    escalation_metrics,
    escalation_rate_by_type,
    latency_and_cost,
    retrieval_hit_rate,
    review_metrics,
    schema_validity,
    summarize,
    ticket_outcomes,
    urgency_accuracy,
)


def step(latency_ms=1000, valid_first_try=True, valid=True, tokens=(100, 20), cost=0.0):
    return StepRecord(
        agent="baseline", model="m", input_messages=[], output=None,
        valid_first_try=valid_first_try, valid=valid, attempts=[],
        latency_ms=latency_ms, prompt_tokens=tokens[0], completion_tokens=tokens[1], cost_usd=cost,
    )


def passage(chunk_id):
    return RetrievedPassage(doc_id=chunk_id.split("#")[0], chunk_id=chunk_id, text="", score=0.5)


def output(ticket_id="T1", escalated=False, category="billing", urgency="low", cited=(), retrieved=(), steps=None):
    return RunOutput(
        ticket_id=ticket_id, system="baseline", model="m", category=category, urgency=urgency,
        escalated=escalated, escalation_reason="model" if escalated else None, reply="",
        cited_chunk_ids=list(cited), passages=[passage(c) for c in retrieved], steps=steps or [step()],
    )


def test_category_accuracy_and_macro_f1_over_present_labels():
    result = category_metrics(["billing", "billing", "shipping", "returns"], ["billing", "shipping", "shipping", None])
    assert result["accuracy"] == 0.5
    assert result["macro_f1"] == pytest.approx((2 / 3 + 2 / 3 + 0) / 3, abs=1e-4)


def test_invalid_category_lands_in_none_column():
    result = category_metrics(["returns"], [None])
    returns_row = result["confusion"]["matrix"][result["confusion"]["labels"].index("returns")]
    assert returns_row[-1] == 1 and result["confusion"]["predicted_labels"][-1] == "none"


def test_urgency_accuracy():
    assert urgency_accuracy(["low", "high", "medium"], ["low", "low", None]) == pytest.approx(1 / 3, abs=1e-4)


def test_hit_rate_skips_tickets_without_gold_docs():
    result = retrieval_hit_rate([["a"], ["b"], []], [["a", "x"], ["c"], ["a"]])
    assert result == {"hit_rate": 0.5, "n": 2}


def test_escalation_counts():
    result = escalation_metrics([True, True, False, False], [True, False, True, False])
    assert (result["tp"], result["fp"], result["fn"], result["tn"]) == (1, 1, 1, 1)
    assert result["precision"] == result["recall"] == result["f1"] == 0.5


def test_escalation_precision_undefined_when_nothing_escalated():
    result = escalation_metrics([True, False], [False, False])
    assert result["precision"] is None and result["recall"] == 0.0 and result["f1"] is None


def test_schema_validity_counts_every_step():
    outputs = [output(steps=[step(), step(valid_first_try=False)]), output(steps=[step(valid_first_try=False, valid=False)])]
    assert schema_validity(outputs) == {"first_try": pytest.approx(1 / 3, abs=1e-4), "after_retry": pytest.approx(2 / 3, abs=1e-4), "n_calls": 3}


def test_citation_metrics_ignore_escalated_and_catch_invented_ids():
    outputs = [
        output(cited=["refund-timing#0"], retrieved=["refund-timing#0", "gift-cards#1"]),
        output(cited=["made-up#0"], retrieved=["refund-timing#0"]),
        output(cited=[], retrieved=["refund-timing#0"]),
        output(escalated=True, cited=["made-up#0"]),
    ]
    result = citation_metrics(outputs, [["refund-timing"], ["refund-timing"], ["refund-timing"], []])
    assert result["answered"] == 3
    assert result["has_citations"] == pytest.approx(2 / 3, abs=1e-4)
    assert result["all_citations_retrieved"] == pytest.approx(1 / 3, abs=1e-4)
    assert result["cites_a_gold_doc"] == pytest.approx(1 / 3, abs=1e-4)


def test_citation_ids_wrapped_in_brackets_count_as_the_passage_they_name():
    outputs = [
        output(cited=["[refund-timing#0]"], retrieved=["refund-timing#0"]),
        output(cited=["[made-up#0]"], retrieved=["refund-timing#0"]),
    ]
    result = citation_metrics(outputs, [["refund-timing"], ["refund-timing"]])
    assert result["all_citations_retrieved"] == pytest.approx(1 / 2, abs=1e-4)
    assert result["cites_a_gold_doc"] == pytest.approx(1 / 2, abs=1e-4)


def test_latency_sums_steps_per_ticket():
    outputs = [output(steps=[step(1000), step(3000)]), output(steps=[step(2000)]), output(steps=[step(10000)])]
    result = latency_and_cost(outputs)
    assert result["latency_ms_median"] == 4000
    assert result["tokens_per_ticket"] == round((240 + 120 + 120) / 3)
    assert result["cost_usd_per_ticket"] == 0.0


def test_escalation_rate_by_type():
    result = escalation_rate_by_type(["answerable", "answerable", "unanswerable"], [True, False, True])
    assert result == {"answerable": {"escalated": 0.5, "n": 2}, "unanswerable": {"escalated": 1.0, "n": 1}}


def test_summarize_pairs_by_id_and_rejects_missing_outputs():
    tickets = [
        {"id": "T1", "category": "billing", "urgency": "low", "gold_doc_ids": ["a"], "should_escalate": False, "type": "answerable"},
        {"id": "T2", "category": "other", "urgency": "low", "gold_doc_ids": [], "should_escalate": True, "type": "unanswerable"},
    ]
    outputs = [output("T2", escalated=True, category="other"), output("T1", retrieved=["a#0"], cited=["a#0"])]
    result = summarize(tickets, outputs)
    assert result["category"]["accuracy"] == 1.0
    assert result["escalation"]["tp"] == 1 and result["escalation"]["tn"] == 1
    assert result["retrieval"]["hit_rate"] == 1.0
    with pytest.raises(ValueError):
        summarize(tickets, outputs[:1])


def test_review_metrics_count_kept_and_raw_flags():
    reviewer_step = step()
    reviewer_step.agent = "reviewer"
    reviewer_step.output = {"unsupported_claims": ["a", "b"]}
    flagged = output("T1", steps=[reviewer_step])
    flagged.review_verdict, flagged.flagged_claims = "revise", ["a"]
    clean = output("T2")
    clean.review_verdict = "approve"
    escalated = output("T3", escalated=True)
    escalated.review_verdict = "escalate"
    result = review_metrics([flagged, clean, escalated])
    assert result["reviewed"] == 3
    assert result["verdicts"] == {"approve": 1, "escalate": 1, "revise": 1}
    assert result["flagged_share"] == 0.5
    assert (result["kept_flags"], result["raw_flags"]) == (1, 2)


def test_review_metrics_absent_for_baseline():
    assert review_metrics([output()]) is None


def test_needs_attention_counts_flagged_drafts():
    tickets = [
        {"id": "T1", "category": "billing", "urgency": "low", "gold_doc_ids": [], "should_escalate": True, "type": "unanswerable"},
        {"id": "T2", "category": "billing", "urgency": "low", "gold_doc_ids": [], "should_escalate": False, "type": "answerable"},
    ]
    flagged = output("T1")
    flagged.review_verdict, flagged.flagged_claims = "revise", ["invented fact"]
    clean = output("T2")
    clean.review_verdict = "approve"
    result = summarize(tickets, [flagged, clean])
    assert result["escalation"]["tp"] == 0
    assert result["needs_attention"]["tp"] == 1 and result["needs_attention"]["tn"] == 1


def test_ticket_outcomes_match_the_summary_definitions():
    tickets = [
        {"id": "T1", "subject": "a", "category": "billing", "urgency": "low", "gold_doc_ids": ["a"], "should_escalate": False, "type": "answerable"},
        {"id": "T2", "subject": "b", "category": "other", "urgency": "high", "gold_doc_ids": ["b"], "should_escalate": True, "type": "unanswerable"},
        {"id": "T3", "subject": "c", "category": "returns", "urgency": "low", "gold_doc_ids": [], "should_escalate": True, "type": "hard"},
    ]
    answered = output("T1", retrieved=["a#0"], cited=["a#0"])
    escalated = output("T2", escalated=True, category="billing")
    flagged = output("T3", category="returns", retrieved=["x#0"])
    flagged.flagged_claims = ["made up"]
    rows = {r["id"]: r for r in ticket_outcomes(tickets, [flagged, answered, escalated])}
    assert [r["id"] for r in ticket_outcomes(tickets, [flagged, answered, escalated])] == ["T1", "T2", "T3"]
    assert (rows["T1"]["outcome"], rows["T2"]["outcome"], rows["T3"]["outcome"]) == ("answered", "escalated", "flagged")
    assert rows["T1"]["retrieval_hit"] is True and rows["T1"]["searched"] is True
    assert rows["T2"]["retrieval_hit"] is False and rows["T2"]["searched"] is False
    assert rows["T3"]["retrieval_hit"] is None and rows["T3"]["flags"] == 1
    assert rows["T2"]["gold_category"] == "other" and rows["T2"]["category"] == "billing"
    summary = summarize(tickets, [flagged, answered, escalated])
    attention = sum(r["outcome"] != "answered" and r["should_escalate"] for r in rows.values())
    assert summary["needs_attention"]["tp"] == attention == 2
