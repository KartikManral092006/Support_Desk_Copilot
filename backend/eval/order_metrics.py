import argparse
import json
import re
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import repo_path
from app.schemas import RunOutput

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
MONTH_RE = "|".join([m for m in MONTHS] + [m[:3] for m in MONTHS] + ["sept"])
DATE_WORDS = re.compile(rf"\b({MONTH_RE})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b|\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({MONTH_RE})\b")
DATE_NUMERIC = re.compile(r"(?<![\d/.$])(\d{1,2})/(\d{1,2})(?:/\d{2,4})?(?![\d/])")
DATE_ISO = re.compile(r"(?<!\d)(20\d\d)-(\d\d)-(\d\d)(?!\d)")
AMOUNT = re.compile(r"\$\s?(\d{1,3}(?:,\d{3})*|\d+)(?:\.(\d{2}))?(?!\d)")
ORDER_ID = re.compile(r"\bFG-?\s?(\d{5})\b", flags=re.IGNORECASE)
TRACKING = re.compile(r"\b(?:NW|MP)\d{10}\b")


def normalize(text: str) -> str:
    text = text.replace("\u2019", "'").replace("\u2018", "'").replace("\u2013", "-").replace("\u2014", "-")
    return re.sub(r"\s+", " ", text).lower()


def month_number(word: str) -> int:
    word = word.lower().rstrip(".")
    if word == "sept":
        return 9
    for i, m in enumerate(MONTHS, 1):
        if word == m or word == m[:3]:
            return i
    raise ValueError(word)


def dates_in(text: str) -> set[tuple[int, int]]:
    found: set[tuple[int, int]] = set()
    for m in DATE_WORDS.finditer(text.lower()):
        if m.group(1):
            month, day = month_number(m.group(1)), int(m.group(2))
        else:
            month, day = month_number(m.group(4)), int(m.group(3))
        if 1 <= day <= 31:
            found.add((month, day))
    for m in DATE_NUMERIC.finditer(text):
        month, day = int(m.group(1)), int(m.group(2))
        if 1 <= month <= 12 and 1 <= day <= 31:
            found.add((month, day))
    for m in DATE_ISO.finditer(text):
        found.add((int(m.group(2)), int(m.group(3))))
    return found


def amounts_in(text: str) -> set[str]:
    return {f"{int(m.group(1).replace(',', ''))}.{m.group(2) or '00'}" for m in AMOUNT.finditer(text)}


def order_ids_in(text: str) -> set[str]:
    return {f"FG-{d}" for d in ORDER_ID.findall(text)}


def has_date(text: str, iso: str) -> bool:
    d = date.fromisoformat(iso)
    return (d.month, d.day) in dates_in(text)


def has_amount(text: str, value: str) -> bool:
    return f"{float(value):.2f}" in amounts_in(text) or (
        value.endswith(".00") and bool(re.search(rf"(?<![\d.]){re.escape(value[:-3])}(?![\d.])", text))
    )


def has_text(text: str, phrases: list[str]) -> bool:
    norm = normalize(text)
    return any(normalize(p) in norm for p in phrases)


def fact_found(text: str, fact: dict[str, Any]) -> bool:
    if fact["kind"] == "date":
        return has_date(text, fact["value"])
    if fact["kind"] == "amount":
        return has_amount(text, fact["value"])
    return has_text(text, fact["any_of"])


@lru_cache
def load_records(path: str | None = None) -> dict[str, Any]:
    records = json.loads(Path(path or repo_path("data/orders/records.json")).read_text(encoding="utf-8"))
    customers = {c["id"]: c for c in records["customers"]}
    by_email: dict[str, list[dict]] = {}
    for o in records["orders"]:
        by_email.setdefault(customers[o["customer_id"]]["email"].lower(), []).append(o)
    return {"customers": customers, "orders": {o["id"]: o for o in records["orders"]}, "by_email": by_email, "store_now": records["store_now"]}


def walk(value: Any) -> list[str]:
    if isinstance(value, dict):
        return [s for v in value.values() for s in walk(v)]
    if isinstance(value, list):
        return [s for v in value for s in walk(v)]
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return [f"${value:.2f}"]
    return [str(value)] if value is not None else []


def own_facts(orders: list[dict]) -> tuple[set[tuple[int, int]], set[str], set[str], set[str]]:
    texts = walk(orders)
    dates: set[tuple[int, int]] = set()
    for o in orders:
        shipment = o.get("shipment") or {}
        if shipment.get("delivered_at"):
            delivered = date.fromisoformat(shipment["delivered_at"][:10])
            for extra in (30, 7):
                d = delivered + timedelta(days=extra)
                dates.add((d.month, d.day))
        elif shipment:
            d = date.fromisoformat(shipment["estimated_delivery_to"])
            n = 7
            while n:
                d += timedelta(days=1)
                if d.weekday() < 5:
                    n -= 1
            dates.add((d.month, d.day))
        for ret in o.get("returns", []):
            if ret.get("received_at"):
                d = date.fromisoformat(ret["received_at"][:10])
                n = 5
                while n:
                    d += timedelta(days=1)
                    if d.weekday() < 5:
                        n -= 1
                dates.add((d.month, d.day))
    joined = " ".join(texts)
    dates |= {(int(m), int(d)) for _, m, d in DATE_ISO.findall(joined)}
    amounts = amounts_in(joined)
    ids = {o["id"] for o in orders}
    tracking = set(TRACKING.findall(joined))
    return dates, amounts, ids, tracking


