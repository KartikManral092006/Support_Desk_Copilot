import httpx
from fastapi import FastAPI

from app.config import get_config

app = FastAPI(title="Support Desk Copilot")


@app.get("/api/health")
def health() -> dict:
    base_url = get_config()["model"]["ollama_base_url"]
    try:
        ollama_ok = httpx.get(f"{base_url}/api/tags", timeout=2).status_code == 200
    except httpx.HTTPError:
        ollama_ok = False
    return {"api": "ok", "ollama": "ok" if ollama_ok else "unreachable"}
