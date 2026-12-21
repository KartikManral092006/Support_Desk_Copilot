"""Split the labelled tickets ONCE into dev (30) and test (120), then freeze.

Run from backend/:  python scripts/split_tickets.py path/to/tickets_all.jsonl

Stratified by ticket type (answerable / unanswerable / hard) so both splits have the
same mix: 20/6/4 in dev, 80/24/16 in test. Fixed seed, so the split is reproducible.
Refuses to overwrite existing split files: re-splitting after you have looked at results
is a form of leakage (PROJECT_PLAN.md Section 5.4).
"""

import json
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_config, repo_path  # noqa: E402

SEED = 42
DEV_PER_TYPE = {"answerable": 20, "unanswerable": 6, "hard": 4}


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    paths = get_config()["paths"]
    dev_path, test_path = repo_path(paths["tickets_dev"]), repo_path(paths["tickets_test"])
    if dev_path.exists() or test_path.exists():
        raise SystemExit("Split files already exist. The split is frozen; delete them by hand only if you have run NOTHING on them.")

    tickets = [json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines() if line.strip()]
    by_type: dict[str, list[dict]] = defaultdict(list)
    for t in tickets:
        by_type[t["type"]].append(t)

    rng = random.Random(SEED)
    dev, test = [], []
    for ticket_type, group in sorted(by_type.items()):
        group = sorted(group, key=lambda t: t["id"])
        rng.shuffle(group)
        n_dev = DEV_PER_TYPE[ticket_type]
        dev += group[:n_dev]
        test += group[n_dev:]

    for path, rows in ((dev_path, dev), (test_path, test)):
        rows.sort(key=lambda t: t["id"])
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print(f"{path.name}: {len(rows)} tickets")


if __name__ == "__main__":
    main()
