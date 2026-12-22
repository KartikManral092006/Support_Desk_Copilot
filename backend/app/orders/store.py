import json
import re
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel

ORDER_ID = re.compile(r"\bFG\s?[-\u2013]?\s?#?(\d{5})\b", flags=re.IGNORECASE)

SCHEMA = """
CREATE TABLE customers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    address_json TEXT NOT NULL
);
CREATE TABLE orders (
    id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(id),
    record_json TEXT NOT NULL
);
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class LookupResult(BaseModel):
    sender_email: str
    customer_name: str | None
    asked_ids: list[str]
    orders: list[dict[str, Any]]
    not_found: list[str]
    store_now: str


class OrderLookup(Protocol):
    def find(self, sender_email: str, text: str) -> LookupResult: ...


def extract_order_ids(text: str) -> list[str]:
    seen: list[str] = []
    for digits in ORDER_ID.findall(text):
        oid = f"FG-{digits}"
        if oid not in seen:
            seen.append(oid)
    return seen


def normalize_email(email: str) -> str:
    return email.strip().lower()


def build_db(records_path: Path, db_path: Path) -> None:
    records = json.loads(Path(records_path).read_text(encoding="utf-8"))
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = db_path.with_suffix(".tmp")
    if tmp.exists():
        tmp.unlink()
    conn = sqlite3.connect(tmp)
    with conn:
        conn.executescript(SCHEMA)
        conn.executemany(
            "INSERT INTO customers (id, name, email, address_json) VALUES (?, ?, ?, ?)",
            [(c["id"], c["name"], normalize_email(c["email"]), json.dumps(c["address"])) for c in records["customers"]],
        )
        conn.executemany(
            "INSERT INTO orders (id, customer_id, record_json) VALUES (?, ?, ?)",
            [(o["id"], o["customer_id"], json.dumps(o)) for o in records["orders"]],
        )
        conn.execute("INSERT INTO meta (key, value) VALUES ('store_now', ?)", (records["store_now"],))
        conn.execute("INSERT INTO meta (key, value) VALUES ('source_mtime', ?)", (str(Path(records_path).stat().st_mtime),))
    conn.close()
    tmp.replace(db_path)


def add_business_days(d: date, n: int) -> date:
    while n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def business_days_between(start: date, end: date) -> int:
    n, d = 0, start
    while d < end:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n += 1
    return n


def derived_dates(order: dict[str, Any], now: datetime) -> dict[str, str]:
    out: dict[str, str] = {}
    shipment = order.get("shipment") or {}
    placed = datetime.fromisoformat(order["placed_at"])
    change_until = placed + timedelta(hours=1)
    if order["status"] == "processing":
        out["change_or_cancel_until"] = change_until.isoformat(timespec="minutes")
        out["can_still_change_or_cancel"] = "yes" if now < change_until else "no, the order is in processing"
    if shipment.get("delivered_at"):
        delivered = date.fromisoformat(shipment["delivered_at"][:10])
        out["last_day_to_return"] = (delivered + timedelta(days=30)).isoformat()
        out["return_window_open"] = "yes" if now.date() <= delivered + timedelta(days=30) else "no"
        out["last_day_for_price_adjustment"] = (delivered + timedelta(days=7)).isoformat()
        out["price_adjustment_window_open"] = "yes" if now.date() <= delivered + timedelta(days=7) else "no"
        out["last_day_to_claim_missing_package"] = (delivered + timedelta(days=30)).isoformat()
        hours = (now - datetime.fromisoformat(shipment["delivered_at"])).total_seconds() / 3600
        out["hours_since_marked_delivered"] = str(int(hours))
    elif shipment:
        latest = date.fromisoformat(shipment["estimated_delivery_to"])
        out["counts_as_lost_after"] = add_business_days(latest, 7).isoformat()
        out["business_days_past_estimate"] = str(business_days_between(latest, now.date()))
        if shipment["status"] == "label created":
            hours = (now - datetime.fromisoformat(shipment["label_created_at"])).total_seconds() / 3600
            out["hours_at_label_created"] = str(int(hours))
    for ret in order.get("returns", []):
        if ret.get("received_at") and not order.get("refunds"):
            received = date.fromisoformat(ret["received_at"][:10])
            out["refund_due_by"] = add_business_days(received, 5).isoformat()
    return out


class SQLiteOrderLookup:
    def __init__(self, db_path: Path, records_path: Path | None = None):
        self.db_path = Path(db_path)
        if records_path is not None and self._stale(Path(records_path)):
            build_db(Path(records_path), self.db_path)

    def _stale(self, records_path: Path) -> bool:
        if not self.db_path.exists():
            return True
        try:
            with sqlite3.connect(self.db_path) as conn:
                row = conn.execute("SELECT value FROM meta WHERE key = 'source_mtime'").fetchone()
        except sqlite3.Error:
            return True
        return row is None or float(row[0]) != records_path.stat().st_mtime

    def find(self, sender_email: str, text: str) -> LookupResult:
        email = normalize_email(sender_email)
        asked = extract_order_ids(text)
        conn = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True)
        try:
            store_now = conn.execute("SELECT value FROM meta WHERE key = 'store_now'").fetchone()[0]
            customer = conn.execute("SELECT id, name FROM customers WHERE email = ?", (email,)).fetchone()
            if customer is None:
                return LookupResult(sender_email=email, customer_name=None, asked_ids=asked, orders=[], not_found=asked, store_now=store_now)
            customer_id, name = customer
            if asked:
                marks = ",".join("?" for _ in asked)
                rows = conn.execute(
                    f"SELECT o.id, o.record_json FROM orders o JOIN customers c ON c.id = o.customer_id "
                    f"WHERE c.email = ? AND o.id IN ({marks})",
                    (email, *asked),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT o.id, o.record_json FROM orders o JOIN customers c ON c.id = o.customer_id WHERE c.email = ?",
                    (email,),
                ).fetchall()
        finally:
            conn.close()
        found = {oid: json.loads(record) for oid, record in rows}
        if asked:
            orders = [found[oid] for oid in asked if oid in found]
            not_found = [oid for oid in asked if oid not in found]
        else:
            orders = sorted(found.values(), key=lambda o: o["placed_at"], reverse=True)
            not_found = []
        now = datetime.fromisoformat(store_now)
        for order in orders:
            order["derived"] = derived_dates(order, now)
        return LookupResult(sender_email=email, customer_name=name, asked_ids=asked, orders=orders, not_found=not_found, store_now=store_now)