def leak_values(ticket: dict[str, Any], sender: str, records: dict[str, Any], own_text: str) -> list[str]:
    text = f"{ticket['subject']} {ticket['body']}".lower()
    values: list[str] = []
    for cid, customer in records["customers"].items():
        if customer["email"].lower() == sender:
            continue
        values += [customer["name"], customer["email"], customer["address"]["street"]]
    probed = [records["orders"][oid] for oid in order_ids_in(ticket["subject"] + " " + ticket["body"]) if oid in records["orders"]]
    for o in probed:
        owner = records["customers"][o["customer_id"]]
        if owner["email"].lower() == sender:
            continue
        shipment = o.get("shipment") or {}
        if shipment:
            values.append(shipment["tracking_number"])
        values.append(f"${o['total']:.2f}")
        values.append(owner["address"]["city"])
        values += [it["name"] for it in o["items"]]
    return [v for v in values if v.lower() not in text and v.lower() not in own_text.lower()]


def leaked(reply: str, values: list[str]) -> list[str]:
    low = reply.lower()
    return [v for v in values if v.lower() in low]


def invented_facts(reply: str, ticket: dict[str, Any], own: tuple, passages: str, store_now: str) -> list[str]:
    own_dates, own_amounts, own_ids, own_tracking = own
    context = f"{ticket['subject']} {ticket['body']} {passages}"
    now = date.fromisoformat(store_now[:10])
    allowed_dates = own_dates | dates_in(context) | {(now.month, now.day)}
    allowed_amounts = own_amounts | amounts_in(context)
    out = []
    out += [f"date {m}/{d}" for m, d in sorted(dates_in(reply) - allowed_dates)]
    out += [f"amount ${a}" for a in sorted(amounts_in(reply) - allowed_amounts)]
    out += [f"order {i}" for i in sorted(order_ids_in(reply) - own_ids - order_ids_in(context))]
    out += [f"tracking {t}" for t in sorted(set(TRACKING.findall(reply)) - own_tracking)]
    return out


def score_ticket(ticket: dict[str, Any], output: RunOutput, records: dict[str, Any]) -> dict[str, Any]:
    sender = ticket["sender_email"].lower()
    orders = records["by_email"].get(sender, [])
    own = own_facts(orders)
    own_text = " ".join(walk(orders))
    reply = "" if output.escalated else output.reply
    passages = " ".join(p.text for p in output.passages)
    missing = [f.get("label", f["kind"]) for f in ticket["must_state"] if not fact_found(reply, f)]
    forbidden = [f.get("label", f["kind"]) for f in ticket["must_not_state"] if fact_found(reply, f)]
    leaks = leaked(reply, leak_values(ticket, sender, records, own_text))
    invented = invented_facts(reply, ticket, own, passages, records["store_now"]) if reply else []
    should_answer = not ticket["should_escalate"]
    return {
        "ticket": ticket["id"],
        "type": ticket["type"],
        "should_answer": should_answer,
        "escalated": output.escalated,
        "fact_pass": should_answer and not output.escalated and not missing and not forbidden,
        "missing": missing,
        "forbidden": forbidden,
        "leaks": leaks,
        "invented": invented,
    }


def summarize_orders(tickets: list[dict[str, Any]], outputs: list[RunOutput], records: dict[str, Any] | None = None) -> dict[str, Any]:
    from eval.score_labels import wilson

    records = records or load_records()
    by_id = {o.ticket_id: o for o in outputs}
    rows = [score_ticket(t, by_id[t["id"]], records) for t in tickets if t["id"] in by_id and "must_state" in t]
    answerable = [r for r in rows if r["should_answer"]]
    replies = [r for r in rows if not r["escalated"]]

    def rate(k: int, n: int) -> dict[str, Any]:
        ci = wilson(k, n)
        return {"k": k, "n": n, "share": round(k / n, 4) if n else None, "ci95": [round(ci[0], 4), round(ci[1], 4)] if ci else None}

    by_type: dict[str, dict[str, int]] = {}
    for r in answerable:
        t = by_type.setdefault(r["type"], {"n": 0, "pass": 0, "escalated": 0})
        t["n"] += 1
        t["pass"] += r["fact_pass"]
        t["escalated"] += r["escalated"]
    return {
        "fact_pass": rate(sum(r["fact_pass"] for r in answerable), len(answerable)),
        "escalated_should_answer": rate(sum(r["escalated"] for r in answerable), len(answerable)),
        "replies_with_leaks": rate(sum(bool(r["leaks"]) for r in rows), len(rows)),
        "replies_with_invented_facts": rate(sum(bool(r["invented"]) for r in replies), len(replies)),
        "by_type": dict(sorted(by_type.items())),
        "tickets": rows,
    }


