import json
import os
import re
import sqlite3
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app import db
from app.api.deps import get_conn
from app.config import get_config, read_config_file, repo_path
from app.llm import LOCAL_PROVIDER, PAID_PROVIDERS, missing_key, model_problem
from app.ollama import is_pulled, ollama_model_details, ollama_models
from eval.metrics import ticket_outcomes
from eval.run_eval import load_tickets, read_outputs

router = APIRouter(prefix="/api")
Conn = Annotated[sqlite3.Connection, Depends(get_conn)]
RUN_FOLDER = re.compile(r"\d{8}-\d{6}_[A-Za-z0-9._-]+")
ORDER_SCORE_FIELDS = ("should_answer", "fact_pass", "missing", "forbidden", "leaks", "invented")


class ModelIn(BaseModel):
    chat: str


def is_chat_model(model: dict[str, Any], embedding: str) -> bool:
    name = model["name"]
    family = (model.get("details") or {}).get("family") or ""
    return "embed" not in name and not family.endswith("bert") and name.split(":")[0] != embedding.split(":")[0]


@router.get("/health")
def health() -> dict[str, str]:
    try:
        ollama_models()
        ollama = "ok"
    except httpx.HTTPError:
        ollama = "unreachable"
    return {"api": "ok", "ollama": ollama, "model": get_config()["model"]["chat"]}


def public_config() -> dict[str, Any]:
    cfg = get_config()
    return {
        "model": {
            **{k: cfg["model"][k] for k in ("chat", "embedding", "temperature")},
            "default_chat": read_config_file()["model"]["chat"],
        },
        "pipeline": cfg["pipeline"],
        "categories": cfg["categories"],
    }


@router.get("/config")
def read_config() -> dict[str, Any]:
    return public_config()


@router.get("/config/models")
def available_models() -> dict[str, Any]:
    embedding = get_config()["model"]["embedding"]
    try:
        local = [
            {
                "chat": f"{LOCAL_PROVIDER}/{m['name']}",
                "name": m["name"],
                "parameter_size": (m.get("details") or {}).get("parameter_size"),
                "quantization": (m.get("details") or {}).get("quantization_level"),
                "size_bytes": m.get("size"),
            }
            for m in ollama_model_details()
            if is_chat_model(m, embedding)
        ]
        reachable = True
    except httpx.HTTPError:
        local, reachable = [], False
    providers = [
        {"provider": provider, "env_var": var, "key_set": bool(os.getenv(var))} for provider, var in PAID_PROVIDERS.items()
    ]
    return {"ollama": {"reachable": reachable, "models": sorted(local, key=lambda m: m["name"])}, "providers": providers}


def check_model(chat: str) -> None:
    problem = model_problem(chat)
    if problem:
        raise HTTPException(status_code=400, detail=problem)
    provider, _, name = chat.partition("/")
    if provider == LOCAL_PROVIDER:
        try:
            available = ollama_models()
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=503, detail="Ollama is not reachable") from exc
        if not is_pulled(name, available):
            raise HTTPException(status_code=400, detail=f"{name} is not pulled in Ollama; run: ollama pull {name}")
    elif env_var := missing_key(chat):
        raise HTTPException(status_code=400, detail=f"{env_var} is not set in .env")


@router.put("/config/model")
def switch_model(model: ModelIn, conn: Conn) -> dict[str, Any]:
    chat = model.chat.strip()
    if db.active_run_count(conn):
        raise HTTPException(status_code=409, detail="a run is in progress; switch the model when it has finished")
    check_model(chat)
    get_config()["model"]["chat"] = chat
    return public_config()


def eval_results_dir():
    return repo_path(get_config()["paths"]["eval_results_dir"]).resolve()


@router.get("/eval/summary")
def eval_summary(split: Annotated[str | None, Query(pattern="^(dev|test|orders_dev|orders_test)$")] = None) -> dict[str, list[dict[str, Any]]]:
    results_dir = eval_results_dir()
    runs = []
    for folder in sorted(results_dir.glob("*/"), reverse=True):
        meta_path, summary_path = folder / "run.json", folder / "summary.json"
        if not (meta_path.exists() and summary_path.exists()):
            continue
        meta = json.loads(meta_path.read_text())
        if split and meta.get("split") != split:
            continue
        runs.append({
            "folder": folder.name,
            "system": meta.get("system"),
            "split": meta.get("split"),
            "model": meta.get("model"),
            "started_at": meta.get("started_at"),
            "git_commit": meta.get("git_commit"),
            "git_dirty": meta.get("git_dirty"),
            "summary": json.loads(summary_path.read_text()),
        })
    return {"runs": runs}


@router.get("/eval/runs/{folder}/tickets")
def eval_run_tickets(folder: str) -> dict[str, Any]:
    results_dir = eval_results_dir()
    run_dir = (results_dir / folder).resolve()
    if not RUN_FOLDER.fullmatch(folder) or run_dir.parent != results_dir or not (run_dir / "run.json").exists():
        raise HTTPException(status_code=404, detail=f"no evaluation run named {folder}")
    meta = json.loads((run_dir / "run.json").read_text())
    tickets = load_tickets(meta["split"])
    wanted = set(meta.get("ticket_ids") or [t["id"] for t in tickets])
    outputs = read_outputs(run_dir / "outputs.jsonl")
    rows = ticket_outcomes([t for t in tickets if t["id"] in wanted], outputs)
    summary_path = run_dir / "summary.json"
    if summary_path.exists():
        scores = {s["ticket"]: s for s in (json.loads(summary_path.read_text()).get("orders") or {}).get("tickets", [])}
        for row in rows:
            if row["id"] in scores:
                row["order"] = {k: scores[row["id"]][k] for k in ORDER_SCORE_FIELDS}
    return {"folder": folder, "system": meta.get("system"), "split": meta.get("split"), "tickets": rows}
