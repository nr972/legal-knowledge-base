"""RAG answer synthesis: retrieve relevant chunks and generate answers with Claude."""

from __future__ import annotations

import logging

import anthropic

from lkb_app.config import settings
from lkb_app.models import DocumentType, PracticeArea
from lkb_app.retrieval.embeddings import EmbeddingProvider
from lkb_app.retrieval.search import semantic_search
from lkb_app.retrieval.vector_store import SearchResult, VectorStore
from lkb_app.schemas import AskResponse, SourceReference

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are a legal knowledge assistant for an in-house legal team. Your role is to answer questions using ONLY the provided context from the team's document repository.

Rules:
1. Answer based ONLY on the provided context. Do not use outside knowledge.
2. Always cite your sources by document name in brackets, e.g. [Deal Summary - Acme Corp].
3. If multiple sources are relevant, synthesize them and cite each.
4. If the context is limited or only partially relevant, still provide the best answer you can but clearly note the limitation (e.g., "Based on limited available documents...").
5. Structure your answer clearly. Use bullet points for lists of terms or conditions.
6. Be precise with legal terminology — this audience is experienced lawyers.
7. If the question cannot be answered from the provided context at all, say so clearly."""


def ask(
    question: str,
    embedding_provider: EmbeddingProvider,
    vector_store: VectorStore,
    top_k: int = 10,
    document_type: DocumentType | None = None,
    practice_area: PracticeArea | None = None,
    deal_matter_name: str | None = None,
) -> AskResponse:
    """Run the full RAG pipeline: retrieve -> synthesize -> respond."""
    # Step 1: Retrieve relevant chunks
    results = semantic_search(
        query=question,
        embedding_provider=embedding_provider,
        vector_store=vector_store,
        top_k=top_k,
        document_type=document_type,
        practice_area=practice_area,
        deal_matter_name=deal_matter_name,
    )

    if not results:
        return AskResponse(
            question=question,
            answer="No relevant documents found in the knowledge base. "
                   "Try uploading documents related to your question first.",
            sources=[],
            source_count=0,
        )

    # Step 2: Build context for Claude
    context = _build_context(results)

    # Step 3: Generate answer
    answer = _synthesize_answer(question, context)

    # Step 4: Build source references
    sources = _build_sources(results)

    return AskResponse(
        question=question,
        answer=answer,
        sources=sources,
        source_count=len(sources),
    )


def _build_context(results: list[SearchResult]) -> str:
    """Format retrieved chunks as numbered context for the prompt."""
    parts: list[str] = []
    for i, result in enumerate(results, 1):
        doc_name = result.metadata.get("document_name", "Unknown Document")
        score = result.relevance_score
        parts.append(
            f"[Source {i}: {doc_name} (relevance: {score:.2f})]\n{result.text}"
        )
    return "\n\n---\n\n".join(parts)


def _synthesize_answer(question: str, context: str) -> str:
    """Send the question and context to Claude for answer synthesis."""
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    user_message = f"""Context from the legal knowledge base:

{context}

---

Question: {question}"""

    response = client.messages.create(
        model=settings.claude_model,
        max_tokens=2000,
        system=_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    return response.content[0].text


def _build_sources(results: list[SearchResult]) -> list[SourceReference]:
    """Convert search results to source references."""
    sources: list[SourceReference] = []
    seen_docs: set[int] = set()

    for result in results:
        doc_id = result.metadata.get("document_id", 0)
        if isinstance(doc_id, str):
            doc_id = int(doc_id)

        doc_type_str = result.metadata.get("document_type", "other")
        practice_area_str = result.metadata.get("practice_area", "other")

        try:
            doc_type = DocumentType(doc_type_str)
        except ValueError:
            doc_type = DocumentType.OTHER

        try:
            practice_area = PracticeArea(practice_area_str)
        except ValueError:
            practice_area = PracticeArea.OTHER

        sources.append(SourceReference(
            document_id=doc_id,
            document_name=result.metadata.get("document_name", "Unknown"),
            chunk_content=result.text[:500],  # Truncate for response
            relevance_score=result.relevance_score,
            document_type=doc_type,
            practice_area=practice_area,
        ))

    return sources
