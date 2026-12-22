import argparse
import json
from pathlib import Path
from typing import Any

from app.schemas import RunOutput
from eval.run_eval import load_tickets, read_outputs
from eval.score_labels import mcnemar_exact, wilson


def load_run(folder: Path) -> tuple[dict[str, Any], dict[str, RunOutput]]:
    meta = json.loads((folder / "run.json").read_text())
    return meta, {o.ticket_id: o for o in read_outputs(folder / "outputs.jsonl")}


def fraction(k: int, n: int) -> str:
    if not n:
        return "n/a"
    low, high = wilson(k, n)
    return f"{k}/{n} = {k / n:.2f} ({low:.2f}-{high:.2f})"


def paired(a: dict[str, bool], b: dict[str, bool]) -> tuple[int, int, float]:
    only_a = sum(1 for t in a if a[t] and not b[t])
    only_b = sum(1 for t in a if b[t] and not a[t])
    return only_a, only_b, mcnemar_exact(only_a, only_b)


def compare(run_a: Path, run_b: Path) -> str:
    meta_a, out_a = load_run(run_a)
    meta_b, out_b = load_run(run_b)
    if meta_a["split"] != meta_b["split"]:
        raise SystemExit("the two runs are on different splits")
    shared = [t for t in meta_a["ticket_ids"] if t in out_a and t in out_b]
    tickets = {t["id"]: t for t in load_tickets(meta_a["split"]) if t["id"] in set(shared)}
    ids = [t for t in shared if t in tickets]
    name_a, name_b = meta_a["system"], meta_b["system"]
    if name_a == name_b:
        name_a, name_b = run_a.name, run_b.name

    def subset(rule) -> list[str]:
        return [t for t in ids if rule(tickets[t])]

    groups = [
        ("Should-escalate tickets escalated", subset(lambda t: t["should_escalate"]), lambda o, t: o.escalated),
        ("Answerable tickets escalated", subset(lambda t: t.get("type") == "answerable"), lambda o, t: o.escalated),
        ("Tickets that should be answered, escalated", subset(lambda t: not t["should_escalate"]), lambda o, t: o.escalated),
        ("Category correct", ids, lambda o, t: o.category == t["category"]),
        ("Urgency correct", ids, lambda o, t: o.urgency == t["urgency"]),
    ]
    lines = [
        f"# {name_a} against {name_b} ({meta_a['split']})",
        "",
        f"Runs: `{run_a.name}` (commit {meta_a.get('git_commit')}) and `{run_b.name}` (commit {meta_b.get('git_commit')}), "
        f"{len(ids)} shared tickets. Intervals are 95% Wilson intervals; p is the exact McNemar test on the same tickets.",
        "",
        f"| Measure | {name_a} | {name_b} | Only {name_a} | Only {name_b} | p |",
        "|---|---|---|---|---|---|",
    ]
    for label, group, rule in groups:
        a = {t: rule(out_a[t], tickets[t]) for t in group}
        b = {t: rule(out_b[t], tickets[t]) for t in group}
        only_a, only_b, p = paired(a, b)
        lines.append(
            f"| {label} | {fraction(sum(a.values()), len(group))} | {fraction(sum(b.values()), len(group))} "
            f"| {only_a} | {only_b} | {p:.3f} |"
        )
    fields = [
        ("escalation decision", lambda o: o.escalated),
        ("escalation reason", lambda o: o.escalation_reason),
        ("category", lambda o: o.category),
        ("urgency", lambda o: o.urgency),
        ("reply text", lambda o: (o.reply or "").strip()),
        ("cited passages", lambda o: sorted(o.cited_chunk_ids)),
    ]
    lines += ["", "Tickets where the two runs differ:", "", "| Output | Tickets that differ | Which |", "|---|---|---|"]
    for label, get in fields:
        differ = [t for t in ids if get(out_a[t]) != get(out_b[t])]
        shown = ", ".join(differ[:12]) + (" …" if len(differ) > 12 else "")
        lines.append(f"| {label} | {len(differ)} of {len(ids)} | {shown or 'none'} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Compare two saved runs on the same tickets.")
    parser.add_argument("run_a", type=Path)
    parser.add_argument("run_b", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = compare(args.run_a, args.run_b)
    if args.out:
        args.out.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
