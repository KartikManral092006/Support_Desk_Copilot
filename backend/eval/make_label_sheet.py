import argparse
import csv
import json
import random
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from app.config import REPO_ROOT, get_config, repo_path
from app.schemas import RunOutput
from eval.metrics import clean_chunk_id
from eval.run_eval import load_tickets, previous_runs, read_outputs

SYSTEMS = ("baseline", "multi_agent", "multi_agent_no_reviewer")
CITATION_MARK = re.compile(r"\s*\[[A-Za-z0-9_.-]+#\d+\]")
LABEL_COLUMNS = ["item", "label", "unsupported_claims", "notes"]
OUT_DIR = Path(__file__).resolve().parent / "groundedness"


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the blinded groundedness labelling sheet from test runs")
    parser.add_argument("--runs", nargs="+", type=Path, help="run folders; default: latest finished test run of each system")
    parser.add_argument("--sample", type=int, default=50, help="tickets to sample")
    parser.add_argument("--second", type=int, default=15, help="items for a second labeller")
    parser.add_argument("--seed", type=int, default=20261221)
    parser.add_argument("--out", type=Path, default=OUT_DIR)
    parser.add_argument("--force", action="store_true", help="overwrite an existing labels.csv")
    return parser.parse_args(argv)


def latest_test_runs() -> list[Path]:
    results_dir = repo_path(get_config()["paths"]["eval_results_dir"])
    runs = []
    for system in SYSTEMS:
        finished = [r for r in previous_runs(results_dir, system, "test") if (r / "summary.json").exists()]
        if not finished:
            sys.exit(f"no finished test run of {system}")
        runs.append(finished[-1])
    return runs


def load_run(run_dir: Path) -> tuple[str, dict[str, RunOutput]]:
    meta = json.loads((run_dir / "run.json").read_text())
    if meta["split"] != "test":
        sys.exit(f"{run_dir} is a {meta['split']} run; groundedness is labelled on test")
    return meta["system"], {o.ticket_id: o for o in read_outputs(run_dir / "outputs.jsonl")}


def clean_reply(reply: str) -> str:
    return CITATION_MARK.sub("", reply).strip()


def build_items(runs: dict[str, dict[str, RunOutput]], ticket_ids: list[str]) -> list[dict[str, Any]]:
    items = []
    for ticket_id in ticket_ids:
        groups: dict[tuple[str, tuple[str, ...]], dict[str, Any]] = {}
        for system, outputs in runs.items():
            output = outputs[ticket_id]
            key = (output.reply, tuple(output.cited_chunk_ids))
            groups.setdefault(key, {"ticket_id": ticket_id, "systems": [], "output": output})["systems"].append(system)
        items.extend(groups.values())
    return items


def quote(text: str) -> str:
    return "\n".join(f"> {line}" if line else ">" for line in text.splitlines())


def render_item(item_id: str, ticket: dict[str, Any], output: RunOutput) -> str:
    lines = [f"## {item_id}", "", f"**Ticket:** {ticket['subject']}", "", quote(ticket["body"]), "", "**Reply**", "", quote(clean_reply(output.reply)), "", "**Cited passages**", ""]
    retrieved = {p.chunk_id: p.text for p in output.passages}
    cited = list(dict.fromkeys(clean_chunk_id(c) for c in output.cited_chunk_ids))
    if not cited:
        lines += ["_No citations._", ""]
    for chunk_id in cited:
        lines += [f"`{chunk_id}`", ""]
        if chunk_id in retrieved:
            lines += [quote(retrieved[chunk_id]), ""]
        else:
            lines += ["_This citation does not match any passage the system retrieved._", ""]
    return "\n".join(lines + ["---", ""])


def write_labels(path: Path, item_ids: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(LABEL_COLUMNS)
        writer.writerows([item_id, "", "", ""] for item_id in item_ids)


def display_path(path: Path) -> str:
    path = path.resolve()
    return str(path.relative_to(REPO_ROOT)) if path.is_relative_to(REPO_ROOT) else str(path)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    out = args.out.resolve()
    if (out / "labels.csv").exists() and not args.force:
        sys.exit(f"{display_path(out / 'labels.csv')} already exists; add --force to replace it and lose any labels in it")

    run_dirs = [r.resolve() for r in args.runs] if args.runs else latest_test_runs()
    runs = dict(load_run(r) for r in run_dirs)
    if len(runs) != len(run_dirs):
        sys.exit("give one run per system")
    tickets = {t["id"]: t for t in load_tickets("test")}
    eligible = sorted(i for i in tickets if all(i in outputs and not outputs[i].escalated for outputs in runs.values()))
    if len(eligible) < args.sample:
        sys.exit(f"only {len(eligible)} tickets were answered by every system; ask for --sample {len(eligible)} or fewer")

    rng = random.Random(args.seed)
    sampled = sorted(rng.sample(eligible, args.sample))
    items = build_items(runs, sampled)
    rng.shuffle(items)
    item_ids = [f"G{n:03d}" for n in range(1, len(items) + 1)]
    second = sorted(rng.sample(item_ids, min(args.second, len(items))))

    out.mkdir(parents=True, exist_ok=True)
    header = [
        "# Groundedness labelling sheet",
        "",
        f"{len(items)} replies to {len(sampled)} test tickets. Record a label for each item in labels.csv; README.md explains the labels.",
        "",
        "---",
        "",
    ]
    body = [render_item(item_id, tickets[item["ticket_id"]], item["output"]) for item_id, item in zip(item_ids, items)]
    (out / "sheet.md").write_text("\n".join(header + body), encoding="utf-8")
    write_labels(out / "labels.csv", item_ids)
    write_labels(out / "labels_second.csv", second)
    key = {item_id: {"ticket_id": item["ticket_id"], "systems": item["systems"]} for item_id, item in zip(item_ids, items)}
    (out / "key.json").write_text(json.dumps(key, indent=2) + "\n")
    sample = {
        "created": datetime.now().isoformat(timespec="seconds"),
        "seed": args.seed,
        "runs": {system: display_path(r) for system, r in zip(runs, run_dirs)},
        "eligible_tickets": len(eligible),
        "sampled_tickets": sampled,
        "items": len(items),
        "second_labeller_items": second,
    }
    (out / "sample.json").write_text(json.dumps(sample, indent=2) + "\n")
    print(f"{len(items)} items from {len(sampled)} of {len(eligible)} eligible tickets written to {display_path(out)}")


if __name__ == "__main__":
    main()
