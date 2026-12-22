import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import get_config, repo_path
from app.schemas import RunOutput, StepRecord

SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    id TEXT PRIMARY KEY,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    ticket_id TEXT NOT NULL REFERENCES tickets(id),
    system TEXT NOT NULL,
    model TEXT NOT NULL,
    final_status TEXT NOT NULL,
    category TEXT,
    urgency TEXT,
    escalation_reason TEXT,
    review_verdict TEXT,
    error TEXT,
    passages_json TEXT,
    started_at TEXT NOT NULL,
    finished_at TEXT
);
CREATE TABLE IF NOT EXISTS steps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES runs(id),
    seq INTEGER NOT NULL,
    agent TEXT NOT NULL,
    input_json TEXT NOT NULL,
    output_json TEXT,
    attempts_json TEXT NOT NULL,
    valid_first_try INTEGER NOT NULL,
    valid INTEGER NOT NULL,
    latency_ms INTEGER NOT NULL,
    prompt_tokens INTEGER NOT NULL,
    completion_tokens INTEGER NOT NULL,
    cost_usd REAL NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (run_id, seq)
);
CREATE TABLE IF NOT EXISTS drafts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES runs(id),
    version INTEGER NOT NULL,
    body TEXT NOT NULL,
    cited_chunk_ids TEXT NOT NULL,
    flagged_claims TEXT NOT NULL,
    passages_json TEXT NOT NULL,
    UNIQUE (run_id, version)
);
CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL UNIQUE REFERENCES runs(id),
    action TEXT NOT NULL,
    edited_body TEXT,
    decided_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_runs_ticket ON runs(ticket_id);
CREATE INDEX IF NOT EXISTS idx_steps_run ON steps(run_id);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    if path is None:
        path = repo_path(get_config()["paths"]["sqlite_db"])
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if str(path) != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
    conn.executescript(SCHEMA)
    _migrate(conn)
    return conn


def _migrate(conn: sqlite3.Connection) -> None:
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(runs)")}
    if "passages_json" not in columns:
        conn.execute("ALTER TABLE runs ADD COLUMN passages_json TEXT")
        conn.commit()
    ticket_columns = {row["name"] for row in conn.execute("PRAGMA table_info(tickets)")}
    if "sender_email" not in ticket_columns:
        conn.execute("ALTER TABLE tickets ADD COLUMN sender_email TEXT")
        conn.commit()


ACTIVE_STATUSES = ("queued", "running")
FINAL_STATUSES = ("awaiting_human", "escalated", "error", "approved", "edited")


def insert_ticket(conn: sqlite3.Connection, ticket_id: str, subject: str, body: str, sender_email: str | None = None) -> None:
    with conn:
        conn.execute(
            "INSERT INTO tickets (id, subject, body, status, created_at, sender_email) VALUES (?, ?, ?, 'queued', ?, ?)",
            (ticket_id, subject, body, now(), sender_email),
        )


def insert_run(conn: sqlite3.Connection, run_id: str, ticket_id: str, system: str, model: str) -> None:
    with conn:
        conn.execute(
            "INSERT INTO runs (id, ticket_id, system, model, final_status, started_at) VALUES (?, ?, ?, ?, 'queued', ?)",
            (run_id, ticket_id, system, model, now()),
        )


def mark_running(conn: sqlite3.Connection, run_id: str, ticket_id: str) -> None:
    with conn:
        conn.execute("UPDATE runs SET final_status = 'running' WHERE id = ?", (run_id,))
        conn.execute("UPDATE tickets SET status = 'running' WHERE id = ?", (ticket_id,))


def mark_interrupted(conn: sqlite3.Connection) -> int:
    with conn:
        conn.execute(
            """UPDATE tickets SET status = 'error'
               WHERE id IN (SELECT ticket_id FROM runs WHERE final_status IN ('queued', 'running'))"""
        )
        cursor = conn.execute(
            """UPDATE runs SET final_status = 'error', error = 'interrupted: the server stopped before the run finished',
                              finished_at = ? WHERE final_status IN ('queued', 'running')""",
            (now(),),
        )
    return cursor.rowcount


