from app.kb.ingest import chunk_markdown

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
    assert all(len(c.text.split()) <= 260 for c in chunks)  # 250 + short title prefix


def test_text_before_first_heading_is_kept():
    chunks = chunk_markdown("doc", "# Doc\nIntro line.\n\n## A\nBody.")
    assert chunks[0].section == "Overview" and "Intro line." in chunks[0].text
