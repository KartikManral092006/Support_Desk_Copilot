import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_config, repo_path
from app.llm import call_structured
from app.schemas import TriageResult


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    cfg = get_config()
    tickets = [json.loads(l) for l in repo_path(cfg["paths"]["tickets_dev"]).read_text().splitlines() if l.strip()][:n]
    valid_first = valid = 0
    for t in tickets:
        messages = [
            {"role": "system", "content": "Classify the support ticket. Reply with JSON only."},
            {"role": "user", "content": f"Subject: {t['subject']}\n\n{t['body']}"},
        ]
        result, step = call_structured(messages, TriageResult, agent="smoke-test")
        valid_first += step.valid_first_try
        valid += step.valid
        got = f"{result.category}/{result.urgency}" if result else "INVALID"
        print(f"{t['id']}  gold={t['category']}/{t['urgency']:6s} got={got:18s} {step.latency_ms} ms  "
              f"{step.prompt_tokens}+{step.completion_tokens} tok")
    print(f"\nvalid first try {valid_first}/{len(tickets)}, valid after retry {valid}/{len(tickets)}")


if __name__ == "__main__":
    main()
