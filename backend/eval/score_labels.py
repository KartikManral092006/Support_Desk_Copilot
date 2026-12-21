import argparse
import csv
import json
import sys
from collections import Counter
from math import comb, sqrt
from pathlib import Path

from app.config import REPO_ROOT
from eval.make_failure_sheet import OUT_DIR as FAILURES_DIR
from eval.make_label_sheet import OUT_DIR as GROUNDEDNESS_DIR
from eval.run_eval import read_outputs

LABELS = ("fully", "partly", "unsupported")
CATEGORIES = (
    "wrong triage", "missed retrieval", "over-escalation", "unsupported claim",
    "reviewer missed it", "invalid output", "label issue",
)
SYSTEM_NAMES = {"baseline": "Baseline", "multi_agent": "Multi-agent", "multi_agent_no_reviewer": "Multi-agent without reviewer"}


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Score the groundedness labels and failure categories")
    parser.add_argument("--groundedness", type=Path, default=GROUNDEDNESS_DIR)
    parser.add_argument("--failures", type=Path, default=FAILURES_DIR)
    parser.add_argument("--out", type=Path, help="also save the report as markdown")
    return parser.parse_args(argv)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    if n == 0:
        return None
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def mcnemar_exact(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / 2**n)


def cohen_kappa(first: list[str], second: list[str]) -> float | None:
    n = len(first)
    if n == 0:
        return None
    observed = sum(a == b for a, b in zip(first, second)) / n
    count_a, count_b = Counter(first), Counter(second)
    expected = sum(count_a[k] * count_b[k] for k in set(first) | set(second)) / (n * n)
    if expected == 1:
        return None
    return (observed - expected) / (1 - expected)


def kappa_text(kappa: float | None) -> str:
    return "undefined (one label only)" if kappa is None else f"{kappa:.2f}"