def active_run_count(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM runs WHERE final_status IN ('queued', 'running')").fetchone()[0]


def run_state(conn: sqlite3.Connection, run_id: str) -> dict[str, Any] | None:
    return _row(
        conn.execute(
            "SELECT id, ticket_id, system, final_status, escalation_reason, error FROM runs WHERE id = ?", (run_id,)
        ).fetchone()
    )


def ticket_text(conn: sqlite3.Connection, ticket_id: str) -> dict[str, Any] | None:
    return _row(conn.execute("SELECT id, subject, body, sender_email FROM tickets WHERE id = ?", (ticket_id,)).fetchone())


def insert_step(conn: sqlite3.Connection, run_id: str, seq: int, step: StepRecord) -> None:
    with conn:
        conn.execute(
            """INSERT INTO steps (run_id, seq, agent, input_json, output_json, attempts_json, valid_first_try, valid,
                                  latency_ms, prompt_tokens, completion_tokens, cost_usd, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                run_id,
                seq,
                step.agent,
                json.dumps(step.input_messages),
                json.dumps(step.output) if step.output is not None else None,
                json.dumps([a.model_dump() for a in step.attempts]),
                int(step.valid_first_try),
                int(step.valid),
                step.latency_ms,
                step.prompt_tokens,
                step.completion_tokens,
                step.cost_usd,
                now(),
            ),
        )


def finish_run(conn: sqlite3.Connection, run_id: str, ticket_id: str, output: RunOutput) -> str:
    status = "escalated" if output.escalated else "awaiting_human"
    with conn:
        conn.execute(
            """UPDATE runs SET final_status = ?, category = ?, urgency = ?, escalation_reason = ?, review_verdict = ?,
                              passages_json = ?, finished_at = ? WHERE id = ?""",
            (
                status, output.category, output.urgency, output.escalation_reason, output.review_verdict,
                json.dumps([p.model_dump() for p in output.passages]), now(), run_id,
            ),
        )
        if not output.escalated:
            conn.execute(
                """INSERT INTO drafts (run_id, version, body, cited_chunk_ids, flagged_claims, passages_json)
                   VALUES (?, 1, ?, ?, ?, ?)""",
                (
                    run_id,
                    output.reply,
                    json.dumps(output.cited_chunk_ids),
                    json.dumps(output.flagged_claims),
                    json.dumps([p.model_dump() for p in output.passages]),
                ),
            )
        conn.execute("UPDATE tickets SET status = ? WHERE id = ?", (status, ticket_id))
    return status


def fail_run(conn: sqlite3.Connection, run_id: str, ticket_id: str, error: str) -> None:
    with conn:
        conn.execute(
            "UPDATE runs SET final_status = 'error', error = ?, finished_at = ? WHERE id = ?", (error, now(), run_id)
        )
        conn.execute("UPDATE tickets SET status = 'error' WHERE id = ?", (ticket_id,))


def insert_decision(
    conn: sqlite3.Connection, run_id: str, ticket_id: str, action: str, edited_body: str | None, status: str
) -> None:
    with conn:
        conn.execute(
            "INSERT INTO decisions (run_id, action, edited_body, decided_at) VALUES (?, ?, ?, ?)",
            (run_id, action, edited_body, now()),
        )
        conn.execute("UPDATE runs SET final_status = ? WHERE id = ?", (status, run_id))
        conn.execute("UPDATE tickets SET status = ? WHERE id = ?", (status, ticket_id))


def _row(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


def get_run(conn: sqlite3.Connection, run_id: str) -> dict[str, Any] | None:
    run = _row(conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone())
    if run is None:
        return None
    run["steps"] = steps_after(conn, run_id, 0)
    draft = _row(conn.execute("SELECT * FROM drafts WHERE run_id = ? ORDER BY version DESC LIMIT 1", (run_id,)).fetchone())
    if draft is not None:
        for key in ("cited_chunk_ids", "flagged_claims"):
            draft[key] = json.loads(draft[key])
        draft["passages"] = json.loads(draft.pop("passages_json"))
    run["draft"] = draft
    stored = run.pop("passages_json")
    run["passages"] = json.loads(stored) if stored is not None else (draft["passages"] if draft else [])
    run["decision"] = _row(conn.execute("SELECT * FROM decisions WHERE run_id = ?", (run_id,)).fetchone())
    return run


def _step(row: sqlite3.Row) -> dict[str, Any]:
    step = dict(row)
    step["input"] = json.loads(step.pop("input_json"))
    output = step.pop("output_json")
    step["output"] = json.loads(output) if output else None
    step["attempts"] = json.loads(step.pop("attempts_json"))
    step["valid_first_try"] = bool(step["valid_first_try"])
    step["valid"] = bool(step["valid"])
    return step


def steps_after(conn: sqlite3.Connection, run_id: str, seq: int) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM steps WHERE run_id = ? AND seq > ? ORDER BY seq", (run_id, seq)).fetchall()
    return [_step(r) for r in rows]


def get_ticket(conn: sqlite3.Connection, ticket_id: str) -> dict[str, Any] | None:
    ticket = _row(conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone())
    if ticket is None:
        return None
    latest = conn.execute(
        "SELECT id FROM runs WHERE ticket_id = ? ORDER BY started_at DESC, rowid DESC LIMIT 1", (ticket_id,)
    ).fetchone()
    ticket["run"] = get_run(conn, latest["id"]) if latest else None
    return ticket


def list_tickets(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        """SELECT t.id, t.subject, substr(t.body, 1, 160) AS preview, t.status, t.created_at,
                  r.id AS run_id, r.category, r.urgency, r.escalation_reason
           FROM tickets t
           LEFT JOIN runs r ON r.rowid = (SELECT rowid FROM runs WHERE ticket_id = t.id ORDER BY started_at DESC, rowid DESC LIMIT 1)
           ORDER BY t.created_at DESC, t.rowid DESC"""
    ).fetchall()
    return [dict(r) for r in rows]
