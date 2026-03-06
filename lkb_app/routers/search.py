"""Search and RAG question-answering API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from lkb_app.dependencies import get_embedding_provider, get_vector_store
from lkb_app.models import DocumentType, PracticeArea
from lkb_app.retrieval.embeddings import EmbeddingProvider
from lkb_app.retrieval.search import semantic_search
from lkb_app.retrieval.vector_store import VectorStore
from lkb_app.schemas import (
    AskRequest,
    AskResponse,
    SearchRequest,
    SearchResponse,
    SearchResult,
)
from lkb_app.synthesis.rag import ask

router = APIRouter(prefix="/api/v1", tags=["search"])


@router.post("/search", response_model=SearchResponse)
def search_documents(
    request: SearchRequest,
    embedding_provider: EmbeddingProvider = Depends(get_embedding_provider),
    vector_store: VectorStore = Depends(get_vector_store),
) -> SearchResponse:
    """Semantic search across the knowledge base."""
    results = semantic_search(
        query=request.query,
        embedding_provider=embedding_provider,
        vector_store=vector_store,
        top_k=request.top_k,
        document_type=request.document_type,
        practice_area=request.practice_area,
        deal_matter_name=request.deal_matter_name,
    )

    search_results = []
    for r in results:
        doc_id = r.metadata.get("document_id", 0)
        if isinstance(doc_id, str):
            doc_id = int(doc_id)

        try:
            doc_type = DocumentType(r.metadata.get("document_type", "other"))
        except ValueError:
            doc_type = DocumentType.OTHER

        try:
            practice_area = PracticeArea(r.metadata.get("practice_area", "other"))
        except ValueError:
            practice_area = PracticeArea.OTHER

        search_results.append(SearchResult(
            document_id=doc_id,
            document_name=r.metadata.get("document_name", "Unknown"),
            chunk_index=r.metadata.get("chunk_index", 0),
            content=r.text,
            relevance_score=r.relevance_score,
            document_type=doc_type,
            practice_area=practice_area,
        ))

    return SearchResponse(
        query=request.query,
        results=search_results,
        total_results=len(search_results),
    )


@router.post("/ask", response_model=AskResponse)
def ask_question(
    request: AskRequest,
    embedding_provider: EmbeddingProvider = Depends(get_embedding_provider),
    vector_store: VectorStore = Depends(get_vector_store),
) -> AskResponse:
    """Ask a natural language question and get a RAG-powered answer."""
    return ask(
        question=request.question,
        embedding_provider=embedding_provider,
        vector_store=vector_store,
        top_k=request.top_k,
        document_type=request.document_type,
        practice_area=request.practice_area,
        deal_matter_name=request.deal_matter_name,
    )
