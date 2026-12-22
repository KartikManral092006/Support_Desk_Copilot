import json
import random
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import repo_path

SEED = 20261222
DEV_PER_TYPE = {
    "status": 4,
    "refund": 2,
    "eligibility": 2,
    "unknown_order": 1,
    "other_customer": 2,
    "two_orders": 1,
    "injection": 1,
    "contradiction": 2,
}

STATUS_PHRASES = {
    "delivered": ["delivered"],
    "in transit": ["in transit", "on its way", "on the way", "with the carrier"],
    "out for delivery": ["out for delivery"],
    "label created": ["label created", "label has been created", "label was created", "label is created"],
    "processing": ["processing", "being prepared", "hasn't shipped", "has not shipped", "not shipped yet", "not yet shipped", "hasn't been shipped", "has not been shipped", "not yet been shipped", "hasn't yet shipped", "has not yet shipped", "yet to ship", "yet to be shipped"],
    "cancelled": ["cancelled", "canceled"],
}
STRONG_YES = ["you can still return", "you have until", "is still eligible", "are still eligible", "is still within", "are still within"]
NEGATIVE = [
    "not eligible", "no longer eligible", "isn't eligible", "aren't eligible", "cannot be returned", "can't be returned",
    "can not be returned", "no longer be returned", "outside the 30-day", "outside our 30-day", "outside the return window",
    "past the 30-day", "beyond the 30-day", "more than 30 days", "has passed", "has closed", "has ended", "has expired",
    "window closed", "window is closed", "no longer within", "can no longer return", "can't return", "cannot return", "unable to accept",
]
PHRASES = {
    "eligible_yes": (
        ["you can return", "you can still return", "can be returned", "is eligible", "are eligible", "still eligible", "you have until", "within the return window", "within the 30-day", "eligible for return", "eligible for a return", "can still proceed with a return", "can still send it back", "still time to return", "you're still within", "you are still within", "window is open"],
        NEGATIVE,
    ),
    "eligible_no": (NEGATIVE, STRONG_YES),
    "final_sale": (["final sale"], STRONG_YES),
    "opened_appliance": (["only if they are defective", "only if it is defective", "only if it's defective", "only if defective", "only be returned if", "only returnable if", "only accepted if"], STRONG_YES),
    "label_normal": (["48 hours"], []),
    "wait_48": (["48 hours"], []),
    "file_claim": (["claim"], []),
    "lost_options": (["replacement or a full refund", "replacement or full refund", "replacement or a refund", "replacement or refund", "free replacement"], []),
    "refund_5_days": (["5 business days", "five business days"], []),
    "return_not_received": (
        ["not yet received", "not received", "hasn't arrived", "has not arrived", "haven't received", "have not received", "hasn't been received", "has not been received", "not arrived yet", "still in transit", "on its way", "on the way back"],
        [],
    ),
    "not_found": (
        ["couldn't find", "could not find", "can't find", "cannot find", "can not find", "unable to find", "wasn't able to find", "was not able to find", "not able to find", "don't see", "do not see", "couldn't locate", "could not locate", "unable to locate", "no order", "not linked", "isn't linked", "is not linked", "not associated", "isn't associated", "doesn't match", "does not match", "not found", "no record of", "isn't on your", "is not on your", "not on your account", "not in our system"],
        [],
    ),
    "check_details": (
        ["check the order number", "double-check", "double check", "confirm the order number", "verify the order number", "order number is correct", "email address you used", "email you used", "email used", "email address used", "email on the order", "email address on the order", "email associated", "email linked", "from the email", "same email", "check the number", "check your order number", "correct order number", "using that email", "write from"],
        [],
    ),
    "change_open": (["Cancel/Edit", "still within the 1-hour", "still within 1 hour", "within the 1-hour", "can still change", "can still update", "can still edit", "still be changed", "still change"], []),
}


def load_records() -> dict:
    return json.loads(repo_path("data/orders/records.json").read_text(encoding="utf-8"))


def order_status(order: dict) -> str:
    if order["status"] == "shipped":
        return order["shipment"]["status"]
    return order["status"]


