import re
from functools import lru_cache
from pathlib import Path

from app.schemas import RetrievedPassage

PROMPT_DIR = Path(__file__).resolve().parent / "prompts"
_TICKET_TAG = re.compile(r"<\s*/?\s*ticket\s*>", flags=re.IGNORECASE)
_INCLUDE = re.compile(r"\{\{(\w+)\}\}")


def _expand(name: str, seen: tuple[str, ...]) -> str:
    if name in seen:
        raise ValueError(f"prompt include cycle: {' -> '.join(seen + (name,))}")
    text = (PROMPT_DIR / f"{name}.md").read_text(encoding="utf-8")
    return _INCLUDE.sub(lambda m: _expand(m.group(1), seen + (name,)).strip(), text)


@lru_cache
def load_prompt(name: str) -> str:
    return _expand(name, ()).strip()


def format_ticket(subject: str, body: str) -> str:
    subject = _TICKET_TAG.sub("", subject)
    body = _TICKET_TAG.sub("", body)
    return f"<ticket>\nSubject: {subject}\n\n{body}\n</ticket>"


def format_passages(passages: list[RetrievedPassage]) -> str:
    if not passages:
        return "Help passages: none found."
    blocks = [f"[{p.chunk_id}]\n{p.text}" for p in passages]
    return "Help passages:\n\n" + "\n\n".join(blocks)
