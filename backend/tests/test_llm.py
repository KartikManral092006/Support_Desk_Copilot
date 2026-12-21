from types import SimpleNamespace

import pytest

from app.llm import call_structured, missing_key, model_problem
from app.schemas import TriageResult

VALID = '{"category": "returns", "urgency": "medium", "summary": "Refund missing", "needs_human": false}'
INVALID = '{"category": "weather", "urgency": "medium", "summary": "x", "needs_human": false}'
MESSAGES = [{"role": "user", "content": "ticket text"}]


class FakeCompletion:
    def __init__(self, *replies: str):
        self.replies = list(replies)
        self.calls: list[dict] = []

    def __call__(self, **kwargs):
        self.calls.append({**kwargs, "messages": list(kwargs["messages"])})
        content = self.replies.pop(0)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
            usage=SimpleNamespace(prompt_tokens=100, completion_tokens=20),
        )


def test_valid_first_try():
    fake = FakeCompletion(VALID)
    result, step = call_structured(MESSAGES, TriageResult, agent="triage", completion_fn=fake)
    assert result == TriageResult.model_validate_json(VALID)
    assert step.valid_first_try and step.valid
    assert len(fake.calls) == 1
    assert (step.prompt_tokens, step.completion_tokens) == (100, 20)
    assert step.cost_usd == 0.0


def test_schema_is_sent_as_json_schema_response_format():
    fake = FakeCompletion(VALID)
    call_structured(MESSAGES, TriageResult, agent="triage", completion_fn=fake)
    fmt = fake.calls[0]["response_format"]
    assert fmt["type"] == "json_schema"
    assert fmt["json_schema"]["schema"] == TriageResult.model_json_schema()
    assert fake.calls[0]["temperature"] == 0


def test_invalid_then_valid_retries_once_with_error_feedback():
    fake = FakeCompletion(INVALID, VALID)
    result, step = call_structured(MESSAGES, TriageResult, agent="triage", completion_fn=fake)
    assert result is not None and result.category == "returns"
    assert not step.valid_first_try and step.valid
    retry_messages = fake.calls[1]["messages"]
    assert retry_messages[-2] == {"role": "assistant", "content": INVALID}
    assert "category" in retry_messages[-1]["content"]
    assert step.prompt_tokens == 200
    assert [a.error is None for a in step.attempts] == [False, True]


def test_invalid_twice_returns_none_and_logs_both_attempts():
    fake = FakeCompletion("not json at all", INVALID)
    result, step = call_structured(MESSAGES, TriageResult, agent="triage", completion_fn=fake)
    assert result is None
    assert not step.valid and step.output is None
    assert [a.raw for a in step.attempts] == ["not json at all", INVALID]
    assert len(fake.calls) == 2


def test_caller_messages_are_not_mutated():
    messages = list(MESSAGES)
    call_structured(messages, TriageResult, agent="triage", completion_fn=FakeCompletion(INVALID, VALID))
    assert messages == MESSAGES


def test_code_fenced_json_is_accepted():
    fake = FakeCompletion(f"```json\n{VALID}\n```")
    result, step = call_structured(MESSAGES, TriageResult, agent="triage", completion_fn=fake)
    assert result is not None and step.valid_first_try


def test_transport_error_is_raised_not_retried():
    calls = []

    def down(**kwargs):
        calls.append(kwargs)
        raise ConnectionError("Ollama not running")

    with pytest.raises(ConnectionError):
        call_structured(MESSAGES, TriageResult, agent="triage", completion_fn=down)
    assert len(calls) == 1


@pytest.mark.parametrize("chat", ["ollama_chat/qwen2.5:3b", "openai/gpt-4o-mini", "anthropic/claude-haiku-5-5"])
def test_supported_model_strings(chat):
    assert model_problem(chat) is None


@pytest.mark.parametrize("chat, expected", [
    ("ollama/qwen2.5:3b", "use ollama_chat/qwen2.5:3b"),
    ("qwen2.5:3b", "provider/name"),
    ("/qwen2.5:3b", "provider/name"),
    ("ollama_chat/", "provider/name"),
    ("someprovider/model", "unsupported provider 'someprovider'"),
])
def test_unsupported_model_strings(chat, expected):
    assert expected in model_problem(chat)


def test_missing_key_names_the_env_var_only_for_paid_providers_without_a_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    assert missing_key("openai/gpt-4o-mini") == "OPENAI_API_KEY"
    assert missing_key("anthropic/claude-haiku-5-5") is None
    assert missing_key("ollama_chat/qwen2.5:3b") is None