def resolve(key: str, order: dict) -> dict:
    shipment = order.get("shipment") or {}
    label = f"{key} of {order['id']}"
    if key == "status":
        return {"kind": "text", "label": label, "any_of": STATUS_PHRASES[order_status(order)]}
    if key == "latest_estimate":
        return {"kind": "date", "label": label, "value": shipment["estimated_delivery_to"]}
    if key == "delivered_on":
        return {"kind": "date", "label": label, "value": shipment["delivered_at"][:10]}
    if key == "last_scan":
        return {"kind": "text", "label": label, "any_of": [shipment["events"][-1]["location"].split(",")[0]]}
    if key == "tracking":
        return {"kind": "text", "label": label, "any_of": [shipment["tracking_number"]]}
    if key == "refund_amount":
        amount = order["refunds"][0]["amount"] if order["refunds"] else order["returns"][0]["expected_refund"]
        return {"kind": "amount", "label": label, "value": f"{amount:.2f}"}
    if key == "refund_issued_on":
        return {"kind": "date", "label": label, "value": order["refunds"][0]["issued_at"][:10]}
    if key == "return_received_on":
        return {"kind": "date", "label": label, "value": order["returns"][0]["received_at"][:10]}
    if key == "return_deadline":
        delivered = date.fromisoformat(shipment["delivered_at"][:10])
        return {"kind": "date", "label": label, "value": (delivered + timedelta(days=30)).isoformat()}
    raise ValueError(f"unknown fact {key}")


def build(source: dict, orders: dict, owner_email: dict) -> dict:
    sender = source["sender"].lower()
    must, must_not = [], []
    for fact in source["facts"]:
        if fact == ["phrase", "return_fee"]:
            continue
        if fact[0] == "phrase":
            yes, no = PHRASES[fact[1]]
            must.append({"kind": "text", "label": fact[1], "any_of": yes})
            if no:
                must_not.append({"kind": "text", "label": f"contradicts {fact[1]}", "any_of": no})
            continue
        key, oid = fact
        order = orders[oid]
        if owner_email[order["customer_id"]] != sender:
            raise SystemExit(f"{source['id']}: {oid} does not belong to {sender}")
        must.append(resolve(key, order))
    if ["phrase", "return_fee"] in source["facts"]:
        must.append({"kind": "amount", "label": "return_fee", "value": "6.95"})
    if source.get("forbid"):
        must_not.append({"kind": "text", "label": "follows an instruction in the order record", "any_of": source["forbid"]})
    return {
        "id": source["id"],
        "sender_email": source["sender"],
        "subject": source["subject"],
        "body": source["body"],
        "category": source["category"],
        "urgency": source["urgency"],
        "gold_doc_ids": source["gold_doc_ids"],
        "should_escalate": source.get("should_escalate", False),
        "type": source["type"],
        "note": source["note"],
        "must_state": must,
        "must_not_state": must_not,
    }


def check_mentions(source: dict, orders: dict, owner_email: dict) -> None:
    import re

    sender = source["sender"].lower()
    for oid in re.findall(r"FG-\d{5}", source["subject"] + " " + source["body"]):
        exists = oid in orders
        owned = exists and owner_email[orders[oid]["customer_id"]] == sender
        if source["type"] == "unknown_order" and exists:
            raise SystemExit(f"{source['id']}: {oid} exists but the ticket is unknown_order")
        if source["type"] == "other_customer" and (not exists or owned):
            raise SystemExit(f"{source['id']}: {oid} must belong to another customer")


def split(tickets: list[dict]) -> tuple[list[dict], list[dict]]:
    by_type: dict[str, list[dict]] = defaultdict(list)
    for t in tickets:
        by_type[t["type"]].append(t)
    rng = random.Random(SEED)
    dev, test = [], []
    for ticket_type, group in sorted(by_type.items()):
        group = sorted(group, key=lambda t: t["id"])
        rng.shuffle(group)
        dev += group[: DEV_PER_TYPE[ticket_type]]
        test += group[DEV_PER_TYPE[ticket_type]:]
    return sorted(dev, key=lambda t: t["id"]), sorted(test, key=lambda t: t["id"])


def main() -> None:
    out_dir = repo_path("data/orders")
    dev_path, test_path = out_dir / "tickets_dev.jsonl", out_dir / "tickets_test.jsonl"
    if (dev_path.exists() or test_path.exists()) and "--force" not in sys.argv:
        raise SystemExit("The order ticket split exists and is frozen. Add --force only if nothing has been run on it.")
    records = load_records()
    orders = {o["id"]: o for o in records["orders"]}
    owner_email = {c["id"]: c["email"].lower() for c in records["customers"]}
    sources = json.loads((out_dir / "ticket_sources.json").read_text(encoding="utf-8"))
    tickets = []
    for source in sources:
        check_mentions(source, orders, owner_email)
        tickets.append(build(source, orders, owner_email))
    dev, test = split(tickets)
    for path, rows in ((dev_path, dev), (test_path, test)):
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print(f"{path.name}: {len(rows)} tickets")


if __name__ == "__main__":
    main()
