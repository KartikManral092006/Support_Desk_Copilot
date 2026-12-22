import json
import time
from typing import Any

from app.orders.render import format_records
from app.orders.store import LookupResult, OrderLookup, extract_order_ids
from app.schemas import StepRecord


def lookup(ticket: dict[str, Any], order_lookup: OrderLookup) -> tuple[LookupResult | None, str | None, StepRecord]:
    start = time.perf_counter()
    email = (ticket.get("sender_email") or "").strip()
    text = f"{ticket.get('subject', '')}\n{ticket['body']}"
    if email:
        result = order_lookup.find(email, text)
        records = format_records(result)
        output = {
            "sender_email": result.sender_email,
            "customer_found": result.customer_name is not None,
            "asked_ids": result.asked_ids,
            "order_ids": [o["id"] for o in result.orders],
            "not_found": result.not_found,
            "records": records,
        }
    else:
        result, records = None, None
        output = {"sender_email": None, "asked_ids": extract_order_ids(text), "order_ids": [], "not_found": [], "records": None}
    step = StepRecord(
        agent="lookup",
        model="orders-db",
        input_messages=[{"role": "user", "content": json.dumps({"sender_email": email or None, "text": text})}],
        output=output,
        valid_first_try=True,
        valid=True,
        attempts=[],
        latency_ms=round((time.perf_counter() - start) * 1000),
        prompt_tokens=0,
        completion_tokens=0,
        cost_usd=0.0,
    )
    return result, records, step
