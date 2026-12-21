import csv
import json

import pytest

import eval.make_label_sheet as sheet
from app.schemas import RetrievedPassage, RunOutput

TICKETS = [
    {"id": f"T{n}", "subject": f"subject {n}", "body": f"body {n}", "category": "billing", "urgency": "low",
     "gold_doc_ids": ["refunds"], "should_escalate": False, "type": "answerable"}
    for n in (1, 2, 3)
]
PASSAGE = RetrievedPassage(doc_id="refunds", chunk_id="refunds#0", text="Refunds arrive within 5 business days.", score=0.8)


def output(system, ticket_id, reply, cited=("refunds#0",), escalated=False):
    return RunOutput(ticket_id=ticket_id, system=system, model="m", category="billing", urgency="low", escalated=escalated,
                     escalation_reason="reviewer" if escalated else None, reply=reply, cited_chunk_ids=list(cited),
                     passages=[PASSAGE], steps=[])


def write_run(root, system, outputs):
    run = root / f"20260101-000000_{system}_test_m"
    run.mkdir(parents=True)
    (run / "run.json").write_text(json.dumps({"system": system, "split": "test"}))
    (run / "outputs.jsonl").write_text("".join(o.model_dump_json() + "\n" for o in outputs))
    return run


@pytest.fixture
def runs(tmp_path, monkeypatch):
    monkeypatch.setattr(sheet, "load_tickets", lambda split: TICKETS)
    drafts = {t: f"Your refund for {t} arrives within 5 business days. [refunds#0]" for t in ("T1", "T2", "T3")}
    return [
        write_run(tmp_path / "results", "baseline", [output("baseline", t, f"Refund for {t} takes 5 business days.") for t in drafts]),
        write_run(tmp_path / "results", "multi_agent", [output("multi_agent", t, drafts[t], escalated=t == "T2") for t in drafts]),
        write_run(tmp_path / "results", "multi_agent_no_reviewer", [output("multi_agent_no_reviewer", t, drafts[t]) for t in drafts]),
    ]


def build(tmp_path, runs, *extra):
    sheet.main(["--runs", *map(str, runs), "--sample", "2", "--second", "1", "--out", str(tmp_path / "out"), *extra])
    return tmp_path / "out"


def test_escalated_tickets_are_left_out_and_identical_drafts_share_one_item(tmp_path, runs):
    out = build(tmp_path, runs)
    key = json.loads((out / "key.json").read_text())
    assert sorted(v["ticket_id"] for v in key.values()) == ["T1", "T1", "T3", "T3"]
    assert sorted(tuple(v["systems"]) for v in key.values()) == [("baseline",)] * 2 + [("multi_agent", "multi_agent_no_reviewer")] * 2
    with (out / "labels.csv").open() as f:
        assert [row["item"] for row in csv.DictReader(f)] == ["G001", "G002", "G003", "G004"]
    assert json.loads((out / "sample.json").read_text())["eligible_tickets"] == 2


def test_sheet_hides_the_system_and_shows_cited_passages(tmp_path, runs):
    text = (build(tmp_path, runs) / "sheet.md").read_text()
    assert "[refunds#0]" not in text
    assert "multi_agent" not in text and "baseline" not in text
    assert "> Refunds arrive within 5 business days." in text
    assert "> Your refund for T1 arrives within 5 business days." in text


def test_same_seed_gives_the_same_sheet(tmp_path, runs):
    first = (build(tmp_path, runs) / "key.json").read_text()
    second = (build(tmp_path, runs, "--force") / "key.json").read_text()
    assert first == second


def test_existing_labels_are_not_overwritten(tmp_path, runs):
    out = build(tmp_path, runs)
    (out / "labels.csv").write_text("item,label,unsupported_claims,notes\nG001,fully,,\n")
    with pytest.raises(SystemExit, match="already exists"):
        build(tmp_path, runs)
    assert "G001,fully" in (out / "labels.csv").read_text()


def test_citation_outside_the_retrieved_passages_is_marked():
    item = sheet.render_item("G001", TICKETS[0], output("baseline", "T1", "Reply.", cited=("shipping#2",)))
    assert "does not match any passage the system retrieved" in item


def test_citation_wrapped_in_brackets_still_shows_its_passage():
    item = sheet.render_item("G001", TICKETS[0], output("baseline", "T1", "Reply.", cited=("[refunds#0]", "refunds#0")))
    assert item.count("`refunds#0`") == 1
    assert "> Refunds arrive within 5 business days." in item
    assert "does not match" not in item
