import re
import sqlite3
import uuid
from typing import Any, Callable, Literal

from app import db
from app.agents.retriever import SearchFn
from app.config import get_config
from app.graph import iter_multi_agent, system_name
from app.llm import CompletionFn
from app.orders import default_lookup, orders_enabled
from app.orders.store import OrderLookup
from app.schemas import RunOutput

MAX_SUBJECT_CHARS = 200
MAX_BODY_CHARS = 5000
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
EventFn = Callable[[dict[str, Any]], None]
Action = Literal["approve", "edit", "escalate"]
ALLOWED_ACTIONS = {"awaiting_human": {"approve", "edit", "escalate"}, "escalated": {"edit"}}
STATUS_AFTER = {"approve": "approved", "edit": "edited", "escalate": "escalated"}


class InvalidTicket(ValueError):
    pass


class NotFound(LookupError):
    pass


class InvalidDecision(ValueError):
    pass


def validate_ticket(subject: str, body: str) -> tuple[str, str]:
    subject, body = subject.strip(), body.strip()
    if not body:
        raise InvalidTicket("ticket body is empty")
    if len(body) > MAX_BODY_CHARS:
        raise InvalidTicket(f"ticket body is longer than {MAX_BODY_CHARS} characters")
    if len(subject) > MAX_SUBJECT_CHARS:
        raise InvalidTicket(f"ticket subject is longer than {MAX_SUBJECT_CHARS} characters")
    return subject, body


def validate_email(sender_email: str | None) -> str | None:
    if sender_email is None or not sender_email.strip():
        return None
    sender_email = sender_email.strip()
    if len(sender_email) > 254 or not EMAIL.match(sender_email):
        raise InvalidTicket("sender email is not a valid email address")
    return sender_email


def create_ticket_run(
    conn: sqlite3.Connection,
    subject: str,
    body: str,
    *,
    sender_email: str | None = None,
    reviewer_enabled: bool | None = None,
    orders: bool | None = None,
) -> dict[str, str]:
    subject, body = validate_ticket(subject, body)
    sender_email = validate_email(sender_email)
    if reviewer_enabled is None:
        reviewer_enabled = get_config()["pipeline"]["reviewer_enabled"]
    if orders is None:
        orders = orders_enabled() and reviewer_enabled
    ticket_id, run_id = f"TK-{uuid.uuid4().hex[:8]}", f"R-{uuid.uuid4().hex[:8]}"
    system = system_name(reviewer_enabled, orders)
    db.insert_ticket(conn, ticket_id, subject, body, sender_email)
    db.insert_run(conn, run_id, ticket_id, system, get_config()["model"]["chat"])
    return {"ticket_id": ticket_id, "run_id": run_id, "status": "queued"}


def execute_run(
    conn: sqlite3.Connection,
    run_id: str,
    *,
    on_event: EventFn | None = None,
    completion_fn: CompletionFn | None = None,
    search_fn: SearchFn | None = None,
    order_lookup: OrderLookup | None = None,
) -> str:
    emit = on_event or (lambda event: None)
    run = db.run_state(conn, run_id)
    if run is None:
        raise NotFound(f"run {run_id} not found")
    ticket_id = run["ticket_id"]
    ticket = db.ticket_text(conn, ticket_id)
    db.mark_running(conn, run_id, ticket_id)
    seq = 0
    try:
        for item in iter_multi_agent(
            ticket,
            reviewer_enabled=run["system"] in ("multi_agent", "multi_agent_orders"),
            completion_fn=completion_fn,
            search_fn=search_fn,
            order_lookup=(order_lookup or default_lookup()) if run["system"] == "multi_agent_orders" else None,
        ):
            if isinstance(item, RunOutput):
                status = db.finish_run(conn, run_id, ticket_id, item)
                emit({
                    "type": "awaiting_human" if status == "awaiting_human" else "run_finished",
                    "run_id": run_id,
                    "status": status,
                    "escalation_reason": item.escalation_reason,
                })
                return status
            seq += 1
            db.insert_step(conn, run_id, seq, item)
            emit({
                "type": "step_finished",
                "run_id": run_id,
                "agent": item.agent,
                "output": item.output,
                "valid": item.valid,
                "latency_ms": item.latency_ms,
            })
    except Exception as exc:
        db.fail_run(conn, run_id, ticket_id, f"{type(exc).__name__}: {exc}")
        emit({"type": "error", "run_id": run_id, "message": str(exc)})
        raise
    raise RuntimeError("pipeline ended without an output")


def submit_ticket(
    conn: sqlite3.Connection,
    subject: str,
    body: str,
    *,
    on_event: EventFn | None = None,
    sender_email: str | None = None,
    reviewer_enabled: bool | None = None,
    orders: bool | None = None,
    completion_fn: CompletionFn | None = None,
    search_fn: SearchFn | None = None,
    order_lookup: OrderLookup | None = None,
) -> dict[str, str]:
    created = create_ticket_run(
        conn, subject, body, sender_email=sender_email, reviewer_enabled=reviewer_enabled, orders=orders
    )
    status = execute_run(
        conn, created["run_id"], on_event=on_event, completion_fn=completion_fn, search_fn=search_fn, order_lookup=order_lookup
    )
    return {**created, "status": status}


def record_decision(conn: sqlite3.Connection, run_id: str, action: Action, edited_body: str | None = None) -> str:
    run = conn.execute("SELECT ticket_id, final_status FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise NotFound(f"run {run_id} not found")
    if conn.execute("SELECT 1 FROM decisions WHERE run_id = ?", (run_id,)).fetchone():
        raise InvalidDecision(f"run {run_id} already has a decision")
    allowed = ALLOWED_ACTIONS.get(run["final_status"], set())
    if action not in allowed:
        raise InvalidDecision(f"cannot {action} a run whose status is {run['final_status']}")
    if action == "edit":
        edited_body = (edited_body or "").strip()
        if not edited_body:
            raise InvalidDecision("an edit needs the reply text")
    else:
        edited_body = None
    status = STATUS_AFTER[action]
    try:
        db.insert_decision(conn, run_id, run["ticket_id"], action, edited_body, status)
    except sqlite3.IntegrityError as exc:
        raise InvalidDecision(f"run {run_id} already has a decision") from exc
    return status
