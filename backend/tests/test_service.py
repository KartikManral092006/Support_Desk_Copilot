import pytest

from app import db
from app.schemas import RetrievedPassage
from app.service import InvalidDecision, InvalidTicket, NotFound, record_decision, submit_ticket
from tests.fakes import ScriptedModel

TRIAGE_OK = {"summary": "Asks about refund timing", "category": "returns", "urgency": "medium", "needs_human": False}
QUERY = {"query": "refund timing"}
DRAFT = {"answerable": True, "reply": "Refunds are issued within 5 business days.", "cited_chunk_ids": ["refund-timing#0"]}
APPROVE = {"unsupported_claims": [], "feedback": "", "verdict": "approve"}


def search(query, k):
    return [RetrievedPassage(doc_id="refund-timing", chunk_id="refund-timing#0", text="Refunds within 5 business days.", score=0.7)]


def answered_model():
    return ScriptedModel(TriageResult=[TRIAGE_OK], SearchQuery=[QUERY], DraftReply=[DRAFT], ReviewResult=[APPROVE])


@pytest.fixture
def conn():
    connection = db.connect(":memory:")
    yield connection
    connection.close()


def submit(conn, model=None, events=None, subject="refund?", body="where is my refund"):
    return submit_ticket(
        conn, subject, body,
        on_event=events.append if events is not None else None,
        reviewer_enabled=True, completion_fn=model or answered_model(), search_fn=search,
    )


def test_answered_ticket_pauses_for_human_with_every_step_logged(conn):
    events = []
    result = submit(conn, events=events)
    assert result["status"] == "awaiting_human"

    ticket = db.get_ticket(conn, result["ticket_id"])
    assert ticket["status"] == "awaiting_human"
    run = ticket["run"]
    assert run["id"] == result["run_id"] and run["final_status"] == "awaiting_human"
    assert [s["agent"] for s in run["steps"]] == ["triage", "retriever", "drafter", "reviewer"]
    assert [s["seq"] for s in run["steps"]] == [1, 2, 3, 4]
    first = run["steps"][0]
    assert first["valid"] and first["valid_first_try"] and first["output"]["category"] == "returns"
    assert first["input"][0]["role"] == "system" and first["prompt_tokens"] == 10
    assert run["draft"]["body"] == DRAFT["reply"] and run["draft"]["cited_chunk_ids"] == ["refund-timing#0"]
    assert run["draft"]["passages"][0]["chunk_id"] == "refund-timing#0"
    assert run["category"] == "returns" and run["review_verdict"] == "approve" and run["decision"] is None

    assert [e["type"] for e in events] == ["step_finished"] * 4 + ["awaiting_human"]
    assert [e["agent"] for e in events[:4]] == ["triage", "retriever", "drafter", "reviewer"]


def test_steps_are_saved_as_they_happen(conn):
    seen = []

    def on_event(event):
        if event["type"] == "step_finished":
            seen.append(conn.execute("SELECT COUNT(*) FROM steps WHERE run_id = ?", (event["run_id"],)).fetchone()[0])

    submit_ticket(conn, "refund?", "where is my refund", on_event=on_event, reviewer_enabled=True,
                  completion_fn=answered_model(), search_fn=search)
    assert seen == [1, 2, 3, 4]


def test_escalated_ticket_has_no_draft(conn):
    model = ScriptedModel(TriageResult=[{**TRIAGE_OK, "needs_human": True}])
    events = []
    result = submit(conn, model=model, events=events)
    assert result["status"] == "escalated"
    run = db.get_run(conn, result["run_id"])
    assert run["draft"] is None and run["escalation_reason"] == "triage" and len(run["steps"]) == 1
    assert events[-1] == {"type": "run_finished", "run_id": result["run_id"], "status": "escalated", "escalation_reason": "triage"}


def test_escalated_run_keeps_the_passages_it_found(conn):
    model = ScriptedModel(TriageResult=[TRIAGE_OK], SearchQuery=[QUERY], DraftReply=[{**DRAFT, "answerable": False}])
    result = submit(conn, model=model)
    run = db.get_run(conn, result["run_id"])
    assert run["escalation_reason"] == "drafter" and run["draft"] is None
    assert [p["chunk_id"] for p in run["passages"]] == ["refund-timing#0"]
    assert run["steps"][-1]["output"]["answerable"] is False