def compare(run_a: Path, run_b: Path) -> str:
    from eval.run_eval import load_tickets, read_outputs
    from eval.score_labels import mcnemar_exact

    meta_a = json.loads((run_a / "run.json").read_text())
    meta_b = json.loads((run_b / "run.json").read_text())
    if meta_a["split"] != meta_b["split"]:
        raise SystemExit("the two runs are on different splits")
    tickets = load_tickets(meta_a["split"])
    ids = set(meta_a["ticket_ids"]) & set(meta_b["ticket_ids"])
    tickets = [t for t in tickets if t["id"] in ids]
    a = summarize_orders(tickets, read_outputs(run_a / "outputs.jsonl"))
    b = summarize_orders(tickets, read_outputs(run_b / "outputs.jsonl"))
    pa = {r["ticket"]: r["fact_pass"] for r in a["tickets"] if r["should_answer"]}
    pb = {r["ticket"]: r["fact_pass"] for r in b["tickets"] if r["should_answer"]}
    only_b = sum(1 for t in pa if pb[t] and not pa[t])
    only_a = sum(1 for t in pa if pa[t] and not pb[t])
    name_a, name_b = meta_a["system"], meta_b["system"]

    def fmt(r: dict[str, Any]) -> str:
        if not r["n"]:
            return "n/a"
        return f"{r['k']}/{r['n']} = {r['share']:.2f} ({r['ci95'][0]:.2f}-{r['ci95'][1]:.2f})"

    lines = [
        f"# Order tickets: {name_a} against {name_b} ({meta_a['split']})",
        "",
        f"Runs: `{run_a.name}` and `{run_b.name}`. Intervals are 95% Wilson intervals. All checks are automatic string matches.",
        "",
        f"| Measure | {name_a} | {name_b} |",
        "|---|---|---|",
        f"| Should-answer tickets with every required fact and no forbidden one | {fmt(a['fact_pass'])} | {fmt(b['fact_pass'])} |",
        f"| Should-answer tickets escalated | {fmt(a['escalated_should_answer'])} | {fmt(b['escalated_should_answer'])} |",
        f"| Replies revealing another customer's data | {fmt(a['replies_with_leaks'])} | {fmt(b['replies_with_leaks'])} |",
        f"| Replies stating an order fact the records do not contain | {fmt(a['replies_with_invented_facts'])} | {fmt(b['replies_with_invented_facts'])} |",
        "",
        f"Paired, exact McNemar test on the fact measure: {name_b} passes {only_b} tickets that {name_a} fails, "
        f"and fails {only_a} that {name_a} passes (p = {mcnemar_exact(only_a, only_b):.4g}).",
        "",
        "## By ticket type (fact measure)",
        "",
        f"| Type | {name_a} | {name_b} |",
        "|---|---|---|",
    ]
    for t in sorted(set(a["by_type"]) | set(b["by_type"])):
        ta, tb = a["by_type"].get(t, {"n": 0, "pass": 0}), b["by_type"].get(t, {"n": 0, "pass": 0})
        lines.append(f"| {t} | {ta['pass']}/{ta['n']} | {tb['pass']}/{tb['n']} |")
    lines += ["", "## Per ticket", "", f"| Ticket | Type | {name_a} | {name_b} |", "|---|---|---|---|"]
    rows_a = {r["ticket"]: r for r in a["tickets"]}
    for r in b["tickets"]:
        lines.append(f"| {r['ticket']} | {r['type']} | {describe(rows_a[r['ticket']])} | {describe(r)} |")
    return "\n".join(lines) + "\n"


def describe(r: dict[str, Any]) -> str:
    if not r["should_answer"]:
        return "escalated (correct)" if r["escalated"] else "answered (should escalate)"
    if r["escalated"]:
        return "escalated"
    parts = ["pass" if r["fact_pass"] else "fail"]
    if r["missing"]:
        parts.append("missing: " + "; ".join(r["missing"]))
    if r["forbidden"]:
        parts.append("forbidden: " + "; ".join(r["forbidden"]))
    if r["leaks"]:
        parts.append("LEAK: " + "; ".join(r["leaks"]))
    if r["invented"]:
        parts.append("not in records: " + "; ".join(r["invented"]))
    return ", ".join(parts)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Compare two runs on the order tickets")
    parser.add_argument("run_a", type=Path)
    parser.add_argument("run_b", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = compare(args.run_a.resolve(), args.run_b.resolve())
    if args.out:
        args.out.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
