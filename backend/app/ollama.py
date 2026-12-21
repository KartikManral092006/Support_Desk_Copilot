from typing import Any

import httpx

from app.config import get_config
from app.llm import LOCAL_PROVIDER


def ollama_model_details() -> list[dict[str, Any]]:
    base_url = get_config()["model"]["ollama_base_url"]
    response = httpx.get(f"{base_url}/api/tags", timeout=2)
    response.raise_for_status()
    return response.json().get("models", [])


def ollama_models() -> set[str]:
    return {m["name"] for m in ollama_model_details()}


def is_pulled(name: str, available: set[str]) -> bool:
    return name in available or f"{name}:latest" in available


def ollama_problem(chat: str, embedding: str) -> str | None:
    try:
        available = ollama_models()
    except httpx.HTTPError:
        return f"Ollama is not reachable at {get_config()['model']['ollama_base_url']}; start it (e.g. ollama serve) and try again"
    needed = [embedding]
    provider, _, name = chat.partition("/")
    if provider == LOCAL_PROVIDER:
        needed.append(name)
    missing = [n for n in needed if not is_pulled(n, available)]
    if missing:
        return f"not pulled in Ollama: {', '.join(missing)}; run: " + " && ".join(f"ollama pull {n}" for n in missing)
    return None
