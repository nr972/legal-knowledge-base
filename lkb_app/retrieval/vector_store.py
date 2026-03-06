"""ChromaDB vector store operations."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import chromadb

from lkb_app.config import settings

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    id: str
    text: str
    metadata: dict
    distance: float
    relevance_score: float = 0.0


class VectorStore:
    """ChromaDB-backed vector store with persistent on-disk storage."""

    COLLECTION_NAME = "legal_documents"

    def __init__(self, persist_dir: str | None = None):
        path = persist_dir or settings.chroma_persist_dir
        self._client = chromadb.PersistentClient(path=path)
        self._collection = self._client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def add(
        self,
        ids: list[str],
        texts: list[str],
        embeddings: list[list[float]],
        metadatas: list[dict] | None = None,
    ) -> None:
        """Add documents to the vector store."""
        # ChromaDB metadata values must be str, int, float, or bool
        clean_metadatas = None
        if metadatas:
            clean_metadatas = [_sanitize_metadata(m) for m in metadatas]

        self._collection.add(
            ids=ids,
            documents=texts,
            embeddings=embeddings,
            metadatas=clean_metadatas,
        )

    def search(
        self,
        query_embedding: list[float],
        top_k: int = 10,
        where: dict | None = None,
    ) -> list[SearchResult]:
        """Search for similar documents."""
        kwargs: dict = {
            "query_embeddings": [query_embedding],
            "n_results": top_k,
            "include": ["documents", "metadatas", "distances"],
        }
        if where:
            kwargs["where"] = where

        try:
            results = self._collection.query(**kwargs)
        except Exception:
            logger.warning("Vector search failed", exc_info=True)
            return []

        search_results: list[SearchResult] = []
        if not results["ids"] or not results["ids"][0]:
            return search_results

        for i, doc_id in enumerate(results["ids"][0]):
            distance = results["distances"][0][i] if results["distances"] else 0.0
            # ChromaDB cosine distance: 0 = identical, 2 = opposite
            # Convert to relevance score: 1.0 = identical, 0.0 = opposite
            relevance = max(0.0, 1.0 - distance)

            search_results.append(SearchResult(
                id=doc_id,
                text=results["documents"][0][i] if results["documents"] else "",
                metadata=results["metadatas"][0][i] if results["metadatas"] else {},
                distance=distance,
                relevance_score=round(relevance, 4),
            ))

        return search_results

    def delete_by_document(self, document_id: int) -> None:
        """Delete all chunks for a given document."""
        try:
            self._collection.delete(where={"document_id": document_id})
        except Exception:
            logger.warning(
                "Failed to delete vectors for document %d", document_id, exc_info=True
            )

    @property
    def count(self) -> int:
        return self._collection.count()


def _sanitize_metadata(metadata: dict) -> dict:
    """Ensure metadata values are ChromaDB-compatible types."""
    clean = {}
    for key, value in metadata.items():
        if isinstance(value, (str, int, float, bool)):
            clean[key] = value
        elif value is None:
            continue  # ChromaDB doesn't accept None
        else:
            clean[key] = str(value)
    return clean
