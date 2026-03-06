"""Document ingestion pipeline: parse -> chunk -> embed -> store."""

from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy.orm import Session

from lkb_app.config import settings
from lkb_app.ingestion.chunker import Chunk, chunk_document
from lkb_app.ingestion.parsers import ParsedDocument, parse_file
from lkb_app.models import Document, DocumentChunk, DocumentStatus

logger = logging.getLogger(__name__)


def parse_uploaded_file(file_path: Path) -> ParsedDocument:
    """Parse an uploaded file and return structured content."""
    return parse_file(file_path)


def process_document(
    db: Session,
    document: Document,
    embedding_provider,
    vector_store,
) -> None:
    """Run the full ingestion pipeline for a confirmed document.

    1. Parse the file
    2. Chunk the content
    3. Generate embeddings
    4. Store in vector database
    5. Update document record
    """
    file_path = Path(settings.upload_dir) / document.filename

    try:
        document.status = DocumentStatus.PROCESSING
        db.commit()

        # Step 1: Parse
        parsed = parse_file(file_path)

        # Step 2: Chunk
        chunks = chunk_document(
            parsed,
            embedding_fn=embedding_provider.embed_texts,
        )

        if not chunks:
            document.status = DocumentStatus.ERROR
            document.error_message = "No content could be extracted from the document"
            db.commit()
            return

        # Step 3 & 4: Embed and store in vector DB
        chunk_texts = [c.content for c in chunks]
        chunk_ids = [f"doc{document.id}_chunk{c.chunk_index}" for c in chunks]

        chunk_metadatas = []
        for c in chunks:
            meta = {
                "document_id": document.id,
                "chunk_index": c.chunk_index,
                "document_type": document.document_type.value,
                "practice_area": document.practice_area.value,
                "document_name": document.original_filename,
            }
            if document.deal_matter_name:
                meta["deal_matter_name"] = document.deal_matter_name
            meta.update(c.metadata)
            chunk_metadatas.append(meta)

        embeddings = embedding_provider.embed_texts(chunk_texts)
        vector_store.add(
            ids=chunk_ids,
            texts=chunk_texts,
            embeddings=embeddings,
            metadatas=chunk_metadatas,
        )

        # Step 5: Save chunks to relational DB and update document
        for chunk, chunk_id in zip(chunks, chunk_ids):
            db_chunk = DocumentChunk(
                document_id=document.id,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                chunk_metadata=chunk.metadata,
                embedding_id=chunk_id,
            )
            db.add(db_chunk)

        # Determine primary chunking method used
        tier_counts: dict[str, int] = {}
        for c in chunks:
            tier_counts[c.chunking_tier] = tier_counts.get(c.chunking_tier, 0) + 1
        primary_tier = max(tier_counts, key=tier_counts.get) if tier_counts else "unknown"

        document.chunk_count = len(chunks)
        document.chunking_method = primary_tier
        document.status = DocumentStatus.READY
        document.error_message = None
        db.commit()

        logger.info(
            "Document %d processed: %d chunks (%s)",
            document.id,
            len(chunks),
            primary_tier,
        )

    except Exception as e:
        db.rollback()
        document.status = DocumentStatus.ERROR
        document.error_message = str(e)[:500]
        db.commit()
        logger.error("Failed to process document %d: %s", document.id, e, exc_info=True)
        raise
