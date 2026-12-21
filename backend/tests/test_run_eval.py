import json

import pytest

from app.schemas import RunOutput, StepRecord
from eval.run_eval import evaluate, format_summary, main, read_outputs

TICKETS = [
    {"id": "T1", "subject": "", "body": "", "category": "billing", "urgency": "low", "gold_doc_ids": [], "should_escalate": False, "type": "answerable"},
    {"id": "T2", "subject": "", "body": "", "category": "other", "urgency": "low", "gold_doc_ids": [], "should_escalate": True, "type": "unanswerable"},
]


def fake_system(ticket):
    fake_system.calls.append(ticket["id"])
    step = StepRecord(agent="baseline", model="m", input_messages=[], output=None, valid_first_try=True, valid=True,
                      attempts=[], latency_ms=10, prompt_tokens=1, completion_tokens=1, cost_usd=0.0)
    escalate = ticket["id"] == "T2"
    return RunOutput(ticket_id=ticket["id"], system="baseline", model="m", category=ticket["category"], urgency="low",
                     escalated=escalate, escalation_reason="model" if escalate else None, reply="", cited_chunk_ids=[],
                     passages=[], steps=[step])


@pytest.fixture(autouse=True)
def reset_calls():
    fake_system.calls = []


def test_evaluate_writes_outputs_metadata_and_summary(tmp_path):
    summary = evaluate(fake_system, TICKETS, tmp_path / "run", {"system": "baseline"}, log=lambda _: None)
    assert summary["escalation"]["tp"] == 1 and summary["escalation"]["tn"] == 1
    assert [o.ticket_id for o in read_outputs(tmp_path / "run/outputs.jsonl")] == ["T1", "T2"]
    assert json.loads((tmp_path / "run/run.json").read_text()) == {"system": "baseline"}
    assert json.loads((tmp_path / "run/summary.json").read_text()) == summary
    assert "escalation P / R" in format_summary(summary)


def test_resume_skips_finished_tickets(tmp_path):
    evaluate(fake_system, TICKETS[:1], tmp_path, {}, log=lambda _: None)
    fake_system.calls = []
    summary = evaluate(fake_system, TICKETS, tmp_path, {}, log=lambda _: None)
    assert fake_system.calls == ["T2"]
    assert summary["n_tickets"] == 2


def test_crash_keeps_finished_outputs(tmp_path):
    def crashes_on_t2(ticket):
        if ticket["id"] == "T2":
            raise ConnectionError("ollama down")
        return fake_system(ticket)

    with pytest.raises(ConnectionError):
        evaluate(crashes_on_t2, TICKETS, tmp_path, {}, log=lambda _: None)
    assert [o.ticket_id for o in read_outputs(tmp_path / "outputs.jsonl")] == ["T1"]


def test_test_split_needs_confirmation():
    with pytest.raises(SystemExit, match="--confirm-test"):
        main(["--system", "baseline", "--split", "test"])


def test_unknown_system_is_rejected():
    with pytest.raises(SystemExit, match="available: baseline, multi_agent"):
        main(["--system", "nope"])


def test_plain_ollama_route_is_refused():
    with pytest.raises(SystemExit, match="use ollama_chat/qwen2.5:3b"):
        main(["--system", "baseline", "--model", "ollama/qwen2.5:3b"])


def test_resume_of_a_finished_run_only_rescores(tmp_path, monkeypatch, capsys):
    import eval.run_eval as run_eval
    meta = {"system": "baseline", "split": "dev", "model": "ollama_chat/m", "ticket_ids": ["T1", "T2"]}
    evaluate(fake_system, TICKETS, tmp_path / "run", meta, log=lambda _: None)
    (tmp_path / "run/summary.json").unlink()
    fake_system.calls = []
    monkeypatch.setattr(run_eval, "available_systems", lambda: {"baseline": fake_system})
    monkeypatch.setattr(run_eval, "load_tickets", lambda split: TICKETS)
    monkeypatch.chdir(tmp_path)
    main(["--system", "baseline", "--resume", "run"])
    assert fake_system.calls == []
    assert json.loads((tmp_path / "run/summary.json").read_text())["n_tickets"] == 2
    assert f"saved to {tmp_path / 'run'}" in capsys.readouterr().out
