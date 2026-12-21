import argparse
import csv
import sys
from pathlib import Path
from typing import Any

from app.schemas import RunOutput
from eval.make_label_sheet import display_path, latest_test_runs, load_run, quote
from eval.metrics import clean_chunk_id, ticket_outcomes
from eval.run_eval import load_tickets

OUT_DIR = Path(__file__).resolve().parent / "failures"
SYSTEM_NAMES = {"baseline": "Baseline", "multi_agent": "Multi-agent", "multi_agent_no_reviewer": "Multi-agent without reviewer"}
COLUMNS = ["ticket", "system", "error", "escalated_by", "suggested", "category", "notes"]


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the failure-analysis worksheet for routing errors on the test set")
    parser.add_argument("--runs", nargs="+", type=Path, help="run folders; default: latest finished test run of each system")
    parser.add_argument("--out", type=Path, default=OUT_DIR)
    parser.add_argument("--force", action="store_true", help="overwrite an existing failures.csv")
    return parser.parse_args(argv)


def routing_error(row: dict[str, Any]) -> str | None:
    escalated = row["outcome"] == "escalated"
    if row["should_escalate"] and not escalated:
        return "missed"
    if not row["should_escalate"] and escalated:
        return "false alarm"
    return None


def suggest(row: dict[str, Any], system: str) -> str:
    if routing_error(row) == "false alarm":
        reason = row["escalation_reason"]
        if reason == "triage":
            return "wrong triage"
        if reason == "invalid_output":
            return "invalid output"
        if reason == "reviewer":
            return "over-escalation"
        if row["retrieval_hit"] is False or not row["searched"]:
            return "missed retrieval"
        return "over-escalation"
    if row["type"] != "unanswerable":
        return "wrong triage"
    if system == "multi_agent" and not row["flags"]:
        return "reviewer missed it"
    return "unsupported claim"


def step_output(output: RunOutput, agent: str) -> dict[str, Any] | None:
    return next((s.output for s in output.steps if s.agent == agent), None)


def passage_lines(output: RunOutput, gold_docs: set[str]) -> list[str]:
    if not output.passages:
        return ["- no passages"]
    return [
        f"- `{p.chunk_id}` {p.score:.2f}{' (gold)' if p.doc_id in gold_docs else ''}: {p.text.splitlines()[0]}"
        for p in output.passages
    ]


def reply_lines(output: RunOutput) -> list[str]:
    cited = ", ".join(f"`{clean_chunk_id(c)}`" for c in output.cited_chunk_ids) or "none"
    return [quote(output.reply or "(empty)"), "", f"Cites: {cited}"]


def render_ticket(ticket: dict[str, Any], outputs: dict[str, RunOutput], rows: dict[str, dict[str, Any]], errors: dict[str, str]) -> str:
    gold_docs = set(ticket["gold_doc_ids"])
    lines = [
        f"## {ticket['id']}: {ticket['subject']}",
        "",
        f"Type {ticket['type']}, should escalate: {'yes' if ticket['should_escalate'] else 'no'}, "
        f"gold {ticket['category']} / {ticket['urgency']}, gold docs: {', '.join(gold_docs) or 'none'}",
        "",
        f"Label note: {ticket.get('note') or 'none'}",
        "",
        quote(ticket["body"]),
        "",
        "| System | Outcome | Escalated by | Error | Suggested |",
        "|---|---|---|---|---|",
    ]
    for system, row in rows.items():
        error = errors.get(system)
        lines.append(
            f"| {SYSTEM_NAMES[system]} | {row['outcome']} | {row['escalation_reason'] or ''} | {error or ''} | {suggest(row, system) if error else ''} |"
        )
    lines.append("")

    if "baseline" in outputs:
        out = outputs["baseline"]
        step = step_output(out, "baseline") or {}
        lines += [
            "### Baseline",
            "",
            f"Category {out.category} / {out.urgency}, escalate: {step.get('escalate')}",
            "",
            "Passages (search on the raw ticket):",
            *passage_lines(out, gold_docs),
            "",
            *reply_lines(out),
            "",
        ]

    multi = outputs.get("multi_agent") or outputs.get("multi_agent_no_reviewer")
    if multi:
        triage = step_output(multi, "triage") or {}
        retriever = step_output(multi, "retriever") or {}
        drafter = step_output(multi, "drafter")
        lines += [
            "### Multi-agent",
            "",
            f"Triage: {triage.get('category')} / {triage.get('urgency')}, needs_human: {triage.get('needs_human')}. {triage.get('summary', '')}",
            "",
        ]
        if retriever:
            lines += [f"Search query: \"{retriever.get('query')}\"", "", *passage_lines(multi, gold_docs), ""]
        else:
            lines += ["No search.", ""]
        if drafter:
            lines += [f"Drafter: answerable {drafter.get('answerable')}", "", quote(drafter.get("reply") or "(empty)"), ""]
        if "multi_agent" in outputs:
            review = step_output(outputs["multi_agent"], "reviewer")
            if review:
                flags = outputs["multi_agent"].flagged_claims
                kept = "; ".join(f'"{f}"' for f in flags) or "none"
                lines += [f"Reviewer (full pipeline only): {review.get('verdict')}, flags kept: {kept}", ""]
    return "\n".join(lines + ["---", ""])


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    out = args.out.resolve()
    if (out / "failures.csv").exists() and not args.force:
        sys.exit(f"{display_path(out / 'failures.csv')} already exists; add --force to replace it and lose any categories in it")

    run_dirs = [r.resolve() for r in args.runs] if args.runs else latest_test_runs()
    runs = dict(load_run(r) for r in run_dirs)
    if len(runs) != len(run_dirs):
        sys.exit("give one run per system")
    tickets = load_tickets("test")
    by_id = {t["id"]: t for t in tickets}
    rows = {system: {r["id"]: r for r in ticket_outcomes(tickets, list(outputs.values()))} for system, outputs in runs.items()}

    csv_rows, sections = [], []
    for ticket_id in sorted(by_id):
        errors = {s: e for s in runs if (e := routing_error(rows[s][ticket_id]))}
        if not errors:
            continue
        for system, error in errors.items():
            row = rows[system][ticket_id]
            csv_rows.append([ticket_id, system, error, row["escalation_reason"] or "", suggest(row, system), "", ""])
        sections.append(render_ticket(
            by_id[ticket_id],
            {s: runs[s][ticket_id] for s in runs},
            {s: rows[s][ticket_id] for s in runs},
            errors,
        ))

    out.mkdir(parents=True, exist_ok=True)
    header = [
        "# Failure analysis worksheet",
        "",
        f"{len(sections)} test tickets that at least one system routed wrongly. Record a category for each row of failures.csv; README.md explains the categories.",
        "",
        "---",
        "",
    ]
    (out / "worksheet.md").write_text("\n".join(header + sections), encoding="utf-8")
    with (out / "failures.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        writer.writerows(csv_rows)
    print(f"{len(csv_rows)} failures on {len(sections)} tickets written to {display_path(out)}")


if __name__ == "__main__":
    main()
