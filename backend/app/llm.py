"""LiteLLM wrapper (Phase 2).

TODO: one function, roughly
    call_structured(messages, schema: type[BaseModel], *, agent: str) -> (result | None, StepRecord)
that:
1. calls litellm.completion with the model and temperature from config.yaml,
   asking for JSON that matches `schema` (check LiteLLM docs for the current
   structured-output / response_format option for Ollama),
2. validates the reply with schema.model_validate_json(...),
3. on failure, retries ONCE with the validation error appended to the messages,
4. records latency_ms, prompt/completion tokens, and whether it was valid on the first try,
5. returns None on the second failure so the caller can escalate.
Unit-test the retry logic with a mocked completion function (no model needed).
"""
