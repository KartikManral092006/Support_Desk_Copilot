import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db
from app.config import get_config, repo_path
from app.service import record_decision, submit_ticket


def show(event: dict) -> None:
    if event["type"] == "step_finished":
        output = json.dumps(event["output"])[:110] if event["output"] else "INVALID"
        print(f"  {event['agent']:9s} {event['latency_ms']:6d} ms  {output}")
    else:
        print(f"  {event['type']}: {event.get('status') or event.get('message')} ({event.get('escalation_reason')})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Submit one dev ticket through the app service and record a decision.")
    parser.add_argument("ticket_id", help="a ticket id from the dev split, e.g. T067")
    parser.add_argument("--decide", choices=["approve", "edit", "escalate"])
    parser.add_argument("--text", help="reply text for --decide edit")
    args = parser.parse_args()

    path = repo_path(get_config()["paths"]["tickets_dev"])
    tickets = {t["id"]: t for t in map(json.loads, path.read_text().splitlines()) if t}
    if args.ticket_id not in tickets:
        sys.exit(f"{args.ticket_id} is not in the dev split")
    ticket = tickets[args.ticket_id]

    conn = db.connect()
    print(f"{args.ticket_id}: {ticket['body'][:120]}")
    result = submit_ticket(conn, ticket["subject"], ticket["body"], on_event=show)
    run = db.get_run(conn, result["run_id"])
    if run["draft"]:
        print(f"\ndraft:   {run['draft']['body']}\nflags:   {run['draft']['flagged_claims']}")
    if args.decide:
        status = record_decision(conn, result["run_id"], args.decide, args.text)
        print(f"\ndecision: {args.decide} -> {status}")
    print(f"\nsaved as {result['ticket_id']} / {result['run_id']} in {get_config()['paths']['sqlite_db']}")


if __name__ == "__main__":
    main()
