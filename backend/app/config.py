"""Load config.yaml and .env once, so every module reads the same settings."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(REPO_ROOT / ".env")


@lru_cache
def get_config() -> dict[str, Any]:
    path = Path(os.getenv("COPILOT_CONFIG", REPO_ROOT / "config.yaml"))
    with path.open() as f:
        return yaml.safe_load(f)


def repo_path(relative: str) -> Path:
    """Resolve a path from config.yaml (written relative to the repo root)."""
    return REPO_ROOT / relative
