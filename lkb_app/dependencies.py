"""FastAPI dependency injection for shared resources."""

from __future__ import annotations

from functools import lru_cache

from lkb_app.config import settings
from lkb_app.retrieval.embeddings import EmbeddingProvider, get_embedding_provider
from lkb_app.retrieval.vector_store import VectorStore


@lru_cache(maxsize=1)
def _get_embedding_provider() -> EmbeddingProvider:
    """Cached singleton for the embedding provider (model loading is expensive)."""
    return get_embedding_provider(
        provider=settings.embedding_provider,
        model_name=settings.embedding_model,
    )


@lru_cache(maxsize=1)
def _get_vector_store() -> VectorStore:
    """Cached singleton for the vector store."""
    return VectorStore(persist_dir=settings.chroma_persist_dir)


def get_embedding_provider() -> EmbeddingProvider:
    """FastAPI dependency for embedding provider."""
    return _get_embedding_provider()


def get_vector_store() -> VectorStore:
    """FastAPI dependency for vector store."""
    return _get_vector_store()
