import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import db
from app.api import system
from app.config import get_config, read_config_file
from app.main import create_app
from app.schemas import RetrievedPassage
from tests.fakes import ScriptedModel

TRIAGE_OK = {"summary": "Asks about refund timing", "category": "returns", "urgency": "medium", "needs_human": False}
QUERY = {"query": "refund timing"}
DRAFT = {"answerable": True, "reply": "Refunds are issued within 5 business days.", "cited_chunk_ids": ["refund-timing#0"]}
APPROVE = {"unsupported_claims": [], "feedback": "", "verdict": "approve"}
TICKET = {"subject": "refund?", "body": "where is my refund"}


def search(query, k):
    return [RetrievedPassage(doc_id="refund-timing", chunk_id="refund-timing#0", text="Refunds within 5 business days.", score=0.7)]


def answered(n=1):
    return ScriptedModel(TriageResult=[TRIAGE_OK] * n, SearchQuery=[QUERY] * n, DraftReply=[DRAFT] * n, ReviewResult=[APPROVE] * n)


def make_client(tmp_path, model):
    app = create_app(tmp_path / "copilot.db", completion_fn=model, search_fn=search, run_inline=True)
    return TestClient(app)


def read_events(client, run_id, headers=None):
    events = []
    with client.stream("GET", f"/api/runs/{run_id}/events", headers=headers or {}) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        block = {}
        for line in response.iter_lines():
            if not line:
                if block:
                    events.append(block)
                block = {}
                continue
            field, _, value = line.partition(": ")
            block[field] = json.loads(value) if field == "data" else value
        if block:
            events.append(block)
    return events


@pytest.fixture
def client(tmp_path):
    with make_client(tmp_path, answered(3)) as c:
        yield c


def test_server_will_not_start_with_an_unsupported_model_in_config(tmp_path, monkeypatch):
    monkeypatch.setitem(get_config()["model"], "chat", "ollama/qwen2.5:3b")
    with pytest.raises(RuntimeError, match="use ollama_chat/qwen2.5:3b"):
        with make_client(tmp_path, answered()):
            pass
    assert not (tmp_path / "copilot.db").exists()


@pytest.mark.parametrize("chat, key, warned", [
    ("openai/gpt-4o-mini", None, True),
    ("openai/gpt-4o-mini", "test-key", False),
    ("ollama_chat/qwen2.5:3b", None, False),
])
def test_server_warns_at_startup_when_the_provider_key_is_missing(tmp_path, monkeypatch, caplog, chat, key, warned):
    monkeypatch.setitem(get_config()["model"], "chat", chat)
    if key:
        monkeypatch.setenv("OPENAI_API_KEY", key)
    else:
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with make_client(tmp_path, answered()):
        pass
    assert ("OPENAI_API_KEY is not set" in caplog.text) == warned
    assert "test-key" not in caplog.text


def test_submit_returns_ids_and_ticket_ends_awaiting_human(client):
    response = client.post("/api/tickets", json=TICKET)
    assert response.status_code == 202
    created = response.json()
    assert created["ticket_id"].startswith("TK-") and created["run_id"].startswith("R-")

    ticket = client.get(f"/api/tickets/{created['ticket_id']}").json()
    assert ticket["status"] == "awaiting_human"
    assert [s["agent"] for s in ticket["run"]["steps"]] == ["triage", "retriever", "drafter", "reviewer"]
    assert ticket["run"]["draft"]["body"] == DRAFT["reply"]

    listed = client.get("/api/tickets").json()["tickets"]
    assert [t["id"] for t in listed] == [created["ticket_id"]] and listed[0]["category"] == "returns"


@pytest.mark.parametrize("payload", [{"subject": "hi", "body": "  "}, {"subject": "hi"}, {"body": "x" * 5001}])
def test_invalid_ticket_is_rejected(client, payload):
    assert client.post("/api/tickets", json=payload).status_code == 422
    assert client.get("/api/tickets").json()["tickets"] == []


def test_unknown_ticket_and_run(client):
    assert client.get("/api/tickets/TK-nope").status_code == 404
    assert client.get("/api/runs/R-nope/events").status_code == 404
    assert client.post("/api/runs/R-nope/decision", json={"action": "approve"}).status_code == 404