def test_pipeline_crash_marks_run_as_error_and_keeps_earlier_steps(conn):
    calls = []

    def flaky(**kwargs):
        calls.append(1)
        if len(calls) == 2:
            raise ConnectionError("ollama down")
        return answered_model()(**kwargs)

    events = []
    with pytest.raises(ConnectionError):
        submit(conn, model=flaky, events=events)
    run_id = events[0]["run_id"]
    run = db.get_run(conn, run_id)
    assert run["final_status"] == "error" and "ollama down" in run["error"]
    assert [s["agent"] for s in run["steps"]] == ["triage"]
    assert db.get_ticket(conn, run["ticket_id"])["status"] == "error"
    assert events[-1]["type"] == "error"


@pytest.mark.parametrize("subject, body", [("hi", ""), ("hi", "   "), ("hi", "x" * 5001), ("s" * 201, "body")])
def test_invalid_tickets_are_rejected_before_anything_is_saved(conn, subject, body):
    with pytest.raises(InvalidTicket):
        submit(conn, subject=subject, body=body)
    assert conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 0


@pytest.mark.parametrize("action, status", [("approve", "approved"), ("escalate", "escalated")])
def test_decision_on_draft(conn, action, status):
    result = submit(conn)
    assert record_decision(conn, result["run_id"], action) == status
    ticket = db.get_ticket(conn, result["ticket_id"])
    assert ticket["status"] == status and ticket["run"]["final_status"] == status
    assert ticket["run"]["decision"]["action"] == action and ticket["run"]["decision"]["edited_body"] is None


def test_edit_stores_the_new_text(conn):
    result = submit(conn)
    assert record_decision(conn, result["run_id"], "edit", "  Refunds take up to 5 business days.  ") == "edited"
    decision = db.get_run(conn, result["run_id"])["decision"]
    assert decision["edited_body"] == "Refunds take up to 5 business days."


def test_edit_needs_text(conn):
    result = submit(conn)
    with pytest.raises(InvalidDecision):
        record_decision(conn, result["run_id"], "edit", "   ")


def test_only_one_decision_per_run(conn):
    result = submit(conn)
    record_decision(conn, result["run_id"], "approve")
    with pytest.raises(InvalidDecision):
        record_decision(conn, result["run_id"], "escalate")


def test_escalated_run_can_only_get_a_human_written_reply(conn):
    result = submit(conn, model=ScriptedModel(TriageResult=[{**TRIAGE_OK, "needs_human": True}]))
    with pytest.raises(InvalidDecision):
        record_decision(conn, result["run_id"], "approve")
    assert record_decision(conn, result["run_id"], "edit", "Sorry about this, I have passed it to our fraud team.") == "edited"


def test_unknown_run(conn):
    with pytest.raises(NotFound):
        record_decision(conn, "R-missing", "approve")


def test_list_tickets_shows_latest_status_and_labels(conn):
    first = submit(conn)
    second = submit(conn, model=ScriptedModel(TriageResult=[{**TRIAGE_OK, "needs_human": True}]))
    record_decision(conn, first["run_id"], "approve")
    rows = {r["id"]: r for r in db.list_tickets(conn)}
    assert rows[first["ticket_id"]]["status"] == "approved" and rows[first["ticket_id"]]["category"] == "returns"
    assert rows[second["ticket_id"]]["status"] == "escalated" and rows[second["ticket_id"]]["escalation_reason"] == "triage"
    assert rows[first["ticket_id"]]["preview"] == "where is my refund"


def test_database_survives_reconnect(tmp_path):
    path = tmp_path / "copilot.db"
    conn = db.connect(path)
    result = submit(conn)
    conn.close()
    reopened = db.connect(path)
    assert db.get_ticket(reopened, result["ticket_id"])["status"] == "awaiting_human"
    assert record_decision(reopened, result["run_id"], "approve") == "approved"
    reopened.close()


def test_old_database_gets_the_passages_column(tmp_path):
    import sqlite3
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.executescript(db.SCHEMA.replace("    passages_json TEXT,\n    started_at", "    started_at"))
    old.close()
    conn = db.connect(path)
    assert "passages_json" in {r["name"] for r in conn.execute("PRAGMA table_info(runs)")}
    result = submit(conn)
    assert db.get_run(conn, result["run_id"])["passages"][0]["chunk_id"] == "refund-timing#0"
    conn.execute("UPDATE runs SET passages_json = NULL WHERE id = ?", (result["run_id"],))
    assert db.get_run(conn, result["run_id"])["passages"][0]["chunk_id"] == "refund-timing#0"
    conn.close()
