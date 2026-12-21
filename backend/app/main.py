"""FastAPI entry point. Run from backend/:  uvicorn app.main:app --reload"""

import httpx
from fastapi import FastAPI

from app.config import get_config

app = FastAPI(title="Support Desk Copilot")


@app.get("/api/health")
def health() -> dict:
    """Report whether the API is up and whether Ollama is reachable."""
    base_url = get_config()["model"]["ollama_base_url"]
    try:
        ollama_ok = httpx.get(f"{base_url}/api/tags", timeout=2).status_code == 200
    except httpx.HTTPError:
        ollama_ok = False
    return {"api": "ok", "ollama": "ok" if ollama_ok else "unreachable"}


# TODO (Phase 5): include routers from app/api/ for the endpoints in Section 7.
