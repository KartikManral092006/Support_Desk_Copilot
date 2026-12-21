import chromadb
import pytest

from app.config import get_config
from app.kb.ingest import chunk_markdown, index_problem, load_chunks
from app.kb.store import COLLECTION_NAME

ARTICLE = """# Return policy
Category: returns

## Time limit
Returns are accepted within 30 days of delivery.

## Final Sale items
Final Sale items cannot be returned.
"""


def test_one_chunk_per_heading_with_stable_ids():
    chunks = chunk_markdown("return-policy", ARTICLE)
    assert [c.chunk_id for c in chunks] == ["return-policy#0", "return-policy#1"]
    assert all(c.doc_id == "return-policy" for c in chunks)


def test_chunk_text_carries_title_and_section_but_not_category_line():
    first = chunk_markdown("return-policy", ARTICLE)[0]
    assert first.text.startswith("Return policy - Time limit")
    assert "30 days" in first.text
    assert "Category:" not in first.text


def test_long_section_is_split_on_paragraphs():
    long_section = "## Big\n" + "\n\n".join(["word " * 100] * 4)
    chunks = chunk_markdown("doc", "# Doc\n" + long_section, max_words=250)
    assert len(chunks) == 2
    assert all(len(c.text.split()) <= 260 for c in chunks)


def test_text_before_first_heading_is_kept():
    chunks = chunk_markdown("doc", "# Doc\nIntro line.\n\n## A\nBody.")
    assert chunks[0].section == "Overview" and "Intro line." in chunks[0].text


@pytest.fixture
def kb(tmp_path, monkeypatch):
    (tmp_path / "kb").mkdir()
    (tmp_path / "kb/return-policy.md").write_text(ARTICLE)
    monkeypatch.setitem(get_config()["paths"], "kb_dir", str(tmp_path / "kb"))
    monkeypatch.setitem(get_config()["paths"], "chroma_dir", str(tmp_path / "chroma"))
    return tmp_path


def build_index(tmp_path, embedding_model="nomic-embed-text"):
    chunks = load_chunks(tmp_path / "kb")
    client = chromadb.PersistentClient(path=str(tmp_path / "chroma"))
    collection = client.create_collection(COLLECTION_NAME, metadata={"embedding_model": embedding_model})
    collection.add(ids=[c.chunk_id for c in chunks], embeddings=[[0.1, 0.2, 0.3]] * len(chunks), documents=[c.text for c in chunks])


def test_index_matching_the_kb_has_no_problem(kb, monkeypatch):
    monkeypatch.setitem(get_config()["model"], "embedding", "nomic-embed-text")
    build_index(kb)
    assert index_problem() is None


def test_missing_index_is_reported_without_creating_it(kb):
    assert "no vector index at" in index_problem()
    assert not (kb / "chroma").exists()


def test_index_built_with_another_embedding_model_is_reported(kb, monkeypatch):
    monkeypatch.setitem(get_config()["model"], "embedding", "nomic-embed-text")
    build_index(kb, embedding_model="mxbai-embed-large")
    assert "built with mxbai-embed-large but config uses nomic-embed-text" in index_problem()


def test_kb_edited_after_ingest_is_reported(kb, monkeypatch):
    monkeypatch.setitem(get_config()["model"], "embedding", "nomic-embed-text")
    build_index(kb)
    (kb / "kb/return-policy.md").write_text(ARTICLE.replace("30 days", "14 days"))
    (kb / "kb/shipping.md").write_text("# Shipping\n\n## Times\nOrders ship in 2 days.\n")
    assert "(1 chunks changed, 1 missing, 0 extra)" in index_problem()