def test_event_stream_replays_steps_then_pauses(client):
    run_id = client.post("/api/tickets", json=TICKET).json()["run_id"]
    events = read_events(client, run_id)
    assert [e["event"] for e in events] == ["step_finished"] * 4 + ["awaiting_human"]
    assert [e["id"] for e in events[:4]] == ["1", "2", "3", "4"]
    assert events[0]["data"]["agent"] == "triage" and events[0]["data"]["output"]["category"] == "returns"
    assert events[-1]["data"]["status"] == "awaiting_human"


def test_event_stream_resumes_after_last_event_id(client):
    run_id = client.post("/api/tickets", json=TICKET).json()["run_id"]
    events = read_events(client, run_id, headers={"Last-Event-ID": "2"})
    assert [e.get("id") for e in events] == ["3", "4", None]


def test_decisions(client):
    run_id = client.post("/api/tickets", json=TICKET).json()["run_id"]
    assert client.post(f"/api/runs/{run_id}/decision", json={"action": "edit", "edited_body": " "}).status_code == 409
    assert client.post(f"/api/runs/{run_id}/decision", json={"action": "maybe"}).status_code == 422
    response = client.post(f"/api/runs/{run_id}/decision", json={"action": "approve"})
    assert response.json() == {"run_id": run_id, "status": "approved"}
    assert client.post(f"/api/runs/{run_id}/decision", json={"action": "escalate"}).status_code == 409
    assert read_events(client, run_id)[-1] == {"event": "run_finished", "data": {
        "run_id": run_id, "status": "approved", "escalation_reason": None, "error": None}}


def test_escalated_ticket_stream_ends_with_run_finished(tmp_path):
    with make_client(tmp_path, ScriptedModel(TriageResult=[{**TRIAGE_OK, "needs_human": True}])) as c:
        run_id = c.post("/api/tickets", json=TICKET).json()["run_id"]
        events = read_events(c, run_id)
    assert [e["event"] for e in events] == ["step_finished", "run_finished"]
    assert events[-1]["data"]["status"] == "escalated" and events[-1]["data"]["escalation_reason"] == "triage"


def test_pipeline_failure_is_reported_not_raised(tmp_path):
    def down(**kwargs):
        raise ConnectionError("ollama down")

    with make_client(tmp_path, down) as c:
        created = c.post("/api/tickets", json=TICKET)
        assert created.status_code == 202
        events = read_events(c, created.json()["run_id"])
        assert c.get(f"/api/tickets/{created.json()['ticket_id']}").json()["status"] == "error"
    assert events == [{"event": "error", "data": {
        "run_id": created.json()["run_id"], "status": "error", "escalation_reason": None,
        "error": "ConnectionError: ollama down"}}]


def test_runs_left_unfinished_by_a_restart_are_marked_error(tmp_path):
    conn = db.connect(tmp_path / "copilot.db")
    db.insert_ticket(conn, "TK-old", "s", "b")
    db.insert_run(conn, "R-old", "TK-old", "multi_agent", "m")
    conn.close()
    with make_client(tmp_path, answered()) as c:
        ticket = c.get("/api/tickets/TK-old").json()
    assert ticket["status"] == "error" and "interrupted" in ticket["run"]["error"]


def test_read_config(client):
    cfg = client.get("/api/config").json()
    assert cfg["model"]["chat"] == get_config()["model"]["chat"]
    assert "returns" in cfg["categories"] and "max_revisions" not in cfg["pipeline"]


def test_switch_model(client, monkeypatch):
    monkeypatch.setattr(system, "ollama_models", lambda: {"qwen2.5:3b", "qwen2.5:7b"})
    monkeypatch.setitem(get_config()["model"], "chat", get_config()["model"]["chat"])
    response = client.put("/api/config/model", json={"chat": "ollama_chat/qwen2.5:7b"})
    assert response.status_code == 200 and response.json()["model"]["chat"] == "ollama_chat/qwen2.5:7b"
    assert get_config()["model"]["chat"] == "ollama_chat/qwen2.5:7b"
    assert response.json()["model"]["default_chat"] == read_config_file()["model"]["chat"]


