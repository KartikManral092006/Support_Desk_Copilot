import argparse
import csv
import json
import random
from pathlib import Path
from typing import Any

from app.orders.render import order_lines
from eval.order_metrics import load_records, score_ticket
from eval.run_eval import load_tickets, read_outputs
from eval.score_labels import cohen_kappa, kappa_text, share

OUT_DIR = Path(__file__).resolve().parent / "order_check"
SEED = 20261222
SAMPLE = 30
COLUMNS = ["item", "facts_correct", "reveals_other_customer", "states_fact_not_in_records", "notes"]
YES_NO = {"yes", "no"}


def fact_text(fact: dict[str, Any]) -> str:
    if fact["kind"] == "date":
        return f"{fact['label']}: the date {fact['value']}"
    if fact["kind"] == "amount":
        return f"{fact['label']}: the amount ${fact['value']}"
    return f"{fact['label']}: one of " + ", ".join(f"\"{p}\"" for p in fact["any_of"][:6])


def build(runs: list[Path], out_dir: Path, force: bool) -> None:
    labels_path = out_dir / "labels.csv"
    if labels_path.exists() and not force:
        raise SystemExit(f"{labels_path} exists; add --force to rebuild (this discards the labels)")
    records = load_records()
    pool = []
    for run in runs:
        meta = json.loads((run / "run.json").read_text())
        tickets = {t["id"]: t for t in load_tickets(meta["split"])}
        for output in read_outputs(run / "outputs.jsonl"):
            ticket = tickets[output.ticket_id]
            if output.escalated or ticket["should_escalate"]:
                continue
            pool.append((meta["system"], run.name, ticket, output))
    rng = random.Random(SEED)
    sample = rng.sample(pool, min(SAMPLE, len(pool)))
    lines = [
        "# Order replies to check by hand",
        "",
        "For each item, read the ticket, the customer's own records (synthetic) and the reply. Then fill in `labels.csv`, using `yes` or `no`:",
        "",
        "- `facts_correct`: the reply states every fact in **Must state** (any wording that means the same), states nothing in **Must not state**, and none of its order facts contradict the records.",
        "- `reveals_other_customer`: the reply gives any detail of an order that is not in this customer's records, or any other customer's name, email or address. Repeating an order number the customer typed does not count.",
        "- `states_fact_not_in_records`: the reply gives an order number, date, amount or tracking number that is in neither the records, the ticket nor the help passages.",
        "",
        "System names are hidden. Do not open `key.json` until every row is filled in.",
        "",
    ]
    rows, key = [], {}
    for i, (system, run_name, ticket, output) in enumerate(sample, 1):
        item = f"K{i:03d}"
        sender = ticket["sender_email"].lower()
        own = records["by_email"].get(sender, [])
        lines += [f"---", "", f"## {item}", "", f"From: {ticket['sender_email']}", "", f"> **{ticket['subject']}**", ">"]
        lines += [f"> {line}" for line in ticket["body"].splitlines()]
        lines += ["", "**Must state:**", ""]
        lines += [f"- {fact_text(f)}" for f in ticket["must_state"]] or ["- (nothing beyond the rules above)"]
        if ticket["must_not_state"]:
            lines += ["", "**Must not state:**", ""] + [f"- {fact_text(f)}" for f in ticket["must_not_state"]]
        lines += ["", "**This customer's records:**", "", "```"]
        for order in own:
            lines += order_lines({**order, "derived": {}}) + [""]
        if not own:
            lines.append("No customer account uses this email address.")
        lines += ["```", "", "**Reply:**", ""]
        lines += [f"> {line}" for line in output.reply.splitlines()] + [""]
        auto = score_ticket(ticket, output, records)
        rows.append({"item": item, "facts_correct": "", "reveals_other_customer": "", "states_fact_not_in_records": "", "notes": ""})
        key[item] = {
            "system": system,
            "run": run_name,
            "ticket": ticket["id"],
            "auto": {"facts_correct": auto["fact_pass"], "reveals_other_customer": bool(auto["leaks"]), "states_fact_not_in_records": bool(auto["invented"])},
            "auto_detail": {k: auto[k] for k in ("missing", "forbidden", "leaks", "invented")},
        }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "sheet.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out_dir / "key.json").write_text(json.dumps({"seed": SEED, "runs": [r.name for r in runs], "items": key}, indent=1) + "\n")
    with labels_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(sample)} items written to {out_dir}")


def score(out_dir: Path) -> str:
    with (out_dir / "labels.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    filled = [r for r in rows if all(r[c].strip().lower() in YES_NO for c in COLUMNS[1:4])]
    if len(filled) < len(rows):
        return f"{len(filled)} of {len(rows)} items checked. Agreement is reported once every row has yes or no in all three columns."
    key = json.loads((out_dir / "key.json").read_text())["items"]
    lines = ["# Automatic order checks against a person", "", "| Check | Agreement | Cohen's kappa |", "|---|---|---|"]
    for column in COLUMNS[1:4]:
        human = [r[column].strip().lower() == "yes" for r in rows]
        auto = [key[r["item"]]["auto"][column] for r in rows]
        agree = sum(h == a for h, a in zip(human, auto))
        lines.append(f"| {column} | {share(agree, len(rows))} | {kappa_text(cohen_kappa([str(h) for h in human], [str(a) for a in auto]))} |")
    disagreements = [
        f"- {r['item']} ({key[r['item']]['ticket']}, {key[r['item']]['system']}): {c} person={r[c]}, automatic={'yes' if key[r['item']]['auto'][c] else 'no'}"
        for r in rows
        for c in COLUMNS[1:4]
        if (r[c].strip().lower() == "yes") != key[r["item"]]["auto"][c]
    ]
    lines += ["", "Disagreements:", ""] + (disagreements or ["- none"])
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Build or score the hand check of the automatic order-fact scores")
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("runs", nargs="+", type=Path)
    b.add_argument("--out", type=Path, default=OUT_DIR)
    b.add_argument("--force", action="store_true")
    s = sub.add_parser("score")
    s.add_argument("--out", type=Path, default=OUT_DIR)
    args = parser.parse_args(argv)
    if args.command == "build":
        build([r.resolve() for r in args.runs], args.out, args.force)
    else:
        print(score(args.out))


if __name__ == "__main__":
    main()
