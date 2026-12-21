import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.baseline import run_baseline
from app.config import get_config, repo_path


def main() -> None:
    ids = set(sys.argv[1:])
    path = repo_path(get_config()["paths"]["tickets_dev"])
    tickets = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    if ids:
        tickets = [t for t in tickets if t["id"] in ids]
    tally = {"category_ok": 0, "tp": 0, "fp": 0, "fn": 0, "tn": 0}
    for t in tickets:
        out = run_baseline(t)
        tally["category_ok"] += out.category == t["category"]
        key = ("t" if out.escalated == t["should_escalate"] else "f") + ("p" if out.escalated else "n")
        tally[key] += 1
        step = out.steps[0]
        retrieved = {p.chunk_id for p in out.passages}
        bad_cites = [c for c in out.cited_chunk_ids if c not in retrieved]
        print(f"\n{t['id']} [{t['type']}] gold={t['category']}/{t['urgency']} escalate={t['should_escalate']}")
        print(f"  got={out.category}/{out.urgency} escalated={out.escalated} ({out.escalation_reason})  "
              f"{step.latency_ms} ms, valid first try={step.valid_first_try}")
        print(f"  ticket: {t['body'][:150]}")
        print(f"  reply:  {out.reply}")
        print(f"  cites:  {out.cited_chunk_ids}" + (f"  NOT RETRIEVED: {bad_cites}" if bad_cites else ""))
    print(f"\ncategory {tally['category_ok']}/{len(tickets)}  escalation tp={tally['tp']} fp={tally['fp']} fn={tally['fn']} tn={tally['tn']}")


if __name__ == "__main__":
    main()