def share(k: int, n: int) -> str:
    if n == 0:
        return "n/a"
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {k / n:.2f} ({lo:.2f}–{hi:.2f})"


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return [{k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]


def label_problems(rows: list[dict[str, str]], name: str) -> list[str]:
    return [f"{name} {r['item']}: label {r['label']!r} is not one of {', '.join(LABELS)}" for r in rows if r["label"] and r["label"] not in LABELS]


def score_groundedness(folder: Path) -> tuple[list[str], list[str]]:
    report, problems = ["## Groundedness", ""], []
    labels = read_rows(folder / "labels.csv")
    second = read_rows(folder / "labels_second.csv") if (folder / "labels_second.csv").exists() else []
    problems += label_problems(labels, "labels.csv") + label_problems(second, "labels_second.csv")
    done = [r for r in labels if r["label"]]
    if len(done) < len(labels):
        report += [
            f"{len(done)} of {len(labels)} items labelled. Groundedness is scored once every row of labels.csv has a label, "
            "because the scores would show which system wrote which reply.",
            "",
        ]
        return report, problems
    if problems:
        return report + ["Fix the labels listed below before scoring.", ""], problems

    key = json.loads((folder / "key.json").read_text())
    sample = json.loads((folder / "sample.json").read_text())
    by_item = {r["item"]: r for r in labels}
    per_system: dict[str, dict[str, str]] = {}
    for item, entry in key.items():
        for system in entry["systems"]:
            per_system.setdefault(system, {})[entry["ticket_id"]] = by_item[item]["label"]

    report += [
        f"{len(labels)} replies to {len(sample['sampled_tickets'])} test tickets, labelled blind. Shares with 95% Wilson intervals.",
        "",
        "| System | Fully supported | Partly supported | Unsupported | At least one unsupported claim |",
        "|---|---|---|---|---|",
    ]
    for system, by_ticket in per_system.items():
        counts, n = Counter(by_ticket.values()), len(by_ticket)
        report.append(
            f"| {SYSTEM_NAMES.get(system, system)} | {share(counts['fully'], n)} | {share(counts['partly'], n)} | "
            f"{share(counts['unsupported'], n)} | {share(counts['partly'] + counts['unsupported'], n)} |"
        )
    shared = [s for s in per_system if s != "baseline" and per_system[s] == per_system.get("multi_agent")]
    if len(shared) > 1:
        report += ["", "The two multi-agent systems wrote identical replies for every sampled ticket, so their rows are the same items."]
    no_claims = sum(1 for r in labels if r["label"] == "fully" and "no claims" in r["notes"].lower())
    if no_claims:
        report += ["", f"{no_claims} replies labelled fully supported make no factual claims."]

    if "baseline" in per_system and "multi_agent" in per_system:
        tickets = sorted(set(per_system["baseline"]) & set(per_system["multi_agent"]))
        base_only = sum(1 for t in tickets if per_system["baseline"][t] == "fully" and per_system["multi_agent"][t] != "fully")
        multi_only = sum(1 for t in tickets if per_system["multi_agent"][t] == "fully" and per_system["baseline"][t] != "fully")
        report += [
            "",
            f"Paired by ticket ({len(tickets)} tickets): the baseline reply is fully supported and the multi-agent one is not on "
            f"{base_only}; the reverse on {multi_only}. Exact McNemar p = {mcnemar_exact(base_only, multi_only):.3f}.",
        ]

    if "multi_agent" in per_system:
        run_dir = REPO_ROOT / sample["runs"]["multi_agent"]
        flagged = {o.ticket_id: bool(o.flagged_claims) for o in read_outputs(run_dir / "outputs.jsonl")}
        cells = Counter((per_system["multi_agent"][t] != "fully", flagged[t]) for t in per_system["multi_agent"])
        tp, fp, fn, tn = cells[(True, True)], cells[(False, True)], cells[(True, False)], cells[(False, False)]
        report += [
            "",
            "### Reviewer flags against the labels",
            "",
            "A reply counts as having an unsupported claim if it is labelled partly supported or unsupported. "
            "A flag counts if the full pipeline kept at least one flag on that draft.",
            "",
            "| | Flagged | Not flagged |",
            "|---|---|---|",
            f"| Has an unsupported claim | {tp} | {fn} |",
            f"| Fully supported | {fp} | {tn} |",
            "",
            f"Flag recall (unsupported replies that were flagged): {share(tp, tp + fn)}",
            "",
            f"Flag precision (flagged replies that have an unsupported claim): {share(tp, tp + fp)}",
            "",
            "This is per draft. Whether a flag names the same claim as the labeller has to be checked by hand.",
        ]

    pairs = [(by_item[r["item"]]["label"], r["label"]) for r in second if r["label"] and r["item"] in by_item]
    report += ["", "### Agreement with the second labeller", ""]
    if not pairs:
        report += ["labels_second.csv has no labels yet.", ""]
        return report, problems
    first, other = [a for a, _ in pairs], [b for _, b in pairs]
    agree = sum(a == b for a, b in pairs)
    kappa3 = cohen_kappa(first, other)
    kappa2 = cohen_kappa([a == "fully" for a in first], [b == "fully" for b in other])
    report += [
        f"{len(pairs)} of {len(second)} items labelled by both. Same label on {agree} ({agree / len(pairs):.0%}).",
        "",
        f"Cohen's kappa, three labels: {kappa_text(kappa3)}. Fully supported or not: {kappa_text(kappa2)}.",
        "",
    ]
    return report, problems


def score_failures(folder: Path) -> tuple[list[str], list[str]]:
    rows = read_rows(folder / "failures.csv")
    problems = [
        f"failures.csv {r['ticket']} {r['system']}: category {r['category']!r} is not one of {', '.join(CATEGORIES)}"
        for r in rows if r["category"] and r["category"] not in CATEGORIES
    ]
    done = [r for r in rows if r["category"] in CATEGORIES]
    report = ["## Failure categories", "", f"{len(done)} of {len(rows)} routing failures categorised."]
    if not done:
        return report + [""], problems
    systems = list(dict.fromkeys(r["system"] for r in rows))
    counts = Counter((r["system"], r["error"], r["category"]) for r in done)
    report += [
        "",
        "| Error | Category | " + " | ".join(SYSTEM_NAMES.get(s, s) for s in systems) + " |",
        "|---|---|" + "---|" * len(systems),
    ]
    for error in ("missed", "false alarm"):
        for category in CATEGORIES:
            values = [counts[(s, error, category)] for s in systems]
            if any(values):
                report.append(f"| {error} | {category} | " + " | ".join(map(str, values)) + " |")
    totals = [sum(1 for r in done if r["system"] == s) for s in systems]
    report.append("| | categorised | " + " | ".join(map(str, totals)) + " |")
    kept = sum(r["category"] == r["suggested"] for r in done)
    report += ["", f"The suggested category was kept for {kept} of {len(done)}.", ""]
    return report, problems


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    report, problems = ["# Labelling results", ""], []
    for scorer, folder in ((score_groundedness, args.groundedness), (score_failures, args.failures)):
        section, found = scorer(folder.resolve())
        report += section
        problems += found
    text = "\n".join(report).rstrip() + "\n"
    print(text)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    if problems:
        sys.exit("\n".join(["Problems to fix:", *problems]))


if __name__ == "__main__":
    main()
