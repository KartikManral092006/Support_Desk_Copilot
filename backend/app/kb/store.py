"""Embedding + vector search over the help docs. Shared by ingest, baseline and the retriever agent.

Note on prefixes: nomic-embed-text was trained with task prefixes. Documents are embedded as
"search_document: ..." and queries as "search_query: ...". Leaving them out usually lowers
retrieval quality, so keep them identical at ingest time and query time.

Score: the collection uses cosine distance, so score = 1 - distance (higher is better, max 1.0).
pipeline.min_retrieval_score in config.yaml is compared against this score.
"""

from __future__ import annotations

from typing import Literal

import chromadb
import httpx

from app.config import get_config, repo_path
from app.schemas import RetrievedPassage

COLLECTION_NAME = "help_docs"
_PREFIX = {"document": "search_document: ", "query": "search_query: "}


def get_client() -> chromadb.ClientAPI:
    path = repo_path(get_config()["paths"]["chroma_dir"])
    path.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(path))


def embed(texts: list[str], kind: Literal["document", "query"]) -> list[list[float]]:
    """Embed texts with the Ollama embedding model from config.yaml."""
    cfg = get_config()["model"]
    response = httpx.post(
        f"{cfg['ollama_base_url']}/api/embed",
        json={"model": cfg["embedding"], "input": [_PREFIX[kind] + t for t in texts]},
        timeout=cfg["request_timeout_s"],
    )
    response.raise_for_status()
    return response.json()["embeddings"]


def search(query: str, k: int | None = None) -> list[RetrievedPassage]:
    """Plain vector search: no LLM involved. Returns top-k passages, best first."""
    k = k or get_config()["pipeline"]["retrieval_top_k"]
    collection = get_client().get_collection(COLLECTION_NAME)
    result = collection.query(query_embeddings=embed([query], kind="query"), n_results=k)
    return [
        RetrievedPassage(doc_id=meta["doc_id"], chunk_id=chunk_id, text=text, score=round(1 - dist, 4))
        for chunk_id, text, meta, dist in zip(
            result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0]
        )
    ]
