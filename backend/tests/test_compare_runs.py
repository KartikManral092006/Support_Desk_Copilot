import json

from app.schemas import RunOutput
from eval import compare_runs


def ticket(tid, should_escalate, kind):
    return {"id": tid, "subject": "s", "body": "b", "category": "shipping", "urgency": "low", "gold_doc_ids": [],
            "should_escalate": should_escalate, "type": kind, "note": ""}


def write_run(folder, system, escalated):
    folder.mkdir()
    (folder / "run.json").write_text(json.dumps({"system": system, "split": "test", "git_commit": "abc",
                                                 "ticket_ids": list(escalated)}))
    lines = []
    for tid, esc in escalated.items():
        lines.append(RunOutput(ticket_id=tid, system=system, model="m", category="shipping", urgency="low", escalated=esc,
                               escalation_reason="triage" if esc else None, reply="" if esc else "Here you go.",
                               cited_chunk_ids=[], passages=[], steps=[]).model_dump_json())
    (folder / "outputs.jsonl").write_text("\n".join(lines) + "\n")


def test_compare_counts_paired_differences(tmp_path, monkeypatch):
    tickets = [ticket("T1", True, "unanswerable"), ticket("T2", True, "unanswerable"), ticket("T3", False, "answerable")]
    monkeypatch.setattr(compare_runs, "load_tickets", lambda split: tickets)
    write_run(tmp_path / "a", "multi_agent", {"T1": True, "T2": False, "T3": False})
    write_run(tmp_path / "b", "multi_agent_orders", {"T1": True, "T2": True, "T3": True})
    report = compare_runs.compare(tmp_path / "a", tmp_path / "b")
    assert "| Should-escalate tickets escalated | 1/2 = 0.50" in report
    assert "| 2/2 = 1.00" in report and "| 0 | 1 | 1.000 |" in report
    assert "| Answerable tickets escalated | 0/1 = 0.00" in report
    assert "| escalation decision | 2 of 3 | T2, T3 |" in report
    assert "| category | 0 of 3 | none |" in report


def test_compare_refuses_different_splits(tmp_path, monkeypatch):
    monkeypatch.setattr(compare_runs, "load_tickets", lambda split: [])
    write_run(tmp_path / "a", "multi_agent", {})
    write_run(tmp_path / "b", "multi_agent", {})
    meta = json.loads((tmp_path / "b" / "run.json").read_text())
    meta["split"] = "dev"
    (tmp_path / "b" / "run.json").write_text(json.dumps(meta))
    try:
        compare_runs.compare(tmp_path / "a", tmp_path / "b")
    except SystemExit as exc:
        assert "different splits" in str(exc)
    else:
        raise AssertionError("expected SystemExit")
