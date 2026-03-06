"""Tests for the document ingestion pipeline."""

from pathlib import Path

import pytest

from lkb_app.ingestion.chunker import Chunk, _fallback_split, chunk_document
from lkb_app.ingestion.parsers import ParsedDocument, ParsedSection, parse_file

SAMPLE_DIR = Path(__file__).parent.parent / "data" / "sample"


class TestParsers:
    def test_parse_markdown(self):
        md_file = SAMPLE_DIR / "memo_indemnity_caps.md"
        if not md_file.exists():
            pytest.skip("Sample file not found")
        parsed = parse_file(md_file)
        assert parsed.raw_text
        assert parsed.has_structure
        assert len(parsed.sections) > 0

    def test_parse_txt_file(self, tmp_path):
        txt_file = tmp_path / "test.txt"
        txt_file.write_text(
            "Section 1 Introduction\n\n"
            "This is the introduction text.\n\n"
            "Section 2 Analysis\n\n"
            "This is the analysis section."
        )
        parsed = parse_file(txt_file)
        assert parsed.raw_text
        assert len(parsed.sections) >= 1

    def test_unsupported_file_type(self, tmp_path):
        bad_file = tmp_path / "test.xyz"
        bad_file.write_text("content")
        with pytest.raises(ValueError, match="Unsupported file type"):
            parse_file(bad_file)


class TestChunker:
    def test_fallback_split_small_text(self):
        chunks = _fallback_split("Short text", max_size=1500, overlap=200)
        assert len(chunks) == 1
        assert chunks[0].content == "Short text"

    def test_fallback_split_large_text(self):
        text = "This is a sentence. " * 200  # ~4000 chars
        chunks = _fallback_split(text, max_size=500, overlap=50)
        assert len(chunks) > 1
        for chunk in chunks:
            assert len(chunk.content) <= 600  # Allow some slack for overlap

    def test_chunk_document_with_structure(self):
        sections = [
            ParsedSection(content="Short section content.", heading="Section 1", heading_level=1),
            ParsedSection(content="Another section.", heading="Section 2", heading_level=1),
        ]
        parsed = ParsedDocument(sections=sections, raw_text="Short section content.\n\nAnother section.")

        chunks = chunk_document(parsed, embedding_fn=None)
        assert len(chunks) >= 2
        assert chunks[0].chunking_tier == "structure"

    def test_chunk_document_no_structure(self):
        parsed = ParsedDocument(
            sections=[ParsedSection(content="Just plain text without any headings or structure.")],
            raw_text="Just plain text without any headings or structure.",
        )
        chunks = chunk_document(parsed, embedding_fn=None)
        assert len(chunks) >= 1

    def test_chunk_indices_sequential(self):
        sections = [
            ParsedSection(content=f"Section {i} content.", heading=f"Heading {i}", heading_level=1)
            for i in range(5)
        ]
        parsed = ParsedDocument(sections=sections, raw_text="")
        chunks = chunk_document(parsed, embedding_fn=None)
        indices = [c.chunk_index for c in chunks]
        assert indices == list(range(len(chunks)))
