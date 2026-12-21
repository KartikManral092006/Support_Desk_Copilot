import httpx
import pytest

from app import ollama
from app.ollama import ollama_problem


def unreachable():
    raise httpx.ConnectError("connection refused")


def test_unreachable_ollama_is_reported_with_its_address(monkeypatch):
    monkeypatch.setattr(ollama, "ollama_models", unreachable)
    assert "Ollama is not reachable at http" in ollama_problem("ollama_chat/qwen2.5:3b", "nomic-embed-text")


@pytest.mark.parametrize("chat, available, expected", [
    ("ollama_chat/qwen2.5:3b", {"qwen2.5:3b", "nomic-embed-text:latest"}, None),
    ("openai/gpt-4o-mini", {"nomic-embed-text:latest"}, None),
    ("ollama_chat/qwen2.5:3b", {"qwen2.5:3b"}, "not pulled in Ollama: nomic-embed-text; run: ollama pull nomic-embed-text"),
    ("ollama_chat/llama3.2:3b", set(), "not pulled in Ollama: nomic-embed-text, llama3.2:3b; run: ollama pull nomic-embed-text && ollama pull llama3.2:3b"),
    ("openai/gpt-4o-mini", {"qwen2.5:3b"}, "not pulled in Ollama: nomic-embed-text; run: ollama pull nomic-embed-text"),
])
def test_needed_models_are_checked(monkeypatch, chat, available, expected):
    monkeypatch.setattr(ollama, "ollama_models", lambda: available)
    assert ollama_problem(chat, "nomic-embed-text") == expected
