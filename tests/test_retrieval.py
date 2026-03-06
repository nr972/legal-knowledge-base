"""Tests for retrieval components."""

import pytest

from lkb_app.retrieval.vector_store import VectorStore, _sanitize_metadata


class TestSanitizeMetadata:
    def test_passes_valid_types(self):
        meta = {"str": "hello", "int": 42, "float": 3.14, "bool": True}
        assert _sanitize_metadata(meta) == meta

    def test_removes_none_values(self):
        meta = {"key": "value", "empty": None}
        result = _sanitize_metadata(meta)
        assert "empty" not in result
        assert result["key"] == "value"

    def test_converts_other_types_to_str(self):
        meta = {"list": [1, 2, 3], "dict": {"a": 1}}
        result = _sanitize_metadata(meta)
        assert result["list"] == "[1, 2, 3]"
        assert result["dict"] == "{'a': 1}"


class TestVectorStore:
    @pytest.fixture
    def store(self, tmp_path):
        return VectorStore(persist_dir=str(tmp_path / "chroma"))

    def test_add_and_count(self, store):
        store.add(
            ids=["test1"],
            texts=["Hello world"],
            embeddings=[[0.1] * 384],
            metadatas=[{"document_id": 1}],
        )
        assert store.count == 1

    def test_search_returns_results(self, store):
        store.add(
            ids=["test1", "test2"],
            texts=["Contract indemnity clause", "Payment terms section"],
            embeddings=[[0.1] * 384, [0.9] * 384],
            metadatas=[{"document_id": 1}, {"document_id": 2}],
        )
        results = store.search(query_embedding=[0.1] * 384, top_k=2)
        assert len(results) == 2
        assert results[0].relevance_score >= results[1].relevance_score

    def test_delete_by_document(self, store):
        store.add(
            ids=["doc1_chunk0", "doc1_chunk1", "doc2_chunk0"],
            texts=["chunk a", "chunk b", "chunk c"],
            embeddings=[[0.1] * 384, [0.2] * 384, [0.3] * 384],
            metadatas=[
                {"document_id": 1},
                {"document_id": 1},
                {"document_id": 2},
            ],
        )
        assert store.count == 3
        store.delete_by_document(1)
        assert store.count == 1

    def test_search_with_metadata_filter(self, store):
        store.add(
            ids=["a", "b"],
            texts=["Commercial terms", "Privacy policy"],
            embeddings=[[0.1] * 384, [0.2] * 384],
            metadatas=[
                {"document_id": 1, "practice_area": "commercial"},
                {"document_id": 2, "practice_area": "privacy"},
            ],
        )
        results = store.search(
            query_embedding=[0.1] * 384,
            top_k=10,
            where={"practice_area": {"$eq": "commercial"}},
        )
        assert len(results) == 1
        assert results[0].metadata["practice_area"] == "commercial"
