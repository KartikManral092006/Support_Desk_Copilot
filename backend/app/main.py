import logging
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from app import db
from app.agents.retriever import SearchFn
from app.api import system, tickets
from app.config import get_config, repo_path
from app.llm import CompletionFn, missing_key, model_problem
from app.service import execute_run

log = logging.getLogger("copilot")


def create_app(
    db_path: str | Path | None = None,
    *,
    completion_fn: CompletionFn | None = None,
    search_fn: SearchFn | None = None,
    run_inline: bool = False,
) -> FastAPI:
    path = Path(db_path) if db_path else repo_path(get_config()["paths"]["sqlite_db"])
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pipeline")

    def run_in_background(run_id: str) -> None:
        conn = db.connect(path)
        try:
            execute_run(conn, run_id, completion_fn=completion_fn, search_fn=search_fn)
        except Exception:
            log.exception("run %s failed", run_id)
        finally:
            conn.close()

    def start_run(run_id: str) -> None:
        if run_inline:
            run_in_background(run_id)
        else:
            executor.submit(run_in_background, run_id)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        chat = get_config()["model"]["chat"]
        problem = model_problem(chat)
        if problem:
            raise RuntimeError(f"model.chat {chat!r} in config: {problem}")
        if env_var := missing_key(chat):
            log.warning("%s is not set in .env, so new tickets on %s will fail; add the key and restart, or switch to a local model in Settings", env_var, chat)
        conn = db.connect(path)
        interrupted = db.mark_interrupted(conn)
        conn.close()
        if interrupted:
            log.warning("marked %d unfinished run(s) from a previous start as error", interrupted)
        yield
        executor.shutdown(wait=False, cancel_futures=True)

    app = FastAPI(title="Support Desk Copilot", lifespan=lifespan)
    app.state.db_path = path
    app.state.start_run = start_run
    app.include_router(system.router)
    app.include_router(tickets.router)
    return app


app = create_app()
