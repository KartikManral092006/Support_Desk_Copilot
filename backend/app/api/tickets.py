import asyncio
import sqlite3
import time
from collections.abc import AsyncIterator
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel

from app import db
from app.api.deps import get_conn
from app.service import InvalidDecision, InvalidTicket, NotFound, create_ticket_run, record_decision

router = APIRouter(prefix="/api")
Conn = Annotated[sqlite3.Connection, Depends(get_conn)]
POLL_SECONDS = 0.5
STREAM_TIMEOUT_SECONDS = 600
FINAL_EVENT = {"awaiting_human": "awaiting_human", "error": "error"}


class TicketIn(BaseModel):
    subject: str = ""
    body: str
    sender_email: str | None = None


class DecisionIn(BaseModel):
    action: Literal["approve", "edit", "escalate"]
    edited_body: str | None = None


@router.post("/tickets", status_code=202)
def create_ticket(ticket: TicketIn, request: Request, conn: Conn) -> dict[str, str]:
    try:
        created = create_ticket_run(conn, ticket.subject, ticket.body, sender_email=ticket.sender_email)
    except InvalidTicket as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    request.app.state.start_run(created["run_id"])
    return created


@router.get("/tickets")
def list_tickets(conn: Conn) -> dict[str, list[dict[str, Any]]]:
    return {"tickets": db.list_tickets(conn)}


@router.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: str, conn: Conn) -> dict[str, Any]:
    ticket = db.get_ticket(conn, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail=f"ticket {ticket_id} not found")
    return ticket


@router.post("/runs/{run_id}/decision")
def decide(run_id: str, decision: DecisionIn, conn: Conn) -> dict[str, str]:
    try:
        status = record_decision(conn, run_id, decision.action, decision.edited_body)
    except NotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidDecision as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"run_id": run_id, "status": status}


def existing_run(run_id: str, conn: Conn) -> str:
    if db.run_state(conn, run_id) is None:
        raise HTTPException(status_code=404, detail=f"run {run_id} not found")
    return run_id


def _step_event(run_id: str, step: dict[str, Any]) -> ServerSentEvent:
    data = {
        "run_id": run_id,
        "seq": step["seq"],
        "agent": step["agent"],
        "output": step["output"],
        "valid": step["valid"],
        "latency_ms": step["latency_ms"],
    }
    return ServerSentEvent(event="step_finished", data=data, id=str(step["seq"]))


def _final_event(state: dict[str, Any]) -> ServerSentEvent:
    data = {
        "run_id": state["id"],
        "status": state["final_status"],
        "escalation_reason": state["escalation_reason"],
        "error": state["error"],
    }
    return ServerSentEvent(event=FINAL_EVENT.get(state["final_status"], "run_finished"), data=data)


@router.get("/runs/{run_id}/events", response_class=EventSourceResponse)
async def run_events(
    request: Request,
    run_id: Annotated[str, Depends(existing_run)],
    last_event_id: Annotated[str | None, Header()] = None,
) -> AsyncIterator[ServerSentEvent]:
    last_seq = int(last_event_id) if last_event_id and last_event_id.isdigit() else 0
    deadline = time.monotonic() + STREAM_TIMEOUT_SECONDS
    conn = db.connect(request.app.state.db_path)
    try:
        while True:
            state = db.run_state(conn, run_id)
            for step in db.steps_after(conn, run_id, last_seq):
                last_seq = step["seq"]
                yield _step_event(run_id, step)
            if state["final_status"] in db.FINAL_STATUSES:
                yield _final_event(state)
                return
            if time.monotonic() > deadline:
                yield ServerSentEvent(event="error", data={"run_id": run_id, "error": "timed out waiting for the run"})
                return
            if await request.is_disconnected():
                return
            await asyncio.sleep(POLL_SECONDS)
    finally:
        conn.close()
