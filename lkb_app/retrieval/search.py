"""Semantic search interface with metadata filtering."""

from __future__ import annotations

from lkb_app.models import DocumentType, PracticeArea
from lkb_app.retrieval.embeddings import EmbeddingProvider
from lkb_app.retrieval.vector_store import SearchResult, VectorStore


def semantic_search(
    query: str,
    embedding_provider: EmbeddingProvider,
    vector_store: VectorStore,
    top_k: int = 10,
    document_type: DocumentType | None = None,
    practice_area: PracticeArea | None = None,
    deal_matter_name: str | None = None,
) -> list[SearchResult]:
    """Run a semantic search with optional metadata filters."""
    query_embedding = embedding_provider.embed_query(query)

    # Build ChromaDB where clause from filters
    where = _build_where_clause(document_type, practice_area, deal_matter_name)

    results = vector_store.search(
        query_embedding=query_embedding,
        top_k=top_k,
        where=where,
    )

    return results


def _build_where_clause(
    document_type: DocumentType | None = None,
    practice_area: PracticeArea | None = None,
    deal_matter_name: str | None = None,
) -> dict | None:
    """Build a ChromaDB where clause from filter parameters."""
    conditions: list[dict] = []

    if document_type:
        conditions.append({"document_type": {"$eq": document_type.value}})
    if practice_area:
        conditions.append({"practice_area": {"$eq": practice_area.value}})
    if deal_matter_name:
        conditions.append({"deal_matter_name": {"$eq": deal_matter_name}})

    if not conditions:
        return None
    if len(conditions) == 1:
        return conditions[0]
    return {"$and": conditions}
