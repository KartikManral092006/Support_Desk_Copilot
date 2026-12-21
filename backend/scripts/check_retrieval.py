"""Phase 1 check: run plain vector search for dev tickets and print what comes back.

Run from backend/ after ingest:  python scripts/check_retrieval.py [n_tickets]

Uses the DEV set only. Read the printed chunks yourself: the hit-rate number is a
summary, but the point of this step is to see whether the passages make sense.
The query here is the raw subject + body (no LLM rewrite yet; that comes in Phase 3).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_config, repo_path  # noqa: E402
from app.kb.store import search  # noqa: E402


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    cfg = get_config()
    k = cfg["pipeline"]["retrieval_top_k"]
    path = repo_path(cfg["paths"]["tickets_dev"])
    tickets = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    answerable = [t for t in tickets if t["gold_doc_ids"]][:n]

    hits = 0
    for t in answerable:
        passages = search(f"{t['subject']}\n{t['body']}", k=k)
        hit = any(p.doc_id in t["gold_doc_ids"] for p in passages)
        hits += hit
        print(f"\n{'HIT ' if hit else 'MISS'} {t['id']} gold={t['gold_doc_ids']}")
        print(f"  ticket: {t['subject']} | {t['body'][:140]}")
        for p in passages:
            snippet = p.text.replace("\n", " ")[:110]
            print(f"  {p.score:.3f} {p.chunk_id:32s} {snippet}")

    print(f"\nHit rate@{k} on {len(answerable)} dev tickets with gold docs: {hits}/{len(answerable)}")


if __name__ == "__main__":
    main()