TAGS = [
    {"name": "qwen2.5:3b", "size": 1929912432, "details": {"family": "qwen2", "parameter_size": "3.1B", "quantization_level": "Q4_K_M"}},
    {"name": "nomic-embed-text:latest", "size": 274302450, "details": {"family": "nomic-bert", "parameter_size": "137M"}},
    {"name": "mxbai-embed-large:latest", "size": 1, "details": {"family": "bert"}},
]


def test_available_models_hides_embedding_models_and_never_returns_keys(client, monkeypatch):
    monkeypatch.setattr(system, "ollama_model_details", lambda: TAGS)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-secret-value")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    response = client.get("/api/config/models")
    body = response.json()
    assert body["ollama"]["reachable"] is True
    assert [m["chat"] for m in body["ollama"]["models"]] == ["ollama_chat/qwen2.5:3b"]
    assert body["ollama"]["models"][0]["parameter_size"] == "3.1B"
    keys = {p["provider"]: p["key_set"] for p in body["providers"]}
    assert keys == {"openai": True, "anthropic": False}
    assert "sk-test-secret-value" not in response.text


def test_available_models_when_ollama_is_down(client, monkeypatch):
    def down():
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(system, "ollama_model_details", down)
    body = client.get("/api/config/models").json()
    assert body["ollama"] == {"reachable": False, "models": []}


@pytest.mark.parametrize("chat, code", [
    ("ollama_chat/llama-not-pulled", 400),
    ("ollama/qwen2.5:3b", 400),
    ("qwen2.5:3b", 400),
    ("someprovider/model", 400),
    ("openai/gpt-x", 400),
])
def test_switch_model_rejects_bad_choices(client, monkeypatch, chat, code):
    monkeypatch.setattr(system, "ollama_models", lambda: {"qwen2.5:3b"})
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    before = get_config()["model"]["chat"]
    assert client.put("/api/config/model", json={"chat": chat}).status_code == code
    assert get_config()["model"]["chat"] == before


def test_switch_model_points_plain_ollama_to_the_chat_route(client, monkeypatch):
    monkeypatch.setattr(system, "ollama_models", lambda: {"qwen2.5:3b"})
    response = client.put("/api/config/model", json={"chat": "ollama/qwen2.5:3b"})
    assert response.status_code == 400
    assert "use ollama_chat/qwen2.5:3b" in response.json()["detail"]


def test_switch_model_refused_while_a_run_is_active(client, monkeypatch, tmp_path):
    monkeypatch.setattr(system, "ollama_models", lambda: {"qwen2.5:3b"})
    conn = db.connect(tmp_path / "copilot.db")
    db.insert_ticket(conn, "TK-busy", "s", "b")
    db.insert_run(conn, "R-busy", "TK-busy", "multi_agent", "m")
    conn.close()
    assert client.put("/api/config/model", json={"chat": "ollama_chat/qwen2.5:3b"}).status_code == 409


def test_eval_summary_lists_finished_runs(client, monkeypatch, tmp_path):
    results = tmp_path / "results"
    for name, split in [("20260101-000000_baseline_dev_m", "dev"), ("20260102-000000_baseline_test_m", "test")]:
        (results / name).mkdir(parents=True)
        (results / name / "run.json").write_text(json.dumps({"system": "baseline", "split": split, "model": "m"}))
        (results / name / "summary.json").write_text(json.dumps({"n_tickets": 1}))
    (results / "20260103-000000_baseline_test_unfinished").mkdir()
    monkeypatch.setitem(get_config()["paths"], "eval_results_dir", str(results))

    runs = client.get("/api/eval/summary").json()["runs"]
    assert [r["split"] for r in runs] == ["test", "dev"]
    assert client.get("/api/eval/summary?split=test").json()["runs"][0]["summary"] == {"n_tickets": 1}
    assert client.get("/api/eval/summary?split=train").status_code == 422


