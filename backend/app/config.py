from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(REPO_ROOT / ".env")


def read_config_file() -> dict[str, Any]:
    path = Path(os.getenv("COPILOT_CONFIG", REPO_ROOT / "config.yaml"))
    with path.open() as f:
        return yaml.safe_load(f)


@lru_cache
def get_config() -> dict[str, Any]:
    return read_config_file()


def repo_path(relative: str) -> Path:
    return REPO_ROOT / relative
