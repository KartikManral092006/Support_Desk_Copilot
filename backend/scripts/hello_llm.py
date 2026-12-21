import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import litellm

from app.config import get_config


def main() -> None:
    cfg = get_config()["model"]
    kwargs = {}
    if cfg["chat"].startswith("ollama"):
        kwargs["api_base"] = cfg["ollama_base_url"]

    start = time.perf_counter()
    response = litellm.completion(
        model=cfg["chat"],
        messages=[{"role": "user", "content": "Reply with one short sentence: what is a support ticket?"}],
        temperature=cfg["temperature"],
        timeout=cfg["request_timeout_s"],
        **kwargs,
    )
    elapsed = time.perf_counter() - start

    print(f"model:   {cfg['chat']}")
    print(f"reply:   {response.choices[0].message.content.strip()}")
    print(f"latency: {elapsed:.1f}s  tokens: {response.usage.prompt_tokens} in / {response.usage.completion_tokens} out")


if __name__ == "__main__":
    main()
