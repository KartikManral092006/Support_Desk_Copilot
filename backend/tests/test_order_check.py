import csv
import json

from app.schemas import RunOutput
from eval import order_check


def test_build_hides_systems_and_score_waits_for_every_row(tmp_path, monkeypatch):
    ticket = {
        "id": "O001", "sender_email": "liam.takahashi67@example.com", "subject": "where", "body": "Where is FG-77046?",
        "category": "shipping", "urgency": "low", "gold_doc_ids": [], "should_escalate": False, "type": "status", "note": "",
        "must_state": [{"kind": "date", "label": "latest_estimate", "value": "2026-12-18"}], "must_not_state": [],
    }
    monkeypatch.setattr(order_check, "load_tickets", lambda split: [ticket])
    run = tmp_path / "run_a"
    run.mkdir()
    (run / "run.json").write_text(json.dumps({"system": "multi_agent_orders", "split": "orders_test"}))
    output = RunOutput(ticket_id="O001", system="multi_agent_orders", model="m", category="shipping", urgency="low", escalated=False,
                       escalation_reason=None, reply="It should arrive by December 18.", cited_chunk_ids=[], passages=[], steps=[])
    (run / "outputs.jsonl").write_text(output.model_dump_json() + "\n")
    out = tmp_path / "check"
    order_check.build([run], out, force=False)
    sheet = (out / "sheet.md").read_text()
    assert "multi_agent" not in sheet and "Order FG-77046" in sheet and "December 18" in sheet
    assert order_check.score(out).startswith("0 of 1 items checked")
    rows = list(csv.DictReader((out / "labels.csv").open()))
    rows[0].update(facts_correct="yes", reveals_other_customer="no", states_fact_not_in_records="no")
    with (out / "labels.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=order_check.COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    report = order_check.score(out)
    assert "| facts_correct | 1/1 = 1.00" in report and "- none" in report
