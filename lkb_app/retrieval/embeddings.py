"""Embedding providers with swappable interface."""

from __future__ import annotations

from typing import Protocol


class EmbeddingProvider(Protocol):
    """Interface for embedding providers."""

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a list of texts for storage."""
        ...

    def embed_query(self, query: str) -> list[float]:
        """Embed a single query for search."""
        ...


class SentenceTransformerProvider:
    """Local embedding using sentence-transformers (MVP default).

    Uses all-MiniLM-L6-v2 by default — 384-dimensional embeddings,
    fast on CPU, ~80MB model download on first use.
    """

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        from sentence_transformers import SentenceTransformer
        self._model = SentenceTransformer(model_name)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        embeddings = self._model.encode(texts, show_progress_bar=False)
        return embeddings.tolist()

    def embed_query(self, query: str) -> list[float]:
        embedding = self._model.encode([query], show_progress_bar=False)
        return embedding[0].tolist()


def get_embedding_provider(
    provider: str = "sentence-transformers",
    model_name: str | None = None,
) -> EmbeddingProvider:
    """Factory function to create the configured embedding provider."""
    if provider == "sentence-transformers":
        return SentenceTransformerProvider(model_name=model_name or "all-MiniLM-L6-v2")
    # Future: add VoyageAIProvider for production use
    # if provider == "voyage":
    #     return VoyageAIProvider(model_name=model_name or "voyage-law-2")
    raise ValueError(f"Unknown embedding provider: {provider}")
