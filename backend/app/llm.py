from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Callable, TypeVar

import litellm
from pydantic import BaseModel, ValidationError

from app.config import get_config
from app.schemas import Attempt, StepRecord

T = TypeVar("T", bound=BaseModel)
CompletionFn = Callable[..., Any]
LOCAL_PROVIDER = "ollama_chat"
PAID_PROVIDERS = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}


def model_problem(chat: str) -> str | None:
    provider, _, name = chat.partition("/")
    if not provider or not name:
        return "model must look like provider/name, e.g. ollama_chat/qwen2.5:3b"
    if provider == "ollama":
        return f"use ollama_chat/{name}; the pipeline has only been tested through Ollama's chat endpoint"
    if provider != LOCAL_PROVIDER and provider not in PAID_PROVIDERS:
        return f"unsupported provider {provider!r}; use ollama_chat, openai or anthropic"
    return None


def missing_key(chat: str) -> str | None:
    env_var = PAID_PROVIDERS.get(chat.partition("/")[0])
    return env_var if env_var and not os.getenv(env_var) else None


def _json_schema_format(schema: type[BaseModel]) -> dict[str, Any]:
    return {"type": "json_schema", "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema()}}


def _strip_code_fence(text: str) -> str:
    match = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", text, flags=re.DOTALL)
    return match.group(1) if match else text


def _cost(response: Any, model: str) -> float:
    if model.startswith("ollama"):
        return 0.0
    try:
        return float(litellm.completion_cost(completion_response=response))
    except Exception:
        return 0.0


def call_structured(
    messages: list[dict[str, str]],
    schema: type[T],
    *,
    agent: str,
    completion_fn: CompletionFn | None = None,
) -> tuple[T | None, StepRecord]:
    cfg = get_config()["model"]
    completion_fn = completion_fn or litellm.completion
    kwargs: dict[str, Any] = {
        "model": cfg["chat"],
        "temperature": cfg["temperature"],
        "timeout": cfg["request_timeout_s"],
        "response_format": _json_schema_format(schema),
    }
    if cfg["chat"].startswith("ollama"):
        kwargs["api_base"] = cfg["ollama_base_url"]

    conversation = list(messages)
    attempts: list[Attempt] = []
    result: T | None = None
    latency_ms = prompt_tokens = completion_tokens = 0
    cost = 0.0

    for attempt_no in range(2):
        start = time.perf_counter()
        response = completion_fn(messages=conversation, **kwargs)
        latency_ms += round((time.perf_counter() - start) * 1000)

        usage = getattr(response, "usage", None)
        prompt_tokens += getattr(usage, "prompt_tokens", 0) or 0
        completion_tokens += getattr(usage, "completion_tokens", 0) or 0
        cost += _cost(response, cfg["chat"])

        raw = response.choices[0].message.content or ""
        try:
            result = schema.model_validate_json(_strip_code_fence(raw))
            attempts.append(Attempt(raw=raw))
            break
        except ValidationError as exc:
            error = exc.errors(include_url=False, include_input=False)
            attempts.append(Attempt(raw=raw, error=json.dumps(error)))
            if attempt_no == 0:
                conversation += [
                    {"role": "assistant", "content": raw},
                    {
                        "role": "user",
                        "content": (
                            "Your reply did not match the required JSON schema. Errors:\n"
                            f"{json.dumps(error, indent=1)}\n"
                            "Reply again with only the corrected JSON object."
                        ),
                    },
                ]

    record = StepRecord(
        agent=agent,
        model=cfg["chat"],
        input_messages=messages,
        output=result.model_dump() if result else None,
        valid_first_try=attempts[0].error is None,
        valid=result is not None,
        attempts=attempts,
        latency_ms=latency_ms,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        cost_usd=cost,
    )
    return result, record