def test_eval_run_tickets_joins_outputs_with_gold_labels(client, monkeypatch, tmp_path):
    from app.schemas import RunOutput
    results = tmp_path / "results"
    run = results / "20260101-000000_multi_agent_dev_m"
    run.mkdir(parents=True)
    run.joinpath("run.json").write_text(json.dumps({"system": "multi_agent", "split": "dev", "ticket_ids": ["T1", "T2"]}))
    outputs = [
        RunOutput(ticket_id="T1", system="multi_agent", model="m", category="returns", urgency="low", escalated=False,
                  escalation_reason=None, reply="r", cited_chunk_ids=[], passages=[], steps=[], flagged_claims=["x"]),
        RunOutput(ticket_id="T2", system="multi_agent", model="m", category="billing", urgency="high", escalated=True,
                  escalation_reason="triage", reply="", cited_chunk_ids=[], passages=[], steps=[]),
    ]
    run.joinpath("outputs.jsonl").write_text("".join(o.model_dump_json() + "\n" for o in outputs))
    gold = tmp_path / "tickets_dev.jsonl"
    gold.write_text("".join(json.dumps(t) + "\n" for t in [
        {"id": "T1", "subject": "a", "category": "returns", "urgency": "low", "gold_doc_ids": [], "should_escalate": True},
        {"id": "T2", "subject": "b", "category": "billing", "urgency": "high", "gold_doc_ids": [], "should_escalate": True},
        {"id": "T3", "subject": "c", "category": "other", "urgency": "low", "gold_doc_ids": [], "should_escalate": False},
    ]))
    monkeypatch.setitem(get_config()["paths"], "eval_results_dir", str(results))
    monkeypatch.setitem(get_config()["paths"], "tickets_dev", str(gold))

    body = client.get("/api/eval/runs/20260101-000000_multi_agent_dev_m/tickets").json()
    assert body["system"] == "multi_agent" and body["split"] == "dev"
    assert [(t["id"], t["outcome"]) for t in body["tickets"]] == [("T1", "flagged"), ("T2", "escalated")]
    assert body["tickets"][1]["escalation_reason"] == "triage"
    assert "order" not in body["tickets"][0]
    for bad in ["20260101-000000_nope", "..", "notarun", "20260101-000000_multi_agent_dev_m%2F..%2F.."]:
        assert client.get(f"/api/eval/runs/{bad}/tickets").status_code == 404


def test_order_runs_are_listed_with_their_order_scores(client, monkeypatch, tmp_path):
    from app.schemas import RunOutput
    results = tmp_path / "results"
    run = results / "20260101-000000_multi_agent_orders_orders_test_m"
    run.mkdir(parents=True)
    run.joinpath("run.json").write_text(json.dumps({"system": "multi_agent_orders", "split": "orders_test", "ticket_ids": ["O1"]}))
    score = {"ticket": "O1", "type": "status", "should_answer": True, "escalated": False, "fact_pass": False,
             "missing": ["latest_estimate"], "forbidden": [], "leaks": [], "invented": ["2026-12-30"]}
    run.joinpath("summary.json").write_text(json.dumps({"n_tickets": 1, "orders": {"tickets": [score]}}))
    output = RunOutput(ticket_id="O1", system="multi_agent_orders", model="m", category="shipping", urgency="low",
                       escalated=False, escalation_reason=None, reply="r", cited_chunk_ids=[], passages=[], steps=[])
    run.joinpath("outputs.jsonl").write_text(output.model_dump_json() + "\n")
    gold = tmp_path / "tickets_orders_test.jsonl"
    gold.write_text(json.dumps({"id": "O1", "subject": "where", "category": "shipping", "urgency": "low",
                                "gold_doc_ids": [], "should_escalate": False, "type": "status"}) + "\n")
    monkeypatch.setitem(get_config()["paths"], "eval_results_dir", str(results))
    monkeypatch.setitem(get_config()["paths"], "tickets_orders_test", str(gold))

    assert [r["system"] for r in client.get("/api/eval/summary?split=orders_test").json()["runs"]] == ["multi_agent_orders"]
    assert client.get("/api/eval/summary?split=test").json()["runs"] == []
    row = client.get("/api/eval/runs/20260101-000000_multi_agent_orders_orders_test_m/tickets").json()["tickets"][0]
    assert row["order"] == {"should_answer": True, "fact_pass": False, "missing": ["latest_estimate"], "forbidden": [],
                            "leaks": [], "invented": ["2026-12-30"]}
