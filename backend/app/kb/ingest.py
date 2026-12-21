from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from app.config import get_config, repo_path
from app.kb.store import COLLECTION_NAME, embed, get_client

MAX_WORDS = 300


@dataclass
class Chunk:
    doc_id: str
    chunk_id: str
    title: str
    section: str
    text: str


def _split_long(text: str, max_words: int) -> list[str]:
    pieces, current = [], []
    for para in re.split(r"\n\s*\n", text.strip()):
        if current and len(" ".join(current + [para]).split()) > max_words:
            pieces.append("\n\n".join(current))
            current = []
        current.append(para)
    if current:
        pieces.append("\n\n".join(current))
    return pieces


def chunk_markdown(doc_id: str, markdown: str, max_words: int = MAX_WORDS) -> list[Chunk]:
    lines = markdown.strip().splitlines()
    title = doc_id
    if lines and lines[0].startswith("# "):
        title = lines[0][2:].strip()
        lines = lines[1:]
    lines = [ln for ln in lines if not ln.lower().startswith("category:")]

    sections: list[tuple[str, list[str]]] = [("Overview", [])]
    for line in lines:
        if line.startswith("## "):
            sections.append((line[3:].strip(), []))
        else:
            sections[-1][1].append(line)

    chunks: list[Chunk] = []
    for heading, body_lines in sections:
        body = "\n".join(body_lines).strip()
        if not body:
            continue
        for piece in _split_long(body, max_words):
            n = len(chunks)
            chunks.append(
                Chunk(
                    doc_id=doc_id,
                    chunk_id=f"{doc_id}#{n}",
                    title=title,
                    section=heading,
                    text=f"{title} - {heading}\n{piece}",
                )
            )
    return chunks


def load_chunks(kb_dir: Path) -> list[Chunk]:
    files = sorted(kb_dir.glob("*.md"))
    if not files:
        raise SystemExit(f"No .md files found in {kb_dir}")
    chunks: list[Chunk] = []
    for path in files:
        chunks.extend(chunk_markdown(path.stem, path.read_text(encoding="utf-8")))
    return chunks


def index_problem() -> str | None:
    cfg = get_config()
    paths = cfg["paths"]
    rebuild = "rebuild it with: python -m app.kb.ingest"
    if not repo_path(paths["chroma_dir"]).exists():
        return f"no vector index at {paths['chroma_dir']}; {rebuild}"
    client = get_client()
    if COLLECTION_NAME not in [c.name for c in client.list_collections()]:
        return f"no {COLLECTION_NAME} collection in {paths['chroma_dir']}; {rebuild}"
    collection = client.get_collection(COLLECTION_NAME)
    built_with = (collection.metadata or {}).get("embedding_model")
    if built_with != cfg["model"]["embedding"]:
        return f"the index was built with {built_with or 'an unrecorded embedding model'} but config uses {cfg['model']['embedding']}; {rebuild}"
    stored = collection.get(include=["documents"])
    indexed = dict(zip(stored["ids"], stored["documents"]))
    expected = {c.chunk_id: c.text for c in load_chunks(repo_path(paths["kb_dir"]))}
    if indexed != expected:
        changed = sum(1 for k in expected.keys() & indexed.keys() if expected[k] != indexed[k])
        missing = len(expected.keys() - indexed.keys())
        extra = len(indexed.keys() - expected.keys())
        return f"the index does not match {paths['kb_dir']} ({changed} chunks changed, {missing} missing, {extra} extra); {rebuild}"
    return None


def main() -> None:
    cfg = get_config()
    chunks = load_chunks(repo_path(cfg["paths"]["kb_dir"]))

    client = get_client()
    if COLLECTION_NAME in [c.name for c in client.list_collections()]:
        client.delete_collection(COLLECTION_NAME)
    collection = client.create_collection(
        COLLECTION_NAME,
        configuration={"hnsw": {"space": "cosine"}},
        metadata={"embedding_model": cfg["model"]["embedding"]},
    )

    embeddings = embed([c.text for c in chunks], kind="document")
    collection.add(
        ids=[c.chunk_id for c in chunks],
        embeddings=embeddings,
        documents=[c.text for c in chunks],
        metadatas=[{"doc_id": c.doc_id, "title": c.title, "section": c.section} for c in chunks],
    )

    n_docs = len({c.doc_id for c in chunks})
    words = [len(c.text.split()) for c in chunks]
    print(f"Indexed {len(chunks)} chunks from {n_docs} docs into {cfg['paths']['chroma_dir']}")
    print(f"Chunk length (words): min {min(words)}, median {sorted(words)[len(words) // 2]}, max {max(words)}")


if __name__ == "__main__":
    main()
